from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from shb.stats import KEY_METRICS, wilcoxon_tests


class StatisticalOutputsAcceptanceTest(unittest.TestCase):
    def test_single_paired_seed_is_reported_as_insufficient_samples(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_path = root / "raw_results.csv"
            fieldnames = ["dataset_id", "algorithm", "seed", *KEY_METRICS]
            rows = []
            for algorithm, volume in [("P1-C012-GA-3P", 0.6), ("FullProposed", 0.7)]:
                row = {field: 0 for field in fieldnames}
                row.update({"dataset_id": "B_SHB_3Cargo_Main/N030_normal_seed01", "algorithm": algorithm, "seed": 1, "volume_utilization": volume})
                rows.append(row)
            with raw_path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)

            output_path = root / "statistical_tests.csv"
            result = wilcoxon_tests(raw_path, "P1-C012-GA-3P", "FullProposed", output_path)

            self.assertTrue(output_path.exists())
            self.assertGreater(len(result), 0)
            self.assertTrue(any(row["significant"] == "insufficient_samples" for row in result))


if __name__ == "__main__":
    unittest.main()
