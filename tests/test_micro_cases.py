from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from shb.datasets import MICRO_CASES, ensure_dataset
from shb.evaluator import evaluate_layout
from shb.io_utils import load_instance, read_csv_dicts


class MicroCasesAcceptanceTest(unittest.TestCase):
    def _evaluate(self, root: Path, name: str) -> dict:
        path = ensure_dataset(root, f"micro_cases/{name}")
        instance = load_instance(path)
        layout = read_csv_dicts(path / "layout.csv")
        return evaluate_layout(layout, instance["cargo_items"], instance["hold_config"], instance["zone_capacity"], "micro", name, 0, 0.0, 1, 0.0)

    def test_all_micro_cases_generate_reference_layouts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in MICRO_CASES:
                path = ensure_dataset(root, f"micro_cases/{name}")
                self.assertTrue((path / "layout.csv").exists(), name)
                self.assertTrue((path / "expected_metrics.json").exists(), name)

    def test_conflict_micro_cases_are_hard_infeasible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ["port_order_violation", "hatch_access_violation", "heavy_over_fragile", "floor_load_violation", "tcg_violation"]:
                result = self._evaluate(root, name)
                self.assertGreater(result["metrics"]["hard_violation_count"], 0, name)
                self.assertFalse(result["metrics"]["is_hard_feasible"], name)

    def test_feasible_port_stack_is_clean_hard_feasible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = self._evaluate(Path(tmp), "feasible_port_stack")
            self.assertEqual(result["metrics"]["total_reloading_operations"], 0)
            self.assertEqual(result["metrics"]["hard_violation_count"], 0)
            self.assertTrue(result["metrics"]["is_hard_feasible"])


if __name__ == "__main__":
    unittest.main()
