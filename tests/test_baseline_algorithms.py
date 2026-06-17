from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from shb.constants import ABLATION_VARIANTS, EXTERNAL_BASELINES
from shb.datasets import ensure_dataset
from shb.io_utils import load_instance
from shb.runner import run_single


class BaselineAlgorithmsTest(unittest.TestCase):
    def test_external_baselines_run_on_n030(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ensure_dataset(root / "benchmarks", "B_SHB_3Cargo_Main/N030_normal_seed01")
            outputs = root / "outputs"
            for algorithm in [item for item in EXTERNAL_BASELINES if item != "ExactSmall"]:
                run_dir = run_single("B_SHB_3Cargo_Main/N030_normal_seed01", algorithm, 8, root / "benchmarks", outputs, random_seed=1)
                instance = load_instance(root / "benchmarks" / "development" / "B_SHB_3Cargo_Main" / "N030_normal_balanced_balanced_ports_seed01")
                metrics = __import__("json").loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
                layout_rows = (run_dir / "layout.csv").read_text(encoding="utf-8").splitlines()[1:]
                loaded_rows = [line for line in layout_rows if ",True," in line]
                self.assertEqual(metrics["total_count"], len(instance["cargo_items"]))
                self.assertEqual(metrics["loaded_count"], len(loaded_rows))
                self.assertTrue((run_dir / "warnings.csv").exists())

    def test_all_non_exact_algorithms_run_on_n030_and_n060(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            algorithms = [item for item in EXTERNAL_BASELINES if item != "ExactSmall"] + list(ABLATION_VARIANTS)
            for dataset in ["B_SHB_3Cargo_Main/N030_normal_seed01", "B_SHB_3Cargo_Main/N060_normal_seed01"]:
                for algorithm in algorithms:
                    run_dir = run_single(dataset, algorithm, 2, root / "benchmarks", root / "outputs", random_seed=1)
                    self.assertTrue((run_dir / "metrics.json").exists(), f"{algorithm} failed on {dataset}")


if __name__ == "__main__":
    unittest.main()
