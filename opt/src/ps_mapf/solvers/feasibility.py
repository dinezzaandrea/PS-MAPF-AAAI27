import collections

# ==========================================
# Generated code from Andrea's feasibility checker. Added an adapter class that changes my PS-MAPF objects into his.
# ==========================================

def _get_all_free_cells_and_adj(map_data):
    """
    Parses the matrix once to return the set of free cells and a precomputed
    adjacency list. Eliminates boundary and grid checks in all subsequent algorithms.
    """
    free_cells = set()
    for r in range(map_data.rows):
        for c in range(map_data.columns):
            if not map_data.grid[r][c]:
                free_cells.add((r, c))

    adj = collections.defaultdict(list)
    for r, c in free_cells:
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if (nr, nc) in free_cells:
                adj[(r, c)].append((nr, nc))

    return free_cells, adj

def _get_connected_components(all_cells, adj, excluded_nodes=None, excluded_edges=None):
    """Finds the connected subgraphs of the grid, ignoring specified nodes or edges."""
    excluded_nodes = excluded_nodes or set()
    excluded_edges = excluded_edges or set()

    visited = set()
    components = []

    for node in all_cells:
        if node in visited or node in excluded_nodes:
            continue

        comp = set()
        queue = collections.deque([node])
        visited.add(node)

        while queue:
            curr = queue.popleft()
            comp.add(curr)

            for nxt in adj[curr]:
                if nxt in excluded_nodes or nxt in visited:
                    continue
                # Ignore the edge if it is part of the excluded ones (e.g., it is a bridge)
                if (curr, nxt) in excluded_edges or (nxt, curr) in excluded_edges:
                    continue

                visited.add(nxt)
                queue.append(nxt)

        components.append(comp)

    return components

# ==========================================
# DECOMPOSITION STRUCTURES AND LOGIC
# ==========================================

class TopologicalDecomposition:
    def __init__(self):
        self.bridges = []          # Edges (cell tuples) whose removal disconnects the map
        self.A_comps = []          # Non-trivial biconnected blocks (size >= 3)
        self.nodes_in_A = set()    # Flat set of all nodes inside A blocks
        self.S_F = set()           # Synchronization frontiers
        self.R_F = set()           # Resolution centers


def get_topological_decomposition(all_free_cells, adj) -> TopologicalDecomposition:
    """
    Executes the iterative Tarjan's algorithm to extract structural decompositions
    directly using the precomputed adjacency list.
    """
    td = TopologicalDecomposition()
    timer = 0
    tin = {}
    low = {}
    visited = set()
    bridges = []

    # --- Phase 1: Iterative DFS for Bridges (Tarjan) ---
    for start_node in all_free_cells:
        if start_node in visited:
            continue

        stack = [(start_node, None, iter(adj[start_node]))]
        visited.add(start_node)
        tin[start_node] = low[start_node] = timer
        timer += 1

        while stack:
            u, p, neighbors = stack[-1]
            try:
                v = next(neighbors)
                if v == p:
                    continue

                if v in visited:
                    low[u] = min(low[u], tin[v])
                else:
                    visited.add(v)
                    tin[v] = low[v] = timer
                    timer += 1
                    stack.append((v, u, iter(adj[v])))
            except StopIteration:
                stack.pop()
                if p is not None:
                    low[p] = min(low[p], low[u])
                    if low[u] > tin[p]:
                        bridges.append((p, u))

    td.bridges = bridges

    # --- Phase 2: Bridge-free layout construction (Biconnected Components) ---
    comps = _get_connected_components(all_free_cells, adj, excluded_edges=set(bridges))
    for comp in comps:
        if len(comp) >= 3:
            td.A_comps.append(comp)
            td.nodes_in_A.update(comp)

    # --- Phase 3: S_F Classification ---
    for v in td.nodes_in_A:
        for u in adj[v]:
            if u not in td.nodes_in_A:
                td.S_F.add(v)
                break

    # --- Phase 4: R_F Identification ---
    for v in all_free_cells:
        degree = len(adj[v])
        if v not in td.nodes_in_A and degree >= 3:
            td.R_F.add(v)

    return td


# ==========================================
# MAIN ALGORITHM
# ==========================================

