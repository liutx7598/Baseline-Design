from __future__ import annotations

import math
from typing import Any

from .constants import LAYOUT_COLUMNS, PORT_RANK
from .evaluator import boxes_overlap, overlap_xy, vertical_contact
from .io_utils import as_float, normalize_bool


def orient_dims(cargo: dict[str, Any], orientation: int) -> tuple[float, float, float]:
    length = as_float(cargo, "length_m")
    width = as_float(cargo, "width_m")
    height = as_float(cargo, "height_m")
    if int(orientation) % 180 == 90:
        return width, length, height
    return length, width, height


def allowed_orientations(cargo: dict[str, Any]) -> list[int]:
    raw = str(cargo.get("allowed_orientations", "0|90"))
    values = [int(value) for value in raw.replace(",", "|").split("|") if value.strip()]
    return values or [0]


def decode_sequence(
    cargo_items: list[dict[str, Any]],
    hold: dict[str, Any],
    rules: dict[str, Any],
    sequence: list[str],
    strategy: str = "original",
    support_threshold: float = 0.68,
) -> list[dict[str, Any]]:
    cargo_by_id = {str(item["cargo_id"]): item for item in cargo_items}
    min_y = -float(hold["hold_width_m"]) / 2.0
    loading_points: set[tuple[float, float, float]] = {(0.0, min_y, 0.0)}
    placed: list[dict[str, Any]] = []
    layout: list[dict[str, Any]] = []
    total_weight = 0.0
    for cargo_id in sequence:
        cargo = cargo_by_id[str(cargo_id)]
        selected = _select_candidate(cargo, hold, rules, placed, loading_points, strategy, support_threshold, total_weight)
        if selected is None:
            layout.append(_unloaded_row(cargo, "no_feasible_loading_point"))
            continue
        placed.append(selected)
        layout.append(selected)
        total_weight += as_float(selected, "weight_t")
        _update_above_below(placed)
        loading_points = _update_loading_points(loading_points, selected, placed, hold)
    return [{key: row.get(key, "") for key in LAYOUT_COLUMNS} for row in layout]


def _select_candidate(
    cargo: dict[str, Any],
    hold: dict[str, Any],
    rules: dict[str, Any],
    placed: list[dict[str, Any]],
    points: set[tuple[float, float, float]],
    strategy: str,
    support_threshold: float,
    current_weight: float,
) -> dict[str, Any] | None:
    candidates: list[dict[str, Any]] = []
    for point in sorted(points):
        for orientation in allowed_orientations(cargo):
            length, width, height = orient_dims(cargo, orientation)
            row = _loaded_row(cargo, point[0], point[1], point[2], length, width, height, orientation)
            if current_weight + as_float(row, "weight_t") > float(hold["max_load_t"]) + 1e-9:
                continue
            if not _inside_hold(row, hold):
                continue
            if any(boxes_overlap(row, other) for other in placed):
                continue
            support = _support_ratio(row, placed)
            if support < support_threshold:
                continue
            if not _stack_compatible(row, placed, cargo, rules):
                continue
            candidates.append(row)
    if not candidates:
        return None
    candidates.sort(key=lambda row: _candidate_score(row, cargo, hold, strategy))
    selected = candidates[0]
    selected["risk_flags"] = _candidate_flags(selected, cargo, hold)
    return selected


def _loaded_row(cargo: dict[str, Any], x: float, y: float, z: float, length: float, width: float, height: float, orientation: int) -> dict[str, Any]:
    return {
        "cargo_id": cargo["cargo_id"],
        "cargo_type": cargo["cargo_type"],
        "discharge_port": cargo["discharge_port"],
        "loaded": True,
        "x_m": round(x, 4),
        "y_m": round(y, 4),
        "z_m": round(z, 4),
        "length_m": round(length, 4),
        "width_m": round(width, 4),
        "height_m": round(height, 4),
        "weight_t": round(as_float(cargo, "weight_t"), 4),
        "orientation_deg": int(orientation),
        "layer": int(round(z / max(height, 1e-9))),
        "below_cargo_id": "",
        "above_cargo_id": "",
        "risk_flags": "",
    }


