from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .constants import CARGO_COLUMNS, LAYOUT_COLUMNS, WARNING_COLUMNS


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def read_csv_dicts(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv_dicts(path: Path, rows: list[dict[str, Any]], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = list(rows[0].keys()) if rows else []
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def load_instance(instance_dir: Path) -> dict[str, Any]:
    return {
        "path": instance_dir,
        "cargo_items": read_csv_dicts(instance_dir / "cargo_items.csv"),
        "hold_config": read_json(instance_dir / "hold_config.json"),
        "zone_capacity": read_csv_dicts(instance_dir / "zone_capacity.csv"),
        "cargo_type_rules": read_json(instance_dir / "cargo_type_rules.json"),
        "metadata": read_json(instance_dir / "metadata.json"),
        "generator_config": read_json(instance_dir / "generator_config.json") if (instance_dir / "generator_config.json").exists() else {},
    }


def write_instance(instance_dir: Path, instance: dict[str, Any]) -> None:
    instance_dir.mkdir(parents=True, exist_ok=True)
    write_csv_dicts(instance_dir / "cargo_items.csv", instance["cargo_items"], CARGO_COLUMNS)
    write_json(instance_dir / "hold_config.json", instance["hold_config"])
    write_csv_dicts(instance_dir / "zone_capacity.csv", instance["zone_capacity"])
    write_json(instance_dir / "cargo_type_rules.json", instance["cargo_type_rules"])
    write_json(instance_dir / "metadata.json", instance["metadata"])
    write_json(instance_dir / "generator_config.json", instance["generator_config"])
    if "reference_layout" in instance:
        write_csv_dicts(instance_dir / "layout.csv", instance["reference_layout"], LAYOUT_COLUMNS)
    if "expected_metrics" in instance:
        write_json(instance_dir / "expected_metrics.json", instance["expected_metrics"])


def write_run_outputs(run_dir: Path, result: dict[str, Any]) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    write_csv_dicts(run_dir / "layout.csv", result["layout"], LAYOUT_COLUMNS)
    write_json(run_dir / "metrics.json", result["metrics"])
    write_csv_dicts(run_dir / "warnings.csv", result["warnings"], WARNING_COLUMNS)
    write_json(run_dir / "stage_report.json", result["stage_report"])
    write_json(run_dir / "blocking_graph.json", result["blocking_graph"])
    write_json(run_dir / "config_used.json", result["config_used"])
    write_json(run_dir / "run_config.json", result.get("run_config", result["config_used"]))
    if "exact_report" in result:
        write_json(run_dir / "exact_report.json", result["exact_report"])


def normalize_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def as_float(row: dict[str, Any], key: str, default: float = 0.0) -> float:
    value = row.get(key, default)
    if value in ("", None):
        return default
    return float(value)
