from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass

import pandas as pd

from .data_builder import HOLD_CONFIG, paper_ports
from .metrics import compute_metrics
from .reloading_counter import count_reloading_operations
from .stowage_decoder import LAYOUT_COLUMNS, cargo_items_to_records


@dataclass
class GAConfig:
    population_size: int = 80
    generations: int = 300
    alpha: float = 1 / 37_440_000
    beta: float = 0.2
    crossover_method: str = "PMX"
    selection_method: str = "roulette"
    mutation_method: str = "loaded_unloaded_swap"
    random_seed: int = 42
    elite_size: int = 2
    early_stop_patience: int = 12
    time_limit_seconds: float = 30.0


def pmx_crossover(parent_a: list[str], parent_b: list[str], rng: random.Random) -> list[str]:
    size = len(parent_a)
    left = rng.randrange(size)
    right = rng.randrange(left, size)
    child: list[str | None] = [None] * size
    child[left : right + 1] = parent_a[left : right + 1]
    segment = set(parent_a[left : right + 1])
    for index in range(left, right + 1):
        gene = parent_b[index]
        if gene in segment:
            continue
        position = index
        while child[position] is not None:
            mapped_gene = parent_a[position]
            position = parent_b.index(mapped_gene)
        child[position] = gene
    for index, gene in enumerate(parent_b):
        if child[index] is None:
            child[index] = gene
    return [gene for gene in child if gene is not None]