def _unloaded_row(cargo: dict[str, Any], reason: str) -> dict[str, Any]:
    row = {
        "cargo_id": cargo["cargo_id"],
        "cargo_type": cargo["cargo_type"],
        "discharge_port": cargo["discharge_port"],
        "loaded": False,
        "x_m": "",
        "y_m": "",
        "z_m": "",
        "length_m": cargo["length_m"],
        "width_m": cargo["width_m"],
        "height_m": cargo["height_m"],
        "weight_t": cargo["weight_t"],
        "orientation_deg": "",
        "layer": "",
        "below_cargo_id": "",
        "above_cargo_id": "",
        "risk_flags": reason,
    }
    return row


def _inside_hold(row: dict[str, Any], hold: dict[str, Any]) -> bool:
    min_y = -float(hold["hold_width_m"]) / 2.0
    max_y = float(hold["hold_width_m"]) / 2.0
    return (
        as_float(row, "x_m") >= -1e-9
        and as_float(row, "y_m") >= min_y - 1e-9
        and as_float(row, "z_m") >= -1e-9
        and as_float(row, "x_m") + as_float(row, "length_m") <= float(hold["hold_length_m"]) + 1e-9
        and as_float(row, "y_m") + as_float(row, "width_m") <= max_y + 1e-9
        and as_float(row, "z_m") + as_float(row, "height_m") <= float(hold["hold_height_m"]) + 1e-9
    )


def _support_ratio(row: dict[str, Any], placed: list[dict[str, Any]]) -> float:
    if as_float(row, "z_m") <= 1e-9:
        return 1.0
    support = 0.0
    for other in placed:
        if vertical_contact(row, other):
            support += overlap_xy(row, other)
    footprint = as_float(row, "length_m") * as_float(row, "width_m")
    return min(1.0, support / max(footprint, 1e-9))


def _stack_compatible(row: dict[str, Any], placed: list[dict[str, Any]], cargo: dict[str, Any], rules: dict[str, Any]) -> bool:
    if as_float(row, "z_m") <= 1e-9:
        return True
    cargo_rule = rules[str(cargo["cargo_type"])]
    below_types: set[str] = set()
    for other in placed:
        if vertical_contact(row, other):
            below_types.add(str(other["cargo_type"]))
            other_rule = rules[str(other["cargo_type"])]
            if not normalize_bool(other_rule.get("can_be_loaded_above", True)):
                return False
            if normalize_bool(cargo.get("heavy")) and str(other["cargo_type"]) == "MACHINERY_CASE":
                return False
    allowed_below = set(cargo_rule.get("can_load_on_top_of", ["FLOOR"]))
    return bool(below_types) and all(kind in allowed_below for kind in below_types)


def _candidate_score(row: dict[str, Any], cargo: dict[str, Any], hold: dict[str, Any], strategy: str) -> tuple[float, ...]:
    x = as_float(row, "x_m")
    y = as_float(row, "y_m")
    z = as_float(row, "z_m")
    cx = x + as_float(row, "length_m") / 2.0
    cy = y + as_float(row, "width_m") / 2.0
    target_lcg = float(hold["target_lcg_m"])
    port_rank = PORT_RANK[str(cargo["discharge_port"])]
    center_bias = abs(cy - float(hold["target_tcg_m"]))
    lcg_bias = abs(cx - target_lcg)
    if strategy in {"industrial", "safety", "full"}:
        port_depth = {1: -z + abs(cx - (float(hold["hatch_x_min"]) + float(hold["hatch_x_max"])) / 2.0), 2: abs(cx - target_lcg), 3: z + x}[port_rank]
        heavy_center = center_bias + lcg_bias if str(cargo["cargo_type"]) == "STEEL_COIL" else center_bias
        return (0 if str(cargo["cargo_type"]) == "STEEL_COIL" and z <= 1e-9 else 1, port_depth, heavy_center, z, x, abs(y))
    if strategy in {"scf", "blocking"}:
        return (z, center_bias + 0.25 * lcg_bias, -port_rank, x, y)
    if strategy == "volume":
        return (z, x, abs(y), lcg_bias)
    return (z, y, x, center_bias)


