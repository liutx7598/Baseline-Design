from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shb.runner import run_single


def main() -> int:
    parser = argparse.ArgumentParser(description="Run one algorithm on one single-hold breakbulk benchmark instance.")
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--algorithm", required=True)
    parser.add_argument("--budget", type=int, default=1000)
    parser.add_argument("--time-budget-seconds", type=float, default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--benchmarks-root", default="benchmarks")
    parser.add_argument("--outputs-root", default="outputs")
    args = parser.parse_args()
    run_dir = run_single(
        dataset=args.dataset,
        algorithm=args.algorithm,
        budget=args.budget,
        benchmarks_root=Path(args.benchmarks_root),
        outputs_root=Path(args.outputs_root),
        random_seed=args.seed,
        time_budget_seconds=args.time_budget_seconds,
    )
    print(run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
