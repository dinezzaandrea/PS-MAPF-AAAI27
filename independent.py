#!/usr/bin/python
"""
Independent Solver for PS-MAPF.
Direct adaptation of the existence algorithm architecture with grouping and topological decomposition.
Optimized with SciPy (C++ Max-Flow Backend) for Unitary Flows.
"""

import time
import copy
from collections import deque
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_flow

from base_solver import BaseSolver
from feasibility import get_topological_decomposition
from feasibility import check_ps_mapf_feasibility

# ============================================================================
# Data Structures and Support Utilities
# ============================================================================

class SubgraphHandler:
    """Wrapper to handle operations on dynamic subgraphs."""
    def __init__(self, map_data, valid_nodes=None):
        self.map_data = map_data
        self.rows = map_data.rows
        self.cols = map_data.columns
        self.grid = map_data.grid

        if valid_nodes is None:
            self.valid_nodes = set()
            for r in range(self.rows):
                for c in range(self.cols):
                    if not self.grid[r][c]:
                        self.valid_nodes.add((r, c))
        else:
            self.valid_nodes = set(valid_nodes)

        self.removed_nodes = set()
        self.removed_edges = set()
        self._path_cache = {}

        # --- PRE-CALCOLO ADIACENZE STATICHE ---
        self.static_adj = {}
        for node in self.valid_nodes:
            r, c = node
            neighbors = []
            for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                v = (r + dr, c + dc)
                if v in self.valid_nodes:
                    neighbors.append(v)
            self.static_adj[node] = neighbors

    def get_neighbors(self, u):
        # Utilizza il pre-calcolo per evitare elaborazioni e instanziazioni inutili
        return [
            v for v in self.static_adj.get(u, [])
            if v not in self.removed_nodes
            and (u, v) not in self.removed_edges
            and (v, u) not in self.removed_edges
        ]

    def shortest_path(self, u, v):
        if u not in self.valid_nodes or u in self.removed_nodes: return []
        if v not in self.valid_nodes or v in self.removed_nodes: return []
        if u == v: return [u]

        can_use_cache = not self.removed_nodes and not self.removed_edges
        if can_use_cache and (u, v) in self._path_cache:
            return self._path_cache[(u, v)]

        queue = deque([[u]])
        visited = {u}

        while queue:
            path = queue.popleft()
            curr = path[-1]
            for nxt in self.get_neighbors(curr):
                if nxt == v:
                    final_path = path + [nxt]
                    if can_use_cache:
                        self._path_cache[(u, v)] = final_path
                        self._path_cache[(v, u)] = final_path[::-1]
                    return final_path
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(path + [nxt])
        return []

    def shortest_path_length(self, u, v):
        p = self.shortest_path(u, v)
        return len(p) - 1 if p else -1

    def get_connected_components(self):
        visited = set()
        comps = []
        for node in self.valid_nodes:
            if node in visited or node in self.removed_nodes: continue
            comp = set()
            queue = deque([node])
            visited.add(node)
            while queue:
                curr = queue.popleft()
                comp.add(curr)
                for nxt in self.get_neighbors(curr):
                    if nxt not in visited:
                        visited.add(nxt)
                        queue.append(nxt)
            comps.append(comp)
        return comps

    def get_node_connected_component(self, node):
        if node not in self.valid_nodes or node in self.removed_nodes: return set()
        comp = set()
        queue = deque([node])
        visited = {node}
        while queue:
            curr = queue.popleft()
            comp.add(curr)
            for nxt in self.get_neighbors(curr):
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)
        return comp

    def remove_node(self, node):
        self.removed_nodes.add(node)

    def restore_node(self, node):
        self.removed_nodes.discard(node)


# ============================================================================
# Topological and Routing Functions
# ============================================================================

def set_difference(A, B, C=None):
    res = set(A) - set(B)
    if C is not None:
        res.discard(C)
    return res

