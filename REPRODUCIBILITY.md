# Reproducibility

## Main experiments

All 1,360 recorded instances have their maps and scenarios in the repository.
For test6, `test6_recorded_benchmarks.csv` identifies the 70 recorded instances.
The original list `test6_benchmarks.csv` also includes three duplicate entries
and ten unrecorded scenarios (`benchmark_201.scen`–`benchmark_210.scen`) whose
maps are not present. The recorded station densities are 0.4–0.9.

In test1, the nominal station density is 0.1 and the actual number of stations
is at least the number of agents. All 360 instances are feasible; historical
results record SH solving 46 and OPT solving 214. LC and MC use static vertex
frequencies in the supplied implementation (options 6 and 7), not time-indexed
conflicts.

The native solver reports status, makespan and runtime, but does not export
individual paths or flowtime. The benchmark runner records -1 for OPT flowtime.
The native solver uses a watchdog with a one-second buffer in addition to the
CP-SAT budget. Historical measurements can exceed the nominal 60 s limit.

## Feasibility checker

The released checker implements Theorem 2 using pivot-adapted configurations
and effective distances. It replaces the preliminary decision routine; the
historical CSVs were not regenerated and new timings may differ. BA, PPP and
native OPT solver implementations are unchanged.

The checker was tested on eight regression cases, 5,254 exact small-grid
reachability comparisons and all 1,360 recorded instances. Run the supplied
checks from the root:

```sh
python -m unittest tests.test_feasibility
python -m tests.check_small_grids
python -m tests.check_test1
```

These checks concern the feasibility decision routine, not the completeness
or correctness of every solver implementation. The original C++ OR-Tools
version has not been recovered, and the portable CMake configuration has not
yet been verified against a native OR-Tools installation.

## SAT encoding comparison

The reference encoding comparison consists of 140 saved instances (280 model
results) generated on 11 December 2026. See [OPT](opt/README.md) and
[`opt/data/ablation/`](opt/data/ablation/README.md) for the protocol, inputs,
results and replay instructions. These runs supersede the exploratory SAT
comparison; the original generated instances and seed were not retained.
The six main benchmark datasets remain unchanged.
