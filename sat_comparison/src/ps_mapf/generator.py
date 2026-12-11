#imports
import itertools
import os
import random

from ps_mapf.instance import PS_MAPF_Instance
from ps_mapf.solvers.feasibility import check_feasibility_adapter


def _build_instance_from_valid_nodes(valid_nodes, width, pct_agent, pct_tasked, pct_station, pct_pivot):
    '''
    Given a grid graph and desired percentages for properties (e.g. untasked origin, tasked origin, station, pivot), builds a random PS-MAPF instance such that the instance reflects the inputted percentages.

    Args: List of vertices (non-obstacles) in a grid graph (given as a 2d coordinates), width of the grid graph, desired percentage of vertices that are agents, desired percentage of agents that are tasked agents, desired percentage of vertices that are stations, desired percentage of vertices that are pivots.

    Returns: a PS_MAPF_Instance object.
    '''
    valid_cells_count = len(valid_nodes) #equivalent to |V| in this instance
    
    #guarantee we always have at least one agent
    num_agents = max(1, int(valid_cells_count * pct_agent))
    #guarantee we always have at least one tasked agent
    num_tasked = max(1, int(num_agents * pct_tasked))
    num_untasked = num_agents - num_tasked
    #guarantee we always have at least one pivot
    num_pivots = max(1, int(valid_cells_count * pct_pivot))
    #guarantee number of stations is at least number of agents (to avoid infeasibility)
    num_stations = max(num_agents, int(valid_cells_count * pct_station))

    #if we have more agents than available vertices, then this build has failed
    if valid_cells_count < num_agents:
        return None 

    #lets us convert row and column indices of a vertex in a grid graph into overall vertex id.
    def get_v_id(r, c): 
        return r * width + c
    
    vertices, adjacency_list, valid_set = [],{}, set(valid_nodes)
    
    #create the list of vertices with 1d (instead of 2d) IDs
    for r, c in valid_nodes:
        v_id = get_v_id(r, c)
        vertices.append(v_id)
        adjacency_list[v_id] = []
    
    #fill in the adjacency list for our 1d vertex list
    for r, c in valid_nodes:
        v_id = get_v_id(r, c)
        for nr, nc in [(r-1, c), (r+1, c), (r, c-1), (r, c+1)]:
            #check if any of the four neigbhors are not blocked
            if (nr, nc) in valid_set:
                adjacency_list[v_id].append(get_v_id(nr, nc))
    
    #choose random subsets of the 2d vertex lists 
    origins_list = random.sample(valid_nodes, num_agents)
    stations_list = random.sample(valid_nodes, num_stations)
    pivots_list = random.sample(valid_nodes, num_pivots)
    
    origins, tasked_agents, untasked_agents = {}, [], []
    
    #assign each tasked agent an origin vertex
    for i in range(num_tasked):
        a_id = f"t{i+1}"
        tasked_agents.append(a_id)
        origins[a_id] = get_v_id(origins_list[i][0], origins_list[i][1])
    
    #assign each untasked agent an origin vertex
    for i in range(num_untasked):
        a_id = f"u{i+1}"
        untasked_agents.append(a_id)
        idx = num_tasked + i
        origins[a_id] = get_v_id(origins_list[idx][0], origins_list[idx][1])
        
    #return a PS-MAPF instance, making pivot and stations list 1D.
    return PS_MAPF_Instance(
        vertices=vertices,
        adjacency_list=adjacency_list,
        edges=None,
        pivots=[get_v_id(r, c) for r, c in pivots_list],
        stations=[get_v_id(r, c) for r, c in stations_list],
        tasked_agents=tasked_agents,
        untasked_agents=untasked_agents,
        origins=origins
    )


def create_random_grid_instance(width, height, pct_obs, pct_agent, pct_tasked, pct_station, pct_pivot):
    '''
    Given GRID DIMENSIONS and the percent of vertices that should be obstacles, creates a list of 2d coordinates representing the unblocked vertices. Feeds this, in addition to the desired parameters, into the _build_instance_from_valid_nodes() function to build a PS-MAPF instance.

    Args: Desired grid width, desired grid height, percent of grid vertices that will be obstacles (i.e. won't exist), percent of non-obstacle vertices that are agents, percent of agents that are tasked, percent of non-obstacle vertices that are stations, percent of non-obstacle vertices that are pivots

    Returns: a PS-MAPF instance built using the _build_instance_from_valid_nodes() function.
    '''
    total_cells = width * height
    num_obs = int(total_cells * pct_obs)
    #creates list of 2d coordinates from this grid
    all_coords = [(r, c) for r in range(height) for c in range(width)]
    #chooses a random subset to make into obstacles
    blocked = set(random.sample(all_coords, num_obs))
    #creates the list of 2d coordinates of unblocked vertices
    valid_nodes = [coord for coord in all_coords if coord not in blocked]
    
    return _build_instance_from_valid_nodes(valid_nodes, width, pct_agent, pct_tasked, pct_station, pct_pivot)


