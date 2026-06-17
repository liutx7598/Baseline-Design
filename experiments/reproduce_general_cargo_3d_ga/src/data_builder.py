from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "outputs"


HOLD_CONFIG = {
    "hold_length": 2600,
    "hold_width": 1400,
    "hold_height": 800,
    "max_load": 1_747_200,
}


CARGO_TYPES = [
    {"CargoID": 1, "Quantity": 12, "Length": 400, "Width": 300, "Height": 200, "Weight": 21_600},
    {"CargoID": 2, "Quantity": 13, "Length": 500, "Width": 375, "Height": 250, "Weight": 28_125},
    {"CargoID": 3, "Quantity": 8, "Length": 800, "Width": 600, "Height": 400, "Weight": 115_200},
    {"CargoID": 4, "Quantity": 18, "Length": 300, "Width": 200, "Height": 100, "Weight": 3_600},
    {"CargoID": 5, "Quantity": 23, "Length": 200, "Width": 150, "Height": 100, "Weight": 1_800},
    {"CargoID": 6, "Quantity": 12, "Length": 500, "Width": 400, "Height": 300, "Weight": 36_000},
    {"CargoID": 7, "Quantity": 11, "Length": 1500, "Width": 100, "Height": 50, "Weight": 450},
    {"CargoID": 8, "Quantity": 3, "Length": 600, "Width": 400, "Height": 200, "Weight": 28_800},
]


UNLOADING_PLAN = [
    {"CargoID": 1, "Quantity": 12, "Port1": 0, "Port2": 0, "Port3": 2, "Port4": 2, "Port5": 2, "Port6": 2, "Port7": 2, "Port8": 2},
    {"CargoID": 2, "Quantity": 13, "Port1": 0, "Port2": 0, "Port3": 2, "Port4": 2, "Port5": 2, "Port6": 2, "Port7": 2, "Port8": 3},
    {"CargoID": 3, "Quantity": 8, "Port1": 0, "Port2": 0, "Port3": 0, "Port4": 1, "Port5": 1, "Port6": 2, "Port7": 2, "Port8": 2},
    {"CargoID": 4, "Quantity": 18, "Port1": 3, "Port2": 3, "Port3": 2, "Port4": 2, "Port5": 2, "Port6": 2, "Port7": 2, "Port8": 2},
    {"CargoID": 5, "Quantity": 23, "Port1": 3, "Port2": 4, "Port3": 2, "Port4": 2, "Port5": 2, "Port6": 3, "Port7": 3, "Port8": 4},
    {"CargoID": 6, "Quantity": 12, "Port1": 0, "Port2": 0, "Port3": 2, "Port4": 2, "Port5": 2, "Port6": 2, "Port7": 2, "Port8": 2},
    {"CargoID": 7, "Quantity": 11, "Port1": 3, "Port2": 3, "Port3": 2, "Port4": 1, "Port5": 1, "Port6": 1, "Port7": 0, "Port8": 0},
    {"CargoID": 8, "Quantity": 3, "Port1": 0, "Port2": 0, "Port3": 0, "Port4": 0, "Port5": 0, "Port6": 1, "Port7": 1, "Port8": 1},
]


def normalize_hold_config(hold: dict) -> dict:
    return {
        "length": int(hold.get("length", hold.get("hold_length"))),
        "width": int(hold.get("width", hold.get("hold_width"))),
        "height": int(hold.get("height", hold.get("hold_height"))),
        "max_load": int(hold["max_load"]),
    }


def hold_volume(hold: dict) -> int:
    normalized = normalize_hold_config(hold)
    return normalized["length"] * normalized["width"] * normalized["height"]


def paper_ports() -> list[str]:
    return [f"Port{i}" for i in range(1, 9)]


def paper_cargo_types() -> pd.DataFrame:
    frame = pd.DataFrame(CARGO_TYPES)
    frame["Volume"] = frame["Length"] * frame["Width"] * frame["Height"]
    return frame


def paper_unloading_plan() -> pd.DataFrame:
    return pd.DataFrame(UNLOADING_PLAN)


