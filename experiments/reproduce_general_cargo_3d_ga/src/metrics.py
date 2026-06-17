from __future__ import annotations

import pandas as pd

from .data_builder import hold_volume, normalize_hold_config


def compute_metrics(layout: pd.DataFrame, reloading: dict, hold_config: dict, alpha: float, beta: float, seed: int, generation: int) -> dict:
    hold = normalize_hold_config(hold_config)
    loaded = layout[layout["loaded"].astype(bool)] if not layout.empty else layout
    loaded_volume = int(loaded["volume"].sum()) if not loaded.empty else 0
    loaded_weight = float(loaded["weight"].sum()) if not loaded.empty else 0
    h_volume = hold_volume(hold_config)
    total_reloading = int(reloading["total_reloading"])
    return {
        "loaded_count": int(len(loaded)),
        "total_count": int(len(layout)),
        "loaded_volume": loaded_volume,
        "hold_volume": h_volume,
        "volume_utilization": loaded_volume / h_volume if h_volume else 0,
        "loaded_weight": loaded_weight,
        "max_load": hold["max_load"],
        "weight_utilization": loaded_weight / hold["max_load"] if hold["max_load"] else 0,
        "total_reloading": total_reloading,
        "fitness": alpha * loaded_volume - beta * total_reloading,
        "alpha": alpha,
        "beta": beta,
        "seed": seed,
        "generation": generation,
    }
