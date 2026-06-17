from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from shb.runner import run_single, summarize_outputs


class ResultIntegrityAcceptanceTest(unittest.TestCase):
    def test_summary_outputs_include_required_acceptance_files_and_columns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outputs = root / "outputs"
            run_single("B_SHB_3Cargo_Main/N030_normal_seed01", "P1-C012-GA-3P", 4, root / "benchmarks", outputs, random_seed=1)
            run_single("B_SHB_3Cargo_Main/N030_normal_seed01", "FullProposed", 4, root / "benchmarks", outputs, random_seed=1)
            run_single("D_ExactSmall_N008", "ExactSmall", 20, root / "benchmarks", outputs, random_seed=1)
            results = summarize_outputs(outputs, root / "results")
            for key in ["raw", "summary_by_dataset", "summary_by_algorithm", "ablation_summary", "failed_runs", "exact_small_gap"]:
                self.assertTrue(results[key].exists(), key)
            with results["raw"].open("r", encoding="utf-8-sig", newline="") as handle:
                fieldnames = set(csv.DictReader(handle).fieldnames or [])
            for key in ["algorithm_category", "hard_violation_count", "decoder_evaluations", "seed", "status", "reloading_P1", "reloading_P2", "reloading_P3"]:
                self.assertIn(key, fieldnames)


if __name__ == "__main__":
    unittest.main()
