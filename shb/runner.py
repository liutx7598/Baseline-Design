from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Sequence

from .algorithms import solve_instance
from .constants import ABLATION_VARIANTS, EXACT_SMALL_ALGORITHMS, EXTERNAL_BASELINES, METRIC_KEYS, PROPOSED_ALGORITHMS
from .datasets import ensure_dataset
from .io_utils import load_instance, write_run_outputs


def slug(value: str) -> str:
    return value.replace("/", "__").replace("\\", "__").replace(" ", "_").replace(":", "_")


def run_single(
    dataset: str,
    algorithm: str,
    budget: int,
    benchmarks_root: Path,
    outputs_root: Path,
    random_seed: int | None = None,
    time_budget_seconds: float | None = None,
) -> Path:
    instance_dir = ensure_dataset(benchmarks_root, dataset, random_seed)
    instance = load_instance(instance_dir)
    if random_seed is None:
        random_seed = int(instance["metadata"].get("random_seed", 1))
    result = solve_instance(instance, algorithm, budget=budget, random_seed=random_seed, time_budget_seconds=time_budget_seconds)
    run_id = f"{slug(str(instance['metadata']['dataset_id']))}__{slug(algorithm)}__seed{random_seed:02d}__budget{budget}"
    run_dir = outputs_root / run_id
    write_run_outputs(run_dir, result)
    _append_raw_result(outputs_root / "raw_results.csv", run_id, result["metrics"])
    return run_dir


def _split_cli_tokens(value: str | Sequence[str]) -> list[str]:
    raw_items = [value] if isinstance(value, str) else list(value)
    tokens: list[str] = []
    for item in raw_items:
        for token in str(item).split(","):
            cleaned = token.strip()
            if cleaned:
                tokens.append(cleaned)
    return tokens


def algorithms_for_group(group: str | Sequence[str]) -> list[str]:
    groups = {
        "all_external": list(EXTERNAL_BASELINES),
        "all_external_with_exact": list(EXTERNAL_BASELINES) + list(EXACT_SMALL_ALGORITHMS),
        "ablation": list(ABLATION_VARIANTS) + list(PROPOSED_ALGORITHMS),
        "all": list(EXTERNAL_BASELINES) + list(ABLATION_VARIANTS) + list(PROPOSED_ALGORITHMS),
        "proposed": list(PROPOSED_ALGORITHMS),
        "exact_small": list(EXACT_SMALL_ALGORITHMS),
    }
    selected: list[str] = []
    for token in _split_cli_tokens(group):
        selected.extend(groups.get(token, [token]))
    deduped: list[str] = []
    for algorithm in selected:
        if algorithm not in deduped:
            deduped.append(algorithm)
    return deduped


def parse_seed_range(value: str | Sequence[str]) -> list[int]:
    seeds: list[int] = []
    for token in _split_cli_tokens(value):
        if "-" in token:
            left, right = token.split("-", 1)
            seeds.extend(range(int(left), int(right) + 1))
        else:
            seeds.append(int(token))
    return seeds


def suite_datasets(suite: str, dataset: str | None, seeds: list[int]) -> list[tuple[str, int]]:
    if dataset:
        return [(dataset, seed) for seed in seeds]
    if suite == "smoke":
        smoke = [
            "SHB_3Cargo_N030_loose_seed{seed:02d}",
            "SHB_3Cargo_N030_normal_seed{seed:02d}",
            "SHB_3Cargo_N060_loose_seed{seed:02d}",
        ]
        return [(template.format(seed=seed), seed) for seed in seeds for template in smoke]
    if suite == "main":
        return [(f"B_SHB_3Cargo_Main/N030_normal_seed{seed:02d}", seed) for seed in seeds]
    if suite == "stress":
        return [(f"C_Stress_PortConflict/N060_seed{seed:02d}", seed) for seed in seeds]
    if suite == "ablation":
        return [(f"C_Stress_PortConflict/N060_seed{seed:02d}", seed) for seed in seeds]
    if suite == "exact_small":
        return [(dataset, seed) for seed in seeds for dataset in ("D_ExactSmall_N008", "D_ExactSmall_N012")]
    raise ValueError(f"Unsupported suite: {suite}")


def run_suite(
    suite: str,
    algorithms: str | Sequence[str],
    seeds: str | Sequence[str],
    budget: int,
    benchmarks_root: Path,
    outputs_root: Path,
    dataset: str | None = None,
    time_budget_seconds: float | None = None,
) -> list[Path]:
    seed_values = parse_seed_range(seeds)
    algorithm_values = algorithms_for_group(algorithms)
    run_dirs: list[Path] = []
    for dataset_name, seed in suite_datasets(suite, dataset, seed_values):
        for algorithm in algorithm_values:
            if algorithm == "ExactSmall" and not dataset_name.startswith("D_ExactSmall"):
                continue
            run_dirs.append(run_single(dataset_name, algorithm, budget, benchmarks_root, outputs_root, random_seed=seed, time_budget_seconds=time_budget_seconds))
    return run_dirs


