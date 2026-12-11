import collections

# ==========================================
# GRID TOPOLOGICAL SUPPORT FUNCTIONS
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

def _adapt_configuration(cells, adj, starts, pivot, hole_count):
    """Gather holes in a connected BFS prefix rooted at pivot, tracking agents.

    Fix leaves of a spanning tree one at a time. If a leaf has the wrong
    occupancy, find the nearest opposite occupancy in the remaining tree and
    slide agents along that path. Every slide is a legal single-agent move.
    """
    parent = {pivot: None}
    order = [pivot]
    tree = collections.defaultdict(list)
    for u in order:
        for v in adj[u]:
            if v not in parent:
                parent[v] = u
                order.append(v)
                tree[u].append(v)
                tree[v].append(u)
    target_holes = set(order[:hole_count])
    occupants = dict(starts)
    active = set(cells)
    for leaf in reversed(order):
        want_hole = leaf in target_holes
        if (leaf not in occupants) != want_hole:
            prev = {leaf: None}
            q = collections.deque([leaf])
            while q:
                u = q.popleft()
                if (u not in occupants) == want_hole:
                    break
                for v in tree[u]:
                    if v in active and v not in prev:
                        prev[v] = u
                        q.append(v)
            else:
                raise RuntimeError("Cannot construct p-adapted configuration")
            path = [u]
            while prev[path[-1]] is not None:
                path.append(prev[path[-1]])
            # Path runs from opposite occupancy to leaf. For a desired hole,
            # slide the occupied cells backwards; otherwise slide one agent.
            if want_hole:
                for src, dst in zip(path[1:], path):
                    occupants[dst] = occupants.pop(src)
            else:
                for src, dst in zip(path, path[1:]):
                    occupants[dst] = occupants.pop(src)
        active.remove(leaf)
    return occupants


def _effective_distances(component_tree, sizes, root):
    """Effective distances to root in the bridge-condensation tree (Theorem 2)."""
    # For each outward path, maintain the last interior anchor and the largest
    # completed segment. Root and current endpoint have zero endpoint penalty.
    result = {root: 0}
    stack = [(root, None, 0, 0, 0, 0)]
    # node, parent, depth, anchor depth, anchor penalty, completed max
    while stack:
        u, parent, depth, anchor_depth, anchor_penalty, completed = stack.pop()
        for v in component_tree[u]:
            if v == parent:
                continue
            d = depth + 1
            segment = d - anchor_depth + anchor_penalty
            result[v] = max(completed, segment)
            branching = sizes[v] == 1 and len(component_tree[v]) > 2
            if sizes[v] > 1 or branching:
                penalty = int(branching)
                stack.append((v, u, d, d, penalty,
                              max(completed, segment + penalty)))
            else:
                stack.append((v, u, d, anchor_depth, anchor_penalty, completed))
    return result


def check_ps_mapf_feasibility(instance) -> bool:
    """Apply the paper's solvability criterion to each connected component.

    The audit concerns TASKED AGENT ORIGINS, not stations. Stations only
    constrain the number of agents that can terminate in each component.
    For each pivot, construct one reachable p-adapted configuration and test
    effective distance against the number of holes. Rotations give a fast
    path for agents already in a pivot's 2-edge-connected component.
    """
    cells, adj = _get_all_free_cells_and_adj(instance.map_data)
    tasked = set(instance.starts_tasked)
    starts = list(instance.all_starts)
    stations = set(instance.stations)
    pivots = set(instance.pivots)
    if len(set(starts)) != len(starts) or not set(starts) <= cells:
        return False
    if not stations <= cells or not pivots <= cells:
        return False
    all_starts = set(starts)
    for region in _get_connected_components(cells, adj):
        region_starts = all_starts & region
        region_tasked = tasked & region
        region_pivots = pivots & region
        if len(stations & region) < len(region_starts):
            return False
        if not region_tasked:
            continue
        if not region_pivots:
            return False
        holes = len(region) - len(region_starts)
        td = get_topological_decomposition(region, adj)
        blocks = _get_connected_components(region, adj, excluded_edges=set(td.bridges))
        block_of = {v: i for i, block in enumerate(blocks) for v in block}
        sizes = [len(block) for block in blocks]
        tree = [[] for _ in blocks]
        for u, v in td.bridges:
            a, b = block_of[u], block_of[v]
            tree[a].append(b)
            tree[b].append(a)
        pivot_blocks = {block_of[p] for p in region_pivots}
        unresolved = {s for s in region_tasked if block_of[s] not in pivot_blocks}
        if not unresolved:
            continue
        if holes == 0:
            return False
        # All occupied cells are tracked by their original coordinate; this
        # distinguishes tasked agents even though the hole-routing is anonymous.
        original = {s: s for s in region_starts}
        for p in sorted(region_pivots):
            distances = _effective_distances(tree, sizes, block_of[p])
            adapted = _adapt_configuration(region, adj, original, p, holes)
            reached = {origin for pos, origin in adapted.items()
                       if origin in unresolved and distances[block_of[pos]] <= holes}
            unresolved.difference_update(reached)
            if not unresolved:
                break
        if unresolved:
            return False
    return True
