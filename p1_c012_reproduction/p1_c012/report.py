from __future__ import annotations

import json
from pathlib import Path

from .packing import PlacementSolution


def solution_payload(solution: PlacementSolution) -> dict:
    return {
        "paper": "P1-C012",
        "hold": {
            "length": solution.hold.length,
            "width": solution.hold.width,
            "height": solution.hold.height,
            "max_weight": solution.hold.max_weight,
            "volume": solution.hold.volume,
        },
        "objective": solution.objective,
        "loaded_count": solution.loaded_count,
        "loaded_volume": solution.loaded_volume,
        "loaded_weight": solution.loaded_weight,
        "utilization": solution.utilization,
        "reloading_total": solution.reloading_total,
        "reloading_by_port": solution.reloading.by_port,
        "placements": solution.placements,
    }


def write_solution_report(solution: PlacementSolution, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(solution_payload(solution), ensure_ascii=False, indent=2), encoding="utf-8")