def validate_unloading_plan(cargo_types: pd.DataFrame, unloading_plan: pd.DataFrame, ports: list[str] | None = None) -> None:
    ports = ports or paper_ports()
    quantities = cargo_types.set_index("CargoID")["Quantity"].to_dict()
    for _, row in unloading_plan.iterrows():
        cargo_id = int(row["CargoID"])
        total = int(sum(row[port] for port in ports))
        expected = int(quantities[cargo_id])
        if total != expected:
            raise ValueError(f"CargoID {cargo_id} unloading total {total} does not match Quantity {expected}")


def expand_cargo_items(cargo_types: pd.DataFrame, unloading_plan: pd.DataFrame, ports: list[str] | None = None) -> pd.DataFrame:
    ports = ports or paper_ports()
    validate_unloading_plan(cargo_types, unloading_plan, ports)
    by_type = cargo_types.set_index("CargoID").to_dict(orient="index")
    records: list[dict] = []
    for _, row in unloading_plan.sort_values("CargoID").iterrows():
        cargo_type_id = int(row["CargoID"])
        cargo = by_type[cargo_type_id]
        item_index = 1
        for port in ports:
            for _ in range(int(row[port])):
                length = int(cargo["Length"])
                width = int(cargo["Width"])
                height = int(cargo["Height"])
                records.append(
                    {
                        "cargo_id": f"cargo_{cargo_type_id}_{item_index:03d}",
                        "cargo_type_id": cargo_type_id,
                        "discharge_port": port,
                        "length": length,
                        "width": width,
                        "height": height,
                        "weight": int(cargo["Weight"]),
                        "volume": length * width * height,
                    }
                )
                item_index += 1
    return pd.DataFrame(records)


def write_discrepancy_report(path: Path) -> None:
    text = """# Discrepancy Report

This implementation follows the numeric tables requested for the reproduction:

- hold length: 2600
- hold width: 1400
- hold height: 800
- max load: 1747200

The paper text extracted from P1-C012 reports `alpha = 1/37440000` and utilization values that appear closer to a hold volume of `3744000000` (`2600 x 1800 x 800`) than to the requested table volume of `2912000000` (`2600 x 1400 x 800`).

To avoid hard-coding paper outcomes, the program strictly computes volume, loading feasibility, loaded volume, weight utilization, and reloading counts from Table 1, Table 2, and the requested hold parameters. Differences from the paper's reported Table 3 values are therefore marked as likely caused by OCR, unit, or typesetting differences, or by implementation details of the loading-point strategy.
"""
    path.write_text(text, encoding="utf-8")


def build_data(data_dir: Path | None = None) -> dict:
    data_dir = data_dir or DATA_DIR
    data_dir.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "figures").mkdir(parents=True, exist_ok=True)

    cargo_types = paper_cargo_types()
    unloading_plan = paper_unloading_plan()
    cargo_items = expand_cargo_items(cargo_types, unloading_plan)

    cargo_types.to_csv(data_dir / "cargo_types.csv", index=False)
    unloading_plan.to_csv(data_dir / "unloading_plan.csv", index=False)
    cargo_items.to_csv(data_dir / "cargo_items.csv", index=False)
    (data_dir / "hold_config.json").write_text(json.dumps(HOLD_CONFIG, indent=2), encoding="utf-8")
    write_discrepancy_report(PROJECT_DIR / "discrepancy_report.md")
    return {
        "cargo_types": cargo_types,
        "unloading_plan": unloading_plan,
        "cargo_items": cargo_items,
        "hold_config": HOLD_CONFIG,
    }


def load_data(data_dir: Path | None = None) -> tuple[pd.DataFrame, dict]:
    data_dir = data_dir or DATA_DIR
    if not (data_dir / "cargo_items.csv").exists() or not (data_dir / "hold_config.json").exists():
        build_data(data_dir)
    cargo_items = pd.read_csv(data_dir / "cargo_items.csv")
    hold = json.loads((data_dir / "hold_config.json").read_text(encoding="utf-8"))
    return cargo_items, hold

