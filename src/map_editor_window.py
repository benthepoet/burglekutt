"""Map/screen editor windows: screen editor and world editor."""

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import shortcuts
import theme
from composite import resolve_supertile_pixels
from link_dialog import LinkDialog, link_summary
from map_model import (
    EMPTY_SCREEN_CELL,
    EMPTY_WORLD_CELL,
    SCREEN_MAX_HEIGHT,
    SCREEN_MAX_WIDTH,
    WORLD_MAX_HEIGHT,
    WORLD_MAX_WIDTH,
    links_dropped_by_screen_resize,
    links_for_screen,
    links_from_screen_cell,
    unused_screen_name,
    world_cell_of_screen,
)
from pixel_canvas import photoimage_from_pixels
from project import ChangeEvent
from supertile_picker import SupertilePickerWindow
from tile_model import SUPERTILE_PIXEL_HEIGHT, SUPERTILE_PIXEL_WIDTH

SCREEN_PIXEL_SCALE = 2
LINK_BADGES = {"door": "D", "stairs": "S", "edge": "E"}
WORLD_CELL_WIDTH = 96
WORLD_CELL_HEIGHT = 72
WORLD_CELL_FILL = "#FFFFFF"
WORLD_CELL_ACTIVE_FILL = "#DBEAFE"
WORLD_CELL_EMPTY_FILL = "#A3A3A3"