def pad_motion_steps(motion_steps, sigma):
    padded_plan = []
    current_positions = copy.deepcopy(sigma)

    for step in motion_steps:
        full_step = copy.deepcopy(current_positions)
        for agent_id, new_node in step.items():
            full_step[agent_id] = new_node
            current_positions[agent_id] = new_node
        padded_plan.append(full_step)

    return padded_plan

def apply_motion(motion_steps, sigma):
    current_sigma = copy.deepcopy(sigma)

    for step_idx, step in enumerate(motion_steps):
        new_sigma = copy.deepcopy(current_sigma)
        for agent_id, new_node in step.items():
            new_sigma[agent_id] = new_node

        current_sigma = new_sigma
    return current_sigma

def rotate_cycle(C_nodes, sigma):
    next_node = {C_nodes[i]: C_nodes[(i + 1) % len(C_nodes)] for i in range(len(C_nodes))}
    partial_step = {}

    for agent_id, current_node in sigma.items():
        if current_node in next_node:
            partial_step[agent_id] = next_node[current_node]

    p = []
    if partial_step:
        p.append(partial_step)
    return p

def advance_path(G, x, y, sigma):
    moving_agent = None
    for aid, pos in sigma.items():
        if pos == x:
            moving_agent = aid
            break

    if moving_agent is None:
        raise ValueError("ADVANCE failed: No active agent detected at source node.")

    path = G.shortest_path(x, y)
    partial_plan = []
    for i in range(len(path) - 1):
        step = {moving_agent: path[i+1]}
        partial_plan.append(step)

    return pad_motion_steps(partial_plan, sigma)

