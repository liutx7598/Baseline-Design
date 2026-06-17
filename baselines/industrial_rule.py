from __future__ import annotations

from ._common import baseline_cli, solve_dataset

ALGORITHM = "IndustrialRule"


def solve(dataset_dir: str, budget: int = 1000, seed: int | None = None) -> dict:
    return solve_dataset(dataset_dir, ALGORITHM, budget, seed)


if __name__ == "__main__":
    baseline_cli(ALGORITHM)

