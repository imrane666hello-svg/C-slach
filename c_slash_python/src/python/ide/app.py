"""
C slash (C/) IDE built with CustomTkinter.
Features:
  - File explorer for workspace & examples/*.csl
  - Code editor with line numbers, current-line highlight, auto-indent & live C/ syntax highlighting
  - Run with Python interpreter OR Compile & Run with native C++ compiler (bin/cslc.exe)
  - Emit & inspect generated C++17 code
  - Interactive Console with live streaming stdout/stderr & stdin box for uinput(...)
  - Error line highlighting & syntax checking
  - Dark/Light appearance toggle & adjustable editor font size
"""

from __future__ import annotations

import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from ..runtime.lexer import tokenize
from ..runtime.parser import Parser
from ..runtime.types import CSLError

ROOT_DIR = Path(__file__).resolve().parents[3]
CSL_LAUNCHER = ROOT_DIR / "csl.py"
CSLC_PATH = ROOT_DIR / "bin" / ("cslc.exe" if sys.platform == "win32" else "cslc")
EXAMPLES_DIR = ROOT_DIR / "examples"

_QUICK_REF = """C slash (C/) Quick Reference
============================================================
Types & Empty Variables
  var x:int;                // declared empty -> undefined
  var s:str = NULL;         // explicit NULL keyword
  var y:double = undefined; // explicit undefined keyword
  var c:rgb(22, 99, 66);    // color (.to_hex(), .to_hsv())
  output(type(x));          // "undefined"
  output(sizeof(x));        // 0
  output(equals(NULL, undefined)); // false

Control Flow & Loops
  if (bigger(a, b)) then { ... }; else then { ... };
  for (var i:int = 1; [(smaller or equals)(var(i), 5)], inc(i, 1)) { ... };
  new counter[i = 1];
  while (bigger(5, i)) do { output(i); };
  new List(nums) = [1, 2, 3];
  for each_item[i] in nums do { output(nums.idx[i]); };

Math & Calculus
  @import "math/expressions/";
  @import "math/calculus";
  ari(7 + 4 * 8(5 + 9) + 8 - (7/5))
  eval_expr[πr²]
  first_der(3x² + 2x)
  integral(3x² + 2x) | integral(x², 0, 3)
  eq(2x + 4 = 10) | qeq(x² - 5x + 6 = 0) | peq(x³ - 6x² + 11x - 6 = 0)

GUI (with border_radius)
  @import "gui";
  @main Window(name: "My App", icon: NULL, border_radius: 12) {
      @form(bgcolor: "#1e2433", border_radius: 14)
      Label("Hello C/", font:SegoeUI.bold, color:"#22c55e", size:18, align:center, border_radius:8);
      Input(id:user_in, placeholder:"Type here...", border_radius:10);
      TextBox(width:320, height:100, maxcol:40, maxrow:5, border_radius:10);
      Button(value:"Click", icon:NULL, onclick:say_hi(), bgcolor:"#22c55e", hover:"#16a34a",
             color:"#ffffff", font:SegoeUI.bold, transition:150ms, border_radius:12, align:center);
      @endform
  };
"""

_DEFAULT_TEMPLATE = """@import "gui";

var empty_val:int;
var nullable_val:str = NULL;

output(vi("empty_val = ${var(empty_val)}, nullable_val = ${var(nullable_val)}"));
output(vi("NULL == undefined ? ${equals(NULL, undefined)}"));

func on_click() {
    output("Button clicked from C/!");
};

@main Window(name: "C/ Rounded App", icon: NULL) {
    @form(bgcolor: "#1e2433", border_radius: 14)
    Label("Welcome to C slash (C/)", font:SegoeUI.bold, color:"#22c55e", size:20, align:center);
    Label(vi("empty_val is ${var(empty_val)}"), color:"#94a3b8", size:13, align:center);
    Button(value:"Say Hi", icon:NULL, onclick:on_click(), bgcolor:"#22c55e", font:SegoeUI.bold, color:"#ffffff", hover:"#16a34a", transition:150ms, border_radius:18, align:center);
    Button(value:"Close", icon:NULL, onclick:close, bgcolor:"#ef4444", font:SegoeUI.bold, color:"#ffffff", hover:"#dc2626", transition:150ms, border_radius:10, align:center);
    @endform
};
"""

# Syntax highlighting rules (applied in order)
_HL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("directive", re.compile(r"@[A-Za-z_]\w*")),
    ("keyword", re.compile(r"\b(?:var|func|class|if|else|then|for|each_item|in|do|while|return|new|set|try|catch|bigger|smaller|equals|or|and|true|false|self)\b")),
    ("special_lit", re.compile(r"\b(?:NULL|undefined)\b")),
    ("type", re.compile(r"\b(?:int|str|double|float|bool|bin|hex|rgb|hsv|List|Struct|counter|Window|Label|Button|Input|Entry|TextBox|Textbox|DivisionByZeroErr|FileNotFoundErr|TypeErr|NullErr|UndefinedErr|NameErr|SyntaxErr|AnyErr)\b")),
    ("builtin", re.compile(r"\b(?:output|uinput|vi|ari|eval_expr|first_der|integral|peq|qeq|eq|inc|dec|type|sizeof|is_null|is_undefined|fs|instantiate|to_hex|to_bin|to_hsv|to_rgb|key|value|len|push|pop|get|content|write|append|exists|remove|idx)\b")),
    ("prop", re.compile(r"\b(?:name|icon|value|text|onclick|bgcolor|font|color|hover|transition|border_radius|align|size|id|for|placeholder|width|height|maxcol|maxrow|padding|close|exit|quit)(?=\s*:)")),
    ("number", re.compile(r"\b(?:0[xX][0-9a-fA-F]+|0[bB][01]+|\d+(?:\.\d+)?(?:ms|s)?)\b")),
    ("string", re.compile(r'"(?:\\.|[^"\\])*"')),
    ("comment", re.compile(r"//\*\*[\s\S]*?\*\*//|/\*[\s\S]*?\*/|//[^\n]*")),
]