def arouting(G, sigma, target_nodes):
    sources = [pos for aid, pos in sigma.items()]
    if all(s in target_nodes for s in sources):
        return []

    max_T = len(G.valid_nodes) * 2
    num_agents = len(sources)

    # Reverse BFS to calculate minimum distances
    min_dist_to_target = {}
    q = deque(target_nodes)
    for d in target_nodes:
        min_dist_to_target[d] = 0

    while q:
        u = q.popleft()
        for v in G.get_neighbors(u):
            if v not in min_dist_to_target:
                min_dist_to_target[v] = min_dist_to_target[u] + 1
                q.append(v)

    T_start = 1
    for s in sources:
        if s in min_dist_to_target:
            T_start = max(T_start, min_dist_to_target[s])
        else:
            raise RuntimeError("AROUTING failed: Unreachable target detected.")

    # --- SCIPY MAX-FLOW INITIALIZATION ---
    node_to_id = {'SOURCE': 0, 'SINK': 1}
    edges_u = []
    edges_v = []
    edges_c = []

    def get_id(node_tuple):
        if node_tuple not in node_to_id:
            node_to_id[node_tuple] = len(node_to_id)
        return node_to_id[node_tuple]

    def add_cap(u_tuple, v_tuple, cap=1):
        u = get_id(u_tuple)
        v = get_id(v_tuple)
        edges_u.append(u)
        edges_v.append(v)
        edges_c.append(cap)

    # Universal connection from source to initial positions
    for s in sources:
        add_cap("SOURCE", ("IN", s, 0), cap=1)

    def build_layer(t):
        for v in G.valid_nodes:
            add_cap(("IN", v, t), ("OUT", v, t), cap=1)
            if t > 0:
                add_cap(("OUT", v, t-1), ("IN", v, t), cap=1)  # Wait Action
                for u in G.get_neighbors(v):
                    if u < v:
                        e = (u, v)
                        e_in = ("EDGE_IN", e, t-1)
                        e_out = ("EDGE_OUT", e, t-1)

                        # u -> v
                        add_cap(("OUT", u, t-1), e_in, cap=1)
                        add_cap(e_out, ("IN", v, t), cap=1)

                        # v -> u
                        add_cap(("OUT", v, t-1), e_in, cap=1)
                        add_cap(e_out, ("IN", u, t), cap=1)

                        add_cap(e_in, e_out, cap=1)

    # Base graph construction up to T_start - 1
    for t in range(T_start):
        build_layer(t)

    for T in range(T_start, max_T + 1):
        # 1. Add nodes and edges for time layer T
        build_layer(T)

        # 2. Temporarily connect targets to the SINK
        base_len = len(edges_u)
        for d in target_nodes:
            add_cap(("OUT", d, T), "SINK", cap=1)

        # 3. Solve max flow via SciPy C++ Backend
        num_nodes = len(node_to_id)
        graph = csr_matrix((edges_c, (edges_u, edges_v)), shape=(num_nodes, num_nodes))
        res = maximum_flow(graph, 0, 1)

        print(f"        [Flow] T={T} | Total Flow: {res.flow_value}/{num_agents}", end="\r")

        # 4. Coverage verification
        if res.flow_value == num_agents:
            print() # Clean newline after progress bar
            flow_dok = res.flow.todok()
            motion_steps = []
            current_positions = copy.deepcopy(sigma)

            # Path reconstruction from flow matrix
            for t in range(T):
                step_dict = {}
                for agent_id, curr_node in current_positions.items():
                    out_node_id = node_to_id.get(("OUT", curr_node, t))
                    next_real_node = curr_node

                    if out_node_id is not None:
                        # Check Wait action
                        in_nxt_node_id = node_to_id.get(("IN", curr_node, t + 1))
                        if in_nxt_node_id is not None and flow_dok[out_node_id, in_nxt_node_id] > 0:
                            next_real_node = curr_node
                        else:
                            # Check Movement action via EDGE gadgets
                            for nxt_loc in G.get_neighbors(curr_node):
                                e = (curr_node, nxt_loc) if curr_node < nxt_loc else (nxt_loc, curr_node)

                                e_in_id = node_to_id.get(("EDGE_IN", e, t))
                                e_out_id = node_to_id.get(("EDGE_OUT", e, t))
                                in_target_id = node_to_id.get(("IN", nxt_loc, t + 1))

                                if e_in_id is not None and e_out_id is not None and in_target_id is not None:
                                    if flow_dok.get((out_node_id, e_in_id), 0) > 0 and flow_dok.get((e_out_id, in_target_id), 0) > 0:
                                        next_real_node = nxt_loc
                                        break

                    step_dict[agent_id] = next_real_node
                    current_positions[agent_id] = next_real_node
                motion_steps.append(step_dict)
            return motion_steps

        # 5. If coverage is insufficient, rollback temporary SINK connections by slicing arrays
        edges_u = edges_u[:base_len]
        edges_v = edges_v[:base_len]
        edges_c = edges_c[:base_len]

    raise RuntimeError(f"AROUTING failed: Unable to route agents within upper boundaries max_T={max_T}")

def clear_path(G, x, y, sigma):
    P = G.shortest_path(x, y)
    D = set(P) - {x}

    G_minus_x = SubgraphHandler(G.map_data, G.valid_nodes)
    G_minus_x.remove_node(x)
    C_y_nodes = G_minus_x.get_node_connected_component(y)

    C_y_subgraph = SubgraphHandler(G.map_data, C_y_nodes)
    sigma_Cy = {aid: pos for aid, pos in sigma.items() if pos in C_y_nodes}

    target_nodes = C_y_nodes - D
    pi_clear_partial = arouting(C_y_subgraph, sigma_Cy, target_nodes)
    return pad_motion_steps(pi_clear_partial, sigma)

