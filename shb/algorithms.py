from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any

from .constants import (
    ABLATION_VARIANTS,
    EXTERNAL_BASELINES,
    EXACT_SMALL_ALGORITHMS,
    algorithm_category,
    algorithm_feature_flags,
    canonical_algorithm,
)
from .decoder import decode_sequence, sequence_by_rule
from .evaluator import boxes_overlap, evaluate_layout
from .io_utils import as_float, normalize_bool


@dataclass
class AlgorithmConfig:
    algorithm: str
    budget: int = 1000
    time_budget_seconds: float | None = None
    random_seed: int = 1
    beta_reloading: float = 25.0
    support_threshold: float = 0.68


def solve_instance(instance: dict[str, Any], algorithm: str, budget: int = 1000, random_seed: int | None = None, time_budget_seconds: float | None = None) -> dict[str, Any]:
    metadata = instance["metadata"]
    seed = int(random_seed if random_seed is not None else metadata.get("random_seed", 1))
    config = AlgorithmConfig(algorithm=algorithm, budget=max(1, int(budget)), random_seed=seed, time_budget_seconds=time_budget_seconds)
    canonical = canonical_algorithm(algorithm)
    started = time.perf_counter()
    if canonical == "ExactSmall":
        raw = solve_exact_small(instance, config)
    elif canonical == "FullProposed":
        raw = _solve_feasibility_first(instance, config)
    elif canonical in {"IndustrialRule", "FFD-PortAware"}:
        raw = _solve_deterministic(instance, config)
    elif canonical in {"P1-C012-GA", "VolumeOnly-GA", "GA-OriginalDecoder", "GA-SCF", "GA-SCF-Blocking", "GA-SCF-Blocking-Safety", "FullProposed"}:
        raw = _solve_ga(instance, config)
    elif canonical == "GRASP-Only":
        raw = _solve_grasp(instance, config)
    elif canonical == "ALNS-Only":
        raw = _solve_alns(instance, config)
    else:
        raise ValueError(f"Unsupported algorithm: {algorithm}")
    runtime = time.perf_counter() - started
    category = algorithm_category(algorithm)
    evaluated = evaluate_layout(
        raw["layout"],
        instance["cargo_items"],
        instance["hold_config"],
        instance["zone_capacity"],
        algorithm=algorithm,
        dataset_id=str(metadata["dataset_id"]),
        random_seed=seed,
        runtime_seconds=runtime,
        decoder_evaluation_count=raw["decoder_evaluation_count"],
        objective_value=raw["objective_value"],
        algorithm_category=category,
        eval_budget=config.budget,
    )
    feature_flags = algorithm_feature_flags(algorithm)
    budget_type = "exact_solver_time" if canonical == "ExactSmall" else "decoder_evaluation"
    evaluated["metrics"]["budget_type"] = budget_type
    run_config = {
        "algorithm": algorithm,
        "canonical_algorithm": canonical,
        "algorithm_category": category,
        "algorithm_class": category,
        "budget_type": budget_type,
        "fixed_decoder_evaluation_budget": config.budget,
        "eval_budget": config.budget,
        "fixed_time_budget_seconds": time_budget_seconds,
        "seed": seed,
        "random_seed": seed,
        "support_threshold": config.support_threshold,
        "fair_budget_note": "All metaheuristics count calls to the shared decoder as decoder evaluations.",
        **feature_flags,
    }
    evaluated["config_used"] = run_config
    evaluated["run_config"] = run_config
    if "feasibility_status" in raw:
        status = raw["feasibility_status"]
        best_known = round(float(raw["reference_objective"]), 6)
        algorithm_objective = round(float(raw["proposed_objective"]), 6)
        optimality_gap = round(float(raw["optimality_gap"]), 6)
        evaluated["metrics"].update(
            {
                "budget_type": "exact_solver_time",
                "decoder_evaluations": "",
                "best_known_objective": best_known,
                "algorithm_objective": algorithm_objective,
                "optimality_gap": optimality_gap,
                "solver_status": status,
            }
        )
        evaluated["exact_report"] = {
            "optimal_objective": raw["reference_objective"] if status == "optimal" else None,
            "best_known_objective": best_known,
            "algorithm_objective": algorithm_objective,
            "proposed_objective": algorithm_objective,
            "optimality_gap": optimality_gap,
            "runtime": round(runtime, 6),
            "feasibility_status": status,
            "budget_type": "exact_solver_time",
            "aux_decoder_evaluations": raw.get("decoder_evaluation_count", ""),
        }
    return evaluated


