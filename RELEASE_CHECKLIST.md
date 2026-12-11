# Maintainer checklist (private release candidate)

This package preserves the supplied experiment CSVs and all supplied maps/scenarios.
It is intended for a private GitHub repository until the following are resolved.

- [ ] Obtain rights-holder/institutional approval for MIT code publication and replace the holder placeholder in `LICENSE`.
- [ ] Confirm the provenance and redistribution terms of maps/scenarios/results; retain the Moving AI attribution and choose a separate license for original data if appropriate.
- [x] Add all three Python SAT implementations, generator, comparison logs and instructions in `sat_comparison/`. Original generated instances and seed were not retained.
- [ ] Verify the new optional runner and Python OR-Tools environment; confirm the historical comparison protocol with Mihir.
- [ ] Confirm original OR-Tools version/compiler/platform and test the CMake build with actual C++ dependencies. The native solver could not be built here because the C++ dependencies are absent.
- [ ] Review the replacement decision routine in `feasibility.py`, which follows Theorem 2 (pivot-adapted configurations and effective distance). All 8 regression tests, 5,254 exhaustive small-grid checks, and 1,360 recorded instances pass. Historical CSVs were not rerun; new timings may differ.
- [ ] Use spatial, not spatio-temporal, terminology for LC/MC; check whether the historical ordering also counted edges (the supplied options 6 and 7 count vertex frequencies).
- [ ] Use `test6_recorded_benchmarks.csv` for the recorded subset. All 70 recorded cases have maps and scenarios; the original benchmark list is retained for provenance. No recovery of unrecorded maps is necessary for replay.
- [ ] Test native SAT and rerun BA/PPP on representative instances beyond the smoke case; verify the full suite as appropriate.
- [ ] Add the actual repository URL to the AAAI source and arXiv v2; publish a versioned GitHub release after solver validation and metadata are in place.
- [ ] Remove or update this private checklist and release-candidate caveats in README after validation. Update the citation once the proceedings DOI is assigned.

## Unrecorded test6 cases (not needed to replay results)

| Scenario | Missing map |
|---|---|
| `benchmark_201.scen` | `custom_16x16_3eec54d1.map` |
| `benchmark_202.scen` | `custom_16x16_89fc6d33.map` |
| `benchmark_203.scen` | `custom_16x16_6739a7dd.map` |
| `benchmark_204.scen` | `custom_16x16_6b21dde8.map` |
| `benchmark_205.scen` | `custom_16x16_b85a8435.map` |
| `benchmark_206.scen` | `custom_16x16_c2629348.map` |
| `benchmark_207.scen` | `custom_16x16_5c12b79e.map` |
| `benchmark_208.scen` | `custom_16x16_ad671f7a.map` |
| `benchmark_209.scen` | `custom_16x16_ae313788.map` |
| `benchmark_210.scen` | `custom_16x16_5ce0fe90.map` |
