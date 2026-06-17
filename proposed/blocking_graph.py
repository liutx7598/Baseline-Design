from __future__ import annotations

from shb.evaluator import compute_blocking_graph


def build_blocking_graph(layout: list[dict], hold_config: dict) -> dict:
    return compute_blocking_graph(layout, hold_config)

