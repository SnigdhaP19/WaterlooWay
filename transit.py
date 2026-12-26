import math
import numpy as np
import pandas as pd

GTFS = "gtfs"


def _project(coords, lat0, lng0):
    """Convert lat/lng points to flat metres around (lat0, lng0). Fine at city scale."""
    arr = np.asarray(coords, dtype=float)
    x = (arr[:, 1] - lng0) * math.cos(math.radians(lat0)) * 111320
    y = (arr[:, 0] - lat0) * 110540
    return np.column_stack([x, y])


def _seg_dist_to_origin(P):
    """Distance from the origin to each segment of a polyline."""
    A, B = P[:-1], P[1:]
    d = B - A
    denom = (d ** 2).sum(axis=1)
    denom[denom == 0] = 1e-9
    t = np.clip(-(A * d).sum(axis=1) / denom, 0, 1)
    C = A + d * t[:, None]
    return np.hypot(C[:, 0], C[:, 1])


def load_transit(folder=GTFS):
    """Load bus routes: for each route and direction, its most common path and stops."""
    routes = pd.read_csv(f"{folder}/routes.txt", dtype=str).fillna("")
    routes = routes[routes["route_type"] == "3"]  # buses only, skips ION light rail

    trips = pd.read_csv(
        f"{folder}/trips.txt", dtype=str,
        usecols=["route_id", "trip_id", "direction_id", "shape_id", "trip_headsign"],
    )
    trips = trips[trips["route_id"].isin(routes["route_id"])].dropna(subset=["shape_id"])
    trips["direction_id"] = trips["direction_id"].fillna("0")

    # Most common shape per route and direction, plus one trip that uses it
    keys = ["route_id", "direction_id", "shape_id"]
    counts = trips.groupby(keys).size().reset_index(name="n")
    best = counts.sort_values("n", ascending=False).drop_duplicates(["route_id", "direction_id"])
    rep = best.merge(trips.drop_duplicates(keys), on=keys)

    shapes = pd.read_csv(f"{folder}/shapes.txt", dtype={"shape_id": str})
    shapes = shapes[shapes["shape_id"].isin(rep["shape_id"])]
    shapes = shapes.sort_values(["shape_id", "shape_pt_sequence"])
    shape_pts = {
        sid: g[["shape_pt_lat", "shape_pt_lon"]].to_numpy()
        for sid, g in shapes.groupby("shape_id")
    }

    stops = pd.read_csv(
        f"{folder}/stops.txt", dtype={"stop_id": str},
        usecols=["stop_id", "stop_name", "stop_lat", "stop_lon"],
    ).set_index("stop_id")

    st = pd.read_csv(
        f"{folder}/stop_times.txt", dtype={"trip_id": str, "stop_id": str},
        usecols=["trip_id", "stop_id", "stop_sequence"],
    )
    st = st[st["trip_id"].isin(rep["trip_id"])].sort_values(["trip_id", "stop_sequence"])
    stops_by_trip = {tid: g["stop_id"].tolist() for tid, g in st.groupby("trip_id")}

    names = routes.set_index("route_id")
    lines = []
    for r in rep.itertuples():
        pts = shape_pts.get(r.shape_id)
        sids = [s for s in stops_by_trip.get(r.trip_id, []) if s in stops.index]
        if pts is None or len(pts) < 2 or not sids:
            continue
        sd = stops.loc[sids]
        stop_ll = sd[["stop_lat", "stop_lon"]].to_numpy()
        # Where along the route line each stop sits (index of nearest line point)
        d2 = ((pts[None, :, 0] - stop_ll[:, None, 0]) ** 2
              + ((pts[None, :, 1] - stop_ll[:, None, 1]) * 0.72) ** 2)
        rt = names.loc[r.route_id]
        lines.append({
            "name": f"{rt['route_short_name']} {rt['route_long_name']}".strip(),
            "headsign": "" if pd.isna(r.trip_headsign) else r.trip_headsign,
            "shape": pts,
            "stop_names": sd["stop_name"].tolist(),
            "stop_ll": stop_ll,
            "stop_idx": d2.argmin(axis=1),
        })
    return lines


def _stop(ln, i):
    return {
        "name": ln["stop_names"][i],
        "lat": float(ln["stop_ll"][i][0]),
        "lng": float(ln["stop_ll"][i][1]),
    }


def affected_routes(lines, closures):
    """Bus routes that pass through a closure, with the stops either side of it."""
    out = []
    for ln in lines:
        hit = []
        for c in closures:
            P = _project(ln["shape"], c["lat"], c["lng"])
            near = np.where(_seg_dist_to_origin(P) <= c.get("radius", 30))[0]
            hit.extend(near.tolist())
        if not hit:
            continue
        lo, hi = min(hit), max(hit) + 1
        idx = ln["stop_idx"]
        inside = np.where((idx >= lo) & (idx <= hi))[0]
        before = np.where(idx < lo)[0]
        after = np.where(idx > hi)[0]
        out.append({
            "name": ln["name"],
            "headsign": ln["headsign"],
            "shape": ln["shape"].tolist(),
            "blocked_stops": int(len(inside)),
            "before": _stop(ln, before[-1]) if len(before) else None,
            "after": _stop(ln, after[0]) if len(after) else None,
        })
    return out