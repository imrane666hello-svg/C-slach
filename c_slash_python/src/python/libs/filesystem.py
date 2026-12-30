"""
C slash (C/) Standard Library — filesystem/
Provides `fs.get(path)` with `.content()`, `.write(text)`, `.append(text)`, `.exists()`, `.remove()`.
"""

from __future__ import annotations

from pathlib import Path

from ..runtime.types import CSLError


class CSLFileHandle:
    def __init__(self, path: str):
        self.path = Path(path)

    def content(self) -> str:
        if not self.path.exists():
            raise CSLError("FileNotFoundErr", f"File not found: {self.path}")
        return self.path.read_text(encoding="utf-8")

    def write(self, text: str) -> None:
        if self.path.parent and str(self.path.parent) not in ("", "."):
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(str(text), encoding="utf-8")

    def append(self, text: str) -> None:
        if self.path.parent and str(self.path.parent) not in ("", "."):
            self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(str(text))

    def exists(self) -> bool:
        return self.path.exists()

    def remove(self) -> bool:
        if self.path.exists():
            self.path.unlink()
            return True
        return False


class CSLFilesystem:
    @staticmethod
    def get(path: str) -> CSLFileHandle:
        return CSLFileHandle(path)
