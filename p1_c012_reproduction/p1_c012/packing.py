from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from .data import CargoPiece, Hold

EPS = 1e-9


@dataclass(frozen=True)
class ReloadingResult:
    by_port: dict[int, int]

    @property
    def total(self) -> int:
        return sum(self.by_port.values())


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    errors: list[str] = field(default_factory=list)


@dataclass
class PlacementSolution:
    placements: list[dict]
    hold: Hold
    reloading: ReloadingResult
    objective: float

    @property
    def loaded_count(self) -> int:
        return len(self.placements)

    @property
    def loaded_volume(self) -> int:
        return sum(item["length"] * item["width"] * item["height"] for item in self.placements)

    @property
    def loaded_weight(self) -> int:
        return sum(item["weight"] for item in self.placements)

    @property
    def utilization(self) -> float:
        return self.loaded_volume / self.hold.volume

    @property
    def reloading_total(self) -> int:
        return self.reloading.total


def place_sequence(
    sequence: Iterable[CargoPiece],
    hold: Hold,
    alpha: float | None = None,
    beta: float = 0.2,
    enforce_weight: bool = False,
) -> PlacementSolution:
    alpha = alpha if alpha is not None else 1 / (hold.volume / 100)
    placements: list[dict] = []
    points: set[tuple[int, int, int]] = {(0, 0, 0)}
    total_weight = 0

    for cargo in sequence:
        placement = _find_placement(cargo, placements, points, hold, total_weight, enforce_weight)
        if placement is None:
            continue
        placements.append(placement)
        total_weight += cargo.weight
        _update_points(points, placement, placements, hold)

    reloading = count_reloading_operations(placements, port_count=8)
    objective = alpha * sum(item["length"] * item["width"] * item["height"] for item in placements) - beta * reloading.total
    return PlacementSolution(placements=placements, hold=hold, reloading=reloading, objective=objective)


def validate_placements(placements: list[dict], hold: Hold, check_weight: bool = False) -> ValidationResult:
    errors: list[str] = []
    total_weight = sum(item["weight"] for item in placements)
    if check_weight and total_weight > hold.max_weight:
        errors.append(f"loaded weight {total_weight} exceeds hold limit {hold.max_weight}")

    for index, item in enumerate(placements):
        if item["x"] < 0 or item["y"] < 0 or item["z"] < 0:
            errors.append(f"{item['piece_id']} has negative coordinate")
        if item["x"] + item["length"] > hold.length + EPS:
            errors.append(f"{item['piece_id']} exceeds hold length")
        if item["y"] + item["width"] > hold.width + EPS:
            errors.append(f"{item['piece_id']} exceeds hold width")
        if item["z"] + item["height"] > hold.height + EPS:
            errors.append(f"{item['piece_id']} exceeds hold height")
        if not _is_supported(item, placements[:index]):
            errors.append(f"{item['piece_id']} is not fully supported")

    for i, first in enumerate(placements):
        for second in placements[i + 1 :]:
            if _overlaps_3d(first, second):
                errors.append(f"{first['piece_id']} overlaps {second['piece_id']}")

    return ValidationResult(valid=not errors, errors=errors)


def count_reloading_operations(placements: list[dict], port_count: int) -> ReloadingResult:
    remaining = [dict(item) for item in placements]
    by_port = {port: 0 for port in range(1, port_count + 1)}

    for port in range(1, port_count + 1):
        same_port = sorted((item for item in remaining if item["port"] == port), key=lambda item: item["z"], reverse=True)
        for target in same_port:
            if target not in remaining:
                continue
            blockers = _collect_blockers(target, remaining, port)
            by_port[port] += len(blockers)
            remaining = [item for item in remaining if item["piece_id"] != target["piece_id"]]

    return ReloadingResult(by_port=by_port)


