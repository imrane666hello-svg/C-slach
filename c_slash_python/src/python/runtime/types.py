"""
C slash (C/) First-Class Runtime Types, Singletons (NULL, undefined), and Errors.
"""

from __future__ import annotations

from typing import Any


class CSLError(Exception):
    def __init__(self, err_type: str, message: str):
        super().__init__(message)
        self.err_type = err_type


class ReturnSignal(Exception):
    def __init__(self, value: Any):
        self.value = value


class CSLNull:
    """Singleton runtime representation of the `NULL` keyword."""

    _instance: "CSLNull | None" = None

    def __new__(cls) -> "CSLNull":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __bool__(self) -> bool:
        return False

    def __eq__(self, other: object) -> bool:
        return isinstance(other, CSLNull)

    def __hash__(self) -> int:
        return hash("CSL_NULL")

    def __str__(self) -> str:
        return "NULL"

    def __repr__(self) -> str:
        return "NULL"


class CSLUndefined:
    """Singleton runtime representation of the `undefined` keyword."""

    _instance: "CSLUndefined | None" = None

    def __new__(cls) -> "CSLUndefined":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __bool__(self) -> bool:
        return False

    def __eq__(self, other: object) -> bool:
        return isinstance(other, CSLUndefined)

    def __hash__(self) -> int:
        return hash("CSL_UNDEFINED")

    def __str__(self) -> str:
        return "undefined"

    def __repr__(self) -> str:
        return "undefined"


NULL = CSLNull()
UNDEFINED = CSLUndefined()


def is_empty_value(val: Any) -> bool:
    return val is NULL or val is UNDEFINED or val is None


def format_value(val: Any) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if val is NULL:
        return "NULL"
    if val is UNDEFINED:
        return "undefined"
    return str(val)


def value_type_name(val: Any) -> str:
    if val is NULL:
        return "NULL"
    if val is UNDEFINED:
        return "undefined"
    if isinstance(val, bool):
        return "bool"
    if isinstance(val, int):
        return "int"
    if isinstance(val, float):
        return "double"
    if isinstance(val, str):
        return "str"
    if isinstance(val, Bin):
        return "bin"
    if isinstance(val, Hex):
        return "hex"
    if isinstance(val, RGB):
        return "rgb"
    if isinstance(val, HSV):
        return "hsv"
    if isinstance(val, CSLList):
        return "List"
    if isinstance(val, CSLStruct):
        return "Struct"
    if isinstance(val, CSLInstance):
        return val.cls_name
    return type(val).__name__


def sizeof_value(val: Any) -> int:
    """Returns the logical size in bytes of a C/ value (matches C++ runtime)."""
    if val is NULL or val is UNDEFINED or val is None:
        return 0
    if isinstance(val, bool):
        return 1
    if isinstance(val, int):
        return 8
    if isinstance(val, float):
        return 8
    if isinstance(val, str):
        return len(val.encode("utf-8"))
    if isinstance(val, (Bin, Hex)):
        return 8
    if isinstance(val, RGB):
        return 3
    if isinstance(val, HSV):
        return 24
    if isinstance(val, CSLList):
        return sum(sizeof_value(x) for x in val.items)
    if isinstance(val, CSLStruct):
        return sum(sizeof_value(e._k) + sizeof_value(e._v) for e in val.entries)
    if isinstance(val, CSLInstance):
        return sum(sizeof_value(v) for v in val.fields.values())
    return 0


class Bin:
    def __init__(self, v: Any):
        if isinstance(v, Bin):
            self.value = v.value
        elif isinstance(v, str):
            self.value = int(v, 2)
        else:
            self.value = int(v)

    def __str__(self) -> str:
        return f"-0b{abs(self.value):b}" if self.value < 0 else f"0b{self.value:b}"

    def __repr__(self) -> str:
        return str(self)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Bin) and self.value == other.value


class Hex:
    def __init__(self, v: Any):
        if isinstance(v, Hex):
            self.value = v.value
        elif isinstance(v, str):
            self.value = int(v, 16)
        else:
            self.value = int(v)

    def __str__(self) -> str:
        return f"0x{self.value:X}"

    def __repr__(self) -> str:
        return str(self)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Hex) and self.value == other.value


