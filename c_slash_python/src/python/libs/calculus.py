"""
C slash (C/) Standard Library — math/calculus
Zero-dependency pure Python symbolic derivatives, integrals, and equation solvers:
  - first_der(expr)       : symbolic first derivative (e.g. 3x² + 2x -> 6x + 2)
  - integral(expr)        : symbolic indefinite integral (e.g. 3x² + 2x -> x³ + x² + C)
  - integral(expr, a, b)  : definite integral over [a, b] (e.g. x², 0, 3 -> 9)
  - eq(equation)          : linear equation solver (e.g. 2x + 4 = 10 -> x = 3)
  - qeq(equation)         : quadratic equation solver (e.g. x² - 5x + 6 = 0 -> x1 = 3, x2 = 2)
  - peq(equation)         : general polynomial equation solver (degree 1..N)
"""

from __future__ import annotations

import cmath
import math
import re
from fractions import Fraction


def _fmt_num(n: float, tol: float = 1e-7) -> str:
    if abs(n) < tol:
        return "0"
    if abs(n - round(n)) < tol:
        return str(int(round(n)))
    return f"{n:.6g}"


def _fmt_complex(z: complex, tol: float = 1e-6) -> str:
    if abs(z.imag) < tol:
        return _fmt_num(z.real, tol)
    if abs(z.real) < tol:
        return f"{_fmt_num(z.imag, tol)}i"
    sign = "+" if z.imag >= 0 else "-"
    return f"{_fmt_num(z.real, tol)} {sign} {_fmt_num(abs(z.imag), tol)}i"


def _fmt_fraction_or_float(c: float) -> str:
    if abs(c - round(c)) < 1e-9:
        return str(int(round(c)))
    frac = Fraction(c).limit_denominator(100)
    if abs(float(frac) - c) < 1e-9:
        return f"({frac.numerator}/{frac.denominator})"
    return _fmt_num(c)


def _normalize_sup(s: str) -> str:
    sup_map = {
        "⁰": "^0",
        "¹": "^1",
        "²": "^2",
        "³": "^3",
        "⁴": "^4",
        "⁵": "^5",
        "⁶": "^6",
        "⁷": "^7",
        "⁸": "^8",
        "⁹": "^9",
    }
    for k, v in sup_map.items():
        s = s.replace(k, v)
    return s


def _detect_var(expr: str) -> str:
    m = re.search(r"[A-Za-z]", expr)
    return m.group(0) if m else "x"


def parse_poly(expr: str, var: str | None = None) -> dict[int, float]:
    """Parses a univariate polynomial expression into {power: coeff}."""
    if var is None:
        var = _detect_var(expr)
    s = _normalize_sup(expr).replace(" ", "")
    if not s:
        return {}
    if s[0] not in "+-":
        s = "+" + s
    terms: dict[int, float] = {}
    for m in re.finditer(r"([+-])([^+-]+)", s):
        sign = 1.0 if m.group(1) == "+" else -1.0
        body = m.group(2)
        if var in body:
            parts = body.split(var, 1)
            coeff_s = parts[0].rstrip("*")
            coeff = sign * (float(coeff_s) if coeff_s else 1.0)
            exp_s = parts[1]
            if exp_s.startswith("^"):
                power = int(exp_s[1:])
            elif exp_s == "":
                power = 1
            else:
                raise ValueError(f"Unsupported polynomial term: '{body}'")
        else:
            coeff = sign * float(body)
            power = 0
        terms[power] = terms.get(power, 0.0) + coeff
    return terms


