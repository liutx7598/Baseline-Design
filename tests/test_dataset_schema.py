from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from shb.constants import CARGO_COLUMNS
from shb.datasets import ensure_dataset
from shb.io_utils import read_csv_dicts


class DatasetSchemaAcceptanceTest(unittest.TestCase):
    def test_metadata_contains_acceptance_split_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases = [
                ("B_SHB_3Cargo_Main/N030_normal_seed01", "is_for_tuning"),
                ("B_SHB_3Cargo_Main/N030_normal_seed05", "is_for_validation"),
                ("B_SHB_3Cargo_Main/N030_normal_seed09", "is_for_final_test"),
            ]
            for request, expected_flag in cases:
                path = ensure_dataset(root, request)
                metadata = json.loads((path / "metadata.json").read_text(encoding="utf-8"))
                for key in ["is_for_tuning", "is_for_validation", "is_for_final_test"]:
                    self.assertIn(key, metadata)
                self.assertTrue(metadata[expected_flag])

    def test_cargo_items_have_required_columns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = ensure_dataset(Path(tmp), "B_SHB_3Cargo_Main/N030_normal_seed01")
            rows = read_csv_dicts(path / "cargo_items.csv")
            self.assertGreater(len(rows), 0)
            self.assertEqual(list(rows[0].keys()), CARGO_COLUMNS)


if __name__ == "__main__":
    unittest.main()
