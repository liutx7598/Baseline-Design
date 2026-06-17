import unittest

from experiments.reproduce_general_cargo_3d_ga.src.geometry import (
    boxes_overlap,
    inside_hold,
    rotate_horizontal,
)


class GeometryTest(unittest.TestCase):
    def test_boxes_overlap_when_all_three_axes_intersect(self):
        first = {"x": 0, "y": 0, "z": 0, "length": 10, "width": 10, "height": 10}
        second = {"x": 5, "y": 5, "z": 5, "length": 10, "width": 10, "height": 10}
        self.assertTrue(boxes_overlap(first, second))

    def test_boxes_do_not_overlap_when_touching_face_only(self):
        first = {"x": 0, "y": 0, "z": 0, "length": 10, "width": 10, "height": 10}
        second = {"x": 10, "y": 0, "z": 0, "length": 10, "width": 10, "height": 10}
        self.assertFalse(boxes_overlap(first, second))

    def test_inside_hold_rejects_out_of_bounds_box(self):
        hold = {"length": 20, "width": 20, "height": 20}
        box = {"x": 12, "y": 0, "z": 0, "length": 10, "width": 10, "height": 10}
        self.assertFalse(inside_hold(box, hold))

    def test_rotate_horizontal_swaps_length_and_width_only(self):
        cargo = {"length": 400, "width": 300, "height": 200}
        rotated = rotate_horizontal(cargo)
        self.assertEqual((rotated["length"], rotated["width"], rotated["height"]), (300, 400, 200))


if __name__ == "__main__":
    unittest.main()
