from collections import deque
import time

def get_shortest_distances(instance, sources, targets):
    """
    Computes the shortest distance from each source to the nearest target 
    using a reverse multi-source BFS.
    
    Args: PS-MAPF instance, the set of sources, the set of targets.
    Returns: A list of integers for each source representing the shortest distance to a target
    """
    # Initialize distances to all vertices as infinity
    distances = {v: float('inf') for v in instance.vertices}
    queue = deque()
    
    # Set all targets to distance 0 and add them to the BFS queue. Assuming here that the targets and instance.vertices use the same keys (1D vertex IDs)
    for t in targets:
        distances[t] = 0
        queue.append(t)
            
    #BFS traversal (moving backwards from targets to all vertices)
    while queue:
        u = queue.popleft()
        # instance.adjacency_list should return neighbors of u
        for v in instance.adjacency_list[u]:
            if distances[v] == float('inf'):
                distances[v] = distances[u] + 1
                queue.append(v)
    
    #Return the distances specifically for the requested sources
    return [distances[s] for s in sources]


def get_lower_bound(instance):
    """
    Computes a lower bound for the Station-Makespan by building a recursive sequence that bounds below the optimal time-at-pivots, then adding on the minimum pivot-station distance.

    Args: a PS-MAPF instance
    Returns: lower bound on the optimal makespan for the instance as an integer, and also time it took to calculate this
    """
    #keep track of calculation time
    start_time = time.perf_counter()

    # Get distances from every tasked origin to the nearest pivot
    tasked_pivot_dist_map = get_shortest_distances(instance, instance.tasked_origins, instance.pivots)
    #sort ascending
    tasked_dists = sorted(tasked_pivot_dist_map)
        
    num_pivots, lb_pivot = len(instance.pivots), []

    # Build the recursive lower bound sequence for pivot arrivals
    for i, d in enumerate(tasked_dists):
        if i < num_pivots:
            #Base case: The first |P| agents are only bounded by their distance to closest pivot
            lb_pivot.append(d)
        else:
            #Inductive step: distance to closest pivot OR it must wait for previous |P| agents to clear to pivots, whichever is greater
            lb_pivot.append(max(d, lb_pivot[i - num_pivots] + 1))
        
    # The pivot bottleneck is the arrival time of the final tasked agent
    pivot_bound = lb_pivot[-1]

    #get distances from every pivot to closest station
    pivot_station_dist_map = get_shortest_distances(instance, instance.pivots, instance.stations)
    #get smallest
    min_pivot_station = min(pivot_station_dist_map)

    return pivot_bound + min_pivot_station, time.perf_counter() - start_time