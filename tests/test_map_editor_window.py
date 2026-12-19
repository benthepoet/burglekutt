import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from map_editor_window import dropped_cells_on_resize, screen_cell_at
from map_model import EMPTY_SCREEN_CELL, empty_screen
from supertile_picker import PICKER_CELL_GAP, picker_index_at


class TestScreenGeometry(unittest.TestCase):
    def test_screen_cell_at(self):
        cell = 64 * 2
        self.assertEqual(screen_cell_at(0, 0, 4, 3, 2), 0)
        self.assertEqual(screen_cell_at(cell, 0, 4, 3, 2), 1)
        self.assertEqual(screen_cell_at(cell * 3 + 5, cell * 2 + 5, 4, 3, 2), 11)
        self.assertIsNone(screen_cell_at(cell * 4, 0, 4, 3, 2))
        self.assertIsNone(screen_cell_at(0, cell * 3, 4, 3, 2))
        self.assertIsNone(screen_cell_at(-1, 0, 4, 3, 2))

    def test_dropped_cells_on_resize(self):
        screen = empty_screen(width=4, height=3)
        screen["cells"][3] = 0  # col 3, row 0
        screen["cells"][8] = 1  # col 0, row 2
        self.assertEqual(dropped_cells_on_resize(screen, 4, 3), 0)
        self.assertEqual(dropped_cells_on_resize(screen, 3, 3), 1)
        self.assertEqual(dropped_cells_on_resize(screen, 3, 2), 2)
        screen["cells"] = [EMPTY_SCREEN_CELL] * 12
        self.assertEqual(dropped_cells_on_resize(screen, 1, 1), 0)


class TestSupertilePickerGeometry(unittest.TestCase):
    def test_picker_index_at(self):
        stride = 64 + PICKER_CELL_GAP
        self.assertEqual(picker_index_at(0, 0, 10), 0)
        self.assertEqual(picker_index_at(stride, 0, 10), 1)
        self.assertEqual(picker_index_at(0, stride, 10), 8)
        self.assertIsNone(picker_index_at(64, 0, 10))  # in the gap
        self.assertIsNone(picker_index_at(stride * 2, stride, 10))  # index 10
        self.assertIsNone(picker_index_at(0, 0, 0))


if __name__ == "__main__":
    unittest.main()
