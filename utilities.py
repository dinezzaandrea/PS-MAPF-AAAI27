#!/usr/bin/python
"""
Utilities for conflict detection, path validation, and MAPF/TAPF evaluation metrics.
Provides optimized BFS heuristics, kinematic conflict checks, and strict
PS-MAPF semantic validation.
"""
from collections import deque

# Global tuple for static lookup (North, East, South, West, Wait)
DIRECTIONS = ((-1, 0), (0, 1), (1, 0), (0, -1), (0, 0))

def move(loc, direction):
    """Applies a directional move to a location."""
    dr, dc = DIRECTIONS[direction]
    return (loc[0] + dr, loc[1] + dc)

def compute_heuristics(grid, goal):
    """
    Computes the minimum Manhattan distance from each free cell to the goal.
    Optimized to use BFS (O(V+E)) instead of Dijkstra since edge weights are uniform.
    """
    rows = len(grid)
    cols = len(grid[0])

    distances = {goal: 0}
    queue = deque([goal])

    # We only use the 4 cardinal directions for heuristics (indices 0 to 3)
    cardinal_dirs = DIRECTIONS[:4]

    while queue:
        r, c = queue.popleft()
        curr_dist = distances[(r, c)]

        for dr, dc in cardinal_dirs:
            nr, nc = r + dr, c + dc

            # Boundary and obstacle check
            if 0 <= nr < rows and 0 <= nc < cols and not grid[nr][nc]:
                if (nr, nc) not in distances:
                    distances[(nr, nc)] = curr_dist + 1
                    queue.append((nr, nc))

    return distances

# ==========================================
# CONFLICT DETECTION
# ==========================================

def check_vertex_conflicts(sigma, step_index=-1):
    """
    Audits a single timestep configuration for vertex conflicts (kinematic collisions).
    """
    seen_nodes = set()
    for agent_id, node in sigma.items():
        if node in seen_nodes:
            step_info = f" at step {step_index}" if step_index != -1 else ""
            raise RuntimeError(
                f"Kinematic Collision Error: Vertex conflict detected{step_info}: "
                f"Multiple agents sharing node {node}."
            )
        seen_nodes.add(node)

def check_swapping_conflicts(old_sigma, new_sigma, step_index=-1):
    """
    Audits edge crossings between two consecutive states to block symmetric swapping overlaps.
    """
    old_positions = {pos: agent_id for agent_id, pos in old_sigma.items()}

    for agent_id, new_node in new_sigma.items():
        if agent_id in old_sigma:
            old_node = old_sigma[agent_id]

            if old_node != new_node:
                if new_node in old_positions:
                    other_agent_id = old_positions[new_node]
                    if new_sigma.get(other_agent_id) == old_node:
                        step_info = f" at step {step_index}" if step_index != -1 else ""
                        raise RuntimeError(
                            f"Kinematic Collision Error: Swapping conflict detected{step_info}: "
                            f"Agent {agent_id} and {other_agent_id} swapped on edge ({old_node}, {new_node})."
                        )

def check_conflict(paths):
    """
    Comprehensive pipeline validator required by the main execution script.
    Checks for both vertex and edge collisions across the entire timespan.
    """
    if not paths:
        return False

    paths_dict = paths if isinstance(paths, dict) else {i: p for i, p in enumerate(paths)}
    if not paths_dict:
        return False

    max_timesteps = max(len(p) for p in paths_dict.values())

    global_steps = []
    for t in range(max_timesteps):
        step_sigma = {}
        for agent_id, path in paths_dict.items():
            idx = min(t, len(path) - 1)
            step_sigma[agent_id] = path[idx]
        global_steps.append(step_sigma)

    try:
        check_vertex_conflicts(global_steps[0], step_index=0)
        for t in range(1, len(global_steps)):
            check_swapping_conflicts(global_steps[t-1], global_steps[t], step_index=t)
            check_vertex_conflicts(global_steps[t], step_index=t)
        print("    [VALIDATION SUCCESS] Conflicts not found.")
        return True
    except RuntimeError as e:
        print(f"    [VALIDATION ERROR] {e}")
        return False

# ==========================================
# SEMANTIC PS-MAPF VALIDATION
# ==========================================

def check_solution(paths, instance):
    """
    Domain-specific validation for PS-MAPF semantics.
    Ensures:
      1. All agents begin at their assigned start location.
      2. All agents terminate at a valid station.
      3. Tasked agents physically traverse at least one pivot node.
    """
    if not paths:
        return False

    tasked_starts = instance.starts_tasked
    untasked_starts = instance.starts_untasked
    pivots_set = set(instance.pivots)
    stations_set = set(instance.stations)

    num_tasked = len(tasked_starts)

    paths_dict = paths if isinstance(paths, dict) else {i: p for i, p in enumerate(paths)}

    for agent_id, path in paths_dict.items():
        if not path:
            print(f"    [SEMANTIC ERROR] Agent {agent_id} has an empty path.")
            return False

        is_tasked = agent_id < num_tasked
        expected_start = tasked_starts[agent_id] if is_tasked else untasked_starts[agent_id - num_tasked]

        # 1. Start Location Check
        if path[0] != expected_start:
            print(f"    [SEMANTIC ERROR] Agent {agent_id} started at {path[0]}, expected {expected_start}.")
            return False

        # 2. End Location Check (Must be a Station)
        if path[-1] not in stations_set:
            print(f"    [SEMANTIC ERROR] Agent {agent_id} ended at {path[-1]}, which is not a recognized Station.")
            return False

        # 3. Pivot Visitation Check (Tasked only)
        if is_tasked:
            visited_pivots = [loc for loc in path if loc in pivots_set]
            if not visited_pivots:
                print(f"    [SEMANTIC ERROR] Tasked Agent {agent_id} failed to visit any Pivot.")
                return False

    print("    [SEMANTIC SUCCESS] All PS-MAPF trajectory rules perfectly respected.")
    return True

# ==========================================
# METRICS
# ==========================================

def get_makespan(paths):
    """Calculates standard global makespan."""
    if not paths:
        return 0
    paths_dict = paths if isinstance(paths, dict) else {i: p for i, p in enumerate(paths)}
    return max((len(path) - 1 for path in paths_dict.values() if path), default=0)

def get_flowtime(paths):
    """Calculates standard global flowtime (ignores trailing wait actions)."""
    if not paths:
        return 0
    paths_dict = paths if isinstance(paths, dict) else {i: p for i, p in enumerate(paths)}
    total_flowtime = 0

    for path in paths_dict.values():
        if not path:
            continue
        destination = path[-1]
        arrival = len(path) - 1
        for t in range(len(path) - 2, -1, -1):
            if path[t] == destination:
                arrival = t
            else:
                break
        total_flowtime += arrival

    return total_flowtime
