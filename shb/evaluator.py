from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from .constants import LAYOUT_COLUMNS, METRIC_KEYS, PORTS, PORT_RANK, WARNING_COLUMNS
from .io_utils import as_float, normalize_bool


def loaded_rows(layout: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [row for row in layout if normalize_bool(row.get("loaded"))]


def box(row: dict[str, Any]) -> tuple[float, float, float, float, float, float]:
    x = as_float(row, "x_m")
    y = as_float(row, "y_m")
    z = as_float(row, "z_m")
    return (x, y, z, x + as_float(row, "length_m"), y + as_float(row, "width_m"), z + as_float(row, "height_m"))


def overlap_1d(a0: float, a1: float, b0: float, b1: float, eps: float = 1e-9) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0) - eps)


def overlap_xy(a: dict[str, Any], b: dict[str, Any]) -> float:
    ax0, ay0, _, ax1, ay1, _ = box(a)
    bx0, by0, _, bx1, by1, _ = box(b)
    return overlap_1d(ax0, ax1, bx0, bx1) * overlap_1d(ay0, ay1, by0, by1)


def boxes_overlap(a: dict[str, Any], b: dict[str, Any], eps: float = 1e-9) -> bool:
    ax0, ay0, az0, ax1, ay1, az1 = box(a)
    bx0, by0, bz0, bx1, by1, bz1 = box(b)
    return ax0 < bx1 - eps and ax1 > bx0 + eps and ay0 < by1 - eps and ay1 > by0 + eps and az0 < bz1 - eps and az1 > bz0 + eps


def vertical_contact(upper: dict[str, Any], lower: dict[str, Any], eps: float = 1e-6) -> bool:
    _, _, uz0, _, _, _ = box(upper)
    _, _, _, _, _, lz1 = box(lower)
    return abs(uz0 - lz1) <= eps and overlap_xy(upper, lower) > eps


def compute_blocking_graph(layout: list[dict[str, Any]], hold: dict[str, Any]) -> dict[str, Any]:
    rows = loaded_rows(layout)
    edges: list[dict[str, Any]] = []
    for target in rows:
        target_rank = PORT_RANK[str(target["discharge_port"])]
        for blocker in rows:
            if blocker["cargo_id"] == target["cargo_id"]:
                continue
            blocker_rank = PORT_RANK[str(blocker["discharge_port"])]
            if blocker_rank <= target_rank:
                continue
            if vertical_contact(blocker, target):
                edges.append({"from": blocker["cargo_id"], "to": target["cargo_id"], "reason": "vertical_stack", "port": target["discharge_port"]})
            elif str(target["discharge_port"]) == "P1" and _same_layer_access_blocker(blocker, target, hold):
                edges.append({"from": blocker["cargo_id"], "to": target["cargo_id"], "reason": "hatch_access", "port": target["discharge_port"]})
    depths = _blocking_depths(edges)
    return {
        "nodes": [row["cargo_id"] for row in rows],
        "edges": edges,
        "edge_count": len(edges),
        "average_blocking_depth": round(sum(depths.values()) / len(depths), 4) if depths else 0.0,
        "max_blocking_depth": max(depths.values()) if depths else 0,
        "depths": depths,
        "reloading_operations_per_port": {port: sum(1 for edge in edges if edge["port"] == port) for port in PORTS},
    }


def _same_layer_access_blocker(blocker: dict[str, Any], target: dict[str, Any], hold: dict[str, Any]) -> bool:
    bz = as_float(blocker, "z_m")
    tz = as_float(target, "z_m")
    if abs(bz - tz) > 1e-6:
        return False
    tx0, ty0, _, tx1, ty1, _ = box(target)
    bx0, by0, _, bx1, by1, _ = box(blocker)
    hatch_x = (float(hold["hatch_x_min"]) + float(hold["hatch_x_max"])) / 2.0
    hatch_y = (float(hold["hatch_y_min"]) + float(hold["hatch_y_max"])) / 2.0
    target_cx = (tx0 + tx1) / 2.0
    target_cy = (ty0 + ty1) / 2.0
    blocker_cx = (bx0 + bx1) / 2.0
    blocker_cy = (by0 + by1) / 2.0
    between_x = min(hatch_x, target_cx) <= blocker_cx <= max(hatch_x, target_cx)
    near_line_y = abs(blocker_cy - (hatch_y + target_cy) / 2.0) <= max(as_float(blocker, "width_m"), as_float(target, "width_m"))
    outside_hatch = not (float(hold["hatch_x_min"]) <= target_cx <= float(hold["hatch_x_max"]) and float(hold["hatch_y_min"]) <= target_cy <= float(hold["hatch_y_max"]))
    return outside_hatch and between_x and near_line_y


