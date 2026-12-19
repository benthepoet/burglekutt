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
EMPTY_SCREEN_CELL = -1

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


def validate_screen_cell(value, supertile_count=SUPERTILE_COUNT):
    """Return a screen cell value (supertile index or EMPTY_SCREEN_CELL)."""
    if value == EMPTY_SCREEN_CELL and _is_int(value):
        return value
    return validate_supertile_index(value, supertile_count)


def empty_screen(name=DEFAULT_SCREEN_NAME, width=DEFAULT_SCREEN_WIDTH, height=DEFAULT_SCREEN_HEIGHT):
    """Return a new screen dict with every cell empty."""
    name = validate_screen_name(name)
    width, height = validate_screen_dimensions(width, height)
    return {
        "name": name,
        "width": width,
        "height": height,
        "cells": [EMPTY_SCREEN_CELL] * (width * height),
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
    for value in cells:
        validate_screen_cell(value, supertile_count)
    return screen


def set_screen_cell(screen, cell_index, value, supertile_count=SUPERTILE_COUNT):
    """Set one cell to a supertile index or EMPTY_SCREEN_CELL."""
    cells = screen["cells"]
    if not _is_int(cell_index) or cell_index < 0 or cell_index >= len(cells):
        raise IndexError("screen cell index out of range")
    cells[cell_index] = validate_screen_cell(value, supertile_count)
    return screen


def resize_screen(screen, width, height):
    """Resize a screen in place, keeping overlapping cells and emptying new ones."""
    width, height = validate_screen_dimensions(width, height)
    old_width = screen["width"]
    old_height = screen["height"]
    old_cells = screen["cells"]
    cells = []
    for row in range(height):
        for col in range(width):
            if row < old_height and col < old_width:
                cells.append(old_cells[row * old_width + col])
            else:
                cells.append(EMPTY_SCREEN_CELL)
    screen["width"] = width
    screen["height"] = height
    screen["cells"] = cells
    return screen


def remap_screens_for_removed_supertile(screens, removed_index):
    """Fix screen cells after a supertile is deleted and later ones shift down.

    Cells that used the removed supertile become empty; cells using a later
    supertile are decremented. Returns the indices of screens that changed.
    """
    changed = []
    for screen_index, screen in enumerate(screens):
        cells = screen["cells"]
        touched = False
        for cell_index, value in enumerate(cells):
            if value == removed_index:
                cells[cell_index] = EMPTY_SCREEN_CELL
                touched = True
            elif value > removed_index:
                cells[cell_index] = value - 1
                touched = True
        if touched:
            changed.append(screen_index)
    return changed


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


def resize_world(world, width, height):
    """Resize the world grid in place, keeping overlapping cells and emptying new ones."""
    width, height = validate_world_dimensions(width, height)
    old_width = world["width"]
    old_height = world["height"]
    old_cells = world["cells"]
    cells = []
    for row in range(height):
        for col in range(width):
            if row < old_height and col < old_width:
                cells.append(old_cells[row * old_width + col])
            else:
                cells.append(EMPTY_WORLD_CELL)
    world["width"] = width
    world["height"] = height
    world["cells"] = cells
    return world


def place_world_screen(world, cell_index, screen_index, screen_count):
    """Put a screen in a world cell, or clear it with EMPTY_WORLD_CELL.

    A screen occupies at most one world cell: placing it again moves it.
    Returns True if the world changed.
    """
    cells = world["cells"]
    if not _is_int(cell_index) or cell_index < 0 or cell_index >= len(cells):
        raise IndexError("world cell index out of range")
    if not _is_int(screen_index):
        raise ValueError("screen index must be an integer")
    if screen_index != EMPTY_WORLD_CELL and (screen_index < 0 or screen_index >= screen_count):
        raise ValueError("screen index out of range")
    if cells[cell_index] == screen_index:
        return False
    if screen_index != EMPTY_WORLD_CELL:
        for index, value in enumerate(cells):
            if value == screen_index:
                cells[index] = EMPTY_WORLD_CELL
    cells[cell_index] = screen_index
    return True


def world_cell_of_screen(world, screen_index):
    """Return the world cell holding screen_index, or None if it is not placed."""
    try:
        return world["cells"].index(screen_index)
    except ValueError:
        return None


def links_for_screen(world, name):
    """Return links whose source or destination is the named screen."""
    return [link for link in world["links"] if name in (link["from"], link["to"])]


def remap_world_for_removed_screen(world, removed_index, removed_name):
    """Fix the world after a screen is deleted and later screens shift down.

    Cells holding the removed screen become empty, later indices are
    decremented, and links to or from the removed screen are dropped.
    """
    cells = world["cells"]
    for index, value in enumerate(cells):
        if value == removed_index:
            cells[index] = EMPTY_WORLD_CELL
        elif value > removed_index:
            cells[index] = value - 1
    world["links"] = [
        link for link in world["links"] if removed_name not in (link["from"], link["to"])
    ]
    return world


def rename_screen_in_links(world, old_name, new_name):
    """Point links at a screen's new name."""
    for link in world["links"]:
        if link["from"] == old_name:
            link["from"] = new_name
        if link["to"] == old_name:
            link["to"] = new_name
    return world


def make_link(source, dest, link_type, position):
    """Return a link dict (unvalidated)."""
    return {"from": source, "to": dest, "type": link_type, "position": position}


def validate_new_link(link, screens, links, skip_index=None):
    """Validate a link and reject a second link from the same source cell."""
    validate_link(link, screens)
    for index, other in enumerate(links):
        if skip_index is not None and index == skip_index:
            continue
        if other["from"] == link["from"] and other["position"] == link["position"]:
            raise ValueError(
                "{} cell {} already has a link (to {})".format(
                    link["from"], link["position"], other["to"]
                )
            )
    return link


def links_from_screen_cell(world, name, position):
    """Return links leaving the named screen at a cell index."""
    return [
        link
        for link in world["links"]
        if link["from"] == name and link["position"] == position
    ]


def links_dropped_by_screen_resize(world, name, old_width, width, height):
    """Return links from the named screen whose cell falls outside width×height."""
    dropped = []
    for link in world["links"]:
        if link["from"] != name:
            continue
        col = link["position"] % old_width
        row = link["position"] // old_width
        if col >= width or row >= height:
            dropped.append(link)
    return dropped


def remap_links_for_resized_screen(world, name, old_width, width, height):
    """Keep link positions on the same (col, row) after a screen resize.

    Links whose cell is cut off are removed. Returns the removed links.
    """
    kept = []
    dropped = []
    for link in world["links"]:
        if link["from"] != name:
            kept.append(link)
            continue
        col = link["position"] % old_width
        row = link["position"] // old_width
        if col >= width or row >= height:
            dropped.append(link)
            continue
        link["position"] = row * width + col
        kept.append(link)
    world["links"] = kept
    return dropped