def clear_branching(G, x, y, sigma):
    sigma_local = copy.deepcopy(sigma)
    pi_cb = []

    G_minus_x = SubgraphHandler(G.map_data, G.valid_nodes)
    G_minus_x.remove_node(x)
    C_y_nodes = G_minus_x.get_node_connected_component(y)

    e_global = len(G.valid_nodes) - len(sigma_local)
    h = min(len(C_y_nodes), e_global - 1)

    comps_with_holes = []
    for comp in G_minus_x.get_connected_components():
        agents_in_comp = sum(1 for pos in sigma_local.values() if pos in comp)
        if len(comp) - agents_in_comp > 0:
            comps_with_holes.append(comp)

    if len(comps_with_holes) < 2:
        raise RuntimeError("CLEARBRANCHING failed: Requires available hole allocations.")

    C_1_nodes, C_2_nodes = comps_with_holes[0], comps_with_holes[1]

    sigma_C_y = {aid: pos for aid, pos in sigma_local.items() if pos in C_y_nodes}

    if len(C_y_nodes) - len(sigma_C_y) >= h:
        subG_y = SubgraphHandler(G.map_data, C_y_nodes)
        targets = set(list(C_y_nodes)[:len(sigma_C_y)])
        pi_cb = pad_motion_steps(arouting(subG_y, sigma_C_y, targets), sigma_local)

    return pi_cb

def traverse_2ec(G, u, v, A_j_nodes, sigma):
    sigma_local = copy.deepcopy(sigma)
    pi_2ec = []

    subG = SubgraphHandler(G.map_data, A_j_nodes)
    path = subG.shortest_path(u, v)

    if not path and u != v:
        raise RuntimeError("TRAVERSE_2EC failed: Targeted path missing.")

    for i in range(len(path) - 1):
        x, y = path[i], path[i+1]

        subG.removed_edges.add((x, y))
        subG.removed_edges.add((y, x))
        alt_path = subG.shortest_path(y, x)
        subG.removed_edges.discard((x, y))
        subG.removed_edges.discard((y, x))

        if not alt_path:
            raise RuntimeError("TRAVERSE_2EC failed: No alternative bypass route discovered.")

        cycle_nodes = [x] + alt_path[:-1]
        pi_rot_partial = rotate_cycle(cycle_nodes, sigma_local)
        pi_rot = pad_motion_steps(pi_rot_partial, sigma_local)
        sigma_local = apply_motion(pi_rot, sigma_local)

        pi_2ec.extend(pi_rot)

    return pi_2ec

def clear_2ec(G, x, y, A_j_nodes, sigma):
    sigma_local = copy.deepcopy(sigma)
    pi_c2ec = []

    candidates = [n for n in A_j_nodes if n != x]
    if len(candidates) < 2:
        raise RuntimeError("CLEAR2EC failed: Biconnected block requires >= 3 vertices.")

    v, u = candidates[0], candidates[1]

    pi_out1 = traverse_2ec(G, x, v, A_j_nodes, sigma_local)
    sigma_local = apply_motion(pi_out1, sigma_local)
    pi_c2ec.extend(pi_out1)

    pi_in = traverse_2ec(G, u, x, A_j_nodes, sigma_local)
    sigma_local = apply_motion(pi_in, sigma_local)
    pi_c2ec.extend(pi_in)

    return pi_c2ec

