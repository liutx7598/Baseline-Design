from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from shb.datasets import ensure_dataset
from shb.evaluator import evaluate_layout
from shb.io_utils import load_instance, read_csv_dicts


class ConstraintValidatorAcceptanceTest(unittest.TestCase):
    def _metrics(self, name: str) -> dict:
        root = Path(self.tmp.name)
        path = ensure_dataset(root, f"micro_cases/{name}")
        instance = load_instance(path)
        layout = read_csv_dicts(path / "layout.csv")
        return evaluate_layout(layout, instance["cargo_items"], instance["hold_config"], instance["zone_capacity"], "micro", name, 0, 0.0, 1, 0.0)["metrics"]

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_port_order_and_access_contribute_to_hard_violations(self) -> None:
        port_order = self._metrics("port_order_violation")
        hatch_access = self._metrics("hatch_access_violation")
        self.assertGreater(port_order["total_reloading_operations"], 0)
        self.assertGreater(port_order["hard_violation_count"], 0)
        self.assertGreater(hatch_access["total_reloading_operations"], 0)
        self.assertGreater(hatch_access["hard_violation_count"], 0)


if __name__ == "__main__":
    unittest.main()
