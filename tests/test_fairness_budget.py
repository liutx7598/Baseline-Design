from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class FairnessBudgetAcceptanceTest(unittest.TestCase):
    def test_required_smoke_cli_uses_shared_seed_and_budget_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outputs = root / "outputs"
            command = [
                sys.executable,
                "scripts/run_suite.py",
                "--suite",
                "smoke",
                "--algorithms",
                "VolumeOnly-GA",
                "P1-C012-GA-3P",
                "IndustrialRule",
                "FFD-PortAware",
                "GRASP-Only",
                "FullProposed",
                "--seeds",
                "11",
                "12",
                "--budget",
                "5",
                "--benchmarks-root",
                str(root / "benchmarks"),
                "--outputs-root",
                str(outputs),
            ]
            subprocess.run(command, cwd=Path(__file__).resolve().parents[1], check=True, capture_output=True, text=True)

            run_dirs = sorted(path for path in outputs.iterdir() if path.is_dir())
            self.assertEqual(len(run_dirs), 36)
            seen_seeds: set[int] = set()
            seen_algorithms: set[str] = set()
            for run_dir in run_dirs:
                metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
                config = json.loads((run_dir / "run_config.json").read_text(encoding="utf-8"))
                seen_seeds.add(int(config["seed"]))
                seen_algorithms.add(config["algorithm"])
                self.assertEqual(config["eval_budget"], 5)
                self.assertEqual(metrics["eval_budget"], 5)
                self.assertLessEqual(int(metrics["decoder_evaluations"]), 5)
                self.assertIn(config["algorithm_category"], {"external_baseline", "proposed"})
                for key in ["uses_scf", "uses_blocking_graph", "uses_safety_evaluator", "uses_ga", "uses_local_repair"]:
                    self.assertIn(key, config)

            self.assertEqual(seen_seeds, {11, 12})
            self.assertEqual(
                seen_algorithms,
                {"VolumeOnly-GA", "P1-C012-GA-3P", "IndustrialRule", "FFD-PortAware", "GRASP-Only", "FullProposed"},
            )


if __name__ == "__main__":
    unittest.main()
