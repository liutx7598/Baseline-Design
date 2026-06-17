from __future__ import annotations

from shb.decoder import decode_sequence, sequence_by_rule


def solve_with_scf(instance: dict, support_threshold: float = 0.68) -> list[dict]:
    sequence = sequence_by_rule(instance["cargo_items"], "ffd_port")
    return decode_sequence(instance["cargo_items"], instance["hold_config"], instance["cargo_type_rules"], sequence, strategy="scf", support_threshold=support_threshold)

