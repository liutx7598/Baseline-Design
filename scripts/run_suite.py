from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shb.runner import run_suite


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SHB benchmark suites with fixed decoder-evaluation budgets.")
    parser.add_argument("--suite", default="smoke", choices=["smoke", "main", "stress", "ablation", "exact_small"])
    parser.add_argument("--algorithms", nargs="+", default=["all_external"])
    parser.add_argument("--seeds", nargs="+", default=["1"])
    parser.add_argument("--budget", type=int, default=1000)
    parser.add_argument("--dataset", default=None)
    parser.add_argument("--time-budget-seconds", type=float, default=None)
    parser.add_argument("--benchmarks-root", default="benchmarks")
    parser.add_argument("--outputs-root", default="outputs")
    parser.add_argument("--output", default=None, help="Alias for --outputs-root.")
    args = parser.parse_args()

    suite = args.suite
    dataset = args.dataset
    outputs_root = Path(args.output or args.outputs_root)

    run_dirs = run_suite(
        suite,
        args.algorithms,
        args.seeds,
        args.budget,
        Path(args.benchmarks_root),
        outputs_root,
        dataset=dataset,
        time_budget_seconds=args.time_budget_seconds,
    )
    for run_dir in run_dirs:
        print(run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
