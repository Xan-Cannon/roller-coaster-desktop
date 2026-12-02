"""Roller Coaster Designer (Desktop): Tkinter window.

Start with:  python app.py
All calculations live in physics.py (spec.md: Platform).
"""

import math
import os
import sys
import time
import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import font as tkfont
from tkinter import ttk

import physics as P

# Light theme (same tokens as the web app). Red, purple and orange are for failures only.
C = {
    "bg": "#f4f5f7", "surface": "#ffffff", "surface2": "#eef0f3", "border": "#d6dae0",
    "text": "#1d232b", "muted": "#5d6673", "accent": "#3a6ea5",
    "minor": "#e7eaee", "major": "#c9ced6", "ground": "#7a6a55", "track": "#2b3440",
    "ke": "#4a8fbf", "pe": "#8fa5b8",
    "pos": "#d23c3c", "neg": "#8a4fc7", "roll": "#e0821e",
}
FAIL_COLOR = {"pos": C["pos"], "neg": C["neg"], "kink": C["roll"], "rollback": C["roll"]}
PLAYBACK = {"0.25×": 0.25, "0.5×": 0.5, "1×": 1.0, "2×": 2.0}
PHASE_TEXT = {"ready": "ready", "forward": "riding", "back": "rolling back",
              "done": "finished", "rolledback": "stopped after rollback", "stuck": "can't move"}
HIT_RADIUS = 10          # px around a control point that counts as a hit
IS_MAC = sys.platform == "darwin"


def blend(color, other, t):
    """Mix two #rrggbb colours: t = 0 gives color, t = 1 gives other."""
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def simplify(pts, eps=0.3):
    """Ramer–Douglas–Peucker simplification of a polyline [(x, y), ...]: keeps the
    points needed to stay within eps px of the full curve."""
    n = len(pts)
    if n <= 2:
        return list(pts)
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = pts[a]
        bx, by = pts[b]
        dx, dy = bx - ax, by - ay
        seg = math.hypot(dx, dy)
        worst, wi = -1.0, -1
        for i in range(a + 1, b):
            px, py = pts[i]
            d = (abs(dy * (px - ax) - dx * (py - ay)) / seg) if seg > 1e-12 else math.hypot(px - ax, py - ay)
            if d > worst:
                worst, wi = d, i
        if worst > eps:
            keep[wi] = True
            stack.append((a, wi))
            stack.append((wi, b))
    return [p for p, k in zip(pts, keep) if k]


def smooth_path(pts, tol=0.12, max_gap=6.0):
    """Screen-space polyline for a smooth curve, chosen so Tk draws it cleanly.

    Tk's canvas rounds every vertex to a whole screen point (2 device pixels on a
    Retina display). Drawing ~1000 sub-pixel segments therefore gives a beaded
    staircase, and simply dropping points leaves visible kinks where rounding moved
    a corner. Instead, corners are placed only where the curve crosses a whole-point
    grid line with the other coordinate within tol of a whole point, so rounding
    barely moves them; then the fewest of those are kept (within 0.3 px of the
    curve). Where no such crossing exists for max_gap px (sharp kinks), the original
    point is kept so the shape is never cut."""
    if len(pts) <= 2:
        return list(pts)
    cand = [pts[0]]
    run = 0.0
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        dx, dy = bx - ax, by - ay
        hits = []
        if dx:
            for k in range(math.ceil(min(ax, bx)), math.floor(max(ax, bx)) + 1):
                u = (k - ax) / dx
                y = ay + dy * u
                if 0 < u <= 1 and abs(y - round(y)) < tol:
                    hits.append((u, k, y))
        if dy:
            for k in range(math.ceil(min(ay, by)), math.floor(max(ay, by)) + 1):
                u = (k - ay) / dy
                x = ax + dx * u
                if 0 < u <= 1 and abs(x - round(x)) < tol:
                    hits.append((u, x, k))
        seg = math.hypot(dx, dy)
        if hits:
            hits.sort()
            cand.extend((x, y) for _, x, y in hits)
            run = seg * (1 - hits[-1][0])
        else:
            run += seg
            if run > max_gap:
                cand.append((bx, by))
                run = 0.0
    if cand[-1] != pts[-1]:
        cand.append(pts[-1])
    return simplify(cand, 0.12)


def flat(pts):
    return [v for p in pts for v in p]


def nice_step(rng, target_ticks):
    raw = rng / target_ticks
    mag = 10 ** math.floor(math.log10(raw))
    n = raw / mag
    return (1 if n <= 1 else 2 if n <= 2 else 5 if n <= 5 else 10) * mag