def _blocking_depths(edges: list[dict[str, Any]]) -> dict[str, int]:
    graph: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        graph[str(edge["to"])].append(str(edge["from"]))
    depths: dict[str, int] = {}
    for node in graph:
        seen: set[str] = set()
        queue: deque[tuple[str, int]] = deque((child, 1) for child in graph[node])
        depth = 0
        while queue:
            child, value = queue.popleft()
            if child in seen:
                continue
            seen.add(child)
            depth = max(depth, value)
            for grandchild in graph.get(child, []):
                queue.append((grandchild, value + 1))
        depths[node] = depth
    return depths


def support_ratios(layout: list[dict[str, Any]]) -> dict[str, float]:
    rows = loaded_rows(layout)
    ratios: dict[str, float] = {}
    for row in rows:
        z = as_float(row, "z_m")
        footprint = as_float(row, "length_m") * as_float(row, "width_m")
        if z <= 1e-9:
            ratios[str(row["cargo_id"])] = 1.0
            continue
        support = 0.0
        for other in rows:
            if other["cargo_id"] != row["cargo_id"] and vertical_contact(row, other):
                support += overlap_xy(row, other)
        ratios[str(row["cargo_id"])] = round(min(1.0, support / max(footprint, 1e-9)), 4)
    return ratios


def _cg(rows: list[dict[str, Any]]) -> tuple[float, float, float, float]:
    total_weight = sum(as_float(row, "weight_t") for row in rows)
    if total_weight <= 1e-9:
        return (0.0, 0.0, 0.0, 0.0)
    lcg = sum((as_float(row, "x_m") + as_float(row, "length_m") / 2.0) * as_float(row, "weight_t") for row in rows) / total_weight
    tcg = sum((as_float(row, "y_m") + as_float(row, "width_m") / 2.0) * as_float(row, "weight_t") for row in rows) / total_weight
    vcg = sum((as_float(row, "z_m") + as_float(row, "height_m") / 2.0) * as_float(row, "weight_t") for row in rows) / total_weight
    return (round(lcg, 4), round(tcg, 4), round(vcg, 4), round(total_weight, 4))


def _local_load_violations(rows: list[dict[str, Any]], zones: list[dict[str, Any]]) -> tuple[int, list[dict[str, Any]]]:
    violations: list[dict[str, Any]] = []
    for zone in zones:
        weight = 0.0
        for row in rows:
            cx = as_float(row, "x_m") + as_float(row, "length_m") / 2.0
            cy = as_float(row, "y_m") + as_float(row, "width_m") / 2.0
            if as_float(zone, "x_min") <= cx <= as_float(zone, "x_max") and as_float(zone, "y_min") <= cy <= as_float(zone, "y_max"):
                weight += as_float(row, "weight_t")
        area = max((as_float(zone, "x_max") - as_float(zone, "x_min")) * (as_float(zone, "y_max") - as_float(zone, "y_min")), 1e-9)
        pressure = weight / area
        if weight > as_float(zone, "max_load_t") + 1e-9 or pressure > as_float(zone, "max_pressure_t_per_m2") + 1e-9:
            violations.append({"zone_id": zone["zone_id"], "weight_t": round(weight, 4), "pressure_t_per_m2": round(pressure, 4)})
    return len(violations), violations


def _stack_violations(rows: list[dict[str, Any]], cargo_by_id: dict[str, dict[str, Any]]) -> tuple[int, int]:
    heavy_over_fragile = 0
    stack_pressure = 0
    top_loads: dict[str, float] = defaultdict(float)
    for upper in rows:
        for lower in rows:
            if upper["cargo_id"] == lower["cargo_id"]:
                continue
            if not vertical_contact(upper, lower):
                continue
            upper_cargo = cargo_by_id[str(upper["cargo_id"])]
            lower_cargo = cargo_by_id[str(lower["cargo_id"])]
            if normalize_bool(lower_cargo.get("fragile")) and normalize_bool(upper_cargo.get("heavy")):
                heavy_over_fragile += 1
            top_loads[str(lower["cargo_id"])] += as_float(upper, "weight_t")
    for cargo_id, load in top_loads.items():
        cargo = cargo_by_id[cargo_id]
        max_top_load = as_float(cargo, "max_top_load_t")
        if max_top_load > 0 and load > max_top_load + 1e-9:
            stack_pressure += 1
    return heavy_over_fragile, stack_pressure


def _overlap_count(rows: list[dict[str, Any]]) -> int:
    count = 0
    for i, row in enumerate(rows):
        for other in rows[i + 1 :]:
            if boxes_overlap(row, other):
                count += 1
    return count


