"""Modal dialog for adding or editing a screen link (door, stairs, edge)."""

import tkinter as tk
from tkinter import messagebox, ttk

from map_model import LINK_TYPES, make_link


def cell_col_row(position, width):
    """Return (col, row) for a row-major cell index."""
    return position % width, position // width


def link_summary(link, screens, perspective=None):
    """Return a one-line label for a link.

    perspective is the screen name being viewed: links leaving it read
    "→ DEST", links arriving read "← SOURCE"; None shows "SOURCE → DEST".
    """
    by_name = {screen["name"]: screen for screen in screens}
    source = by_name.get(link["from"])
    if source is not None:
        col, row = cell_col_row(link["position"], source["width"])
        where = "({}, {})".format(col, row)
    else:
        where = "cell {}".format(link["position"])
    if perspective == link["from"] and perspective == link["to"]:
        return "↻ {}  {} @ {}".format(link["to"], link["type"], where)
    if perspective == link["from"]:
        return "→ {}  {} @ {}".format(link["to"], link["type"], where)
    if perspective == link["to"]:
        return "← {}  {} @ {}".format(link["from"], link["type"], where)
    return "{} → {}  {} @ {}".format(link["from"], link["to"], link["type"], where)


class LinkDialog:
    """Collects a link and hands it to submit(link); stays open if submit raises ValueError."""

    def __init__(self, parent, screens, submit, title="Add Link", initial=None):
        self.parent = parent
        self.screens = screens
        self.submit = submit
        self.result = None
        names = [screen["name"] for screen in screens]
        initial = initial or {}

        self.window = tk.Toplevel(parent)
        self.window.title(title)
        self.window.transient(parent)
        self.window.resizable(False, False)

        body = ttk.Frame(self.window, padding=12)
        body.pack(fill=tk.BOTH, expand=True)

        self._from = tk.StringVar(value=initial.get("from", names[0]))
        self._to = tk.StringVar(value=initial.get("to", names[0]))
        self._type = tk.StringVar(value=initial.get("type", LINK_TYPES[0]))
        self._col = tk.IntVar(value=0)
        self._row = tk.IntVar(value=0)

        ttk.Label(body, text="From screen:").grid(row=0, column=0, sticky=tk.W, pady=2)
        from_box = ttk.Combobox(body, textvariable=self._from, values=names, state="readonly")
        from_box.grid(row=0, column=1, columnspan=3, sticky=tk.EW, pady=2)
        from_box.bind("<<ComboboxSelected>>", lambda _e: self._update_bounds())

        ttk.Label(body, text="To screen:").grid(row=1, column=0, sticky=tk.W, pady=2)
        ttk.Combobox(body, textvariable=self._to, values=names, state="readonly").grid(
            row=1, column=1, columnspan=3, sticky=tk.EW, pady=2
        )

        ttk.Label(body, text="Type:").grid(row=2, column=0, sticky=tk.W, pady=2)
        ttk.Combobox(body, textvariable=self._type, values=LINK_TYPES, state="readonly").grid(
            row=2, column=1, columnspan=3, sticky=tk.EW, pady=2
        )

        ttk.Label(body, text="Cell in source:").grid(row=3, column=0, sticky=tk.W, pady=2)
        ttk.Label(body, text="col").grid(row=3, column=1, sticky=tk.E)
        self._col_box = ttk.Spinbox(body, textvariable=self._col, from_=0, to=0, width=4)
        self._col_box.grid(row=3, column=2, sticky=tk.W, padx=(4, 8))
        ttk.Label(body, text="row").grid(row=4, column=1, sticky=tk.E)
        self._row_box = ttk.Spinbox(body, textvariable=self._row, from_=0, to=0, width=4)
        self._row_box.grid(row=4, column=2, sticky=tk.W, padx=(4, 8), pady=2)
        self._bounds_label = ttk.Label(body, text="")
        self._bounds_label.grid(row=3, column=3, rowspan=2, sticky=tk.W)

        buttons = ttk.Frame(body)
        buttons.grid(row=5, column=0, columnspan=4, sticky=tk.E, pady=(12, 0))
        ttk.Button(buttons, text="Cancel", command=self.cancel).pack(side=tk.RIGHT)
        ttk.Button(buttons, text="OK", command=self.ok).pack(side=tk.RIGHT, padx=(0, 6))

        source = self._source_screen()
        if "position" in initial and source is not None:
            col, row = cell_col_row(initial["position"], source["width"])
            self._col.set(col)
            self._row.set(row)
        self._update_bounds()

        self.window.bind("<Return>", lambda _e: self.ok())
        self.window.bind("<Escape>", lambda _e: self.cancel())
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)

    def _source_screen(self):
        for screen in self.screens:
            if screen["name"] == self._from.get():
                return screen
        return None

    def _update_bounds(self):
        source = self._source_screen()
        if source is None:
            return
        self._col_box.configure(to=source["width"] - 1)
        self._row_box.configure(to=source["height"] - 1)
        self._bounds_label.configure(
            text="{}×{} supertiles".format(source["width"], source["height"])
        )

    def current_link(self):
        """Return the link described by the fields, or raise ValueError."""
        source = self._source_screen()
        if source is None:
            raise ValueError("choose a source screen")
        try:
            col = int(self._col.get())
            row = int(self._row.get())
        except (tk.TclError, ValueError):
            raise ValueError("column and row must be whole numbers")
        if not (0 <= col < source["width"] and 0 <= row < source["height"]):
            raise ValueError(
                "cell must be within {}×{} for {}".format(
                    source["width"], source["height"], source["name"]
                )
            )
        return make_link(self._from.get(), self._to.get(), self._type.get(), row * source["width"] + col)

    def ok(self):
        try:
            link = self.current_link()
            self.submit(link)
        except ValueError as exc:
            messagebox.showerror(self.window.title(), str(exc), parent=self.window)
            return
        self.result = link
        self.window.destroy()

    def cancel(self):
        self.window.destroy()

    def show(self):
        """Run modally; return the submitted link or None."""
        self.window.wait_visibility()
        self.window.grab_set()
        self.window.focus_force()
        self.parent.wait_window(self.window)
        return self.result
