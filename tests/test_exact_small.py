from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from shb.runner import run_single


class ExactSmallTest(unittest.TestCase):
    def test_exact_small_outputs_best_known_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for request in ["D_ExactSmall_N008", "D_ExactSmall_N012"]:
                run_dir = run_single(request, "ExactSmall", 20, root / "benchmarks", root / "outputs", random_seed=1)
                self.assertTrue((run_dir / "metrics.json").exists())
                self.assertTrue((run_dir / "exact_report.json").exists())
                report = __import__("json").loads((run_dir / "exact_report.json").read_text(encoding="utf-8"))
                self.assertIn(report["feasibility_status"], {"optimal", "best_known"})
                self.assertIsNotNone(report["best_known_objective"])
                self.assertIsNotNone(report["proposed_objective"])
                self.assertIsNotNone(report["optimality_gap"])
                self.assertGreaterEqual(report["optimality_gap"], 0.0)


if __name__ == "__main__":
    unittest.main()
