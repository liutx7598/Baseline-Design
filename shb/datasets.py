from __future__ import annotations

import math
import random
from copy import deepcopy
from pathlib import Path
from typing import Any

from .constants import (
    CARGO_TYPE_RULES,
    CARGO_TYPES,
    DEFAULT_HOLD_CONFIG,
    FIXED_CREATED_AT,
    GENERATOR_VERSION,
    PORTS,
)
from .io_utils import write_instance
from .spec import active_spec_path, cargo_parameter_ranges, load_benchmark_spec, set_active_spec

PRESSURE_RANGES = {
    "loose": (0.60, 0.75),
    "normal": (0.80, 0.95),
    "tight": (1.05, 1.25),
}

CARGO_MIXES = {
    "balanced": {"STEEL_COIL": 0.30, "PIPE_BUNDLE": 0.35, "MACHINERY_CASE": 0.35},
    "heavy_dominant": {"STEEL_COIL": 0.45, "PIPE_BUNDLE": 0.25, "MACHINERY_CASE": 0.30},
    "long_dominant": {"STEEL_COIL": 0.20, "PIPE_BUNDLE": 0.55, "MACHINERY_CASE": 0.25},
    "fragile_dominant": {"STEEL_COIL": 0.25, "PIPE_BUNDLE": 0.25, "MACHINERY_CASE": 0.50},
}

PORT_MIXES = {
    "balanced_ports": {"P1": 0.33, "P2": 0.34, "P3": 0.33},
    "early_heavy": {"P1": 0.45, "P2": 0.30, "P3": 0.25},
    "late_heavy": {"P1": 0.25, "P2": 0.30, "P3": 0.45},
}

STRESS_SPECS = {
    "C_Stress_PortConflict": {
        "pressure": "normal",
        "cargo_mix": {"STEEL_COIL": 0.35, "PIPE_BUNDLE": 0.25, "MACHINERY_CASE": 0.40},
        "port_mix": {"P1": 0.50, "P2": 0.25, "P3": 0.25},
        "notes": "P1 cargo has high volume while P3 cargo is heavier, stressing blocking graph and port-order safety.",
    },
    "C_Stress_HeavyCenter": {
        "pressure": "normal",
        "cargo_mix": {"STEEL_COIL": 0.52, "PIPE_BUNDLE": 0.20, "MACHINERY_CASE": 0.28},
        "port_mix": PORT_MIXES["balanced_ports"],
        "notes": "Steel coil ratio and weight are elevated to stress local load and CG proxies.",
    },
    "C_Stress_LongCargo": {
        "pressure": "normal",
        "cargo_mix": {"STEEL_COIL": 0.20, "PIPE_BUNDLE": 0.58, "MACHINERY_CASE": 0.22},
        "port_mix": PORT_MIXES["balanced_ports"],
        "notes": "Long pipe bundles approach 20%-30% of hold length to stress orientation and fragmented spaces.",
    },
    "C_Stress_FragileMix": {
        "pressure": "normal",
        "cargo_mix": {"STEEL_COIL": 0.25, "PIPE_BUNDLE": 0.20, "MACHINERY_CASE": 0.55},
        "port_mix": PORT_MIXES["balanced_ports"],
        "notes": "Fragile machinery cases dominate with low top-load capacity.",
    },
    "C_Stress_HatchAccess": {
        "pressure": "normal",
        "cargo_mix": CARGO_MIXES["balanced"],
        "port_mix": {"P1": 0.50, "P2": 0.25, "P3": 0.25},
        "notes": "P1 cargo is frequent and hatch opening is reduced to stress access proxy.",
    },
}

MAIN_SIZES = [30, 60, 100, 150, 200]
MAIN_SEEDS = list(range(1, 21))
STRESS_SIZES = [60, 100]
STRESS_SEEDS = list(range(1, 21))
EXACT_SMALL_SIZES = [8, 12, 15, 20]
MICRO_CASES = [
    "feasible_port_stack",
    "port_order_violation",
    "heavy_over_fragile",
    "floor_load_violation",
    "tcg_violation",
    "hatch_access_violation",
]


