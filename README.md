# PS-MAPF

Reference implementation and experimental instances for **Pivot-and-Station
Multi-Agent Path Finding: Solvability, Complexity, and Algorithms**, accepted
at AAAI-27.

Andrea Di Nezza*, Mihir Patel*, Fabio Fagnani, Sara Bernardini  
*Equal contribution.

[Extended paper (arXiv:2608.24585)](https://arxiv.org/abs/2608.24585)

## Problem and solvers

In PS-MAPF, tasked agents must visit at least one of a set of interchangeable
pivots. All agents, including untasked ones, must finish at distinct anonymous
stations while avoiding vertex and swapping conflicts.

| Solver | Implementation |
| --- | --- |
| BA | `independent.py` — constructive baseline |
| PPP | `pivot_prioritized.py` — prioritized pivot routing and anonymous maximum-flow station assignment |
| OPT | `src/ps_mapf/solvers/solver.cpp` — fully anonymized makespan-optimal CP-SAT formulation |

PPP supports the priority orders `SH`, `LH`, `RND` (seed 42), `LC`, and `MC`.
The three original Python SAT formulations (direct, partially anonymized and fully
anonymized), comparison CSVs, generator and scripts are included in
[`sat_comparison/`](sat_comparison/ARCHIVE_NOTES.md). They are kept separate from
the BA/PPP benchmark pipeline to preserve the original interfaces and code.

## Installation

Run commands from the repository root. A virtual environment is recommended.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows, activate with `.venv\Scripts\activate` instead.
The Python BA and PPP solvers do not require the C++ SAT executable.

### Build the C++ SAT solver

Install a C++17-or-newer compiler, CMake (3.18+), Google OR-Tools **C++**
(with its CMake package configuration), and nlohmann/json. Installing the
Python `ortools` package alone is not sufficient. See the upstream
[OR-Tools C++ installation guide](https://developers.google.com/optimization/install/cpp)
and [nlohmann/json CMake instructions](https://json.nlohmann.me/integration/cmake/).

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release --parallel
```

If CMake cannot locate the dependencies, point it to their installation prefixes:

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_PREFIX_PATH="/path/to/ortools;/path/to/nlohmann-json"
cmake --build build --config Release --parallel
```

Alternatively specify `ortools_DIR` and `nlohmann_json_DIR` (directories containing
those packages' CMake configuration files). The build must produce
`build/mapf_solver` (`build/mapf_solver.exe` on Windows), as expected by the
Python experiment runner. The exact OR-Tools version used for the original
experiments has not been recovered; this CMake configuration has not been
verified against an installed OR-Tools C++ distribution in the packaging
environment.

## Quick start

```sh
python run_experiment.py --scen_csv test1_benchmarks.csv --target-solvers SH LH RND LC MC --results reproduced_test1_ppp.csv
```

Use a new output file for each run: the runner appends to existing CSVs.
Do not overwrite the supplied historical `test*.csv` files. Run one experiment
at a time per working directory (the runner uses a shared temporary JSON file).

## Reproducing experiments

The actual maps and scenarios are included, so no instance generator is needed
to replay the recorded instances. `testN_benchmarks.csv` lists scenario names;
`testN.csv` contains the corresponding historical results. `scen_metadata.csv`
records experiment parameters. Agent-type codes are `1` for tasked and `0` for
untasked agents. The runner defaults to `maps/` and `scens/`.

| Set | Content | Example solver selection |
| --- | --- | --- |
| test1 | Agent density; 360 solvable random instances without enforcing well-formedness | OPT SH LH RND LC MC |
| test2 | Pivot density | OPT SH LH RND LC MC |
| test3 | Large-map benchmarks; 600 instances | BA SH LH RND LC MC |
| test4 | Grid size | OPT |
| test5 | Obstacle density | OPT |
| test6 | Station density | OPT (70 recorded rows; use `test6_recorded_benchmarks.csv`) |

For example:

```sh
python run_experiment.py --scen_csv test1_benchmarks.csv \
  --target-solvers OPT SH LH RND LC MC --timeout 60 --no-flowtime \
  --results reproduced_test1.csv
python run_experiment.py --scen_csv test3_benchmarks.csv \
  --target-solvers BA SH LH RND LC MC --results reproduced_test3.csv
```

`--timeout` controls the native SAT solver; it does not impose a timeout on BA
or PPP. The current native solver uses a global watchdog with a one-second
buffer, in addition to the CP-SAT budget. Historical measurements were produced
with a budget checked during the search, so some recorded SAT times exceed
60 s. A timeout does not imply that an instance is unsolvable. In test1, the
nominal station density is 0.1 and the effective density is
`max(Station%, Agent%)`; all 360 instances are solvable. The archived results
record SH solving 46/360 and SAT solving 214/360 instances.

The SAT executable currently reports status, makespan, and runtime, but does
not export individual paths or flowtime. The Python runner records `-1` for
SAT flowtime and validates the paths returned by BA and PPP.

### Analysis and figures

```sh
python analyze.py
python 'visualize SM.py'
```

The analysis scripts read the original result CSVs and produce plots and
summary tables. For a headless environment, set `MPLBACKEND=Agg`.

**Dataset completeness note:** all scenario/map pairs listed by test1–test5
are present. Ten maps referenced by test6 (`benchmark_201.scen` through
`benchmark_210.scen`) are not included in the supplied archive and no rows for
these scenarios appear in `test6.csv`. See `RELEASE_CHECKLIST.md` for the exact
filenames. The archived results and original benchmark list are preserved unchanged. For test6, use `test6_recorded_benchmarks.csv` to replay exactly the 70 recorded instances; all their map/scenario files are present. The original list includes 10 unrecorded cases with missing maps and 3 duplicate entries. The actual recorded station densities are 0.4–0.9 (no 1.0 records).

## SAT formulation comparison (8 × 8 grids)

The historical CSVs and the original source code are under `sat_comparison/`.
The agent-density comparison has 45 observations and the tasked-ratio comparison
has 50, each with results for all three encodings. In the 80–90% agent-density
cases, direct solves 0/10 and fully anonymized solves 10/10. The original instances
were not saved; new random instances can be generated with the archived parameter
settings, but exact replay is not possible. See [comparison instructions and
provenance](sat_comparison/ARCHIVE_NOTES.md) for installation, replotting and a new
optional runner. This runner does not alter the original implementations or logs.

## Feasibility checker and release provenance

The release checker `check_ps_mapf_feasibility` implements the decision
procedure of Theorem 2 in the paper. It computes the bridge-condensation
forest, gathers the holes into one reachable pivot-adapted configuration
per pivot using legal single-agent slides, and tests the effective distance
of each tasked agent in that configuration. Agents already in a pivot's
2-edge-connected component are covered directly by Theorem 1. The original
grid topology helpers and their interface are unchanged; BA, PPP, and the
C++ SAT solver have not been edited. Disconnected grids are handled component
by component, with sufficient stations required in every occupied component.

Validation: eight regression tests and 5,254 exact small-grid reachability
comparisons pass. The checker accepts all 760 recorded random instances and
all 600 recorded large-map benchmark instances. The archived CSVs were not
regenerated: the current checker replaces the historical preliminary check,
so timings of new runs may differ. These tests are not a general validation
of BA, PPP or SAT, nor a substitute for the theoretical proof. The native
C++ build still requires verification.

Run the checker tests from the repository root:

```sh
python -m unittest tests.test_feasibility
python -m tests.check_small_grids
python -m tests.check_test1
```

The archived PPP options 6 and 7 use static vertex frequencies, without
time indices. Verify the precise LC/MC definition against the historical
implementation before publication, in particular whether edges are counted.

## Citation and licensing

Please cite the accompanying paper (see `CITATION.cff`). DOI and final
proceedings details will be added after publication.

The proposed license for original software is MIT; confirm and replace the
copyright holder placeholder in `LICENSE` before public release. Third-party
maps and dependencies retain their original licenses; see
`THIRD_PARTY_NOTICES.md` for data attribution and scope.
