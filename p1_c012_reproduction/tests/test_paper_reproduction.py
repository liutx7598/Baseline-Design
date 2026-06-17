import json
import tempfile
import unittest
from pathlib import Path

from p1_c012.data import expand_paper_cargoes, paper_cargo_types, paper_hold, paper_unloading_plan
from p1_c012.ga import GeneticAlgorithm, GeneticParameters
from p1_c012.packing import count_reloading_operations, place_sequence, validate_placements
from p1_c012.report import write_solution_report


class PaperEnvironmentTest(unittest.TestCase):
    def test_paper_environment_matches_reported_volume_and_port_totals(self):
        hold = paper_hold()
        cargo_types = paper_cargo_types()
        unloading_plan = paper_unloading_plan()
        cargoes = expand_paper_cargoes(cargo_types, unloading_plan)

        self.assertEqual((hold.length, hold.width, hold.height), (2600, 1800, 800))
        self.assertEqual(hold.volume, 3_744_000_000)
        self.assertEqual(hold.max_weight, 1_747_200)
        self.assertEqual(sum(c.quantity for c in cargo_types), 100)
        self.assertEqual(sum(c.volume * c.quantity for c in cargo_types), 3_556_875_000)
        self.assertEqual([sum(row[port] for row in unloading_plan.values()) for port in range(1, 9)], [9, 10, 12, 12, 12, 15, 14, 16])
        self.assertEqual(len(cargoes), 100)


class ReloadingTest(unittest.TestCase):
    def test_later_port_cargo_above_early_port_cargo_counts_as_reloading(self):
        placements = [
            {
                "piece_id": "early-bottom",
                "cargo_type": 1,
                "port": 1,
                "x": 0,
                "y": 0,
                "z": 0,
                "length": 10,
                "width": 10,
                "height": 10,
                "weight": 1,
            },
            {
                "piece_id": "late-top",
                "cargo_type": 2,
                "port": 2,
                "x": 0,
                "y": 0,
                "z": 10,
                "length": 10,
                "width": 10,
                "height": 10,
                "weight": 1,
            },
        ]

        result = count_reloading_operations(placements, port_count=2)

        self.assertEqual(result.by_port, {1: 1, 2: 0})
        self.assertEqual(result.total, 1)

    def test_same_port_cargo_does_not_create_reloading(self):
        placements = [
            {
                "piece_id": "bottom",
                "cargo_type": 1,
                "port": 1,
                "x": 0,
                "y": 0,
                "z": 0,
                "length": 10,
                "width": 10,
                "height": 10,
                "weight": 1,
            },
            {
                "piece_id": "same-port-top",
                "cargo_type": 2,
                "port": 1,
                "x": 0,
                "y": 0,
                "z": 10,
                "length": 10,
                "width": 10,
                "height": 10,
                "weight": 1,
            },
        ]

        result = count_reloading_operations(placements, port_count=2)

        self.assertEqual(result.total, 0)


class PlacementTest(unittest.TestCase):
    def test_place_sequence_returns_valid_non_overlapping_paper_hold_solution(self):
        cargoes = expand_paper_cargoes(paper_cargo_types(), paper_unloading_plan())
        sequence = sorted(cargoes, key=lambda cargo: (-cargo.volume, -cargo.port, cargo.piece_id))

        solution = place_sequence(sequence, paper_hold())

        validation = validate_placements(solution.placements, paper_hold())
        self.assertTrue(validation.valid, validation.errors)
        self.assertGreaterEqual(solution.loaded_volume, 3_000_000_000)
        self.assertGreaterEqual(solution.loaded_count, 85)


class GeneticAlgorithmTest(unittest.TestCase):
    def test_short_ga_run_produces_valid_reportable_solution(self):
        params = GeneticParameters(population_size=10, generations=4, seed=2022)
        runner = GeneticAlgorithm(paper_hold(), expand_paper_cargoes(paper_cargo_types(), paper_unloading_plan()), params)

        solution = runner.run()

        validation = validate_placements(solution.placements, paper_hold())
        self.assertTrue(validation.valid, validation.errors)
        self.assertGreater(solution.objective, 0)
        self.assertGreater(solution.loaded_count, 0)

        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "solution.json"
            write_solution_report(solution, out_path)
            payload = json.loads(out_path.read_text(encoding="utf-8"))

        self.assertEqual(payload["paper"], "P1-C012")
        self.assertIn("reloading_by_port", payload)
        self.assertEqual(len(payload["placements"]), solution.loaded_count)


if __name__ == "__main__":
    unittest.main()