def split_for_main_seed(seed: int) -> str:
    if 1 <= seed <= 4:
        return "development"
    if 5 <= seed <= 8:
        return "validation"
    return "test"


def split_role_flags(split: str) -> dict[str, bool]:
    return {
        "is_for_tuning": split in {"development", "tuning"},
        "is_for_validation": split == "validation",
        "is_for_final_test": split in {"test", "stress", "exact_small"},
    }


def hold_volume(hold: dict[str, Any]) -> float:
    return float(hold["hold_length_m"]) * float(hold["hold_width_m"]) * float(hold["hold_height_m"])


def _counts_from_mix(total: int, mix: dict[str, float], labels: list[str]) -> list[str]:
    counts = {label: int(math.floor(total * mix.get(label, 0.0))) for label in labels}
    while sum(counts.values()) < total:
        label = max(labels, key=lambda item: total * mix.get(item, 0.0) - counts[item])
        counts[label] += 1
    while sum(counts.values()) > total:
        label = max(labels, key=lambda item: counts[item])
        counts[label] -= 1
    values: list[str] = []
    for label in labels:
        values.extend([label] * counts[label])
    return values


def _round(value: float) -> float:
    return round(float(value), 3)


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _default_zones(hold: dict[str, Any]) -> list[dict[str, Any]]:
    length = float(hold["hold_length_m"])
    half_width = float(hold["hold_width_m"]) / 2.0
    rows: list[dict[str, Any]] = []
    for x_index in range(3):
        x_min = length * x_index / 3.0
        x_max = length * (x_index + 1) / 3.0
        for side, y_min, y_max in (("P", -half_width, 0.0), ("S", 0.0, half_width)):
            area = (x_max - x_min) * (y_max - y_min)
            rows.append(
                {
                    "zone_id": f"Z{x_index + 1}_{side}",
                    "x_min": _round(x_min),
                    "x_max": _round(x_max),
                    "y_min": _round(y_min),
                    "y_max": _round(y_max),
                    "max_load_t": _round(360.0),
                    "max_pressure_t_per_m2": _round(360.0 / area),
                }
            )
    return rows


def _dims_from_volume(cargo_type: str, volume: float, rng: random.Random, hold: dict[str, Any], stress: str | None = None) -> tuple[float, float, float]:
    ranges = cargo_parameter_ranges()[cargo_type]
    if cargo_type == "STEEL_COIL":
        length = rng.uniform(ranges["length_m"][0] + 0.05, ranges["length_m"][1] - 0.05)
        width = rng.uniform(ranges["width_m"][0] + 0.05, ranges["width_m"][1] - 0.05)
        height = rng.uniform(ranges["height_m"][0] + 0.05, ranges["height_m"][1] - 0.05)
    elif cargo_type == "PIPE_BUNDLE":
        length = rng.uniform(ranges["length_m"][0] + 0.2, ranges["length_m"][1] - 0.2)
        if stress == "C_Stress_LongCargo":
            length = rng.uniform(max(ranges["length_m"][0], float(hold["hold_length_m"]) * 0.20), ranges["length_m"][1])
        width = rng.uniform(ranges["width_m"][0] + 0.05, ranges["width_m"][1] - 0.05)
        height = rng.uniform(ranges["height_m"][0] + 0.05, ranges["height_m"][1] - 0.05)
    else:
        length = rng.uniform(ranges["length_m"][0] + 0.1, ranges["length_m"][1] - 0.1)
        width = rng.uniform(ranges["width_m"][0] + 0.05, ranges["width_m"][1] - 0.05)
        height = rng.uniform(ranges["height_m"][0] + 0.05, ranges["height_m"][1] - 0.05)

    length = _clamp(length, *ranges["length_m"])
    width = _clamp(width, *ranges["width_m"])
    height = _clamp(height, *ranges["height_m"])
    return _round(length), _round(width), _round(height)


