from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shb.spec import cargo_parameter_ranges, load_benchmark_spec


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify generated SHB datasets have acceptance metadata.")
    parser.add_argument("--benchmarks-root", default="benchmarks")
    parser.add_argument("--spec", default="config/benchmark_spec_standard.yaml")
    parser.add_argument("--strict-range-audit", action="store_true")
    args = parser.parse_args()

    root = Path(args.benchmarks_root)
    spec = load_benchmark_spec(args.spec)
    ranges = cargo_parameter_ranges(args.spec)
    metadata_paths = sorted(root.rglob("metadata.json"))
    if not metadata_paths:
        print(f"FAIL no metadata.json files found under {root}")
        return 1
    required = {"is_for_tuning", "is_for_validation", "is_for_final_test"}
    errors: list[str] = []
    range_violation_count = 0
    for path in metadata_paths:
        metadata = json.loads(path.read_text(encoding="utf-8"))
        missing = sorted(required - set(metadata))
        if missing:
            errors.append(f"{path}: missing {', '.join(missing)}")
        if metadata.get("benchmark_spec_name") and metadata.get("benchmark_spec_name") != spec.get("spec_name"):
            errors.append(f"{path}: metadata benchmark_spec_name={metadata.get('benchmark_spec_name')} does not match {spec.get('spec_name')}")
        if "micro_cases" not in path.parts:
            cargo_path = path.parent / "cargo_items.csv"
            if cargo_path.exists():
                with cargo_path.open("r", encoding="utf-8-sig", newline="") as handle:
                    for index, row in enumerate(csv.DictReader(handle), start=2):
                        cargo_ranges = ranges.get(row.get("cargo_type", ""))
                        if not cargo_ranges:
                            continue
                        for column, (lower, upper) in cargo_ranges.items():
                            value = float(row[column])
                            if not (lower <= value <= upper):
                                range_violation_count += 1
                                if len(errors) < 50:
                                    errors.append(f"{cargo_path}:{index}: {row['cargo_type']} {column}={value} outside [{lower}, {upper}]")
                                break
    if errors:
        for error in errors[:50]:
            print(f"FAIL {error}")
        if len(errors) > 50:
            print(f"FAIL ... {len(errors) - 50} more")
        print(f"range_violation_count={range_violation_count}")
        return 1
    print(f"range_violation_count={range_violation_count}")
    if args.strict_range_audit and range_violation_count != 0:
        print("FAIL strict range audit failed")
        return 1
    print(f"VERIFY_DATASETS_OK {len(metadata_paths)} datasets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
