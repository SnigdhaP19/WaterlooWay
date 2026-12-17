import time
from graph import load_graph, get_route, apply_closures

# Two points in Waterloo as (lat, lng)
START = (43.4727, -80.5420)   # near the Davis Centre, University of Waterloo
END = (43.4655, -80.5225)     # near Waterloo Public Square, uptown

print("Loading map...")
t = time.time()
G = load_graph()
print(f"Loaded {len(G.nodes)} nodes in {time.time() - t:.1f} seconds\n")

# 1. Normal route
route1 = get_route(G, START, END)
if route1 is None:
    print("No route found. Try different START and END points.")
    raise SystemExit

print("ROUTE 1 (no closures)")
print(f"  Distance: {route1['distance_m']} m")
print(f"  Walking time: {route1['minutes']} min")
print(f"  Points on route: {len(route1['coordinates'])}\n")

# 2. Put a closure at the middle of that route
mid = route1["coordinates"][len(route1["coordinates"]) // 2]
closure = {"lat": mid[0], "lng": mid[1], "radius": 30}
print(f"Adding a closure at {mid[0]:.5f}, {mid[1]:.5f}\n")

blocked = apply_closures(G, [closure])
print(f"  Blocked {len(blocked)} edges\n")

# 3. Route again with the closure
route2 = get_route(G, START, END, blocked)
if route2 is None:
    print("ROUTE 2: no route exists around the closure.")
else:
    print("ROUTE 2 (with closure)")
    print(f"  Distance: {route2['distance_m']} m")
    print(f"  Walking time: {route2['minutes']} min")
    print(f"  Points on route: {len(route2['coordinates'])}\n")

    extra_m = route2["distance_m"] - route1["distance_m"]
    extra_min = round(route2["minutes"] - route1["minutes"], 1)
    print(f"Detour adds {extra_m} m and {extra_min} min")

    if route1["coordinates"] != route2["coordinates"]:
        print("PASS: the route changed around the closure.")
    else:
        print("FAIL: the route did not change.")