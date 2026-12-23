"""
C slash (C/) IDE - CustomTkinter Desktop Editor & One-Button Runner
Works with BOTH:
  - csl.py  (Pure Python runtime - zero C++ dependencies)
  - cslc / cslc.exe  (Standalone C++20 runtime)

Point the folder picker at the directory containing csl.py or cslc(.exe)
and click "Run" (or press F5).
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

DEFAULT_CODE = """@import "math/calculus";
@import "math/expressions/";

//**
Welcome to C slash (C/) IDE!
1. Click "Browse" and select the folder containing csl.py or cslc.exe
2. Click "Run" (or press F5)
**//

var name:str = "Bob";
var color:rgb(22, 99, 66);
output(vi("Hello ${var(name)} - color ${var(color)} (${color.to_hex()})"));

output(ari(7 + 4 * 8(5 + 9) + 8 - (7/5)));
output(first_der(3x² + 2x));
output(integral(3x² + 2x));
output(eq(2x + 4 = 10));
output(qeq(x² - 5x + 6 = 0));
output(peq(x³ - 6x² + 11x - 6 = 0));
"""

# ---------------------------------------------------------------------------
# C slash (C/) syntax highlighting rules
# ---------------------------------------------------------------------------
SYNTAX_RULES: list[tuple[str, str, int]] = [
    ("comment", r"//\*\*[\s\S]*?\*\*//", 0),
    ("comment", r"/\*[\s\S]*?\*/", 0),
    ("comment", r"//[^\n]*", 0),
    ("directive", r"@import\b", 0),
    ("string", r'"(?:\\.|[^"\\])*"', 0),
    ("math_kw", r"\b(?:eval_expr|ari|first_der|integral|eq|qeq|peq)\b", 0),
    ("number", r"\b0[xX][0-9a-fA-F]+\b", 0),
    ("number", r"\b0[bB][01]+\b", 0),
    ("number", r"\b\d+\.\d+\b|\b\d+\b", 0),
    (
        "keyword",
        r"\b(?:var|func|class|self|return|if|then|else|for|each_item|in|do|"
        r"while|new|List|Struct|counter|try|catch|or|and|true|false)\b",
        0,
    ),
    ("type", r"\b(?:int|str|double|float|bool|bin|hex|rgb|hsv)\b", 0),
    ("error", r"\b(?:DivisionByZeroErr|FileNotFoundErr|AnyErr|SyntaxErr|TypeErr|NameErr)\b", 0),
    (
        "builtin",
        r"\b(?:output|uinput|vi|bigger|smaller|equals|inc|dec|fs|get|"
        r"content|write|instantiate|to_hex|to_bin|to_hsv|to_rgb|idx|key|value|len|push)\b",
        0,
    ),
    ("interp", r"\$\{[^}]*\}", 0),
    ("operator", r"==|!=|<=|>=|&&|\|\||[+\-*/%=<>!:]", 0),
]

THEME = {
    "bg_window": "#12141a",
    "bg_toolbar": "#1a1d26",
    "bg_editor": "#161922",
    "bg_gutter": "#12141c",
    "bg_console": "#0f1117",
    "fg_text": "#e6e9f0",
    "fg_gutter": "#5a6275",
    "fg_muted": "#8b93a6",
    "accent": "#3b82f6",
    "success": "#22c55e",
    "danger": "#ef4444",
    # Syntax colors
    "syn_comment": "#6a737d",
    "syn_directive": "#c084fc",
    "syn_string": "#86efac",
    "syn_interp": "#fde047",
    "syn_math_kw": "#f472b6",
    "syn_number": "#fb923c",
    "syn_keyword": "#60a5fa",
    "syn_type": "#2dd4bf",
    "syn_error": "#f87171",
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


def find_runner(folder: str) -> tuple[str, Path] | None:
    """Finds cslc(.exe) or csl.py inside the configured folder."""
    if not folder:
        return None
    d = Path(folder)
    if not d.exists():
        return None
    # Prefer pure-Python csl.py when present (full Unicode + calculus support, zero C++ deps)
    py_runner = d / "csl.py"
    if py_runner.is_file():
        return ("python", py_runner)
    exe_names = ["cslc.exe", "cslc"] if os.name == "nt" else ["cslc", "cslc.exe"]
    for name in exe_names:
        p = d / name
        if p.is_file():
            return ("cslc", p)
    return None


class LineNumberGutter(tk.Canvas):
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
                fill=THEME["fg_gutter"],
                font=self.text_widget.cget("font"),
            )
            i = self.text_widget.index(f"{i}+1line")


class CSlashIDE(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("C slash (C/) IDE")
        self.geometry("1140x750")
        self.minsize(820, 520)
        self.configure(fg_color=THEME["bg_window"])

        self.config_data = load_config()
        default_dir = self.config_data.get("cslc_dir", "")
        # Auto-detect if c_slash_ide.py sits next to csl.py or cslc
        if not find_runner(default_dir):
            here = str(Path(__file__).resolve().parent)
            if find_runner(here):
                default_dir = here
        self.runner_dir: str = default_dir
        self.current_file: Path | None = None
        self._highlight_job: str | None = None

        self._build_ui()
        self._bind_events()
        self._update_runner_status()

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
        toolbar = ctk.CTkFrame(self, height=50, corner_radius=0, fg_color=THEME["bg_toolbar"])
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.grid_columnconfigure(4, weight=1)

        btn_opts = dict(height=32, corner_radius=6, font=("Segoe UI", 12))
        ctk.CTkButton(toolbar, text="New", width=58, fg_color="#2a2f3d", hover_color="#383f52", command=self.new_file, **btn_opts).grid(row=0, column=0, padx=(10, 4), pady=9)
        ctk.CTkButton(toolbar, text="Open", width=62, fg_color="#2a2f3d", hover_color="#383f52", command=self.open_file, **btn_opts).grid(row=0, column=1, padx=4, pady=9)
        ctk.CTkButton(toolbar, text="Save", width=62, fg_color="#2a2f3d", hover_color="#383f52", command=self.save_file, **btn_opts).grid(row=0, column=2, padx=4, pady=9)

        # Runner directory picker (csl.py or cslc)
        dir_frame = ctk.CTkFrame(toolbar, fg_color="transparent")
        dir_frame.grid(row=0, column=4, sticky="ew", padx=12)
        dir_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(dir_frame, text="C/ folder:", font=("Segoe UI", 12), text_color=THEME["fg_muted"]).grid(row=0, column=0, padx=(0, 6))
        self.dir_entry = ctk.CTkEntry(
            dir_frame,
            height=30,
            placeholder_text="Folder containing csl.py or cslc(.exe)...",
            font=("Consolas", 11),
        )
        self.dir_entry.grid(row=0, column=1, sticky="ew")
        if self.runner_dir:
            self.dir_entry.insert(0, self.runner_dir)
        self.dir_entry.bind("<FocusOut>", lambda _e: self._on_dir_change())
        self.dir_entry.bind("<Return>", lambda _e: self._on_dir_change())

        ctk.CTkButton(
            dir_frame,
            text="Browse",
            width=72,
            height=30,
            corner_radius=6,
            fg_color="#2a2f3d",
            hover_color="#383f52",
            font=("Segoe UI", 12),
            command=self.browse_dir,
        ).grid(row=0, column=2, padx=(6, 0))

        self.runner_badge = ctk.CTkLabel(
            toolbar,
            text="● not found",
            font=("Segoe UI", 11, "bold"),
            text_color=THEME["danger"],
            width=120,
        )
        self.runner_badge.grid(row=0, column=5, padx=6)

        self.run_btn = ctk.CTkButton(
            toolbar,
            text="▶  Run (F5)",
            width=124,
            height=34,
            corner_radius=6,
            fg_color=THEME["success"],
            hover_color="#16a34a",
            text_color="#08140d",
            font=("Segoe UI", 13, "bold"),
            command=self.run_program,
        )
        self.run_btn.grid(row=0, column=6, padx=(6, 12), pady=8)

        # Editor
        editor_wrap = ctk.CTkFrame(self, corner_radius=8, fg_color=THEME["bg_editor"])
        editor_wrap.grid(row=1, column=0, sticky="nsew", padx=10, pady=(10, 6))
        editor_wrap.grid_rowconfigure(0, weight=1)
        editor_wrap.grid_columnconfigure(1, weight=1)

        mono_font = ("Consolas", 11) if os.name == "nt" else ("JetBrains Mono", 12)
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
            bg=THEME["bg_editor"],
            fg=THEME["fg_text"],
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
            bg=THEME["bg_gutter"],
            highlightthickness=0,
        )
        self.gutter.grid(row=0, column=0, sticky="ns")
        self.editor.grid(row=0, column=1, sticky="nsew")

        y_scroll = ctk.CTkScrollbar(editor_wrap, command=self._on_yscroll)
        y_scroll.grid(row=0, column=2, sticky="ns")
        x_scroll = ctk.CTkScrollbar(editor_wrap, orientation="horizontal", command=self.editor.xview)
        x_scroll.grid(row=1, column=1, sticky="ew")

        self.editor.configure(
            yscrollcommand=lambda first, last: (y_scroll.set(first, last), self.gutter.redraw()),
            xscrollcommand=x_scroll.set,
        )

        for tag in ("comment", "directive", "string", "interp", "math_kw", "number", "keyword", "type", "error", "builtin", "operator"):
            self.editor.tag_configure(tag, foreground=THEME[f"syn_{tag}"])

        # Console panel
        console_frame = ctk.CTkFrame(self, corner_radius=8, fg_color=THEME["bg_console"])
        console_frame.grid(row=2, column=0, sticky="nsew", padx=10, pady=(0, 6))
        console_frame.grid_rowconfigure(1, weight=1)
        console_frame.grid_columnconfigure(0, weight=1)

        console_hdr = ctk.CTkFrame(console_frame, fg_color="transparent", height=28)
        console_hdr.grid(row=0, column=0, sticky="ew", padx=10, pady=(6, 2))
        console_hdr.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(console_hdr, text="Output Console", font=("Segoe UI", 12, "bold"), text_color=THEME["fg_muted"]).grid(row=0, column=0, sticky="w")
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
            bg=THEME["bg_console"],
            fg="#d1d5db",
            relief="flat",
            borderwidth=0,
            padx=10,
            pady=6,
            font=(mono_font[0], max(10, mono_font[1])),
            state="disabled",
        )
        self.console.grid(row=1, column=0, sticky="nsew")
        self.console.tag_configure("ok", foreground=THEME["success"])
        self.console.tag_configure("err", foreground=THEME["danger"])
        self.console.tag_configure("info", foreground=THEME["accent"])

        # Stdin row for uinput(...) programs
        stdin_row = ctk.CTkFrame(console_frame, fg_color="transparent")
        stdin_row.grid(row=2, column=0, sticky="ew", padx=10, pady=(2, 8))
        stdin_row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(stdin_row, text="Input (uinput):", font=("Segoe UI", 11), text_color=THEME["fg_muted"]).grid(row=0, column=0, padx=(0, 6))
        self.stdin_entry = ctk.CTkEntry(
            stdin_row,
            height=26,
            placeholder_text=r"Optional inputs separated by \n (e.g. 75 or 10\n0 or 8 Billion\nRabat\nexp(x))",
            font=(mono_font[0], 10),
        )
        self.stdin_entry.grid(row=0, column=1, sticky="ew")

        # Status bar
        status_bar = ctk.CTkFrame(self, height=24, corner_radius=0, fg_color=THEME["bg_toolbar"])
        status_bar.grid(row=3, column=0, sticky="ew")
        status_bar.grid_columnconfigure(0, weight=1)

        self.file_label = ctk.CTkLabel(status_bar, text="Untitled.csl", font=("Segoe UI", 11), text_color=THEME["fg_muted"])
        self.file_label.grid(row=0, column=0, sticky="w", padx=12, pady=2)
        self.cursor_label = ctk.CTkLabel(status_bar, text="Ln 1, Col 1", font=("Segoe UI", 11), text_color=THEME["fg_muted"])
        self.cursor_label.grid(row=0, column=1, sticky="e", padx=12, pady=2)

    # ------------------------------------------------------------------
    # Events & Editing Helpers
    # ------------------------------------------------------------------
    def _bind_events(self) -> None:
        self.editor.bind("<KeyRelease>", self._on_key_release)
        self.editor.bind("<ButtonRelease-1>", lambda _e: self._update_cursor_status())
        self.editor.bind("<Tab>", lambda _e: (self.editor.insert("insert", "    "), "break")[1])
        self.editor.bind("<Return>", self._auto_indent)
        self.editor.bind("<Configure>", lambda _e: self.gutter.redraw())
        self.bind("<Control-s>", lambda _e: self.save_file())
        self.bind("<Control-o>", lambda _e: self.open_file())
        self.bind("<Control-n>", lambda _e: self.new_file())
        self.bind("<F5>", lambda _e: self.run_program())

    def _on_yscroll(self, *args) -> None:
        self.editor.yview(*args)
        self.gutter.redraw()

    def _on_key_release(self, _event=None) -> None:
        self._update_cursor_status()
        self.gutter.redraw()
        if self._highlight_job is not None:
            self.after_cancel(self._highlight_job)
        self._highlight_job = self.after(60, self._apply_highlighting)

    def _auto_indent(self, _event=None) -> str:
        line_text = self.editor.get("insert linestart", "insert")
        indent = re.match(r"^\s*", line_text).group(0)
        if line_text.rstrip().endswith("{"):
            indent += "    "
        self.editor.insert("insert", "\n" + indent)
        self.gutter.redraw()
        return "break"

    def _update_cursor_status(self) -> None:
        row, col = self.editor.index("insert").split(".")
        self.cursor_label.configure(text=f"Ln {row}, Col {int(col) + 1}")

    def _apply_highlighting(self) -> None:
        self._highlight_job = None
        content = self.editor.get("1.0", "end-1c")
        for tag, _, _ in SYNTAX_RULES:
            self.editor.tag_remove(tag, "1.0", "end")
        for tag, pattern, flags in SYNTAX_RULES:
            for match in re.finditer(pattern, content, flags):
                start = f"1.0+{match.start()}c"
                end = f"1.0+{match.end()}c"
                if tag != "comment" and "comment" in self.editor.tag_names(start):
                    continue
                if tag not in ("string", "interp", "comment") and "string" in self.editor.tag_names(start):
                    continue
                self.editor.tag_add(tag, start, end)

    # ------------------------------------------------------------------
    # Runner Config
    # ------------------------------------------------------------------
    def browse_dir(self) -> None:
        chosen = filedialog.askdirectory(title="Select folder containing csl.py or cslc(.exe)")
        if not chosen:
            return
        self.runner_dir = chosen
        self.dir_entry.delete(0, "end")
        self.dir_entry.insert(0, chosen)
        self.config_data["cslc_dir"] = chosen
        save_config(self.config_data)
        self._update_runner_status()

    def _on_dir_change(self) -> None:
        val = self.dir_entry.get().strip()
        if val != self.runner_dir:
            self.runner_dir = val
            self.config_data["cslc_dir"] = val
            save_config(self.config_data)
        self._update_runner_status()

    def _update_runner_status(self) -> None:
        found = find_runner(self.runner_dir)
        if found is None:
            self.runner_badge.configure(text="● not found", text_color=THEME["danger"])
        else:
            kind, path = found
            label = f"● {path.name} ready" if kind == "cslc" else "● csl.py ready"
            self.runner_badge.configure(text=label, text_color=THEME["success"])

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
    # Console & One-Button Run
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

    def run_program(self) -> None:
        self._on_dir_change()
        found = find_runner(self.runner_dir)
        if found is None:
            messagebox.showwarning(
                "C/ runner not found",
                "Select the folder containing csl.py or cslc(.exe).",
            )
            self.browse_dir()
            found = find_runner(self.runner_dir)
            if found is None:
                return

        code = self.editor.get("1.0", "end-1c")
        if not code.strip():
            self._log("Nothing to run.\n", "err")
            return

        if self.current_file is not None:
            self.current_file.write_text(code, encoding="utf-8")
            src_path = self.current_file
        else:
            tmp_dir = Path(tempfile.gettempdir()) / "c_slash_ide"
            tmp_dir.mkdir(parents=True, exist_ok=True)
            src_path = tmp_dir / "untitled.csl"
            src_path.write_text(code, encoding="utf-8")

        stdin_raw = self.stdin_entry.get().replace("\\n", "\n")
        if stdin_raw and not stdin_raw.endswith("\n"):
            stdin_raw += "\n"

        kind, runner_path = found
        self.clear_console()
        self._log(f"[{runner_path.name}] Running {src_path.name}...\n\n", "info")
        self.run_btn.configure(state="disabled", text="⏳  Running...")

        def worker() -> None:
            cmd = [str(runner_path), str(src_path)] if kind == "cslc" else [sys.executable, str(runner_path), str(src_path)]
            try:
                run_env = os.environ.copy()
                run_env["PYTHONUTF8"] = "1"
                run_env["PYTHONIOENCODING"] = "utf-8"
                res = subprocess.run(
                    cmd,
                    cwd=str(runner_path.parent),
                    input=stdin_raw,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env=run_env,
                    timeout=30,
                )
                body = res.stdout
                if res.stderr:
                    body += f"\n[stderr]\n{res.stderr}"
                tag = "ok" if res.returncode == 0 else "err"
                footer = f"\n[Exited with code {res.returncode}]\n"
                self.after(0, lambda: self._finish_run(body, None, footer, tag))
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
        self.run_btn.configure(state="normal", text="▶  Run (F5)")


if __name__ == "__main__":
    app = CSlashIDE()
    app.mainloop()