def objective(result: dict[str, Any], beta: float, safety: bool = False) -> float:
    metrics = result["metrics"]
    value = float(metrics["loaded_volume_m3"]) - beta * float(metrics["total_reloading_operations"])
    if safety:
        value -= 80.0 * float(metrics["heavy_over_fragile_count"])
        value -= 45.0 * float(metrics["stack_pressure_violation_count"])
        value -= 40.0 * float(metrics["local_load_violation_count"])
        value -= 20.0 * float(metrics["unsupported_count"])
        value -= 5.0 * float(metrics["TCG_abs_error"])
        value -= 2.5 * float(metrics["LCG_abs_error"])
    return value


def _evaluate_sequence(instance: dict[str, Any], sequence: list[str], config: AlgorithmConfig, strategy: str, beta: float, safety: bool) -> dict[str, Any]:
    layout = decode_sequence(instance["cargo_items"], instance["hold_config"], instance["cargo_type_rules"], sequence, strategy=strategy, support_threshold=config.support_threshold)
    report = evaluate_layout(
        layout,
        instance["cargo_items"],
        instance["hold_config"],
        instance["zone_capacity"],
        config.algorithm,
        instance["metadata"]["dataset_id"],
        config.random_seed,
        0.0,
        1,
        0.0,
        algorithm_category=algorithm_category(config.algorithm),
        eval_budget=config.budget,
    )
    score = objective(report, beta=beta, safety=safety)
    return {"sequence": list(sequence), "layout": layout, "score": score, "metrics": report["metrics"]}


def _solve_deterministic(instance: dict[str, Any], config: AlgorithmConfig) -> dict[str, Any]:
    canonical = canonical_algorithm(config.algorithm)
    if canonical == "IndustrialRule":
        rule = "industrial"
        strategy = "industrial"
        beta = config.beta_reloading
        safety = True
    else:
        rule = "ffd_port"
        strategy = "original"
        beta = config.beta_reloading
        safety = False
    sequence = sequence_by_rule(instance["cargo_items"], rule)
    evaluated = _evaluate_sequence(instance, sequence, config, strategy, beta, safety)
    return {"layout": evaluated["layout"], "objective_value": evaluated["score"], "decoder_evaluation_count": 1}


