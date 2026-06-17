import unittest

import pandas as pd

from experiments.reproduce_general_cargo_3d_ga.src.stowage_decoder import decode_chromosome


class LoadingPointsTest(unittest.TestCase):
    def test_single_cargo_loads_into_empty_hold_and_creates_coordinates(self):
        cargo = pd.DataFrame(
            [{"cargo_id": "cargo_1", "cargo_type_id": 1, "discharge_port": "Port1", "length": 10, "width": 5, "height": 4, "weight": 2, "volume": 200}]
        )
        hold = {"length": 20, "width": 20, "height": 20, "max_load": 10}
        layout, debug = decode_chromosome(["cargo_1"], cargo, hold, return_debug=True)

        row = layout.iloc[0]
        self.assertTrue(row["loaded"])
        self.assertEqual((row["x"], row["y"], row["z"]), (0, 0, 0))
        self.assertIn((10, 0, 0), debug["loading_points_after_first"])
        self.assertIn((0, 5, 0), debug["loading_points_after_first"])
        self.assertIn((0, 0, 4), debug["loading_points_after_first"])

    def test_suspended_cargo_cannot_be_loaded(self):
        cargo = pd.DataFrame(
            [
                {"cargo_id": "base", "cargo_type_id": 1, "discharge_port": "Port1", "length": 10, "width": 10, "height": 5, "weight": 1, "volume": 500},
                {"cargo_id": "wide_top", "cargo_type_id": 2, "discharge_port": "Port2", "length": 20, "width": 20, "height": 5, "weight": 1, "volume": 2000},
            ]
        )
        hold = {"length": 25, "width": 25, "height": 20, "max_load": 10}
        layout, _ = decode_chromosome(["base", "wide_top"], cargo, hold, return_debug=True)

        top = layout[layout["cargo_id"] == "wide_top"].iloc[0]
        self.assertFalse(top["loaded"])
        self.assertIn("support", top["failure_reason"])

    def test_overweight_cargo_cannot_be_loaded(self):
        cargo = pd.DataFrame(
            [{"cargo_id": "heavy", "cargo_type_id": 1, "discharge_port": "Port1", "length": 10, "width": 5, "height": 4, "weight": 99, "volume": 200}]
        )
        hold = {"length": 20, "width": 20, "height": 20, "max_load": 10}
        layout, _ = decode_chromosome(["heavy"], cargo, hold, return_debug=True)

        row = layout.iloc[0]
        self.assertFalse(row["loaded"])
        self.assertIn("weight", row["failure_reason"])


if __name__ == "__main__":
    unittest.main()
