import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from project import Project
from project_io import (
    PROJECT_VERSION,
    load_project,
    parse_project_dict,
    project_to_dict,
    save_project,
)
from map_model import EMPTY_SCREEN_CELL, EMPTY_WORLD_CELL
from tile_model import TILE_COUNT, tile_name_for_index


class TestProjectIO(unittest.TestCase):
    def test_round_trip_dict(self):
        project = Project()
        project.set_pixel(0, 0, 1)
        project.metatiles[0]["flags"] = 0x05
        project.add_supertile()

        data = project_to_dict(project)
        self.assertEqual(data["version"], PROJECT_VERSION)
        self.assertEqual(len(data["tiles"]), TILE_COUNT)

        restored = Project()
        restored.load_from_dict(parse_project_dict(data))
        self.assertEqual(
            restored.get_active_tile()["pattern"][0][0],
            project.get_active_tile()["pattern"][0][0],
        )
        self.assertEqual(restored.metatiles[0]["flags"], 0x05)
        self.assertEqual(len(restored.supertiles), 1)
        self.assertIn("tile_images", data)
        self.assertEqual(restored.tile_images[0]["name"], project.tile_images[0]["name"])

    def test_save_and_load_file(self):
        project = Project()
        project.tiles[2]["name"] = "WALL"
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "test.json")
            save_project(path, project)
            data = load_project(path)
            self.assertEqual(data["tiles"][2]["name"], "WALL")

    def test_load_pads_missing_tiles(self):
        data = parse_project_dict({"version": 1, "tiles": []})
        self.assertEqual(len(data["tiles"]), TILE_COUNT)
        self.assertEqual(data["tiles"][0]["name"], tile_name_for_index(0))

    def test_v1_project_loads_without_tile_images(self):
        data = parse_project_dict({"version": 1, "tiles": []})
        self.assertEqual(data["tile_images"], [])
        restored = Project()
        restored.load_from_dict(data)
        self.assertEqual(len(restored.tile_images), 1)
        self.assertEqual(restored.tile_images[0]["name"], "IMG00")

    def test_round_trip_tile_image(self):
        project = Project()
        project.add_tile_image("TITLE", 4, 2)
        project.get_active_tile_image()["cells"][1] = 3
        restored = Project()
        restored.load_from_dict(parse_project_dict(project_to_dict(project)))
        self.assertEqual(len(restored.tile_images), 2)
        self.assertEqual(restored.tile_images[1]["name"], "TITLE")
        self.assertEqual(restored.tile_images[1]["cells"][1], 3)

    def test_v2_project_loads_with_default_screen_and_world(self):
        data = parse_project_dict({"version": 2, "tiles": [], "tile_images": []})
        self.assertEqual(data["screens"], [])
        restored = Project()
        restored.load_from_dict(data)
        self.assertEqual(len(restored.screens), 1)
        self.assertEqual(restored.screens[0]["name"], "SCREEN00")
        self.assertEqual(restored.screens[0]["cells"], [EMPTY_SCREEN_CELL] * 12)
        self.assertEqual(restored.world["links"], [])

    def test_round_trip_screens_and_world(self):
        project = Project()
        project.add_supertile()
        project.add_supertile()
        project.set_screen_cell(0, 5, 1)
        project.world = {
            "width": 2,
            "height": 1,
            "cells": [0, EMPTY_WORLD_CELL],
            "links": [{"from": "SCREEN00", "to": "SCREEN00", "type": "door", "position": 5}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "map.json")
            save_project(path, project)
            restored = Project()
            restored.load_from_dict(load_project(path))
        self.assertEqual(restored.screens[0]["cells"][5], 1)
        self.assertEqual(restored.world["cells"], [0, EMPTY_WORLD_CELL])
        self.assertEqual(restored.world["links"][0]["type"], "door")

    def test_screen_cells_past_supertile_count_load_as_empty(self):
        raw = {
            "version": 3,
            "supertiles": [{"name": "ST00", "cells": [0] * 16}],
            "screens": [{"name": "S", "width": 2, "height": 1, "cells": [0, 7]}],
        }
        data = parse_project_dict(raw)
        self.assertEqual(data["screens"][0]["cells"], [0, EMPTY_SCREEN_CELL])

    def test_reject_duplicate_screen_names(self):
        screen = {"name": "S", "width": 1, "height": 1, "cells": [-1]}
        with self.assertRaises(ValueError):
            parse_project_dict({"version": 3, "screens": [screen, dict(screen)]})

    def test_reject_link_to_missing_screen(self):
        raw = {
            "version": 3,
            "screens": [{"name": "S", "width": 1, "height": 1, "cells": [-1]}],
            "world": {
                "width": 1,
                "height": 1,
                "cells": [0],
                "links": [{"from": "S", "to": "NOPE", "type": "door", "position": 0}],
            },
        }
        with self.assertRaises(ValueError):
            parse_project_dict(raw)

    def test_reject_too_many_metatiles(self):
        metatiles = [{"name": "MT{:02X}".format(i), "flags": 0, "cells": [0, 0, 0, 0]} for i in range(257)]
        with self.assertRaises(ValueError):
            parse_project_dict({"version": 1, "metatiles": metatiles})


if __name__ == "__main__":
    unittest.main()