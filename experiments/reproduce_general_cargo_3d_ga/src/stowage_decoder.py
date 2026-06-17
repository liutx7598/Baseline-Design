from __future__ import annotations

import pandas as pd

from .geometry import boxes_overlap, inside_hold, normalize_hold, rotate_horizontal, supported_by_floor_or_cargo, total_weight_ok
from .loading_points import sort_loading_points, update_loading_points


LAYOUT_COLUMNS = [
    "cargo_id",
    "cargo_type_id",
    "discharge_port",
    "loaded",
    "x",
    "y",
    "z",
    "length",
    "width",
    "height",
    "weight",
    "orientation",
    "volume",
    "failure_reason",
]


def _cargo_record(row: pd.Series) -> dict:
    return {
        "cargo_id": str(row["cargo_id"]),
        "cargo_type_id": int(row["cargo_type_id"]),
        "discharge_port": str(row["discharge_port"]),
        "length": int(row["length"]),
        "width": int(row["width"]),
        "height": int(row["height"]),
        "weight": float(row["weight"]),
        "volume": int(row["volume"]),
    }


def _candidate(cargo: dict, point: tuple[float, float, float], orientation: int) -> dict:
    dims = cargo if orientation == 0 else rotate_horizontal(cargo)
    return {
        **cargo,
        "x": point[0],
        "y": point[1],
        "z": point[2],
        "length": int(dims["length"]),
        "width": int(dims["width"]),
        "height": int(dims["height"]),
        "orientation": orientation,
    }


def _empty_unloaded(cargo: dict, reason: str) -> dict:
    return {
        "cargo_id": cargo["cargo_id"],
        "cargo_type_id": cargo["cargo_type_id"],
        "discharge_port": cargo["discharge_port"],
        "loaded": False,
        "x": None,
        "y": None,
        "z": None,
        "length": cargo["length"],
        "width": cargo["width"],
        "height": cargo["height"],
        "weight": cargo["weight"],
        "orientation": None,
        "volume": cargo["volume"],
        "failure_reason": reason,
    }


def _loaded_row(candidate: dict) -> dict:
    return {
        "cargo_id": candidate["cargo_id"],
        "cargo_type_id": candidate["cargo_type_id"],
        "discharge_port": candidate["discharge_port"],
        "loaded": True,
        "x": candidate["x"],
        "y": candidate["y"],
        "z": candidate["z"],
        "length": candidate["length"],
        "width": candidate["width"],
        "height": candidate["height"],
        "weight": candidate["weight"],
        "orientation": candidate["orientation"],
        "volume": candidate["length"] * candidate["width"] * candidate["height"],
        "failure_reason": "",
    }


def cargo_items_to_records(cargo_items: pd.DataFrame) -> dict[str, dict]:
    return {str(row["cargo_id"]): _cargo_record(row) for _, row in cargo_items.iterrows()}


def decode_chromosome_records(chromosome: list[str], cargo_by_id: dict[str, dict], hold_config: dict, return_debug: bool = False):
    hold = normalize_hold(hold_config)
    loading_points: set[tuple[float, float, float]] = {(0, 0, 0)}
    placed: list[dict] = []
    layout_rows: list[dict] = []
    debug: dict = {}

    for gene_index, cargo_id in enumerate(chromosome):
        cargo = cargo_by_id[str(cargo_id)]
        if not total_weight_ok(placed, {**cargo, "x": 0, "y": 0, "z": 0}, hold["max_load"]):
            layout_rows.append(_empty_unloaded(cargo, "weight_limit_exceeded"))
            continue

        selected = None
        saw_support_failure = False
        saw_bounds_or_overlap = False
        for point in sort_loading_points(loading_points):
            for orientation in (0, 90):
                candidate = _candidate(cargo, point, orientation)
                if not inside_hold(candidate, hold):
                    saw_bounds_or_overlap = True
                    continue
                if any(boxes_overlap(candidate, item) for item in placed):
                    saw_bounds_or_overlap = True
                    continue
                if not supported_by_floor_or_cargo(candidate, placed):
                    saw_support_failure = True
                    continue
                selected = candidate
                break
            if selected is not None:
                break

        if selected is None:
            if saw_support_failure:
                reason = "support_constraint_failed"
            elif saw_bounds_or_overlap:
                reason = "bounds_or_overlap_constraint_failed"
            else:
                reason = "no_feasible_loading_point"
            layout_rows.append(_empty_unloaded(cargo, reason))
            continue

        placed.append(selected)
        layout_rows.append(_loaded_row(selected))
        loading_points = update_loading_points(loading_points, selected, placed, hold)
        if gene_index == 0:
            debug["loading_points_after_first"] = set(loading_points)

    layout = pd.DataFrame(layout_rows, columns=LAYOUT_COLUMNS)
    if return_debug:
        debug.setdefault("loading_points_after_first", set())
        debug["final_loading_points"] = loading_points
        return layout, debug
    return layout


def decode_chromosome(chromosome: list[str], cargo_items: pd.DataFrame, hold_config: dict, return_debug: bool = False):
    return decode_chromosome_records(chromosome, cargo_items_to_records(cargo_items), hold_config, return_debug)
