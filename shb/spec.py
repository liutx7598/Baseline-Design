from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

DEFAULT_SPEC_PATH = Path("config/benchmark_spec_standard.yaml")
_ACTIVE_SPEC_PATH: Path = DEFAULT_SPEC_PATH
_SPEC_CACHE: dict[Path, dict[str, Any]] = {}


def set_active_spec(path: str | Path | None) -> None:
    global _ACTIVE_SPEC_PATH
    if path is not None:
        _ACTIVE_SPEC_PATH = Path(path)


def active_spec_path() -> Path:
    return _ACTIVE_SPEC_PATH


def load_benchmark_spec(path: str | Path | None = None) -> dict[str, Any]:
    spec_path = Path(path) if path is not None else _ACTIVE_SPEC_PATH
    if not spec_path.is_absolute():
        spec_path = Path.cwd() / spec_path
    spec_path = spec_path.resolve()
    if spec_path not in _SPEC_CACHE:
        with spec_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        data["_spec_path"] = str(spec_path)
        data["cargo_parameter_ranges"] = _normalize_ranges(data.get("cargo_parameter_ranges", {}))
        _SPEC_CACHE[spec_path] = data
    return deepcopy(_SPEC_CACHE[spec_path])


def cargo_parameter_ranges(path: str | Path | None = None) -> dict[str, dict[str, tuple[float, float]]]:
    return load_benchmark_spec(path)["cargo_parameter_ranges"]


def _normalize_ranges(raw: dict[str, Any]) -> dict[str, dict[str, tuple[float, float]]]:
    normalized: dict[str, dict[str, tuple[float, float]]] = {}
    for cargo_type, columns in raw.items():
        normalized[cargo_type] = {}
        for column, bounds in columns.items():
            lower, upper = bounds
            normalized[cargo_type][column] = (float(lower), float(upper))
    return normalized
