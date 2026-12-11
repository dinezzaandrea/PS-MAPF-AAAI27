"""Check all released test1 instances against the revised feasibility routine."""
import csv
from pathlib import Path
from instance import Instance
from feasibility import check_ps_mapf_feasibility


def main():
    root = Path(__file__).resolve().parents[1]
    with (root / 'test1_benchmarks.csv').open() as f:
        scenarios = [r['Scen File'] for r in csv.DictReader(f)]
    assert len(scenarios) == 360
    for scenario in scenarios:
        instance = Instance(root / 'maps', root / 'scens' / scenario)
        assert check_ps_mapf_feasibility(instance), scenario
    print(f"All {len(scenarios)} test1 instances classified as feasible.")


if __name__ == '__main__':
    main()
