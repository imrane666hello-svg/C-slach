"""
C slash (C/) IDE — CustomTkinter Desktop Editor & One-Button Compiler
Features:
  - Live syntax highlighting for .csl (C slash) source files
  - Line-number gutter, auto-indent, 4-space Tab, F5 Build & Run
  - Persistent cslc directory selector (Browse & auto-saves to config)
  - One-button Build & Run (compiles with cslc and runs the native binary)
  - Integrated console output + optional stdin box for uinput(...) programs
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

try:
    import customtkinter as ctk
except ImportError:
    print(
        "CustomTkinter is required. Install it with:\n"
        "    pip install customtkinter"
    )
    sys.exit(1)

CONFIG_PATH = Path.home() / ".c_slash_ide_config.json"

DEFAULT_CODE = """@import "math/expressions/";

//**
Welcome to C slash (C/) IDE!
Click "Build & Run" (or press F5) to compile and execute.
**//

var name:str = "Bob";
var num:int = 27;
var color:rgb(22, 99, 66);

output(vi("Hello, name is ${var(name)} and age ${var(num)} and color ${var(color)}"));
output(color.to_hex());

func circle_area(r:double) {
    return eval_expr[πr²];
};

output(vi("Area (r=4): ${var(num)} -> ${circle_area(4)}"));
"""

# ---------------------------------------------------------------------------
# C slash (C/) syntax highlighting rules
# ---------------------------------------------------------------------------
SYNTAX_RULES: list[tuple[str, str, int]] = [
    # Comments (multi-line C/, block, single-line)
    ("comment", r"//\*\*[\s\S]*?\*\*//", 0),
    ("comment", r"/\*[\s\S]*?\*/", 0),
    ("comment", r"//[^\n]*", 0),
    # Directives (@import)
    ("directive", r"@import\b", 0),
    # Strings & vi(...) interpolation markers
    ("string", r'"(?:\\.|[^"\\])*"', 0),
    # eval_expr[...] raw math payload
    ("math_kw", r"\beval_expr\b", 0),
    # Hex / Bin / Float / Int literals
    ("number", r"\b0[xX][0-9a-fA-F]+\b", 0),
    ("number", r"\b0[bB][01]+\b", 0),
    ("number", r"\b\d+\.\d+\b|\b\d+\b", 0),
    # Keywords
    (
        "keyword",
        r"\b(?:var|func|return|if|then|else|for|each_item|in|do|while|new|"
        r"List|Struct|counter|or|and|true|false)\b",
        0,
    ),
    # Built-in types
    ("type", r"\b(?:int|str|double|float|bool|bin|hex|rgb|hsv)\b", 0),
    # Built-in functions & methods
    (
        "builtin",
        r"\b(?:output|uinput|vi|bigger|smaller|equals|inc|dec|"
        r"to_hex|to_bin|to_hsv|to_rgb|idx|key|value|len)\b",
        0,
    ),
    # Interpolation placeholders inside strings
    ("interp", r"\$\{[^}]*\}", 0),
    # Operators & punctuation accents
    ("operator", r"==|!=|<=|>=|&&|\|\||[+\-*/%=<>!:]", 0),
]

THEME_COLORS = {
    "bg_window": "#12141a",
    "bg_toolbar": "#1a1d26",
    "bg_editor": "#161922",
    "bg_gutter": "#12141c",
    "bg_console": "#0f1117",
    "fg_text": "#e6e9f0",
    "fg_gutter": "#5a6275",
    "fg_muted": "#8b93a6",
    "accent": "#3b82f6",
    "accent_hover": "#2563eb",
    "success": "#22c55e",
    "warning": "#f59e0b",
    "danger": "#ef4444",
    # Syntax colors (modern dark theme)
    "syn_comment": "#6a737d",
    "syn_directive": "#c084fc",
    "syn_string": "#86efac",
    "syn_interp": "#fde047",
    "syn_math_kw": "#f472b6",
    "syn_number": "#fb923c",
    "syn_keyword": "#60a5fa",
    "syn_type": "#2dd4bf",
    "syn_builtin": "#facc15",
    "syn_operator": "#94a3b8",
}


def load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_config(cfg: dict) -> None:
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    except Exception:
        pass


def find_cslc_executable(cslc_dir: str) -> Path | None:
    if not cslc_dir:
        return None
    d = Path(cslc_dir)
    if not d.exists():
        return None
    candidates = [d / "cslc.exe", d / "cslc"] if os.name == "nt" else [d / "cslc", d / "cslc.exe"]
    for c in candidates:
        if c.is_file():
            return c
    return None


class LineNumberGutter(tk.Canvas):
    """Lightweight line-number gutter synchronized with a tk.Text editor."""

    def __init__(self, master: tk.Widget, text_widget: tk.Text, **kwargs):
        super().__init__(master, **kwargs)
        self.text_widget = text_widget

    def redraw(self) -> None:
        self.delete("all")
        i = self.text_widget.index("@0,0")
        while True:
            dline = self.text_widget.dlineinfo(i)
            if dline is None:
                break
            y = dline[1]
            linenum = str(i).split(".")[0]
            self.create_text(
                self.winfo_width() - 8,
                y + 1,
                anchor="ne",
                text=linenum,
                fill=THEME_COLORS["fg_gutter"],
                font=self.text_widget.cget("font"),
            )
            i = self.text_widget.index(f"{i}+1line")


class CSlashIDE(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("C slash (C/) IDE")
        self.geometry("1120x740")
        self.minsize(820, 520)
        self.configure(fg_color=THEME_COLORS["bg_window"])

        self.config_data = load_config()
        self.cslc_dir: str = self.config_data.get("cslc_dir", "")
        self.current_file: Path | None = None
        self._highlight_job: str | None = None
        self._compiled_binary: Path | None = None

        self._build_ui()
        self._bind_events()
        self._update_cslc_status()

        # Load starter code
        self.editor.insert("1.0", DEFAULT_CODE)
        self._apply_highlighting()
        self._update_cursor_status()
        self.after(50, self.gutter.redraw)

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self.grid_rowconfigure(1, weight=3)
        self.grid_rowconfigure(2, weight=1)
        self.grid_rowconfigure(3, weight=0)
        self.grid_columnconfigure(0, weight=1)

        # Toolbar
        toolbar = ctk.CTkFrame(
            self,
            height=50,
            corner_radius=0,
            fg_color=THEME_COLORS["bg_toolbar"],
        )
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.grid_columnconfigure(4, weight=1)

        btn_opts = dict(height=32, corner_radius=6, font=("Segoe UI", 12))

        ctk.CTkButton(toolbar, text="New", width=62, fg_color="#2a2f3d", hover_color="#383f52", command=self.new_file, **btn_opts).grid(row=0, column=0, padx=(10, 4), pady=9)
        ctk.CTkButton(toolbar, text="Open", width=66, fg_color="#2a2f3d", hover_color="#383f52", command=self.open_file, **btn_opts).grid(row=0, column=1, padx=4, pady=9)
        ctk.CTkButton(toolbar, text="Save", width=66, fg_color="#2a2f3d", hover_color="#383f52", command=self.save_file, **btn_opts).grid(row=0, column=2, padx=4, pady=9)

        # cslc directory picker
        dir_frame = ctk.CTkFrame(toolbar, fg_color="transparent")
        dir_frame.grid(row=0, column=4, sticky="ew", padx=12)
        dir_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(dir_frame, text="cslc dir:", font=("Segoe UI", 12), text_color=THEME_COLORS["fg_muted"]).grid(row=0, column=0, padx=(0, 6))
        self.cslc_entry = ctk.CTkEntry(
            dir_frame,
            height=30,
            placeholder_text="Select folder containing cslc...",
            font=("Consolas", 11),
        )
        self.cslc_entry.grid(row=0, column=1, sticky="ew")
        if self.cslc_dir:
            self.cslc_entry.insert(0, self.cslc_dir)
        self.cslc_entry.bind("<FocusOut>", lambda _e: self._on_cslc_entry_change())
        self.cslc_entry.bind("<Return>", lambda _e: self._on_cslc_entry_change())

        ctk.CTkButton(
            dir_frame,
            text="Browse",
            width=72,
            height=30,
            corner_radius=6,
            fg_color="#2a2f3d",
            hover_color="#383f52",
            font=("Segoe UI", 12),
            command=self.browse_cslc_dir,
        ).grid(row=0, column=2, padx=(6, 0))

        self.cslc_badge = ctk.CTkLabel(
            toolbar,
            text="● cslc missing",
            font=("Segoe UI", 11, "bold"),
            text_color=THEME_COLORS["danger"],
            width=105,
        )
        self.cslc_badge.grid(row=0, column=5, padx=6)

        # One-button Build & Run
        self.run_btn = ctk.CTkButton(
            toolbar,
            text="▶  Build & Run",
            width=136,
            height=34,
            corner_radius=6,
            fg_color=THEME_COLORS["success"],
            hover_color="#16a34a",
            text_color="#08140d",
            font=("Segoe UI", 13, "bold"),
            command=self.build_and_run,
        )
        self.run_btn.grid(row=0, column=6, padx=(6, 12), pady=8)

        # Editor frame (line gutter + tk.Text + scrollbar)
        editor_wrap = ctk.CTkFrame(self, corner_radius=8, fg_color=THEME_COLORS["bg_editor"])
        editor_wrap.grid(row=1, column=0, sticky="nsew", padx=10, pady=(10, 6))
        editor_wrap.grid_rowconfigure(0, weight=1)
        editor_wrap.grid_columnconfigure(1, weight=1)

        mono_font = ("JetBrains Mono", 12) if sys.platform != "win32" else ("Consolas", 11)
        try:
            tk.Label(self, font=mono_font)
        except Exception:
            mono_font = ("Courier", 11)

        self.editor = tk.Text(
            editor_wrap,
            wrap="none",
            undo=True,
            autoseparators=True,
            maxundo=-1,
            bg=THEME_COLORS["bg_editor"],
            fg=THEME_COLORS["fg_text"],
            insertbackground="#60a5fa",
            selectbackground="#264f78",
            relief="flat",
            borderwidth=0,
            padx=10,
            pady=8,
            font=mono_font,
            tabs=("4c",),
        )
        self.gutter = LineNumberGutter(
            editor_wrap,
            self.editor,
            width=48,
            bg=THEME_COLORS["bg_gutter"],
            highlightthickness=0,
        )
        self.gutter.grid(row=0, column=0, sticky="ns", pady=0)
        self.editor.grid(row=0, column=1, sticky="nsew")

        y_scroll = ctk.CTkScrollbar(editor_wrap, command=self._on_editor_yscroll)
        y_scroll.grid(row=0, column=2, sticky="ns")
        x_scroll = ctk.CTkScrollbar(editor_wrap, orientation="horizontal", command=self.editor.xview)
        x_scroll.grid(row=1, column=1, sticky="ew")

        self.editor.configure(
            yscrollcommand=lambda first, last: (y_scroll.set(first, last), self.gutter.redraw()),
            xscrollcommand=x_scroll.set,
        )

        # Configure syntax tags
        self.editor.tag_configure("comment", foreground=THEME_COLORS["syn_comment"])
        self.editor.tag_configure("directive", foreground=THEME_COLORS["syn_directive"])
        self.editor.tag_configure("string", foreground=THEME_COLORS["syn_string"])
        self.editor.tag_configure("interp", foreground=THEME_COLORS["syn_interp"])
        self.editor.tag_configure("math_kw", foreground=THEME_COLORS["syn_math_kw"])
        self.editor.tag_configure("number", foreground=THEME_COLORS["syn_number"])
        self.editor.tag_configure("keyword", foreground=THEME_COLORS["syn_keyword"])
        self.editor.tag_configure("type", foreground=THEME_COLORS["syn_type"])
        self.editor.tag_configure("builtin", foreground=THEME_COLORS["syn_builtin"])
        self.editor.tag_configure("operator", foreground=THEME_COLORS["syn_operator"])

        # Console panel
        console_frame = ctk.CTkFrame(self, corner_radius=8, fg_color=THEME_COLORS["bg_console"])
        console_frame.grid(row=2, column=0, sticky="nsew", padx=10, pady=(0, 6))
        console_frame.grid_rowconfigure(1, weight=1)
        console_frame.grid_columnconfigure(0, weight=1)

        console_hdr = ctk.CTkFrame(console_frame, fg_color="transparent", height=28)
        console_hdr.grid(row=0, column=0, sticky="ew", padx=10, pady=(6, 2))
        console_hdr.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(console_hdr, text="Output Console", font=("Segoe UI", 12, "bold"), text_color=THEME_COLORS["fg_muted"]).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(
            console_hdr,
            text="Clear",
            width=54,
            height=22,
            corner_radius=4,
            fg_color="#222633",
            hover_color="#303647",
            font=("Segoe UI", 11),
            command=self.clear_console,
        ).grid(row=0, column=1, sticky="e")

        self.console = tk.Text(
            console_frame,
            height=7,
            wrap="word",
            bg=THEME_COLORS["bg_console"],
            fg="#d1d5db",
            relief="flat",
            borderwidth=0,
            padx=10,
            pady=6,
            font=(mono_font[0], max(10, mono_font[1] - 1)),
            state="disabled",
        )
        self.console.grid(row=1, column=0, sticky="nsew")
        self.console.tag_configure("ok", foreground=THEME_COLORS["success"])
        self.console.tag_configure("err", foreground=THEME_COLORS["danger"])
        self.console.tag_configure("info", foreground=THEME_COLORS["accent"])

        # Optional stdin row for uinput(...) programs
        stdin_row = ctk.CTkFrame(console_frame, fg_color="transparent")
        stdin_row.grid(row=2, column=0, sticky="ew", padx=10, pady=(2, 8))
        stdin_row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(stdin_row, text="Program input (uinput):", font=("Segoe UI", 11), text_color=THEME_COLORS["fg_muted"]).grid(row=0, column=0, padx=(0, 6))
        self.stdin_entry = ctk.CTkEntry(
            stdin_row,
            height=26,
            placeholder_text="Optional lines separated by \\n (e.g. 75 or 8 Billion\\nRabat\\nexp(x))",
            font=(mono_font[0], 10),
        )
        self.stdin_entry.grid(row=0, column=1, sticky="ew")

        # Status bar
        status_bar = ctk.CTkFrame(self, height=24, corner_radius=0, fg_color=THEME_COLORS["bg_toolbar"])
        status_bar.grid(row=3, column=0, sticky="ew")
        status_bar.grid_columnconfigure(0, weight=1)

        self.file_label = ctk.CTkLabel(status_bar, text="Untitled.csl", font=("Segoe UI", 11), text_color=THEME_COLORS["fg_muted"])
        self.file_label.grid(row=0, column=0, sticky="w", padx=12, pady=2)
        self.cursor_label = ctk.CTkLabel(status_bar, text="Ln 1, Col 1", font=("Segoe UI", 11), text_color=THEME_COLORS["fg_muted"])
        self.cursor_label.grid(row=0, column=1, sticky="e", padx=12, pady=2)

    # ------------------------------------------------------------------
    # Event Bindings
    # ------------------------------------------------------------------
    def _bind_events(self) -> None:
        self.editor.bind("<KeyRelease>", self._on_key_release)
        self.editor.bind("<ButtonRelease-1>", lambda _e: self._update_cursor_status())
        self.editor.bind("<Tab>", self._insert_tab)
        self.editor.bind("<Return>", self._auto_indent)
        self.editor.bind("<Configure>", lambda _e: self.gutter.redraw())
        self.bind("<Control-s>", lambda _e: self.save_file())
        self.bind("<Control-o>", lambda _e: self.open_file())
        self.bind("<Control-n>", lambda _e: self.new_file())
        self.bind("<F5>", lambda _e: self.build_and_run())

    def _on_editor_yscroll(self, *args) -> None:
        self.editor.yview(*args)
        self.gutter.redraw()

    def _on_key_release(self, _event=None) -> None:
        self._update_cursor_status()
        self.gutter.redraw()
        if self._highlight_job is not None:
            self.after_cancel(self._highlight_job)
        self._highlight_job = self.after(60, self._apply_highlighting)

    def _insert_tab(self, _event=None) -> str:
        self.editor.insert("insert", "    ")
        return "break"

    def _auto_indent(self, _event=None) -> str:
        line_idx = self.editor.index("insert linestart")
        line_text = self.editor.get(line_idx, "insert")
        indent = re.match(r"^\s*", line_text).group(0)
        if line_text.rstrip().endswith("{"):
            indent += "    "
        self.editor.insert("insert", "\n" + indent)
        self.gutter.redraw()
        return "break"

    def _update_cursor_status(self) -> None:
        row, col = self.editor.index("insert").split(".")
        self.cursor_label.configure(text=f"Ln {row}, Col {int(col) + 1}")

    # ------------------------------------------------------------------
    # Syntax Highlighting
    # ------------------------------------------------------------------
    def _apply_highlighting(self) -> None:
        self._highlight_job = None
        content = self.editor.get("1.0", "end-1c")
        for tag, _, _ in SYNTAX_RULES:
            self.editor.tag_remove(tag, "1.0", "end")

        # Apply rules in order; comments & strings take precedence over keywords
        for tag, pattern, flags in SYNTAX_RULES:
            for match in re.finditer(pattern, content, flags):
                start = f"1.0+{match.start()}c"
                end = f"1.0+{match.end()}c"
                # Skip overwriting comments for non-comment tags
                if tag != "comment" and "comment" in self.editor.tag_names(start):
                    continue
                # Skip overwriting strings except for ${...} interpolation
                if tag not in ("string", "interp", "comment") and "string" in self.editor.tag_names(start):
                    continue
                self.editor.tag_add(tag, start, end)

    # ------------------------------------------------------------------
    # cslc Directory Configuration
    # ------------------------------------------------------------------
    def browse_cslc_dir(self) -> None:
        chosen = filedialog.askdirectory(title="Select folder containing cslc")
        if not chosen:
            return
        self.cslc_dir = chosen
        self.cslc_entry.delete(0, "end")
        self.cslc_entry.insert(0, chosen)
        self.config_data["cslc_dir"] = chosen
        save_config(self.config_data)
        self._update_cslc_status()

    def _on_cslc_entry_change(self) -> None:
        val = self.cslc_entry.get().strip()
        if val != self.cslc_dir:
            self.cslc_dir = val
            self.config_data["cslc_dir"] = val
            save_config(self.config_data)
        self._update_cslc_status()

    def _update_cslc_status(self) -> None:
        exe = find_cslc_executable(self.cslc_dir)
        if exe is not None:
            self.cslc_badge.configure(text="● cslc ready", text_color=THEME_COLORS["success"])
        else:
            self.cslc_badge.configure(text="● cslc missing", text_color=THEME_COLORS["danger"])

    # ------------------------------------------------------------------
    # File Operations
    # ------------------------------------------------------------------
    def new_file(self) -> None:
        self.current_file = None
        self.editor.delete("1.0", "end")
        self.file_label.configure(text="Untitled.csl")
        self._apply_highlighting()
        self.gutter.redraw()

    def open_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Open C/ Source File",
            filetypes=[("C slash files", "*.csl"), ("All files", "*.*")],
        )
        if not path:
            return
        p = Path(path)
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", p.read_text(encoding="utf-8"))
        self.current_file = p
        self.file_label.configure(text=str(p))
        self._apply_highlighting()
        self.gutter.redraw()

    def save_file(self) -> bool:
        if self.current_file is None:
            path = filedialog.asksaveasfilename(
                title="Save C/ Source File",
                defaultextension=".csl",
                filetypes=[("C slash files", "*.csl"), ("All files", "*.*")],
            )
            if not path:
                return False
            self.current_file = Path(path)
        self.current_file.write_text(self.editor.get("1.0", "end-1c"), encoding="utf-8")
        self.file_label.configure(text=str(self.current_file))
        self._log(f"Saved: {self.current_file}\n", "info")
        return True

    # ------------------------------------------------------------------
    # Console Helpers
    # ------------------------------------------------------------------
    def clear_console(self) -> None:
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")

    def _log(self, text: str, tag: str | None = None) -> None:
        self.console.configure(state="normal")
        if tag:
            self.console.insert("end", text, tag)
        else:
            self.console.insert("end", text)
        self.console.see("end")
        self.console.configure(state="disabled")

    # ------------------------------------------------------------------
    # One-Button Build & Run
    # ------------------------------------------------------------------
    def build_and_run(self) -> None:
        self._on_cslc_entry_change()
        cslc_exe = find_cslc_executable(self.cslc_dir)
        if cslc_exe is None:
            messagebox.showwarning(
                "cslc not found",
                "Please set the folder containing the compiled 'cslc' executable first.",
            )
            self.browse_cslc_dir()
            cslc_exe = find_cslc_executable(self.cslc_dir)
            if cslc_exe is None:
                return

        code = self.editor.get("1.0", "end-1c")
        if not code.strip():
            self._log("Nothing to compile.\n", "err")
            return

        # Auto-save if linked to a file; otherwise write to a temp .csl file
        if self.current_file is not None:
            self.current_file.write_text(code, encoding="utf-8")
            src_path = self.current_file
            out_bin = src_path.with_suffix(".exe" if os.name == "nt" else "")
        else:
            tmp_dir = Path(tempfile.gettempdir()) / "c_slash_ide"
            tmp_dir.mkdir(parents=True, exist_ok=True)
            src_path = tmp_dir / "untitled.csl"
            src_path.write_text(code, encoding="utf-8")
            out_bin = tmp_dir / ("untitled.exe" if os.name == "nt" else "untitled")

        stdin_raw = self.stdin_entry.get().replace("\\n", "\n")
        if stdin_raw and not stdin_raw.endswith("\n"):
            stdin_raw += "\n"

        lib_dir = cslc_exe.parent / "lib"

        self.clear_console()
        self._log(f"[cslc] Compiling {src_path.name}...\n", "info")
        self.run_btn.configure(state="disabled", text="⏳  Building...")

        def worker() -> None:
            compile_cmd = [str(cslc_exe), str(src_path), "-o", str(out_bin)]
            if lib_dir.is_dir():
                compile_cmd.extend(["--lib-dir", str(lib_dir)])

            try:
                comp = subprocess.run(
                    compile_cmd,
                    cwd=str(cslc_exe.parent),
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if comp.returncode != 0:
                    err_msg = comp.stderr or comp.stdout or "Compilation failed."
                    self.after(0, lambda: self._finish_run(f"[Build Error]\n{err_msg}\n", "err"))
                    return

                self.after(0, lambda: self._log(f"[cslc] Build succeeded → {out_bin.name}\n\n", "ok"))

                run = subprocess.run(
                    [str(out_bin)],
                    input=stdin_raw,
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                output_text = run.stdout
                if run.stderr:
                    output_text += f"\n[stderr]\n{run.stderr}"
                status_tag = "ok" if run.returncode == 0 else "err"
                footer = f"\n[Process exited with code {run.returncode}]\n"
                self.after(0, lambda: self._finish_run(output_text, None, footer, status_tag))
            except subprocess.TimeoutExpired:
                self.after(0, lambda: self._finish_run("\n[Error] Execution timed out.\n", "err"))
            except Exception as exc:
                self.after(0, lambda: self._finish_run(f"\n[Error] {exc}\n", "err"))

        threading.Thread(target=worker, daemon=True).start()

    def _finish_run(self, body: str, body_tag: str | None = None, footer: str = "", footer_tag: str | None = None) -> None:
        if body:
            self._log(body, body_tag)
        if footer:
            self._log(footer, footer_tag)
        self.run_btn.configure(state="normal", text="▶  Build & Run")


if __name__ == "__main__":
    app = CSlashIDE()
    app.mainloop()