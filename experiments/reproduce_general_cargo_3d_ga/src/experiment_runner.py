from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .data_builder import DATA_DIR, OUTPUT_DIR, build_data, load_data, paper_ports
from .genetic_algorithm import GAConfig, GeneticAlgorithm
from .metrics import compute_metrics
from .reloading_counter import count_reloading_operations
from .visualization import write_all_figures


def _write_outputs(result: dict, output_dir: Path, hold_config: dict, simulation_results: pd.DataFrame, make_figures: bool = True) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    figures_dir = output_dir / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)
    layout = result["layout"]
    reloading = result["reloading"]
    metrics = result["metrics"]

    layout.to_csv(output_dir / "layout.csv", index=False)
    pd.DataFrame(reloading["per_port"]).to_csv(output_dir / "port_reloading.csv", index=False)
    (output_dir / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    solution_payload = {
        "chromosome": result["chromosome"],
        "metrics": metrics,
        "reloading": reloading,
        "history": result.get("history", []),
    }
    (output_dir / "best_solution.json").write_text(json.dumps(solution_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    simulation_results.to_csv(output_dir / "simulation_results.csv", index=False)
    if make_figures:
        write_all_figures(layout, hold_config, pd.DataFrame(reloading["per_port"]), simulation_results, figures_dir)


def _run_ga(
    cargo_items: pd.DataFrame,
    hold_config: dict,
    seed: int,
    beta: float,
    population_size: int,
    generations: int,
    ports: list[str],
    time_limit_seconds: float | None = None,
) -> dict:
    config = GAConfig(population_size=population_size, generations=generations, beta=beta, random_seed=seed)
    if time_limit_seconds is not None:
        config.time_limit_seconds = time_limit_seconds
    return GeneticAlgorithm(cargo_items, hold_config, config, ports).run()


def _load_from_subdir(data_subdir: str | None):
    if data_subdir:
        data_dir = DATA_DIR / data_subdir
        cargo_items = pd.read_csv(data_dir / "cargo_items.csv")
        hold_config = json.loads((data_dir / "hold_config.json").read_text(encoding="utf-8"))
        return cargo_items, hold_config
    return load_data()


def run_experiment(
    mode: str,
    seed: int = 42,
    seeds: list[int] | None = None,
    population_size: int = 80,
    generations: int = 300,
    output_dir: Path | None = None,
    make_figures: bool = True,
    data_subdir: str | None = None,
    ports: list[str] | None = None,
) -> dict:
    output_dir = output_dir or OUTPUT_DIR
    ports = ports or paper_ports()
    if mode == "build-data":
        data = build_data()
        return {"data": data, "metrics": {"cargo_item_count": len(data["cargo_items"])}}

    cargo_items, hold_config = _load_from_subdir(data_subdir)
    if mode == "volume-only":
        result = _run_ga(cargo_items, hold_config, seed, beta=0.0, population_size=population_size, generations=generations, ports=ports)
        result["metrics"]["mode"] = "VolumeOnly-GA"
        simulation = pd.DataFrame([{**result["metrics"], "mode": "VolumeOnly-GA"}])
        _write_outputs(result, output_dir, hold_config, simulation, make_figures)
        return result

    if mode == "run-ga":
        result = _run_ga(cargo_items, hold_config, seed, beta=0.2, population_size=population_size, generations=generations, ports=ports)
        result["metrics"]["mode"] = "ComplexityAware-GA"
        simulation = pd.DataFrame([{**result["metrics"], "mode": "ComplexityAware-GA"}])
        _write_outputs(result, output_dir, hold_config, simulation, make_figures)
        return result

    if mode == "compare":
        volume = _run_ga(cargo_items, hold_config, seed, beta=0.0, population_size=population_size, generations=generations, ports=ports)
        volume["metrics"]["mode"] = "VolumeOnly-GA"
        aware = _run_ga(cargo_items, hold_config, seed, beta=0.2, population_size=population_size, generations=generations, ports=ports)
        aware["metrics"]["mode"] = "ComplexityAware-GA"
        simulation = pd.DataFrame([{**volume["metrics"], "mode": "VolumeOnly-GA"}, {**aware["metrics"], "mode": "ComplexityAware-GA"}])
        _write_outputs(aware, output_dir, hold_config, simulation, make_figures)
        return {"volume_only": volume, "complexity_aware": aware, "metrics": aware["metrics"]}

    if mode == "run-15":
        seeds = seeds or list(range(1, 16))
        results = []
        best = None
        volume_reference = _run_ga(cargo_items, hold_config, 42, beta=0.0, population_size=population_size, generations=generations, ports=ports, time_limit_seconds=30.0)
        volume_reference["metrics"]["mode"] = "VolumeOnly-GA"
        results.append({**volume_reference["metrics"], "mode": "VolumeOnly-GA"})
        for item_seed in seeds:
            result = _run_ga(cargo_items, hold_config, item_seed, beta=0.2, population_size=population_size, generations=generations, ports=ports, time_limit_seconds=5.0)
            result["metrics"]["mode"] = "ComplexityAware-GA"
            results.append({**result["metrics"], "mode": "ComplexityAware-GA"})
            if best is None or result["metrics"]["fitness"] > best["metrics"]["fitness"]:
                best = result
        assert best is not None
        simulation = pd.DataFrame(results)
        _write_outputs(best, output_dir, hold_config, simulation, make_figures)
        return {"best": best, "metrics": best["metrics"], "simulation_results": simulation}

    raise ValueError(f"Unknown mode: {mode}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=["build-data", "run-ga", "run-15", "volume-only", "compare"])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--seeds", nargs="*", type=int)
    parser.add_argument("--population-size", type=int, default=80)
    parser.add_argument("--generations", type=int, default=300)
    args = parser.parse_args()
    result = run_experiment(args.mode, seed=args.seed, seeds=args.seeds, population_size=args.population_size, generations=args.generations)
    metrics = result.get("metrics") or result.get("best", {}).get("metrics") or {}
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
