"""Merge a job array without silently counting missing/errors as timeouts."""
import argparse,csv,collections
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('run',type=Path);p.add_argument('--expected',type=int,default=95);a=p.parse_args()
rows=[]; fields=None
for path in sorted(a.run.glob('*x*/task_*/results.csv')):
    with path.open(newline='') as f:
        reader=csv.DictReader(f); fields=reader.fieldnames; rows.extend(reader)
if not rows: raise SystemExit('No result rows found')
keys=[(r['grid_size'],r['task'],r['model']) for r in rows]
if len(set(keys))!=len(keys): raise SystemExit('Duplicate result rows')
with (a.run/'merged.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
groups=collections.defaultdict(collections.Counter); pairs=collections.defaultdict(dict)
for r in rows:
    d=r['agent_density'] if r['sweep']=='agents' else r['tasked_ratio']
    groups[(r['grid_size'],r['sweep'],float(d),r['model'])][r['status']]+=1
    pairs[(r['grid_size'],r['task'])][r['model']]=r
print('grid sweep density model solved timeout other recorded')
for k,c in sorted(groups.items()): print(*k,c['SOLVED'],c['TIMEOUT'],sum(c.values())-c['SOLVED']-c['TIMEOUT'],sum(c.values()))
for k,pair in pairs.items():
    if len(pair)==2 and all(r['status']=='SOLVED' for r in pair.values()):
        if len({r['makespan'] for r in pair.values()})!=1: print('MAKESPAN MISMATCH', k)
print(f'Recorded {len(rows)} / {2*a.expected} model results. Missing: {2*a.expected-len(rows)}.')
print('CSV:',a.run/'merged.csv')
