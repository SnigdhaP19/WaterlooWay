import numpy as np
import osmnx as ox
import networkx as nx

GRAPH_FILE = "waterloo.graphml"
WALK_SPEED_KMH = 5
DEFAULT_RADIUS_M = 30

# Walking only: how much longer to treat each path type, so the router prefers sidewalks
WALK_PENALTY = {
    "footway": 1.0, "pedestrian": 1.0, "living_street": 1.0, "residential": 1.0,
    "tertiary": 1.0, "secondary": 1.0, "primary": 1.1, "unclassified": 1.2,
    "path": 2.0, "service": 2.5, "track": 4.0,
}


def _walk_penalty(a):
    hw = a.get("highway", "")
    if isinstance(hw, list):
        hw = hw[0]
    p = WALK_PENALTY.get(hw, 1.5)
    if a.get("service") in ("parking_aisle", "driveway", "alley"):
        p = max(p, 3.0)
    return p


def load_graph(path=GRAPH_FILE):
    """Load the saved Waterloo walking network from disk."""
    return ox.load_graphml(path)


def _haversine_m(lat1, lng1, lat2, lng2):
    """Distance in metres between one point and arrays of points."""
    R = 6371000
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = p2 - p1
    dlmb = np.radians(lng2) - np.radians(lng1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def apply_closures(G, closures):
    """
    Return a set of blocked edges (u, v) for a list of closures.
    Each closure is a dict: {"lat": 43.47, "lng": -80.54, "radius": 30}
    (radius in metres is optional).
    The graph itself is not changed, so it can be reused for every request.
    """
    blocked = set()
    if not closures:
        return blocked

    node_ids = list(G.nodes)
    lats = np.array([G.nodes[n]["y"] for n in node_ids])
    lngs = np.array([G.nodes[n]["x"] for n in node_ids])

    for c in closures:
        lat, lng = c["lat"], c["lng"]
        radius = c.get("radius", DEFAULT_RADIUS_M)

        # 1. The edge closest to the pin (covers closures mid-segment)
        u, v, _ = ox.distance.nearest_edges(G, lng, lat)
        blocked.add((u, v))
        blocked.add((v, u))

        # 2. Every edge touching a node within the radius
        dist = _haversine_m(lat, lng, lats, lngs)
        for i in np.where(dist <= radius)[0]:
            n = node_ids[i]
            for nb in G.successors(n):
                blocked.add((n, nb))
            for nb in G.predecessors(n):
                blocked.add((nb, n))

    return blocked


def get_route(G, start, end, blocked=None, speed_kmh=WALK_SPEED_KMH, prefer_sidewalks=False):
    """
    Shortest walking route from start to end.
    start and end are (lat, lng) tuples.
    Returns a dict with coordinates, distance_m, minutes, or None if no route exists.
    """
    blocked = blocked or set()

    # Note: nearest_nodes takes X (longitude) first, then Y (latitude)
    s = ox.distance.nearest_nodes(G, start[1], start[0])
    e = ox.distance.nearest_nodes(G, end[1], end[0])

    def weight(u, v, d):
        if (u, v) in blocked:
            return None  # None hides the edge, so the router must go around
        if prefer_sidewalks:
            return min(a.get("length", 1) * _walk_penalty(a) for a in d.values())
        return min(a.get("length", 1) for a in d.values())
    try:
        path = nx.shortest_path(G, s, e, weight=weight)
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None

    coords = [(G.nodes[n]["y"], G.nodes[n]["x"]) for n in path]

    dist = 0
    for u, v in zip(path[:-1], path[1:]):
        dist += min(a.get("length", 1) for a in G[u][v].values())

    minutes = dist / 1000 / speed_kmh * 60
    return {
        "coordinates": coords,
        "distance_m": round(dist),
        "minutes": round(minutes, 1),
    }