"""Exhaustive single-tasked-agent oracle on connected induced 2x3 grids.

Run from the root: python -m tests.check_small_grids (tests is a package).
The oracle enumerates legal simultaneous moves including rotations, rejecting
vertex and swapping conflicts. It does not depend on the effective-distance
implementation.
"""
import itertools
from types import SimpleNamespace
import numpy as np
from feasibility import check_ps_mapf_feasibility


def main():
    vertices = list(itertools.product(range(2), range(3)))
    checks = 0
    for mask in range(1, 1 << len(vertices)):
        cells = [v for j, v in enumerate(vertices) if mask & (1 << j)]
        adj = {u: [v for v in cells if abs(u[0]-v[0])+abs(u[1]-v[1]) <= 1] for u in cells}
        reach = {cells[0]}
        queue = [cells[0]]
        for u in queue:
            for v in adj[u]:
                if v not in reach:
                    reach.add(v)
                    queue.append(v)
        if len(reach) != len(cells):
            continue
        grid = np.ones((2, 3), dtype=bool)
        for v in cells:
            grid[v] = False
        for n in range(1, len(cells)+1):
            pending = {(s, tuple(sorted(o))) for s in cells
                       for o in itertools.combinations([x for x in cells if x != s], n-1)}
            while pending:
                state = pending.pop()
                component = {state}
                queue = [state]
                for s, others in queue:
                    old = (s,) + others
                    for new in itertools.product(*(adj[u] for u in old)):
                        if len(set(new)) != n:
                            continue
                        if any(old[i] == new[j] and old[j] == new[i]
                               for i in range(n) for j in range(i)):
                            continue
                        nxt = (new[0], tuple(sorted(new[1:])))
                        if nxt not in component:
                            component.add(nxt)
                            pending.discard(nxt)
                            queue.append(nxt)
                reachable = {s for s, _ in component}
                for s, others in component:
                    for p in cells:
                        inst = SimpleNamespace(map_data=SimpleNamespace(grid=grid, rows=2, columns=3),
                                               starts_tasked=[s], starts_untasked=list(others),
                                               all_starts=[s, *others], pivots=[p], stations=cells[:n])
                        assert check_ps_mapf_feasibility(inst) == (p in reachable), (cells, s, others, p)
                        checks += 1
    print(f"Passed {checks} exact reachability comparisons.")


if __name__ == '__main__':
    main()
