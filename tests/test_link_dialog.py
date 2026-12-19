import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from link_dialog import cell_col_row, link_summary
from map_model import empty_screen, make_link


class TestLinkSummary(unittest.TestCase):
    def setUp(self):
        self.screens = [empty_screen("TOWN"), empty_screen("CAVE", width=2, height=2)]

    def test_cell_col_row(self):
        self.assertEqual(cell_col_row(5, 4), (1, 1))
        self.assertEqual(cell_col_row(3, 2), (1, 1))

    def test_summary_perspectives(self):
        link = make_link("TOWN", "CAVE", "door", 6)
        self.assertEqual(link_summary(link, self.screens, "TOWN"), "→ CAVE  door @ (2, 1)")
        self.assertEqual(link_summary(link, self.screens, "CAVE"), "← TOWN  door @ (2, 1)")
        self.assertEqual(link_summary(link, self.screens), "TOWN → CAVE  door @ (2, 1)")

    def test_summary_self_link_and_missing_source(self):
        loop = make_link("CAVE", "CAVE", "stairs", 3)
        self.assertEqual(link_summary(loop, self.screens, "CAVE"), "↻ CAVE  stairs @ (1, 1)")
        orphan = make_link("GONE", "CAVE", "edge", 2)
        self.assertEqual(link_summary(orphan, self.screens), "GONE → CAVE  edge @ cell 2")


if __name__ == "__main__":
    unittest.main()
