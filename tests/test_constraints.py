from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from shb.evaluator import boxes_overlap, evaluate_layout
from shb.io_utils import load_instance, read_csv_dicts
from shb.datasets import ensure_dataset


class ConstraintEvaluatorTest(unittest.TestCase):
    def _evaluate_micro(self, name: str) -> dict:
        root = Path(self.tmp.name)
        path = ensure_dataset(root, f"micro_cases/{name}")
        instance = load_instance(path)
        layout = read_csv_dicts(path / "layout.csv")
        return evaluate_layout(layout, instance["cargo_items"], instance["hold_config"], instance["zone_capacity"], "micro", name, 0, 0.0, 1, 0.0)

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_port_order_violation_is_detected(self) -> None:
        ok = self._evaluate_micro("feasible_port_stack")
        bad = self._evaluate_micro("port_order_violation")
        self.assertEqual(ok["metrics"]["total_reloading_operations"], 0)
        self.assertGreater(bad["metrics"]["total_reloading_operations"], 0)

    def test_heavy_over_fragile_is_detected(self) -> None:
        result = self._evaluate_micro("heavy_over_fragile")
        self.assertEqual(result["metrics"]["heavy_over_fragile_count"], 1)

    def test_floor_load_violation_is_detected(self) -> None:
        result = self._evaluate_micro("floor_load_violation")
        self.assertGreater(result["metrics"]["local_load_violation_count"], 0)

    def test_tcg_violation_is_detected(self) -> None:
        result = self._evaluate_micro("tcg_violation")
        self.assertGreater(result["metrics"]["TCG_abs_error"], 0.8)

    def test_overlap_utility_detects_overlap(self) -> None:
        first = {"x_m": 0, "y_m": 0, "z_m": 0, "length_m": 2, "width_m": 2, "height_m": 2}
        second = {"x_m": 1, "y_m": 1, "z_m": 1, "length_m": 2, "width_m": 2, "height_m": 2}
        self.assertTrue(boxes_overlap(first, second))


if __name__ == "__main__":
    unittest.main()

