import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from map_model import (
    DEFAULT_SCREEN_NAME,
    EMPTY_SCREEN_CELL,
    EMPTY_WORLD_CELL,
    MAX_SCREENS,
    SCREEN_MAX_HEIGHT,
    SCREEN_MAX_WIDTH,
    WORLD_MAX_HEIGHT,
    WORLD_MAX_WIDTH,
    empty_screen,
    empty_world,
    links_dropped_by_screen_resize,
    links_for_screen,
    links_from_screen_cell,
    make_link,
    remap_links_for_resized_screen,
    validate_new_link,
    place_world_screen,
    remap_world_for_removed_screen,
    rename_screen_in_links,
    resize_world,
    world_cell_of_screen,
    remap_screens_for_removed_supertile,
    resize_screen,
    screen_name_for_index,
    set_screen_cell,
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
        self.assertEqual(screen["cells"], [EMPTY_SCREEN_CELL] * 12)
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

    def test_empty_cells_are_valid_with_no_supertiles(self):
        validate_screen(empty_screen(), supertile_count=0)

    def test_set_screen_cell(self):
        screen = empty_screen(width=2, height=1)
        set_screen_cell(screen, 1, 4, supertile_count=5)
        self.assertEqual(screen["cells"], [EMPTY_SCREEN_CELL, 4])
        set_screen_cell(screen, 1, EMPTY_SCREEN_CELL, supertile_count=5)
        self.assertEqual(screen["cells"], [EMPTY_SCREEN_CELL] * 2)
        with self.assertRaises(ValueError):
            set_screen_cell(screen, 0, 5, supertile_count=5)
        with self.assertRaises(IndexError):
            set_screen_cell(screen, 2, 0)

    def test_resize_screen_keeps_overlap(self):
        screen = empty_screen(width=2, height=2)
        screen["cells"] = [0, 1, 2, 3]
        resize_screen(screen, 3, 1)
        self.assertEqual(screen["cells"], [0, 1, EMPTY_SCREEN_CELL])
        with self.assertRaises(ValueError):
            resize_screen(screen, 5, 1)
        self.assertEqual(screen["width"], 3)

    def test_remap_screens_for_removed_supertile(self):
        a = empty_screen("A", width=4, height=1)
        a["cells"] = [0, 1, 2, EMPTY_SCREEN_CELL]
        b = empty_screen("B", width=1, height=1)
        b["cells"] = [0]
        changed = remap_screens_for_removed_supertile([a, b], 1)
        self.assertEqual(changed, [0])
        self.assertEqual(a["cells"], [0, EMPTY_SCREEN_CELL, 1, EMPTY_SCREEN_CELL])
        self.assertEqual(b["cells"], [0])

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

    def test_resize_world_keeps_overlap(self):
        world = empty_world(2, 2)
        world["cells"] = [0, 1, EMPTY_WORLD_CELL, EMPTY_WORLD_CELL]
        resize_world(world, 3, 1)
        self.assertEqual(world["cells"], [0, 1, EMPTY_WORLD_CELL])
        with self.assertRaises(ValueError):
            resize_world(world, 17, 1)

    def test_place_world_screen_moves_existing_placement(self):
        world = empty_world(3, 1)
        self.assertTrue(place_world_screen(world, 0, 1, 2))
        self.assertTrue(place_world_screen(world, 2, 1, 2))
        self.assertEqual(world["cells"], [EMPTY_WORLD_CELL, EMPTY_WORLD_CELL, 1])
        self.assertFalse(place_world_screen(world, 2, 1, 2))
        self.assertEqual(world_cell_of_screen(world, 1), 2)
        self.assertIsNone(world_cell_of_screen(world, 0))
        self.assertTrue(place_world_screen(world, 2, EMPTY_WORLD_CELL, 2))
        with self.assertRaises(ValueError):
            place_world_screen(world, 0, 2, 2)
        with self.assertRaises(IndexError):
            place_world_screen(world, 3, 0, 2)

    def test_remap_world_for_removed_screen(self):
        world = empty_world(3, 1)
        world["cells"] = [0, 1, 2]
        world["links"] = [_link(), _link(**{"from": "B", "to": "C"}), _link(to="C")]
        remap_world_for_removed_screen(world, 1, "B")
        self.assertEqual(world["cells"], [0, EMPTY_WORLD_CELL, 1])
        self.assertEqual(world["links"], [_link(to="C")])

    def test_rename_screen_in_links(self):
        world = empty_world()
        world["links"] = [_link(), _link(**{"from": "B", "to": "B"})]
        rename_screen_in_links(world, "B", "Z")
        self.assertEqual([(l["from"], l["to"]) for l in world["links"]], [("A", "Z"), ("Z", "Z")])
        self.assertEqual(len(links_for_screen(world, "Z")), 2)
        self.assertEqual(len(links_for_screen(world, "A")), 1)

    def test_validate_new_link_rejects_second_link_from_same_cell(self):
        links = [_link(position=3)]
        validate_new_link(_link(position=4), self.screens, links)
        with self.assertRaises(ValueError):
            validate_new_link(_link(position=3, to="A"), self.screens, links)
        validate_new_link(_link(position=3, to="A"), self.screens, links, skip_index=0)
        with self.assertRaises(ValueError):
            validate_new_link(_link(type="warp"), self.screens, [])

    def test_remap_links_for_resized_screen(self):
        world = empty_world()
        world["links"] = [
            make_link("A", "B", "door", 5),   # col 1, row 1 of 4-wide
            make_link("A", "B", "edge", 3),   # col 3, row 0
            make_link("B", "A", "stairs", 1),
        ]
        self.assertEqual(len(links_dropped_by_screen_resize(world, "A", 4, 3, 3)), 1)
        dropped = remap_links_for_resized_screen(world, "A", 4, 3, 3)
        self.assertEqual([l["position"] for l in dropped], [3])
        self.assertEqual(world["links"][0]["position"], 4)  # col 1, row 1 of 3-wide
        self.assertEqual(world["links"][1], make_link("B", "A", "stairs", 1))
        self.assertEqual(links_from_screen_cell(world, "A", 4), [world["links"][0]])

    def test_world_validates_links(self):
        world = empty_world()
        world["links"] = [_link(type="stairs")]
        validate_world(world, self.screens)
        world["links"] = [_link(to="MISSING")]
        with self.assertRaises(ValueError):
            validate_world(world, self.screens)


if __name__ == "__main__":
    unittest.main()
