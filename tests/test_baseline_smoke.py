from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from shb.runner import run_single


class BaselineSmokeAcceptanceTest(unittest.TestCase):
    def test_acceptance_algorithms_run_and_emit_categories(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases = [
                ("B_SHB_3Cargo_Main/N030_normal_seed01", "P1-C012-GA-3P", "external_baseline", 4),
                ("B_SHB_3Cargo_Main/N030_normal_seed01", "FullProposed", "proposed", 4),
                ("D_ExactSmall_N008", "ExactSmall", "exact_small", 20),
            ]
            for dataset, algorithm, category, budget in cases:
                run_dir = run_single(dataset, algorithm, budget, root / "benchmarks", root / "outputs", random_seed=1)
                metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
                config = json.loads((run_dir / "run_config.json").read_text(encoding="utf-8"))
                self.assertEqual(metrics["algorithm"], algorithm)
                self.assertEqual(metrics["algorithm_category"], category)
                self.assertEqual(config["algorithm_category"], category)


if __name__ == "__main__":
    unittest.main()