def check_ps_mapf_feasibility(instance) -> bool:
    """
    Evaluates the feasibility of multi-agent routing based on hole allocation,
    operating directly on the loaded map.
    """
    map_data = instance.map_data
    all_free_cells, adj = _get_all_free_cells_and_adj(map_data)
    n = len(all_free_cells)

    # --- PHASE 1: Collect Agent Footprints & Map Empty Spaces ---
    all_agents_positions = set(instance.all_starts)

    e_global = n - len(all_agents_positions)
    holes = all_free_cells - all_agents_positions

    # --- PHASE 2: Topological Partitioning ---
    td = get_topological_decomposition(all_free_cells, adj)

    V_prime = set(instance.pivots) | td.S_F | td.R_F
    pivots_set = set(instance.pivots)

    # Precompute Node -> A_comps map for instant Hub evaluation
    node_A_comps = collections.defaultdict(set)
    for i, comp in enumerate(td.A_comps):
        for node in comp:
            node_A_comps[node].add(i)

    # --- PHASE 3: Reachability Propagation via Hole Budgets ---
    v_valid = set(instance.pivots)
    queue = collections.deque(instance.pivots)

    while queue:
        v = queue.popleft()

        # Multi-Target BFS: Find shortest paths to all reachable V_prime nodes
        # that do NOT pass through another V_prime node.
        v_prime_dists = {}
        bfs_q = collections.deque([(v, 0)])
        bfs_vis = {v}

        while bfs_q:
            curr, d = bfs_q.popleft()
            for nxt in adj[curr]:
                if nxt not in bfs_vis:
                    bfs_vis.add(nxt)
                    if nxt in V_prime:
                        # Found a V_prime target. Record distance, but DO NOT enqueue
                        # it to ensure the inner path is strictly clear of V_prime nodes.
                        v_prime_dists[nxt] = d + 1
                    else:
                        bfs_q.append((nxt, d + 1))

        # Evaluate constraints for all validly reached targets
        for u in V_prime:
            if u == v or u in v_valid:
                continue

            # O(1) Hub verification
            is_hub = bool(node_A_comps[u] & node_A_comps[v])

            cost = float('inf')
            if is_hub:
                cost = 0
            elif u in v_prime_dists:
                cost = v_prime_dists[u]
                if u in td.R_F:
                    cost += 1
                if v in td.R_F and v not in pivots_set:
                    cost += 1

            if cost <= e_global:
                v_valid.add(u)
                queue.append(u)

    # --- PHASE 4: Individual Tasked Agent Target Audit ---
    for s in instance.stations:
        agent_ok = False

        if s in v_valid:
            if s in td.S_F or s in pivots_set:
                agent_ok = True
            elif s in td.R_F:
                comps = _get_connected_components(all_free_cells, adj, excluded_nodes={s})
                comps_with_holes = sum(1 for comp in comps if (comp & holes))
                if comps_with_holes >= 2:
                    agent_ok = True

        # --- PHASE 5: Localized Deadlock Scanning ---
        if not agent_ok:
            comps = _get_connected_components(all_free_cells, adj, excluded_nodes={s})

            for comp in comps:
                V_prime_in_comp = comp & V_prime
                if not V_prime_in_comp:
                    continue

                # Early-Exit BFS: Find the first (closest) V_prime node in this component
                bfs_q = collections.deque([(s, 0)])
                bfs_vis = {s}
                min_dist = float('inf')
                b = None

                while bfs_q:
                    curr, d = bfs_q.popleft()

                    if curr in V_prime_in_comp:
                        min_dist = d
                        b = curr
                        break  # Stop immediately upon finding the closest V_prime node

                    for nxt in adj[curr]:
                        if nxt not in bfs_vis and (nxt in comp):
                            bfs_vis.add(nxt)
                            bfs_q.append((nxt, d + 1))

                if b is not None and b in v_valid:
                    local_holes = len(holes & comp)

                    required = min_dist
                    if b not in pivots_set and b not in td.S_F:
                        required += 1

                    if local_holes >= required:
                        agent_ok = True
                        break

        if not agent_ok:
            return False

    return True


# ==========================================
# ADAPTER FOR PS_MAPF_INSTANCE
# ==========================================

def check_feasibility_adapter(your_instance):
    """
    Bridges your abstract PS_MAPF_Instance to the grid-based check_ps_mapf_feasibility.
    First performs a strict connectivity check to ensure no agents/targets are walled off.
    """
    
    # --- NEW: Strict Connectivity Pre-Check ---
    if not your_instance.vertices:
        return False
        
    # Grab the very first origin to start our flood-fill
    start_node = list(your_instance.origins.values())[0]
    
    visited = set()
    queue = collections.deque([start_node])
    
    # Standard BFS to find everything reachable from the first agent
    while queue:
        curr = queue.popleft()
        if curr not in visited:
            visited.add(curr)
            for nxt in your_instance.adjacency_list[curr]:
                if nxt not in visited:
                    queue.append(nxt)
                    
    # Gather all critical nodes that MUST be reachable
    critical_nodes = set(your_instance.origins.values()) | set(your_instance.pivots) | set(your_instance.stations)
    
    # If any critical node is not in our visited set, the graph is disconnected/walled off
    if not critical_nodes.issubset(visited):
        return False 
    # ------------------------------------------

    # 1. Create a mock object mimicking the properties expected by check_ps_mapf_feasibility
    class MockInstance:
        def __init__(self):
            self.map_data = None  # Bypassed
            self.all_starts = list(your_instance.origins.values())
            self.pivots = list(your_instance.pivots)
            self.stations = list(your_instance.stations)

    mock_inst = MockInstance()

    # 2. Save a reference to the original grid parser function
    global _get_all_free_cells_and_adj
    original_parser = _get_all_free_cells_and_adj
    
    # 3. Create our bypass function that returns the abstract graph data
    def bypass_grid_parser(map_data):
        return set(your_instance.vertices), your_instance.adjacency_list
        
    try:
        # 4. Swap the functions and run the algorithm
        _get_all_free_cells_and_adj = bypass_grid_parser
        result = check_ps_mapf_feasibility(mock_inst)
    finally:
        # 5. Restore the original function to prevent side-effects
        _get_all_free_cells_and_adj = original_parser

    return result