from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shb.runner import run_suite


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a benchmark suite with fair decoder-evaluation budgets.")
    parser.add_argument("--suite", required=True, choices=["main", "stress", "ablation", "exact_small"])
    parser.add_argument("--algorithms", required=True)
    parser.add_argument("--seeds", default="1-20")
    parser.add_argument("--budget", type=int, default=1000)
    parser.add_argument("--dataset", default=None)
    parser.add_argument("--time-budget-seconds", type=float, default=None)
    parser.add_argument("--benchmarks-root", default="benchmarks")
    parser.add_argument("--outputs-root", default="outputs")
    args = parser.parse_args()
    run_dirs = run_suite(
        args.suite,
        args.algorithms,
        args.seeds,
        args.budget,
        Path(args.benchmarks_root),
        Path(args.outputs_root),
        dataset=args.dataset,
        time_budget_seconds=args.time_budget_seconds,
    )
    for run_dir in run_dirs:
        print(run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
