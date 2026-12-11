"""Independent runner; the supplied SAT model constructors are unchanged."""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
import time
from types import SimpleNamespace
from importlib.metadata import version

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
from ps_mapf.generator import create_map_based_instance
from ps_mapf.solvers.feasibility import check_feasibility_adapter
from ps_mapf.solvers.lower import get_lower_bound
from ps_mapf.instance import PS_MAPF_Instance
sys.path.insert(0, str(ROOT.parent))
from feasibility import check_ps_mapf_feasibility


def parameters(task):
    if not 0 <= task < 95:
        raise ValueError('task must be 0..94')
    if task < 45:
        return 'agents', (task // 5 + 1)/10, .5, task % 5 + 1
    task -= 45
    return 'tasked', .5, (task // 5 + 1)/10, task % 5 + 1


def connected(inst):
    seen = {inst.vertices[0]}
    todo = list(seen)
    while todo:
        for v in inst.adjacency_list[todo.pop()]:
            if v not in seen:
                seen.add(v)
                todo.append(v)
    return len(seen) == len(inst.vertices)


def paper_check(inst, size):
    free = set(inst.vertices)
    coord = lambda v: divmod(v, size)
    grid = [[r*size+c not in free for c in range(size)] for r in range(size)]
    adapter = SimpleNamespace(map_data=SimpleNamespace(rows=size, columns=size, grid=grid),
        starts_tasked=[coord(inst.origins[a]) for a in inst.tasked_agents],
        all_starts=[coord(v) for v in inst.origins.values()],
        stations=[coord(v) for v in inst.stations], pivots=[coord(v) for v in inst.pivots])
    return check_ps_mapf_feasibility(adapter)


def generate(size, task):
    sweep, agent, tasked, rep = parameters(task)
    seed = 420000 + 1000*size + task
    random.seed(seed)
    for attempts in range(1, 1001):
        inst = create_map_based_instance(str(ROOT/'data/maps'/f'empty-{size}-{size}.map'), .1, agent, tasked, .1, .05)
        if inst is not None and connected(inst) and check_feasibility_adapter(inst) and paper_check(inst, size):
            return inst, dict(grid_size=size, sweep=sweep, task=task, replicate=rep, seed=seed,
                obstacle_density=.1, agent_density=agent, tasked_ratio=tasked, nominal_station_density=.1,
                pivot_density=.05, attempts=attempts, vertices=len(inst.vertices), agents=len(inst.agents),
                tasked_agents=len(inst.tasked_agents), stations=len(inst.stations), pivots=len(inst.pivots))
    raise RuntimeError(f'No accepted instance after 1000 attempts: {size}, {task}')


def save_instance(inst, path):
    obj = dict(vertices=inst.vertices, adjacency_list=inst.adjacency_list, pivots=sorted(inst.pivots),
               stations=sorted(inst.stations), tasked_agents=sorted(inst.tasked_agents),
               untasked_agents=sorted(inst.untasked_agents), origins=inst.origins)
    path.write_text(json.dumps(obj, indent=2)+'\n')


def load_instance(path):
    d = json.loads(path.read_text())
    d['adjacency_list'] = {int(k): v for k,v in d['adjacency_list'].items()}
    return PS_MAPF_Instance(edges=None, **d)


def solve_worker(args):
    from ortools.sat.python import cp_model
    from ps_mapf.solvers.sat import create_base_model, create_fully_anon_model
    inst = load_instance(args.instance)
    construct = {'base':create_base_model, 'fully-anon':create_fully_anon_model}[args.model]
    t = args.lb
    while True:
        print(f'Testing T={t}', flush=True)
        model = construct(inst,t)
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = args.workers
        solver.parameters.random_seed = args.seed
        status = solver.Solve(model)
        if status in (cp_model.FEASIBLE,cp_model.OPTIMAL):
            args.answer.write_text(json.dumps({'status':'SOLVED','makespan':t}))
            return
        if status != cp_model.INFEASIBLE:
            args.answer.write_text(json.dumps({'status':solver.StatusName(status),'makespan':None}))
            return
        del model, solver
        t += 1


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--size',type=int,choices=[8,16],default=8)
    p.add_argument('--task',type=int,default=0)
    p.add_argument('--output',type=Path)
    p.add_argument('--timeout',type=float,default=60)
    p.add_argument('--workers',type=int,default=8)
    p.add_argument('--generate-only',action='store_true')
    p.add_argument('--solve',action='store_true',help=argparse.SUPPRESS)
    p.add_argument('--instance',type=Path)
    p.add_argument('--model',choices=['base','fully-anon'])
    p.add_argument('--lb',type=int)
    p.add_argument('--seed',type=int)
    p.add_argument('--answer',type=Path)
    args = p.parse_args()
    if args.solve:
        return solve_worker(args)
    if args.output is None or args.timeout <= 0 or args.workers < 1:
        p.error('output, positive timeout and positive workers required')
    inst, meta = generate(args.size,args.task)
    lb, lb_time = get_lower_bound(inst)
    assert math.isfinite(lb)
    out = args.output.resolve()/f'{args.size}x{args.size}'/f'task_{args.task:03d}'
    out.mkdir(parents=True,exist_ok=False)
    instance = out/'instance.json'
    save_instance(inst,instance)
    restored=load_instance(instance)
    assert restored.edges == inst.edges and restored.origins == inst.origins and restored.pivots == inst.pivots
    meta.update(lb=lb,lb_time=lb_time,timeout=args.timeout,workers=args.workers,
                python=platform.python_version(), host=platform.node(), slurm_job=os.getenv('SLURM_JOB_ID',''))
    (out/'config.json').write_text(json.dumps(meta,indent=2)+'\n')
    if args.generate_only:
        return
    meta['ortools']=version('ortools')
    (out/'config.json').write_text(json.dumps(meta,indent=2)+'\n')
    fieldnames=list(meta)+['model','status','makespan','runtime','returncode']
    with (out/'results.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fieldnames)
        w.writeheader(); f.flush()
        # Alternate order to avoid a consistent first-run advantage.
        models=['base','fully-anon'] if args.task % 2 == 0 else ['fully-anon','base']
        for model in models:
            answer=out/f'{model}.json'
            cmd=[sys.executable,str(Path(__file__).resolve()),'--solve','--instance',str(instance),
                 '--model',model,'--lb',str(lb),'--workers',str(args.workers),'--seed',str(meta['seed']), '--answer',str(answer)]
            start=time.monotonic(); rc=None
            with (out/f'{model}.log').open('w') as log:
                try:
                    cp=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=args.timeout,check=False)
                    rc=cp.returncode
                    result=json.loads(answer.read_text()) if rc==0 and answer.exists() else {'status':'ERROR','makespan':None}
                except subprocess.TimeoutExpired:
                    result={'status':'TIMEOUT','makespan':None}
            w.writerow(dict(meta,model=model,runtime=round(time.monotonic()-start,6),returncode=rc,**result)); f.flush()
            print(args.size,args.task,model,result,flush=True)

if __name__=='__main__':
    main()
