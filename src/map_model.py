"""Screen, world, and link structs and validation for the map/screen editor."""

import copy

from tile_model import SUPERTILE_COUNT, SUPERTILE_PIXEL_HEIGHT, SUPERTILE_PIXEL_WIDTH

# TI-99/4A Graphics II display is 256×192 pixels: 4×3 supertiles of 64×64.
SCREEN_PIXEL_WIDTH = 256
SCREEN_PIXEL_HEIGHT = 192
SCREEN_MAX_WIDTH = SCREEN_PIXEL_WIDTH // SUPERTILE_PIXEL_WIDTH
SCREEN_MAX_HEIGHT = SCREEN_PIXEL_HEIGHT // SUPERTILE_PIXEL_HEIGHT
DEFAULT_SCREEN_WIDTH = SCREEN_MAX_WIDTH
DEFAULT_SCREEN_HEIGHT = SCREEN_MAX_HEIGHT
DEFAULT_SCREEN_NAME = "SCREEN00"
MAX_SCREEN_NAME_LEN = 32
MAX_SCREENS = 256

WORLD_MAX_WIDTH = 16
WORLD_MAX_HEIGHT = 16
DEFAULT_WORLD_WIDTH = 1
DEFAULT_WORLD_HEIGHT = 1
EMPTY_WORLD_CELL = -1

LINK_TYPE_DOOR = "door"
LINK_TYPE_STAIRS = "stairs"
LINK_TYPE_EDGE = "edge"
LINK_TYPES = (LINK_TYPE_DOOR, LINK_TYPE_STAIRS, LINK_TYPE_EDGE)


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


# --- Screens ---------------------------------------------------------------


def screen_name_for_index(index):
    """Return the default screen name for a slot index (SCREEN00..SCREENFF)."""
    if index < 0 or index >= MAX_SCREENS:
        raise ValueError("screen index out of range")
    return "SCREEN{:02X}".format(index)


def unused_screen_name(screens):
    """Return the next unused default screen name."""
    used = {screen["name"] for screen in screens}
    for index in range(MAX_SCREENS):
        name = screen_name_for_index(index)
        if name not in used:
            return name
    raise ValueError("screen name limit reached")


def validate_screen_name(name):
    """Return a stripped screen name or raise ValueError."""
    if not isinstance(name, str):
        raise ValueError("screen name must be a string")
    name = name.strip()
    if not name:
        raise ValueError("screen name must not be empty")
    if len(name) > MAX_SCREEN_NAME_LEN:
        raise ValueError("screen name is too long")
    return name


def validate_unique_screen_name(name, screens, skip_index=None):
    """Validate a name and reject duplicates in screens."""
    name = validate_screen_name(name)
    for index, screen in enumerate(screens):
        if skip_index is not None and index == skip_index:
            continue
        if screen["name"] == name:
            raise ValueError("screen name already exists")
    return name


def validate_screen_dimensions(width, height):
    """Return validated screen width/height (in supertiles) or raise ValueError."""
    if not _is_int(width) or not _is_int(height):
        raise ValueError("screen width and height must be integers")
    if width < 1 or height < 1:
        raise ValueError("screen width and height must be at least 1")
    if width > SCREEN_MAX_WIDTH or height > SCREEN_MAX_HEIGHT:
        raise ValueError(
            "screen is {}×{} supertiles; the 256×192 display fits at most {}×{}".format(
                width, height, SCREEN_MAX_WIDTH, SCREEN_MAX_HEIGHT
            )
        )
    return width, height


def validate_supertile_index(index, supertile_count=SUPERTILE_COUNT):
    """Return a validated supertile index or raise ValueError."""
    if not _is_int(index):
        raise ValueError("supertile index must be an integer")
    if index < 0 or index >= supertile_count:
        raise ValueError("supertile index out of range")
    return index


def empty_screen(name=DEFAULT_SCREEN_NAME, width=DEFAULT_SCREEN_WIDTH, height=DEFAULT_SCREEN_HEIGHT):
    """Return a new screen dict with every cell set to supertile 0."""
    name = validate_screen_name(name)
    width, height = validate_screen_dimensions(width, height)
    return {
        "name": name,
        "width": width,
        "height": height,
        "cells": [0] * (width * height),
    }


