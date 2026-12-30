#!/usr/bin/env python3
"""
Launcher for the C slash (C/) CustomTkinter IDE.
Usage:
    py -3.13 csl_ide.py [optional_file.csl]
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.python.ide.app import launch_ide

if __name__ == "__main__":
    initial = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
    raise SystemExit(launch_ide(initial_file=initial))