def summarize_outputs(input_root: Path, output_root: Path) -> dict[str, Path]:
    metrics = _collect_metrics(input_root)
    return summarize_metrics_rows(metrics, output_root, input_root=input_root)


def summarize_metrics_rows(metrics: list[dict[str, Any]], output_root: Path, input_root: Path | None = None) -> dict[str, Path]:
    output_root.mkdir(parents=True, exist_ok=True)
    raw_path = output_root / "raw_results.csv"
    _write_metrics_csv(raw_path, metrics)
    by_dataset = _summarize(metrics, group_key="dataset_id")
    by_algorithm = _summarize(metrics, group_key="algorithm")
    dataset_path = output_root / "summary_by_dataset.csv"
    algorithm_path = output_root / "summary_by_algorithm.csv"
    _write_summary(dataset_path, by_dataset)
    _write_summary(algorithm_path, by_algorithm)
    ablation_path = output_root / "ablation_summary.csv"
    failed_path = output_root / "failed_runs.csv"
    exact_path = output_root / "exact_small_gap.csv"
    _write_rows(ablation_path, _ablation_summary(metrics), _ABLATION_SUMMARY_FIELDS)
    _write_rows(failed_path, _failed_runs(metrics), _FAILED_RUN_FIELDS)
    _write_rows(exact_path, _exact_small_gap_rows(metrics, input_root), _EXACT_GAP_FIELDS)
    return {
        "raw": raw_path,
        "summary_by_dataset": dataset_path,
        "summary_by_algorithm": algorithm_path,
        "ablation_summary": ablation_path,
        "failed_runs": failed_path,
        "exact_small_gap": exact_path,
    }


def _collect_metrics(input_root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in sorted(input_root.glob("*/metrics.json")):
        with path.open("r", encoding="utf-8") as handle:
            item = json.load(handle)
        item["run_id"] = path.parent.name
        rows.append(item)
    if (input_root / "raw_results.csv").exists():
        # Directory metrics are authoritative; raw_results.csv is a convenience append log.
        return rows
    return rows


def _append_raw_result(path: Path, run_id: str, metrics: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["run_id"] + METRIC_KEYS
    rows: list[dict[str, Any]] = []
    if path.exists():
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = [row for row in csv.DictReader(handle) if row.get("run_id") != run_id]
    row = {"run_id": run_id, **metrics}
    rows.append({key: _csv_value(row.get(key, "")) for key in fieldnames})
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_metrics_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fieldnames = ["run_id"] + METRIC_KEYS
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _csv_value(row.get(key, "")) for key in fieldnames})


def _summarize(rows: list[dict[str, Any]], group_key: str) -> list[dict[str, Any]]:
    numeric_metrics = [
        "volume_utilization",
        "loaded_ratio",
        "total_reloading_operations",
        "blocking_graph_edges",
        "hard_violation_count",
        "support_ratio",
        "local_load_violation_count",
        "TCG_abs_error",
        "LCG_abs_error",
        "decoder_evaluations",
        "runtime_seconds",
    ]
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(str(row.get(group_key, "")), []).append(row)
    summary: list[dict[str, Any]] = []
    for group, items in groups.items():
        for metric in numeric_metrics:
            values = [float(item[metric]) for item in items if item.get(metric) not in ("", None)]
            if not values:
                continue
            summary.append(
                {
                    group_key: group,
                    "metric": metric,
                    "mean": _mean(values),
                    "std": _std(values),
                    "median": _median(values),
                    "best": max(values) if metric not in {"total_reloading_operations", "blocking_graph_edges", "local_load_violation_count", "TCG_abs_error", "LCG_abs_error", "runtime_seconds"} else min(values),
                    "worst": min(values) if metric not in {"total_reloading_operations", "blocking_graph_edges", "local_load_violation_count", "TCG_abs_error", "LCG_abs_error", "runtime_seconds"} else max(values),
                    "runtime_mean": _mean(_float_values(items, "runtime_seconds")),
                    "runtime_std": _std(_float_values(items, "runtime_seconds")),
                    "count": len(values),
                    "n": len(values),
                }
            )
    return summary


