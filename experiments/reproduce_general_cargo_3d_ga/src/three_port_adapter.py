from __future__ import annotations

import json
from pathlib import Path
import shutil

import pandas as pd

from .data_builder import DATA_DIR, HOLD_CONFIG, load_data
from .experiment_runner import run_experiment


DEFAULT_MAPPING = {
    "Port1": "P1",
    "Port2": "P2",
    "Port3": "P3",
    "Port4": "P3",
    "Port5": "P3",
    "Port6": "P3",
    "Port7": "P3",
    "Port8": "P3",
}


def build_three_port_data(mapping: dict[str, str] | None = None) -> tuple[pd.DataFrame, dict]:
    mapping = mapping or DEFAULT_MAPPING
    cargo_items, hold_config = load_data()
    adapted = cargo_items.copy()
    adapted["discharge_port"] = adapted["discharge_port"].map(mapping).fillna(adapted["discharge_port"])
    out_dir = DATA_DIR / "three_port"
    out_dir.mkdir(parents=True, exist_ok=True)
    adapted.to_csv(out_dir / "cargo_items.csv", index=False)
    (out_dir / "hold_config.json").write_text(json.dumps(HOLD_CONFIG, indent=2), encoding="utf-8")
    return adapted, HOLD_CONFIG


def run_three_port(seed: int = 42, output_dir: Path | None = None) -> dict:
    build_three_port_data()
    output_dir = output_dir or Path(__file__).resolve().parents[1] / "outputs_three_port"
    result = run_experiment(mode="run-ga", seed=seed, output_dir=output_dir, data_subdir="three_port", ports=["P1", "P2", "P3"])
    html = output_dir / "figures" / "layout_3d.html"
    if html.exists():
        shutil.copyfile(html, output_dir / "layout_3d.html")
    return result
