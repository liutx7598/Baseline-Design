from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shb.constants import CARGO_COLUMNS, CARGO_TYPES, LAYOUT_COLUMNS, METRIC_KEYS, PORTS, WARNING_COLUMNS
from shb.datasets import (
    MICRO_CASES,
    PRESSURE_RANGES,
    iter_exact_small_requests,
    iter_full_main_requests,
    iter_full_stress_requests,
    iter_micro_case_requests,
    parse_dataset_request,
)


REQUIRED_INSTANCE_FILES = [
    "cargo_items.csv",
    "hold_config.json",
    "zone_capacity.csv",
    "cargo_type_rules.json",
    "metadata.json",
    "generator_config.json",
]

REQUIRED_RUN_FILES = [
    "layout.csv",
    "metrics.json",
    "warnings.csv",
    "stage_report.json",
    "blocking_graph.json",
    "config_used.json",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the SHB baseline and benchmark framework against the experiment specification.")
    parser.add_argument("--benchmarks-root", default="benchmarks")
    parser.add_argument("--outputs-root", default="outputs")
    args = parser.parse_args()
    errors: list[str] = []
    benchmark_root = Path(args.benchmarks_root)
    outputs_root = Path(args.outputs_root)

    _check_required_dirs(benchmark_root, outputs_root, errors)
    _check_instances(benchmark_root, errors)
    _check_run_outputs(outputs_root, errors)

    if errors:
        for item in errors:
            print(f"FAIL: {item}")
        return 1
    print("VALIDATION_OK")
    return 0


def _check_required_dirs(benchmark_root: Path, outputs_root: Path, errors: list[str]) -> None:
    for relative in [
        "development",
        "validation",
        "test",
        "stress",
        "exact_small",
        "micro_cases",
    ]:
        path = benchmark_root / relative
        if not path.exists():
            errors.append(f"missing benchmark split directory {path}")
    for relative in ["layouts", "reports"]:
        if not (outputs_root / relative).exists():
            errors.append(f"missing output directory {outputs_root / relative}")


def _check_instances(benchmark_root: Path, errors: list[str]) -> None:
    requests = [
        "A_P1C012_3P_Time",
        "A_P1C012_3P_Balanced",
        *iter_full_main_requests(),
        *iter_full_stress_requests(),
        *iter_exact_small_requests(),
        *iter_micro_case_requests(),
    ]
    for request in requests:
        relative, _ = parse_dataset_request(request)
        path = benchmark_root / relative
        _check_instance(path, request, errors)
    if not any((benchmark_root / "validation").rglob("cargo_items.csv")):
        errors.append("validation split has no instances")
    if not any((benchmark_root / "test").rglob("cargo_items.csv")):
        errors.append("test split has no instances")


def _check_instance(path: Path, request: str, errors: list[str]) -> None:
    if not path.exists():
        errors.append(f"missing instance for {request}: {path}")
        return
    for name in REQUIRED_INSTANCE_FILES:
        if not (path / name).exists():
            errors.append(f"missing {name} in {path}")
            return
    cargo_rows = _read_csv(path / "cargo_items.csv")
    if not cargo_rows:
        errors.append(f"empty cargo_items.csv in {path}")
        return
    if list(cargo_rows[0].keys()) != CARGO_COLUMNS:
        errors.append(f"cargo_items.csv columns mismatch in {path}")
    metadata = json.loads((path / "metadata.json").read_text(encoding="utf-8"))
    generator_config = json.loads((path / "generator_config.json").read_text(encoding="utf-8"))
    if int(metadata["cargo_count"]) != len(cargo_rows):
        errors.append(f"cargo_count mismatch in {path}")
    if not generator_config.get("single_hold_only", False):
        errors.append(f"single_hold_only missing in {path}")
    for row in cargo_rows:
        if row["cargo_type"] not in CARGO_TYPES:
            errors.append(f"invalid cargo_type {row['cargo_type']} in {path}")
        if row["discharge_port"] not in PORTS:
            errors.append(f"invalid discharge_port {row['discharge_port']} in {path}")
    if "B_SHB_3Cargo_Main" in str(path):
        pressure = generator_config["pressure"]
        lower, upper = PRESSURE_RANGES[pressure]
        value = float(metadata["volume_pressure"])
        if not (lower - 0.03 <= value <= upper + 0.03):
            errors.append(f"volume_pressure {value} outside {pressure} range in {path}")
    if path.parts[-2] == "micro_cases" and not (path / "layout.csv").exists():
        errors.append(f"micro case missing reference layout in {path}")


def _check_run_outputs(outputs_root: Path, errors: list[str]) -> None:
    run_dirs = [path for path in outputs_root.iterdir() if path.is_dir() and (path / "metrics.json").exists()] if outputs_root.exists() else []
    if not run_dirs:
        errors.append("no run output directories with metrics.json")
        return
    for path in run_dirs:
        for name in REQUIRED_RUN_FILES:
            if not (path / name).exists():
                errors.append(f"missing run output {name} in {path}")
        metrics = json.loads((path / "metrics.json").read_text(encoding="utf-8"))
        if set(metrics.keys()) != set(METRIC_KEYS):
            errors.append(f"metrics keys mismatch in {path}")
        layout = _read_csv(path / "layout.csv")
        if layout and list(layout[0].keys()) != LAYOUT_COLUMNS:
            errors.append(f"layout columns mismatch in {path}")
        warnings = _read_csv(path / "warnings.csv")
        if warnings and list(warnings[0].keys()) != WARNING_COLUMNS:
            errors.append(f"warnings columns mismatch in {path}")
    exact_reports = list(outputs_root.glob("*ExactSmall*/exact_report.json"))
    if not exact_reports:
        errors.append("no exact_report.json found for ExactSmall")
    for report_path in exact_reports:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        for key in ["best_known_objective", "proposed_objective", "optimality_gap", "runtime", "feasibility_status"]:
            if report.get(key) is None:
                errors.append(f"exact report key {key} is null in {report_path}")


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


if __name__ == "__main__":
    raise SystemExit(main())