def _write_summary(path: Path, rows: list[dict[str, Any]]) -> None:
    fieldnames = list(rows[0].keys()) if rows else ["metric", "mean", "std", "median", "best", "worst", "runtime_mean", "runtime_std", "count", "n"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


_ABLATION_SUMMARY_FIELDS = [
    "algorithm",
    "algorithm_category",
    "count",
    "mean_loaded_ratio",
    "mean_volume_utilization",
    "mean_total_reloading_operations",
    "mean_hard_violation_count",
    "mean_objective_value",
    "mean_runtime_seconds",
]

_FAILED_RUN_FIELDS = ["run_id", "dataset_id", "algorithm", "seed", "status", "hard_violation_count", "error_message"]

_EXACT_GAP_FIELDS = [
    "dataset_id",
    "n",
    "algorithm",
    "best_known_objective",
    "algorithm_objective",
    "optimality_gap",
    "solver_status",
    "runtime_seconds",
]


def _write_rows(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _csv_value(row.get(key, "")) for key in fieldnames})


def _ablation_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    selected = [
        row
        for row in rows
        if row.get("algorithm_category") in {"ablation_variant", "proposed"} or row.get("algorithm") in set(ABLATION_VARIANTS + PROPOSED_ALGORITHMS)
    ]
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in selected:
        groups.setdefault(str(row.get("algorithm", "")), []).append(row)
    summary: list[dict[str, Any]] = []
    for algorithm, items in sorted(groups.items()):
        summary.append(
            {
                "algorithm": algorithm,
                "algorithm_category": str(items[0].get("algorithm_category", "")),
                "count": len(items),
                "mean_loaded_ratio": _mean(_float_values(items, "loaded_ratio")),
                "mean_volume_utilization": _mean(_float_values(items, "volume_utilization")),
                "mean_total_reloading_operations": _mean(_float_values(items, "total_reloading_operations")),
                "mean_hard_violation_count": _mean(_float_values(items, "hard_violation_count")),
                "mean_objective_value": _mean(_float_values(items, "objective_value")),
                "mean_runtime_seconds": _mean(_float_values(items, "runtime_seconds")),
            }
        )
    return summary


def _failed_runs(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failed: list[dict[str, Any]] = []
    for row in rows:
        status = str(row.get("status", "ok"))
        if status in {"", "ok"}:
            continue
        failed.append(
            {
                "run_id": row.get("run_id", ""),
                "dataset_id": row.get("dataset_id", ""),
                "algorithm": row.get("algorithm", ""),
                "seed": row.get("seed", row.get("random_seed", "")),
                "status": status,
                "hard_violation_count": row.get("hard_violation_count", ""),
                "error_message": row.get("error_message", ""),
            }
        )
    return failed


def _exact_small_gap_rows(rows: list[dict[str, Any]], input_root: Path | None) -> list[dict[str, Any]]:
    reports: dict[str, dict[str, Any]] = {}
    if input_root is not None:
        for path in sorted(input_root.glob("*/exact_report.json")):
            with path.open("r", encoding="utf-8") as handle:
                reports[path.parent.name] = json.load(handle)
    exact_rows: list[dict[str, Any]] = []
    for row in rows:
        if row.get("algorithm_category") != "exact_small" and row.get("algorithm") not in EXACT_SMALL_ALGORITHMS:
            continue
        report = reports.get(str(row.get("run_id", "")), {})
        dataset_id = str(row.get("dataset_id", ""))
        best_known = report.get("best_known_objective", row.get("best_known_objective", ""))
        algorithm_objective = report.get("algorithm_objective", report.get("proposed_objective", row.get("algorithm_objective", row.get("proposed_objective", ""))))
        solver_status = report.get("feasibility_status", row.get("solver_status", row.get("feasibility_status", "")))
        exact_rows.append(
            {
                "dataset_id": dataset_id,
                "n": _exact_small_n(dataset_id),
                "algorithm": row.get("algorithm", ""),
                "best_known_objective": best_known,
                "algorithm_objective": algorithm_objective,
                "optimality_gap": report.get("optimality_gap", row.get("optimality_gap", "")),
                "solver_status": solver_status,
                "runtime_seconds": row.get("runtime_seconds", report.get("runtime", "")),
            }
        )
    return exact_rows


def _exact_small_n(dataset_id: str) -> str:
    match = re.search(r"D_ExactSmall_N(\d+)", dataset_id)
    if not match:
        return ""
    return str(int(match.group(1)))


def _float_values(rows: list[dict[str, Any]], key: str) -> list[float]:
    values: list[float] = []
    for row in rows:
        value = row.get(key)
        if value in ("", None):
            continue
        values.append(float(value))
    return values


def _csv_value(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return value


def _mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return round(sum(values) / len(values), 6)


def _std(values: list[float]) -> float:
    if len(values) <= 1:
        return 0.0
    mean = sum(values) / len(values)
    return round((sum((value - mean) ** 2 for value in values) / (len(values) - 1)) ** 0.5, 6)


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return round(ordered[mid], 6)
    return round((ordered[mid - 1] + ordered[mid]) / 2.0, 6)


def now_run_stamp() -> str:
    return datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
