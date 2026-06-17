from __future__ import annotations

from shb.algorithms import solve_instance


def solve(instance: dict, budget: int = 1000, seed: int | None = None) -> dict:
    return solve_instance(instance, "FullProposed", budget=budget, random_seed=seed)

