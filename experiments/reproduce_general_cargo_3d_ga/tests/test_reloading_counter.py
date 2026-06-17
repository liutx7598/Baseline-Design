import unittest

import pandas as pd

from experiments.reproduce_general_cargo_3d_ga.src.reloading_counter import count_reloading_operations


def box(cargo_id, port, z):
    return {
        "cargo_id": cargo_id,
        "cargo_type_id": 1,
        "discharge_port": port,
        "loaded": True,
        "x": 0,
        "y": 0,
        "z": z,
        "length": 10,
        "width": 10,
        "height": 10,
        "weight": 1,
        "orientation": 0,
        "volume": 1000,
        "failure_reason": "",
    }


class ReloadingCounterTest(unittest.TestCase):
    def test_recursive_three_layer_overstow_counts_two_reloads_for_port1(self):
        layout = pd.DataFrame([box("bottom", "Port1", 0), box("middle", "Port2", 10), box("top", "Port3", 20)])
        result = count_reloading_operations(layout, ["Port1", "Port2", "Port3"])

        self.assertEqual(result["per_port"][0]["reloading_quantity"], 2)
        self.assertEqual(result["total_reloading"], 3)

    def test_top_early_port_does_not_need_reload(self):
        layout = pd.DataFrame([box("bottom", "Port3", 0), box("middle", "Port2", 10), box("top", "Port1", 20)])
        result = count_reloading_operations(layout, ["Port1", "Port2", "Port3"])

        self.assertEqual(result["per_port"][0]["reloading_quantity"], 0)

    def test_same_port_overstow_is_not_counted_as_reloading(self):
        layout = pd.DataFrame([box("bottom", "Port1", 0), box("top", "Port1", 10)])
        result = count_reloading_operations(layout, ["Port1"])

        self.assertEqual(result["total_reloading"], 0)


if __name__ == "__main__":
    unittest.main()
