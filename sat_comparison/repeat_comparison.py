"""New optional runner; does not modify the original experiment scripts or CSVs.
Generate fresh instances with the nominal parameter settings in the archived CSVs.
The original generation seed and individual historical instances are unavailable.
"""
import argparse
import csv
import json
import random
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sweep', choices=['agents', 'tasked'], required=True)
    p.add_argument('--output', type=Path, required=True, help='New directory for generated instances and results')
    p.add_argument('--seed', type=int, default=42, help='New seed, not the historical seed')
    p.add_argument('--count', type=int, default=5)
    p.add_argument('--timeout', type=float, default=60)
    p.add_argument('--models', nargs='+', choices=['base','untasked-anon','fully-anon'], default=['base','untasked-anon','fully-anon'])
    args = p.parse_args()
    if args.count < 1 or args.timeout <= 0 or len(set(args.models)) != len(args.models):
        p.error('Positive count and timeout, and distinct models are required')
    from ps_mapf.generator import generate_test_suite
    from ps_mapf.solvers.lower import get_lower_bound
    from ps_mapf.solvers.sat import makespan_solver_with_timeout
    import importlib.metadata
    random.seed(args.seed)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / 'instances').mkdir()
    densities = [i / 10 for i in range(1, 10 if args.sweep == 'agents' else 11)]
    grid = {'pct_obs':[0.1], 'pct_agent':densities if args.sweep=='agents' else [0.5], 'pct_tasked':densities if args.sweep=='tasked' else [0.5], 'pct_station':[0.1], 'pct_pivot':[0.05]}
    (out/'run_config.json').write_text(json.dumps({'sweep':args.sweep,'seed':args.seed,'count':args.count,'timeout':args.timeout,'models':args.models,'grid':grid,'ortools':importlib.metadata.version('ortools'),'python':sys.version}, indent=2))
    with (out / 'results.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['Map File','Obstacle%','Agent%','Tasked%','Station%','Pivot%','Instance #','LB','LB Time'] + [f'{m} {x}' for m in args.models for x in ('Status','Makespan','Time')])
        for k, (config, instances) in enumerate(generate_test_suite(grid, map_path=str(ROOT/'data/maps/empty-8-8.map'), instances_per_config=args.count)):
            if len(instances) != args.count:
                print(f'Warning: configuration {config} generated {len(instances)}/{args.count} instances', file=sys.stderr)
            for i, inst in enumerate(instances, 1):
                (out/'instances'/f'config_{k:02d}_instance_{i:02d}.json').write_text(json.dumps(vars(inst), default=lambda x: sorted(x) if isinstance(x,set) else str(x), indent=2))
                lb, lb_time = get_lower_bound(inst)
                row = ['data/maps/empty-8-8.map',config['pct_obs'],config['pct_agent'],config['pct_tasked'],config['pct_station'],config['pct_pivot'],i,lb,lb_time]
                for model in args.models:
                    result = makespan_solver_with_timeout(inst,model,lb,args.timeout)
                    if result is None:
                        raise RuntimeError(f'Solver exited without a result: config {k}, instance {i}, model {model}')
                    row.extend(result)
                writer.writerow(row)
                f.flush()


if __name__ == '__main__':
    main()
