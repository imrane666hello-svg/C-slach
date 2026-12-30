"""
C slash (C/) Unified CLI.
Usage:
    python csl.py <program.csl>           Run with the Python interpreter
    python csl.py --ide [program.csl]     Launch the CustomTkinter IDE
    python csl.py --cpp <program.csl>     Compile & run with the native C++ compiler (bin/cslc.exe)
    python csl.py --check <program.csl>   Parse & syntax-check without running
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from .runtime.interpreter import run_source
from .runtime.lexer import tokenize
from .runtime.parser import Parser
from .runtime.types import CSLError

ROOT_DIR = Path(__file__).resolve().parents[2]
CSLC_PATH = ROOT_DIR / "bin" / ("cslc.exe" if sys.platform == "win32" else "cslc")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0

    if args[0] == "--ide":
        from .ide.app import launch_ide

        initial = Path(args[1]).resolve() if len(args) > 1 else None
        return launch_ide(initial_file=initial)

    if args[0] == "--check":
        if len(args) < 2:
            print("csl: error: missing file for --check", file=sys.stderr)
            return 1
        path = Path(args[1])
        if not path.is_file():
            print(f"csl: error: file not found: {path}", file=sys.stderr)
            return 1
        try:
            tokens = tokenize(path.read_text(encoding="utf-8"))
            Parser(tokens).parse_program()
            print(f"OK: {path}")
            return 0
        except CSLError as err:
            print(f"csl: {err.err_type}: {err}", file=sys.stderr)
            return 1

    if args[0] == "--cpp":
        if len(args) < 2:
            print("csl: error: missing file for --cpp", file=sys.stderr)
            return 1
        if not CSLC_PATH.is_file():
            print(
                f"csl: error: native compiler not found at {CSLC_PATH}. Run: python build_cpp.py",
                file=sys.stderr,
            )
            return 1
        proc = subprocess.run([str(CSLC_PATH), args[1], "--run", *args[2:]])
        return proc.returncode

    path = Path(args[0])
    if not path.is_file():
        print(f"csl: error: file not found: {path}", file=sys.stderr)
        return 1
    try:
        run_source(path.read_text(encoding="utf-8"), base_dir=path.resolve().parent)
        return 0
    except CSLError as err:
        print(f"csl: {err.err_type}: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