def _cargo_row(index: int, cargo_type: str, port: str, volume: float, rng: random.Random, hold: dict[str, Any], stress: str | None) -> dict[str, Any]:
    length, width, height = _dims_from_volume(cargo_type, volume, rng, hold, stress)
    physical_volume = _round(length * width * height)
    stowage_volume = _round(volume)
    density = {"STEEL_COIL": 0.42, "PIPE_BUNDLE": 0.18, "MACHINERY_CASE": 0.12}[cargo_type]
    if stress == "C_Stress_HeavyCenter" and cargo_type == "STEEL_COIL":
        density *= 1.35
    if stress == "C_Stress_PortConflict" and port == "P3":
        density *= 1.25
    weight = physical_volume * density * rng.uniform(0.85, 1.15)
    weight_min, weight_max = cargo_parameter_ranges()[cargo_type]["weight_t"]
    weight = _round(_clamp(weight, weight_min, weight_max))
    rules = CARGO_TYPE_RULES[cargo_type]
    allowed = "0|90"
    preferred = rules.get("preferred_orientation", "any")
    if cargo_type == "PIPE_BUNDLE":
        allowed = "0"
        preferred = "along_x"
    max_top_load = rules.get("max_top_load_t", 0.0)
    if stress == "C_Stress_FragileMix" and cargo_type == "MACHINERY_CASE":
        max_top_load = 1.5
    return {
        "cargo_id": f"C-{index:04d}",
        "cargo_type": cargo_type,
        "discharge_port": port,
        "length_m": length,
        "width_m": width,
        "height_m": height,
        "weight_t": weight,
        "volume_m3": stowage_volume,
        "stackable": bool(rules["stackable"]),
        "max_stack_layers": int(rules["max_stack_layers"]),
        "max_top_load_t": _round(max_top_load),
        "fragile": bool(rules["fragile"]),
        "heavy": bool(rules["heavy"]),
        "allowed_orientations": allowed,
        "preferred_orientation": preferred,
        "priority": {"P1": 1, "P2": 2, "P3": 3}[port],
        "lashing_required": cargo_type in {"STEEL_COIL", "PIPE_BUNDLE"},
    }


