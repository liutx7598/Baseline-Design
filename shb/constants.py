from __future__ import annotations

from .spec import cargo_parameter_ranges

LAYOUT_COLUMNS = [
    "cargo_id",
    "cargo_type",
    "discharge_port",
    "loaded",
    "x_m",
    "y_m",
    "z_m",
    "length_m",
    "width_m",
    "height_m",
    "weight_t",
    "orientation_deg",
    "layer",
    "below_cargo_id",
    "above_cargo_id",
    "risk_flags",
]

CARGO_COLUMNS = [
    "cargo_id",
    "cargo_type",
    "discharge_port",
    "length_m",
    "width_m",
    "height_m",
    "weight_t",
    "volume_m3",
    "stackable",
    "max_stack_layers",
    "max_top_load_t",
    "fragile",
    "heavy",
    "allowed_orientations",
    "preferred_orientation",
    "priority",
    "lashing_required",
]

WARNING_COLUMNS = [
    "warning_id",
    "cargo_id",
    "warning_type",
    "severity",
    "message",
    "suggested_action",
]

METRIC_KEYS = [
    "algorithm",
    "dataset_id",
    "algorithm_category",
    "seed",
    "random_seed",
    "status",
    "budget_type",
    "eval_budget",
    "loaded_count",
    "total_count",
    "loaded_ratio",
    "loaded_volume_m3",
    "volume_utilization",
    "loaded_weight_t",
    "weight_utilization",
    "total_reloading_operations",
    "reloading_operations_per_port",
    "reloading_P1",
    "reloading_P2",
    "reloading_P3",
    "blocking_graph_edges",
    "average_blocking_depth",
    "max_blocking_depth",
    "hard_violation_count",
    "support_ratio",
    "unsupported_count",
    "heavy_over_fragile_count",
    "stack_pressure_violation_count",
    "local_load_violation_count",
    "TCG_abs_error",
    "LCG_abs_error",
    "max_stage_TCG_error",
    "max_stage_LCG_error",
    "runtime_seconds",
    "decoder_evaluation_count",
    "decoder_evaluations",
    "objective_value",
    "is_hard_feasible",
    "best_known_objective",
    "algorithm_objective",
    "optimality_gap",
    "solver_status",
]

PORTS = ["P1", "P2", "P3"]
PORT_RANK = {"P1": 1, "P2": 2, "P3": 3}
CARGO_TYPES = ["STEEL_COIL", "PIPE_BUNDLE", "MACHINERY_CASE"]

CARGO_PARAMETER_RANGES = cargo_parameter_ranges()

EXTERNAL_BASELINES = [
    "P1-C012-GA-3P",
    "P1-C012-GA",
    "VolumeOnly-GA",
    "IndustrialRule",
    "FFD-PortAware",
    "GRASP-Only",
    "ALNS-Only",
]

ABLATION_VARIANTS = [
    "GA-OriginalDecoder",
    "GA-SCF",
    "GA-SCF-Blocking",
    "GA-SCF-Blocking-Safety",
]

PROPOSED_ALGORITHMS = ["FullProposed"]
EXACT_SMALL_ALGORITHMS = ["ExactSmall"]

ALGORITHM_ALIASES = {
    "P1-C012-GA-3P": "P1-C012-GA",
}

ALGORITHM_CATEGORIES = {
    "P1-C012-GA-3P": "external_baseline",
    "P1-C012-GA": "external_baseline",
    "VolumeOnly-GA": "external_baseline",
    "IndustrialRule": "external_baseline",
    "FFD-PortAware": "external_baseline",
    "GRASP-Only": "external_baseline",
    "ALNS-Only": "external_baseline",
    "GA-OriginalDecoder": "ablation_variant",
    "GA-SCF": "ablation_variant",
    "GA-SCF-Blocking": "ablation_variant",
    "GA-SCF-Blocking-Safety": "ablation_variant",
    "FullProposed": "proposed",
    "ExactSmall": "exact_small",
}


def canonical_algorithm(algorithm: str) -> str:
    return ALGORITHM_ALIASES.get(algorithm, algorithm)


def algorithm_category(algorithm: str) -> str:
    return ALGORITHM_CATEGORIES.get(algorithm, "unknown")


def algorithm_feature_flags(algorithm: str) -> dict[str, bool]:
    canonical = canonical_algorithm(algorithm)
    return {
        "uses_ga": canonical in {"P1-C012-GA", "VolumeOnly-GA", "GA-OriginalDecoder", "GA-SCF", "GA-SCF-Blocking", "GA-SCF-Blocking-Safety", "FullProposed"},
        "uses_scf": canonical in {"GA-SCF", "GA-SCF-Blocking", "GA-SCF-Blocking-Safety", "FullProposed"},
        "uses_blocking_graph": canonical in {"GA-SCF-Blocking", "GA-SCF-Blocking-Safety", "FullProposed"},
        "uses_safety_evaluator": canonical in {"GA-SCF-Blocking-Safety", "FullProposed"},
        "uses_local_repair": canonical == "FullProposed",
    }

CARGO_TYPE_RULES = {
    "STEEL_COIL": {
        "heavy": True,
        "fragile": False,
        "stackable": False,
        "max_stack_layers": 1,
        "max_top_load_t": 0.0,
        "can_be_loaded_above": False,
        "can_load_on_top_of": ["FLOOR"],
        "preferred_layer": "bottom",
        "preferred_orientation": "any",
    },
    "PIPE_BUNDLE": {
        "heavy": False,
        "fragile": False,
        "stackable": True,
        "max_stack_layers": 3,
        "max_top_load_t": 20.0,
        "can_be_loaded_above": True,
        "can_load_on_top_of": ["FLOOR", "PIPE_BUNDLE"],
        "preferred_layer": "any",
        "preferred_orientation": "along_x",
    },
    "MACHINERY_CASE": {
        "heavy": False,
        "fragile": True,
        "stackable": True,
        "max_stack_layers": 2,
        "max_top_load_t": 3.0,
        "can_be_loaded_above": True,
        "can_load_on_top_of": ["FLOOR", "MACHINERY_CASE"],
        "preferred_layer": "any",
        "preferred_orientation": "any",
    },
}

DEFAULT_HOLD_CONFIG = {
    "hold_id": "HOLD_01",
    "hold_length_m": 60.0,
    "hold_width_m": 12.0,
    "hold_height_m": 8.0,
    "max_load_t": 2000.0,
    "target_lcg_m": 30.0,
    "target_tcg_m": 0.0,
    "max_lcg_error_m": 5.0,
    "max_tcg_error_m": 0.8,
    "hatch_x_min": 20.0,
    "hatch_x_max": 40.0,
    "hatch_y_min": -6.0,
    "hatch_y_max": 6.0,
}

GENERATOR_VERSION = "shb-benchmark-generator-0.1.0"
FIXED_CREATED_AT = "2026-06-17T00:00:00Z"
