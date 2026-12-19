"""Scrollable supertile picker for assigning supertile indices to screen cells."""

import math
import tkinter as tk

from composite import resolve_supertile_pixels
from pixel_canvas import photoimage_from_pixels
from project import ChangeEvent
from tile_model import SUPERTILE_PIXEL_WIDTH
import theme

PICKER_SUPERTILE_SCALE = 1
PICKER_COLUMNS = 8
PICKER_CELL_GAP = 2
PICKER_VISIBLE_ROWS = 4
PICKER_CLEAR_LABEL = "Clear cell"


def cell_pixel_size(scale=PICKER_SUPERTILE_SCALE):
    return SUPERTILE_PIXEL_WIDTH * scale


def picker_grid_size(supertile_count, scale=PICKER_SUPERTILE_SCALE):
    """Return (width, height) of the supertile picker grid in pixels."""
    if supertile_count <= 0:
        return 0, 0
    rows = int(math.ceil(supertile_count / PICKER_COLUMNS))
    cell = cell_pixel_size(scale)
    width = PICKER_COLUMNS * cell + (PICKER_COLUMNS - 1) * PICKER_CELL_GAP
    height = rows * cell + (rows - 1) * PICKER_CELL_GAP
    return width, height


def picker_index_at(x, y, supertile_count, scale=PICKER_SUPERTILE_SCALE):
    """Return the supertile index under picker canvas (x, y), or None."""
    if supertile_count <= 0:
        return None
    cell = cell_pixel_size(scale)
    stride = cell + PICKER_CELL_GAP
    col = int(x // stride)
    row = int(y // stride)
    if col < 0 or col >= PICKER_COLUMNS or row < 0 or x < 0 or y < 0:
        return None
    if x - col * stride >= cell or y - row * stride >= cell:
        return None
    index = row * PICKER_COLUMNS + col
    if index >= supertile_count:
        return None
    return index


class SupertilePickerWindow:
    """Non-modal supertile picker for one-shot screen cell assignment."""

    def __init__(self, parent, project, title=None, on_select=None, on_close=None):
        self.parent = parent
        self.project = project
        self.on_select = on_select
        self._on_close = on_close
        self.scale = PICKER_SUPERTILE_SCALE

        self.window = tk.Toplevel(parent)
        self.window.title("burglekutt — {}".format(title or "Select Supertile for Cell"))
        self._picker_bg = theme.TILE_PICKER_BG
        self.window.configure(bg=self._picker_bg)
        self.window.transient(parent)

        shell = tk.Frame(self.window, bg=self._picker_bg, padx=8, pady=8)
        shell.pack(fill=tk.BOTH, expand=True)

        grid_frame = tk.Frame(shell, bg=self._picker_bg)
        grid_frame.pack(fill=tk.BOTH, expand=True)
        self._canvas = tk.Canvas(
            grid_frame,
            bg=self._picker_bg,
            highlightthickness=0,
            cursor="hand2",
        )
        scrollbar = tk.Scrollbar(grid_frame, orient=tk.VERTICAL, command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._canvas.bind("<Button-1>", self._on_click)
        self._canvas.bind("<Motion>", self._on_motion)
        self._canvas.bind("<Leave>", self._on_leave)

        footer = tk.Frame(shell, bg=self._picker_bg)
        footer.pack(fill=tk.X, pady=(8, 0))
        tk.Button(footer, text=PICKER_CLEAR_LABEL, command=self._clear).pack(side=tk.RIGHT)
        self._status_label = tk.Label(
            footer,
            text="",
            anchor=tk.W,
            bg=self._picker_bg,
            fg=theme.TEXT_FG,
        )
        self._status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<Escape>", self.close)
        self.project.add_listener(self._on_project_change)
        self.refresh()
        self._update_status()

    def focus(self):
        self.window.lift()
        self.window.focus_force()

    def refresh(self):
        self._canvas.delete("all")
        self._canvas._thumb_photos = []
        count = len(self.project.supertiles)
        grid_width, grid_height = picker_grid_size(count, self.scale)
        cell = cell_pixel_size(self.scale)
        visible_height = PICKER_VISIBLE_ROWS * cell + (PICKER_VISIBLE_ROWS - 1) * PICKER_CELL_GAP
        full_width = PICKER_COLUMNS * cell + (PICKER_COLUMNS - 1) * PICKER_CELL_GAP
        self._canvas.config(
            width=full_width,
            height=visible_height,
            scrollregion=(0, 0, max(grid_width, 1), max(grid_height, visible_height)),
        )
        stride = cell + PICKER_CELL_GAP
        for index, supertile in enumerate(self.project.supertiles):
            x0 = (index % PICKER_COLUMNS) * stride
            y0 = (index // PICKER_COLUMNS) * stride
            pixels = resolve_supertile_pixels(supertile, self.project.metatiles, self.project.tiles)
            thumb = photoimage_from_pixels(pixels, self.scale)
            self._canvas.create_image(x0, y0, anchor=tk.NW, image=thumb)
            self._canvas._thumb_photos.append(thumb)

    def _index_at_event(self, event):
        x = self._canvas.canvasx(event.x)
        y = self._canvas.canvasy(event.y)
        return picker_index_at(x, y, len(self.project.supertiles), self.scale)

    def _on_click(self, event):
        index = self._index_at_event(event)
        if index is None:
            return
        if self.on_select is not None:
            self.on_select(index)
        self.close()

    def _clear(self):
        if self.on_select is not None:
            self.on_select(None)
        self.close()

    def _on_motion(self, event):
        index = self._index_at_event(event)
        if index is None:
            self._update_status()
            return
        supertile = self.project.get_supertile(index)
        self._status_label.config(text="Supertile {} / {}".format(index, supertile["name"]))

    def _on_leave(self, _event=None):
        self._update_status()

    def _update_status(self):
        if not self.project.supertiles:
            text = "No supertiles defined — add some in the tile editor"
        else:
            text = "Click a supertile to assign"
        self._status_label.config(text=text)

    def _on_project_change(self, event):
        if event.kind in (
            ChangeEvent.TILE_CHANGED,
            ChangeEvent.METATILE_CHANGED,
            ChangeEvent.SUPERTILE_CHANGED,
            ChangeEvent.PROJECT_LOADED,
        ):
            self.refresh()
            self._update_status()

    def close(self, _event=None):
        self.project.remove_listener(self._on_project_change)
        try:
            self.window.destroy()
        except tk.TclError:
            pass
        if self._on_close is not None:
            self._on_close()
