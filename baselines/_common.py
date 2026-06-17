from __future__ import annotations

import argparse
from pathlib import Path

from shb.io_utils import load_instance, write_run_outputs
from shb.algorithms import solve_instance


def solve_dataset(dataset_dir: str | Path, algorithm: str, budget: int = 1000, seed: int | None = None) -> dict:
    instance = load_instance(Path(dataset_dir))
    return solve_instance(instance, algorithm, budget=budget, random_seed=seed)


def baseline_cli(algorithm: str) -> None:
    parser = argparse.ArgumentParser(description=f"Run {algorithm} external baseline.")
    parser.add_argument("--dataset-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--budget", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()
    result = solve_dataset(args.dataset_dir, algorithm, args.budget, args.seed)
    write_run_outputs(Path(args.output_dir), result)

