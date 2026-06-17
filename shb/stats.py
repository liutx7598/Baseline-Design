from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

from .constants import EXTERNAL_BASELINES

KEY_METRICS = [
    "volume_utilization",
    "loaded_ratio",
    "total_reloading_operations",
    "blocking_graph_edges",
    "support_ratio",
    "local_load_violation_count",
    "TCG_abs_error",
    "LCG_abs_error",
    "runtime_seconds",
]


def wilcoxon_tests(metrics_csv: Path, baseline: str, proposed: str, output_path: Path) -> list[dict[str, Any]]:
    rows = _read_csv(metrics_csv)
    results: list[dict[str, Any]] = []
    baselines = [item for item in EXTERNAL_BASELINES if item != "ExactSmall"] if baseline == "all_external" else [baseline]
    dataset_groups = sorted({_dataset_group(row["dataset_id"]) for row in rows if row.get("dataset_id")})
    for baseline_algorithm in baselines:
        for dataset_group in dataset_groups:
            for metric in KEY_METRICS:
                base_values = _values_by_seed(rows, dataset_group, baseline_algorithm, metric)
                prop_values = _values_by_seed(rows, dataset_group, proposed, metric)
                common_seeds = sorted(set(base_values) & set(prop_values))
                pairs = [(base_values[seed], prop_values[seed]) for seed in common_seeds]
                if not pairs:
                    continue
                diffs = [p - b for b, p in pairs if abs(p - b) > 1e-12]
                if len(pairs) < 2:
                    p_value: float | str = ""
                    effect: float | str = ""
                    significant: bool | str = "insufficient_samples"
                else:
                    p_value = _wilcoxon_signed_rank_pvalue(diffs)
                    effect = _rank_biserial_effect(diffs)
                    significant = p_value < 0.05
                results.append(
                    {
                        "dataset_group": dataset_group,
                        "metric": metric,
                        "algorithm_a": baseline_algorithm,
                        "algorithm_b": proposed,
                        "test_name": "wilcoxon_signed_rank",
                        "p_value": round(p_value, 6) if isinstance(p_value, float) else p_value,
                        "effect_size": round(effect, 6) if isinstance(effect, float) else effect,
                        "significant": significant,
                    }
                )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        fieldnames = ["dataset_group", "metric", "algorithm_a", "algorithm_b", "test_name", "p_value", "effect_size", "significant"]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in results:
            writer.writerow(row)
    return results


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _dataset_group(dataset_id: str) -> str:
    cleaned = dataset_id.strip()
    cleaned = cleaned.replace("\\", "/")
    if cleaned.startswith("D_ExactSmall_N"):
        return cleaned.split("/")[0]
    return cleaned.rsplit("_seed", 1)[0]


def _values_by_seed(rows: list[dict[str, str]], dataset_group: str, algorithm: str, metric: str) -> dict[int, float]:
    values: dict[int, float] = {}
    for row in rows:
        if row.get("algorithm") != algorithm:
            continue
        if _dataset_group(row.get("dataset_id", "")) != dataset_group:
            continue
        value = row.get(metric)
        if value in ("", None):
            continue
        seed = int(row.get("seed") or row.get("random_seed") or 0)
        values[seed] = float(value)
    return values


def _wilcoxon_signed_rank_pvalue(diffs: list[float]) -> float:
    n = len(diffs)
    if n == 0:
        return 1.0
    ranked = _rank_abs(diffs)
    w_plus = sum(rank for diff, rank in ranked if diff > 0)
    w_minus = sum(rank for diff, rank in ranked if diff < 0)
    w = min(w_plus, w_minus)
    if n <= 12:
        return _exact_wilcoxon_pvalue([rank for _, rank in ranked], w)
    mean = n * (n + 1) / 4.0
    var = n * (n + 1) * (2 * n + 1) / 24.0
    z = (w - mean + 0.5) / math.sqrt(var)
    return min(1.0, 2.0 * _normal_cdf(z))


def _rank_biserial_effect(diffs: list[float]) -> float:
    ranked = _rank_abs(diffs)
    total = sum(rank for _, rank in ranked)
    if total <= 0:
        return 0.0
    w_plus = sum(rank for diff, rank in ranked if diff > 0)
    w_minus = sum(rank for diff, rank in ranked if diff < 0)
    return (w_plus - w_minus) / total


def _rank_abs(diffs: list[float]) -> list[tuple[float, float]]:
    ordered = sorted(enumerate(abs(value) for value in diffs), key=lambda item: item[1])
    ranks = [0.0] * len(diffs)
    index = 0
    while index < len(ordered):
        end = index + 1
        while end < len(ordered) and abs(ordered[end][1] - ordered[index][1]) <= 1e-12:
            end += 1
        avg_rank = (index + 1 + end) / 2.0
        for pos in range(index, end):
            ranks[ordered[pos][0]] = avg_rank
        index = end
    return [(diffs[i], ranks[i]) for i in range(len(diffs))]


def _exact_wilcoxon_pvalue(ranks: list[float], observed_w: float) -> float:
    total_cases = 2 ** len(ranks)
    extreme = 0
    total_rank = sum(ranks)
    for mask in range(total_cases):
        w_plus = 0.0
        for index, rank in enumerate(ranks):
            if mask & (1 << index):
                w_plus += rank
        w = min(w_plus, total_rank - w_plus)
        if w <= observed_w + 1e-12:
            extreme += 1
    return extreme / total_cases


def _normal_cdf(value: float) -> float:
    return 0.5 * (1.0 + math.erf(value / math.sqrt(2.0)))