def get_reachable_pivots(G, start_pos, sigma, pivots, A_comps, S_F, R_F):
    occupied = set(sigma.values())
    holes = G.valid_nodes - occupied
    e_global = len(holes)

    V_prime = set(pivots) | set(S_F) | set(R_F)
    v_valid = set(pivots)
    target_pivot = {p: p for p in pivots}

    queue = deque(pivots)

    while queue:
        v = queue.popleft()
        for u in V_prime:
            if u == v or u in v_valid: continue

            is_hub = any(u in comp and v in comp for comp in A_comps)
            cost = float('inf')

            if is_hub:
                cost = 0
            else:
                path = G.shortest_path(u, v)
                if path:
                    intersection = any(n in V_prime for n in path[1:-1])
                    if not intersection:
                        cost = len(path) - 1
                        if u in R_F: cost += 1
                        if v in R_F and v not in pivots: cost += 1

            if cost <= e_global:
                v_valid.add(u)
                target_pivot[u] = target_pivot[v]
                queue.append(u)

    reachable_pivots = set()
    s = start_pos

    if s in v_valid:
        if s in S_F or s in pivots:
            reachable_pivots.add(target_pivot[s])
        elif s in R_F:
            G_minus_s = SubgraphHandler(G.map_data, G.valid_nodes)
            G_minus_s.remove_node(s)
            comps_with_holes = sum(1 for comp in G_minus_s.get_connected_components() if comp & holes)
            if comps_with_holes >= 2:
                reachable_pivots.add(target_pivot[s])

    if not reachable_pivots:
        closest = None
        min_d = float('inf')
        for p in pivots:
            d = G.shortest_path_length(s, p)
            if d != -1 and d < min_d:
                min_d = d
                closest = p
        if closest: reachable_pivots.add(closest)

    return list(reachable_pivots)


def execute_and_log(segment_plan, global_plan, sigma, history=None):
    if not segment_plan:
        return sigma

    for step in segment_plan:
        if history is not None:
            history.append((step, sigma.copy()))

        sigma = apply_motion([step], sigma)
        global_plan.append(step)

    return sigma


# ============================================================================
# Main Solver Class (Integration for run_experiment.py)
# ============================================================================

