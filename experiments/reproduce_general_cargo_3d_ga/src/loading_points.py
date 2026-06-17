from __future__ import annotations

from .geometry import inside_hold


def sort_loading_points(points: set[tuple[float, float, float]]) -> list[tuple[float, float, float]]:
    return sorted(points, key=lambda point: (point[1], point[0], point[2]))


def generated_points_for(box: dict) -> list[tuple[float, float, float]]:
    return [
        (box["x"] + box["length"], box["y"], box["z"]),
        (box["x"], box["y"] + box["width"], box["z"]),
        (box["x"], box["y"], box["z"] + box["height"]),
    ]


def point_inside_box(point: tuple[float, float, float], box: dict) -> bool:
    x, y, z = point
    return (
        box["x"] <= x < box["x"] + box["length"]
        and box["y"] <= y < box["y"] + box["width"]
        and box["z"] <= z < box["z"] + box["height"]
    )


def prune_loading_points(points: set[tuple[float, float, float]], placed: list[dict], hold: dict) -> set[tuple[float, float, float]]:
    pruned: set[tuple[float, float, float]] = set()
    for point in points:
        probe = {"x": point[0], "y": point[1], "z": point[2], "length": 1, "width": 1, "height": 1}
        if not inside_hold(probe, hold):
            continue
        if any(point_inside_box(point, item) for item in placed):
            continue
        pruned.add(point)
    return pruned


def update_loading_points(points: set[tuple[float, float, float]], placed_box: dict, placed: list[dict], hold: dict) -> set[tuple[float, float, float]]:
    points.discard((placed_box["x"], placed_box["y"], placed_box["z"]))
    for point in generated_points_for(placed_box):
        points.add(point)
    return prune_loading_points(points, placed, hold)

