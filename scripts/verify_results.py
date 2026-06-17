from __future__ import annotations

import argparse
import csv
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify acceptance result CSV files.")
    parser.add_argument("--results-root", default="results")
    parser.add_argument("--strict-smoke", action="store_true")
    parser.add_argument("--strict-main", action="store_true")
    args = parser.parse_args()

    root = Path(args.results_root)
    schema_pass = True
    scientific_pass = True
    required_files = ["raw_results.csv", "summary_by_dataset.csv", "summary_by_algorithm.csv", "exact_small_gap.csv", "ablation_summary.csv", "failed_runs.csv", "statistical_tests.csv"]
    missing = [name for name in required_files if not (root / name).exists()]
    if missing:
        for name in missing:
            print(f"FAIL missing {root / name}")
        print("schema_pass=false")
        print("scientific_pass=false")
        return 1
    with (root / "raw_results.csv").open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = set(reader.fieldnames or [])
        raw_rows = list(reader)
    required_columns = {"algorithm_category", "hard_violation_count", "decoder_evaluations", "seed", "status", "reloading_P1", "reloading_P2", "reloading_P3"}
    missing_columns = sorted(required_columns - fields)
    if missing_columns:
        print(f"FAIL raw_results.csv missing columns: {', '.join(missing_columns)}")
        print("schema_pass=false")
        print("scientific_pass=false")
        return 1
    with (root / "exact_small_gap.csv").open("r", encoding="utf-8-sig", newline="") as handle:
        exact_fields = set(csv.DictReader(handle).fieldnames or [])
    exact_required = {"dataset_id", "n", "algorithm", "best_known_objective", "algorithm_objective", "optimality_gap", "solver_status", "runtime_seconds"}
    missing_exact = sorted(exact_required - exact_fields)
    if missing_exact:
        print(f"FAIL exact_small_gap.csv missing columns: {', '.join(missing_exact)}")
        print("schema_pass=false")
        print("scientific_pass=false")
        return 1
    with (root / "statistical_tests.csv").open("r", encoding="utf-8-sig", newline="") as handle:
        stats_fields = set(csv.DictReader(handle).fieldnames or [])
    stats_required = {"dataset_group", "metric", "algorithm_a", "algorithm_b", "test_name", "p_value", "effect_size", "significant"}
    missing_stats = sorted(stats_required - stats_fields)
    if missing_stats:
        print(f"FAIL statistical_tests.csv missing columns: {', '.join(missing_stats)}")
        print("schema_pass=false")
        print("scientific_pass=false")
        return 1
    failed_runs_count = sum(1 for row in raw_rows if row.get("status") not in {"", "ok"})
    full_rows = [row for row in raw_rows if row.get("algorithm") == "FullProposed"]
    full_hard = [row for row in full_rows if row.get("status") == "hard_infeasible" or row.get("is_hard_feasible") in {"False", "false", "0"}]
    full_rate = _hard_feasible_rate(full_rows)
    if args.strict_smoke and full_hard:
        scientific_pass = False
        for row in full_hard[:10]:
            print(f"FAIL strict-smoke FullProposed hard_infeasible: {row.get('dataset_id')} seed={row.get('seed')}")
    if args.strict_main and full_rate < 0.9:
        scientific_pass = False
        print(f"FAIL strict-main FullProposed hard_feasible_rate={full_rate:.4f} < 0.9000")

    print(f"schema_pass={str(schema_pass).lower()}")
    print(f"scientific_pass={str(scientific_pass).lower()}")
    print(f"failed_runs_count={failed_runs_count}")
    print(f"FullProposed_hard_feasible_rate={full_rate:.4f}")
    if schema_pass and scientific_pass:
        print("VERIFY_RESULTS_OK")
        return 0
    return 1


def _hard_feasible_rate(rows: list[dict[str, str]]) -> float:
    if not rows:
        return 0.0
    feasible = sum(1 for row in rows if row.get("status") == "ok" and row.get("is_hard_feasible") not in {"False", "false", "0"})
    return feasible / len(rows)


if __name__ == "__main__":
    raise SystemExit(main())
