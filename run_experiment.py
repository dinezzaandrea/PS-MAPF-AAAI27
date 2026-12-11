#!/usr/bin/python
"""
Pivot-Station Multi-Agent Path Finding (PS-MAPF) Automated Benchmarking Pipeline.

This script acts as the main orchestrator for loading layout instances via the
custom 'Instance' class, running selected PS-MAPF solvers under distinct
heuristics, evaluating outcome metrics (Makespan and Flowtime), and exporting
benchmarking results into a structured, single-row CSV format.
"""

import argparse
import csv
import json
import os
import subprocess
import time
from pathlib import Path

# Custom modules managing problem definition, theoretical bounds, and pathfinding
from instance import Instance
from bounds import get_lower_bound
from independent import IndependentSolver
from pivot_prioritized import PivotPrioritizedPlanningSolver

# Evaluation metrics and validation utilities imported from the graph planning engine
from utilities import get_makespan, get_flowtime, check_conflict, check_solution

DEFAULT_TARGET_SOLVERS = ["OPT", "BA", "SH", "LH", "RND", "LC", "MC"]

def format_time(t):
    if t == 0.0:
        return "0.0"
    return float(f"{t:.3g}")

class SetEncoder(json.JSONEncoder):
    """Handles JSON serialization of Python Sets for native C++ interoperability."""
    def default(self, obj):
        if isinstance(obj, set):
            return list(obj)
        return super().default(obj)