_THEME_PALETTES = {
    "dark": {
        "editor_bg": "#151b26",
        "editor_fg": "#e2e8f0",
        "editor_sel": "#264f78",
        "gutter_bg": "#111621",
        "gutter_fg": "#64748b",
        "cur_line": "#1d2535",
        "err_line": "#3f1d24",
        "console_bg": "#0e131b",
        "console_fg": "#dbeafe",
        "hl_directive": "#c084fc",
        "hl_keyword": "#60a5fa",
        "hl_special_lit": "#fb7185",
        "hl_type": "#2dd4bf",
        "hl_builtin": "#facc15",
        "hl_prop": "#fb923c",
        "hl_number": "#a78bfa",
        "hl_string": "#4ade80",
        "hl_comment": "#64748b",
        "con_stderr": "#f87171",
        "con_info": "#38bdf8",
        "con_ok": "#4ade80",
        "con_in": "#facc15",
    },
    "light": {
        "editor_bg": "#ffffff",
        "editor_fg": "#1e293b",
        "editor_sel": "#bfdbfe",
        "gutter_bg": "#f1f5f9",
        "gutter_fg": "#64748b",
        "cur_line": "#f8fafc",
        "err_line": "#fee2e2",
        "console_bg": "#f8fafc",
        "console_fg": "#0f172a",
        "hl_directive": "#7c3aed",
        "hl_keyword": "#2563eb",
        "hl_special_lit": "#e11d48",
        "hl_type": "#0d9488",
        "hl_builtin": "#b45309",
        "hl_prop": "#ea580c",
        "hl_number": "#6d28d9",
        "hl_string": "#15803d",
        "hl_comment": "#94a3b8",
        "con_stderr": "#dc2626",
        "con_info": "#0284c7",
        "con_ok": "#16a34a",
        "con_in": "#a16207",
    },
}


