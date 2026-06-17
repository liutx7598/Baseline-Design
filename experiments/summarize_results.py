from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shb.runner import summarize_outputs


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize raw SHB benchmark run outputs.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    outputs = summarize_outputs(Path(args.input), Path(args.output))
    for name, path in outputs.items():
        print(f"{name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