def create_map_based_instance(map_path, pct_obs, pct_agent, pct_tasked, pct_station, pct_pivot):
    '''
    Same as above, except now creates the list of 2d coordinates of valid nodes from a given a .map file, NOT grid dimensions and an obstacle percentage.
    '''
    map_nodes = []
    with open(map_path, 'r') as f:
        f.readline() #skip first line (should be ``type ...'' )
        height = int(f.readline().split()[1]) #get the height from second line
        width = int(f.readline().split()[1]) #width from third line
        f.readline() #skip the fourth line (should be ``map'')
         
        #loop through the remaining rows, r is the row index and starts at 0
        for r, line in enumerate(f):  
            line = line.strip() #remove blank space
            #loop thorugh the columns here, c is the column index starting at 1
            for c, char in enumerate(line): 
                #if not an obstacle, make this coordinate a valid one
                if char not in ['@', 'T', 'O']:
                    map_nodes.append((r, c))

    num_obs = int(len(map_nodes) * pct_obs)
    #chooses a random subset to make into obstacles
    blocked = set(random.sample(map_nodes, num_obs))
    #creates the list of 2d coordinates of unblocked vertices
    valid_nodes = [coord for coord in map_nodes if coord not in blocked]
                    
    return _build_instance_from_valid_nodes(valid_nodes, width, pct_agent, pct_tasked, pct_station, pct_pivot)


def generate_test_suite(parameter_grid, grid_size=None, map_path=None, instances_per_config=5):
    '''
    Given a parameter grid, will generate several PS-MAPF instances over all combinations of the parameters.

    Args: A dictionary with keys = parameters (e.g. number agents, number stations), values = list of values to test over (e.g. [.1, .2, .5]). Should be given either a list of grid dimensions to test over (will only be 1 dimension, and we generate square grids) OR the path of .map file. The number of instances to create for each configuration.

    Returns: PS-MAPF instances (and the associated configuration they are derived from) that main.py will test over.
    '''
    #Make sure we have exactly one of the two required arguments
    if (grid_size is None and map_path is None) or (grid_size is not None and map_path is not None):
        raise ValueError("You must provide EXACTLY one: either grid dimensions OR a .map file.")

    #(OPTION 1) If we're pre-defining empty grid sizes, add the grid_size list into the parameter grid so that we consider combinations with it.
    if grid_size is not None:
        parameter_grid['g_size'] = grid_size
    
    keys, values = parameter_grid.keys(), parameter_grid.values()
    #separates the values (list of lists) into separate arguments (each a list). Computes every possible combination with itertools.product and then re-stitches a given combination with their corresponding keys. Gets a list of dictionaries, where each dictionary is one configuration.
    combinations = [dict(zip(keys, v)) for v in itertools.product(*values)]
    
    #(OPTION 2) If we're instead using an existing .map file, extract the files name
    map_name = os.path.basename(map_path) if map_path else None

    #for each configuration, we will build 5 valid PS-MAPF instances
    for config in combinations:

        valid_found, attempts, attempt_limit = 0, 0, 200
        instances_for_config = []
        #give ourselves 100 attempts to do so
        while valid_found < instances_per_config and attempts < attempt_limit:
            attempts += 1

            #OPTION 1
            if grid_size is not None:
                inst = create_random_grid_instance(
                    config['g_size'], config['g_size'], config['pct_obs'],
                    config['pct_agent'], config['pct_tasked'], config['pct_station'], config['pct_pivot']
                )
            #OPTION 2
            elif map_path is not None:
                inst = create_map_based_instance(
                    map_path, config['pct_obs'], config['pct_agent'], config['pct_tasked'], 
                    config['pct_station'], config['pct_pivot']
                )

            #if the build failed one of these two checks, move to the next attempt
            if inst is None or not check_feasibility_adapter(inst): continue
            else: #else we have a feasible instance.
                valid_found += 1
                instances_for_config.append(inst)
                #print(f"attempts:{attempts}, valid found:{valid_found}, fails:{attempts-valid_found}")
        if attempts >= attempt_limit:
            print("attempt limit reached")


        #using yield instead of return so that we can send the 5 valid instances for a given configuration back when we find them, instead of needing to store all valid instances of all configurations.
        yield config, instances_for_config




# #function to help visualize the instances I create, confirming it actually works.
# import matplotlib.pyplot as plt
# import numpy as np

# def visualize_instance(inst, width, height, title="PS-MAPF Instance"):
#     # 0 = Free space, 1 = Obstacle
#     grid = np.ones((height, width)) 
    
#     # Map valid vertices back to 2D
#     for v_id in inst.vertices:
#         r, c = divmod(v_id, width)
#         grid[r, c] = 0 
        
#     fig, ax = plt.subplots(figsize=(8, 8))
#     ax.imshow(grid, cmap='Greys', origin='upper')
    
#     # Helper to extract coordinates
#     def get_coords(v_ids):
#         return [divmod(v, width)[1] for v in v_ids], [divmod(v, width)[0] for v in v_ids]

#     # Plot Stations & Pivots
#     sx, sy = get_coords(inst.stations)
#     ax.scatter(sx, sy, c='blue', marker='s', s=100, label='Station', alpha=0.5)
    
#     px, py = get_coords(inst.pivots)
#     ax.scatter(px, py, c='purple', marker='^', s=100, label='Pivot')

#     # Plot Agents
#     tx, ty = get_coords([inst.origins[a] for a in inst.tasked_agents])
#     ax.scatter(tx, ty, c='green', marker='o', s=80, label='Tasked Agent')
    
#     ux, uy = get_coords([inst.origins[a] for a in inst.untasked_agents])
#     ax.scatter(ux, uy, c='orange', marker='o', s=80, label='Untasked Agent')

#     # Formatting
#     ax.set_xticks(np.arange(-0.5, width, 1), minor=True)
#     ax.set_yticks(np.arange(-0.5, height, 1), minor=True)
#     ax.grid(which='minor', color='black', linestyle='-', linewidth=0.5)
#     ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.0))
#     plt.title(title)
#     plt.show()