class CSLIdeApp:
    def __init__(self, initial_file: Path | None = None, auto_run: bool = False):
        import customtkinter as ctk

        self.ctk = ctk
        self.appearance = "dark"
        self.editor_font_size = 13
        self.current_file: Path | None = None
        self.workspace_dir: Path = EXAMPLES_DIR if EXAMPLES_DIR.is_dir() else ROOT_DIR
        self.dirty = False
        self._hl_job: str | None = None
        self._proc: subprocess.Popen[str] | None = None
        self._out_queue: queue.Queue[tuple[str, str]] = queue.Queue()
        self._file_buttons: list[Any] = []
        self._temp_files: list[Path] = []

        ctk.set_appearance_mode(self.appearance)
        ctk.set_default_color_theme("green")

        self.root = ctk.CTk()
        self.root.title("C slash (C/) IDE")
        self.root.geometry("1260x800")
        self.root.minsize(960, 620)
        self._apply_icon()

        self._build_layout()
        self._bind_shortcuts()
        self._apply_editor_theme()
        self._refresh_explorer()

        if initial_file and initial_file.is_file():
            self._open_path(initial_file)
        else:
            default_ex = EXAMPLES_DIR / "15_gui_window.csl"
            if default_ex.is_file():
                self._open_path(default_ex)
            else:
                self._set_editor_text(_DEFAULT_TEMPLATE)
                self.dirty = False
                self._update_title()

        self.root.after(60, self._drain_output_queue)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        if auto_run:
            self.root.after(250, self.run_current)

    def _apply_icon(self) -> None:
        try:
            self.root.iconbitmap("")
        except Exception:
            pass
        try:
            icon_img = tk.PhotoImage(width=32, height=32)
            icon_img.put("#22c55e", to=(0, 0, 32, 32))
            self.root.iconphoto(True, icon_img)
            self.root._csl_icon_img = icon_img
        except Exception:
            pass

    def _build_layout(self) -> None:
        ctk = self.ctk
        self.root.grid_rowconfigure(1, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        # ---- Top Toolbar ----
        toolbar = ctk.CTkFrame(self.root, corner_radius=0, height=54)
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.grid_propagate(False)

        badge = ctk.CTkLabel(
            toolbar,
            text="  C/ IDE  ",
            font=("Segoe UI", 14, "bold"),
            fg_color="#22c55e",
            text_color="#0b1215",
            corner_radius=10,
            height=34,
        )
        badge.pack(side="left", padx=(14, 12), pady=10)

        for label, cmd in [
            ("New", self.new_file),
            ("Open", self.open_file_dialog),
            ("Save", self.save_file),
            ("Save As", self.save_file_as),
        ]:
            ctk.CTkButton(
                toolbar,
                text=label,
                width=66,
                height=32,
                corner_radius=8,
                fg_color="#243044",
                hover_color="#334155",
                text_color="#e2e8f0",
                command=cmd,
            ).pack(side="left", padx=3, pady=10)

        sep = ctk.CTkFrame(toolbar, width=2, height=28, fg_color="#334155")
        sep.pack(side="left", padx=10, pady=12)

        self.engine_var = ctk.StringVar(value="Python Interpreter")
        self.engine_menu = ctk.CTkOptionMenu(
            toolbar,
            variable=self.engine_var,
            values=["Python Interpreter", "C++ Compiler (cslc)"],
            width=175,
            height=32,
            corner_radius=8,
            fg_color="#1f2937",
            button_color="#334155",
            button_hover_color="#475569",
        )
        self.engine_menu.pack(side="left", padx=4, pady=10)

        self.run_btn = ctk.CTkButton(
            toolbar,
            text="▶ Run",
            width=88,
            height=32,
            corner_radius=8,
            font=("Segoe UI", 13, "bold"),
            fg_color="#22c55e",
            hover_color="#16a34a",
            text_color="#052e16",
            command=self.run_current,
        )
        self.run_btn.pack(side="left", padx=(8, 4), pady=10)

        self.build_btn = ctk.CTkButton(
            toolbar,
            text="⚙ Build C++",
            width=102,
            height=32,
            corner_radius=8,
            font=("Segoe UI", 12, "bold"),
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            text_color="#ffffff",
            command=self.build_cpp_dialog,
        )
        self.build_btn.pack(side="left", padx=4, pady=10)

        self.emit_btn = ctk.CTkButton(
            toolbar,
            text="Emit C++",
            width=82,
            height=32,
            corner_radius=8,
            fg_color="#334155",
            hover_color="#475569",
            command=self.emit_cpp_preview,
        )
        self.emit_btn.pack(side="left", padx=4, pady=10)

        self.check_btn = ctk.CTkButton(
            toolbar,
            text="✓ Check",
            width=76,
            height=32,
            corner_radius=8,
            fg_color="#334155",
            hover_color="#475569",
            command=self.check_syntax,
        )
        self.check_btn.pack(side="left", padx=4, pady=10)

        self.stop_btn = ctk.CTkButton(
            toolbar,
            text="■ Stop",
            width=72,
            height=32,
            corner_radius=8,
            fg_color="#ef4444",
            hover_color="#dc2626",
            text_color="#ffffff",
            state="disabled",
            command=self.stop_process,
        )
        self.stop_btn.pack(side="left", padx=4, pady=10)

        # Right side controls
        self.theme_btn = ctk.CTkButton(
            toolbar,
            text="☀ Light",
            width=76,
            height=32,
            corner_radius=8,
            fg_color="#1f2937",
            hover_color="#334155",
            command=self.toggle_theme,
        )
        self.theme_btn.pack(side="right", padx=(4, 14), pady=10)

        ctk.CTkButton(
            toolbar,
            text="A+",
            width=38,
            height=32,
            corner_radius=8,
            fg_color="#1f2937",
            hover_color="#334155",
            command=lambda: self.change_font_size(1),
        ).pack(side="right", padx=2, pady=10)

        ctk.CTkButton(
            toolbar,
            text="A-",
            width=38,
            height=32,
            corner_radius=8,
            fg_color="#1f2937",
            hover_color="#334155",
            command=lambda: self.change_font_size(-1),
        ).pack(side="right", padx=2, pady=10)

        # ---- Main Workspace ----
        body = ctk.CTkFrame(self.root, corner_radius=0, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=8, pady=(6, 4))
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)

        # Left Explorer Sidebar
        sidebar = ctk.CTkFrame(body, width=230, corner_radius=12)
        sidebar.grid(row=0, column=0, sticky="ns", padx=(0, 8))
        sidebar.grid_propagate(False)
        sidebar.grid_rowconfigure(1, weight=1)
        sidebar.grid_columnconfigure(0, weight=1)

        sb_hdr = ctk.CTkFrame(sidebar, fg_color="transparent")
        sb_hdr.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 6))
        ctk.CTkLabel(sb_hdr, text="FILES", font=("Segoe UI", 12, "bold")).pack(side="left")
        ctk.CTkButton(
            sb_hdr,
            text="Folder",
            width=58,
            height=24,
            corner_radius=6,
            fg_color="#243044",
            hover_color="#334155",
            command=self.pick_folder,
        ).pack(side="right")

        self.explorer_scroll = ctk.CTkScrollableFrame(sidebar, corner_radius=8, fg_color="transparent")
        self.explorer_scroll.grid(row=1, column=0, sticky="nsew", padx=6, pady=(0, 8))

        # Right side: Editor + Bottom Panel
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(0, weight=3)
        right.grid_rowconfigure(1, weight=2)
        right.grid_columnconfigure(0, weight=1)

        # Editor card
        editor_card = ctk.CTkFrame(right, corner_radius=12)
        editor_card.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        editor_card.grid_rowconfigure(1, weight=1)
        editor_card.grid_columnconfigure(0, weight=1)

        ed_header = ctk.CTkFrame(editor_card, height=34, fg_color="transparent")
        ed_header.grid(row=0, column=0, sticky="ew", padx=12, pady=(6, 2))
        self.file_tab_lbl = ctk.CTkLabel(
            ed_header,
            text="untitled.csl",
            font=("Consolas", 12, "bold"),
            fg_color="#1f2937",
            corner_radius=6,
            padx=10,
            pady=2,
        )
        self.file_tab_lbl.pack(side="left")
        self.cursor_lbl = ctk.CTkLabel(
            ed_header,
            text="Ln 1, Col 1",
            font=("Consolas", 11),
            text_color="#94a3b8",
        )
        self.cursor_lbl.pack(side="right")

        ed_wrap = tk.Frame(editor_card, bd=0, highlightthickness=0)
        ed_wrap.grid(row=1, column=0, sticky="nsew", padx=10, pady=(2, 10))
        ed_wrap.grid_rowconfigure(0, weight=1)
        ed_wrap.grid_columnconfigure(1, weight=1)
        self.ed_wrap = ed_wrap

        self.gutter = tk.Text(
            ed_wrap,
            width=5,
            padx=6,
            pady=8,
            takefocus=0,
            border=0,
            wrap="none",
            state="disabled",
            font=("Consolas", self.editor_font_size),
            cursor="arrow",
        )
        self.gutter.grid(row=0, column=0, sticky="ns")

        self.editor = tk.Text(
            ed_wrap,
            wrap="none",
            undo=True,
            maxundo=-1,
            autoseparators=True,
            border=0,
            padx=10,
            pady=8,
            tabs=("4c",),
            font=("Consolas", self.editor_font_size),
            insertwidth=2,
        )
        self.editor.grid(row=0, column=1, sticky="nsew")

        v_scroll = ctk.CTkScrollbar(ed_wrap, command=self._on_vscroll)
        v_scroll.grid(row=0, column=2, sticky="ns")
        h_scroll = ctk.CTkScrollbar(ed_wrap, orientation="horizontal", command=self.editor.xview)
        h_scroll.grid(row=1, column=1, sticky="ew")

        def _editor_yview(*args: Any) -> None:
            v_scroll.set(*args)
            self.gutter.yview_moveto(args[0])

        self.editor.configure(yscrollcommand=_editor_yview, xscrollcommand=h_scroll.set)

        self.editor.bind("<KeyRelease>", self._on_editor_key_release)
        self.editor.bind("<ButtonRelease-1>", self._on_cursor_move)
        self.editor.bind("<Return>", self._on_return)
        self.editor.bind("<Tab>", self._on_tab)
        self.editor.bind("<Shift-Tab>", self._on_shift_tab)
        self.editor.bind("<<Modified>>", self._on_modified)

        # Bottom Panel Tabs
        self.bottom_tabs = ctk.CTkTabview(right, corner_radius=12, height=230)
        self.bottom_tabs.grid(row=1, column=0, sticky="nsew")

        con_tab = self.bottom_tabs.add("Console")
        cpp_tab = self.bottom_tabs.add("Generated C++")
        ref_tab = self.bottom_tabs.add("Quick Reference")

        # Console Tab
        con_tab.grid_rowconfigure(0, weight=1)
        con_tab.grid_columnconfigure(0, weight=1)

        self.console = tk.Text(
            con_tab,
            wrap="word",
            border=0,
            padx=10,
            pady=8,
            state="disabled",
            font=("Consolas", 12),
        )
        self.console.grid(row=0, column=0, sticky="nsew", padx=(4, 0), pady=(2, 6))
        con_scroll = ctk.CTkScrollbar(con_tab, command=self.console.yview)
        con_scroll.grid(row=0, column=1, sticky="ns", pady=(2, 6))
        self.console.configure(yscrollcommand=con_scroll.set)

        stdin_bar = ctk.CTkFrame(con_tab, fg_color="transparent")
        stdin_bar.grid(row=1, column=0, columnspan=2, sticky="ew", padx=4, pady=(0, 4))
        stdin_bar.grid_columnconfigure(0, weight=1)

        self.stdin_entry = ctk.CTkEntry(
            stdin_bar,
            placeholder_text="Send input to running program (for uinput)...",
            height=30,
            corner_radius=8,
            font=("Consolas", 12),
        )
        self.stdin_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.stdin_entry.bind("<Return>", lambda _e: self.send_stdin())

        ctk.CTkButton(
            stdin_bar,
            text="Send",
            width=64,
            height=30,
            corner_radius=8,
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            command=self.send_stdin,
        ).grid(row=0, column=1, padx=(0, 4))

        ctk.CTkButton(
            stdin_bar,
            text="Clear",
            width=64,
            height=30,
            corner_radius=8,
            fg_color="#334155",
            hover_color="#475569",
            command=self.clear_console,
        ).grid(row=0, column=2)

        # Generated C++ Tab
        cpp_tab.grid_rowconfigure(0, weight=1)
        cpp_tab.grid_columnconfigure(0, weight=1)
        self.cpp_view = tk.Text(
            cpp_tab,
            wrap="none",
            border=0,
            padx=10,
            pady=8,
            state="disabled",
            font=("Consolas", 11),
        )
        self.cpp_view.grid(row=0, column=0, sticky="nsew", padx=(4, 0), pady=2)
        cpp_scroll = ctk.CTkScrollbar(cpp_tab, command=self.cpp_view.yview)
        cpp_scroll.grid(row=0, column=1, sticky="ns", pady=2)
        self.cpp_view.configure(yscrollcommand=cpp_scroll.set)

        # Quick Ref Tab
        ref_tab.grid_rowconfigure(0, weight=1)
        ref_tab.grid_columnconfigure(0, weight=1)
        self.ref_view = tk.Text(
            ref_tab,
            wrap="word",
            border=0,
            padx=10,
            pady=8,
            font=("Consolas", 11),
        )
        self.ref_view.insert("1.0", _QUICK_REF)
        self.ref_view.configure(state="disabled")
        self.ref_view.grid(row=0, column=0, sticky="nsew", padx=(4, 0), pady=2)
        ref_scroll = ctk.CTkScrollbar(ref_tab, command=self.ref_view.yview)
        ref_scroll.grid(row=0, column=1, sticky="ns", pady=2)
        self.ref_view.configure(yscrollcommand=ref_scroll.set)

        # ---- Status Bar ----
        status = ctk.CTkFrame(self.root, corner_radius=0, height=28)
        status.grid(row=2, column=0, sticky="ew")
        status.grid_propagate(False)

        self.status_lbl = ctk.CTkLabel(status, text="Ready", font=("Segoe UI", 11), anchor="w")
        self.status_lbl.pack(side="left", padx=14)

        cslc_state = "cslc OK" if CSLC_PATH.is_file() else "cslc missing (run build_cpp.py)"
        py_ver = f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        self.env_lbl = ctk.CTkLabel(
            status,
            text=f"{py_ver}  |  {cslc_state}",
            font=("Segoe UI", 11),
            text_color="#94a3b8",
        )
        self.env_lbl.pack(side="right", padx=14)

    def _bind_shortcuts(self) -> None:
        self.root.bind("<F5>", lambda _e: self.run_current())
        self.root.bind("<Control-s>", lambda _e: self.save_file())
        self.root.bind("<Control-S>", lambda _e: self.save_file_as())
        self.root.bind("<Control-o>", lambda _e: self.open_file_dialog())
        self.root.bind("<Control-n>", lambda _e: self.new_file())
        self.root.bind("<Control-slash>", self._toggle_comment)
        self.root.bind("<Control-B>", lambda _e: self.build_cpp_dialog())

    def _apply_editor_theme(self) -> None:
        pal = _THEME_PALETTES[self.appearance]
        self.ed_wrap.configure(bg=pal["editor_bg"])
        self.editor.configure(
            bg=pal["editor_bg"],
            fg=pal["editor_fg"],
            insertbackground=pal["editor_fg"],
            selectbackground=pal["editor_sel"],
            font=("Consolas", self.editor_font_size),
        )
        self.gutter.configure(
            bg=pal["gutter_bg"],
            fg=pal["gutter_fg"],
            font=("Consolas", self.editor_font_size),
        )
        self.editor.tag_configure("cur_line", background=pal["cur_line"])
        self.editor.tag_configure("err_line", background=pal["err_line"])
        self.editor.tag_lower("cur_line")
        self.editor.tag_lower("err_line")

        for name in ("directive", "keyword", "special_lit", "type", "builtin", "prop", "number", "string", "comment"):
            kw: dict[str, Any] = {"foreground": pal[f"hl_{name}"]}
            if name in ("keyword", "special_lit", "directive"):
                kw["font"] = ("Consolas", self.editor_font_size, "bold")
            elif name == "comment":
                kw["font"] = ("Consolas", self.editor_font_size, "italic")
            else:
                kw["font"] = ("Consolas", self.editor_font_size)
            self.editor.tag_configure(f"hl_{name}", **kw)

        for widget in (self.console, self.cpp_view, self.ref_view):
            widget.configure(bg=pal["console_bg"], fg=pal["console_fg"])
        self.console.tag_configure("stderr", foreground=pal["con_stderr"])
        self.console.tag_configure("info", foreground=pal["con_info"])
        self.console.tag_configure("ok", foreground=pal["con_ok"])
        self.console.tag_configure("stdin", foreground=pal["con_in"])
        self._schedule_highlight()

    def _on_vscroll(self, *args: Any) -> None:
        self.editor.yview(*args)
        self.gutter.yview(*args)

    def _on_modified(self, _event: Any = None) -> None:
        if self.editor.edit_modified():
            self.dirty = True
            self._update_title()
            self.editor.edit_modified(False)
            self._schedule_highlight()

    def _on_editor_key_release(self, _event: Any = None) -> None:
        self._update_cursor_and_line()
        self._schedule_highlight()

    def _on_cursor_move(self, _event: Any = None) -> None:
        self._update_cursor_and_line()

    def _on_return(self, _event: Any = None) -> str:
        line_start = self.editor.index("insert linestart")
        line_text = self.editor.get(line_start, "insert")
        indent = len(line_text) - len(line_text.lstrip(" "))
        extra = 4 if line_text.rstrip().endswith("{") else 0
        self.editor.insert("insert", "\n" + " " * (indent + extra))
        self._schedule_highlight()
        return "break"

    def _on_tab(self, _event: Any = None) -> str:
        self.editor.insert("insert", "    ")
        return "break"

    def _on_shift_tab(self, _event: Any = None) -> str:
        line_start = self.editor.index("insert linestart")
        prefix = self.editor.get(line_start, f"{line_start}+4c")
        spaces = len(prefix) - len(prefix.lstrip(" "))
        if spaces > 0:
            self.editor.delete(line_start, f"{line_start}+{min(4, spaces)}c")
        return "break"

    def _toggle_comment(self, _event: Any = None) -> str:
        line_start = self.editor.index("insert linestart")
        line_end = self.editor.index("insert lineend")
        text = self.editor.get(line_start, line_end)
        stripped = text.lstrip(" ")
        pad = len(text) - len(stripped)
        if stripped.startswith("// "):
            self.editor.delete(f"{line_start}+{pad}c", f"{line_start}+{pad + 3}c")
        elif stripped.startswith("//"):
            self.editor.delete(f"{line_start}+{pad}c", f"{line_start}+{pad + 2}c")
        else:
            self.editor.insert(f"{line_start}+{pad}c", "// ")
        self._schedule_highlight()
        return "break"

    def _schedule_highlight(self) -> None:
        if self._hl_job is not None:
            try:
                self.root.after_cancel(self._hl_job)
            except Exception:
                pass
        self._hl_job = self.root.after(40, self._apply_syntax_highlight)

    def _apply_syntax_highlight(self) -> None:
        self._hl_job = None
        content = self.editor.get("1.0", "end-1c")
        for name, _ in _HL_PATTERNS:
            self.editor.tag_remove(f"hl_{name}", "1.0", "end")
        for name, pattern in _HL_PATTERNS:
            tag = f"hl_{name}"
            for m in pattern.finditer(content):
                self.editor.tag_add(tag, f"1.0+{m.start()}c", f"1.0+{m.end()}c")
        self._update_line_numbers(content)
        self._update_cursor_and_line()

    def _update_line_numbers(self, content: str | None = None) -> None:
        if content is None:
            content = self.editor.get("1.0", "end-1c")
        count = content.count("\n") + 1
        nums = "\n".join(str(i) for i in range(1, count + 1))
        self.gutter.configure(state="normal")
        self.gutter.delete("1.0", "end")
        self.gutter.insert("1.0", nums)
        self.gutter.configure(state="disabled")
        self.gutter.yview_moveto(self.editor.yview()[0])

    def _update_cursor_and_line(self) -> None:
        idx = self.editor.index("insert")
        line, col = idx.split(".")
        self.cursor_lbl.configure(text=f"Ln {line}, Col {int(col) + 1}")
        self.editor.tag_remove("cur_line", "1.0", "end")
        self.editor.tag_add("cur_line", f"{line}.0", f"{line}.end+1c")
        self.editor.tag_lower("cur_line")

    def _highlight_error_line(self, line_no: int | None) -> None:
        self.editor.tag_remove("err_line", "1.0", "end")
        if line_no is not None and line_no >= 1:
            self.editor.tag_add("err_line", f"{line_no}.0", f"{line_no}.end+1c")
            self.editor.see(f"{line_no}.0")

    def _update_title(self) -> None:
        name = self.current_file.name if self.current_file else "untitled.csl"
        dot = " •" if self.dirty else ""
        self.file_tab_lbl.configure(text=f"{name}{dot}")
        self.root.title(f"{name}{dot} — C slash (C/) IDE")

    def _set_editor_text(self, text: str) -> None:
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", text)
        self.editor.edit_reset()
        self.editor.edit_modified(False)
        self._highlight_error_line(None)
        self._apply_syntax_highlight()

    def _refresh_explorer(self) -> None:
        for btn in self._file_buttons:
            btn.destroy()
        self._file_buttons.clear()
        if not self.workspace_dir.is_dir():
            return
        files = sorted(self.workspace_dir.glob("*.csl"))
        for f in files:
            is_cur = self.current_file and f.resolve() == self.current_file.resolve()
            btn = self.ctk.CTkButton(
                self.explorer_scroll,
                text=f"  {f.name}",
                anchor="w",
                height=30,
                corner_radius=7,
                fg_color="#2563eb" if is_cur else "transparent",
                hover_color="#263042",
                text_color="#ffffff" if is_cur else ("#cbd5e1" if self.appearance == "dark" else "#1e293b"),
                font=("Segoe UI", 12),
                command=lambda p=f: self._open_path(p),
            )
            btn.pack(fill="x", pady=1, padx=2)
            self._file_buttons.append(btn)

    def pick_folder(self) -> None:
        chosen = filedialog.askdirectory(initialdir=str(self.workspace_dir))
        if chosen:
            self.workspace_dir = Path(chosen)
            self._refresh_explorer()

    def _open_path(self, path: Path) -> None:
        try:
            text = path.read_text(encoding="utf-8")
        except Exception as exc:
            messagebox.showerror("Open Error", f"Could not open {path}:\n{exc}")
            return
        self.current_file = path.resolve()
        if path.parent.is_dir():
            self.workspace_dir = path.parent
        self._set_editor_text(text)
        self.dirty = False
        self._update_title()
        self._refresh_explorer()
        self.status_lbl.configure(text=f"Opened {path.name}")

    def new_file(self) -> None:
        self.current_file = None
        self._set_editor_text(_DEFAULT_TEMPLATE)
        self.dirty = True
        self._update_title()
        self._refresh_explorer()
        self.status_lbl.configure(text="New file")

    def open_file_dialog(self) -> None:
        chosen = filedialog.askopenfilename(
            initialdir=str(self.workspace_dir),
            filetypes=[("C slash files", "*.csl"), ("All files", "*.*")],
        )
        if chosen:
            self._open_path(Path(chosen))

    def save_file(self) -> bool:
        if self.current_file is None:
            return self.save_file_as()
        try:
            self.current_file.write_text(self.editor.get("1.0", "end-1c"), encoding="utf-8")
        except Exception as exc:
            messagebox.showerror("Save Error", f"Could not save file:\n{exc}")
            return False
        self.dirty = False
        self._update_title()
        self._refresh_explorer()
        self.status_lbl.configure(text=f"Saved {self.current_file.name}")
        return True

    def save_file_as(self) -> bool:
        chosen = filedialog.asksaveasfilename(
            initialdir=str(self.workspace_dir),
            defaultextension=".csl",
            filetypes=[("C slash files", "*.csl"), ("All files", "*.*")],
        )
        if not chosen:
            return False
        self.current_file = Path(chosen).resolve()
        return self.save_file()

    def toggle_theme(self) -> None:
        self.appearance = "light" if self.appearance == "dark" else "dark"
        self.ctk.set_appearance_mode(self.appearance)
        self.theme_btn.configure(text="☾ Dark" if self.appearance == "light" else "☀ Light")
        self._apply_editor_theme()
        self._refresh_explorer()

    def change_font_size(self, delta: int) -> None:
        self.editor_font_size = max(9, min(26, self.editor_font_size + delta))
        self._apply_editor_theme()

    def append_console(self, text: str, tag: str | None = None) -> None:
        self.console.configure(state="normal")
        if tag:
            self.console.insert("end", text, tag)
        else:
            self.console.insert("end", text)
        self.console.see("end")
        self.console.configure(state="disabled")
        m = re.search(r"Line\s+(\d+):", text)
        if m and tag == "stderr":
            self._highlight_error_line(int(m.group(1)))

    def clear_console(self) -> None:
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")
        self._highlight_error_line(None)

    def _set_cpp_preview(self, text: str) -> None:
        self.cpp_view.configure(state="normal")
        self.cpp_view.delete("1.0", "end")
        self.cpp_view.insert("1.0", text)
        self.cpp_view.configure(state="disabled")

    def _materialize_source_file(self) -> Path:
        if self.current_file is not None and not self.dirty:
            return self.current_file
        if self.current_file is not None:
            self.save_file()
            return self.current_file
        tmp = Path(tempfile.gettempdir()) / "csl_ide_buffer.csl"
        tmp.write_text(self.editor.get("1.0", "end-1c"), encoding="utf-8")
        self._temp_files.append(tmp)
        return tmp

    def check_syntax(self) -> bool:
        self.bottom_tabs.set("Console")
        self._highlight_error_line(None)
        src = self.editor.get("1.0", "end-1c")
        try:
            tokens = tokenize(src)
            Parser(tokens).parse_program()
            self.append_console("[OK] Syntax check passed.\n", "ok")
            self.status_lbl.configure(text="Syntax OK")
            return True
        except CSLError as err:
            msg = f"[Syntax] {err.err_type}: {err}\n"
            self.append_console(msg, "stderr")
            self.status_lbl.configure(text=f"Error: {err.err_type}")
            return False

    def emit_cpp_preview(self) -> None:
        if not CSLC_PATH.is_file():
            self.bottom_tabs.set("Console")
            self.append_console("[Error] Native compiler bin/cslc.exe not found. Run: python build_cpp.py\n", "stderr")
            return
        src_path = self._materialize_source_file()
        cpp_tmp = Path(tempfile.gettempdir()) / f"{src_path.stem}_csl_gen.cpp"
        try:
            proc = subprocess.run(
                [str(CSLC_PATH), str(src_path), "--emit-cpp", str(cpp_tmp)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if proc.returncode != 0:
                self.bottom_tabs.set("Console")
                self.append_console(proc.stderr or proc.stdout or "[Error] Failed to emit C++.\n", "stderr")
                self.status_lbl.configure(text="C++ emit failed")
                return
            self._set_cpp_preview(cpp_tmp.read_text(encoding="utf-8", errors="replace"))
            self.bottom_tabs.set("Generated C++")
            self.status_lbl.configure(text=f"Generated C++ for {src_path.name}")
        finally:
            if cpp_tmp.exists():
                try:
                    cpp_tmp.unlink()
                except OSError:
                    pass

    def build_cpp_dialog(self) -> None:
        if not CSLC_PATH.is_file():
            self.bottom_tabs.set("Console")
            self.append_console("[Error] Native compiler bin/cslc.exe not found. Run: python build_cpp.py\n", "stderr")
            return
        src_path = self._materialize_source_file()
        default_out = str(src_path.with_suffix(".exe" if sys.platform == "win32" else ""))
        out_file = filedialog.asksaveasfilename(
            initialdir=str(src_path.parent),
            initialfile=Path(default_out).name,
            defaultextension=".exe" if sys.platform == "win32" else "",
            filetypes=[("Executable", "*.exe"), ("All files", "*.*")],
        )
        if not out_file:
            return
        self.bottom_tabs.set("Console")
        self.append_console(f"[Build] Compiling {src_path.name} -> {Path(out_file).name} ...\n", "info")
        self.status_lbl.configure(text="Compiling C++...")
        self._start_subprocess([str(CSLC_PATH), str(src_path), "-o", out_file], cwd=src_path.parent, label="Build finished")

    def run_current(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            self.append_console("[Info] A process is already running. Click Stop first.\n", "info")
            return
        self.bottom_tabs.set("Console")
        self._highlight_error_line(None)
        src_path = self._materialize_source_file()
        engine = self.engine_var.get()

        if engine.startswith("C++"):
            if not CSLC_PATH.is_file():
                self.append_console("[Error] Native compiler bin/cslc.exe not found. Run: python build_cpp.py\n", "stderr")
                return
            self.append_console(f"\n=== [C++ Native] {src_path.name} ===\n", "info")
            cmd = [str(CSLC_PATH), str(src_path), "--run"]
        else:
            self.append_console(f"\n=== [Python] {src_path.name} ===\n", "info")
            cmd = [sys.executable, "-u", str(CSL_LAUNCHER), str(src_path)]

        self._start_subprocess(cmd, cwd=src_path.parent, label=f"Finished {src_path.name}")

    def _start_subprocess(self, cmd: list[str], cwd: Path, label: str) -> None:
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(cwd),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=env,
            )
        except Exception as exc:
            self.append_console(f"[Error] Could not start process: {exc}\n", "stderr")
            return

        self._proc = proc
        self.stop_btn.configure(state="normal")
        self.status_lbl.configure(text="Running...")

        def _reader(stream: Any, tag: str) -> None:
            try:
                for line in iter(stream.readline, ""):
                    self._out_queue.put((tag, line))
            finally:
                try:
                    stream.close()
                except Exception:
                    pass

        t_out = threading.Thread(target=_reader, args=(proc.stdout, "stdout"), daemon=True)
        t_err = threading.Thread(target=_reader, args=(proc.stderr, "stderr"), daemon=True)
        t_out.start()
        t_err.start()

        def _waiter() -> None:
            code = proc.wait()
            t_out.join(timeout=1.0)
            t_err.join(timeout=1.0)
            self._out_queue.put(("done", f"{code}|{label}"))

        threading.Thread(target=_waiter, daemon=True).start()

    def _drain_output_queue(self) -> None:
        try:
            while True:
                kind, payload = self._out_queue.get_nowait()
                if kind == "stdout":
                    self.append_console(payload)
                elif kind == "stderr":
                    self.append_console(payload, "stderr")
                elif kind == "done":
                    code_s, label = payload.split("|", 1)
                    code = int(code_s)
                    self._proc = None
                    self.stop_btn.configure(state="disabled")
                    if code == 0:
                        self.append_console(f"[OK] {label} (exit 0)\n", "ok")
                        self.status_lbl.configure(text=label)
                    else:
                        self.append_console(f"[Exited with code {code}]\n", "stderr")
                        self.status_lbl.configure(text=f"Exit code {code}")
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(50, self._drain_output_queue)

    def send_stdin(self) -> None:
        val = self.stdin_entry.get()
        self.stdin_entry.delete(0, "end")
        if self._proc is None or self._proc.poll() is not None or self._proc.stdin is None:
            self.append_console("[Info] No running process waiting for input.\n", "info")
            return
        try:
            self._proc.stdin.write(val + "\n")
            self._proc.stdin.flush()
            self.append_console(f"{val}\n", "stdin")
        except Exception as exc:
            self.append_console(f"[Error] Could not write stdin: {exc}\n", "stderr")

    def stop_process(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            try:
                self._proc.terminate()
            except Exception:
                pass
            self.append_console("[Stopped]\n", "info")
            self.status_lbl.configure(text="Stopped")

    def _on_close(self) -> None:
        self.stop_process()
        for tmp in self._temp_files:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
        self.root.destroy()

    def run(self) -> int:
        self.root.mainloop()
        return 0


def launch_ide(initial_file: Path | None = None, auto_run: bool = False) -> int:
    try:
        import customtkinter  # noqa: F401
    except ImportError:
        print(
            "csl-ide: error: 'customtkinter' is not installed in this Python environment.\n"
            "Try running with Python 3.13 (`py -3.13 csl_ide.py`) or install it via:\n"
            "    pip install customtkinter",
            file=sys.stderr,
        )
        return 1
    app = CSLIdeApp(initial_file=initial_file, auto_run=auto_run)
    return app.run()
