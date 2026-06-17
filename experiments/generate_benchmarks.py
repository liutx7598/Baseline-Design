from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shb.datasets import generate_full_benchmarks, generate_required_smoke_benchmarks


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate reproducible SHB benchmarks.")
    parser.add_argument("--benchmarks-root", default="benchmarks")
    parser.add_argument("--mode", choices=["full", "smoke"], default="full")
    args = parser.parse_args()
    paths = generate_full_benchmarks(Path(args.benchmarks_root)) if args.mode == "full" else generate_required_smoke_benchmarks(Path(args.benchmarks_root))
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
