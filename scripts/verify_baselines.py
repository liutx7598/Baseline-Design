from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shb.runner import run_single


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke-verify acceptance baseline entrypoints.")
    parser.add_argument("--benchmarks-root", default="benchmarks")
    parser.add_argument("--outputs-root", default="outputs_verify_baselines")
    parser.add_argument("--budget", type=int, default=8)
    args = parser.parse_args()

    root = Path(args.benchmarks_root)
    outputs = Path(args.outputs_root)
    checks = [
        ("B_SHB_3Cargo_Main/N030_normal_seed01", "P1-C012-GA-3P", args.budget),
        ("B_SHB_3Cargo_Main/N030_normal_seed01", "FullProposed", args.budget),
        ("D_ExactSmall_N008", "ExactSmall", max(args.budget, 20)),
    ]
    for dataset, algorithm, budget in checks:
        run_dir = run_single(dataset, algorithm, budget, root, outputs, random_seed=1)
        metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
        if metrics["algorithm"] != algorithm:
            print(f"FAIL {algorithm} wrote unexpected algorithm name")
            return 1
    print("VERIFY_BASELINES_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