def _stage_report(layout: list[dict[str, Any]], hold: dict[str, Any], zones: list[dict[str, Any]]) -> dict[str, Any]:
    report: dict[str, Any] = {}
    remaining = loaded_rows(layout)
    report["initial_loaded"] = _stage_snapshot(remaining, "initial", hold, zones)
    for port in PORTS:
        report[f"{port}_before"] = _stage_snapshot(remaining, port, hold, zones)
        remaining = [row for row in remaining if str(row["discharge_port"]) != port]
        if port != "P3":
            report[f"{port}_after"] = _stage_snapshot(remaining, f"after_{port}", hold, zones)
    return report


def _stage_snapshot(rows: list[dict[str, Any]], port: str, hold: dict[str, Any], zones: list[dict[str, Any]]) -> dict[str, Any]:
    graph = compute_blocking_graph(rows, hold)
    blockers_by_target = {edge["to"] for edge in graph["edges"] if edge["port"] == port}
    accessible = sum(1 for row in rows if str(row["discharge_port"]) == port and str(row["cargo_id"]) not in blockers_by_target)
    lcg, tcg, _, _ = _cg(rows)
    local_count, local_details = _local_load_violations(rows, zones)
    support = support_ratios(rows)
    support_violations = sum(1 for value in support.values() if value < 0.68)
    warnings: list[str] = []
    if local_count:
        warnings.append(f"local_load_proxy_violation:{local_details[0]['zone_id']}")
    return {
        "remaining_cargo_count": len(rows),
        "current_port_accessible_count": accessible,
        "reloading_operations": graph["reloading_operations_per_port"].get(port, 0) if port in PORTS else 0,
        "support_violation_count": support_violations,
        "local_load_violation_count": local_count,
        "TCG_abs_error": round(abs(tcg - float(hold["target_tcg_m"])), 4),
        "LCG_abs_error": round(abs(lcg - float(hold["target_lcg_m"])), 4),
        "warnings": warnings,
    }


def evaluate_layout(
    layout: list[dict[str, Any]],
    cargo_items: list[dict[str, Any]],
    hold: dict[str, Any],
    zones: list[dict[str, Any]],
    algorithm: str,
    dataset_id: str,
    random_seed: int,
    runtime_seconds: float,
    decoder_evaluation_count: int,
    objective_value: float,
    algorithm_category: str = "",
    eval_budget: int | None = None,
) -> dict[str, Any]:
    cargo_by_id = {str(item["cargo_id"]): item for item in cargo_items}
    rows = loaded_rows(layout)
    total_count = len(cargo_items)
    loaded_count = len(rows)
    loaded_volume = sum(as_float(row, "length_m") * as_float(row, "width_m") * as_float(row, "height_m") for row in rows)
    hold_volume = float(hold["hold_length_m"]) * float(hold["hold_width_m"]) * float(hold["hold_height_m"])
    lcg, tcg, _, loaded_weight = _cg(rows)
    graph = compute_blocking_graph(layout, hold)
    ratios = support_ratios(layout)
    support_ratio = round(sum(ratios.values()) / len(ratios), 4) if ratios else 1.0
    unsupported_count = sum(1 for value in ratios.values() if value < 0.68)
    heavy_over_fragile, stack_pressure = _stack_violations(rows, cargo_by_id)
    local_count, local_details = _local_load_violations(rows, zones)
    overlap_count = _overlap_count(rows)
    stage_report = _stage_report(layout, hold, zones)
    max_stage_tcg = max(float(stage["TCG_abs_error"]) for stage in stage_report.values())
    max_stage_lcg = max(float(stage["LCG_abs_error"]) for stage in stage_report.values())
    tcg_abs = abs(tcg - float(hold["target_tcg_m"]))
    lcg_abs = abs(lcg - float(hold["target_lcg_m"]))
    tcg_hard = int(tcg_abs > float(hold["max_tcg_error_m"]))
    lcg_hard = int(lcg_abs > float(hold["max_lcg_error_m"]))
    hard_violation_count = (
        overlap_count
        + unsupported_count
        + heavy_over_fragile
        + stack_pressure
        + local_count
        + int(graph["edge_count"])
        + tcg_hard
        + lcg_hard
    )
    warnings = _warnings(overlap_count, unsupported_count, heavy_over_fragile, stack_pressure, local_details, graph, tcg_abs, lcg_abs, hold)
    hard_feasible = hard_violation_count == 0
    port_reloading = graph["reloading_operations_per_port"]
    metrics = {
        "algorithm": algorithm,
        "dataset_id": dataset_id,
        "algorithm_category": algorithm_category,
        "seed": random_seed,
        "random_seed": random_seed,
        "status": "ok" if hard_feasible else "hard_infeasible",
        "budget_type": "decoder_evaluation",
        "eval_budget": eval_budget if eval_budget is not None else "",
        "loaded_count": loaded_count,
        "total_count": total_count,
        "loaded_ratio": round(loaded_count / total_count if total_count else 0.0, 4),
        "loaded_volume_m3": round(loaded_volume, 4),
        "volume_utilization": round(loaded_volume / hold_volume, 4),
        "loaded_weight_t": round(loaded_weight, 4),
        "weight_utilization": round(loaded_weight / float(hold["max_load_t"]), 4),
        "total_reloading_operations": graph["edge_count"],
        "reloading_operations_per_port": port_reloading,
        "reloading_P1": port_reloading.get("P1", 0),
        "reloading_P2": port_reloading.get("P2", 0),
        "reloading_P3": port_reloading.get("P3", 0),
        "blocking_graph_edges": graph["edge_count"],
        "average_blocking_depth": graph["average_blocking_depth"],
        "max_blocking_depth": graph["max_blocking_depth"],
        "hard_violation_count": hard_violation_count,
        "support_ratio": support_ratio,
        "unsupported_count": unsupported_count,
        "heavy_over_fragile_count": heavy_over_fragile,
        "stack_pressure_violation_count": stack_pressure,
        "local_load_violation_count": local_count,
        "TCG_abs_error": round(tcg_abs, 4),
        "LCG_abs_error": round(lcg_abs, 4),
        "max_stage_TCG_error": round(max_stage_tcg, 4),
        "max_stage_LCG_error": round(max_stage_lcg, 4),
        "runtime_seconds": round(runtime_seconds, 6),
        "decoder_evaluation_count": decoder_evaluation_count,
        "decoder_evaluations": decoder_evaluation_count,
        "objective_value": round(objective_value, 4),
        "is_hard_feasible": hard_feasible,
        "best_known_objective": "",
        "algorithm_objective": "",
        "optimality_gap": "",
        "solver_status": "",
    }
    metrics = {key: metrics[key] for key in METRIC_KEYS}
    return {
        "layout": [{key: row.get(key, "") for key in LAYOUT_COLUMNS} for row in layout],
        "metrics": metrics,
        "warnings": warnings,
        "stage_report": stage_report,
        "blocking_graph": graph,
    }