class RGB:
    def __init__(self, r: float, g: float, b: float):
        self.r = max(0, min(255, int(r)))
        self.g = max(0, min(255, int(g)))
        self.b = max(0, min(255, int(b)))

    def to_hex(self) -> str:
        return f"#{self.r:02X}{self.g:02X}{self.b:02X}"

    def to_hsv(self) -> "HSV":
        r1, g1, b1 = self.r / 255.0, self.g / 255.0, self.b / 255.0
        cmax, cmin = max(r1, g1, b1), min(r1, g1, b1)
        delta = cmax - cmin
        if delta < 1e-9:
            h = 0.0
        elif cmax == r1:
            h = 60.0 * (((g1 - b1) / delta) % 6.0)
        elif cmax == g1:
            h = 60.0 * (((b1 - r1) / delta) + 2.0)
        else:
            h = 60.0 * (((r1 - g1) / delta) + 4.0)
        s = 0.0 if cmax < 1e-9 else delta / cmax
        return HSV(h, s, cmax)

    def __str__(self) -> str:
        return f"rgb({self.r}, {self.g}, {self.b})"

    def __repr__(self) -> str:
        return str(self)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, RGB) and (self.r, self.g, self.b) == (other.r, other.g, other.b)


class HSV:
    def __init__(self, h: float, s: float, v: float):
        self.h = float(h)
        self.s = float(s)
        self.v = float(v)

    def to_rgb(self) -> RGB:
        c = self.v * self.s
        hh = (self.h % 360.0) / 60.0
        x = c * (1.0 - abs((hh % 2.0) - 1.0))
        if hh < 1:
            r1, g1, b1 = c, x, 0.0
        elif hh < 2:
            r1, g1, b1 = x, c, 0.0
        elif hh < 3:
            r1, g1, b1 = 0.0, c, x
        elif hh < 4:
            r1, g1, b1 = 0.0, x, c
        elif hh < 5:
            r1, g1, b1 = x, 0.0, c
        else:
            r1, g1, b1 = c, 0.0, x
        m = self.v - c
        return RGB(round((r1 + m) * 255), round((g1 + m) * 255), round((b1 + m) * 255))

    def __str__(self) -> str:
        return f"hsv({self.h:.1f}, {self.s * 100.0:.1f}%, {self.v * 100.0:.1f}%)"

    def __repr__(self) -> str:
        return str(self)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, HSV) and (self.h, self.s, self.v) == (other.h, other.s, other.v)


class CSLList:
    def __init__(self, items: list[Any]):
        self.items = list(items)
        self.idx = self.items

    def len(self) -> int:
        return len(self.items)

    def push(self, item: Any) -> None:
        self.items.append(item)

    def pop(self) -> Any:
        if not self.items:
            raise CSLError("IndexErr", "Cannot pop from an empty list")
        return self.items.pop()

    def __str__(self) -> str:
        return "[" + ", ".join(format_value(x) for x in self.items) + "]"

    def __repr__(self) -> str:
        return str(self)


class StructEntry:
    def __init__(self, k: Any, v: Any):
        self._k = k
        self._v = v

    def key(self) -> Any:
        return self._k

    def value(self) -> Any:
        return self._v

    def __str__(self) -> str:
        return f"{format_value(self._k)}: {format_value(self._v)}"


class CSLStruct:
    def __init__(self, entries: list[tuple[Any, Any]]):
        self.entries = [StructEntry(k, v) for k, v in entries]
        self.idx = self.entries

    def len(self) -> int:
        return len(self.entries)

    def get(self, key: Any) -> Any:
        for e in self.entries:
            if e._k == key:
                return e._v
        return UNDEFINED

    def __str__(self) -> str:
        return "{" + ", ".join(str(e) for e in self.entries) + "}"


class CSLInstance:
    def __init__(self, cls_name: str):
        self.cls_name = cls_name
        self.fields: dict[str, Any] = {}

    def __getitem__(self, key: str) -> Any:
        return self.fields.get(key, UNDEFINED)

    def __setitem__(self, key: str, value: Any) -> None:
        self.fields[key] = value

    def __str__(self) -> str:
        return f"<{self.cls_name} instance>"


def cast_value(val: Any, ty: str | None) -> Any:
    """Casts a value to a C/ declared type while preserving NULL and undefined."""
    if val is NULL or val is UNDEFINED:
        return val
    if ty is None:
        return val
    try:
        if ty == "int":
            return int(val)
        if ty in ("double", "float"):
            return float(val)
        if ty == "str":
            return format_value(val)
        if ty == "bool":
            if isinstance(val, str):
                return val.lower() in ("true", "1", "yes")
            return bool(val)
        if ty == "bin":
            return val if isinstance(val, Bin) else Bin(val)
        if ty == "hex":
            return val if isinstance(val, Hex) else Hex(val)
    except (ValueError, TypeError) as exc:
        raise CSLError("TypeErr", f"Cannot convert {format_value(val)!r} to {ty}: {exc}") from exc
    return val