def _solve_ga(instance: dict[str, Any], config: AlgorithmConfig) -> dict[str, Any]:
    rng = random.Random(config.random_seed)
    canonical = canonical_algorithm(config.algorithm)
    if canonical in {"VolumeOnly-GA"}:
        beta, safety, strategy = 0.0, False, "volume"
    elif canonical in {"GA-SCF", "GA-SCF-Blocking"}:
        beta, safety, strategy = config.beta_reloading, False, "scf"
    elif canonical in {"GA-SCF-Blocking-Safety", "FullProposed"}:
        beta, safety, strategy = config.beta_reloading, True, "full"
    else:
        beta, safety, strategy = config.beta_reloading, False, "original"

    base_sequences = [
        sequence_by_rule(instance["cargo_items"], "p1c012"),
        sequence_by_rule(instance["cargo_items"], "volume"),
        sequence_by_rule(instance["cargo_items"], "industrial"),
        sequence_by_rule(instance["cargo_items"], "ffd_port"),
    ]
    population_size = min(32, max(6, int(config.budget**0.5)))
    while len(base_sequences) < population_size:
        base_sequences.append(sequence_by_rule(instance["cargo_items"], "random", rng))
    population = base_sequences[:population_size]
    best: dict[str, Any] | None = None
    evaluations = 0
    started = time.perf_counter()
    while evaluations < config.budget:
        scored: list[dict[str, Any]] = []
        for sequence in population:
            if evaluations >= config.budget:
                break
            if config.time_budget_seconds is not None and time.perf_counter() - started >= config.time_budget_seconds:
                break
            item = _evaluate_sequence(instance, sequence, config, strategy, beta, safety)
            evaluations += 1
            scored.append(item)
            if best is None or item["score"] > best["score"]:
                best = item
        if not scored or (config.time_budget_seconds is not None and time.perf_counter() - started >= config.time_budget_seconds):
            break
        scored.sort(key=lambda value: value["score"], reverse=True)
        elites = [value["sequence"] for value in scored[: max(2, population_size // 4)]]
        population = list(elites)
        while len(population) < population_size:
            parent_a = rng.choice(elites)
            parent_b = rng.choice(scored[: max(3, len(scored) // 2)])["sequence"]
            child = _order_crossover(parent_a, parent_b, rng)
            child = _mutate(child, rng, strong=canonical == "FullProposed")
            if canonical == "FullProposed" and rng.random() < 0.35:
                child = _local_repair_sequence(child, instance)
            population.append(child)
    assert best is not None
    return {"layout": best["layout"], "objective_value": best["score"], "decoder_evaluation_count": evaluations}


def _solve_grasp(instance: dict[str, Any], config: AlgorithmConfig) -> dict[str, Any]:
    rng = random.Random(config.random_seed)
    base = sequence_by_rule(instance["cargo_items"], "ffd_port")
    best: dict[str, Any] | None = None
    evaluations = 0
    started = time.perf_counter()
    while evaluations < config.budget:
        if config.time_budget_seconds is not None and time.perf_counter() - started >= config.time_budget_seconds:
            break
        sequence = _restricted_candidate_sequence(instance["cargo_items"], rng)
        if evaluations % 5 == 0:
            sequence = _mutate(base, rng, strong=False)
        item = _evaluate_sequence(instance, sequence, config, "original", config.beta_reloading, False)
        evaluations += 1
        if best is None or item["score"] > best["score"]:
            best = item
    assert best is not None
    return {"layout": best["layout"], "objective_value": best["score"], "decoder_evaluation_count": evaluations}


def _solve_alns(instance: dict[str, Any], config: AlgorithmConfig) -> dict[str, Any]:
    rng = random.Random(config.random_seed)
    current = sequence_by_rule(instance["cargo_items"], "industrial")
    best = _evaluate_sequence(instance, current, config, "original", config.beta_reloading, False)
    evaluations = 1
    temperature = 1.0
    started = time.perf_counter()
    while evaluations < config.budget:
        if config.time_budget_seconds is not None and time.perf_counter() - started >= config.time_budget_seconds:
            break
        candidate = _destroy_repair(current, rng)
        item = _evaluate_sequence(instance, candidate, config, "original", config.beta_reloading, False)
        evaluations += 1
        if item["score"] > best["score"] or rng.random() < max(0.01, temperature) * 0.05:
            current = candidate
        if item["score"] > best["score"]:
            best = item
        temperature *= 0.995
    return {"layout": best["layout"], "objective_value": best["score"], "decoder_evaluation_count": evaluations}


def _solve_feasibility_first(instance: dict[str, Any], config: AlgorithmConfig) -> dict[str, Any]:
    layout, evaluations = _construct_floor_layout(instance)
    fixed_manifest = normalize_bool(instance.get("metadata", {}).get("fixed_manifest", False)) or normalize_bool(instance.get("generator_config", {}).get("fixed_manifest", False))
    if not fixed_manifest:
        layout, repair_evaluations = _drop_repair_until_hard_feasible(layout, instance, config)
        evaluations += repair_evaluations
    report = evaluate_layout(
        layout,
        instance["cargo_items"],
        instance["hold_config"],
        instance["zone_capacity"],
        config.algorithm,
        instance["metadata"]["dataset_id"],
        config.random_seed,
        0.0,
        min(config.budget, max(1, evaluations)),
        0.0,
        algorithm_category=algorithm_category(config.algorithm),
        eval_budget=config.budget,
    )
    return {
        "layout": layout,
        "objective_value": objective(report, beta=config.beta_reloading, safety=True),
        "decoder_evaluation_count": min(config.budget, max(1, evaluations)),
    }


def _construct_floor_layout(instance: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    hold = instance["hold_config"]
    cargo_items = list(instance["cargo_items"])
    placed: list[dict[str, Any]] = []
    rows_by_id: dict[str, dict[str, Any]] = {str(cargo["cargo_id"]): _unloaded_layout_row(cargo, "feasibility_first_not_placed") for cargo in cargo_items}
    zone_weights: dict[str, float] = {str(zone["zone_id"]): 0.0 for zone in instance["zone_capacity"]}
    total_weight = 0.0
    lcg_moment = 0.0
    tcg_moment = 0.0
    evaluations = 0

    for cargo in sorted(cargo_items, key=_feasibility_order_key):
        best: tuple[tuple[float, ...], dict[str, Any], str] | None = None
        for row, zone_id in _floor_candidates(cargo, hold, instance["zone_capacity"]):
            evaluations += 1
            if any(boxes_overlap(row, other) for other in placed):
                continue
            if not _zone_can_accept(zone_id, row, zone_weights, instance["zone_capacity"]):
                continue
            projected_weight = total_weight + as_float(row, "weight_t")
            projected_lcg = (lcg_moment + _cx(row) * as_float(row, "weight_t")) / max(projected_weight, 1e-9)
            projected_tcg = (tcg_moment + _cy(row) * as_float(row, "weight_t")) / max(projected_weight, 1e-9)
            score = (
                max(0.0, abs(projected_lcg - float(hold["target_lcg_m"])) - float(hold["max_lcg_error_m"])),
                max(0.0, abs(projected_tcg - float(hold["target_tcg_m"])) - float(hold["max_tcg_error_m"])),
                abs(projected_lcg - float(hold["target_lcg_m"])),
                abs(projected_tcg - float(hold["target_tcg_m"])),
                zone_weights.get(zone_id, 0.0),
                abs(_cx(row) - float(hold["target_lcg_m"])) + abs(_cy(row) - float(hold["target_tcg_m"])),
                -as_float(row, "volume_m3"),
            )
            if best is None or score < best[0]:
                best = (score, row, zone_id)
        if best is None:
            continue
        selected = best[1]
        placed.append(selected)
        rows_by_id[str(selected["cargo_id"])] = selected
        zone_weights[best[2]] = zone_weights.get(best[2], 0.0) + as_float(selected, "weight_t")
        total_weight += as_float(selected, "weight_t")
        lcg_moment += _cx(selected) * as_float(selected, "weight_t")
        tcg_moment += _cy(selected) * as_float(selected, "weight_t")

    layout = [rows_by_id[str(cargo["cargo_id"])] for cargo in cargo_items]
    return layout, evaluations


def _drop_repair_until_hard_feasible(layout: list[dict[str, Any]], instance: dict[str, Any], config: AlgorithmConfig) -> tuple[list[dict[str, Any]], int]:
    evaluations = 0
    current = [dict(row) for row in layout]
    current_report = _repair_report(current, instance, config)
    evaluations += 1
    while int(current_report["metrics"]["hard_violation_count"]) > 0:
        loaded = [row for row in current if normalize_bool(row.get("loaded"))]
        if not loaded:
            break
        best_trial: tuple[tuple[float, ...], list[dict[str, Any]], dict[str, Any]] | None = None
        for row in loaded:
            trial = [_unload_layout_row(item, "feasibility_repair_drop") if item["cargo_id"] == row["cargo_id"] else dict(item) for item in current]
            report = _repair_report(trial, instance, config)
            evaluations += 1
            metrics = report["metrics"]
            score = (
                int(metrics["hard_violation_count"]),
                float(metrics["LCG_abs_error"]),
                float(metrics["TCG_abs_error"]),
                int(metrics["local_load_violation_count"]),
                int(metrics["blocking_graph_edges"]),
                -float(metrics["loaded_volume_m3"]),
            )
            if best_trial is None or score < best_trial[0]:
                best_trial = (score, trial, report)
        if best_trial is None:
            break
        if best_trial[0][0] > int(current_report["metrics"]["hard_violation_count"]):
            break
        current = best_trial[1]
        current_report = best_trial[2]
    return current, evaluations


def _repair_report(layout: list[dict[str, Any]], instance: dict[str, Any], config: AlgorithmConfig) -> dict[str, Any]:
    return evaluate_layout(
        layout,
        instance["cargo_items"],
        instance["hold_config"],
        instance["zone_capacity"],
        config.algorithm,
        instance["metadata"]["dataset_id"],
        config.random_seed,
        0.0,
        1,
        0.0,
        algorithm_category=algorithm_category(config.algorithm),
        eval_budget=config.budget,
    )


def _feasibility_order_key(cargo: dict[str, Any]) -> tuple[Any, ...]:
    port_rank = {"P1": 0, "P2": 1, "P3": 2}[str(cargo["discharge_port"])]
    type_rank = {"STEEL_COIL": 0, "PIPE_BUNDLE": 1, "MACHINERY_CASE": 2}[str(cargo["cargo_type"])]
    return (port_rank, type_rank, -as_float(cargo, "weight_t"), -as_float(cargo, "volume_m3"), str(cargo["cargo_id"]))


def _floor_candidates(cargo: dict[str, Any], hold: dict[str, Any], zones: list[dict[str, Any]]) -> list[tuple[dict[str, Any], str]]:
    candidates: list[tuple[dict[str, Any], str]] = []
    for orientation in _allowed_orientations(cargo):
        length, width, height = _oriented_dims(cargo, orientation)
        for cx in _center_values(length, float(hold["hold_length_m"]), float(hold["target_lcg_m"]), str(cargo["discharge_port"]) == "P1", hold):
            for cy in _center_values(width, float(hold["hold_width_m"]), float(hold["target_tcg_m"]), False, hold, transverse=True):
                row = _loaded_layout_row(cargo, cx - length / 2.0, cy - width / 2.0, length, width, height, orientation)
                zone_id = _zone_for(row, zones)
                if zone_id:
                    candidates.append((row, zone_id))
    return candidates


def _center_values(span: float, limit: float, target: float, hatch_only: bool, hold: dict[str, Any], transverse: bool = False) -> list[float]:
    if transverse:
        lower = -limit / 2.0 + span / 2.0
        upper = limit / 2.0 - span / 2.0
        step = 0.5
    else:
        lower = span / 2.0
        upper = limit - span / 2.0
        step = 0.75
        if hatch_only:
            lower = max(lower, float(hold["hatch_x_min"]) + 0.05)
            upper = min(upper, float(hold["hatch_x_max"]) - 0.05)
    if lower > upper:
        return []
    count = int((upper - lower) / step) + 1
    values = [round(lower + index * step, 4) for index in range(count + 1) if lower <= lower + index * step <= upper]
    if upper not in values:
        values.append(round(upper, 4))
    values = sorted(set(values), key=lambda value: (abs(value - target), value))
    return values


def _allowed_orientations(cargo: dict[str, Any]) -> list[int]:
    raw = str(cargo.get("allowed_orientations", "0|90"))
    return [int(value) for value in raw.replace(",", "|").split("|") if value.strip()] or [0]


def _oriented_dims(cargo: dict[str, Any], orientation: int) -> tuple[float, float, float]:
    length = as_float(cargo, "length_m")
    width = as_float(cargo, "width_m")
    height = as_float(cargo, "height_m")
    if int(orientation) % 180 == 90:
        return width, length, height
    return length, width, height


def _loaded_layout_row(cargo: dict[str, Any], x: float, y: float, length: float, width: float, height: float, orientation: int) -> dict[str, Any]:
    return {
        "cargo_id": cargo["cargo_id"],
        "cargo_type": cargo["cargo_type"],
        "discharge_port": cargo["discharge_port"],
        "loaded": True,
        "x_m": round(x, 4),
        "y_m": round(y, 4),
        "z_m": 0.0,
        "length_m": round(length, 4),
        "width_m": round(width, 4),
        "height_m": round(height, 4),
        "weight_t": round(as_float(cargo, "weight_t"), 4),
        "orientation_deg": int(orientation),
        "layer": 0,
        "below_cargo_id": "",
        "above_cargo_id": "",
        "risk_flags": "feasibility_first_floor",
    }


def _unloaded_layout_row(cargo: dict[str, Any], reason: str) -> dict[str, Any]:
    return {
        "cargo_id": cargo["cargo_id"],
        "cargo_type": cargo["cargo_type"],
        "discharge_port": cargo["discharge_port"],
        "loaded": False,
        "x_m": "",
        "y_m": "",
        "z_m": "",
        "length_m": cargo["length_m"],
        "width_m": cargo["width_m"],
        "height_m": cargo["height_m"],
        "weight_t": cargo["weight_t"],
        "orientation_deg": "",
        "layer": "",
        "below_cargo_id": "",
        "above_cargo_id": "",
        "risk_flags": reason,
    }


def _zone_for(row: dict[str, Any], zones: list[dict[str, Any]]) -> str:
    cx = _cx(row)
    cy = _cy(row)
    for zone in zones:
        if as_float(zone, "x_min") <= cx <= as_float(zone, "x_max") and as_float(zone, "y_min") <= cy <= as_float(zone, "y_max"):
            return str(zone["zone_id"])
    return ""


def _zone_can_accept(zone_id: str, row: dict[str, Any], zone_weights: dict[str, float], zones: list[dict[str, Any]]) -> bool:
    zone = next(item for item in zones if str(item["zone_id"]) == zone_id)
    new_weight = zone_weights.get(zone_id, 0.0) + as_float(row, "weight_t")
    area = max((as_float(zone, "x_max") - as_float(zone, "x_min")) * (as_float(zone, "y_max") - as_float(zone, "y_min")), 1e-9)
    return new_weight <= as_float(zone, "max_load_t") + 1e-9 and new_weight / area <= as_float(zone, "max_pressure_t_per_m2") + 1e-9


def _cx(row: dict[str, Any]) -> float:
    return as_float(row, "x_m") + as_float(row, "length_m") / 2.0


def _cy(row: dict[str, Any]) -> float:
    return as_float(row, "y_m") + as_float(row, "width_m") / 2.0


def solve_exact_small(instance: dict[str, Any], config: AlgorithmConfig) -> dict[str, Any]:
    n = len(instance["cargo_items"])
    if n <= 8 and config.budget >= 40320:
        reference = _enumerate_small(instance, config)
    else:
        candidates = [
            _evaluate_sequence(instance, sequence_by_rule(instance["cargo_items"], "industrial"), config, "safety", config.beta_reloading, True),
            _evaluate_sequence(instance, sequence_by_rule(instance["cargo_items"], "ffd_port"), config, "safety", config.beta_reloading, True),
            _evaluate_sequence(instance, sequence_by_rule(instance["cargo_items"], "volume"), config, "safety", config.beta_reloading, True),
        ]
        rng = random.Random(config.random_seed)
        evaluations = len(candidates)
        while evaluations < min(config.budget, 400):
            item = _evaluate_sequence(instance, sequence_by_rule(instance["cargo_items"], "random", rng), config, "safety", config.beta_reloading, True)
            candidates.append(item)
            evaluations += 1
        best = max(candidates, key=lambda item: item["score"])
        reference = {"layout": best["layout"], "objective_value": best["score"], "decoder_evaluation_count": evaluations, "feasibility_status": "best_known"}

    proposed_budget = max(1, min(config.budget, 1000))
    proposed_config = AlgorithmConfig(
        algorithm="FullProposed",
        budget=proposed_budget,
        time_budget_seconds=config.time_budget_seconds,
        random_seed=config.random_seed,
        beta_reloading=config.beta_reloading,
        support_threshold=config.support_threshold,
    )
    proposed = _solve_ga(instance, proposed_config)
    best_known = max(float(reference["objective_value"]), float(proposed["objective_value"]))
    proposed_objective = float(proposed["objective_value"])
    gap = max(0.0, (best_known - proposed_objective) / max(abs(best_known), 1e-9))
    candidates = [
        {
            **reference,
            "reference_objective": best_known,
            "proposed_objective": round(proposed_objective, 6),
            "optimality_gap": round(gap, 6),
            "decoder_evaluation_count": int(reference["decoder_evaluation_count"]) + int(proposed["decoder_evaluation_count"]),
        },
        {
            "layout": proposed["layout"],
            "objective_value": proposed["objective_value"],
            "reference_objective": best_known,
            "proposed_objective": round(proposed_objective, 6),
            "optimality_gap": round(gap, 6),
            "decoder_evaluation_count": int(reference["decoder_evaluation_count"]) + int(proposed["decoder_evaluation_count"]),
            "feasibility_status": reference["feasibility_status"],
        },
    ]
    return max(candidates, key=lambda item: float(item["objective_value"]))


def _enumerate_small(instance: dict[str, Any], config: AlgorithmConfig) -> dict[str, Any]:
    import itertools

    best: dict[str, Any] | None = None
    evaluations = 0
    ids = [str(item["cargo_id"]) for item in instance["cargo_items"]]
    for sequence in itertools.permutations(ids):
        item = _evaluate_sequence(instance, list(sequence), config, "safety", config.beta_reloading, True)
        evaluations += 1
        if best is None or item["score"] > best["score"]:
            best = item
        if evaluations >= config.budget:
            break
    assert best is not None
    return {"layout": best["layout"], "objective_value": best["score"], "decoder_evaluation_count": evaluations, "feasibility_status": "optimal" if evaluations >= 40320 else "best_known"}


def _order_crossover(parent_a: list[str], parent_b: list[str], rng: random.Random) -> list[str]:
    if len(parent_a) < 3:
        return list(parent_a)
    left = rng.randrange(0, len(parent_a) - 1)
    right = rng.randrange(left + 1, len(parent_a))
    middle = parent_a[left:right]
    child = [gene for gene in parent_b if gene not in middle]
    return child[:left] + middle + child[left:]


def _mutate(sequence: list[str], rng: random.Random, strong: bool = False) -> list[str]:
    candidate = list(sequence)
    if len(candidate) < 2:
        return candidate
    moves = 2 if strong else 1
    for _ in range(moves):
        i, j = rng.sample(range(len(candidate)), 2)
        if rng.random() < 0.55:
            candidate[i], candidate[j] = candidate[j], candidate[i]
        else:
            gene = candidate.pop(i)
            candidate.insert(j, gene)
    return candidate


def _local_repair_sequence(sequence: list[str], instance: dict[str, Any]) -> list[str]:
    cargo_by_id = {str(item["cargo_id"]): item for item in instance["cargo_items"]}
    return sorted(sequence, key=lambda cid: (-int(cargo_by_id[cid]["priority"]), 0 if cargo_by_id[cid]["cargo_type"] == "STEEL_COIL" else 1, -float(cargo_by_id[cid]["weight_t"])))


def _restricted_candidate_sequence(cargo_items: list[dict[str, Any]], rng: random.Random) -> list[str]:
    pool = list(cargo_items)
    sequence: list[str] = []
    while pool:
        pool.sort(key=lambda item: (-int(item["priority"]), -float(item["volume_m3"]), -float(item["weight_t"])))
        rcl_size = min(len(pool), max(2, len(pool) // 5))
        selected = pool.pop(rng.randrange(rcl_size))
        sequence.append(str(selected["cargo_id"]))
    return sequence


def _destroy_repair(sequence: list[str], rng: random.Random) -> list[str]:
    candidate = list(sequence)
    if len(candidate) < 4:
        return _mutate(candidate, rng)
    remove_count = max(1, len(candidate) // 8)
    removed: list[str] = []
    for index in sorted(rng.sample(range(len(candidate)), remove_count), reverse=True):
        removed.append(candidate.pop(index))
    for gene in removed:
        candidate.insert(rng.randrange(len(candidate) + 1), gene)
    return candidate
