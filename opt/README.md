# OPT: SAT-based makespan-optimal solver

The native C++ implementation and all Python CP-SAT formulations are located
in `src/ps_mapf/solvers/`. The native solver implements the fully anonymized
encoding; `sat.py` contains the direct (`base`), partially anonymized
(`untasked-anon`), and fully anonymized (`fully-anon`) encodings.

The two pipelines use different instance representations. The Python generator,
instance class, lower bound and historical feasibility filter are preserved here.
The root CMake configuration builds the shared C++ source.

## Historical encoding comparison

The CSVs in `data/results/` record 45 instances in the agent-density sweep
(`formulations_agents.csv`) and 50 in the tasked-ratio sweep
(`formulations_tasked.csv`), with five instances per configuration. Both use an
8×8 base grid, 10% obstacles, nominal station density 10% (raised to the agent
count as needed), pivot density 5%, and a nominal 60 s timeout. The other
swept parameter is fixed at 50%.

The direct encoding solves 31/45 and the fully anonymized encoding 44/45 in the
agent-density sweep; at 80–90% density they solve 0/10 and 10/10 respectively.
The original generated instances and random seed were not retained, so these
CSV measurements can be reanalyzed but the exact historical instances cannot
be replayed. The original OR-Tools version is unconfirmed.

## New experiments

The completed 11 December 2026 encoding comparison, including all 140 saved
instances, 280 result rows, configurations and solver logs, is available in
[`data/ablation/`](data/ablation/README.md). Python 3.11.5 and OR-Tools
9.15.6755 were used; see the archived metadata for the exact protocol.

Install the Python dependencies from the repository root:

```sh
python -m pip install -r opt/requirements.txt
```

The new runner uses the original direct and fully anonymized constructors,
a common lower bound, a fixed seed per instance, and a 60-second wall-clock
limit per encoding (including model construction). It filters instances using
both the historical filter and the paper-based checker, requires connectivity,
and saves each instance, parameters, logs and results. The new protocol is
not an exact replay of the historical experiments.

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

## Archived scripts and data

`repeat_comparison.py` supports all three Python encodings and uses the
historical generator/filter. It writes fresh instances and outputs to a new
folder. `main.py` is the original experimental driver, configured for a
pivot-density sweep using the native solver; it can overwrite archived results.
Run it only in a working copy with `PYTHONPATH=src` and a native executable at
`build/mapf_solver` (from `opt/`, build with `cmake -S .. -B build`).

The historical CSVs, plots and plotters are preserved in `data/results/` and
`data/results2/`. The latter contains additional original benchmark logs, not
replacement files for the root benchmark results. The old machine-specific
build files and original instructions are retained as reference in `legacy/`.

To regenerate the historical comparison figures, work on a copy of the
results directory and run:

```sh
MPLBACKEND=Agg python -c 'from visualizer import plot_formulations; plot_formulations("formulations_agents.csv", "Agent%"); plot_formulations("formulations_tasked.csv", "Tasked%")'
```