class GeneticAlgorithm:
    def __init__(self, cargo_items: pd.DataFrame, hold_config: dict | None = None, config: GAConfig | None = None, ports: list[str] | None = None):
        self.cargo_items = cargo_items.reset_index(drop=True)
        self.hold_config = hold_config or HOLD_CONFIG
        self.config = config or GAConfig()
        self.ports = ports or paper_ports()
        self.rng = random.Random(self.config.random_seed)
        self.gene_ids = [str(value) for value in self.cargo_items["cargo_id"].tolist()]
        self.cargo_by_id = cargo_items_to_records(self.cargo_items)
        self._cache: dict[tuple[str, ...], dict] = {}

    def run(self) -> dict:
        population = self._initial_population()
        best: dict | None = None
        history: list[dict] = []
        no_improvement = 0
        started_at = time.time()

        for generation in range(self.config.generations + 1):
            evaluated = [self.evaluate(chromosome, generation) for chromosome in population]
            evaluated.sort(key=lambda item: item["metrics"]["fitness"], reverse=True)
            if best is None or evaluated[0]["metrics"]["fitness"] > best["metrics"]["fitness"]:
                best = evaluated[0]
                no_improvement = 0
            else:
                no_improvement += 1
            history.append(
                {
                    "generation": generation,
                    "best_fitness": evaluated[0]["metrics"]["fitness"],
                    "loaded_volume": evaluated[0]["metrics"]["loaded_volume"],
                    "total_reloading": evaluated[0]["metrics"]["total_reloading"],
                    "loaded_count": evaluated[0]["metrics"]["loaded_count"],
                }
            )
            if generation == self.config.generations:
                break
            if no_improvement >= self.config.early_stop_patience:
                break
            if time.time() - started_at >= self.config.time_limit_seconds:
                break

            next_population = [item["chromosome"] for item in evaluated[: self.config.elite_size]]
            while len(next_population) < self.config.population_size:
                first = self._roulette_select(evaluated)
                second = self._roulette_select(evaluated)
                child = pmx_crossover(first, second, self.rng)
                child = self._loaded_unloaded_mutation(child)
                next_population.append(child)
            population = next_population

        assert best is not None
        best["history"] = history
        return best

    def evaluate(self, chromosome: list[str], generation: int = 0) -> dict:
        key = tuple(chromosome)
        cached = self._cache.get(key)
        if cached is not None:
            result = {
                "chromosome": list(cached["chromosome"]),
                "layout": cached["layout"].copy(),
                "reloading": json.loads(json.dumps(cached["reloading"])),
                "metrics": dict(cached["metrics"]),
            }
            result["metrics"]["generation"] = generation
            return result
        layout = self._fast_decode(chromosome)
        reloading = count_reloading_operations(layout, self.ports)
        metrics = compute_metrics(layout, reloading, self.hold_config, self.config.alpha, self.config.beta, self.config.random_seed, generation)
        result = {"chromosome": list(chromosome), "layout": layout, "reloading": reloading, "metrics": metrics}
        self._cache[key] = {"chromosome": list(chromosome), "layout": layout.copy(), "reloading": reloading, "metrics": dict(metrics)}
        return result

    def _fast_decode(self, chromosome: list[str]) -> pd.DataFrame:
        hold_length = float(self.hold_config.get("length", self.hold_config.get("hold_length")))
        hold_width = float(self.hold_config.get("width", self.hold_config.get("hold_width")))
        hold_height = float(self.hold_config.get("height", self.hold_config.get("hold_height")))
        max_load = float(self.hold_config["max_load"])
        points: set[tuple[float, float, float]] = {(0.0, 0.0, 0.0)}
        placed: list[dict] = []
        rows: list[dict] = []
        total_weight = 0.0

        for cargo_id in chromosome:
            cargo = self.cargo_by_id[str(cargo_id)]
            if total_weight + float(cargo["weight"]) > max_load + 1e-9:
                rows.append(self._unloaded_row(cargo, "weight_limit_exceeded"))
                continue
            selected = None
            reason = "no_feasible_loading_point"
            for point in sorted(points, key=lambda item: (item[1], item[0], item[2])):
                for orientation, length, width in ((0, cargo["length"], cargo["width"]), (90, cargo["width"], cargo["length"])):
                    x, y, z = point
                    height = cargo["height"]
                    if x + length > hold_length + 1e-9 or y + width > hold_width + 1e-9 or z + height > hold_height + 1e-9:
                        reason = "bounds_or_overlap_constraint_failed"
                        continue
                    overlaps = False
                    for item in placed:
                        if (
                            x < item["x"] + item["length"] - 1e-9
                            and x + length > item["x"] + 1e-9
                            and y < item["y"] + item["width"] - 1e-9
                            and y + width > item["y"] + 1e-9
                            and z < item["z"] + item["height"] - 1e-9
                            and z + height > item["z"] + 1e-9
                        ):
                            overlaps = True
                            break
                    if overlaps:
                        reason = "bounds_or_overlap_constraint_failed"
                        continue
                    if z > 1e-9:
                        support = 0.0
                        for item in placed:
                            if abs(item["z"] + item["height"] - z) <= 1e-9:
                                overlap_x = max(0.0, min(x + length, item["x"] + item["length"]) - max(x, item["x"]))
                                overlap_y = max(0.0, min(y + width, item["y"] + item["width"]) - max(y, item["y"]))
                                support += overlap_x * overlap_y
                        if support + 1e-9 < length * width:
                            reason = "support_constraint_failed"
                            continue
                    selected = {
                        "cargo_id": cargo["cargo_id"],
                        "cargo_type_id": cargo["cargo_type_id"],
                        "discharge_port": cargo["discharge_port"],
                        "loaded": True,
                        "x": x,
                        "y": y,
                        "z": z,
                        "length": int(length),
                        "width": int(width),
                        "height": int(height),
                        "weight": float(cargo["weight"]),
                        "orientation": orientation,
                        "volume": int(length * width * height),
                        "failure_reason": "",
                    }
                    break
                if selected is not None:
                    break
            if selected is None:
                rows.append(self._unloaded_row(cargo, reason))
                continue
            rows.append(selected)
            placed.append(selected)
            total_weight += selected["weight"]
            points.discard((selected["x"], selected["y"], selected["z"]))
            points.add((selected["x"] + selected["length"], selected["y"], selected["z"]))
            points.add((selected["x"], selected["y"] + selected["width"], selected["z"]))
            points.add((selected["x"], selected["y"], selected["z"] + selected["height"]))
            points = {
                point
                for point in points
                if point[0] < hold_length
                and point[1] < hold_width
                and point[2] < hold_height
                and not any(
                    item["x"] <= point[0] < item["x"] + item["length"]
                    and item["y"] <= point[1] < item["y"] + item["width"]
                    and item["z"] <= point[2] < item["z"] + item["height"]
                    for item in placed
                )
            }
        return pd.DataFrame(rows, columns=LAYOUT_COLUMNS)

    @staticmethod
    def _unloaded_row(cargo: dict, reason: str) -> dict:
        return {
            "cargo_id": cargo["cargo_id"],
            "cargo_type_id": cargo["cargo_type_id"],
            "discharge_port": cargo["discharge_port"],
            "loaded": False,
            "x": None,
            "y": None,
            "z": None,
            "length": cargo["length"],
            "width": cargo["width"],
            "height": cargo["height"],
            "weight": float(cargo["weight"]),
            "orientation": None,
            "volume": cargo["volume"],
            "failure_reason": reason,
        }

    def _initial_population(self) -> list[list[str]]:
        population: list[list[str]] = []
        by_late_port = self.cargo_items.sort_values(["discharge_port", "volume"], ascending=[False, False])["cargo_id"].astype(str).tolist()
        by_volume = self.cargo_items.sort_values(["volume", "discharge_port"], ascending=[False, False])["cargo_id"].astype(str).tolist()
        by_weight = self.cargo_items.sort_values(["weight", "volume"], ascending=[False, False])["cargo_id"].astype(str).tolist()
        for chromosome in (by_late_port, by_volume, by_weight):
            if chromosome not in population:
                population.append(chromosome)
        while len(population) < self.config.population_size:
            chromosome = list(self.gene_ids)
            self.rng.shuffle(chromosome)
            population.append(chromosome)
        return population[: self.config.population_size]

    def _roulette_select(self, evaluated: list[dict]) -> list[str]:
        fitnesses = [item["metrics"]["fitness"] for item in evaluated]
        minimum = min(fitnesses)
        shifted = [value - minimum + 1e-6 for value in fitnesses]
        total = sum(shifted)
        pick = self.rng.random() * total
        cumulative = 0.0
        for item, value in zip(evaluated, shifted):
            cumulative += value
            if cumulative >= pick:
                return list(item["chromosome"])
        return list(evaluated[-1]["chromosome"])

    def _loaded_unloaded_mutation(self, chromosome: list[str]) -> list[str]:
        base = list(chromosome)
        before = self.evaluate(base)
        layout = before["layout"]
        unloaded = layout[~layout["loaded"].astype(bool)]
        if unloaded.empty:
            return self._swap_mutation(base)

        first_unloaded_id = str(unloaded.iloc[0]["cargo_id"])
        split_index = base.index(first_unloaded_id)
        if split_index <= 0 or split_index >= len(base) - 1:
            return self._swap_mutation(base)

        candidate = list(base)
        loaded_index = self.rng.randrange(0, split_index)
        unloaded_index = self.rng.randrange(split_index, len(base))
        candidate[loaded_index], candidate[unloaded_index] = candidate[unloaded_index], candidate[loaded_index]
        return candidate if self.rng.random() < 0.85 else base

    def _swap_mutation(self, chromosome: list[str]) -> list[str]:
        candidate = list(chromosome)
        if len(candidate) < 2:
            return candidate
        first, second = self.rng.sample(range(len(candidate)), 2)
        candidate[first], candidate[second] = candidate[second], candidate[first]
        return candidate
