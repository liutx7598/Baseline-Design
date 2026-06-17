from __future__ import annotations

from shb.decoder import sequence_by_rule


def repair_sequence_for_port_and_heavy_cargo(instance: dict) -> list[str]:
    return sequence_by_rule(instance["cargo_items"], "industrial")

