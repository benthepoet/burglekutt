"""Map/screen editor windows (Phase 1 shell): screen editor and world editor."""

import tkinter as tk
from tkinter import messagebox, ttk

import shortcuts
import theme
from project import ChangeEvent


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

        window_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Window", menu=window_menu)
        window_menu.add_command(label="Screen Editor", command=self._focus_screen)
        window_menu.add_command(label="World Editor", command=self._focus_world)

        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="Keyboard Shortcuts…", command=self._show_shortcuts)
        help_menu.add_command(label="About", command=self._show_about)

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
        shortcuts.show_shortcuts_help(self.root, shortcuts.MAP_FILE_HELP.strip())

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
    PLACEHOLDER = "Supertile playfield grid will appear here."
    ABOUT = "burglekutt — TI-99 screen editor\nPhase 1: shell"


class WorldEditorWindow(_MapEditorShell):
    TITLE = "burglekutt — World"
    WINDOW_BG = theme.WORLD_EDITOR_WINDOW_BG
    PANEL_TEXT = "World"
    PLACEHOLDER = "World screen grid and links will appear here."
    ABOUT = "burglekutt — TI-99 world editor\nPhase 1: shell"
