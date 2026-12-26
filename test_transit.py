import time
from transit import load_transit, affected_routes

t = time.time()
lines = load_transit()
print(f"Loaded {len(lines)} route directions in {time.time() - t:.1f} s")

# Put a test closure in the middle of the first route
ln = lines[0]
mid = ln["shape"][len(ln["shape"]) // 2]
closure = {"lat": float(mid[0]), "lng": float(mid[1]), "radius": 60}
print(f"\nTest closure at {mid[0]:.5f}, {mid[1]:.5f}")

hits = affected_routes(lines, [closure])
print(f"Affects {len(hits)} route directions:")
for h in hits[:8]:
    b = h["before"]["name"] if h["before"] else "none"
    a = h["after"]["name"] if h["after"] else "none"
    print(f"  {h['name']} to {h['headsign']}")
    print(f"    last stop before: {b}")
    print(f"    first stop after: {a}")
    print(f"    stops inside closure: {h['blocked_stops']}")