# SAT formulation comparison

This directory preserves the source and recorded data received in `Experiments.zip`.
The original Python/C++ solver implementations, generator, feasibility adapter,
`main.py`, CMake file, plots and CSVs are unmodified. Build products and macOS
metadata were omitted. The parent repository contains the paper-based feasibility
checker and the separate BA/PPP experimental pipeline. Do not mix the two packages'
instance classes or feasibility checks: the comparison archive retains its historical
filter for provenance (it is not claimed to implement the paper's theorem exactly).

## Historical data

- `data/results/formulations_agents.csv`: 45 runs (9 densities, 5 instances each).
- `data/results/formulations_tasked.csv`: 50 runs (10 ratios, 5 instances each).
- Both use the empty 8x8 base map, 10% randomly added obstacles, nominal station
  density 10% and pivot density 5%. The other density is fixed at 50%.
  The supplied generator raises the number of stations to at least the number of
  agents (integer rounding applies).
- The agent-density sweep records 31/45 direct, 43/45 partially anonymized,
  and 44/45 fully anonymized successes; at 80% and 90%, direct solves 0/10 and
  fully anonymized 10/10. The tasked-ratio sweep records 36/50, 40/50 and 46/50.
- The original generated instances and original random seed were not retained.
  The CSVs allow exact reanalysis of reported measurements, not exact instance
  replay. The nominal 60 s Python timeout is implemented by process termination;
  measured time includes overhead. Original OR-Tools version remains unconfirmed.

## Installation and optional new runs

From the repository root, activate the Python environment described in the main
README and run `python -m pip install -r sat_comparison/requirements.txt`.
The original `sat.py` implements all three models in Python CP-SAT; no C++ build
is required for the formulation comparison. The C++ file here is fully anonymized
only. The supplied CMake file is preserved for provenance and uses machine-specific
Homebrew paths. The root repository contains independent C++ build instructions.

The archived `main.py` is configured for other sweeps and can overwrite historical
CSV files; do not run it in place if you want to preserve those files.

A new optional runner (`repeat_comparison.py`) uses the original generator and
solver functions and stores fresh instances as JSON and results in a new directory.
It does not reconstruct the lost historical instances. For example, from root:

```sh
python sat_comparison/repeat_comparison.py --sweep agents --seed 42 \
    --models base fully-anon --output reproduced_sat_agents
python sat_comparison/repeat_comparison.py --sweep tasked --seed 42 \
    --output reproduced_sat_tasked
```

The new runner was syntax-checked and its CLI checked, but not executed with CP-SAT
in the packaging environment because Python OR-Tools is unavailable there. Confirm
both the runner and solver environment before claiming reproduction. The supplied
original scripts are unchanged.

## Replot the historical comparison

Run from the root (the plotter writes images in the historical result directory;
use a copy if you want to preserve the original PNGs):

```sh
cd sat_comparison/data/results
MPLBACKEND=Agg python -c 'from visualizer import plot_formulations; plot_formulations("formulations_agents.csv", "Agent%"); plot_formulations("formulations_tasked.csv", "Tasked%")'
```
