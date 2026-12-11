# PS-MAPF

Reference implementation of **Pivot-and-Station Multi-Agent Path Finding:
Solvability, Complexity, and Algorithms**, accepted at AAAI-27.

Andrea Di Nezza\*, Mihir Patel\*, David L. Fairbairn, Fabio Fagnani, Sara Bernardini

\* Equal contribution.

Politecnico di Torino (Di Nezza, Fagnani); University of Oxford (Patel, Bernardini); University of Durham (Fairbairn).

[Paper (arXiv:2608.24585)](https://arxiv.org/abs/2608.24585)

In PS-MAPF, tasked agents must visit a pivot, and all agents must end at distinct
anonymous stations, avoiding vertex and swapping conflicts.

## Algorithms

| Solver | Implementation |
| --- | --- |
| BA | `independent.py` — constructive baseline |
| PPP | `pivot_prioritized.py` — prioritized pivot routing and maximum-flow station assignment |
| OPT | [`opt/`](opt/) — makespan-optimal CP-SAT solver and encoding comparison |

PPP supports the priority orders SH, LH, RND, LC and MC. The feasibility
checker in `feasibility.py` implements the decision procedure of Theorem 2.

## Installation

From the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

BA and PPP run in Python. To build the native OPT solver, install a C++17-or-newer
compiler, CMake 3.18+, [OR-Tools C++](https://developers.google.com/optimization/install/cpp)
and [nlohmann/json](https://json.nlohmann.me/integration/cmake/). Then run:

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release --parallel
```

Set `CMAKE_PREFIX_PATH` (or `ortools_DIR` and `nlohmann_json_DIR`) if CMake
cannot find the dependencies. The executable is `build/mapf_solver`.
The Python package `ortools` alone is not sufficient for the native build.
For the Python encoding comparison, see [OPT instructions](opt/README.md).

## Experiments

The benchmark runner uses the supplied `maps/`, `scens/` and `scen_metadata.csv`.
The `testN_benchmarks.csv` files identify the scenarios and the corresponding
`testN.csv` files contain the recorded measurements.

| Dataset | Experiment | Solvers |
| --- | --- | --- |
| test1 | Agent density (360 feasible random instances) | OPT, PPP |
| test2 | Pivot density | OPT, PPP |
| test3 | Large-map benchmarks (600 instances) | BA, PPP |
| test4 | Grid size | OPT |
| test5 | Obstacle density | OPT |
| test6 | Station density | OPT |

Example commands (use new output filenames; the runner appends to CSVs):

```sh
python run_experiment.py --scen_csv test1_benchmarks.csv \
  --target-solvers OPT SH LH RND LC MC --timeout 60 --no-flowtime \
  --results reproduced_test1.csv
python run_experiment.py --scen_csv test3_benchmarks.csv \
  --target-solvers BA SH LH RND LC MC --results reproduced_test3.csv
```

Run only one benchmark process per working directory because the native
solver interface uses a shared temporary JSON file. The timeout option applies
to OPT, not BA or PPP. To replay test6, use `test6_recorded_benchmarks.csv`.

Recreate the figures and summary tables with:

```sh
python analyze.py
python 'visualize SM.py'
```

For the direct and anonymized SAT encodings, generation of new instances, and
comparison data, see [`opt/README.md`](opt/README.md).
For dataset coverage and differences between the released and historical
experimental code, see [Reproducibility notes](REPRODUCIBILITY.md).


## Citation

If you use this software or the accompanying experimental datasets in your
research, please cite our AAAI-27 paper using [`CITATION.cff`](CITATION.cff).

## License

- **Software:** The original source code and associated software documentation
  are released under the [MIT License](LICENSE).
- **Experimental data:** Original PS-MAPF instances, scenarios, and experimental
  results are released under the
  [Creative Commons Attribution 4.0 International License (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/),
  to the extent that the authors hold the relevant rights.
- **Third-party benchmarks:** Moving AI benchmark data retain their original
  [Open Data Commons Attribution License (ODC-BY 1.0)](https://opendatacommons.org/licenses/by/1-0/).

See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) for attribution and
additional information.

