import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from map_model import (
    DEFAULT_SCREEN_NAME,
    EMPTY_WORLD_CELL,
    MAX_SCREENS,
    SCREEN_MAX_HEIGHT,
    SCREEN_MAX_WIDTH,
    WORLD_MAX_HEIGHT,
    WORLD_MAX_WIDTH,
    empty_screen,
    empty_world,
    screen_name_for_index,
    unused_screen_name,
    validate_link,
    validate_screen,
    validate_screen_dimensions,
    validate_screens,
    validate_unique_screen_name,
    validate_world,
)


def _link(**overrides):
    link = {"from": "A", "to": "B", "type": "door", "position": 0}
    link.update(overrides)
    return link


class TestScreen(unittest.TestCase):
    def test_full_display_is_4x3_supertiles(self):
        self.assertEqual((SCREEN_MAX_WIDTH, SCREEN_MAX_HEIGHT), (4, 3))

    def test_empty_screen_defaults(self):
        screen = empty_screen()
        self.assertEqual(screen["name"], DEFAULT_SCREEN_NAME)
        self.assertEqual((screen["width"], screen["height"]), (4, 3))
        self.assertEqual(screen["cells"], [0] * 12)
        self.assertIs(validate_screen(screen), screen)

    def test_dimensions_reject_larger_than_display(self):
        validate_screen_dimensions(4, 3)
        with self.assertRaises(ValueError):
            validate_screen_dimensions(5, 3)
        with self.assertRaises(ValueError):
            validate_screen_dimensions(4, 4)
        with self.assertRaises(ValueError):
            validate_screen_dimensions(0, 1)
        with self.assertRaises(ValueError):
            validate_screen_dimensions(True, 1)

    def test_validate_screen_rejects_bad_cells(self):
        screen = empty_screen(width=2, height=1)
        screen["cells"] = [0]
        with self.assertRaises(ValueError):
            validate_screen(screen)
        screen["cells"] = [0, 256]
        with self.assertRaises(ValueError):
            validate_screen(screen)

    def test_validate_screen_bounds_by_supertile_count(self):
        screen = empty_screen(width=2, height=1)
        screen["cells"] = [0, 2]
        validate_screen(screen, supertile_count=3)
        with self.assertRaises(ValueError):
            validate_screen(screen, supertile_count=2)

    def test_screen_names(self):
        self.assertEqual(screen_name_for_index(0), "SCREEN00")
        self.assertEqual(screen_name_for_index(255), "SCREENFF")
        screens = [empty_screen("SCREEN00"), empty_screen("SCREEN02")]
        self.assertEqual(unused_screen_name(screens), "SCREEN01")
        with self.assertRaises(ValueError):
            validate_unique_screen_name(" SCREEN02 ", screens)
        self.assertEqual(validate_unique_screen_name("SCREEN02", screens, skip_index=1), "SCREEN02")

    def test_validate_screens_rejects_duplicates_and_overflow(self):
        with self.assertRaises(ValueError):
            validate_screens([empty_screen("A"), empty_screen("A")])
        too_many = [empty_screen(screen_name_for_index(i % MAX_SCREENS) + str(i)) for i in range(MAX_SCREENS + 1)]
        with self.assertRaises(ValueError):
            validate_screens(too_many)


class TestWorld(unittest.TestCase):
    def setUp(self):
        self.screens = [empty_screen("A"), empty_screen("B", width=2, height=1)]

    def test_empty_world_defaults(self):
        world = empty_world()
        self.assertEqual(world["cells"], [EMPTY_WORLD_CELL])
        self.assertEqual(world["links"], [])
        self.assertIs(validate_world(world, []), world)

    def test_world_dimension_limits(self):
        empty_world(WORLD_MAX_WIDTH, WORLD_MAX_HEIGHT)
        with self.assertRaises(ValueError):
            empty_world(WORLD_MAX_WIDTH + 1, 1)

    def test_world_cells_reference_screens(self):
        world = empty_world(2, 1)
        world["cells"] = [0, 1]
        validate_world(world, self.screens)
        world["cells"] = [0, 2]
        with self.assertRaises(ValueError):
            validate_world(world, self.screens)

    def test_validate_link(self):
        validate_link(_link(), self.screens)
        validate_link(_link(type="edge", position=11), self.screens)
        for bad in (
            _link(to="MISSING"),
            _link(**{"from": "MISSING"}),
            _link(type="portal"),
            _link(position=12),
            _link(position=-1),
            _link(**{"from": "B", "to": "A", "position": 2}),
        ):
            with self.assertRaises(ValueError):
                validate_link(bad, self.screens)

    def test_world_validates_links(self):
        world = empty_world()
        world["links"] = [_link(type="stairs")]
        validate_world(world, self.screens)
        world["links"] = [_link(to="MISSING")]
        with self.assertRaises(ValueError):
            validate_world(world, self.screens)


if __name__ == "__main__":
    unittest.main()