def load_scenario_metadata(metadata_filepath):
    """
    Loads scenario-level metadata from the root metadata CSV ('scen_metadata.csv').
    Keys the dictionary by 'Scen File' (e.g., 'benchmark_541.scen') for O(1) lookup.
    """
    metadata = {}
    csv_path = Path(metadata_filepath)
    if csv_path.is_file():
        with open(csv_path, mode='r', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                key = row.get('Scen File', '').strip()
                if not key:
                    # Fallback key extraction from path string
                    key = Path(row.get('Map File', '')).name
                if key:
                    metadata[key] = row
    else:
        print(f"[WARNING] Master metadata file missing at '{metadata_filepath}'. Using fallback zeroes.")
    return metadata


def load_scenarios_from_csv(csv_path, scen_dir=None):
    """
    Reads a CSV file to retrieve the list of scenario file paths.
    Looks for headers like 'Scen File', 'scenario', 'file', or defaults to the first column.
    """
    scen_files = []
    if not os.path.isfile(csv_path):
        raise FileNotFoundError(f"[ERROR] Scenarios CSV file not found: {csv_path}")

    with open(csv_path, mode='r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return scen_files

        # Dynamically identify the target scenario filepath column
        target_col = None
        for candidate in ['Scen File', 'scenario', 'file', 'ScenFile', 'Path']:
            if candidate in reader.fieldnames:
                target_col = candidate
                break
        if not target_col:
            target_col = reader.fieldnames[0]  # Fallback: use the first column

        for row in reader:
            val = row.get(target_col, '').strip()
            if val:
                # If a base directory for scenarios is provided, join it to the path
                full_path = Path(scen_dir) / val if scen_dir else Path(val)
                scen_files.append(str(full_path))

    return sorted(list(set(scen_files)))


def evaluate_python_solver(solver_instance, options=None, skip_flowtime=False):
    """
    Executes a Python solver instance, audits kinematic and semantic validity,
    and computes makespan, flowtime (unless skipped), and runtime.
    """
    try:
        paths, exec_time = solver_instance.find_solution(options)
        if not paths:
            return "FAIL", -1, -1, format_time(exec_time)

        semantics_ok = check_solution(paths, solver_instance.instance)
        conflicts_free = check_conflict(paths)

        if semantics_ok and conflicts_free:
            mk = get_makespan(paths)
            ft = -1 if skip_flowtime else get_flowtime(paths)
            return "SUCCESS", mk, ft, format_time(exec_time)
        else:
            return "INVALID", -1, -1, format_time(exec_time)

    except Exception as e:
        print(f"    [ERROR] Solver execution exception: {e}")
        return "CRASH", -1, -1, 0.0


def solve_optimal_bound_and_sat(instance, timeout_sec=60.0, skip_flowtime=False):
    """
    Computes the theoretical Lower Bound and executes the native C++ SAT solver.

    Returns:
        tuple: (lb_val, lb_time, sat_status, sat_mk, sat_ft, sat_time)
    """
    lb_val, lb_time = get_lower_bound(instance)
    print(f"    [OPT] Theoretical Lower Bound: {lb_val} (in {format_time(lb_time)}s)")

    # 1. Retrieve grid map dimensions from the Map object
    rows = instance.map_data.rows
    cols = instance.map_data.columns
    grid = instance.map_data.grid  # True = obstacle cell, False = free cell

    def coord_to_id(r, c):
        return int(r * cols + c)

    # 2. Generate all valid vertices (non-obstacles) and their 4-connected closed neighborhoods
    vertices = []
    closed_nbhds = {}

    for r in range(rows):
        for c in range(cols):
            if not grid[r, c]:  # Free cell
                v_id = coord_to_id(r, c)
                vertices.append(v_id)

                # Compute 4-connected neighborhood including self-loop (closed neighborhood)
                nbrs = [v_id]
                for nr, nc in [(r-1, c), (r+1, c), (r, c-1), (r, c+1)]:
                    if 0 <= nr < rows and 0 <= nc < cols and not grid[nr, nc]:
                        nbrs.append(coord_to_id(nr, nc))

                closed_nbhds[str(v_id)] = nbrs

    # 3. Map stations, pivots, and agent origins from 2D coordinates (r, c) to 1D integer indices
    stations = set(coord_to_id(r, c) for r, c in instance.stations)
    pivots = set(coord_to_id(r, c) for r, c in instance.pivots)
    tasked_origins = [coord_to_id(r, c) for r, c in instance.starts_tasked]
    untasked_origins = [coord_to_id(r, c) for r, c in instance.starts_untasked]

    # 4. Compute complementary vertex sets required by main.cpp
    vertex_set = set(vertices)
    non_stations = list(vertex_set - stations)
    non_pivots = list(vertex_set - pivots)

    # 5. Build JSON data structure strictly matching main.cpp requirements
    temp_file = "temp_instance.json"
    inst_dict = {
        "vertices": vertices,
        "non_stations": non_stations,
        "non_pivots": non_pivots,
        "pivots": list(pivots),
        "tasked_origins": tasked_origins,
        "untasked_origins": untasked_origins,
        "closed_nbhds": closed_nbhds
    }

    with open(temp_file, "w") as f:
        json.dump(inst_dict, f, cls=SetEncoder)

    cpp_executable = str(Path(__file__).resolve().parent / "build" / "mapf_solver")
    status, sat_mk, sat_ft, sat_time = "ERR", -1, -1, 0.0

    if os.path.exists(cpp_executable):
        try:
            result = subprocess.run(
                [cpp_executable, temp_file, str(lb_val), str(timeout_sec)],
                capture_output=True, text=True
            )

            if result.returncode != 0:
                print(f"    [ERROR] C++ solver exited with code {result.returncode}")
                if result.stderr.strip():
                    print(f"    [STDERR] {result.stderr.strip()}")

            # Parse C++ stdout lines (e.g., "SOLVED,T,time" or "TIMEOUT,T,time")
            lines = [line.strip() for line in result.stdout.strip().splitlines() if line.strip()]
            for line in reversed(lines):
                output = line.split(",")
                if len(output) >= 3 and output[0] in ["SOLVED", "TIMEOUT", "OPT", "SAT", "UNSAT", "ERR"]:
                    status = output[0]
                    sat_mk = int(output[1])
                    sat_time = float(output[2])
                    sat_ft = -1
                    break

            # --- C++ EXECUTION CONFIRMATION LOGS ---
            if status in ["SOLVED", "OPT", "SAT"]:
                print(f"    [OPT] SAT Success: {status} | Makespan: {sat_mk} | Time: {sat_time:.4f}s")
            elif status == "TIMEOUT":
                print(f"    [OPT] SAT Timeout reached ({sat_time:.2f}s) | Best T tested: {sat_mk}")
            else:
                print(f"    [OPT] SAT Ended with status: {status}")

        except Exception as ex:
            print(f"    [ERROR] Native C++ execution failed: {ex}")
    else:
        print(f"    [WARNING] Executable missing at {cpp_executable}. Skipping SAT execution.")

    if os.path.exists(temp_file):
        os.remove(temp_file)

    return lb_val, round(lb_time, 4), status, sat_mk, sat_ft, format_time(sat_time)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Runs automated PS-MAPF benchmark battery.')
    parser.add_argument('--map_dir', type=str, default='maps/', help='Directory containing .map files')
    parser.add_argument('--meta_file', type=str, default='scen_metadata.csv',
                        help='Root-level CSV containing scenario-level percentages and parameters')
    parser.add_argument('--scen_csv', type=str, required=True, help='CSV file listing scenario files to execute')
    parser.add_argument('--scen_dir', type=str, default='scens/', help='Directory where .scen files are stored')
    parser.add_argument('--codes-t', nargs='+', type=str, default=['1'], help='Tasked agent codes')
    parser.add_argument('--codes-u', nargs='+', type=str, default=['0'], help='Untasked agent codes')
    parser.add_argument('--results', type=str, default='benchmark_results.csv', help='Destination CSV filepath')
    parser.add_argument('--timeout', type=float, default=60.0, help='Solver timeout in seconds')
    parser.add_argument('--target-solvers', nargs='+', type=str, default=DEFAULT_TARGET_SOLVERS,
                        help=f'Solvers to execute and log (choices: {DEFAULT_TARGET_SOLVERS})')
    parser.add_argument('--no-flowtime', action='store_true',
                        help='Skip flowtime calculation and print -1 in CSV instead.')

    args = parser.parse_args()

    # Load metadata keyed by Scenario File Name
    scenario_metadata = load_scenario_metadata(args.meta_file)
    file_exists = os.path.exists(args.results)

    # Read the scenario list from the specified CSV file
    try:
        scenario_files = load_scenarios_from_csv(args.scen_csv, args.scen_dir)
        print(f"[INFO] Loaded {len(scenario_files)} scenarios from '{args.scen_csv}'.")
    except Exception as e:
        print(e)
        exit(1)

    with open(args.results, mode="a", newline='', encoding='utf-8') as result_file:
        writer = csv.writer(result_file)

        # 1. BUILD DYNAMIC HEADER
        if not file_exists:
            header = [
                "Scen File", "Map File", "Obstacle%", "Agent%", "Tasked%",
                "Station%", "Pivot%", "Instance #"
            ]
            for target in args.target_solvers:
                if target == "OPT":
                    header.extend(["LB", "LB Time", "SAT Status", "SAT Makespan", "SAT Flowtime", "SAT Time"])
                else:
                    header.extend([f"{target} Status", f"{target} Makespan", f"{target} Flowtime", f"{target} Time"])
            writer.writerow(header)

        # 2. PROCESS SCENARIOS
        for scen_file in scenario_files:
            print(f"\n==================================================")
            print(f"*** Processing Scenario: {scen_file} ***")

            try:
                instance = Instance(args.map_dir, scen_file, args.codes_t, args.codes_u)
            except Exception as e:
                print(f"[ERROR] Failed to load instance definition for {scen_file}: {e}")
                continue

            row_data = []

            # Retrieve scenario filename as metadata lookup key
            scen_filename_only = Path(scen_file).name
            meta = scenario_metadata.get(scen_filename_only, {})

            row_data.extend([
                scen_filename_only,
                instance.map_filename,
                meta.get('Obstacle%', '0'),
                meta.get('Agent%', '0'),
                meta.get('Tasked%', '0'),
                meta.get('Station%', '0'),
                meta.get('Pivot%', '0'),
                meta.get('Instance #', '0')
            ])

            # 3. EXECUTE REQUESTED TARGET SOLVERS
            for target in args.target_solvers:
                if target == "OPT":
                    print("    Running Optimal Battery (LB + Native SAT)...")
                    lb, lbt, st, mk, ft, t_exec = solve_optimal_bound_and_sat(
                        instance, args.timeout, skip_flowtime=args.no_flowtime
                    )
                    row_data.extend([lb, lbt, st, mk, ft, t_exec])

                elif target == "BA":
                    print("    Running Independent Solver (BA)...")
                    solver = IndependentSolver(instance)
                    st, mk, ft, t_exec = evaluate_python_solver(solver, skip_flowtime=args.no_flowtime)
                    row_data.extend([st, mk, ft, t_exec])

                elif target in ["SH", "LH", "RND", "LC", "MC"]:
                    print(f"    Running PivotPrioritized Solver ({target})...")
                    order_option = {
                        "SH": "1", "LH": "2", "RND": "3", "LC": "6", "MC": "7"
                    }.get(target)
                    solver = PivotPrioritizedPlanningSolver(instance)
                    st, mk, ft, t_exec = evaluate_python_solver(
                        solver, [order_option], skip_flowtime=args.no_flowtime
                    )
                    row_data.extend([st, mk, ft, t_exec])

                else:
                    print(f"    [WARNING] Unknown target solver requested: {target}")
                    row_data.extend(["SKIP", -1, -1, 0.0])

            writer.writerow(row_data)
            result_file.flush()

    print("\n[DONE] All benchmark scenarios processed successfully.")
