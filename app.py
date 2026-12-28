import json
import threading
import uuid
from datetime import datetime, timedelta, timezone

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from graph import load_graph, get_route, apply_closures
from transit import load_transit, affected_routes

app = Flask(__name__, static_folder="static", static_url_path="")
CORS(app)

CLOSURES_FILE = "closures.json"
lock = threading.Lock()

# Default lifetime (hours) for each closure type
CLOSURE_HOURS = {
    "construction": 168,
    "road_closed": 24,
    "sidewalk_closed": 72,
    "snow_ice": 24,
    "other": 24,
}

print("Loading maps...")
GRAPHS = {
    "walk": load_graph("waterloo.graphml"),
    "drive": load_graph("waterloo_drive.graphml"),
}
SPEED_KMH = {"walk": 5, "drive": 35}
# Which closure types block which mode (a closed sidewalk does not stop cars)
BLOCKS = {
    "walk": {"construction", "road_closed", "sidewalk_closed", "snow_ice", "other"},
    "drive": {"construction", "road_closed", "snow_ice", "other"},
}
G = GRAPHS["walk"]  # used below to work out the map bounds
LINES = load_transit()
print(f"Loaded {len(LINES)} bus route directions")
_lats = [d["y"] for _, d in G.nodes(data=True)]
_lngs = [d["x"] for _, d in G.nodes(data=True)]
MARGIN = 0.01  # about 1 km
BOUNDS = (min(_lats) - MARGIN, max(_lats) + MARGIN,
          min(_lngs) - MARGIN, max(_lngs) + MARGIN)
print(f"Map ready: {len(G.nodes)} nodes")


def in_bounds(lat, lng):
    return BOUNDS[0] <= lat <= BOUNDS[1] and BOUNDS[2] <= lng <= BOUNDS[3]


def now():
    return datetime.now(timezone.utc)


def read_closures():
    try:
        with open(CLOSURES_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def write_closures(items):
    with open(CLOSURES_FILE, "w") as f:
        json.dump(items, f, indent=2)


def active_closures():
    """Return closures that haven't expired, and drop expired ones from the file."""
    with lock:
        items = read_closures()
        live = [c for c in items
                if datetime.fromisoformat(c["expires"]) > now()]
        if len(live) != len(items):
            write_closures(live)
        return live


DEMO_FILE = "demo_closures.json"


def seed_demo_closures():
    """If there are no active closures, load the demo ones with fresh expiry times."""
    if active_closures():
        return
    try:
        with open(DEMO_FILE) as f:
            demos = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return
    items = [{
        "id": uuid.uuid4().hex[:8],
        "lat": d["lat"],
        "lng": d["lng"],
        "type": d.get("type", "other"),
        "source": d.get("source", "resident"),
        "radius": d.get("radius", 30),
        "created": now().isoformat(),
        "expires": (now() + timedelta(days=30)).isoformat(),
    } for d in demos]
    with lock:
        write_closures(items)
    print(f"Seeded {len(items)} demo closures")


seed_demo_closures()


@app.get("/")
def home():
    return send_from_directory("static", "index.html")


@app.get("/route")
def route():
    try:
        start = (float(request.args["start_lat"]), float(request.args["start_lng"]))
        end = (float(request.args["end_lat"]), float(request.args["end_lng"]))
    except (KeyError, ValueError):
        return jsonify(error="Need start_lat, start_lng, end_lat, end_lng as numbers"), 400

    if not (in_bounds(*start) and in_bounds(*end)):
        return jsonify(error="Start or end is outside the map area"), 400

    mode = request.args.get("mode", "walk")
    if mode not in GRAPHS:
        return jsonify(error="mode must be walk or drive"), 400
    Gm, speed = GRAPHS[mode], SPEED_KMH[mode]

    closures = [c for c in active_closures() if c["type"] in BLOCKS[mode]]

    normal = get_route(Gm, start, end, speed_kmh=speed, prefer_sidewalks=(mode == "walk"))
    if normal is None:
        return jsonify(error=f"No {mode} route found between those points"), 404

    blocked = apply_closures(Gm, closures)
    detour = get_route(Gm, start, end, blocked, speed, mode == "walk") if blocked else normal

    result = {
        "normal": normal,
        "detour": detour,
        "active_closures": len(closures),
        "affected": False,
        "no_route_around_closure": detour is None,
        "extra_m": 0,
        "extra_min": 0,
    }
    if detour is not None:
        result["affected"] = detour["coordinates"] != normal["coordinates"]
        result["extra_m"] = detour["distance_m"] - normal["distance_m"]
        result["extra_min"] = round(detour["minutes"] - normal["minutes"], 1)
    return jsonify(result)


@app.get("/closures")
def list_closures():
    return jsonify(active_closures())


@app.post("/closure")
def add_closure():
    data = request.get_json(silent=True) or {}
    try:
        lat, lng = float(data["lat"]), float(data["lng"])
    except (KeyError, TypeError, ValueError):
        return jsonify(error="Need lat and lng as numbers"), 400
    if not in_bounds(lat, lng):
        return jsonify(error="Location is outside the map area"), 400

    ctype = data.get("type", "other")
    if ctype not in CLOSURE_HOURS:
        return jsonify(error=f"type must be one of {list(CLOSURE_HOURS)}"), 400

    try:
        hours = float(data.get("duration_hours", CLOSURE_HOURS[ctype]))
        radius = float(data.get("radius", 30))
    except (TypeError, ValueError):
        return jsonify(error="duration_hours and radius must be numbers"), 400
    hours = max(0.1, min(hours, 24 * 30))   # between 6 minutes and 30 days
    radius = max(10, min(radius, 150))      # between 10 m and 150 m

    closure = {
        "id": uuid.uuid4().hex[:8],
        "lat": lat,
        "lng": lng,
        "type": ctype,
        "source": "resident",
        "radius": radius,
        "created": now().isoformat(),
        "expires": (now() + timedelta(hours=hours)).isoformat(),
    }
    with lock:
        items = read_closures()
        items.append(closure)
        write_closures(items)
    return jsonify(closure), 201


@app.get("/transit")
def bus_routes():
    live = active_closures()
    road = [c for c in live if c["type"] in BLOCKS["drive"]]
    hits = affected_routes(LINES, road)

    # Walking bypass avoids only closed sidewalks (a closed road still has walkable edges)
    Gw = GRAPHS["walk"]
    walk_blocked = apply_closures(Gw, [c for c in live if c["type"] == "sidewalk_closed"])
    for h in hits:
        h["bridge"] = None
        if h["before"] and h["after"]:
            b = (h["before"]["lat"], h["before"]["lng"])
            a = (h["after"]["lat"], h["after"]["lng"])
            walk = get_route(Gw, b, a, walk_blocked, prefer_sidewalks=True)
            if walk and walk["distance_m"] <= 1500:   # longer than that is not a real bypass
                h["bridge"] = walk
    return jsonify(hits)


@app.delete("/closure/<closure_id>")
def delete_closure(closure_id):
    with lock:
        items = read_closures()
        kept = [c for c in items if c["id"] != closure_id]
        if len(kept) == len(items):
            return jsonify(error="No closure with that id"), 404
        write_closures(kept)
    return jsonify(deleted=closure_id)


if __name__ == "__main__":
    app.run(port=5000, debug=False)