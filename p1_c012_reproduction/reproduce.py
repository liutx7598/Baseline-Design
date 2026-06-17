from __future__ import annotations

import argparse
from pathlib import Path

from p1_c012.data import expand_paper_cargoes, paper_cargo_types, paper_hold, paper_unloading_plan
from p1_c012.ga import GeneticAlgorithm, GeneticParameters
from p1_c012.report import write_solution_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Reproduce the P1-C012 general cargo stowage experiment.")
    parser.add_argument("--generations", type=int, default=300)
    parser.add_argument("--population", type=int, default=80)
    parser.add_argument("--seed", type=int, default=12245)
    parser.add_argument("--out", type=Path, default=Path("output/p1_c012_solution.json"))
    args = parser.parse_args()

    hold = paper_hold()
    cargoes = expand_paper_cargoes(paper_cargo_types(), paper_unloading_plan())
    params = GeneticParameters(population_size=args.population, generations=args.generations, seed=args.seed)
    solution = GeneticAlgorithm(hold, cargoes, params).run()
    write_solution_report(solution, args.out)

    print("P1-C012 reproduction run")
    print(f"Loaded cargoes: {solution.loaded_count}")
    print(f"Loaded volume: {solution.loaded_volume:,} ({solution.utilization:.2%})")
    print(f"Loaded weight: {solution.loaded_weight:,} / {hold.max_weight:,}")
    print(f"Reloading operations: {solution.reloading_total} {solution.reloading.by_port}")
    print(f"Objective: {solution.objective:.4f}")
    print(f"Report: {args.out}")


if __name__ == "__main__":
    main()
