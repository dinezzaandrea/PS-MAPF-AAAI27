import csv
import time
from pathlib import Path

from ps_mapf.generator import generate_test_suite
from ps_mapf.solvers.lower import get_lower_bound 
from ps_mapf.solvers.upper import get_upper_bound
from ps_mapf.solvers.sat import makespan_solver_with_timeout

import json
import subprocess
import os



def run_map_benchmarks():
    #get the absolute path of the directory containing this file
    project_root = Path(__file__).resolve().parent
    #build a path over to the results folder
    results_dir = project_root / "data" / "results"
    #create the directory?
    results_dir.mkdir(parents=True, exist_ok=True)
    #file we'll write the results to
    output_csv = results_dir / "pivot2.csv"

    #input parameter grid. Leaving off grid size in the uncommented version, as we will instead input a .map file to the test suite.
    parameter_grid = {
        'pct_obs': [0.2],
        'pct_agent': [.5],
        'pct_tasked': [.5],
        'pct_station': [0.1], 
        'pct_pivot': [0.01,0.02,0.03,0.04,0.05,0.1,0.2,0.3,0.4,0.5]
    }
    map_file = "data/maps/empty-16-16.map"
    #parameter_grid = {'g_size': [5], 'pct_obs': [0.15], 'pct_agent': [.85], 'pct_tasked': [0.70], 'pct_station': [0.99],  'pct_pivot': [0.05]}
    

    with open(output_csv, mode='w', newline='') as csv_file:
        writer = csv.writer(csv_file)
        
        # Write CSV Header 
        writer.writerow([
            "Map File", "Obstacle%", "Agent%", "Tasked%", "Station%", "Pivot%", "Instance #",
            "LB", "LB Time",
            # "python Status", "python Makespan", "python Time",
            "Status", "Makespan", "Time"
        ])
        
        #generate PS-MAPF instances for each combination of the parameter grid, loop through them
        for config, instances in generate_test_suite(parameter_grid=parameter_grid, grid_size = None, map_path=map_file, instances_per_config=10):
            print("\n==================================================")
            print(f"Testing Config: Map={map_file}, Agent%={config['pct_agent']}, Tasked%={config['pct_tasked']}")
            print("==================================================")

            
            for idx, inst in enumerate(instances, start=1):
                print(f"  -> Running Instance {idx}/{len(instances)}...")

                #calculate upper and lower bounds
                lower_bound_T, lower_bound_time = get_lower_bound(inst) 
                print(f"     Lower Bound: {lower_bound_T} (Calculated in {lower_bound_time:.4f}s)")

                # upper_bound_T, upper_bound_time = get_upper_bound(inst) 
                # print(f"     Upper Bound: {upper_bound_T} (Calculated in {upper_bound_time:.4f}s)")
                

                # #Test the base formulation ONLY on .25 tasked agents
                # print("    Running Iterative Search / Base Formulation...")
                # base_status, base_T, base_time = makespan_solver_with_timeout(inst, "base", lower_bound_T)

                # print("    Running Iterative Search / Anonymized Untasked Formulation...")
                # anon_status, anon_untasked_T, anon_untasked_time = makespan_solver_with_timeout(inst, "untasked-anon", lower_bound_T)


                # print("    Running Iterative Search / Fully Anonymized Formulation...")
                # full_status, full_T, full_time = makespan_solver_with_timeout(inst, "fully-anon", lower_bound_T)
                
                
                temp_file = "temp_instance.json"

                class SetEncoder(json.JSONEncoder):
                    def default(self, obj):
                        if isinstance(obj, set):
                            return list(obj)
                        return super().default(obj)

                # Extract the object's attributes into a standard dictionary
                inst_dict = vars(inst)

                # Dump the extracted dictionary to the file
                with open(temp_file, "w") as f:
                    json.dump(inst_dict, f, cls=SetEncoder)

                #Call the compiled C++ executable
                cpp_executable = str(Path(__file__).resolve().parent / "build" / "mapf_solver")

                print("    Running Native C++ OR-Tools Executable...")
                result = subprocess.run(
                    [cpp_executable, temp_file, str(lower_bound_T), "60.0"],
                    capture_output=True, text=True
                )

                #Parse the output from the C++ terminal
                output = result.stdout.strip().split(",")
                if len(output) == 3:
                    c_status, c_T, c_time = output[0], int(output[1]), float(output[2])
                    print(f"    Result: {c_status} at T={c_T} in {c_time}s")
                else:
                    print("    Solver Error / Crash:")
                    print(result.stderr)
                    print(result.stdout)

                # Clean up the temp file
                if os.path.exists(temp_file):
                    os.remove(temp_file)


                #logging data
                writer.writerow([
                    map_file, config['pct_obs'], config['pct_agent'], config['pct_tasked'], 
                    config['pct_station'], config['pct_pivot'], idx,
                    lower_bound_T, lower_bound_time,
                    # full_status, full_T, full_time,
                    c_status, c_T, c_time
                ])

                csv_file.flush()

