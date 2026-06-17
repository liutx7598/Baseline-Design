from __future__ import annotations

EPS = 1e-9


def _value(obj, key: str, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, obj[key] if key in obj else default)


def rotate_horizontal(cargo: dict) -> dict:
    rotated = dict(cargo)
    rotated["length"], rotated["width"] = cargo["width"], cargo["length"]
    return rotated


def box_bounds(cargo: dict) -> dict:
    x = float(_value(cargo, "x", 0))
    y = float(_value(cargo, "y", 0))
    z = float(_value(cargo, "z", 0))
    length = float(_value(cargo, "length"))
    width = float(_value(cargo, "width"))
    height = float(_value(cargo, "height"))
    return {
        "x_min": x,
        "x_max": x + length,
        "y_min": y,
        "y_max": y + width,
        "z_min": z,
        "z_max": z + height,
    }


def boxes_overlap(a: dict, b: dict) -> bool:
    ab = box_bounds(a)
    bb = box_bounds(b)
    return (
        ab["x_min"] < bb["x_max"] - EPS
        and ab["x_max"] > bb["x_min"] + EPS
        and ab["y_min"] < bb["y_max"] - EPS
        and ab["y_max"] > bb["y_min"] + EPS
        and ab["z_min"] < bb["z_max"] - EPS
        and ab["z_max"] > bb["z_min"] + EPS
    )


def normalize_hold(hold: dict) -> dict:
    return {
        "length": float(hold.get("length", hold.get("hold_length"))),
        "width": float(hold.get("width", hold.get("hold_width"))),
        "height": float(hold.get("height", hold.get("hold_height"))),
        "max_load": float(hold.get("max_load", float("inf"))),
    }


def inside_hold(box: dict, hold: dict) -> bool:
    hold = normalize_hold(hold)
    bounds = box_bounds(box)
    return (
        bounds["x_min"] >= -EPS
        and bounds["y_min"] >= -EPS
        and bounds["z_min"] >= -EPS
        and bounds["x_max"] <= hold["length"] + EPS
        and bounds["y_max"] <= hold["width"] + EPS
        and bounds["z_max"] <= hold["height"] + EPS
    )


def footprint_overlap_area(a: dict, b: dict) -> float:
    ab = box_bounds(a)
    bb = box_bounds(b)
    overlap_x = max(0.0, min(ab["x_max"], bb["x_max"]) - max(ab["x_min"], bb["x_min"]))
    overlap_y = max(0.0, min(ab["y_max"], bb["y_max"]) - max(ab["y_min"], bb["y_min"]))
    return overlap_x * overlap_y


def footprints_overlap(a: dict, b: dict) -> bool:
    return footprint_overlap_area(a, b) > EPS


def supported_by_floor_or_cargo(candidate: dict, placed: list[dict]) -> bool:
    if float(candidate["z"]) <= EPS:
        return True
    needed = float(candidate["length"]) * float(candidate["width"])
    supported = 0.0
    for other in placed:
        if abs((float(other["z"]) + float(other["height"])) - float(candidate["z"])) <= EPS:
            supported += footprint_overlap_area(candidate, other)
    return supported + EPS >= needed


def total_weight_ok(placed: list[dict], candidate: dict, max_load: float) -> bool:
    return sum(float(item["weight"]) for item in placed) + float(candidate["weight"]) <= float(max_load) + EPS
