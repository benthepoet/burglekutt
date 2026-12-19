"""Map/screen editor windows: screen editor (Phase 2) and world editor (shell)."""

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import shortcuts
import theme
from composite import resolve_supertile_pixels
from map_model import EMPTY_SCREEN_CELL, SCREEN_MAX_HEIGHT, SCREEN_MAX_WIDTH
from pixel_canvas import photoimage_from_pixels
from project import ChangeEvent
from supertile_picker import SupertilePickerWindow
from tile_model import SUPERTILE_PIXEL_HEIGHT, SUPERTILE_PIXEL_WIDTH

SCREEN_PIXEL_SCALE = 2


def screen_cell_at(x, y, width, height, scale=SCREEN_PIXEL_SCALE):
    """Return the row-major cell index under canvas (x, y), or None."""
    if x < 0 or y < 0:
        return None
    col = int(x // (SUPERTILE_PIXEL_WIDTH * scale))
    row = int(y // (SUPERTILE_PIXEL_HEIGHT * scale))
    if col >= width or row >= height:
        return None
    return row * width + col


def dropped_cells_on_resize(screen, width, height):
    """Count non-empty cells that a resize to width×height would discard."""
    old_width = screen["width"]
    count = 0
    for index, value in enumerate(screen["cells"]):
        if value == EMPTY_SCREEN_CELL:
            continue
        if index % old_width >= width or index // old_width >= height:
            count += 1
    return count


class _MapEditorShell:
    """Shared menu bar, placeholder panel, and status bar for map windows."""

    TITLE = ""
    WINDOW_BG = ""
    PANEL_TEXT = ""
    PLACEHOLDER = ""
    ABOUT = ""

    def __init__(self, root, project, coordinator=None):
        self.root = root
        self.project = project
        self.coordinator = coordinator

        self.root.title(self.TITLE)
        self.root.minsize(480, 280)

        self._window_bg = self.WINDOW_BG
        self._styles = theme.window_styles(self._window_bg)
        theme.apply_window_theme(self.root, self._window_bg)

        self._main_frame = tk.Frame(self.root, bg=self._window_bg)
        theme.register_frame(self._main_frame, self.root, self._window_bg)
        self._main_frame.pack(fill=tk.BOTH, expand=True)

        self._build_menus()
        self._build_layout()
        self._build_status_bar()
        theme.apply_window_theme(self.root, self._window_bg)

        self.project.add_listener(self._on_project_change)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind("<FocusIn>", self._on_focus)
        shortcuts.bind_common(self.root, self.coordinator)

        self._update_status()

    def _build_menus(self):
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="New", accelerator="Ctrl+N", command=self._new_project)
        file_menu.add_command(
            label="Load Project",
            accelerator="Ctrl+O",
            command=self._load_project,
        )
        file_menu.add_command(
            label="Save Project",
            accelerator="Ctrl+S",
            command=self._save_project,
        )
        file_menu.add_separator()
        file_menu.add_command(label="Exit", accelerator="Ctrl+Q", command=self._exit_app)

        self._build_extra_menus(menubar)

        window_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Window", menu=window_menu)
        window_menu.add_command(label="Screen Editor", command=self._focus_screen)
        window_menu.add_command(label="World Editor", command=self._focus_world)

        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="Keyboard Shortcuts…", command=self._show_shortcuts)
        help_menu.add_command(label="About", command=self._show_about)

    def _build_extra_menus(self, menubar):
        """Hook for window-specific menus between File and Window."""

    def _build_layout(self):
        content = tk.Frame(self._main_frame, bg=self._window_bg)
        theme.register_frame(content, self.root, self._window_bg)
        content.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        panel = ttk.Labelframe(
            content,
            text=self.PANEL_TEXT,
            padding=8,
            style=self._styles.labelframe,
        )
        panel.pack(fill=tk.BOTH, expand=True)
        ttk.Label(panel, text=self.PLACEHOLDER, style=self._styles.label).pack(anchor=tk.W)

    def _build_status_bar(self):
        status_frame = tk.Frame(self._main_frame, bg=self._window_bg)
        theme.register_frame(status_frame, self.root, self._window_bg)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM, padx=8, pady=(0, 6))
        self._status_label = ttk.Label(status_frame, anchor=tk.W, style=self._styles.label)
        self._status_label.pack(fill=tk.X)

    def _status_text(self):
        return "Supertiles: {}".format(len(self.project.supertiles))

    def _update_status(self):
        self._status_label.configure(text=self._status_text())

    def _on_project_change(self, event):
        if event.kind == ChangeEvent.PROJECT_LOADED:
            self._update_status()

    def shutdown(self):
        self.project.remove_listener(self._on_project_change)

    def focus(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        theme.apply_window_theme(self.root, self._window_bg)

    def _on_focus(self, _event=None):
        theme.apply_window_theme(self.root, self._window_bg)

    def _focus_screen(self):
        if self.coordinator is not None:
            self.coordinator.open_or_focus_screen_editor()

    def _focus_world(self):
        if self.coordinator is not None:
            self.coordinator.open_or_focus_world_editor()

    def _exit_app(self, _event=None):
        if self.coordinator is not None:
            self.coordinator.exit_all()
        else:
            self._on_close()

    def _new_project(self, _event=None):
        if self.coordinator is not None:
            self.coordinator.new_project()

    def _load_project(self, _event=None):
        if self.coordinator is not None:
            self.coordinator.load_project_dialog()

    def _save_project(self, _event=None):
        if self.coordinator is not None:
            self.coordinator.save_project_dialog()

    def _show_shortcuts(self, _event=None):
        shortcuts.show_shortcuts_help(self.root, self._help_text())

    def _help_text(self):
        return shortcuts.MAP_FILE_HELP.strip()

    def _show_about(self, _event=None):
        messagebox.showinfo("About burglekutt", self.ABOUT, parent=self.root)

    def _on_close(self, _event=None):
        if self.coordinator is not None:
            self.coordinator.request_close(self)
        else:
            self.shutdown()
            self.root.destroy()


class ScreenEditorWindow(_MapEditorShell):
    TITLE = "burglekutt — Screen"
    WINDOW_BG = theme.MAP_EDITOR_WINDOW_BG
    PANEL_TEXT = "Screen"
    ABOUT = "burglekutt — TI-99 screen editor\nPhase 2: screen editor"

    REDRAW_EVENTS = (
        ChangeEvent.TILE_CHANGED,
        ChangeEvent.METATILE_CHANGED,
        ChangeEvent.SUPERTILE_CHANGED,
        ChangeEvent.ACTIVE_SCREEN_CHANGED,
        ChangeEvent.PROJECT_LOADED,
    )

    def __init__(self, root, project, coordinator=None):
        self.scale = SCREEN_PIXEL_SCALE
        self._hover_cell = None
        self._picker = None
        self._photos = []
        super().__init__(root, project, coordinator)
        self._redraw()

    @property
    def _screen(self):
        return self.project.get_active_screen()

    def _build_extra_menus(self, menubar):
        screen_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Screen", menu=screen_menu)
        screen_menu.add_command(label="Set Dimensions…", command=self._set_dimensions)
        screen_menu.add_command(label="Clear All Cells", command=self._clear_all)

    def _build_layout(self):
        content = tk.Frame(self._main_frame, bg=self._window_bg)
        theme.register_frame(content, self.root, self._window_bg)
        content.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        panel = ttk.Labelframe(
            content,
            text=self.PANEL_TEXT,
            padding=8,
            style=self._styles.labelframe,
        )
        panel.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            panel,
            bg=theme.CANVAS_BG,
            highlightthickness=0,
            cursor="hand2",
        )
        self.canvas.pack(anchor=tk.NW)
        self.canvas.bind("<Button-1>", self._on_left_click)
        self.canvas.bind("<Button-3>", self._on_right_click)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)

    def _redraw(self):
        screen = self._screen
        cell_w = SUPERTILE_PIXEL_WIDTH * self.scale
        cell_h = SUPERTILE_PIXEL_HEIGHT * self.scale
        self.canvas.delete("all")
        self.canvas.config(width=screen["width"] * cell_w, height=screen["height"] * cell_h)
        photos_by_index = {}
        for cell_index, value in enumerate(screen["cells"]):
            col = cell_index % screen["width"]
            row = cell_index // screen["width"]
            x0 = col * cell_w
            y0 = row * cell_h
            if value != EMPTY_SCREEN_CELL and value < len(self.project.supertiles):
                photo = photos_by_index.get(value)
                if photo is None:
                    pixels = resolve_supertile_pixels(
                        self.project.supertiles[value],
                        self.project.metatiles,
                        self.project.tiles,
                    )
                    photo = photoimage_from_pixels(pixels, self.scale)
                    photos_by_index[value] = photo
                self.canvas.create_image(x0, y0, anchor=tk.NW, image=photo)
            self.canvas.create_rectangle(
                x0,
                y0,
                x0 + cell_w - 1,
                y0 + cell_h - 1,
                outline=theme.CANVAS_GRID_OUTLINE,
            )
        self._photos = list(photos_by_index.values())
        self._draw_hover()

    def _draw_hover(self):
        self.canvas.delete("hover")
        if self._hover_cell is None:
            return
        width = self._screen["width"]
        cell_w = SUPERTILE_PIXEL_WIDTH * self.scale
        cell_h = SUPERTILE_PIXEL_HEIGHT * self.scale
        x0 = (self._hover_cell % width) * cell_w
        y0 = (self._hover_cell // width) * cell_h
        self.canvas.create_rectangle(
            x0,
            y0,
            x0 + cell_w - 1,
            y0 + cell_h - 1,
            outline=theme.ACCENT_BORDER,
            width=2,
            tags="hover",
        )

    def _cell_at_event(self, event):
        screen = self._screen
        return screen_cell_at(event.x, event.y, screen["width"], screen["height"], self.scale)

    def _on_left_click(self, event):
        cell_index = self._cell_at_event(event)
        if cell_index is not None:
            self._open_picker(cell_index)

    def _on_right_click(self, event):
        cell_index = self._cell_at_event(event)
        if cell_index is not None:
            self._assign(cell_index, None)

    def _on_motion(self, event):
        cell_index = self._cell_at_event(event)
        if cell_index != self._hover_cell:
            self._hover_cell = cell_index
            self._draw_hover()
            self._update_status()

    def _on_leave(self, _event=None):
        self._hover_cell = None
        self._draw_hover()
        self._update_status()

    def _open_picker(self, cell_index):
        self._close_picker()
        screen_index = self.project.active_screen_index
        self._picker = SupertilePickerWindow(
            self.root,
            self.project,
            title="Supertile for {} cell {}".format(self._screen["name"], cell_index),
            on_select=lambda value: self._assign(cell_index, value, screen_index),
            on_close=self._on_picker_closed,
        )
        self._picker.focus()

    def _close_picker(self):
        if self._picker is not None:
            picker = self._picker
            self._picker = None
            picker.close()

    def _on_picker_closed(self):
        self._picker = None

    def _assign(self, cell_index, value, screen_index=None):
        if screen_index is None:
            screen_index = self.project.active_screen_index
        if value is None:
            value = EMPTY_SCREEN_CELL
        try:
            self.project.set_screen_cell(screen_index, cell_index, value)
        except (IndexError, ValueError) as exc:
            messagebox.showerror("Assign Supertile", str(exc), parent=self.root)

    def _clear_all(self):
        screen = self._screen
        if all(value == EMPTY_SCREEN_CELL for value in screen["cells"]):
            return
        if not messagebox.askyesno(
            "Clear All Cells",
            "Remove every supertile from {}?".format(screen["name"]),
            parent=self.root,
        ):
            return
        self.project.clear_screen(self.project.active_screen_index)

    def _set_dimensions(self):
        screen = self._screen
        width = simpledialog.askinteger(
            "Set Dimensions",
            "Width in supertiles (1–{}):".format(SCREEN_MAX_WIDTH),
            initialvalue=screen["width"],
            minvalue=1,
            maxvalue=SCREEN_MAX_WIDTH,
            parent=self.root,
        )
        if width is None:
            return
        height = simpledialog.askinteger(
            "Set Dimensions",
            "Height in supertiles (1–{}):".format(SCREEN_MAX_HEIGHT),
            initialvalue=screen["height"],
            minvalue=1,
            maxvalue=SCREEN_MAX_HEIGHT,
            parent=self.root,
        )
        if height is None:
            return
        dropped = dropped_cells_on_resize(screen, width, height)
        if dropped and not messagebox.askyesno(
            "Set Dimensions",
            "Shrinking the screen discards {} placed supertile(s). Continue?".format(dropped),
            parent=self.root,
        ):
            return
        try:
            self.project.resize_screen_at(self.project.active_screen_index, width, height)
        except ValueError as exc:
            messagebox.showerror("Set Dimensions", str(exc), parent=self.root)

    def _status_text(self):
        screen = self._screen
        parts = [
            screen["name"],
            "{}×{} supertiles".format(screen["width"], screen["height"]),
            "Supertiles: {}".format(len(self.project.supertiles)),
        ]
        if self._hover_cell is not None and self._hover_cell < len(screen["cells"]):
            value = screen["cells"][self._hover_cell]
            if value == EMPTY_SCREEN_CELL or value >= len(self.project.supertiles):
                label = "empty"
            else:
                label = "{} {}".format(value, self.project.supertiles[value]["name"])
            parts.append("Cell {}: {}".format(self._hover_cell, label))
        elif not self.project.supertiles:
            parts.append("Add supertiles in the tile editor to place them")
        return "  ·  ".join(parts)

    def _on_project_change(self, event):
        if event.kind == ChangeEvent.PROJECT_LOADED:
            self._close_picker()
        if event.kind in self.REDRAW_EVENTS or (
            event.kind == ChangeEvent.SCREEN_CHANGED
            and event.index == self.project.active_screen_index
        ):
            if self._hover_cell is not None and self._hover_cell >= len(self._screen["cells"]):
                self._hover_cell = None
            self._redraw()
            self._update_status()

    def shutdown(self):
        self._close_picker()
        super().shutdown()

    def _help_text(self):
        return "\n".join([shortcuts.MAP_FILE_HELP.strip(), shortcuts.MAP_SCREEN_HELP.strip()])


class WorldEditorWindow(_MapEditorShell):
    TITLE = "burglekutt — World"
    WINDOW_BG = theme.WORLD_EDITOR_WINDOW_BG
    PANEL_TEXT = "World"
    PLACEHOLDER = "World screen grid and links will appear here."
    ABOUT = "burglekutt — TI-99 world editor\nPhase 1: shell"
