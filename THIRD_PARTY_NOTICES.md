# Third-party materials and dependencies

The proposed MIT license in `LICENSE` applies to the project's original software
and associated documentation only, subject to confirmation of the rights holders.
It does not relicense third-party benchmark data, dependency packages, paper text,
or experimental datasets.

## Moving AI benchmarks

This repository includes maps from the Moving AI Lab MAPF benchmark collection
(e.g., `empty-*`, `random-*`, `random512-*`, and `warehouse-*` maps; confirm the
provenance of each map before release). The source site makes its benchmark data
available under the Open Data Commons Attribution License (ODC-By 1.0):

- Source: https://www.movingai.com/benchmarks/mapf.html
- License: https://opendatacommons.org/licenses/by/1-0/
- Citation: R. Stern et al., *Multi-Agent Pathfinding: Definitions, Variants,
  and Benchmarks*, SoCS 2019; N. R. Sturtevant, *Benchmarks for Grid-Based
  Pathfinding*, IEEE Transactions on Computational Intelligence and AI in Games,
  2012 (see the source site for the appropriate attribution).

Generated PS-MAPF scenarios, custom maps and historical result CSV files are
included for reproducibility. Their redistribution rights and any separate data
license must be confirmed by the authors/institutions before public release;
where derived from Moving AI data, preserve the original attribution.

## External dependencies (not bundled)

- Google OR-Tools (Apache-2.0): https://github.com/google/or-tools
- JSON for Modern C++ / nlohmann/json (MIT): https://github.com/nlohmann/json
- NumPy, SciPy, matplotlib, pandas, seaborn: installed from their upstream
  Python packages, subject to their own licenses.