def run_random_benchmarks():
    #get the absolute path of the directory containing this file
    project_root = Path(__file__).resolve().parent
    #build a path over to the results folder
    results_dir = project_root / "data" / "results"
    #create the directory?
    results_dir.mkdir(parents=True, exist_ok=True)
    #file we'll write the results to
    output_csv = results_dir / "grid_size.csv"

    #input parameter grid. Leaving off grid size in the uncommented version, as we will instead input a .map file to the test suite.
    parameter_grid = {
        'pct_obs': [0.1],
        'pct_agent': [.5],
        'pct_tasked': [0.5],
        'pct_station': [0.5], 
        'pct_pivot': [0.05]
    }
    g_size = [4,6,8,10,12,14,16,18,20,22,26,28]
    #parameter_grid = {'g_size': [5], 'pct_obs': [0.15], 'pct_agent': [.85], 'pct_tasked': [0.70], 'pct_station': [0.99],  'pct_pivot': [0.05]}
    

    with open(output_csv, mode='w', newline='') as csv_file:
        writer = csv.writer(csv_file)
        
        # Write CSV Header 
        writer.writerow([
            "Grid Size",  "Obstacle%", "Agent%", "Tasked%", "Station%", "Pivot%", "Instance #",
            "LB", "LB Time",
            "Full Anon Status", "Full Anon Makespan", "Full Anon Time"
        ])
        
        #generate PS-MAPF instances for each combination of the parameter grid, loop through them
        for config, instances in generate_test_suite(parameter_grid=parameter_grid, grid_size = g_size, map_path = None, instances_per_config=5):
            print("\n==================================================")
            print(f"Testing Config: Grid Size={config['g_size']}, Agent%={config['pct_agent']}, Tasked%={config['pct_tasked']}")
            print("==================================================")
            
            for idx, inst in enumerate(instances, start=1):
                print(f"  -> Running Instance {idx}/{len(instances)}...")

                # visualize_instance(inst, config['g_size'],config['g_size'])
                # return

                #calculate upper and lower bounds
                lower_bound_T, lower_bound_time  = get_lower_bound(inst) 
                print(f"     Lower Bound: {lower_bound_T} (Calculated in {lower_bound_time:.4f}s)")

                # upper_bound_T, upper_bound_time = get_upper_bound(inst) 
                # print(f"     Upper Bound: {upper_bound_T} (Calculated in {upper_bound_time:.4f}s)")
                
                # #solve instances
                # print("    Running Iterative Search / Base Formulation...")
                # base_status, base_T, base_time = makespan_solver_with_timeout(inst, "base", lower_bound_T)

                # print("    Running Iterative Search / Anonymized Untasked Formulation...")
                # anon_status, anon_untasked_T, anon_untasked_time = makespan_solver_with_timeout(inst, "untasked-anon", lower_bound_T)

                print("    Running Iterative Search / Fully Anonymized Formulation...")
                full_status, full_T, full_time = makespan_solver_with_timeout(inst, "fully-anon", lower_bound_T)

                #logging data
                # writer.writerow([
                #     g_size, config['pct_obs'], config['pct_agent'], config['pct_tasked'], 
                #     config['pct_station'], config['pct_pivot'], idx,
                #     lower_bound_T, lower_bound_time,
                #     upper_bound_T, upper_bound_time,
                #     base_status, base_T, base_time,
                #     anon_untasked_status, anon_untasked_T, anon_untasked_time,
                #     full_status, full_T, full_time
                # ])
                writer.writerow([
                    config['g_size'], config['pct_obs'], config['pct_agent'], config['pct_tasked'], 
                    config['pct_station'], config['pct_pivot'], idx,
                    lower_bound_T, lower_bound_time,
                    full_status, full_T, full_time
                ])
            

                
                csv_file.flush()


if __name__ == "__main__":
    run_map_benchmarks()
    #run_random_benchmarks()