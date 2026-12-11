from ortools.sat.python import cp_model
import time
import multiprocessing
from itertools import permutations


#create a boolean formula given a value for T. Base model is the first formula that does not anonymize untasked agents.
def create_base_model(instance,T):
    model,x = cp_model.CpModel(), {}
    #create boolean variables for each a,v,t.
    for a in instance.agents:
        for v in instance.vertices:
            for t in range(T + 1):
                x[a, v, t] = model.NewBoolVar(f'x_{a}_{v}_{t}')
    
    #CONSTRAINTS
    #all agents need to be at exactly one vertex per time step
    for a in instance.agents:
        for t in range(T+1):
            model.add_exactly_one(x[a,v,t] for v in instance.vertices)

    #vertex conflicts
    for v in instance.vertices:
        for t in range(T+1):
            model.add_at_most_one(x[a,v,t] for a in instance.agents)

    #(no swapping conflicts) for all edges u,v and agents a,b can't have them all be true at times t-1 and t as that would imply a swap
    for t in range(1,T+1):
        for u,v in instance.edges:
            for a,b in permutations(instance.agents,2):
                model.add_bool_or(
                    x[a,u,t-1].Not(),
                    x[b,v,t-1].Not(),
                    x[a,v,t].Not(),
                    x[b,u,t].Not()
                )

    #(agents must travel along edges) if x_{a,v,t-1}=1 then some vertex in the neighborhood of v (or v itself if a wait action) must be true for a,t.
    for a in instance.agents:
        for t in range(1,T+1):
            for v in instance.vertices:
                model.add_bool_or([~x[a, v, t-1]] + [x[a, u, t] for u in instance.closed_nbhds[v]])

    #all agents must start at their predetermined origin vertex, all agents must end at a station
    for a in instance.agents:
        model.add(x[a,instance.origins[a],0]==1)
        model.add_bool_or(x[a,s,T] for s in instance.stations)

    #all tasked agents must visit the pivot at some point
    for a in instance.tasked_agents:
        model.add_bool_or(x[a,p,t] for p in instance.pivots for t in range(T+1))

    return model

#create a boolean formula given a value for T. Anonymized model defines new decision variables for untasked agents.
def create_anon_model(instance,T):
    model = cp_model.CpModel()
    #VARIABLES
    x,y,z = {},{},{}
    #tasked agent location variables, vertex occupied by untasked agent variables
    for v in instance.vertices:
        for t in range(T + 1):
            for a in instance.tasked_agents:
                x[a, v, t] = model.NewBoolVar(f'x_{a}_{v}_{t}')
            y[v, t] = model.NewBoolVar(f'y_{v}_{t}')

    #flow variables for untasked agents
    for t in range(1,T+1):
        for u,v in instance.edges:
                z[u, v, t] = model.NewBoolVar(f'z_{u}_{v}_{t}')
        for v in instance.vertices:
                z[v, v, t] = model.NewBoolVar(f'z_{v}_{v}_{t}')
    
    #CONSTRAINTS
    #all tasked agents need to be at exactly one vertex per time step
    for a in instance.tasked_agents:
        for t in range(T+1):
            model.add_exactly_one(x[a,v,t] for v in instance.vertices)

    #vertex conflicts
    for v in instance.vertices:
        for t in range(T+1):
            model.add_at_most_one([y[v,t]] + [x[a,v,t] for a in instance.tasked_agents])

    #no tasked-tasked agent swapping conflicts
    for t in range(1,T+1):
        for u,v in instance.edges:
            for a,b in permutations(instance.tasked_agents,2):
                model.add_bool_or(
                    x[a,u,t-1].Not(),
                    x[b,v,t-1].Not(),
                    x[a,v,t].Not(),
                    x[b,u,t].Not()
                )
    #no untasked-tasked agent swapping conflicts
    for t in range(1,T+1):
        for u,v in instance.edges:
            for a in instance.tasked_agents:
                model.add_bool_or(
                    x[a,u,t-1].Not(),
                    x[a,v,t].Not(),
                    z[v,u,t].Not()
                )
    
    #no untasked-untasked agent swapping conflicts
    for t in range(1,T+1):
        for u,v in instance.edges:
            model.add_bool_or(z[u,v,t].Not(), z[v,u,t].Not())

    #tasked agents must travel along edges
    for a in instance.tasked_agents:
        for t in range(1,T+1):
            for v in instance.vertices:
                model.add_bool_or([~x[a, v, t-1]] + [x[a, u, t] for u in instance.closed_nbhds[v]])

    # Untasked agents must conserve flow in
    for t in range(1,T+1):
        for v in instance.vertices:
            #we want that y_{v,t} iff EO(z_{u,v,t}) for u in N[v]. This is equivalent to y_{v,t}=\sum_{u\in N[v]}z_{u,v,t}. Subtract y from both sides and then add 1. 1-y_{v,t}=~y_{v,t}. 
            model.add_exactly_one([z[u,v,t] for u in instance.closed_nbhds[v]] + [~y[v, t]])

    # Untasked agents must conserve flow out
    for t in range(T):
        for v in instance.vertices:
            model.add_exactly_one([z[v,u,t+1] for u in instance.closed_nbhds[v]] + [~y[v, t]])

    #tasked agents must start at their predetermined origin vertex
    for a in instance.tasked_agents:
        model.add(x[a,instance.origins[a],0]==1)
        
    #tasked agents must end at a station
    for a in instance.tasked_agents:
        model.add_at_least_one(x[a,s,T] for s in instance.stations)

    #untasked agent starts at a vertex iff the vertex is an untasked origin
    for v in instance.untasked_origins:
        model.add(y[v,0]==1)
    for v in instance.non_untasked_origins:
        model.add(y[v,0]==0)
        
    #non-stations must have no untasked agents at them at the last time step
    for v in instance.non_stations:
        model.add(y[v,T]==0)

    #all tasked agents must visit the pivot at some point
    for a in instance.tasked_agents:
        model.add_at_least_one(x[a,p,t] for p in instance.pivots for t in range(T+1))

    return model


