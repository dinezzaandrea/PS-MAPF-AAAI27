#!/usr/bin/python
"""
bounds.py
Computation of the theoretical Lower Bound (Makespan) for PS-MAPF instances.
"""

from collections import deque
import time

def get_shortest_distances(instance, sources, targets):
    """
    Computes the shortest Manhattan/BFS distance from each source to the nearest target
    using a multi-source backward BFS (on the boolean grid).

    Args:
        instance (Instance): Loaded PS-MAPF instance.
        sources (list of tuples): List of source coordinates (r, c).
        targets (list of tuples): List of target coordinates (r, c).

    Returns:
        list of int: Shortest distance for each source in 'sources'.
    """
    grid = instance.map_data.grid
    rows, cols = instance.map_data.rows, instance.map_data.columns

    # Initialize distances to infinity
    distances = {}
    queue = deque()

    # Targets start at distance 0
    for r, c in targets:
        distances[(r, c)] = 0
        queue.append((r, c))

    directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]

    # Backward BFS
    while queue:
        curr_r, curr_c = queue.popleft()
        curr_dist = distances[(curr_r, curr_c)]

        for dr, dc in directions:
            nr, nc = curr_r + dr, curr_c + dc
            if 0 <= nr < rows and 0 <= nc < cols and not grid[nr][nc]:
                if (nr, nc) not in distances:
                    distances[(nr, nc)] = curr_dist + 1
                    queue.append((nr, nc))

    # Return distances for the requested nodes (inf if unreachable)
    return [distances.get(s, float('inf')) for s in sources]


def get_lower_bound(instance):
    """
    Computes the Lower Bound for the Makespan in a PS-MAPF instance:
    1. Inductive saturation sequence of Pivots for Tasked agents.
    2. Addition of the shortest distance from Pivot -> Station.

    Returns:
        tuple: (lower_bound_makespan (int), computation_time (float))
    """
    start_time = time.perf_counter()

    if not instance.starts_tasked or not instance.pivots or not instance.stations:
        return 0, time.perf_counter() - start_time

    # 1. Distances from each Tasked start to the nearest Pivot
    tasked_pivot_dists = get_shortest_distances(instance, instance.starts_tasked, instance.pivots)
    tasked_dists = sorted(tasked_pivot_dists)

    num_pivots = len(instance.pivots)
    lb_pivot = []

    # Construct the inductive sequence for Pivot arrival times
    for i, d in enumerate(tasked_dists):
        if d == float('inf'):
            # If any tasked agent cannot reach a pivot, the LB is infinite (-1)
            return -1, time.perf_counter() - start_time

        if i < num_pivots:
            lb_pivot.append(d)
        else:
            lb_pivot.append(max(d, lb_pivot[i - num_pivots] + 1))

    pivot_bound = lb_pivot[-1] if lb_pivot else 0

    # 2. Absolute shortest distance between any Pivot and any Station
    pivot_station_dists = get_shortest_distances(instance, instance.pivots, instance.stations)
    min_pivot_station = min(pivot_station_dists, default=0)

    if min_pivot_station == float('inf'):
        return -1, time.perf_counter() - start_time

    total_lb = pivot_bound + min_pivot_station
    return int(total_lb), time.perf_counter() - start_time