def format_poly(terms: dict[int, float], var: str = "x", use_fractions: bool = False) -> str:
    nonzero = sorted(((p, c) for p, c in terms.items() if abs(c) > 1e-12), reverse=True)
    if not nonzero:
        return "0"
    sup_digits = {2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹"}
    parts: list[str] = []
    for idx, (p, c) in enumerate(nonzero):
        abs_c = abs(c)
        if idx == 0:
            sign_prefix = "-" if c < 0 else ""
        else:
            sign_prefix = " - " if c < 0 else " + "
        if p == 0:
            term = _fmt_fraction_or_float(abs_c) if use_fractions else _fmt_num(abs_c)
        else:
            if abs(abs_c - 1.0) < 1e-12:
                coeff_str = ""
            else:
                coeff_str = _fmt_fraction_or_float(abs_c) if use_fractions else _fmt_num(abs_c)
            if p == 1:
                term = f"{coeff_str}{var}"
            elif p in sup_digits:
                term = f"{coeff_str}{var}{sup_digits[p]}"
            else:
                term = f"{coeff_str}{var}^{p}"
        parts.append(sign_prefix + term)
    return "".join(parts)


def _eval_poly(terms: dict[int, float], x: complex | float) -> complex | float:
    total: complex | float = 0.0
    for p, c in terms.items():
        total += c * (x ** p)
    return total


def first_der(expr: str) -> str:
    """Symbolic first derivative of a polynomial expression."""
    var = _detect_var(expr)
    terms = parse_poly(expr, var)
    deriv: dict[int, float] = {}
    for p, c in terms.items():
        if p > 0:
            deriv[p - 1] = deriv.get(p - 1, 0.0) + c * p
    return format_poly(deriv, var)


def integral(raw: str) -> str | float:
    """
    Symbolic indefinite integral or definite integral:
      integral(3x² + 2x)      -> "x³ + x² + C"
      integral(x², 0, 3)      -> 9
    """
    parts = [p.strip() for p in raw.split(",")]
    expr = parts[0]
    var = _detect_var(expr)
    terms = parse_poly(expr, var)
    anti: dict[int, float] = {}
    for p, c in terms.items():
        anti[p + 1] = anti.get(p + 1, 0.0) + c / (p + 1)

    if len(parts) == 1:
        body = format_poly(anti, var, use_fractions=True)
        return "C" if body == "0" else f"{body} + C"
    if len(parts) == 3:
        a = float(eval(parts[1], {"__builtins__": {}}, {"pi": math.pi, "e": math.e}))
        b = float(eval(parts[2], {"__builtins__": {}}, {"pi": math.pi, "e": math.e}))
        val = float(_eval_poly(anti, b)) - float(_eval_poly(anti, a))
        if abs(val - round(val)) < 1e-9:
            return int(round(val))
        return round(val, 6)
    raise ValueError("integral() expects 1 argument (expr) or 3 arguments (expr, lower, upper)")


def _equation_to_poly(equation: str) -> tuple[str, dict[int, float]]:
    if "=" in equation:
        lhs_s, rhs_s = equation.split("=", 1)
    else:
        lhs_s, rhs_s = equation, "0"
    var = _detect_var(lhs_s + rhs_s)
    lhs = parse_poly(lhs_s, var)
    rhs = parse_poly(rhs_s, var)
    terms = dict(lhs)
    for p, c in rhs.items():
        terms[p] = terms.get(p, 0.0) - c
    terms = {p: c for p, c in terms.items() if abs(c) > 1e-12}
    return var, terms


def eq(equation: str) -> str:
    """Linear equation solver: e.g. 2x + 4 = 10 -> x = 3."""
    var, terms = _equation_to_poly(equation)
    deg = max(terms.keys(), default=0)
    if deg > 1:
        return peq(equation)
    a = terms.get(1, 0.0)
    b = terms.get(0, 0.0)
    if abs(a) < 1e-12:
        return "infinite solutions" if abs(b) < 1e-12 else "no solution"
    return f"{var} = {_fmt_num(-b / a)}"


def qeq(equation: str) -> str:
    """Quadratic equation solver: e.g. x² - 5x + 6 = 0 -> x1 = 3, x2 = 2."""
    var, terms = _equation_to_poly(equation)
    a = terms.get(2, 0.0)
    b = terms.get(1, 0.0)
    c = terms.get(0, 0.0)
    if abs(a) < 1e-12:
        return eq(equation)
    disc = b * b - 4.0 * a * c
    if disc > 1e-12:
        sd = math.sqrt(disc)
        r1 = (-b + sd) / (2.0 * a)
        r2 = (-b - sd) / (2.0 * a)
        return f"{var}1 = {_fmt_num(r1)}, {var}2 = {_fmt_num(r2)}"
    elif abs(disc) <= 1e-12:
        return f"{var} = {_fmt_num(-b / (2.0 * a))}"
    else:
        real = -b / (2.0 * a)
        imag = math.sqrt(-disc) / (2.0 * a)
        return f"{var}1 = {_fmt_complex(complex(real, imag))}, {var}2 = {_fmt_complex(complex(real, -imag))}"


def _durand_kerner_roots(coeffs_desc: list[float], max_iter: int = 500, tol: float = 1e-10) -> list[complex]:
    """Finds all complex roots of a polynomial via the Durand-Kerner method."""
    deg = len(coeffs_desc) - 1
    if deg <= 0:
        return []
    lead = coeffs_desc[0]
    norm = [c / lead for c in coeffs_desc]

    def p_val(z: complex) -> complex:
        acc = complex(norm[0], 0.0)
        for c in norm[1:]:
            acc = acc * z + c
        return acc

    radius = 1.0 + max(abs(c) for c in norm[1:])
    roots = [radius * cmath.exp(2j * math.pi * k / deg + 0.1234j) for k in range(deg)]

    for _ in range(max_iter):
        max_delta = 0.0
        new_roots = list(roots)
        for i in range(deg):
            denom = complex(1.0, 0.0)
            for j in range(deg):
                if i != j:
                    diff = roots[i] - roots[j]
                    denom *= diff if abs(diff) > 1e-14 else 1e-14
            delta = p_val(roots[i]) / denom
            new_roots[i] = roots[i] - delta
            max_delta = max(max_delta, abs(delta))
        roots = new_roots
        if max_delta < tol:
            break
    return roots


def peq(equation: str) -> str:
    """General polynomial equation solver for any degree."""
    var, terms = _equation_to_poly(equation)
    if not terms:
        return "infinite solutions"
    deg = max(terms.keys())
    if deg == 0:
        return "no solution"
    if deg == 1:
        return eq(equation)
    if deg == 2:
        return qeq(equation)

    coeffs_desc = [terms.get(p, 0.0) for p in range(deg, -1, -1)]
    roots = _durand_kerner_roots(coeffs_desc)
    roots.sort(key=lambda z: (abs(z.imag) > 1e-6, round(z.real, 6), round(z.imag, 6)))
    return ", ".join(f"{var}{i + 1} = {_fmt_complex(r)}" for i, r in enumerate(roots))
