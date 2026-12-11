# OPT: SAT-based makespan-optimal solver

The native C++ implementation and all Python CP-SAT formulations are located
in `src/ps_mapf/solvers/`. The native solver implements the fully anonymized
encoding; `sat.py` contains the direct (`base`), partially anonymized
(`untasked-anon`), and fully anonymized (`fully-anon`) encodings.

The two pipelines use different instance representations. The Python generator,
instance class, lower bound and historical feasibility filter are preserved here.
The root CMake configuration builds the shared C++ source.

## Encoding comparison

The 11 December 2026 encoding comparison, including all 140 saved
instances, 280 result rows, configurations and solver logs, is available in
[`data/ablation/`](data/ablation/README.md). Python 3.11.5 and OR-Tools
9.15.6755 were used; see the archived metadata for the exact protocol.

For a separate Python 3.11 environment, install the recorded ablation dependencies from the repository root:

```sh
python -m pip install -r opt/requirements-ablation.txt
```

The new runner uses the original direct and fully anonymized constructors,
a common lower bound, a fixed seed per instance, and a 60-second wall-clock
limit per encoding (including model construction). It filters instances using
both the historical filter and the paper-based checker, requires connectivity,
and saves each instance, parameters, logs and results. The earlier exploratory encoding comparisons have been superseded by these
fully archived runs; the original instances and seed were not retained.

From the root, run one instance:

```sh
python opt/run_ablation.py --size 8 --task 0 --workers 8 --timeout 60 \
  --output opt/runs/local
```

Task IDs 0–44 cover agent densities 10–90%, and IDs 45–94 cover tasked ratios
10–100%, five instances per configuration. `--size 16` selects 16×16 grids.

### SLURM

Activate an environment with the dependencies on the compute nodes (or set
`PS_MAPF_ENV_SETUP` to a shell script that initializes it). From `opt/`:

```sh
mkdir -p logs runs
sbatch --array=0-94%8 ablation.sh
sbatch --array=0-44%4 --mem=32GB --export=ALL,GRID_SIZE=16 ablation.sh
python collect.py runs/JOBID --expected 95
```

Use `--expected 45` for the second array. The submitted script uses the
SLURM partition `cpu-short`; adapt it to the local cluster. The direct model
may be memory-intensive on dense 16×16 grids. Missing rows and errors are
reported separately from timeouts.

## Additional scripts

`repeat_comparison.py` supports all three Python encodings and uses the
historical generator/filter. It writes fresh instances and outputs to a new
folder. `main.py` is the original experimental driver, configured for a
pivot-density sweep using the native solver; it writes new CSVs to `data/results/`.
Run it from `opt/` with `PYTHONPATH=src` and a native executable at
`build/mapf_solver` (from `opt/`, build with `cmake -S .. -B build`).

The original exploratory data and plotters are not part of this release.
The root `test1.csv`–`test6.csv` datasets remain the reference measurements
for the main paper and supplementary experiments.
