from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shb.runner import summarize_outputs
from shb.stats import wilcoxon_tests


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Wilcoxon signed-rank tests for Full Proposed against an external baseline.")
    parser.add_argument("--baseline", default="all_external")
    parser.add_argument("--proposed", default="FullProposed")
    parser.add_argument("--input", default="outputs")
    parser.add_argument("--output", default="outputs/statistical_tests.csv")
    args = parser.parse_args()
    input_root = Path(args.input)
    raw_path = input_root / "raw_results.csv"
    if not raw_path.exists():
        summarize_outputs(input_root, input_root)
    results = wilcoxon_tests(raw_path, args.baseline, args.proposed, Path(args.output))
    print(f"wrote {len(results)} tests to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