def create_fully_anon_model(instance, T):
    model = cp_model.CpModel()
    
    #VARIABLES
    x_P, y_P = {}, {}  # Pivot-oriented variables
    x_S, y_S = {}, {}  # Station-oriented variables
    
    # Vertices: x_P only for non-pivots, x_S for all vertices
    for t in range(T + 1):
        for v in instance.vertices:
            x_S[v, t] = model.NewBoolVar(f'x_S_{v}_{t}')
            if v in instance.non_pivots:
                x_P[v, t] = model.NewBoolVar(f'x_P_{v}_{t}')
                
    # Edges: y_P only for out-edges from non-pivots, y_S for out-edges from all
    for t in range(1, T + 1):
        for v in instance.vertices:
            # wait actions
            y_S[v, v, t] = model.NewBoolVar(f'y_S_{v}_{v}_{t}')
            if v in instance.non_pivots:
                y_P[v, v, t] = model.NewBoolVar(f'y_P_{v}_{v}_{t}')
        #other edges
        for u, v in instance.edges:
            y_S[u, v, t] = model.NewBoolVar(f'y_S_{u}_{v}_{t}')
            y_S[v, u, t] = model.NewBoolVar(f'y_S_{v}_{u}_{t}')
            if u in instance.non_pivots:
                y_P[u, v, t] = model.NewBoolVar(f'y_P_{u}_{v}_{t}')
            if v in instance.non_pivots:
                y_P[v, u, t] = model.NewBoolVar(f'y_P_{v}_{u}_{t}')

    #CONSTRAINTS
    
    #Vertex conflict: at most one agent (pivot or station oriented) per non-pivot
    for t in range(T + 1):
        for v in instance.non_pivots:
            model.AddBoolOr([x_P[v, t].Not(), x_S[v, t].Not()])

    #Swapping conflicts: At most one flow in any direction over an edge
    for t in range(1, T + 1):
        for u, v in instance.edges:
            amo_list = [y_S[u, v, t], y_S[v, u, t]]
            #if the pivot flows exist, add these too
            if u in instance.non_pivots: amo_list.append(y_P[u, v, t])
            if v in instance.non_pivots: amo_list.append(y_P[v, u, t])

            model.add_at_most_one(amo_list)


    #Pivot-oriented in-flow to non-pivots (also has to be only from non-pivots)
    for t in range(1, T + 1):
        for v in instance.non_pivots:
            model.add_exactly_one([y_P[u,v,t] for u in instance.closed_nbhds[v] if u in instance.non_pivots] + [~x_P[v, t]])

    #Pivot-oriented out-flow from non-pivots (can be to any vertex)
    for t in range(T):
        for v in instance.non_pivots:
            model.add_exactly_one([y_P[v,u,t+1] for u in instance.closed_nbhds[v]] + [~x_P[v, t]])

    #Station-oriented in-flow to non-pivots
    for t in range(1, T + 1):
        for v in instance.non_pivots:
            model.add_exactly_one([y_S[u,v,t] for u in instance.closed_nbhds[v]] + [~x_S[v, t]])

    #Station-oriented out flow from all vertices (constraint is same for pivots, non-pivots) to all vertices
    for t in range(T):
        for v in instance.vertices:
            model.add_exactly_one([y_S[v,u,t+1] for u in instance.closed_nbhds[v]] + [~x_S[v, t]])

    #in flow into stations becomes station-oriented
    for t in range(1, T + 1):
        for v in instance.pivots:
            model.add_exactly_one(
                [y_S[u,v,t] for u in instance.closed_nbhds[v]] + 
                [y_P[u,v,t] for u in instance.closed_nbhds[v] if u in instance.non_pivots]
                + [~x_S[v, t]]
            )


    #Initial States
    for v in instance.vertices:
        is_untasked_origin = v in instance.untasked_origins
        is_tasked_origin = v in instance.tasked_origins
        is_pivot = v in instance.pivots

        if is_untasked_origin:
            model.Add(x_S[v, 0] == 1)
            if not is_pivot: 
                model.Add(x_P[v, 0] == 0)
            
        elif is_tasked_origin:
            if is_pivot:
                model.Add(x_S[v, 0] == 1)
            else:
                model.Add(x_P[v, 0] == 1)
                model.Add(x_S[v, 0] == 0)
                
        else: # Neither tasked nor untasked origin
            model.Add(x_S[v, 0] == 0)
            if not is_pivot: 
                model.Add(x_P[v, 0] == 0)

    #Ending States
    for v in instance.vertices:
        # No pivot-oriented agents anywhere
        if v in instance.non_pivots:
            model.Add(x_P[v, T] == 0)
            
        # Station-oriented agents only at stations
        if v in instance.non_stations:
            model.Add(x_S[v, T] == 0)

    return model

