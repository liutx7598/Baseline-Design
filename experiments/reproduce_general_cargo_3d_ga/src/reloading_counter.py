from __future__ import annotations

import pandas as pd

from .geometry import footprints_overlap


def _loaded_records(layout: pd.DataFrame) -> list[dict]:
    if layout.empty:
        return []
    loaded = layout[layout["loaded"].astype(bool)].copy()
    return loaded.to_dict(orient="records")


def _is_above(blocker: dict, target: dict) -> bool:
    return blocker["z"] >= target["z"] + target["height"] and footprints_overlap(blocker, target)


def _recursive_blockers(target: dict, remaining: list[dict], current_port: str) -> tuple[set[str], list[dict]]:
    counted: set[str] = set()
    details: list[dict] = []
    stack = [target]
    visited = {target["cargo_id"]}
    while stack:
        item = stack.pop()
        for other in remaining:
            if other["cargo_id"] in visited:
                continue
            if not _is_above(other, item):
                continue
            visited.add(other["cargo_id"])
            stack.append(other)
            if other["discharge_port"] != current_port:
                counted.add(other["cargo_id"])
                details.append({"target": target["cargo_id"], "blocker": other["cargo_id"], "target_port": current_port, "blocker_port": other["discharge_port"]})
    return counted, details


def count_reloading_operations(layout: pd.DataFrame, ports: list[str] | None = None) -> dict:
    ports = ports or [f"Port{i}" for i in range(1, 9)]
    remaining = _loaded_records(layout)
    per_port: list[dict] = []
    all_details: list[dict] = []

    for port in ports:
        targets = sorted([item for item in remaining if item["discharge_port"] == port], key=lambda item: item["z"], reverse=True)
        port_reloads: set[str] = set()
        for target in targets:
            if not any(item["cargo_id"] == target["cargo_id"] for item in remaining):
                continue
            blockers, details = _recursive_blockers(target, remaining, port)
            port_reloads.update(blockers)
            all_details.extend(details)
            remaining = [item for item in remaining if item["cargo_id"] != target["cargo_id"]]
        per_port.append({"port": port, "unloading_quantity": len(targets), "reloading_quantity": len(port_reloads)})

    return {"total_reloading": int(sum(item["reloading_quantity"] for item in per_port)), "per_port": per_port, "reloading_details": all_details}


def baseline_overstow_counter(layout: pd.DataFrame, ports: list[str] | None = None) -> dict:
    ports = ports or [f"Port{i}" for i in range(1, 9)]
    port_rank = {port: index for index, port in enumerate(ports)}
    loaded = _loaded_records(layout)
    total = 0
    details = []
    for target in loaded:
        for other in loaded:
            if target["cargo_id"] == other["cargo_id"]:
                continue
            if port_rank.get(other["discharge_port"], 999) <= port_rank.get(target["discharge_port"], 999):
                continue
            if _is_above(other, target):
                total += 1
                details.append({"target": target["cargo_id"], "blocker": other["cargo_id"]})
    return {"total_baseline_overstow": total, "details": details}

