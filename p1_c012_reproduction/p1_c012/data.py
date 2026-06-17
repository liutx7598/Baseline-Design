from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Hold:
    length: int
    width: int
    height: int
    max_weight: int

    @property
    def volume(self) -> int:
        return self.length * self.width * self.height


@dataclass(frozen=True)
class CargoType:
    cargo_type: int
    quantity: int
    length: int
    width: int
    height: int
    weight: int

    @property
    def volume(self) -> int:
        return self.length * self.width * self.height


@dataclass(frozen=True)
class CargoPiece:
    piece_id: str
    cargo_type: int
    port: int
    length: int
    width: int
    height: int
    weight: int

    @property
    def volume(self) -> int:
        return self.length * self.width * self.height


def paper_hold() -> Hold:
    # P1-C012 Table 1 text extraction may show 1400 width, but the reported
    # alpha=1/37440000 and 86.99% utilization require 2600*1800*800.
    return Hold(length=2600, width=1800, height=800, max_weight=1_747_200)


def paper_cargo_types() -> list[CargoType]:
    return [
        CargoType(1, 12, 400, 300, 200, 21_600),
        CargoType(2, 13, 500, 375, 250, 28_125),
        CargoType(3, 8, 800, 600, 400, 115_200),
        CargoType(4, 18, 300, 200, 100, 3_600),
        CargoType(5, 23, 200, 150, 100, 1_800),
        CargoType(6, 12, 500, 400, 300, 36_000),
        CargoType(7, 11, 1500, 100, 50, 450),
        CargoType(8, 3, 600, 400, 200, 28_800),
    ]


def paper_unloading_plan() -> dict[int, dict[int, int]]:
    rows = {
        1: [0, 0, 2, 2, 2, 2, 2, 2],
        2: [0, 0, 2, 2, 2, 2, 2, 3],
        3: [0, 0, 0, 1, 1, 2, 2, 2],
        4: [3, 3, 2, 2, 2, 2, 2, 2],
        5: [3, 4, 2, 2, 2, 3, 3, 4],
        6: [0, 0, 2, 2, 2, 2, 2, 2],
        7: [3, 3, 2, 1, 1, 1, 0, 0],
        8: [0, 0, 0, 0, 0, 1, 1, 1],
    }
    return {cargo_type: {port + 1: qty for port, qty in enumerate(port_counts)} for cargo_type, port_counts in rows.items()}


def expand_paper_cargoes(cargo_types: list[CargoType], unloading_plan: dict[int, dict[int, int]]) -> list[CargoPiece]:
    by_type = {cargo.cargo_type: cargo for cargo in cargo_types}
    pieces: list[CargoPiece] = []
    for cargo_type in sorted(by_type):
        cargo = by_type[cargo_type]
        index = 1
        for port in range(1, 9):
            for _ in range(unloading_plan[cargo_type][port]):
                pieces.append(
                    CargoPiece(
                        piece_id=f"T{cargo_type:02d}-P{port}-{index:03d}",
                        cargo_type=cargo_type,
                        port=port,
                        length=cargo.length,
                        width=cargo.width,
                        height=cargo.height,
                        weight=cargo.weight,
                    )
                )
                index += 1
    return pieces

