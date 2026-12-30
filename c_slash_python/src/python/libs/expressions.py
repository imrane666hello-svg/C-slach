"""
C slash (C/) Standard Library — math/expressions
Evaluates arithmetic & Unicode math expressions with implicit multiplication.
Supports: π, ², ³, √, sqrt, sin, cos, tan, exp, ln, log, abs, pi, e, var(x).
"""

from __future__ import annotations

import math
import re
from typing import Any, Callable

from ..runtime.types import CSLError, NULL, UNDEFINED

BUILTIN_MATH_FUNCS: dict[str, Callable[[float], float]] = {
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "exp": math.exp,
    "ln": math.log,
    "log": math.log10,
    "abs": abs,
}


def _to_number(val: Any, name: str) -> float:
    if val is NULL:
        raise CSLError("NullErr", f"Variable '{name}' is NULL and cannot be used in math")
    if val is UNDEFINED:
        raise CSLError("UndefinedErr", f"Variable '{name}' is undefined and cannot be used in math")
    try:
        return float(val)
    except (ValueError, TypeError) as exc:
        raise CSLError("TypeErr", f"Variable '{name}' is not numeric: {val!r}") from exc


def eval_math_expr(expr: str, env_vars: dict[str, Any]) -> int | float:
    """Evaluates arithmetic & Unicode math expressions with implicit multiplication."""

    def repl_var(m: re.Match[str]) -> str:
        name = m.group(1).strip()
        if name not in env_vars:
            raise CSLError("NameErr", f"Unknown variable '{name}'")
        return repr(_to_number(env_vars[name], name))

    s = re.sub(r"\bvar\(\s*([A-Za-z_]\w*)\s*\)", repl_var, expr)

    toks: list[tuple[str, Any]] = []

    def prev_is_val() -> bool:
        return bool(toks) and toks[-1][0] in ("NUM", "IDENT", "RPAREN")

    def push(kind: str, val: Any) -> None:
        if kind in ("NUM", "IDENT", "LPAREN"):
            if toks and prev_is_val():
                is_fn_call = (
                    kind == "LPAREN"
                    and toks[-1][0] == "IDENT"
                    and toks[-1][1] in BUILTIN_MATH_FUNCS
                )
                if not is_fn_call:
                    toks.append(("OP", "*"))
        toks.append((kind, val))

    i = 0
    while i < len(s):
        ch = s[i]
        if ch.isspace():
            i += 1
        elif ch == "π":
            push("NUM", math.pi)
            i += 1
        elif ch == "²":
            toks.append(("OP", "^"))
            toks.append(("NUM", 2.0))
            i += 1
        elif ch == "³":
            toks.append(("OP", "^"))
            toks.append(("NUM", 3.0))
            i += 1
        elif ch == "√":
            push("IDENT", "sqrt")
            i += 1
        elif ch.isdigit() or ch == ".":
            start = i
            while i < len(s) and (s[i].isdigit() or s[i] == "."):
                i += 1
            push("NUM", float(s[start:i]))
        elif ch.isalpha() or ch == "_":
            start = i
            while i < len(s) and ((s[i].isascii() and s[i].isalnum()) or s[i] == "_"):
                i += 1
            word = s[start:i]
            if (
                word not in BUILTIN_MATH_FUNCS
                and word not in env_vars
                and word not in ("pi", "e")
                and len(word) > 1
            ):
                for letter in word:
                    push("IDENT", letter)
            else:
                push("IDENT", word)
        elif ch == "(":
            push("LPAREN", "(")
            i += 1
        elif ch == ")":
            toks.append(("RPAREN", ")"))
            i += 1
        elif ch in "+-*/^":
            toks.append(("OP", ch))
            i += 1
        else:
            raise CSLError("SyntaxErr", f"Unexpected character '{ch}' in math expression")

    pos = 0

    def peek() -> tuple[str, Any]:
        return toks[pos] if pos < len(toks) else ("END", None)

    def advance() -> tuple[str, Any]:
        nonlocal pos
        t = toks[pos]
        pos += 1
        return t

    def parse_add() -> float:
        val = parse_mul()
        while peek()[0] == "OP" and peek()[1] in ("+", "-"):
            op = advance()[1]
            r = parse_mul()
            val = val + r if op == "+" else val - r
        return val

    def parse_mul() -> float:
        val = parse_pow()
        while peek()[0] == "OP" and peek()[1] in ("*", "/"):
            op = advance()[1]
            r = parse_pow()
            if op == "/":
                if r == 0:
                    raise CSLError("DivisionByZeroErr", "cannot divide by zero")
                val /= r
            else:
                val *= r
        return val

    def parse_pow() -> float:
        base = parse_unary()
        if peek() == ("OP", "^"):
            advance()
            return base ** parse_pow()
        return base

    def parse_unary() -> float:
        if peek() == ("OP", "-"):
            advance()
            return -parse_unary()
        if peek() == ("OP", "+"):
            advance()
            return parse_unary()
        return parse_primary()

    def parse_primary() -> float:
        k, v = peek()
        if k == "NUM":
            advance()
            return float(v)
        if k == "LPAREN":
            advance()
            val = parse_add()
            if peek()[0] != "RPAREN":
                raise CSLError("SyntaxErr", "Missing ')' in math expression")
            advance()
            return val
        if k == "IDENT":
            advance()
            if v in BUILTIN_MATH_FUNCS and peek()[0] == "LPAREN":
                advance()
                arg = parse_add()
                if peek()[0] != "RPAREN":
                    raise CSLError("SyntaxErr", f"Missing ')' after {v}")
                advance()
                return BUILTIN_MATH_FUNCS[v](arg)
            if v == "pi":
                return math.pi
            if v == "e":
                return math.e
            if v in env_vars:
                return _to_number(env_vars[v], v)
            raise CSLError("NameErr", f"Unknown variable '{v}' in math expression")
        raise CSLError("SyntaxErr", f"Unexpected token '{v}' in math expression")

    res = parse_add()
    if pos < len(toks):
        raise CSLError("SyntaxErr", f"Unexpected trailing token '{toks[pos][1]}'")
    if abs(res - round(res)) < 1e-12:
        return int(round(res))
    return round(res, 10)
