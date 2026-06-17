from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from shb.datasets import ensure_dataset


class ReproducibilityTest(unittest.TestCase):
    def _snapshot(self, root: Path, request: str) -> str:
        path = ensure_dataset(root, request)
        files = ["cargo_items.csv", "hold_config.json", "zone_capacity.csv", "cargo_type_rules.json", "metadata.json", "generator_config.json"]
        return "\n".join((path / name).read_text(encoding="utf-8") for name in files)

    def test_same_seed_is_identical(self) -> None:
        with tempfile.TemporaryDirectory() as left, tempfile.TemporaryDirectory() as right:
            request = "B_SHB_3Cargo_Main/N030_normal_seed05"
            self.assertEqual(self._snapshot(Path(left), request), self._snapshot(Path(right), request))

    def test_different_seed_is_different_but_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = self._snapshot(root, "B_SHB_3Cargo_Main/N030_normal_seed05")
            second = self._snapshot(root, "B_SHB_3Cargo_Main/N030_normal_seed06")
            self.assertNotEqual(first, second)
            metadata = json.loads((ensure_dataset(root, "B_SHB_3Cargo_Main/N030_normal_seed06") / "metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(metadata["random_seed"], 6)


if __name__ == "__main__":
    unittest.main()

