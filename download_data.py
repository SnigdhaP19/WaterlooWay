import osmnx as ox
G = ox.graph_from_place("Waterloo, Ontario, Canada", network_type="walk")
ox.save_graphml(G, "waterloo.graphml")
print(len(G.nodes), "nodes,", len(G.edges), "edges")