def generate_three_cargo_instance(
    dataset_id: str,
    n: int,
    seed: int,
    pressure: str = "normal",
    cargo_mix_name: str = "balanced",
    port_mix_name: str = "balanced_ports",
    split: str = "development",
    family: str = "B_SHB_3Cargo_Main",
    scenario_type: str = "main",
    stress: str | None = None,
    notes: str = "",
    hold_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    rng = random.Random(seed)
    hold = deepcopy(DEFAULT_HOLD_CONFIG)
    if hold_override:
        hold.update(hold_override)
    if stress == "C_Stress_HatchAccess":
        hold.update({"hatch_x_min": 26.0, "hatch_x_max": 34.0, "hatch_y_min": -3.0, "hatch_y_max": 3.0})

    cargo_mix = cargo_mix_name if isinstance(cargo_mix_name, dict) else CARGO_MIXES.get(cargo_mix_name, CARGO_MIXES["balanced"])
    port_mix = port_mix_name if isinstance(port_mix_name, dict) else PORT_MIXES.get(port_mix_name, PORT_MIXES["balanced_ports"])
    cargo_types = _counts_from_mix(n, cargo_mix, CARGO_TYPES)
    ports = _counts_from_mix(n, port_mix, PORTS)
    rng.shuffle(cargo_types)
    rng.shuffle(ports)

    lower, upper = PRESSURE_RANGES.get(pressure, PRESSURE_RANGES["normal"])
    target_pressure = (lower + upper) / 2.0
    raw = [rng.lognormvariate(0.0, 0.28) for _ in range(n)]
    target_total_volume = hold_volume(hold) * target_pressure
    target_volumes = [value / sum(raw) * target_total_volume for value in raw]

    items = [_cargo_row(i + 1, cargo_types[i], ports[i], target_volumes[i], rng, hold, stress) for i in range(n)]
    if stress == "C_Stress_PortConflict":
        for item in items:
            if item["discharge_port"] == "P1":
                item["volume_m3"] = _round(float(item["volume_m3"]) * 1.10)
    total_volume = sum(float(item["volume_m3"]) for item in items)
    total_weight = sum(float(item["weight_t"]) for item in items)
    spec = load_benchmark_spec()
    actual_cargo_mix = {label: round(sum(1 for item in items if item["cargo_type"] == label) / n, 4) for label in CARGO_TYPES}
    actual_port_mix = {label: round(sum(1 for item in items if item["discharge_port"] == label) / n, 4) for label in PORTS}
    metadata = {
        "dataset_id": dataset_id,
        "benchmark_family": family,
        "scenario_type": scenario_type,
        "cargo_count": n,
        "cargo_mix": actual_cargo_mix,
        "port_mix": actual_port_mix,
        "volume_pressure": round(total_volume / hold_volume(hold), 4),
        "weight_pressure": round(total_weight / float(hold["max_load_t"]), 4),
        "random_seed": seed,
        "generator_version": GENERATOR_VERSION,
        "created_at": FIXED_CREATED_AT,
        "is_development": split == "development",
        "is_validation": split == "validation",
        "is_test": split == "test",
        **split_role_flags(split),
        "is_stress": split == "stress" or family.startswith("C_Stress"),
        "fixed_manifest": bool(spec.get("fixed_manifest", False)),
        "expected_infeasible": bool(spec.get("expected_infeasible", False)) if split != "stress" else False,
        "benchmark_spec_name": spec.get("spec_name", ""),
        "benchmark_spec_path": str(active_spec_path()),
        "cargo_parameter_ranges": spec["cargo_parameter_ranges"],
        "notes": notes,
    }
    generator_config = {
        "n": n,
        "pressure": pressure,
        "pressure_range": PRESSURE_RANGES.get(pressure),
        "cargo_mix_name": cargo_mix_name if isinstance(cargo_mix_name, str) else "custom",
        "cargo_mix": cargo_mix,
        "port_mix_name": port_mix_name if isinstance(port_mix_name, str) else "custom",
        "port_mix": port_mix,
        "random_seed": seed,
        "stress": stress,
        "single_hold_only": True,
        "ports": PORTS,
        "cargo_types": CARGO_TYPES,
        "cargo_parameter_ranges": spec["cargo_parameter_ranges"],
        "benchmark_spec_name": spec.get("spec_name", ""),
        "benchmark_spec_path": str(active_spec_path()),
        "fixed_manifest": bool(spec.get("fixed_manifest", False)),
        "volume_pressure_basis": "volume_m3 stowage proxy; physical envelopes remain within cargo_parameter_ranges",
    }
    return {
        "cargo_items": items,
        "hold_config": hold,
        "zone_capacity": _default_zones(hold),
        "cargo_type_rules": deepcopy(CARGO_TYPE_RULES),
        "metadata": metadata,
        "generator_config": generator_config,
    }


def generate_literature_mapped(mapping: str, seed: int = 1, split: str = "development") -> dict[str, Any]:
    dataset_id = f"A_P1C012_3P_{mapping}"
    if mapping == "Time":
        port_mix = {"P1": 0.25, "P2": 0.375, "P3": 0.375}
        notes = "P1-C012 eight-port idea mapped by time: Port1+Port2 -> P1, Port3-Port5 -> P2, Port6-Port8 -> P3."
    else:
        port_mix = PORT_MIXES["balanced_ports"]
        notes = "P1-C012 eight-port idea mapped by balanced cargo counts across P1/P2/P3."
    instance = generate_three_cargo_instance(
        dataset_id=dataset_id,
        n=60,
        seed=seed,
        pressure="normal",
        cargo_mix_name="balanced",
        port_mix_name=port_mix,
        split=split,
        family=dataset_id,
        scenario_type="literature_mapped",
        notes=notes,
    )
    instance["metadata"]["mapping_rules"] = {
        "port_mapping": "Port1+Port2->P1; Port3+Port4+Port5->P2; Port6+Port7+Port8->P3"
        if mapping == "Time"
        else "Eight source ports merged into three balanced cargo-count groups.",
        "cargo_type_mapping": {
            "heavy_or_high_weight": "STEEL_COIL",
            "long_bar_or_bundle": "PIPE_BUNDLE",
            "regular_box": "MACHINERY_CASE",
        },
    }
    return instance


def generate_stress_instance(stress_name: str, n: int, seed: int, split: str = "stress") -> dict[str, Any]:
    spec = STRESS_SPECS[stress_name]
    return generate_three_cargo_instance(
        dataset_id=f"{stress_name}/N{n:03d}_seed{seed:02d}",
        n=n,
        seed=seed,
        pressure=spec["pressure"],
        cargo_mix_name=spec["cargo_mix"],
        port_mix_name=spec["port_mix"],
        split=split,
        family=stress_name,
        scenario_type=stress_name.replace("C_Stress_", ""),
        stress=stress_name,
        notes=spec["notes"],
    )


def generate_exact_small(n: int, seed: int = 1, split: str = "exact_small") -> dict[str, Any]:
    return generate_three_cargo_instance(
        dataset_id=f"D_ExactSmall_N{n:03d}/seed{seed:02d}",
        n=n,
        seed=seed,
        pressure="loose" if n <= 12 else "normal",
        cargo_mix_name="balanced",
        port_mix_name="balanced_ports",
        split=split,
        family=f"D_ExactSmall_N{n:03d}",
        scenario_type="exact_small",
        notes="Small instance intended for exact or best-known verification and optimality-gap reporting.",
        hold_override={"hold_length_m": 24.0, "hold_width_m": 8.0, "hold_height_m": 6.0, "max_load_t": 800.0, "target_lcg_m": 12.0},
    )


def _manual_cargo(cargo_id: str, cargo_type: str, port: str, length: float = 4.0, width: float = 3.0, height: float = 1.0, weight: float = 5.0) -> dict[str, Any]:
    rules = CARGO_TYPE_RULES[cargo_type]
    return {
        "cargo_id": cargo_id,
        "cargo_type": cargo_type,
        "discharge_port": port,
        "length_m": length,
        "width_m": width,
        "height_m": height,
        "weight_t": weight,
        "volume_m3": _round(length * width * height),
        "stackable": bool(rules["stackable"]),
        "max_stack_layers": int(rules["max_stack_layers"]),
        "max_top_load_t": _round(rules.get("max_top_load_t", 0.0)),
        "fragile": bool(rules["fragile"]),
        "heavy": bool(rules["heavy"]),
        "allowed_orientations": "0|90" if cargo_type != "PIPE_BUNDLE" else "0",
        "preferred_orientation": rules.get("preferred_orientation", "any"),
        "priority": {"P1": 1, "P2": 2, "P3": 3}[port],
        "lashing_required": cargo_type in {"STEEL_COIL", "PIPE_BUNDLE"},
    }


def _layout_row(cargo: dict[str, Any], x: float, y: float, z: float, below: str = "", above: str = "") -> dict[str, Any]:
    return {
        "cargo_id": cargo["cargo_id"],
        "cargo_type": cargo["cargo_type"],
        "discharge_port": cargo["discharge_port"],
        "loaded": True,
        "x_m": x,
        "y_m": y,
        "z_m": z,
        "length_m": cargo["length_m"],
        "width_m": cargo["width_m"],
        "height_m": cargo["height_m"],
        "weight_t": cargo["weight_t"],
        "orientation_deg": 0,
        "layer": int(round(z / max(float(cargo["height_m"]), 1e-9))),
        "below_cargo_id": below,
        "above_cargo_id": above,
        "risk_flags": "",
    }


def generate_micro_case(name: str) -> dict[str, Any]:
    hold = deepcopy(DEFAULT_HOLD_CONFIG)
    hold.update({"hold_length_m": 20.0, "hold_width_m": 10.0, "hold_height_m": 6.0, "max_load_t": 120.0, "target_lcg_m": 10.0})
    zones = _default_zones(hold)
    if name == "feasible_port_stack":
        bottom = _manual_cargo("C-0001", "PIPE_BUNDLE", "P3")
        middle = _manual_cargo("C-0002", "PIPE_BUNDLE", "P2")
        top = _manual_cargo("C-0003", "MACHINERY_CASE", "P1", weight=2.0)
        cargos = [bottom, middle, top]
        layout = [_layout_row(bottom, 8, -1.5, 0, above="C-0002"), _layout_row(middle, 8, -1.5, 1, below="C-0001", above="C-0003"), _layout_row(top, 8, -1.5, 2, below="C-0002")]
        expected = {"port_order_violation": 0, "reloading": 0}
    elif name == "port_order_violation":
        bottom = _manual_cargo("C-0001", "PIPE_BUNDLE", "P1")
        top = _manual_cargo("C-0002", "PIPE_BUNDLE", "P3")
        cargos = [bottom, top]
        layout = [_layout_row(bottom, 2, -1.5, 0, above="C-0002"), _layout_row(top, 2, -1.5, 1, below="C-0001")]
        expected = {"port_order_violation_gt": 0, "reloading_gt": 0}
    elif name == "heavy_over_fragile":
        bottom = _manual_cargo("C-0001", "MACHINERY_CASE", "P2", weight=2.0)
        top = _manual_cargo("C-0002", "STEEL_COIL", "P3", weight=16.0)
        cargos = [bottom, top]
        layout = [_layout_row(bottom, 2, -1.5, 0, above="C-0002"), _layout_row(top, 2, -1.5, 1, below="C-0001")]
        expected = {"heavy_over_fragile_violation": 1}
    elif name == "floor_load_violation":
        cargos = [_manual_cargo(f"C-{i:04d}", "STEEL_COIL", "P3", 3.0, 2.5, 1.2, 115.0) for i in range(1, 5)]
        layout = [_layout_row(cargo, 1.0 + (i % 2) * 3.1, -4.8 + (i // 2) * 2.6, 0) for i, cargo in enumerate(cargos)]
        expected = {"local_load_violation_gt": 0}
    elif name == "tcg_violation":
        cargos = [_manual_cargo(f"C-{i:04d}", "STEEL_COIL", "P3", 3.0, 2.5, 1.2, 35.0) for i in range(1, 5)]
        layout = [_layout_row(cargo, 3.0 + i * 3.2, -4.8, 0) for i, cargo in enumerate(cargos)]
        expected = {"TCG_abs_error_gt": hold["max_tcg_error_m"]}
    elif name == "hatch_access_violation":
        p1 = _manual_cargo("C-0001", "MACHINERY_CASE", "P1", 3.0, 2.5, 1.2, 4.0)
        p2 = _manual_cargo("C-0002", "PIPE_BUNDLE", "P2", 8.0, 1.0, 1.0, 6.0)
        p3 = _manual_cargo("C-0003", "PIPE_BUNDLE", "P3", 8.0, 1.0, 1.0, 6.0)
        cargos = [p1, p2, p3]
        layout = [_layout_row(p1, 4, -1.2, 0), _layout_row(p2, 3, -3.0, 0), _layout_row(p3, 3, 1.7, 0)]
        expected = {"access_penalty_gt": 0}
    else:
        raise ValueError(f"Unknown micro case: {name}")

    metadata = {
        "dataset_id": name,
        "benchmark_family": "micro_cases",
        "scenario_type": name,
        "cargo_count": len(cargos),
        "cargo_mix": {label: round(sum(1 for item in cargos if item["cargo_type"] == label) / len(cargos), 4) for label in CARGO_TYPES},
        "port_mix": {label: round(sum(1 for item in cargos if item["discharge_port"] == label) / len(cargos), 4) for label in PORTS},
        "volume_pressure": round(sum(float(item["volume_m3"]) for item in cargos) / hold_volume(hold), 4),
        "weight_pressure": round(sum(float(item["weight_t"]) for item in cargos) / float(hold["max_load_t"]), 4),
        "random_seed": 0,
        "generator_version": GENERATOR_VERSION,
        "created_at": FIXED_CREATED_AT,
        "is_development": False,
        "is_validation": False,
        "is_test": False,
        "is_for_tuning": False,
        "is_for_validation": False,
        "is_for_final_test": False,
        "is_stress": False,
        "notes": "Hand-built unit case for constraint evaluator tests; not used for performance comparison.",
    }
    return {
        "cargo_items": cargos,
        "hold_config": hold,
        "zone_capacity": zones,
        "cargo_type_rules": deepcopy(CARGO_TYPE_RULES),
        "metadata": metadata,
        "generator_config": {"micro_case": name, "single_hold_only": True, "ports": PORTS, "cargo_types": CARGO_TYPES},
        "reference_layout": layout,
        "expected_metrics": expected,
    }


def parse_dataset_request(dataset: str, seed: int | None = None) -> tuple[str, dict[str, Any]]:
    cleaned = dataset.strip().replace("\\", "/").strip("/")
    if cleaned.startswith("SHB_3Cargo_"):
        tokens = cleaned.split("_")
        n = int(tokens[2].replace("N", ""))
        pressure = tokens[3]
        seed_token = next((token for token in tokens if token.startswith("seed")), None)
        parsed_seed = int(seed_token.replace("seed", "")) if seed_token else (seed or 1)
        cleaned = f"B_SHB_3Cargo_Main/N{n:03d}_{pressure}_balanced_balanced_ports_seed{parsed_seed:02d}"
    parts = cleaned.split("/")
    family = parts[0]
    if family.startswith("A_P1C012_3P_"):
        mapping = family.replace("A_P1C012_3P_", "")
        return f"development/{family}", {"kind": "A", "mapping": mapping, "seed": seed or 1, "dataset_id": family}
    if family == "B_SHB_3Cargo_Main":
        spec = parts[1] if len(parts) > 1 else "N030_normal_seed01"
        tokens = spec.split("_")
        n = int(tokens[0].replace("N", ""))
        pressure = next((name for name in PRESSURE_RANGES if name in spec), "normal")
        cargo_mix = next((name for name in sorted(CARGO_MIXES, key=len, reverse=True) if name in spec), "balanced")
        port_mix = next((name for name in sorted(PORT_MIXES, key=len, reverse=True) if name in spec), "balanced_ports")
        seed_token = next((token for token in tokens if token.startswith("seed")), None)
        parsed_seed = int(seed_token.replace("seed", "")) if seed_token else (seed or 1)
        path_name = f"N{n:03d}_{pressure}_{cargo_mix}_{port_mix}_seed{parsed_seed:02d}"
        split = split_for_main_seed(parsed_seed)
        return f"{split}/{family}/{path_name}", {
            "kind": "B",
            "n": n,
            "pressure": pressure,
            "cargo_mix_name": cargo_mix,
            "port_mix_name": port_mix,
            "seed": parsed_seed,
            "split": split,
            "dataset_id": f"{family}/{path_name}",
        }
    if family.startswith("C_Stress_"):
        spec = parts[1] if len(parts) > 1 else "N060_seed01"
        tokens = spec.split("_")
        n = int(tokens[0].replace("N", ""))
        seed_token = next((token for token in tokens if token.startswith("seed")), None)
        parsed_seed = int(seed_token.replace("seed", "")) if seed_token else (seed or 1)
        return f"stress/{family}/N{n:03d}_seed{parsed_seed:02d}", {"kind": "C", "stress_name": family, "n": n, "seed": parsed_seed}
    if family.startswith("D_ExactSmall_N"):
        n = int(family.replace("D_ExactSmall_N", ""))
        parsed_seed = seed or 1
        return f"exact_small/{family}/seed{parsed_seed:02d}", {"kind": "D", "n": n, "seed": parsed_seed}
    if family == "micro_cases":
        name = parts[1]
        return f"micro_cases/{name}", {"kind": "E", "name": name}
    raise ValueError(f"Unsupported dataset request: {dataset}")


def build_instance_from_request(params: dict[str, Any]) -> dict[str, Any]:
    kind = params["kind"]
    if kind == "A":
        return generate_literature_mapped(params["mapping"], params["seed"])
    if kind == "B":
        return generate_three_cargo_instance(
            dataset_id=params["dataset_id"],
            n=params["n"],
            seed=params["seed"],
            pressure=params["pressure"],
            cargo_mix_name=params["cargo_mix_name"],
            port_mix_name=params["port_mix_name"],
            split=params.get("split", "development"),
        )
    if kind == "C":
        return generate_stress_instance(params["stress_name"], params["n"], params["seed"])
    if kind == "D":
        return generate_exact_small(params["n"], params["seed"])
    if kind == "E":
        return generate_micro_case(params["name"])
    raise ValueError(f"Unsupported kind: {kind}")


def ensure_dataset(benchmarks_root: Path, dataset: str, seed: int | None = None) -> Path:
    relative, params = parse_dataset_request(dataset, seed)
    target = benchmarks_root / relative
    if not (target / "cargo_items.csv").exists():
        write_instance(target, build_instance_from_request(params))
    return target


def iter_full_main_requests() -> list[str]:
    requests: list[str] = []
    for n in MAIN_SIZES:
        for pressure in PRESSURE_RANGES:
            for cargo_mix in CARGO_MIXES:
                for port_mix in PORT_MIXES:
                    for seed in MAIN_SEEDS:
                        requests.append(f"B_SHB_3Cargo_Main/N{n:03d}_{pressure}_{cargo_mix}_{port_mix}_seed{seed:02d}")
    return requests


def iter_full_stress_requests() -> list[str]:
    requests: list[str] = []
    for stress_name in STRESS_SPECS:
        for n in STRESS_SIZES:
            for seed in STRESS_SEEDS:
                requests.append(f"{stress_name}/N{n:03d}_seed{seed:02d}")
    return requests


def iter_exact_small_requests() -> list[str]:
    return [f"D_ExactSmall_N{n:03d}" for n in EXACT_SMALL_SIZES]


def iter_micro_case_requests() -> list[str]:
    return [f"micro_cases/{name}" for name in MICRO_CASES]


def generate_full_benchmarks(benchmarks_root: Path, spec_path: str | Path | None = None) -> list[Path]:
    set_active_spec(spec_path)
    generated: list[Path] = []
    requests = [
        "A_P1C012_3P_Time",
        "A_P1C012_3P_Balanced",
        *iter_full_main_requests(),
        *iter_full_stress_requests(),
        *iter_exact_small_requests(),
        *iter_micro_case_requests(),
    ]
    for request in requests:
        relative, params = parse_dataset_request(request)
        target = benchmarks_root / relative
        write_instance(target, build_instance_from_request(params))
        generated.append(target)
    return generated


def generate_required_smoke_benchmarks(benchmarks_root: Path, spec_path: str | Path | None = None) -> list[Path]:
    set_active_spec(spec_path)
    generated: list[Path] = []
    requests = [
        "A_P1C012_3P_Time",
        "A_P1C012_3P_Balanced",
        "B_SHB_3Cargo_Main/N030_normal_seed01",
        "B_SHB_3Cargo_Main/N060_normal_seed01",
        "B_SHB_3Cargo_Main/N100_normal_seed01",
        "B_SHB_3Cargo_Main/N150_normal_seed01",
        "B_SHB_3Cargo_Main/N200_normal_seed01",
        "C_Stress_PortConflict/N060_seed01",
        "C_Stress_PortConflict/N100_seed01",
        "C_Stress_HeavyCenter/N060_seed01",
        "C_Stress_HeavyCenter/N100_seed01",
        "C_Stress_LongCargo/N060_seed01",
        "C_Stress_LongCargo/N100_seed01",
        "C_Stress_FragileMix/N060_seed01",
        "C_Stress_FragileMix/N100_seed01",
        "C_Stress_HatchAccess/N060_seed01",
        "C_Stress_HatchAccess/N100_seed01",
        "D_ExactSmall_N008",
        "D_ExactSmall_N012",
        "D_ExactSmall_N015",
        "D_ExactSmall_N020",
    ]
    for request in requests:
        generated.append(ensure_dataset(benchmarks_root, request))
    for name in MICRO_CASES:
        generated.append(ensure_dataset(benchmarks_root, f"micro_cases/{name}"))
    return generated
