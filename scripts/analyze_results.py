from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shb.runner import summarize_metrics_rows, summarize_outputs
from shb.stats import wilcoxon_tests


def main() -> int:
    parser = argparse.ArgumentParser(description="Build acceptance summary CSVs from SHB run outputs.")
    parser.add_argument("--input", default="outputs", help="Output directory or raw_results.csv file.")
    parser.add_argument("--output", default="results")
    args = parser.parse_args()

    input_path = Path(args.input)
    output_root = Path(args.output)
    if input_path.is_file():
        with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        paths = summarize_metrics_rows(rows, output_root)
    else:
        paths = summarize_outputs(input_path, output_root)
    stats_path = output_root / "statistical_tests.csv"
    wilcoxon_tests(paths["raw"], "all_external", "FullProposed", stats_path)
    paths["statistical_tests"] = stats_path
    for path in paths.values():
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
