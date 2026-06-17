from __future__ import annotations

from shb.evaluator import evaluate_layout


def evaluate_safety_proxy(layout: list[dict], instance: dict, algorithm: str = "SafetyEvaluator") -> dict:
    return evaluate_layout(layout, instance["cargo_items"], instance["hold_config"], instance["zone_capacity"], algorithm, instance["metadata"]["dataset_id"], instance["metadata"]["random_seed"], 0.0, 1, 0.0)

