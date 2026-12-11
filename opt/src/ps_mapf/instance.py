class PS_MAPF_Instance:
    def __init__(self, vertices, adjacency_list, edges, pivots, stations, tasked_agents, untasked_agents, origins):
        '''
        Object that stores a PS-MAPF instance, arguments/attributes described below
        '''
        self.vertices = vertices          # List of vertex IDs

        #generating the adjacency list/edge set given the other
        if adjacency_list is not None: 
            # Dict mapping vertex to list of neighbor vertices
            self.adjacency_list = adjacency_list
            self.edges = self.generate_edges() 
        elif edges is not None: 
            #set of edges
            self.edges = edges
            self.adjacency_list = self.generate_adj_list()
        
        self.pivots = set(pivots)         #pivot set
        self.stations = set(stations)     #station set

        self.tasked_agents = set(tasked_agents)     #tasked agent set
        self.untasked_agents = set(untasked_agents) #untasked agent set
        self.agents = self.tasked_agents.union(self.untasked_agents) #agent set
     
        self.origins = origins # Dictionary mapping agents to origin vertices

        #Computing additional attributes
        self.vertex_set = set(self.vertices)
        self.untasked_origins = [self.origins[a] for a in self.untasked_agents] 
        self.non_untasked_origins = self.vertex_set.difference(self.untasked_origins)
        self.tasked_origins = [self.origins[a] for a in self.tasked_agents]
        self.non_stations = self.vertex_set.difference(self.stations)
        self.non_pivots = self.vertex_set.difference(self.pivots)
        self.closed_nbhds = self.generate_closed_nbhds() #set of neighbors including the vertex itself

    def generate_edges(self):
        #given an adjacency list, generates a set of edges (as directed edges in both directions)
        edges = set()
        for node, neighbors in self.adjacency_list.items():
            for neighbor in neighbors:
                #Don't sort the pair so edges appear in both directions
                edges.add((node, neighbor))
        return edges

    def generate_adj_list(self):
        #generate an adjacency list given a set of edges
        adj_list = {}
        for u, v in self.edges:
            if u not in adj_list:
                adj_list[u]=[]
            if v not in adj_list:
                adj_list[v]=[]
            adj_list[u].append(v)
            adj_list[v].append(u)

        return adj_list

    def generate_closed_nbhds(self):
        #create a dictionary of closed neighborhoods by appending to adj lists.
        cn = {}
        for v in self.vertices:
            cn[v] = list(self.adjacency_list[v])
            cn[v].append(v)
        return cn