def copy_screen(screen):
    """Return a deep copy of a screen dict."""
    return copy.deepcopy(screen)


def validate_screen(screen, supertile_count=SUPERTILE_COUNT):
    """Validate a screen dict and return it unchanged.

    supertile_count bounds the cell indices; pass len(project.supertiles) to
    reject references to supertiles that do not exist.
    """
    if not isinstance(screen, dict):
        raise ValueError("screen must be a dict")
    validate_screen_name(screen.get("name", ""))
    width, height = validate_screen_dimensions(screen.get("width"), screen.get("height"))
    cells = screen.get("cells")
    if not isinstance(cells, list):
        raise ValueError("screen cells must be a list")
    expected = width * height
    if len(cells) != expected:
        raise ValueError(
            "screen cells length must be width * height (expected {}, got {})".format(
                expected, len(cells)
            )
        )
    for index in cells:
        validate_supertile_index(index, supertile_count)
    return screen


def validate_screens(screens, supertile_count=SUPERTILE_COUNT):
    """Validate a screen list: count, each screen, and unique names."""
    if not isinstance(screens, list):
        raise ValueError("screens must be a list")
    if len(screens) > MAX_SCREENS:
        raise ValueError("at most {} screens are allowed".format(MAX_SCREENS))
    seen = set()
    for screen in screens:
        validate_screen(screen, supertile_count)
        name = screen["name"].strip()
        if name in seen:
            raise ValueError("duplicate screen name: {}".format(name))
        seen.add(name)
    return screens


# --- World -----------------------------------------------------------------


def validate_world_dimensions(width, height):
    """Return validated world width/height (in screens) or raise ValueError."""
    if not _is_int(width) or not _is_int(height):
        raise ValueError("world width and height must be integers")
    if width < 1 or height < 1:
        raise ValueError("world width and height must be at least 1")
    if width > WORLD_MAX_WIDTH or height > WORLD_MAX_HEIGHT:
        raise ValueError(
            "world is {}×{} screens; at most {}×{} is allowed".format(
                width, height, WORLD_MAX_WIDTH, WORLD_MAX_HEIGHT
            )
        )
    return width, height


def empty_world(width=DEFAULT_WORLD_WIDTH, height=DEFAULT_WORLD_HEIGHT):
    """Return a new world dict with every cell empty and no links."""
    width, height = validate_world_dimensions(width, height)
    return {
        "width": width,
        "height": height,
        "cells": [EMPTY_WORLD_CELL] * (width * height),
        "links": [],
    }


def validate_link(link, screens):
    """Validate a link dict against the screen list and return it unchanged."""
    if not isinstance(link, dict):
        raise ValueError("link must be a dict")
    by_name = {screen["name"]: screen for screen in screens}
    source = link.get("from")
    dest = link.get("to")
    if source not in by_name:
        raise ValueError("link source screen not found: {!r}".format(source))
    if dest not in by_name:
        raise ValueError("link destination screen not found: {!r}".format(dest))
    if link.get("type") not in LINK_TYPES:
        raise ValueError(
            "link type must be one of {}".format(", ".join(LINK_TYPES))
        )
    position = link.get("position")
    source_screen = by_name[source]
    cell_count = source_screen["width"] * source_screen["height"]
    if not _is_int(position) or position < 0 or position >= cell_count:
        raise ValueError(
            "link position must be a cell index 0–{} in {}".format(cell_count - 1, source)
        )
    return link


def validate_world(world, screens):
    """Validate a world dict against the screen list and return it unchanged."""
    if not isinstance(world, dict):
        raise ValueError("world must be a dict")
    width, height = validate_world_dimensions(world.get("width"), world.get("height"))
    cells = world.get("cells")
    if not isinstance(cells, list):
        raise ValueError("world cells must be a list")
    expected = width * height
    if len(cells) != expected:
        raise ValueError(
            "world cells length must be width * height (expected {}, got {})".format(
                expected, len(cells)
            )
        )
    for index in cells:
        if not _is_int(index):
            raise ValueError("world cell must be an integer")
        if index != EMPTY_WORLD_CELL and (index < 0 or index >= len(screens)):
            raise ValueError("world cell screen index out of range")
    links = world.get("links")
    if not isinstance(links, list):
        raise ValueError("world links must be a list")
    for link in links:
        validate_link(link, screens)
    return world