def _warnings(
    overlap_count: int,
    unsupported_count: int,
    heavy_over_fragile: int,
    stack_pressure: int,
    local_details: list[dict[str, Any]],
    blocking_graph: dict[str, Any],
    tcg_abs: float,
    lcg_abs: float,
    hold: dict[str, Any],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    def add(kind: str, severity: str, message: str, action: str) -> None:
        rows.append({"warning_id": f"W{len(rows) + 1:04d}", "cargo_id": "", "warning_type": kind, "severity": severity, "message": message, "suggested_action": action})

    if overlap_count:
        add("overlap", "hard", f"{overlap_count} overlapping cargo pairs detected.", "Repair geometry before interpreting solution.")
    if unsupported_count:
        add("support_proxy", "hard", f"{unsupported_count} cargo items have support ratio below threshold.", "Increase floor placement or support area.")
    if heavy_over_fragile:
        add("heavy_over_fragile", "hard", f"{heavy_over_fragile} heavy-over-fragile contacts detected.", "Move heavy cargo to floor or non-fragile support.")
    if stack_pressure:
        add("stack_pressure_proxy", "hard", f"{stack_pressure} stack pressure proxy violations detected.", "Reduce top load on fragile/limited cargo.")
    if int(blocking_graph.get("edge_count", 0)):
        add("port_order_or_access", "hard", f"{blocking_graph['edge_count']} blocking/reloading edges detected.", "Reorder cargo or clear hatch access before discharge.")
    for detail in local_details[:3]:
        add("local_load_proxy", "hard", f"Zone {detail['zone_id']} exceeds local load proxy.", "Spread heavy cargo across zones.")
    if tcg_abs > float(hold["max_tcg_error_m"]):
        add("tcg_proxy", "hard", f"TCG abs error {tcg_abs:.3f} exceeds proxy threshold.", "Rebalance port/starboard distribution.")
    if lcg_abs > float(hold["max_lcg_error_m"]):
        add("lcg_proxy", "hard", f"LCG abs error {lcg_abs:.3f} exceeds proxy threshold.", "Move cargo closer to target LCG.")
    return [{key: row.get(key, "") for key in WARNING_COLUMNS} for row in rows]