class IndependentSolver(BaseSolver):
    """
    Direct translation of the topological BaselineSolver (C++).
    Uses the PS-MAPF pipeline to separate D_i sets and execute logical repositioning.
    """
    def __init__(self, instance):
        super().__init__(instance)
        self.G = SubgraphHandler(self.map_data)

    def find_solution(self, options=None):
        start_time = time.perf_counter()

        pivots = set(self.instance.pivots)
        stations = set(self.instance.stations)

        # Initialize sigma by mapping numeric agent_ids to coordinates
        sigma = {}
        idx = 0
        for pos in self.instance.starts_tasked:
            sigma[idx] = pos
            idx += 1
        for pos in self.instance.starts_untasked:
            sigma[idx] = pos
            idx += 1

        tasked_ids = set(range(len(self.instance.starts_tasked)))
        num_total_agents = len(sigma)

        Pi = []

        adj_dict = {u: self.G.get_neighbors(u) for u in self.G.valid_nodes}
        td = get_topological_decomposition(self.G.valid_nodes, adj_dict)

        # --- STEP 1 & 2: Reachability Mapping & Greedy D_i Set Cover ---
        pivot_to_agents = {}
        uncovered_agents = set(tasked_ids)

        for a in tasked_ids:
            reaches = get_reachable_pivots(self.G, sigma[a], sigma, pivots, td.A_comps, td.S_F, td.R_F)
            for p in reaches:
                pivot_to_agents.setdefault(p, []).append(a)

        chosen_D_i = []
        e_global = len(self.G.valid_nodes) - len(sigma)

        while uncovered_agents:
            best_cluster = None
            max_covered = -1

            for start_p in pivots:
                current_D = set()
                q = deque([start_p])
                current_D.add(start_p)

                while q and len(current_D) < e_global:
                    curr = q.popleft()
                    for nbr in self.G.get_neighbors(curr):
                        if nbr not in current_D:
                            current_D.add(nbr)
                            q.append(nbr)
                            if len(current_D) == e_global: break

                cluster_covers = []
                temp_inner = {}
                counted = set()

                for node_in_D in current_D:
                    if node_in_D in pivot_to_agents:
                        for a in pivot_to_agents[node_in_D]:
                            if a in uncovered_agents and a not in counted:
                                counted.add(a)
                                cluster_covers.append(a)
                                temp_inner.setdefault(node_in_D, []).append(a)

                if len(cluster_covers) > max_covered:
                    max_covered = len(cluster_covers)
                    best_cluster = {
                        'D': current_D,
                        'covered': cluster_covers,
                        'inner': temp_inner
                    }

            if max_covered <= 0: break

            chosen_D_i.append(best_cluster)
            for a in best_cluster['covered']:
                uncovered_agents.discard(a)

        # --- STEP 3: Sequential Cluster Routing ---
        for k, cluster in enumerate(chosen_D_i):
            print(f"    [*] Starting setup and processing for D_i Cluster {k}...")
            D = cluster['D']
            local_sigma = sigma.copy()
            local_Pi = []
            Setup_History = []

            setup_dests = self.G.valid_nodes - D
            pi_setup = arouting(self.G, local_sigma, setup_dests)
            local_sigma = execute_and_log(pi_setup, local_Pi, local_sigma, Setup_History)

            for target_pivot, agents in cluster['inner'].items():
                for a in agents:
                    x = local_sigma[a]
                    if x == target_pivot: continue

                    Agent_History = []
                    P = self.G.shortest_path(x, target_pivot)

                    if not P:
                        raise RuntimeError("Critical Solver Failure: Shortest path returned empty.")

                    # Logic loop translation
                    i = 0
                    while i + 1 < len(P):
                        u = P[i]
                        v = P[i+1]
                        current_Aj = None
                        in_2ec = False

                        for comp in td.A_comps:
                            if u in comp and v in comp:
                                in_2ec = True
                                current_Aj = comp
                                break

                        if not in_2ec:
                            pi_clear = []
                            if u in td.R_F:
                                pi_clear = clear_branching(self.G, u, v, local_sigma)
                            elif u in td.S_F:
                                hub_Aj = next((c for c in td.A_comps if u in c), set())
                                pi_clear = clear_2ec(self.G, u, v, hub_Aj, local_sigma)
                            else:
                                pi_clear = clear_path(self.G, u, v, local_sigma)

                            local_sigma = execute_and_log(pi_clear, local_Pi, local_sigma, Agent_History)

                            pi_adv = advance_path(self.G, u, v, local_sigma)
                            local_sigma = execute_and_log(pi_adv, local_Pi, local_sigma, Agent_History)
                            i += 1
                        else:
                            start_idx = i
                            while i + 1 < len(P) and P[i+1] in current_Aj:
                                i += 1
                            u_comp = P[start_idx]
                            v_comp = P[i]

                            pi_2ec = traverse_2ec(self.G, u_comp, v_comp, current_Aj, local_sigma)
                            local_sigma = execute_and_log(pi_2ec, local_Pi, local_sigma, Agent_History)

                    # Rollback agent history
                    while Agent_History:
                        applied_step, prev_sigma = Agent_History.pop()
                        reverse_step = {aid: prev_sigma[aid] for aid in applied_step}
                        local_Pi.append(reverse_step)
                        local_sigma = apply_motion([reverse_step], local_sigma)

            # Rollback setup cluster
            while Setup_History:
                applied_step, prev_sigma = Setup_History.pop()
                reverse_step = {aid: prev_sigma[aid] for aid in applied_step}
                local_Pi.append(reverse_step)
                local_sigma = apply_motion([reverse_step], local_sigma)

            print(f"    [*] Successfully merged sub-plan for Cluster D_{k}.")
            Pi.extend(local_Pi)

        # --- STEP 4: Final ARouting ---
        print("    [*] Starting final arouting to stations...")
        pi_final = arouting(self.G, sigma, stations)
        Pi.extend(pi_final)

        exec_time = time.perf_counter() - start_time

        # Converts the compressed dictionary time format into the independent list format expected by check_conflict
        final_result_paths = [[sigma[i]] for i in range(num_total_agents)]

        current_locs = copy.deepcopy(sigma)
        for step_dict in Pi:
            for i in range(num_total_agents):
                if i in step_dict:
                    current_locs[i] = step_dict[i]
                final_result_paths[i].append(current_locs[i])

        return final_result_paths, exec_time
