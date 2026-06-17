import json
import unittest
from pathlib import Path

from experiments.reproduce_general_cargo_3d_ga.src.experiment_runner import run_experiment


class GeneticAlgorithmSmokeTest(unittest.TestCase):
    def test_small_ga_run_writes_core_outputs(self):
        output_dir = Path("experiments/reproduce_general_cargo_3d_ga/outputs_test")
        result = run_experiment(
            mode="run-ga",
            seed=7,
            population_size=8,
            generations=5,
            output_dir=output_dir,
            make_figures=False,
        )

        self.assertGreaterEqual(result["metrics"]["loaded_count"], 1)
        self.assertTrue((output_dir / "best_solution.json").exists())
        self.assertTrue((output_dir / "layout.csv").exists())
        self.assertTrue((output_dir / "metrics.json").exists())

        payload = json.loads((output_dir / "metrics.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["seed"], 7)


if __name__ == "__main__":
    unittest.main()
