# Encoding comparison (11 December 2026)

These are the new Lagrange runs, separate from the historical CSVs in
`../results/`. All per-instance files and merged CSVs are preserved verbatim;
`summary.csv` is derived from the merged CSVs. The `instances/task_NNN/`
directories contain the instance, seed and configuration, two result rows,
solver logs, and answer JSON files when produced. Answer JSONs record status
and makespan, not paths. Scheduler logs and the smoke test are not included.

| Grid | Sweep | Instances | Direct solved | Fully anonymized solved |
| --- | --- | ---: | ---: | ---: |
| 8×8 | Agent density | 45 | 30 | 42 |
| 8×8 | Tasked ratio | 50 | 38 | 47 |
| 16×16 | Agent density | 45 | 1 | 41 |

Job arrays 2522318 (8×8, tasks 0–94) and 2522320 (16×16, tasks 0–44)
used Python 3.11.5, OR-Tools 9.15.6755, eight CP-SAT workers and a 60 s
wall-clock timeout per encoding including subprocess startup and model
construction. The lower bound was computed once per instance, outside this
budget. Both models received the same instance and lower bound; model order
alternated by task parity. A small timeout overrun can occur during process
termination. The generator and filters are documented in `../../README.md`.
The archived runner differed from `../../run_ablation.py` only in the import
path of the identical paper-based feasibility checker. The SLURM submission
used cpu-short, 5 min per task, 10 GB for 8×8 and 32 GB for 16×16.

All 280 rows are present; all nonsolved runs were recorded as TIMEOUT.
For all 69 instances solved by both encodings, the recorded makespans agree.
This verifies consistency of the archived outputs, not an independent proof
of solver correctness. The original C++ experimental data are unchanged.

To replay a saved instance, from the repository root use the configuration
in its `config.json` (lower bound, seed, workers). For example on Linux:

```sh
D=opt/data/ablation/16x16/instances/task_000
# lb=8, seed=436000, workers=8 for this instance
PYTHONHASHSEED=0 timeout 60s python opt/run_ablation.py --solve \
  --instance "$D/instance.json" --model fully-anon --lb 8 \
  --seed 436000 --workers 8 --answer /tmp/ps-mapf-replay.json
```

Use a new answer path for each run. CP-SAT with multiple workers and an
external wall-clock limit need not reproduce identical timing or success
outcomes. For new generated instances use the public runner as documented.
