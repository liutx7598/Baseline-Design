from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from shb.constants import CARGO_TYPES, PORTS
from shb.datasets import (
    CARGO_MIXES,
    PORT_MIXES,
    PRESSURE_RANGES,
    STRESS_SEEDS,
    STRESS_SIZES,
    STRESS_SPECS,
    iter_full_main_requests,
    iter_full_stress_requests,
    ensure_dataset,
    split_for_main_seed,
)
from shb.io_utils import load_instance


class DatasetGenerationTest(unittest.TestCase):
    def test_required_families_generate_with_schema(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            requests = [
                "A_P1C012_3P_Time",
                "A_P1C012_3P_Balanced",
                "B_SHB_3Cargo_Main/N030_normal_seed01",
                "C_Stress_PortConflict/N060_seed01",
                "D_ExactSmall_N008",
                "micro_cases/feasible_port_stack",
            ]
            for request in requests:
                path = ensure_dataset(root, request)
                instance = load_instance(path)
                metadata = instance["metadata"]
                self.assertEqual(int(metadata["cargo_count"]), len(instance["cargo_items"]))
                self.assertTrue((path / "metadata.json").exists())
                self.assertTrue((path / "generator_config.json").exists())
                for cargo in instance["cargo_items"]:
                    self.assertIn(cargo["discharge_port"], PORTS)
                    self.assertIn(cargo["cargo_type"], CARGO_TYPES)

    def test_volume_pressure_for_main_normal_is_in_range(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = ensure_dataset(Path(tmp), "B_SHB_3Cargo_Main/N030_normal_seed03")
            metadata = load_instance(path)["metadata"]
            lower, upper = PRESSURE_RANGES["normal"]
            self.assertGreaterEqual(float(metadata["volume_pressure"]), lower - 0.02)
            self.assertLessEqual(float(metadata["volume_pressure"]), upper + 0.02)

    def test_full_grid_request_counts_and_split_policy(self) -> None:
        expected_main = 5 * len(PRESSURE_RANGES) * len(CARGO_MIXES) * len(PORT_MIXES) * 20
        expected_stress = len(STRESS_SPECS) * len(STRESS_SIZES) * len(STRESS_SEEDS)
        self.assertEqual(len(iter_full_main_requests()), expected_main)
        self.assertEqual(len(iter_full_stress_requests()), expected_stress)
        self.assertEqual(split_for_main_seed(1), "development")
        self.assertEqual(split_for_main_seed(5), "validation")
        self.assertEqual(split_for_main_seed(20), "test")

    def test_generated_main_instances_land_in_expected_splits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertIn("development", str(ensure_dataset(root, "B_SHB_3Cargo_Main/N030_normal_seed01")))
            self.assertIn("validation", str(ensure_dataset(root, "B_SHB_3Cargo_Main/N030_normal_seed05")))
            self.assertIn("test", str(ensure_dataset(root, "B_SHB_3Cargo_Main/N030_normal_seed09")))


if __name__ == "__main__":
    unittest.main()