class App:
    def __init__(self, root):
        self.root = root
        root.title("Roller Coaster Designer")
        root.geometry("1280x800")
        root.minsize(1000, 680)
        root.configure(bg=C["bg"])

        # Fonts: system font for text, a fixed-width font for numbers (digits don't jump).
        base = tkfont.nametofont("TkDefaultFont")
        fixed = tkfont.nametofont("TkFixedFont").actual("family")
        size = base.actual("size")
        self.f_text = tkfont.Font(family=base.actual("family"), size=size)
        self.f_small = tkfont.Font(family=base.actual("family"), size=max(9, size - 2))
        self.f_head = tkfont.Font(family=base.actual("family"), size=size + 1, weight="bold")
        self.f_value = tkfont.Font(family=fixed, size=size + 1)
        self.f_canvas = tkfont.Font(family=base.actual("family"), size=max(9, size - 2))
        self.f_canvas_b = tkfont.Font(family=base.actual("family"), size=max(9, size - 2), weight="bold")

        # State
        self.points = []          # [(x, y)] ft, increasing x
        self.exact = None         # ExactTrack while the Validation track is unedited
        self.v0_mph = 5.0
        self.selected = -1
        self.highlighted = -1     # index into model.failures
        self.model = None
        self.ride = None
        self.dragging = -1
        self.after_id = None
        self.last_t = 0.0
        self.msg_after = None
        self.view = None          # track canvas transform
        self._paused_bottom = False
        self.path = None          # Feature 1: the open .coaster file, or None (Untitled)
        self.dirty = False        # unsaved changes since the last save, open or preset
        self._quiet = False       # set while the app itself changes settings

        self._style()
        self._build_menu()
        self._build_layout()
        self.load_preset("validation")
        root.protocol("WM_DELETE_WINDOW", self.quit_app)

    # ------------------------------------------------------------------ UI build
    def _style(self):
        st = ttk.Style(self.root)
        # "clam" draws every widget itself, so the colours below hold on macOS, Windows and
        # Linux, and in the system dark mode (the native macOS theme would go dark).
        st.theme_use("clam")
        st.configure(".", background=C["surface"], foreground=C["text"], font=self.f_text)
        st.configure("TFrame", background=C["bg"])
        st.configure("Panel.TFrame", background=C["surface"])
        st.configure("TLabel", background=C["surface"], foreground=C["text"], font=self.f_text)
        st.configure("Muted.TLabel", foreground=C["muted"], font=self.f_small)
        st.configure("Head.TLabel", font=self.f_head)
        st.configure("Value.TLabel", font=self.f_value)
        st.configure("Status.TLabel", background=C["bg"], foreground=C["muted"], font=self.f_small)
        st.configure("Pass.TLabel", foreground="#ffffff", background="#2f855a", font=self.f_head)
        st.configure("Fail.TLabel", foreground="#ffffff", background=C["pos"], font=self.f_head)
        st.configure("TCheckbutton", background=C["surface"], font=self.f_text)
        st.configure("Bar.TCheckbutton", background=C["surface"], font=self.f_text)
        st.configure("Small.TCheckbutton", background=C["surface"], foreground=C["muted"], font=self.f_small)
        st.configure("Treeview", font=self.f_small, rowheight=self.f_small.metrics("linespace") + 6,
                     background=C["surface"], fieldbackground=C["surface"], foreground=C["text"])
        st.configure("Treeview.Heading", font=self.f_small, background=C["surface2"], foreground=C["text"])
        st.map("Treeview", background=[("selected", blend(C["accent"], "#ffffff", 0.75))],
               foreground=[("selected", C["text"])])
        # Widgets that the native themes colour themselves (light on every OS, even in dark mode)
        st.configure("TButton", background=C["surface2"], foreground=C["text"], bordercolor=C["border"],
                     font=self.f_text, padding=(8, 3))
        st.map("TButton", background=[("disabled", C["surface"]), ("active", C["border"])],
               foreground=[("disabled", blend(C["muted"], "#ffffff", 0.4))])
        st.configure("TEntry", fieldbackground=C["surface"], foreground=C["text"], bordercolor=C["border"],
                     insertcolor=C["text"])
        st.map("TEntry", fieldbackground=[("disabled", C["surface2"])])
        st.configure("TCombobox", fieldbackground=C["surface"], background=C["surface2"],
                     foreground=C["text"], bordercolor=C["border"], arrowcolor=C["text"])
        st.map("TCombobox", fieldbackground=[("readonly", C["surface"])],
               selectbackground=[("readonly", C["surface"])], selectforeground=[("readonly", C["text"])])
        st.map("TCheckbutton", background=[("active", C["surface"])])
        st.configure("TSeparator", background=C["border"])
        st.configure("Vertical.TScrollbar", background=C["surface2"], troughcolor=C["surface"],
                     bordercolor=C["border"], arrowcolor=C["muted"])
        self.root.option_add("*TCombobox*Listbox.background", C["surface"])
        self.root.option_add("*TCombobox*Listbox.foreground", C["text"])

    def _build_menu(self):
        mod, key = ("Command", "Cmd") if IS_MAC else ("Control", "Ctrl")
        menubar = tk.Menu(self.root)
        filemenu = tk.Menu(menubar, tearoff=False)
        filemenu.add_command(label="Open…", command=self.open_file, accelerator=f"{key}+O")
        filemenu.add_command(label="Save", command=self.save, accelerator=f"{key}+S")
        filemenu.add_command(label="Save As…", command=self.save_as, accelerator=f"{key}+Shift+S")
        filemenu.add_separator()
        filemenu.add_command(label="Export Ride Data (CSV)…", command=self.export_csv, accelerator=f"{key}+E")
        filemenu.add_separator()
        filemenu.add_command(label="Quit", command=self.quit_app, accelerator=f"{key}+Q")
        menubar.add_cascade(label="File", menu=filemenu)
        self.root.config(menu=menubar)

        def shortcut(func):
            return lambda e: (func(), "break")[1]
        self.root.bind_all(f"<{mod}-o>", shortcut(self.open_file))
        self.root.bind_all(f"<{mod}-s>", shortcut(self.save))
        self.root.bind_all(f"<{mod}-S>", shortcut(self.save_as))          # with Shift
        self.root.bind_all(f"<{mod}-Shift-s>", shortcut(self.save_as))
        self.root.bind_all(f"<{mod}-e>", shortcut(self.export_csv))
        if IS_MAC:   # Cmd+Q and the app menu's Quit go through the unsaved-changes check
            self.root.createcommand("tk::mac::Quit", self.quit_app)
        else:
            self.root.bind_all("<Control-q>", shortcut(self.quit_app))

    def _build_layout(self):
        root = self.root
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)

        main = ttk.Frame(root, padding=(10, 8, 10, 0))
        main.grid(row=0, column=0, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(2, weight=3)
        main.rowconfigure(3, weight=2)

        # Toolbar: ride controls and settings
        bar = ttk.Frame(main, style="Panel.TFrame", padding=(10, 6))
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        self._build_toolbar(bar)

        # Banner / hint line above the track
        self.banner = tk.Label(main, anchor="w", padx=10, pady=4, font=self.f_text,
                               bg=C["surface2"], fg=C["text"])
        self.banner.grid(row=1, column=0, sticky="ew", pady=(0, 6))

        # Track canvas
        self.cv = tk.Canvas(main, bg=C["surface"], highlightthickness=1,
                            highlightbackground=C["border"], cursor="crosshair")
        self.cv.grid(row=2, column=0, sticky="nsew")
        self.cv.bind("<Configure>", lambda e: self.draw_track())
        self.cv.bind("<ButtonPress-1>", self.on_press)
        self.cv.bind("<B1-Motion>", self.on_drag)
        self.cv.bind("<ButtonRelease-1>", self.on_release)
        self.cv.bind("<Double-Button-1>", self.on_double)
        for seq in ("<Button-2>", "<Button-3>") + (("<Control-Button-1>",) if IS_MAC else ()):
            self.cv.bind(seq, self.on_right)

        # Plots
        plots = ttk.Frame(main)
        plots.grid(row=3, column=0, sticky="nsew", pady=(8, 0))
        plots.columnconfigure(0, weight=1, uniform="p")
        plots.columnconfigure(1, weight=1, uniform="p")
        plots.rowconfigure(0, weight=1)
        self.pv = tk.Canvas(plots, bg=C["surface"], highlightthickness=1,
                            highlightbackground=C["border"], height=180)
        self.pg = tk.Canvas(plots, bg=C["surface"], highlightthickness=1,
                            highlightbackground=C["border"], height=180)
        self.pv.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        self.pg.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        # Feature 2: export under the plots
        exp = ttk.Frame(plots)
        exp.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Button(exp, text="Export CSV…", command=self.export_csv).grid(row=0, column=0)
        ttk.Label(exp, style="Status.TLabel",
                  text="Saves s, x, h, θ, R, v and n for every 1 ft of track, for Excel.").grid(
            row=0, column=1, sticky="w", padx=(8, 0))
        self.pv.bind("<Configure>", lambda e: self.draw_plots())
        self.pg.bind("<Configure>", lambda e: self.draw_plots())

        # Side panel
        panel = ttk.Frame(main, style="Panel.TFrame", padding=12)
        panel.grid(row=1, column=1, rowspan=3, sticky="ns", padx=(10, 0))
        panel.columnconfigure(0, weight=1)
        self._build_panel(panel)

        # Status line
        self.status = ttk.Label(root, style="Status.TLabel", anchor="w", padding=(12, 4))
        self.status.grid(row=1, column=0, sticky="ew")

    def _section(self, parent, row, title):
        ttk.Label(parent, text=title, style="Head.TLabel").grid(row=row, column=0, sticky="w",
                                                                 pady=(8 if row else 0, 2))
        f = ttk.Frame(parent, style="Panel.TFrame")
        f.grid(row=row + 1, column=0, sticky="ew")
        return f

    def _build_toolbar(self, f):
        self.btn_play = ttk.Button(f, text="Play", width=6, command=self.play)
        self.btn_pause = ttk.Button(f, text="Pause", width=6, command=self.pause)
        self.btn_reset = ttk.Button(f, text="Reset", width=6, command=self.reset_ride)
        col = 0
        for b in (self.btn_play, self.btn_pause, self.btn_reset):
            b.grid(row=0, column=col, padx=(0, 4))
            col += 1

        def gap():
            nonlocal col
            ttk.Separator(f, orient="vertical").grid(row=0, column=col, sticky="ns", padx=6)
            col += 1

        def add(w, padx=(0, 4)):
            nonlocal col
            w.grid(row=0, column=col, padx=padx)
            col += 1

        gap()
        add(ttk.Label(f, text="Initial speed v0"))
        self.v0_var = tk.StringVar()
        self.v0_entry = ttk.Entry(f, textvariable=self.v0_var, width=6, justify="right")
        add(self.v0_entry)
        add(ttk.Label(f, text="mph"))
        self.v0_entry.bind("<Return>", lambda e: self.commit_v0())
        self.v0_entry.bind("<FocusOut>", lambda e: self.commit_v0())
        self.v0_var.trace_add("write", lambda *a: self.live_v0())

        gap()
        add(ttk.Label(f, text="Playback speed"))
        self.play_var = tk.StringVar(value="1×")
        add(ttk.Combobox(f, textvariable=self.play_var, values=list(PLAYBACK), width=5, state="readonly"))

        gap()
        add(ttk.Label(f, text="Preset"))
        self.preset_var = tk.StringVar()
        self.preset_names = {v["label"]: k for k, v in P.PRESETS.items()}
        cb = ttk.Combobox(f, textvariable=self.preset_var, values=list(self.preset_names),
                          width=15, state="readonly")
        add(cb)
        cb.bind("<<ComboboxSelected>>", lambda e: self.on_preset())

    def _build_panel(self, panel):
        # --- Selected point
        f = self._section(panel, 0, "Selected point")
        self.pt_x, self.pt_y = tk.StringVar(), tk.StringVar()
        ttk.Label(f, text="x").grid(row=0, column=0, sticky="w")
        self.ex = ttk.Entry(f, textvariable=self.pt_x, width=7, justify="right")
        self.ex.grid(row=0, column=1, padx=(4, 2))
        ttk.Label(f, text="ft").grid(row=0, column=2, sticky="w", padx=(0, 8))
        ttk.Label(f, text="y").grid(row=0, column=3, sticky="w")
        self.ey = ttk.Entry(f, textvariable=self.pt_y, width=7, justify="right")
        self.ey.grid(row=0, column=4, padx=(4, 2))
        ttk.Label(f, text="ft").grid(row=0, column=5, sticky="w", padx=(0, 6))
        self.btn_apply = ttk.Button(f, text="Apply", width=6, command=self.apply_typed)
        self.btn_apply.grid(row=0, column=6)
        for e in (self.ex, self.ey):
            e.bind("<Return>", lambda ev: self.apply_typed())
        self.pt_hint = ttk.Label(f, style="Muted.TLabel")
        self.pt_hint.grid(row=1, column=0, columnspan=4, sticky="w", pady=(2, 0))
        self.snap_var = tk.BooleanVar(value=True)
        self.snap_var.trace_add("write", lambda *a: self.set_dirty())
        ttk.Checkbutton(f, text="Snap to 5 ft grid", variable=self.snap_var,
                        style="Small.TCheckbutton").grid(row=1, column=4, columnspan=3, sticky="e", pady=(2, 0))

        # --- Live readouts
        f = self._section(panel, 2, "Live readouts")
        f.columnconfigure(1, weight=1)
        self.ro_where = ttk.Label(f.master, style="Muted.TLabel")
        self.ro_where.grid(row=2, column=0, sticky="e", pady=(8, 2))
        self.pause_bottom_var = tk.BooleanVar(value=True)
        self.pause_bottom_cb = ttk.Checkbutton(
            f, text="Pause at valley bottom (Validation track)", variable=self.pause_bottom_var,
            style="Small.TCheckbutton")
        self.pause_bottom_cb.grid(row=11, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.ro = {}
        rows = [("speed", "Speed"), ("g", "Vertical g-force"), ("h", "Height h"),
                ("theta", "Track angle θ"), ("r", "Radius of curvature R"),
                ("s", "Distance along track s")]
        for i, (key, label) in enumerate(rows, start=1):
            ttk.Label(f, text=label).grid(row=i, column=0, sticky="w")
            val = ttk.Label(f, style="Value.TLabel", anchor="e")
            val.grid(row=i, column=1, sticky="e", padx=(8, 4))
            unit = ttk.Label(f, style="Muted.TLabel", width=12)
            unit.grid(row=i, column=2, sticky="w")
            self.ro[key] = (val, unit)

        self.energy = tk.Canvas(f, width=200, height=12, bg=C["surface2"], highlightthickness=0)
        self.energy.grid(row=8, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        self.energy_lbl = ttk.Label(f, style="Muted.TLabel", wraplength=330)
        self.energy_lbl.grid(row=9, column=0, columnspan=3, sticky="w")

        # --- Ride summary
        f = self._section(panel, 4, "Ride summary")
        f.columnconfigure(1, weight=1)
        self.sum = {}
        for i, (key, label) in enumerate([("vmax", "Max speed"), ("gmax", "Max g-force"),
                                          ("gmin", "Min g-force"), ("len", "Track length")]):
            ttk.Label(f, text=label).grid(row=i, column=0, sticky="w")
            val = ttk.Label(f, style="Value.TLabel", anchor="e")
            val.grid(row=i, column=1, sticky="e", padx=(8, 4))
            at = ttk.Label(f, style="Muted.TLabel", width=12)
            at.grid(row=i, column=2, sticky="w")
            self.sum[key] = (val, at)
        self.badge = ttk.Label(f.master, padding=(8, 0))
        self.badge.grid(row=4, column=0, sticky="e", pady=(8, 2))

        # --- Failure list
        f = self._section(panel, 6, "Failures (select one to highlight it)")
        f.columnconfigure(0, weight=1)
        self.flist = ttk.Treeview(f, columns=("where", "worst"), show="tree headings",
                                  height=4, selectmode="browse")
        self.flist.heading("#0", text="Type")
        self.flist.heading("where", text="Location")
        self.flist.heading("worst", text="Worst value")
        self.flist.column("#0", width=150, stretch=False)
        self.flist.column("where", width=80, stretch=False)
        self.flist.column("worst", width=90, stretch=True)
        for t, col in FAIL_COLOR.items():
            self.flist.tag_configure(t, foreground=col)
        self.flist.grid(row=0, column=0, sticky="ew")
        sb = ttk.Scrollbar(f, orient="vertical", command=self.flist.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.flist.configure(yscrollcommand=sb.set)
        self.flist.bind("<<TreeviewSelect>>", self.on_failure_select)
        self.flist.bind("<Button-1>", self.on_failure_click)

    # ------------------------------------------------------------------ messages
    def say(self, text):
        self.status.config(text=text)
        if self.msg_after:
            self.root.after_cancel(self.msg_after)
        self.msg_after = self.root.after(3500, lambda: self.status.config(text="")) if text else None

    # ------------------------------------------------------------------ model changes
    def mark_custom(self):
        self.exact = None
        self.set_preset_label("Custom")
        self.set_dirty()

    def set_preset_label(self, text):
        self.preset_var.set(text)
        self._preset_label = text

    # ------------------------------------------------------------------ Feature 1: files
    def set_dirty(self, dirty=True):
        if self._quiet:
            return
        self.dirty = dirty
        self.update_title()

    def update_title(self):
        name = os.path.basename(self.path) if self.path else "Untitled"
        self.root.title(f"{name}{' *' if self.dirty else ''} — Roller Coaster Designer")
        if IS_MAC:
            try:   # the dot in the window's close button
                self.root.wm_attributes("-modified", self.dirty)
            except tk.TclError:
                pass

    def ask_save_changes(self, action):
        """Save / Don't Save / Cancel. Returns "save", "discard" or "cancel"."""
        name = os.path.basename(self.path) if self.path else "Untitled"
        dlg = tk.Toplevel(self.root)
        dlg.title("Unsaved changes")
        dlg.configure(bg=C["surface"])
        dlg.transient(self.root)
        dlg.resizable(False, False)
        result = {"v": "cancel"}

        def done(v):
            result["v"] = v
            dlg.destroy()

        frm = ttk.Frame(dlg, style="Panel.TFrame", padding=16)
        frm.grid()
        ttk.Label(frm, text=f"Save the changes to “{name}” before {action}?", style="Head.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(frm, text="If you don't save, your changes will be lost.", style="Muted.TLabel").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 12))
        ttk.Button(frm, text="Don't Save", command=lambda: done("discard")).grid(row=2, column=0, sticky="w")
        ttk.Button(frm, text="Cancel", command=lambda: done("cancel")).grid(row=2, column=1, padx=(40, 6))
        save_btn = ttk.Button(frm, text="Save", command=lambda: done("save"))
        save_btn.grid(row=2, column=2)
        dlg.bind("<Return>", lambda e: done("save"))
        dlg.bind("<Escape>", lambda e: done("cancel"))
        dlg.protocol("WM_DELETE_WINDOW", lambda: done("cancel"))
        dlg.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dlg.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + 120
        dlg.geometry(f"+{x}+{y}")
        dlg.grab_set()
        save_btn.focus_set()
        self.root.wait_window(dlg)
        return result["v"]

    def confirm_discard(self, action):
        """True when it's fine to replace the current design (saved, or the user chose)."""
        if not self.dirty:
            return True
        choice = self.ask_save_changes(action)
        if choice == "save":
            return self.save()
        return choice == "discard"

    def open_file(self):
        if not self.confirm_discard("opening another design"):
            return
        path = filedialog.askopenfilename(
            parent=self.root, title="Open track design",
            filetypes=[("Roller coaster designs", "*" + P.FILE_EXT), ("All files", "*")])
        if not path:
            return
        try:
            d = P.open_design(path)
        except P.DesignFileError as e:
            messagebox.showerror("Can't open this design", f"{os.path.basename(path)}\n\n{e}", parent=self.root)
            self.say(f"Couldn't open {os.path.basename(path)}; the current design is unchanged.")
            return
        self._quiet = True
        try:
            self.exact = P.build_validation_track() if d["validation_track"] else None
            self.points = list(self.exact.points) if self.exact else list(d["points"])
            self.v0_mph = d["v0_mph"]
            self._set_v0_text(self.v0_mph)
            self.snap_var.set(d["snap"])
            self.set_preset_label(P.PRESETS["validation"]["label"] if self.exact else "Custom")
        finally:
            self._quiet = False
        self.selected = -1
        self.highlighted = -1
        self.ride = None
        self.path = path
        self.set_dirty(False)
        self.track_changed(f"Opened {os.path.basename(path)}.")

    def save(self):
        """Save to the open file (or ask for a name). Returns True when saved."""
        if not self.path:
            return self.save_as()
        return self._write(self.path)

    def save_as(self):
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Save track design", defaultextension=P.FILE_EXT,
            initialfile=os.path.basename(self.path) if self.path else "Untitled" + P.FILE_EXT,
            filetypes=[("Roller coaster designs", "*" + P.FILE_EXT)])
        if not path:
            return False
        return self._write(path)

    def _write(self, path):
        try:
            P.save_design(path, self.points, self.v0_mph, self.snap_var.get(), self.exact is not None)
        except OSError as e:
            messagebox.showerror("Can't save this design",
                                 f"{os.path.basename(path)}\n\nThe file couldn't be written "
                                 f"({e.strerror or e}).", parent=self.root)
            return False
        self.path = path
        self.set_dirty(False)
        self.say(f"Saved {os.path.basename(path)}.")
        return True

    # ------------------------------------------------------------------ Feature 2: CSV export
    def export_csv(self):
        base = os.path.splitext(os.path.basename(self.path))[0] if self.path else "Untitled"
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Export ride data", defaultextension=".csv",
            initialfile=f"{base} ride data.csv", filetypes=[("CSV (Excel)", "*.csv")])
        if not path:
            return
        try:
            n = P.write_results_csv(path, self.model)
        except OSError as e:
            messagebox.showerror("Can't export the ride data",
                                 f"{os.path.basename(path)}\n\nThe file couldn't be written "
                                 f"({e.strerror or e}).", parent=self.root)
            return
        note = (f" The track past the rollback point at s = {self.model.samples[self.model.rollback_index].s:.0f} ft "
                "is left out." if self.model.rollback_index != -1 else "")
        self.say(f"Exported {n} rows to {os.path.basename(path)}.{note}")

    def quit_app(self):
        if self.confirm_discard("quitting"):
            self.stop_timer()
            self.root.destroy()

    def track_changed(self, message=None):
        """Rebuild the model and refresh everything. A ride in progress is reset,
        because the car's position and speed belong to the old track."""
        self.model = P.build_model(self.points, self.v0_mph, self.exact)
        if self.highlighted >= len(self.model.failures):
            self.highlighted = -1
        was_riding = self.ride is not None and (self.ride.phase != "ready" or self.ride.s > 0)
        self.stop_timer()
        self.ride = P.Ride(self.model)
        self._paused_bottom = False
        self.update_point_panel()
        self.render_failure_list()
        self.update_summary()
        self.render_all()
        if was_riding:
            self.say("Track changed: the ride was reset to the start.")
        elif message:
            self.say(message)

    def load_preset(self, name):
        pr = P.PRESETS[name]
        if name == "validation":
            self.exact = P.build_validation_track()
            self.points = list(self.exact.points)
        else:
            self.exact = None
            self.points = [(float(x), float(y)) for x, y in pr["pts"]]
        self.v0_mph = pr["v0"]
        self._set_v0_text(self.v0_mph)
        self.set_preset_label(pr["label"])
        self.path = None              # a preset starts a new, untitled design
        self.dirty = False
        self.update_title()
        self.selected = -1
        self.highlighted = -1
        self.ride = None
        self.track_changed()
        self.say(f"Loaded preset: {pr['label']}.")

    def on_preset(self):
        name = self.preset_names.get(self.preset_var.get())
        if not name:
            return
        if not self.confirm_discard("loading a preset"):
            self.preset_var.set(self._preset_label)     # put the drop-down back
            return
        self.load_preset(name)

    # v0: live while typing when valid; invalid values are rejected on commit.
    def _set_v0_text(self, mph):
        self._v0_quiet = True
        self.v0_var.set(f"{mph:g}")
        self._v0_quiet = False

    def _parse_v0(self):
        try:
            v = float(self.v0_var.get().strip())
        except ValueError:
            return None
        return v if math.isfinite(v) and 0 <= v <= P.V0_MAX_MPH else None

    def live_v0(self):
        if getattr(self, "_v0_quiet", False) or self.model is None:
            return
        v = self._parse_v0()
        if v is not None and v != self.v0_mph:
            self.v0_mph = v
            self.set_dirty()
            self.track_changed()

    def commit_v0(self):
        if self._parse_v0() is None:
            self.say(f"Initial speed must be a number from 0 to {P.V0_MAX_MPH:.0f} mph; "
                     f"kept {self.v0_mph:g} mph.")
            self._set_v0_text(self.v0_mph)

    # ------------------------------------------------------------------ point editing
    def update_point_panel(self):
        has = 0 <= self.selected < len(self.points)
        state = "normal" if has else "disabled"
        for w in (self.ex, self.ey, self.btn_apply):
            w.configure(state=state)
        if has:
            x, y = self.points[self.selected]
            self.pt_x.set(f"{x:g}")
            self.pt_y.set(f"{y:g}")
            self.pt_hint.config(text=f"Point {self.selected + 1} of {len(self.points)} (4–20 allowed)")
        else:
            self.pt_x.set("")
            self.pt_y.set("")
            self.pt_hint.config(text=f"None selected · {len(self.points)} points (4–20)")

    def apply_typed(self):
        i = self.selected
        if not (0 <= i < len(self.points)):
            return
        try:
            x, y = float(self.pt_x.get()), float(self.pt_y.get())
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError
        except ValueError:
            self.say("x and y must be numbers in ft.")
            self.update_point_panel()
            return
        err = P.check_typed_point(self.points, i, x, y)
        if err:
            self.say(err)
            self.update_point_panel()
            return
        self.points[i] = (P.round2(x), P.round2(y))
        self.mark_custom()
        self.track_changed("Point moved.")

    # Canvas transform: world ft <-> screen px, equal scale on both axes
    def _compute_view(self):
        w, h = self.cv.winfo_width(), self.cv.winfo_height()
        pl, pr, pt, pb = 44, 18, 26, 40
        scale = max(0.1, min((w - pl - pr) / P.WORLD_W, (h - pt - pb) / P.WORLD_H))
        ox = pl + ((w - pl - pr) - P.WORLD_W * scale) / 2
        oy = pt + P.WORLD_H * scale + ((h - pt - pb) - P.WORLD_H * scale) / 2
        self.view = (scale, ox, oy, w, h)

    def to_screen(self, x, y):
        scale, ox, oy, _, _ = self.view
        return ox + x * scale, oy - y * scale

    def to_world(self, sx, sy):
        scale, ox, oy, _, _ = self.view
        return (sx - ox) / scale, (oy - sy) / scale

    def hit_test(self, sx, sy):
        best, bd = -1, HIT_RADIUS
        for i, (x, y) in enumerate(self.points):
            px, py = self.to_screen(x, y)
            d = math.hypot(px - sx, py - sy)
            if d <= bd:
                best, bd = i, d
        return best

    def on_press(self, ev):
        if self.view is None:
            return
        i = self.hit_test(ev.x, ev.y)
        self.selected = i
        self.dragging = i
        self.update_point_panel()
        self.draw_track()

    def on_drag(self, ev):
        i = self.dragging
        if i < 0:
            return
        self._drag_pos = (ev.x, ev.y)
        if not getattr(self, "_drag_pending", False):
            self._drag_pending = True
            self.root.after_idle(self._apply_drag)

    def _apply_drag(self):
        """Apply only the latest mouse position: one rebuild per screen update, so
        dragging stays smooth even when the mouse sends events faster than we draw."""
        self._drag_pending = False
        i = self.dragging
        if i < 0 or i >= len(self.points):
            return
        x, y = self.to_world(*self._drag_pos)
        nx, ny = P.constrain_drag(self.points, i, x, y, self.snap_var.get())
        if (nx, ny) != self.points[i]:
            self.points[i] = (nx, ny)
            self.mark_custom()
            self.track_changed()

    def on_release(self, ev):
        if getattr(self, "_drag_pending", False):
            self._apply_drag()
        self.dragging = -1

    def on_double(self, ev):
        if self.view is None or self.hit_test(ev.x, ev.y) >= 0:
            return
        x, y = self.to_world(ev.x, ev.y)
        if not (0 <= x <= P.WORLD_W and 0 <= y <= P.WORLD_H):
            return
        pts, idx = P.insert_point(self.points, x, y, self.snap_var.get())
        if pts is None:
            self.say(idx)
            return
        self.points = pts
        self.selected = idx
        self.mark_custom()
        self.track_changed("Point added.")

    def on_right(self, ev):
        i = self.hit_test(ev.x, ev.y)
        if i < 0:
            return
        if len(self.points) <= P.MIN_POINTS:
            self.say(f"Can't delete: minimum is {P.MIN_POINTS} points.")
            return
        del self.points[i]
        if self.selected == i:
            self.selected = -1
        elif self.selected > i:
            self.selected -= 1
        self.mark_custom()
        self.track_changed("Point deleted.")

    # ------------------------------------------------------------------ ride
    def play(self):
        if self.ride.phase in ("ready", "done", "rolledback", "stuck"):
            self._paused_bottom = False      # a fresh ride may pause at the valley bottom again
        self.ride.start()
        self.last_t = time.perf_counter()
        if self.after_id is None:
            self.after_id = self.root.after(16, self.tick)
        self.render_ride()

    def pause(self):
        self.ride.playing = False
        self.stop_timer()
        self.render_ride()

    def reset_ride(self):
        self.stop_timer()
        self.ride.reset(self.model)
        self.render_ride()

    def stop_timer(self):
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None

    def tick(self):
        self.after_id = None
        now = time.perf_counter()
        dt = min(0.05, max(0.0, now - self.last_t)) * PLAYBACK.get(self.play_var.get(), 1.0)
        self.last_t = now
        pause_at = (self.exact.s_bottom if self.exact and self.pause_bottom_var.get()
                    and self.v0_mph == 0 and not getattr(self, "_paused_bottom", False) else None)
        if self.ride.advance(dt, pause_at):
            self._paused_bottom = True
            self.say("Paused at the valley bottom. Compare with the hand calculation: "
                     "48.92 mph, 71.75 ft/s, 2.60 g, R = 100.0 ft.")
        self.render_ride()
        if self.ride.playing:
            self.after_id = self.root.after(16, self.tick)

    # ------------------------------------------------------------------ rendering
    def render_all(self):
        self.draw_track()
        self.draw_plots()
        self.update_readouts()
        self.update_banner()
        self.update_buttons()

    def render_ride(self):
        self.draw_car()
        self.draw_cursors()
        self.update_readouts()
        self.update_banner()
        self.update_buttons()

    def update_buttons(self):
        r = self.ride
        self.btn_play.configure(state="disabled" if r.playing else "normal",
                                text="Resume" if r.phase in ("forward", "back") else "Play")
        self.btn_pause.configure(state="normal" if r.playing else "disabled")
        self.pause_bottom_cb.configure(state="normal" if self.exact else "disabled")

    def update_banner(self):
        r, m = self.ride, self.model
        if r.phase == "rolledback":
            text = (f"Rollback. The car couldn't get over the hill near s = {r.turn_s:.0f} ft, "
                    f"rolled back and stopped at s = {r.s:.0f} ft.")
            bg, fg = blend(C["roll"], "#ffffff", 0.8), C["text"]
        elif r.phase == "done":
            S, n = m.samples, len(m.failures)
            text = (f"Ride complete. Max {P.to_mph(S[m.kv].v):.2f} mph · max {P.signed(S[m.kg_max].n, 2)} g · "
                    f"min {P.signed(S[m.kg_min].n, 2)} g · "
                    + (f"FAIL, {n} failure{'s' if n > 1 else ''} (see the failure list)." if n else "PASS."))
            bg, fg = blend(C["accent"], "#ffffff", 0.85), C["text"]
        elif r.phase == "stuck":
            text = "The car can't move. It starts at rest (v0 = 0 mph) on level track."
            bg, fg = blend(C["roll"], "#ffffff", 0.8), C["text"]
        else:
            text = ("Drag points to shape the track · double-click to add · right-click to delete · "
                    "press Play to ride.")
            bg, fg = C["surface2"], C["muted"]
        self.banner.config(text=text, bg=bg, fg=fg)

    # --- track canvas
    def draw_track(self):
        cv, m = self.cv, self.model
        if m is None or cv.winfo_width() < 50:
            return
        self._compute_view()
        scale, ox, oy, w, h = self.view
        x0, x1 = ox, ox + P.WORLD_W * scale
        y_top, y_bot = oy - P.WORLD_H * scale, oy
        if self.view != getattr(self, "_static_view", None):
            cv.delete("all")
            self._draw_static(x0, x1, y_top, y_bot)
            self._static_view = self.view
        else:
            cv.delete("dyn")
        first_dyn = max(cv.find_all(), default=0)

        # Dashed line at h0
        sy = oy - m.h0 * scale
        cv.create_line(x0, sy, x1, sy, fill=C["muted"], dash=(6, 4))

        # Track: the part past a rollback point is drawn faded.
        cut = m.samples[m.rollback_index].s if m.rollback_index != -1 else math.inf
        reach = [self.to_screen(x, y) for x, y, s in m.dense if s <= cut]
        beyond = [self.to_screen(x, y) for x, y, s in m.dense if s > cut]
        if len(reach) >= 2:
            cv.create_line(*flat(smooth_path(reach)), fill=C["track"], width=3, capstyle="round")
        if len(beyond) >= 2:
            cv.create_line(*flat(smooth_path(beyond)), fill=blend(C["track"], "#ffffff", 0.7), width=3,
                           capstyle="round")

        # Failure sections
        for i, f in enumerate(m.failures):
            coords = self._range_coords(f)
            col = FAIL_COLOR[f.type]
            if i == self.highlighted:
                cv.create_line(*coords, fill=blend(col, "#ffffff", 0.65), width=16, capstyle="round")
            cv.create_line(*coords, fill=col, width=6, capstyle="round")

        # Control points
        for i, (x, y) in enumerate(self.points):
            px, py = self.to_screen(x, y)
            if i == self.selected:
                cv.create_oval(px - 14, py - 14, px + 14, py + 14, outline="",
                               fill=blend(C["accent"], "#ffffff", 0.8))
                r = 7.5
                cv.create_oval(px - r, py - r, px + r, py + r, fill=C["accent"], outline=C["accent"], width=2)
            else:
                r = 6
                cv.create_oval(px - r, py - r, px + r, py + r, fill=C["surface"], outline=C["track"], width=2)

        # h0 label just right of the first point (the track leaves from there), on a
        # white backing so the track or grid never hides it.
        lx, ly = self.to_screen(self.points[0][0], m.h0)
        lbl = cv.create_text(min(lx + 14, x1 - 90), ly - 4, text=f"h0 = {m.h0:.2f} ft", anchor="sw",
                             fill=C["muted"], font=self.f_canvas)
        bx = cv.bbox(lbl)
        cv.tag_lower(cv.create_rectangle(bx[0] - 2, bx[1], bx[2] + 2, bx[3], fill=C["surface"], outline=""), lbl)

        self._draw_failure_markers()
        for item in cv.find_all():
            if item > first_dyn:
                cv.addtag_withtag("dyn", item)
        self.draw_car()

    def _draw_static(self, x0, x1, y_top, y_bot):
        """Grid, tick labels, axis titles and ground: redrawn only when the canvas resizes."""
        cv = self.cv
        scale, ox, oy, _, _ = self.view
        for step, col in ((10, C["minor"]), (50, C["major"])):
            for x in range(0, int(P.WORLD_W) + 1, step):
                sx = ox + x * scale
                cv.create_line(sx, y_top, sx, y_bot, fill=col)
            for y in range(0, int(P.WORLD_H) + 1, step):
                sy = oy - y * scale
                cv.create_line(x0, sy, x1, sy, fill=col)
        for x in range(0, int(P.WORLD_W) + 1, 100 if scale * 100 >= 34 else 200):
            cv.create_text(ox + x * scale, y_bot + 6, text=str(x), anchor="n",
                           fill=C["muted"], font=self.f_canvas)
        for y in range(0, int(P.WORLD_H) + 1, 50):
            cv.create_text(x0 - 6, oy - y * scale, text=str(y), anchor="e",
                           fill=C["muted"], font=self.f_canvas)
        cv.create_text((x0 + x1) / 2, y_bot + 22, text="Horizontal distance x (ft)", anchor="n",
                       fill=C["muted"], font=self.f_canvas)
        cv.create_text(x0, y_top - 10, text="Height y (ft)", anchor="sw", fill=C["muted"], font=self.f_canvas)
        cv.create_line(x0, y_bot, x1, y_bot, fill=C["ground"], width=2.5)

    def _range_coords(self, f):
        S = self.model.samples
        a = max(0, f.k0 - 1) if f.k0 == f.k1 else f.k0
        b = min(len(S) - 1, f.k1 + 1) if f.k0 == f.k1 else f.k1
        return flat(smooth_path([self.to_screen(S[k].x, S[k].h) for k in range(a, b + 1)]))

    def _draw_failure_markers(self):
        cv, m = self.cv, self.model
        if not m.failures:
            return
        _, _, oy, w, _ = self.view
        bottom = oy - 2            # labels stay above the ground line, clear of the axis titles
        placed = []

        def overlaps(r):
            return any(r[0] < q[0] + q[2] and q[0] < r[0] + r[2] and
                       r[1] < q[1] + q[3] and q[1] < r[1] + r[3] for q in placed)

        icons = []
        for f in m.failures:
            smp = m.samples[f.kw]
            sx, sy = self.to_screen(smp.x, smp.h)
            placed.append((sx - 7, sy - 7, 14, 14))
            icons.append((sx, sy))
        labels = []
        lh = self.f_canvas_b.metrics("linespace") + 6
        for f, (sx, sy) in zip(m.failures, icons):
            text = f.label()
            lw = self.f_canvas_b.measure(text) + 12
            rect = None
            candidates = [(dx, dy) for dy in (-24, 24, -44, 44, -64, 64, -84, 84, -104, 104)
                          for dx in (0, -0.6 * lw, 0.6 * lw)]
            for dx, dy in candidates:
                r = (P.clamp(sx + dx - lw / 2, 2, w - lw - 2), sy + dy - lh / 2, lw, lh)
                if r[1] < 2 or r[1] + lh > bottom or overlaps(r):
                    continue
                rect = r
                break
            if rect is None:
                rect = (P.clamp(sx - lw / 2, 2, w - lw - 2), P.clamp(sy - 24 - lh / 2, 2, bottom - lh), lw, lh)
            placed.append(rect)
            labels.append((rect, text))
        for i, (f, (sx, sy), (rect, _)) in enumerate(zip(m.failures, icons, labels)):
            col = FAIL_COLOR[f.type]
            ey = rect[1] if rect[1] > sy else rect[1] + rect[3]
            cv.create_line(sx, sy, rect[0] + rect[2] / 2, ey, fill=col, width=1.5)
            r = 7 if i == self.highlighted else 5.5
            cv.create_oval(sx - r, sy - r, sx + r, sy + r, fill=col, outline=C["surface"], width=2)
        for i, (f, (rect, text)) in enumerate(zip(m.failures, labels)):
            x, y, lw, lh2 = rect
            cv.create_rectangle(x, y, x + lw, y + lh2, fill=C["surface"], outline=FAIL_COLOR[f.type],
                                width=2.5 if i == self.highlighted else 1.5)
            cv.create_text(x + lw / 2, y + lh2 / 2, text=text, fill=C["text"], font=self.f_canvas_b)

    def car_state(self):
        return self.model.sample_at(self.ride.s)

    def draw_car(self):
        cv, m = self.cv, self.model
        if m is None or self.view is None or self.ride is None:
            return
        cv.delete("car")
        p = self.car_state()
        sx, sy = self.to_screen(p.x, p.h)
        zone = next((f for f in m.failures if f.s0 - 0.5 <= p.s <= f.s1 + 0.5), None)
        scale = self.view[0]
        ln = P.clamp(24 * scale, 16, 26)
        ht = ln * 0.45
        c, s = math.cos(p.theta), math.sin(p.theta)

        def rot(dx, dy):  # dx along the track, dy up from the rail; screen y points down
            return sx + dx * c - dy * s, sy - (dx * s + dy * c)

        # Body as one thick stroke along the track: its two end points are the only
        # rounded coordinates, so the car keeps a steady shape while it moves.
        (ax, ay), (bx, by) = rot(-ln / 2, 3 + ht / 2), rot(ln / 2, 3 + ht / 2)
        cv.create_line(ax, ay, bx, by, width=ht, capstyle="butt",
                       fill=FAIL_COLOR[zone.type] if zone else C["accent"], tags=("car", "dyn"))
        for wx in (-ln * 0.3, ln * 0.3):
            cx, cy = rot(wx, 2)
            cv.create_oval(cx - 2.6, cy - 2.6, cx + 2.6, cy + 2.6, fill=C["track"], outline="", tags=("car", "dyn"))

    # --- plots
    def draw_plots(self):
        m = self.model
        if m is None:
            return
        S = m.samples
        v_max = max(P.to_mph(S[k].v) for k in range(m.reachable))
        g_lo = min(S[k].n for k in range(m.reachable))
        g_hi = max(S[k].n for k in range(m.reachable))
        v_step = nice_step(max(10, v_max * 1.1), 4)
        v_top = max(v_step, math.ceil(v_max * 1.05 / v_step) * v_step)
        self._draw_plot(self.pv, "Speed along track (mph)", "Speed (mph)", lambda smp: P.to_mph(smp.v),
                        0, v_top, v_step, lambda v: f"{v:.0f}", [])
        g_min = P.clamp(math.floor(min(-2, g_lo)), -8, -2)
        g_max = P.clamp(math.ceil(max(5, g_hi)), 5, 10)
        self._draw_plot(self.pg, "Vertical g-force along track (g)", "Vertical g-force (g)", lambda smp: smp.n,
                        g_min, g_max, nice_step(g_max - g_min, 5), lambda v: P.signed(v, 0),
                        [(P.G_MAX, C["pos"], "+4 g limit"), (P.G_MIN, C["neg"], "−1 g limit")])
        self.draw_cursors()

    def _plot_frame(self, cv):
        w, h = cv.winfo_width(), cv.winfo_height()
        return 52, w - 14, 26, h - 38, w, h   # px0, px1, py0, py1, w, h

    def _draw_plot(self, cv, title, ylabel, value, y_min, y_max, y_step, yfmt, thresholds):
        m = self.model
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 80 or h < 80:
            return
        cv.delete("all")
        px0, px1, py0, py1, _, _ = self._plot_frame(cv)
        L, S = m.L, m.samples
        X = lambda x: px0 + x / L * (px1 - px0)  # noqa: E731
        Y = lambda v: py1 - (v - y_min) / (y_max - y_min) * (py1 - py0)  # noqa: E731
        cv._xy = (X, Y, value, py0, py1)

        cv.create_text(px0, 6, text=title, anchor="nw", fill=C["text"], font=self.f_canvas_b)
        # Grid and ticks
        v = math.ceil(y_min / y_step) * y_step
        while v <= y_max + 1e-9:
            y = Y(v)
            cv.create_line(px0, y, px1, y, fill=C["minor"])
            cv.create_text(px0 - 5, y, text=yfmt(v), anchor="e", fill=C["muted"], font=self.f_canvas)
            v += y_step
        x_step = nice_step(L, max(2, int((px1 - px0) / 70)))
        i = 0
        while i * x_step <= L + 1e-9:
            x = X(i * x_step)
            cv.create_line(x, py0, x, py1, fill=C["minor"])
            cv.create_text(x, py1 + 4, text=f"{i * x_step:.0f}", anchor="n", fill=C["muted"], font=self.f_canvas)
            i += 1
        cv.create_text((px0 + px1) / 2, h - 4, text="Distance along track s (ft)", anchor="s",
                       fill=C["muted"], font=self.f_canvas)
        try:   # rotated text needs Tk 8.6+; the title carries the unit either way
            cv.create_text(12, (py0 + py1) / 2, text=ylabel, angle=90, fill=C["muted"], font=self.f_canvas)
        except tk.TclError:
            pass

        # Unreachable part past a rollback point
        if m.rollback_index != -1:
            xr = X(S[m.rollback_index].s)
            cv.create_rectangle(xr, py0, px1, py1, fill=C["surface2"], outline="")
            if px1 - xr > 70:
                cv.create_text((xr + px1) / 2, py0 + 12, text="unreachable", fill=C["muted"], font=self.f_canvas)
        # Failure ranges
        for k, f in enumerate(m.failures):
            xa, xb = X(max(0, f.s0 - 0.5)), X(min(L, f.s1 + 0.5))
            col = FAIL_COLOR[f.type]
            hl = k == self.highlighted
            cv.create_rectangle(xa, py0, max(xa + 2, xb), py1, fill=blend(col, "#ffffff", 0.6 if hl else 0.84),
                                outline=col if hl else "", width=1.5)
        # Threshold lines
        for tv, col, label in thresholds:
            if y_min <= tv <= y_max:
                y = Y(tv)
                cv.create_line(px0, y, px1, y, fill=col, width=1.5, dash=(6, 4))
                cv.create_text(px1 - 4, y - 2, text=label, anchor="se", fill=col, font=self.f_canvas)
        # Data line over the reachable samples
        line = [(X(S[k].s), P.clamp(Y(value(S[k])), py0, py1)) for k in range(m.reachable)]
        if len(line) >= 2:
            cv.create_line(*flat(smooth_path(line)), fill=C["accent"], width=2, capstyle="round")
        # Axes
        cv.create_line(px0, py0, px0, py1, px1, py1, fill=C["major"])

    def draw_cursors(self):
        if self.ride is None:
            return
        p = self.car_state()
        for cv in (self.pv, self.pg):
            cv.delete("cursor")
            xy = getattr(cv, "_xy", None)
            if not xy:
                continue
            X, Y, value, py0, py1 = xy
            x = X(p.s)
            cv.create_line(x, py0, x, py1, fill=C["text"], width=1.5, tags="cursor")
            y = Y(value(p))
            if py0 <= y <= py1:
                cv.create_oval(x - 4, y - 4, x + 4, y + 4, fill=C["text"], outline="", tags="cursor")

    # --- panel outputs
    def _set(self, key, value, unit):
        val, u = self.ro[key]
        val.config(text=value)
        u.config(text=unit)

    def update_readouts(self):
        r, m = self.ride, self.model
        p = self.car_state()
        paused = not r.playing and r.phase in ("forward", "back")
        self.ro_where.config(text=f"Car at s = {p.s:.1f} ft · {'paused' if paused else PHASE_TEXT[r.phase]}")
        self._set("speed", f"{P.to_mph(p.v):.2f}", f"mph ({p.v:.2f} ft/s)")
        self._set("g", P.signed(p.n, 2), "g")
        self.ro["g"][0].config(foreground=C["pos"] if p.n > P.G_MAX else C["neg"] if p.n < P.G_MIN else C["text"])
        self._set("h", f"{p.h:.1f}", "ft")
        self._set("theta", P.signed(math.degrees(p.theta), 1), "°")
        if abs(p.kappa) < P.STRAIGHT_KAPPA:
            self._set("r", "straight", "")
        else:
            self._set("r", f"{1 / abs(p.kappa):.1f}", "ft " + ("(valley)" if p.kappa > 0 else "(crest)"))
        self._set("s", f"{p.s:.1f}", "ft")

        # Energy per unit mass, ground (y = 0) as the zero for potential energy.
        total = 0.5 * m.v0 ** 2 + P.G * m.h0
        ke, pe = 0.5 * max(0.0, p.v2), P.G * p.h
        kf = P.clamp(ke / total, 0, 1) if total > 0 else 0
        pf = P.clamp(pe / total, 0, 1) if total > 0 else 0
        ec = self.energy
        ec.delete("all")
        ew, eh = ec.winfo_width(), ec.winfo_height()
        ec.create_rectangle(0, 0, ew * kf, eh, fill=C["ke"], outline="")
        ec.create_rectangle(ew * kf, 0, ew * (kf + pf), eh, fill=C["pe"], outline="")
        self.energy_lbl.config(text=f"Kinetic {kf * 100:.0f}% · Potential {pf * 100:.0f}% · "
                                    f"head h + v²/2g = {(ke + pe) / P.G:.2f} ft")

    def update_summary(self):
        m = self.model
        S = m.samples
        rows = {"vmax": (f"{P.to_mph(S[m.kv].v):.2f} mph", m.kv),
                "gmax": (f"{P.signed(S[m.kg_max].n, 2)} g", m.kg_max),
                "gmin": (f"{P.signed(S[m.kg_min].n, 2)} g", m.kg_min)}
        for key, (text, k) in rows.items():
            self.sum[key][0].config(text=text)
            self.sum[key][1].config(text=f"at s = {S[k].s:.0f} ft")
        self.sum["len"][0].config(text=f"{m.L:.1f} ft")
        self.sum["len"][1].config(text="")
        n = len(m.failures)
        self.badge.config(text=f"FAIL · {n} failure{'s' if n > 1 else ''}" if n else "PASS",
                          style="Fail.TLabel" if n else "Pass.TLabel")

    def render_failure_list(self):
        fl = self.flist
        self._filling = True
        fl.delete(*fl.get_children())
        if not self.model.failures:
            fl.insert("", "end", iid="none", text="No failures", values=("—", "all checks pass"))
        for i, f in enumerate(self.model.failures):
            where = f"{f.s0:.0f} ft" if f.s0 == f.s1 else f"{f.s0:.0f}–{f.s1:.0f} ft"
            if f.type in ("pos", "neg"):
                worst = f"{P.signed(f.worst, 2)} g"
            elif f.type == "kink":
                worst = f"R = {f.worst:.1f} ft" if math.isfinite(f.worst) else "x reverses"
            else:
                worst = "can't get over"
            fl.insert("", "end", iid=str(i), text="■ " + f.name, values=(where, worst), tags=(f.type,))
        if 0 <= self.highlighted < len(self.model.failures):
            fl.selection_set(str(self.highlighted))
        self._filling = False

    def on_failure_click(self, ev):
        """A second click on the highlighted line clears the highlight."""
        row = self.flist.identify_row(ev.y)
        if row and row != "none" and int(row) == self.highlighted:
            self.flist.selection_remove(row)
            self.highlighted = -1
            self.draw_track()
            self.draw_plots()
            return "break"
        return None

    def on_failure_select(self, ev):
        if getattr(self, "_filling", False):
            return
        sel = self.flist.selection()
        new = int(sel[0]) if sel and sel[0] != "none" else -1
        if new == self.highlighted:
            return
        self.highlighted = new
        self.draw_track()
        self.draw_plots()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
