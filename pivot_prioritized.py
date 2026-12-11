#!/usr/bin/python
"""
Pivot-Prioritized Planning Solver for PS-MAPF.
Optimized with NumPy (Contiguous Memory) and SciPy (C++ Max-Flow Backend).
"""

import time
import random
import heapq
import collections
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_flow

from base_solver import BaseSolver
from feasibility import check_ps_mapf_feasibility
from utilities import move, compute_heuristics

RANDOM_SEED = 42

class PivotPrioritizedPlanningSolver(BaseSolver):
    def __init__(self, instance):
        super().__init__(instance)

    def find_solution(self, options=None):
        """
        Finds paths for all agents using Pivot-Prioritized Strategy + TEG Max-Flow.
        Returns a tuple (final_paths, execution_time).
        """
        start_time = time.time()

        # --- PRELIMINARY FEASIBILITY CHECK ---
        if not check_ps_mapf_feasibility(self.instance):
            print("[FEASIBILITY] The instance is declared UNSOLVABLE.")
            return None, time.time() - start_time

        # Determine the priority ordering logic based on the passed options
        order_opt = '3'
        if options and len(options) > 0:
            order_opt = str(options[0])

        starts_t = self.instance.starts_tasked
        starts_u = self.instance.starts_untasked
        pivots = self.instance.pivots
        stations = self.instance.stations

        # Calculate base distances from all stations and pivots to all grid cells
        heuristics_stations = {s: compute_heuristics(self.grid, s) for s in stations}
        heuristics_pivots = {p: compute_heuristics(self.grid, p) for p in pivots}

        # Determine the distance to the closest pivot for each tasked agent
        tasked_agents_data = []
        for i, start in enumerate(starts_t):
            dist, path = self._compute_static_shortest_path_to_pivot(start, pivots, heuristics_pivots)
            tasked_agents_data.append({'id': i, 'start': start, 'dist': dist, 'static_path': path})

        # Sort agents based on the chosen priority metric
        if order_opt in ['1', '2']:
            is_reverse = (order_opt == '2')
            tasked_agents_data.sort(key=lambda x: x['dist'], reverse=is_reverse)

        elif order_opt in ['4', '5']:
            vertex_occupancy = collections.defaultdict(list)
            edge_occupancy = collections.defaultdict(list)

            for a in tasked_agents_data:
                for t, loc in enumerate(a['static_path']):
                    vertex_occupancy[(loc, t)].append(a['id'])
                    if t > 0:
                        prev = a['static_path'][t-1]
                        edge_occupancy[((prev, loc), t)].append(a['id'])

            for a in tasked_agents_data:
                conflicts = 0
                for t, loc in enumerate(a['static_path']):
                    conflicts += len(vertex_occupancy[(loc, t)]) - 1
                    if t > 0:
                        prev = a['static_path'][t-1]
                        conflicts += len(edge_occupancy[((loc, prev), t)])
                a['metric'] = conflicts

            is_reverse = (order_opt == '5')
            tasked_agents_data.sort(key=lambda x: x['metric'], reverse=is_reverse)

        elif order_opt in ['6', '7']:
            # FREQUENZA GLOBALE DEI VERTICI
            vertex_global_frequency = collections.defaultdict(int)
            for a in tasked_agents_data:
                for loc in set(a['static_path']):
                    vertex_global_frequency[loc] += 1

            for a in tasked_agents_data:
                a['metric'] = sum(vertex_global_frequency[loc] for loc in a['static_path'])

            is_reverse = (order_opt == '7')
            tasked_agents_data.sort(key=lambda x: x['metric'], reverse=is_reverse)

        else:
            random.seed(RANDOM_SEED)
            # Shuffle casuale (default o opt 3)
            random.shuffle(tasked_agents_data)

        # ---------------------------------------------------------
        # NUMPY OPTIMIZATION: Contiguous memory array for Heuristics
        # ---------------------------------------------------------
        # Creates a 2D C-style array in RAM. Looking up an (r, c) index here is
        # O(1) absolute and prevents Python dictionary hashing overhead during A*.
        global_min_h = np.full((self.rows, self.columns), 99999, dtype=np.int32)
        for r in range(self.rows):
            for c in range(self.columns):
                loc = (r, c)
                if not self.grid[r][c]:
                    # Use a generator expression (...) to avoid allocating temporary lists
                    min_dist = min((heuristics_pivots[p].get(loc, 99999) for p in pivots), default=99999)
                    global_min_h[r, c] = min_dist if min_dist != 99999 else 0

        num_total_agents = len(starts_t) + len(starts_u)
        final_result_paths = [None] * num_total_agents

        # Time-partitioned constraints. Instead of one massive set of tuples,
        # we map Time -> Set(Locations). This makes collision checking extremely fast.
        constraints_vertex = collections.defaultdict(set)
        constraints_edge = collections.defaultdict(set)
        blocked_teg_nodes = collections.defaultdict(set)
        blocked_teg_edges = collections.defaultdict(set)

        all_untasked_starts = set(starts_u)
        tasked_to_pivot_paths = {}
        tasked_arrival_times = {}
        tasked_reached_pivots = {}

        # Set of starting locations to avoid traversing over resting lower-priority agents
        future_starts = {agent['start'] for agent in tasked_agents_data}
        future_starts.update(all_untasked_starts)

        # --- PHASE 1: SEQUENTIAL A* PLANNING TO PIVOTS ---
        for idx, agent_info in enumerate(tasked_agents_data):
            curr_id = agent_info['id']
            start_loc = agent_info['start']

            future_starts.remove(start_loc)

            path = self._space_time_a_star_to_pivot(
                start_loc, pivots, constraints_vertex, constraints_edge, future_starts, global_min_h
            )

            if path is None:
                print(f"    [SOLVER] No solution to pivot found for tasked agent {curr_id}.")
                return None, time.time() - start_time

            tasked_to_pivot_paths[curr_id] = path
            tasked_arrival_times[curr_id] = len(path) - 1
            tasked_reached_pivots[curr_id] = path[-1]

            # Register the planned path into the time-partitioned constraint tables
            for t, loc in enumerate(path):
                constraints_vertex[t].add(loc)
                if t != len(path)-1:
                    blocked_teg_nodes[t].add(loc)
                if t > 0:
                    prev_loc = path[t-1]
                    constraints_edge[t].add((prev_loc, loc))
                    constraints_edge[t].add((loc, prev_loc))
                    blocked_teg_edges[t-1].add((prev_loc, loc))
                    blocked_teg_edges[t-1].add((loc, prev_loc))

        max_arrival = max(tasked_arrival_times.values()) if tasked_arrival_times else 0

        # --- PHASE 2: TEG MAX-FLOW SETUP ---
        # Compile all matching sources (where agents are currently located in time and space)
        teg_sources = []
        for i, start in enumerate(starts_u):
            global_id = len(starts_t) + i
            teg_sources.append({'global_id': global_id, 'loc': start, 't_start': 0})

        for curr_id in tasked_to_pivot_paths.keys():
            teg_sources.append({
                'global_id': curr_id,
                'loc': tasked_reached_pivots[curr_id],
                't_start': tasked_arrival_times[curr_id]
            })

        # Route all agents simultaneously using the C++ SciPy Max-Flow backend
        flow_paths = self._solve_teg_two_phase_incremental(teg_sources, stations, max_arrival, blocked_teg_nodes, blocked_teg_edges)

        if flow_paths is None or len(flow_paths) < len(teg_sources):
            print("[SOLVER] TEG Layer failed to route all agents to stations safely within max horizon.")
            return None, time.time() - start_time

        # Stitch the A* paths (start -> pivot) with the Flow paths (pivot -> station)
        for src_info in teg_sources:
            g_id = src_info['global_id']
            f_path = flow_paths[g_id]

            if g_id < len(starts_t):
                prefix = tasked_to_pivot_paths[g_id]
                final_result_paths[g_id] = prefix[:-1] + f_path
            else:
                final_result_paths[g_id] = f_path

        # Synchronize makespans by padding paths with wait actions at the stations
        max_path_len = max(len(p) for p in final_result_paths if p is not None)
        for i in range(len(final_result_paths)):
            if final_result_paths[i] is not None:
                while len(final_result_paths[i]) < max_path_len:
                    final_result_paths[i].append(final_result_paths[i][-1])

        return final_result_paths, time.time() - start_time

    def _compute_static_shortest_path_to_pivot(self, start, pivots, heuristics_pivots):
        if not pivots:
            return 0, [start]

        directions = ((0, 1), (0, -1), (1, 0), (-1, 0))

        best_p = None
        best_dist = 99999
        for p in pivots:
            d = heuristics_pivots[p].get(start, 99999)
            if d < best_dist:
                best_dist = d
                best_p = p

        if best_p is None or best_dist == 99999:
            return 99999, [start]

        path = [start]
        curr = start
        target_heuristic = heuristics_pivots[best_p]

        while target_heuristic.get(curr, 99999) > 0:
            best_neighbor = None
            best_val = target_heuristic.get(curr, 99999)
            for dr, dc in directions:
                neighbor = (curr[0] + dr, curr[1] + dc)
                if 0 <= neighbor[0] < self.rows and 0 <= neighbor[1] < self.columns:
                    if not self.grid[neighbor[0]][neighbor[1]]:
                        val = target_heuristic.get(neighbor, 99999)
                        if val < best_val:
                            best_val = val
                            best_neighbor = neighbor
            if best_neighbor is None: # Cella isolata
                break
            curr = best_neighbor
            path.append(curr)

        return best_dist, path

    def _space_time_a_star_to_pivot(self, start_loc, pivots, constraints_vertex, constraints_edge, future_starts, global_min_h):
        """
        Highly optimized Space-Time A* using Tuples and Tie-breaking.
        Ottimizzato per favorire le attese iniziali nel vertice di partenza.
        """
        open_list = []
        closed_list = set()

        # Direct memory access via NumPy
        h_start = global_min_h[start_loc[0], start_loc[1]]

        # (f_val, wait_penalty, neg_g_val, counter, loc, time, parent_tuple)
        root = (h_start, 0, 0, 0, start_loc, 0, None)

        counter = 0
        heapq.heappush(open_list, root)
        max_time_bound = (self.rows * self.columns) * 2

        # Inline coordinate deltas to avoid function call overhead
        directions = ((0, 0), (0, 1), (0, -1), (1, 0), (-1, 0))

        while len(open_list) > 0:
            curr_f, curr_wait, curr_neg_g, _, curr_loc, curr_time, parent = heapq.heappop(open_list)

            state_signature = (curr_loc, curr_time)
            if state_signature in closed_list:
                continue
            closed_list.add(state_signature)

            # Target validation: Reach any available pivot
            if curr_loc in pivots:
                path = []
                curr_node = (curr_f, curr_wait, curr_neg_g, _, curr_loc, curr_time, parent)
                while curr_node is not None:
                    path.append(curr_node[4])
                    curr_node = curr_node[6]
                return path[::-1]

            if curr_time > max_time_bound:
                return None

            curr_g = -curr_neg_g
            target_time = curr_time + 1

            # Fetch constraints only once per expansion step
            cv_t = constraints_vertex.get(target_time, set())
            ce_t = constraints_edge.get(target_time, set())

            for dr, dc in directions:
                child_loc = (curr_loc[0] + dr, curr_loc[1] + dc)

                # Boundary and static obstacle checks
                if not (0 <= child_loc[0] < self.rows and 0 <= child_loc[1] < self.columns):
                    continue
                if self.grid[child_loc[0]][child_loc[1]]:
                    continue

                # Spatio-temporal collision checks
                if child_loc in cv_t:
                    continue
                if (curr_loc, child_loc) in ce_t:
                    continue
                if child_loc in future_starts:
                    continue

                child_g = curr_g + 1
                child_h = global_min_h[child_loc[0], child_loc[1]]

                # --- WAITING PENALTY CALCULATION ---
                child_wait = curr_wait
                if child_loc == curr_loc:
                    child_wait += curr_time

                counter += 1
                curr_node_ref = (curr_f, curr_wait, curr_neg_g, _, curr_loc, curr_time, parent)
                child_tuple = (child_g + child_h, child_wait, -child_g, counter, child_loc, target_time, curr_node_ref)

                heapq.heappush(open_list, child_tuple)

        return None

    def _solve_teg_two_phase_incremental(self, teg_sources, stations, max_arrival, blocked_nodes, blocked_edges):
        """
        Builds the Time-Expanded Graph and leverages SciPy for C++-powered Max-Flow routing.
        Includes gadget nodes to prevent head-to-head swapping conflicts.
        """
        stations_set = set(stations)
        V_count = sum(1 for r in range(self.rows) for c in range(self.columns) if not self.grid[r][c])
        max_horizon = max_arrival + 2 * V_count
        target_flow = len(teg_sources)

        valid_moves = {}
        valid_undirected_edges = []

        # Precompute the adjacency list and unique undirected edges to accelerate TEG construction
        for r in range(self.rows):
            for c in range(self.columns):
                if not self.grid[r][c]:
                    loc = (r, c)
                    moves = []
                    for d in range(5):
                        nxt = move(loc, d)
                        if 0 <= nxt[0] < self.rows and 0 <= nxt[1] < self.columns and not self.grid[nxt[0]][nxt[1]]:
                            moves.append(nxt)
                            # Only add the edge once by enforcing a strict ordering (loc < nxt)
                            if nxt != loc and loc < nxt:
                                valid_undirected_edges.append((loc, nxt))
                    valid_moves[loc] = moves

        # ---------------------------------------------------------
        # SCIPY GRAPH CONSTRUCTION SYSTEM
        # ---------------------------------------------------------
        # We assign an integer ID to every state so SciPy can compile a CSR Matrix.
        node_to_id = {'source': 0, 'sink': 1}

        # Parallel arrays required by SciPy's sparse matrix constructor
        edges_u = []
        edges_v = []
        edges_c = []

        def get_id(node_tuple):
            if node_tuple not in node_to_id:
                node_to_id[node_tuple] = len(node_to_id)
            return node_to_id[node_tuple]

        def add_cap(u_tuple, v_tuple, cap=1):
            """Maps states to integers and defines a directed edge with capacity."""
            u = get_id(u_tuple)
            v = get_id(v_tuple)
            edges_u.append(u)
            edges_v.append(v)
            edges_c.append(cap)

        def build_layer(t):
            """Appends a new temporal layer to the parallel arrays."""
            b_nodes_t = blocked_nodes.get(t, set())
            b_edges_t = blocked_edges.get(t, set())

            # 1. Vertices & Wait Actions
            for loc, neighbors in valid_moves.items():
                if loc not in b_nodes_t:
                    # Enforce vertex capacity of 1 (preventing multiple agents in one cell)
                    add_cap(('in', loc, t), ('out', loc, t), 1)

                if loc in neighbors:
                    # Allow waiting in the same cell across time
                    add_cap(('out', loc, t), ('in', loc, t + 1), 1)

            # 2. Movement Edges & Anti-Swap Gadgets
            for e in valid_undirected_edges:
                loc, nxt_loc = e
                if (loc, nxt_loc) not in b_edges_t and (nxt_loc, loc) not in b_edges_t:
                    e_in = ('edge_in', e, t)
                    e_out = ('edge_out', e, t)

                    # Route Forward: loc -> nxt_loc
                    add_cap(('out', loc, t), e_in, 1)
                    add_cap(e_out, ('in', nxt_loc, t + 1), 1)

                    # Route Backward: nxt_loc -> loc
                    add_cap(('out', nxt_loc, t), e_in, 1)
                    add_cap(e_out, ('in', loc, t + 1), 1)

                    # Bottleneck edge: Prevents two agents from crossing the edge simultaneously
                    add_cap(e_in, e_out, 1)

        # ==========================================================
        # PHASE 1: Gatekeeper Setup
        # ==========================================================
        # Connect the universal super-source to all starting agents
        for src in teg_sources:
            add_cap('source', ('in', src['loc'], src['t_start']), 1)

        # Build the initial graph up to the maximum known arrival time
        for t in range(0, max_arrival + 1):
            build_layer(t)

        print(f"    [TEG] PHASE 1: Gatekeeper SciPy MaxFlow (T={max_arrival})")

        # Save the current length of the arrays so we can dynamically undo the sink connections later
        base_len = len(edges_u)
        for loc in valid_moves.keys():
            add_cap(('out', loc, max_arrival), 'sink', 1)

        # Compile the graph and solve via SciPy's C++ Backend
        num_nodes = len(node_to_id)
        graph = csr_matrix((edges_c, (edges_u, edges_v)), shape=(num_nodes, num_nodes))
        res = maximum_flow(graph, 0, 1)

        if res.flow_value != target_flow:
            return None

        print(f"    [TEG] PHASE 2: Gatekeeper passed! Launching SciPy Incremental Search...")

        # Revert the temporary sink connections by truncating the arrays
        edges_u = edges_u[:base_len]
        edges_v = edges_v[:base_len]
        edges_c = edges_c[:base_len]

        final_T = None
        final_flow_dok = None

        # ==========================================================
        # PHASE 2: Incremental Makespan Search
        # ==========================================================
        for T in range(max_arrival, max_horizon + 1):

            # Connect current layer stations to the universal sink
            base_len = len(edges_u)
            for loc in stations_set:
                add_cap(('out', loc, T), 'sink', 1)

            # Re-compile and solve
            num_nodes = len(node_to_id)
            graph = csr_matrix((edges_c, (edges_u, edges_v)), shape=(num_nodes, num_nodes))
            res = maximum_flow(graph, 0, 1)

            if res.flow_value == target_flow:
                final_T = T
                print(f"    [TEG] Optimal solution found at minimum horizon T={T}")
                # Convert the resulting flow matrix to a Dictionary Of Keys (DOK) for O(1) coordinate lookups
                final_flow_dok = res.flow.todok()
                break

            # If not all agents reached a station, disconnect the sink and prepare the next layer
            edges_u = edges_u[:base_len]
            edges_v = edges_v[:base_len]
            edges_c = edges_c[:base_len]

            if T < max_horizon:
                build_layer(T + 1)

        if final_T is None:
            return None

        # --- Path Reconstruction & Trimming ---
        # --- Path Reconstruction & Trimming ---
        reconstructed_paths = {}
        for src in teg_sources:
            g_id = src['global_id']
            c_loc = src['loc']
            c_time = src['t_start']
            path = [c_loc]

            while c_time < final_T:
                u_out_id = node_to_id.get(('out', c_loc, c_time))
                if u_out_id is None:
                    break

                next_loc = None

                # 1. Controllo: Attesa Diretta
                v_in_wait = node_to_id.get(('in', c_loc, c_time + 1))
                if v_in_wait is not None and final_flow_dok.get((u_out_id, v_in_wait), 0) > 0:
                    next_loc = c_loc
                else:
                    # 2. Controllo: Movimento reale o Attesa per "Rimbalzo" nel gadget
                    for nxt in valid_moves.get(c_loc, []):
                        if nxt != c_loc:
                            e = (c_loc, nxt) if c_loc < nxt else (nxt, c_loc)
                            e_in_id = node_to_id.get(('edge_in', e, c_time))
                            e_out_id = node_to_id.get(('edge_out', e, c_time))

                            if e_in_id is not None and e_out_id is not None:
                                # Il flusso è entrato in questo gadget?
                                if final_flow_dok.get((u_out_id, e_in_id), 0) > 0:

                                    # Opzione A: Movimento completato verso la cella adiacente
                                    v_in_nxt = node_to_id.get(('in', nxt, c_time + 1))
                                    if v_in_nxt is not None and final_flow_dok.get((e_out_id, v_in_nxt), 0) > 0:
                                        next_loc = nxt
                                        break

                                    # Opzione B: Rimbalzo (l'agente è tornato alla cella di partenza)
                                    v_in_self = node_to_id.get(('in', c_loc, c_time + 1))
                                    if v_in_self is not None and final_flow_dok.get((e_out_id, v_in_self), 0) > 0:
                                        next_loc = c_loc
                                        break

                if next_loc is not None:
                    path.append(next_loc)
                    c_loc = next_loc
                    c_time += 1
                else:
                    # Se arriviamo qui, il flusso si è interrotto (non dovrebbe più accadere)
                    break

            # Trim unnecessary wait actions at the target station
            while len(path) > 1 and path[-1] == path[-2] and path[-1] in stations_set:
                path.pop()

            reconstructed_paths[g_id] = path

        return reconstructed_paths