def _find_placement(
    cargo: CargoPiece,
    placements: list[dict],
    points: set[tuple[int, int, int]],
    hold: Hold,
    total_weight: int,
    enforce_weight: bool,
) -> dict | None:
    if enforce_weight and total_weight + cargo.weight > hold.max_weight:
        return None
    for point in sorted(points, key=lambda point: (point[2], point[1], point[0])):
        for length, width, rotated in ((cargo.length, cargo.width, False), (cargo.width, cargo.length, True)):
            candidate = {
                "piece_id": cargo.piece_id,
                "cargo_type": cargo.cargo_type,
                "port": cargo.port,
                "x": point[0],
                "y": point[1],
                "z": point[2],
                "length": length,
                "width": width,
                "height": cargo.height,
                "weight": cargo.weight,
                "rotated": rotated,
            }
            if _fits(candidate, hold) and not any(_overlaps_3d(candidate, item) for item in placements) and _is_supported(candidate, placements):
                return candidate
    return None


def _update_points(points: set[tuple[int, int, int]], placement: dict, placements: list[dict], hold: Hold) -> None:
    points.discard((placement["x"], placement["y"], placement["z"]))
    candidates = [
        (placement["x"] + placement["length"], placement["y"], placement["z"]),
        (placement["x"], placement["y"] + placement["width"], placement["z"]),
        (placement["x"], placement["y"], placement["z"] + placement["height"]),
    ]
    for point in candidates:
        probe = {"x": point[0], "y": point[1], "z": point[2], "length": 1, "width": 1, "height": 1}
        if point[0] < hold.length and point[1] < hold.width and point[2] < hold.height and not any(_contains_point(item, point) for item in placements):
            points.add(point)
    stale = [point for point in points if point[0] >= hold.length or point[1] >= hold.width or point[2] >= hold.height or any(_contains_point(item, point) for item in placements)]
    for point in stale:
        points.discard(point)


def _fits(item: dict, hold: Hold) -> bool:
    return item["x"] + item["length"] <= hold.length + EPS and item["y"] + item["width"] <= hold.width + EPS and item["z"] + item["height"] <= hold.height + EPS


def _contains_point(item: dict, point: tuple[int, int, int]) -> bool:
    return (
        item["x"] <= point[0] < item["x"] + item["length"]
        and item["y"] <= point[1] < item["y"] + item["width"]
        and item["z"] <= point[2] < item["z"] + item["height"]
    )


def _is_supported(item: dict, placements: list[dict]) -> bool:
    if item["z"] == 0:
        return True
    bottom_area = item["length"] * item["width"]
    covered = 0
    for other in placements:
        if abs(other["z"] + other["height"] - item["z"]) > EPS:
            continue
        overlap_x = max(0, min(item["x"] + item["length"], other["x"] + other["length"]) - max(item["x"], other["x"]))
        overlap_y = max(0, min(item["y"] + item["width"], other["y"] + other["width"]) - max(item["y"], other["y"]))
        covered += overlap_x * overlap_y
    return covered + EPS >= bottom_area


def _overlaps_3d(first: dict, second: dict) -> bool:
    return (
        first["x"] < second["x"] + second["length"] - EPS
        and first["x"] + first["length"] > second["x"] + EPS
        and first["y"] < second["y"] + second["width"] - EPS
        and first["y"] + first["width"] > second["y"] + EPS
        and first["z"] < second["z"] + second["height"] - EPS
        and first["z"] + first["height"] > second["z"] + EPS
    )


def _overlaps_xy(first: dict, second: dict) -> bool:
    return (
        first["x"] < second["x"] + second["length"] - EPS
        and first["x"] + first["length"] > second["x"] + EPS
        and first["y"] < second["y"] + second["width"] - EPS
        and first["y"] + first["width"] > second["y"] + EPS
    )


def _collect_blockers(target: dict, remaining: list[dict], current_port: int) -> set[str]:
    blockers: set[str] = set()
    stack = [target]
    seen = {target["piece_id"]}
    while stack:
        item = stack.pop()
        for other in remaining:
            if other["piece_id"] in seen:
                continue
            if other["port"] <= current_port:
                continue
            if other["z"] >= item["z"] + item["height"] - EPS and _overlaps_xy(item, other):
                blockers.add(other["piece_id"])
                seen.add(other["piece_id"])
                stack.append(other)
    return blockers
