#!/usr/bin/env python3
"""
Builds the native C slash (C/) C++17 compiler (`bin/cslc.exe` / `bin/cslc`).
Usage:
    python build_cpp.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "cpp" / "cslc.cpp"
OUT = ROOT / "bin" / ("cslc.exe" if sys.platform == "win32" else "cslc")


def main() -> int:
    cxx = shutil.which("g++") or shutil.which("clang++")
    if not cxx:
        print("build_cpp: error: neither g++ nor clang++ was found in PATH.", file=sys.stderr)
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        cxx,
        "-std=c++17",
        "-O2",
        "-Wall",
        "-Wextra",
        "-finput-charset=UTF-8",
        "-fexec-charset=UTF-8",
        str(SRC),
        "-o",
        str(OUT),
    ]
    print("Building:", " ".join(cmd))
    rc = subprocess.call(cmd)
    if rc == 0:
        print(f"OK: Built {OUT}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