def _candidate_flags(row: dict[str, Any], cargo: dict[str, Any], hold: dict[str, Any]) -> str:
    flags: list[str] = []
    if str(cargo["cargo_type"]) == "STEEL_COIL" and as_float(row, "z_m") > 1e-9:
        flags.append("steel_not_floor")
    cy = as_float(row, "y_m") + as_float(row, "width_m") / 2.0
    if abs(cy - float(hold["target_tcg_m"])) > float(hold["max_tcg_error_m"]):
        flags.append("tcg_proxy")
    return "|".join(flags)


def _update_above_below(placed: list[dict[str, Any]]) -> None:
    for row in placed:
        below: list[str] = []
        above: list[str] = []
        for other in placed:
            if row["cargo_id"] == other["cargo_id"]:
                continue
            if vertical_contact(row, other):
                below.append(str(other["cargo_id"]))
            if vertical_contact(other, row):
                above.append(str(other["cargo_id"]))
        row["below_cargo_id"] = ";".join(sorted(below))
        row["above_cargo_id"] = ";".join(sorted(above))


def _update_loading_points(points: set[tuple[float, float, float]], selected: dict[str, Any], placed: list[dict[str, Any]], hold: dict[str, Any]) -> set[tuple[float, float, float]]:
    x = as_float(selected, "x_m")
    y = as_float(selected, "y_m")
    z = as_float(selected, "z_m")
    length = as_float(selected, "length_m")
    width = as_float(selected, "width_m")
    height = as_float(selected, "height_m")
    points = set(points)
    points.discard((x, y, z))
    for point in ((x + length, y, z), (x, y + width, z), (x, y, z + height)):
        if _point_inside_empty(point, placed, hold):
            points.add(tuple(round(value, 4) for value in point))
    return {point for point in points if _point_inside_empty(point, placed, hold)}


def _point_inside_empty(point: tuple[float, float, float], placed: list[dict[str, Any]], hold: dict[str, Any]) -> bool:
    x, y, z = point
    min_y = -float(hold["hold_width_m"]) / 2.0
    max_y = float(hold["hold_width_m"]) / 2.0
    if x < -1e-9 or y < min_y - 1e-9 or z < -1e-9:
        return False
    if x >= float(hold["hold_length_m"]) - 1e-9 or y >= max_y - 1e-9 or z >= float(hold["hold_height_m"]) - 1e-9:
        return False
    probe = {"x_m": x, "y_m": y, "z_m": z, "length_m": 1e-4, "width_m": 1e-4, "height_m": 1e-4}
    return not any(boxes_overlap(probe, row) for row in placed)


def sequence_by_rule(cargo_items: list[dict[str, Any]], rule: str, rng: Any | None = None) -> list[str]:
    def key(item: dict[str, Any]) -> tuple[Any, ...]:
        volume = as_float(item, "volume_m3")
        weight = as_float(item, "weight_t")
        length = as_float(item, "length_m")
        port_rank = PORT_RANK[str(item["discharge_port"])]
        if rule == "volume":
            return (-volume, -weight, str(item["cargo_id"]))
        if rule == "industrial":
            type_rank = {"STEEL_COIL": 0, "PIPE_BUNDLE": 1, "MACHINERY_CASE": 2}[str(item["cargo_type"])]
            return (-port_rank, type_rank, -weight, -volume, str(item["cargo_id"]))
        if rule == "ffd_port":
            type_rank = 0 if normalize_bool(item.get("heavy")) else 1
            return (-port_rank, type_rank, -volume, -length, str(item["cargo_id"]))
        if rule == "p1c012":
            return (-port_rank, -volume, str(item["cargo_id"]))
        if rule == "p1_first":
            return (port_rank, -volume, str(item["cargo_id"]))
        return (str(item["cargo_id"]),)

    sequence = [str(item["cargo_id"]) for item in sorted(cargo_items, key=key)]
    if rule == "random" and rng is not None:
        sequence = [str(item["cargo_id"]) for item in cargo_items]
        rng.shuffle(sequence)
    return sequence