def makespan_iterative_search(return_dict, inst, model_type, min_t):
    '''
    Main iterative solver for finding the optimal makespan. Tests possible T values starting at lower bound, incrementing until finds a feasible T.

    Args: return dictionary that 
    Returns
    '''
    start_time = time.perf_counter()
    current_T = min_t

    while True:
        return_dict["current_T"]=current_T
        print(f"Testing T={current_T}")

        # Build the model
        if model_type == "untasked-anon":
            model = create_anon_model(inst, current_T)
        elif model_type == "base":
            model = create_base_model(inst, current_T)
        elif model_type == "fully-anon":
            model = create_fully_anon_model(inst, current_T)
        else:
            raise ValueError("Unknown model type")
            
        solver = cp_model.CpSolver()
        status = solver.Solve(model)

        if status in [cp_model.FEASIBLE, cp_model.OPTIMAL]:
            # Save the result to the shared dictionary instead of returning it directly
            return_dict['result'] = ("SOLVED", current_T, time.perf_counter() - start_time)
            return # Exit the loop and function
            
        elif status == cp_model.INFEASIBLE:
            current_T += 1

def makespan_solver_with_timeout(inst, model_type, min_t, timeout_seconds=60.0):
    """
    Wrapper function for makespan_iterative_solver that will time it out if it takes too long

    Args: PS-MAPF instance to solve, model type to use (e.g. base, anon untasked, fully anon), lower bound for T, and time to give the program before timing it out
    Returns: solved status (e.g. timeout OR solved), optimal makespan, solving time
    """
    start_time = time.perf_counter()
    
    #create a shared dictionary between threads (since we can't return values from a thread)
    manager = multiprocessing.Manager()
    return_dict = manager.dict()
    
    #create a new process, telling it what function to run and what arguments to give it
    p = multiprocessing.Process(
        target=makespan_iterative_search, 
        args=(return_dict, inst, model_type, min_t) #making sure to give it the return dictionary to fill out
    )
    
    p.start() #start the process
    p.join(timeout_seconds) #the main program (this function) now waits for the process to join with it for the given amount of seconds. If not done in time, we move to the next line of code
    
    #if we moved to this line and the process is still going, that means we timed out.
    if p.is_alive():
        p.terminate() #kill the process and bring it back to here 
        p.join()      
        
        last_evaluated_T = return_dict["current_T"]

        #return timeout accordingly
        print("timeout")
        return "TIMEOUT", last_evaluated_T, time.perf_counter() - start_time 
        
    #otherwise we did not time out, so return the result.
    return return_dict.get('result') 





