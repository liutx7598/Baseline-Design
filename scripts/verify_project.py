from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shb.constants import METRIC_KEYS, algorithm_category


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    required = [
        root / "scripts" / "generate_benchmarks.py",
        root / "scripts" / "run_suite.py",
        root / "scripts" / "analyze_results.py",
        root / "shb" / "algorithms.py",
        root / "shb" / "evaluator.py",
    ]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        print("FAIL missing files:")
        for item in missing:
            print(item)
        return 1
    if algorithm_category("FullProposed") != "proposed" or algorithm_category("ExactSmall") != "exact_small":
        print("FAIL algorithm categories are not acceptance-compatible")
        return 1
    for key in ["algorithm_category", "hard_violation_count", "decoder_evaluations", "seed", "status"]:
        if key not in METRIC_KEYS:
            print(f"FAIL missing metric key {key}")
            return 1
    print("VERIFY_PROJECT_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
