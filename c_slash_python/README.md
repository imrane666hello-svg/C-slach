# C slash (C/) — Python Interpreter, Native C++17 Compiler & CustomTkinter IDE

A complete dual-backend runtime for **C slash (C/)** (`.csl`) featuring:
- A **zero-dependency Python interpreter** with modular standard libraries (`math/expressions`, `math/calculus`, `filesystem`, `gui`).
- A **native C++17 compiler** (`bin/cslc.exe`) with matching C++ header libraries (`src/cpp/lib/*.hpp`) that compiles `.csl` files into standalone native executables via `g++`.
- A **CustomTkinter IDE** (`csl_ide.py`) with syntax highlighting, line numbers, file explorer, live console + `uinput` bar, C++ code emission viewer, and one-click Run/Build for both Python and C++.

## Directory Structure

```text
c_slash_python/
├── csl.py                  # Unified CLI launcher (Python / --cpp / --ide / --check)
├── csl_ide.py              # CustomTkinter IDE launcher
├── build_cpp.py            # Compiles src/cpp/cslc.cpp -> bin/cslc(.exe)
├── requirements.txt        # Optional dependency: customtkinter (for IDE & modern GUI)
├── bin/
│   └── cslc.exe            # Compiled native C++17 compiler
├── src/
│   ├── python/
│   │   ├── cli.py
│   │   ├── runtime/        # types (NULL, undefined), lexer, parser, interpreter
│   │   ├── libs/           # expressions, calculus, filesystem, gui (CTk + Tk fallback)
│   │   └── ide/            # CustomTkinter IDE (app.py)
│   └── cpp/
│       ├── cslc.cpp        # Compiler driver
│       ├── frontend/       # token, lexer, ast, parser, codegen
│       └── lib/            # csl_runtime, csl_math, csl_calculus, csl_fs, csl_gui
├── examples/               # 01..17 runnable .csl programs
└── tests/
    └── test_suite.py       # End-to-end tests for Python, C++, NULL/undefined, GUI & IDE
```

## Quick Start

### Python Interpreter (zero dependencies)
```bash
python csl.py examples/01_hello_colors.csl
python csl.py examples/14_calculus_suite.csl
python csl.py examples/16_null_undefined.csl
python csl.py examples/17_gui_rounded.csl
```

### Native C++17 Compiler (`cslc`)
```bash
# Rebuild compiler if needed (requires g++ in PATH)
python build_cpp.py

# Compile & run directly
bin/cslc.exe examples/16_null_undefined.csl --run
# Or via csl.py
python csl.py --cpp examples/14_calculus_suite.csl

# Build a standalone executable
bin/cslc.exe examples/01_hello_colors.csl -o hello.exe

# Inspect generated C++17 source
bin/cslc.exe examples/16_null_undefined.csl --emit-cpp out.cpp
```

### CustomTkinter IDE
```bash
# On this machine, CustomTkinter is installed in Python 3.13:
py -3.13 csl_ide.py
# Or with any Python that has customtkinter installed:
python csl.py --ide
```

## New & Updated Language Features

- **`NULL` & `undefined` keywords:** Distinct first-class empty values (`NULL == NULL` is `true`, `undefined == undefined` is `true`, `NULL == undefined` is `false`; both are falsy).
- **Empty typed variable declaration:** `var name:type;` declares a variable initialized to `undefined` while preserving its declared type for later assignment.
- **Type & size helpers:** `type(x)`, `sizeof(x)`, `is_null(x)`, `is_undefined(x)`.
- **TextBox widget:** `TextBox(width:380, height:110, maxcol:20, maxrow:4);` — all properties are optional (`TextBox();` works with defaults and no error). `maxcol` / `maxrow` limits are enforced live in CustomTkinter, Tkinter, and native Win32 C++ GUIs.
- **Working GUI with `border_radius`:** Fixed form attachment (`win.add_form(form)`), `@main`/`@import` parsing, font family normalization (`SegoeUI` → `Segoe UI`), and `border_radius` support across `Window`, `@form(...)`, `Label`, `Input`, `TextBox`, and `Button` (in CustomTkinter, rounded Tkinter fallback, and native Win32 GDI C++ GUI).