def grid_cell_at(x, y, width, height, cell_width, cell_height):
    """Return the row-major cell index under canvas (x, y), or None."""
    if x < 0 or y < 0:
        return None
    col = int(x // cell_width)
    row = int(y // cell_height)
    if col >= width or row >= height:
        return None
    return row * width + col


def screen_cell_at(x, y, width, height, scale=SCREEN_PIXEL_SCALE):
    """Return the screen cell index under canvas (x, y), or None."""
    return grid_cell_at(
        x, y, width, height, SUPERTILE_PIXEL_WIDTH * scale, SUPERTILE_PIXEL_HEIGHT * scale
    )


def world_cell_at(x, y, width, height):
    """Return the world cell index under canvas (x, y), or None."""
    return grid_cell_at(x, y, width, height, WORLD_CELL_WIDTH, WORLD_CELL_HEIGHT)


def dropped_cells_on_resize(grid, width, height):
    """Count non-empty cells of a screen or world that a resize would discard."""
    old_width = grid["width"]
    count = 0
    for index, value in enumerate(grid["cells"]):
        if value in (EMPTY_SCREEN_CELL, EMPTY_WORLD_CELL):
            continue
        if index % old_width >= width or index // old_width >= height:
            count += 1
    return count


def open_link_dialog(parent, project, link_index=None, initial=None):
    """Add a link (link_index None) or edit an existing one via LinkDialog."""
    if link_index is None:
        dialog = LinkDialog(parent, project.screens, project.add_link, "Add Link", initial)
    else:
        dialog = LinkDialog(
            parent,
            project.screens,
            lambda link: project.update_link(link_index, link),
            "Edit Link",
            project.get_link(link_index),
        )
    return dialog.show()


class _MapEditorShell:
    """Shared menu bar, placeholder panel, and status bar for map windows."""

    TITLE = ""
    WINDOW_BG = ""
    PANEL_TEXT = ""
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
        raise NotImplementedError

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
    ABOUT = "burglekutt — TI-99 screen editor\nPhase 4: screen links"

    REDRAW_EVENTS = (
        ChangeEvent.TILE_CHANGED,
        ChangeEvent.METATILE_CHANGED,
        ChangeEvent.SUPERTILE_CHANGED,
        ChangeEvent.ACTIVE_SCREEN_CHANGED,
        ChangeEvent.WORLD_CHANGED,
        ChangeEvent.PROJECT_LOADED,
    )
    CLOSE_PICKER_EVENTS = (ChangeEvent.PROJECT_LOADED, ChangeEvent.ACTIVE_SCREEN_CHANGED)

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
        self._panel = panel

        self.canvas = tk.Canvas(
            panel,
            bg=theme.CANVAS_BG,
            highlightthickness=0,
            cursor="hand2",
        )
        self.canvas.pack(anchor=tk.NW)
        self.canvas.bind("<Button-1>", self._on_left_click)
        self.canvas.bind("<Control-Button-1>", self._on_ctrl_click)
        self.canvas.bind("<Button-3>", self._on_right_click)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)

    def _redraw(self):
        screen = self._screen
        cell_w = SUPERTILE_PIXEL_WIDTH * self.scale
        cell_h = SUPERTILE_PIXEL_HEIGHT * self.scale
        self._panel.configure(text="Screen: {}".format(screen["name"]))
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
        self._draw_link_badges()
        self._draw_hover()

    def _draw_link_badges(self):
        screen = self._screen
        cell_w = SUPERTILE_PIXEL_WIDTH * self.scale
        cell_h = SUPERTILE_PIXEL_HEIGHT * self.scale
        for link in self.project.world["links"]:
            if link["from"] != screen["name"] or link["position"] >= len(screen["cells"]):
                continue
            x0 = (link["position"] % screen["width"]) * cell_w + 4
            y0 = (link["position"] // screen["width"]) * cell_h + 4
            self.canvas.create_rectangle(
                x0, y0, x0 + 18, y0 + 18, fill=theme.ACCENT_BORDER, outline="#FFFFFF"
            )
            self.canvas.create_text(
                x0 + 9,
                y0 + 9,
                text=LINK_BADGES.get(link["type"], "?"),
                fill="#FFFFFF",
                font=("Arial", 9, "bold"),
            )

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

    def _on_ctrl_click(self, event):
        """Add a link from this cell, or edit the one already there."""
        cell_index = self._cell_at_event(event)
        if cell_index is None:
            return "break"
        name = self._screen["name"]
        existing = links_from_screen_cell(self.project.world, name, cell_index)
        if existing:
            link_index = self.project.world["links"].index(existing[0])
            open_link_dialog(self.root, self.project, link_index=link_index)
        else:
            open_link_dialog(
                self.root, self.project, initial={"from": name, "position": cell_index}
            )
        return "break"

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
        dropped_links = len(
            links_dropped_by_screen_resize(
                self.project.world, screen["name"], screen["width"], width, height
            )
        )
        losses = []
        if dropped:
            losses.append("{} placed supertile(s)".format(dropped))
        if dropped_links:
            losses.append("{} link(s)".format(dropped_links))
        if losses and not messagebox.askyesno(
            "Set Dimensions",
            "Shrinking the screen discards {}. Continue?".format(" and ".join(losses)),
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
            for link in links_from_screen_cell(self.project.world, screen["name"], self._hover_cell):
                parts.append("{} → {}".format(link["type"], link["to"]))
        elif not self.project.supertiles:
            parts.append("Add supertiles in the tile editor to place them")
        return "  ·  ".join(parts)

    def _on_project_change(self, event):
        if event.kind in self.CLOSE_PICKER_EVENTS:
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
    ABOUT = "burglekutt — TI-99 world editor\nPhase 4: screen links"

    REFRESH_EVENTS = (
        ChangeEvent.SCREEN_CHANGED,
        ChangeEvent.ACTIVE_SCREEN_CHANGED,
        ChangeEvent.WORLD_CHANGED,
        ChangeEvent.PROJECT_LOADED,
    )

    def __init__(self, root, project, coordinator=None):
        self._hover_cell = None
        super().__init__(root, project, coordinator)
        self._refresh()

    @property
    def _world(self):
        return self.project.world

    def _build_extra_menus(self, menubar):
        screens_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Screens", menu=screens_menu)
        screens_menu.add_command(label="Add…", command=self._add_screen)
        screens_menu.add_command(label="Rename…", accelerator="F2", command=self._rename_screen)
        screens_menu.add_command(label="Remove", accelerator="Delete", command=self._remove_screen)

        world_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="World", menu=world_menu)
        world_menu.add_command(label="Set Dimensions…", command=self._set_dimensions)

        links_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Links", menu=links_menu)
        links_menu.add_command(label="Add…", command=self._add_link)
        links_menu.add_command(label="Edit…", command=self._edit_link)
        links_menu.add_command(label="Remove", command=self._remove_link)

    def _build_layout(self):
        content = tk.Frame(self._main_frame, bg=self._window_bg)
        theme.register_frame(content, self.root, self._window_bg)
        content.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        left_col = tk.Frame(content, bg=self._window_bg)
        theme.register_frame(left_col, self.root, self._window_bg)
        left_col.pack(side=tk.LEFT, fill=tk.Y)
        left = ttk.Labelframe(left_col, text="Screens", padding=8, style=self._styles.labelframe)
        left.pack(fill=tk.BOTH, expand=True)
        list_frame = ttk.Frame(left, style=self._styles.frame)
        list_frame.pack(fill=tk.BOTH, expand=True)
        list_scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, style=self._styles.scrollbar)
        list_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._screen_list = tk.Listbox(
            list_frame,
            width=22,
            height=16,
            exportselection=False,
            yscrollcommand=list_scroll.set,
        )
        self._screen_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        list_scroll.config(command=self._screen_list.yview)
        self._screen_list.bind("<<ListboxSelect>>", self._on_list_select)
        self._screen_list.bind("<F2>", self._rename_screen)
        self._screen_list.bind("<Delete>", self._remove_screen)

        buttons = ttk.Frame(left, style=self._styles.frame)
        buttons.pack(fill=tk.X, pady=(8, 0))
        for text, command in (
            ("Add…", self._add_screen),
            ("Rename…", self._rename_screen),
            ("Remove", self._remove_screen),
        ):
            ttk.Button(buttons, text=text, command=command, style=self._styles.button).pack(
                side=tk.LEFT, padx=(0, 4)
            )

        self._links_panel = ttk.Labelframe(
            left_col, text="Links", padding=8, style=self._styles.labelframe
        )
        self._links_panel.pack(fill=tk.X, pady=(8, 0))
        self._link_list = tk.Listbox(self._links_panel, width=30, height=6, exportselection=False)
        self._link_list.pack(fill=tk.X)
        self._link_list.bind("<Double-Button-1>", self._edit_link)
        self._link_list.bind("<Delete>", self._remove_link)
        self._link_rows = []
        link_buttons = ttk.Frame(self._links_panel, style=self._styles.frame)
        link_buttons.pack(fill=tk.X, pady=(8, 0))
        for text, command in (
            ("Add…", self._add_link),
            ("Edit…", self._edit_link),
            ("Remove", self._remove_link),
        ):
            ttk.Button(
                link_buttons, text=text, command=command, style=self._styles.button
            ).pack(side=tk.LEFT, padx=(0, 4))

        self._world_panel = ttk.Labelframe(
            content, text="World", padding=8, style=self._styles.labelframe
        )
        self._world_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0))
        canvas_frame = ttk.Frame(self._world_panel, style=self._styles.frame)
        canvas_frame.pack(fill=tk.BOTH, expand=True)
        self.canvas = tk.Canvas(canvas_frame, bg=theme.CANVAS_BG, highlightthickness=0)
        y_scroll = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        x_scroll = ttk.Scrollbar(canvas_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        y_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        x_scroll.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.canvas.bind("<Button-1>", self._on_left_click)
        self.canvas.bind("<Button-3>", self._on_right_click)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)

    # --- Drawing -----------------------------------------------------------

    def _screen_list_label(self, index, screen):
        placed = world_cell_of_screen(self._world, index) is not None
        return "{}  {}×{}{}".format(
            screen["name"], screen["width"], screen["height"], "" if placed else "  (unplaced)"
        )

    def _refresh_screen_list(self):
        self._screen_list.delete(0, tk.END)
        for index, screen in enumerate(self.project.screens):
            self._screen_list.insert(tk.END, self._screen_list_label(index, screen))
        active = self.project.active_screen_index
        self._screen_list.selection_clear(0, tk.END)
        self._screen_list.selection_set(active)
        self._screen_list.activate(active)
        self._screen_list.see(active)

    def _redraw(self):
        world = self._world
        width = world["width"]
        self._world_panel.configure(text="World {}×{}".format(width, world["height"]))
        self.canvas.delete("all")
        total_w = width * WORLD_CELL_WIDTH
        total_h = world["height"] * WORLD_CELL_HEIGHT
        self.canvas.config(
            width=min(total_w, 8 * WORLD_CELL_WIDTH),
            height=min(total_h, 6 * WORLD_CELL_HEIGHT),
            scrollregion=(0, 0, total_w, total_h),
        )
        active = self.project.active_screen_index
        for cell_index, value in enumerate(world["cells"]):
            x0 = (cell_index % width) * WORLD_CELL_WIDTH
            y0 = (cell_index // width) * WORLD_CELL_HEIGHT
            x1 = x0 + WORLD_CELL_WIDTH - 1
            y1 = y0 + WORLD_CELL_HEIGHT - 1
            if value == EMPTY_WORLD_CELL or value >= len(self.project.screens):
                self.canvas.create_rectangle(
                    x0, y0, x1, y1, fill=WORLD_CELL_EMPTY_FILL, outline=theme.CANVAS_GRID_OUTLINE
                )
                continue
            screen = self.project.screens[value]
            is_active = value == active
            self.canvas.create_rectangle(
                x0 + 2,
                y0 + 2,
                x1 - 2,
                y1 - 2,
                fill=WORLD_CELL_ACTIVE_FILL if is_active else WORLD_CELL_FILL,
                outline=theme.ACCENT_BORDER if is_active else theme.CANVAS_GRID_OUTLINE,
                width=2 if is_active else 1,
            )
            self.canvas.create_text(
                (x0 + x1) // 2,
                (y0 + y1) // 2,
                text=screen["name"],
                fill=theme.TEXT_FG,
                width=WORLD_CELL_WIDTH - 12,
            )
            link_count = len(links_for_screen(world, screen["name"]))
            if link_count:
                self.canvas.create_text(
                    x1 - 6,
                    y1 - 6,
                    anchor=tk.SE,
                    text="{} link{}".format(link_count, "" if link_count == 1 else "s"),
                    fill=theme.TEXT_FG,
                    font=("Arial", 8),
                )
            self.canvas.create_rectangle(x0, y0, x1, y1, outline=theme.CANVAS_GRID_OUTLINE)
        self._draw_hover()

    def _draw_hover(self):
        self.canvas.delete("hover")
        if self._hover_cell is None:
            return
        width = self._world["width"]
        x0 = (self._hover_cell % width) * WORLD_CELL_WIDTH
        y0 = (self._hover_cell // width) * WORLD_CELL_HEIGHT
        self.canvas.create_rectangle(
            x0,
            y0,
            x0 + WORLD_CELL_WIDTH - 1,
            y0 + WORLD_CELL_HEIGHT - 1,
            outline=theme.ACCENT_BORDER,
            dash=(4, 2),
            tags="hover",
        )

    def _refresh_link_list(self):
        name = self.project.get_active_screen()["name"]
        self._links_panel.configure(text="Links: {}".format(name))
        self._link_list.delete(0, tk.END)
        self._link_rows = []
        for index, link in enumerate(self._world["links"]):
            if name in (link["from"], link["to"]):
                self._link_rows.append(index)
                self._link_list.insert(
                    tk.END, link_summary(link, self.project.screens, perspective=name)
                )

    def _refresh(self):
        if self._hover_cell is not None and self._hover_cell >= len(self._world["cells"]):
            self._hover_cell = None
        self._refresh_screen_list()
        self._refresh_link_list()
        self._redraw()
        self._update_status()

    # --- World grid --------------------------------------------------------

    def _cell_at_event(self, event):
        world = self._world
        return world_cell_at(
            self.canvas.canvasx(event.x),
            self.canvas.canvasy(event.y),
            world["width"],
            world["height"],
        )

    def _on_left_click(self, event):
        """Empty cell: place the selected screen there. Placed cell: select its screen."""
        cell_index = self._cell_at_event(event)
        if cell_index is None:
            return
        value = self._world["cells"][cell_index]
        if value == EMPTY_WORLD_CELL:
            self.project.place_world_screen(cell_index, self.project.active_screen_index)
        else:
            self.project.set_active_screen_index(value)

    def _on_right_click(self, event):
        cell_index = self._cell_at_event(event)
        if cell_index is not None:
            self.project.place_world_screen(cell_index, EMPTY_WORLD_CELL)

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

    def _set_dimensions(self):
        world = self._world
        width = simpledialog.askinteger(
            "Set World Dimensions",
            "Width in screens (1–{}):".format(WORLD_MAX_WIDTH),
            initialvalue=world["width"],
            minvalue=1,
            maxvalue=WORLD_MAX_WIDTH,
            parent=self.root,
        )
        if width is None:
            return
        height = simpledialog.askinteger(
            "Set World Dimensions",
            "Height in screens (1–{}):".format(WORLD_MAX_HEIGHT),
            initialvalue=world["height"],
            minvalue=1,
            maxvalue=WORLD_MAX_HEIGHT,
            parent=self.root,
        )
        if height is None:
            return
        dropped = dropped_cells_on_resize(world, width, height)
        if dropped and not messagebox.askyesno(
            "Set World Dimensions",
            "Shrinking the world unplaces {} screen(s). The screens themselves are kept. "
            "Continue?".format(dropped),
            parent=self.root,
        ):
            return
        try:
            self.project.resize_world(width, height)
        except ValueError as exc:
            messagebox.showerror("Set World Dimensions", str(exc), parent=self.root)

    # --- Screen list -------------------------------------------------------

    def _on_list_select(self, _event=None):
        selection = self._screen_list.curselection()
        if selection:
            self.project.set_active_screen_index(int(selection[0]))

    def _add_screen(self, _event=None):
        try:
            default_name = unused_screen_name(self.project.screens)
        except ValueError as exc:
            messagebox.showerror("Add Screen", str(exc), parent=self.root)
            return
        name = simpledialog.askstring(
            "Add Screen", "Screen name:", initialvalue=default_name, parent=self.root
        )
        if name is None:
            return
        try:
            self.project.add_screen(name)
        except ValueError as exc:
            messagebox.showerror("Add Screen", str(exc), parent=self.root)

    def _rename_screen(self, _event=None):
        index = self.project.active_screen_index
        screen = self.project.get_screen(index)
        name = simpledialog.askstring(
            "Rename Screen", "Screen name:", initialvalue=screen["name"], parent=self.root
        )
        if name is None:
            return
        try:
            self.project.rename_screen(index, name)
        except ValueError as exc:
            messagebox.showerror("Rename Screen", str(exc), parent=self.root)

    def _remove_screen(self, _event=None):
        if len(self.project.screens) <= 1:
            messagebox.showwarning(
                "Remove Screen", "At least one screen is required.", parent=self.root
            )
            return
        index = self.project.active_screen_index
        screen = self.project.get_screen(index)
        details = []
        if world_cell_of_screen(self._world, index) is not None:
            details.append("it will be removed from the world grid")
        link_count = len(links_for_screen(self._world, screen["name"]))
        if link_count:
            details.append("{} link(s) to or from it will be deleted".format(link_count))
        message = "Remove screen {}?".format(screen["name"])
        if details:
            message += "\n\n" + "; ".join(details).capitalize() + "."
        if not messagebox.askyesno("Remove Screen", message, parent=self.root):
            return
        try:
            self.project.remove_screen(index)
        except (IndexError, ValueError) as exc:
            messagebox.showerror("Remove Screen", str(exc), parent=self.root)

    # --- Links ---------------------------------------------------------------

    def _selected_link_index(self):
        selection = self._link_list.curselection()
        if not selection:
            return None
        row = int(selection[0])
        if row >= len(self._link_rows):
            return None
        return self._link_rows[row]

    def _add_link(self, _event=None):
        open_link_dialog(self.root, self.project, initial={
            "from": self.project.get_active_screen()["name"],
        })

    def _edit_link(self, _event=None):
        index = self._selected_link_index()
        if index is None:
            messagebox.showinfo("Edit Link", "Select a link first.", parent=self.root)
            return
        open_link_dialog(self.root, self.project, link_index=index)

    def _remove_link(self, _event=None):
        index = self._selected_link_index()
        if index is None:
            messagebox.showinfo("Remove Link", "Select a link first.", parent=self.root)
            return
        link = self.project.get_link(index)
        if not messagebox.askyesno(
            "Remove Link",
            "Remove link {}?".format(link_summary(link, self.project.screens)),
            parent=self.root,
        ):
            return
        self.project.remove_link(index)

    # --- Status and events -------------------------------------------------

    def _status_text(self):
        world = self._world
        placed = sum(1 for value in world["cells"] if value != EMPTY_WORLD_CELL)
        parts = [
            "World {}×{}".format(world["width"], world["height"]),
            "Screens: {} ({} placed)".format(len(self.project.screens), placed),
            "Links: {}".format(len(world["links"])),
        ]
        if self._hover_cell is not None:
            col = self._hover_cell % world["width"]
            row = self._hover_cell // world["width"]
            value = world["cells"][self._hover_cell]
            if value == EMPTY_WORLD_CELL or value >= len(self.project.screens):
                label = "empty — click to place {}".format(
                    self.project.get_active_screen()["name"]
                )
            else:
                label = self.project.screens[value]["name"]
            parts.append("Cell ({}, {}): {}".format(col, row, label))
        return "  ·  ".join(parts)

    def _on_project_change(self, event):
        if event.kind in self.REFRESH_EVENTS:
            self._refresh()

    def _help_text(self):
        return "\n".join([shortcuts.MAP_FILE_HELP.strip(), shortcuts.MAP_WORLD_HELP.strip()])
