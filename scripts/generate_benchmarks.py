from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shb.datasets import generate_full_benchmarks, generate_required_smoke_benchmarks


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate SHB benchmark datasets required by the acceptance specification.")
    parser.add_argument("--dataset", choices=["all", "full", "smoke"], default=None, help="Acceptance alias for the dataset set to generate.")
    parser.add_argument("--mode", choices=["full", "smoke"], default=None, help="Backward-compatible generation mode.")
    parser.add_argument("--benchmarks-root", default="benchmarks")
    parser.add_argument("--output", default=None, help="Alias for --benchmarks-root.")
    parser.add_argument("--spec", default="config/benchmark_spec_standard.yaml", help="Benchmark spec YAML used as the single source for cargo parameter ranges.")
    args = parser.parse_args()

    root = Path(args.output or args.benchmarks_root)
    mode = args.mode or args.dataset or "all"
    paths = generate_required_smoke_benchmarks(root, args.spec) if mode == "smoke" else generate_full_benchmarks(root, args.spec)
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
