"""
C slash (C/) Lexer.
Recognizes `NULL` and `undefined` as dedicated keyword tokens, raw math/calculus
call payloads, multi-line `//** ... **//` comments, `/* ... */` blocks, and `//`.
"""

from __future__ import annotations

from dataclasses import dataclass

from .types import CSLError


@dataclass
class Token:
    kind: str
    text: str
    line: int = 1


_RAW_CALL_WORDS = ("eval_expr", "ari", "first_der", "integral", "peq", "qeq", "eq")


def tokenize(src: str) -> list[Token]:
    out: list[Token] = []
    pos = 0
    line = 1
    n = len(src)

    def match_word(w: str) -> bool:
        if src[pos : pos + len(w)] != w:
            return False
        after = pos + len(w)
        if after < n and (src[after].isalnum() or src[after] == "_"):
            return False
        return True

    while pos < n:
        ch = src[pos]
        if ch.isspace():
            if ch == "\n":
                line += 1
            pos += 1
            continue

        # Multi-line C/ comment: //** ... **//
        if src[pos : pos + 4] == "//**":
            pos += 4
            while pos < n and src[pos : pos + 4] != "**//":
                if src[pos] == "\n":
                    line += 1
                pos += 1
            pos = min(n, pos + 4)
            continue

        # Block comment: /* ... */
        if src[pos : pos + 2] == "/*":
            pos += 2
            while pos < n and src[pos : pos + 2] != "*/":
                if src[pos] == "\n":
                    line += 1
                pos += 1
            pos = min(n, pos + 2)
            continue

        # Single-line comment: // ...
        if src[pos : pos + 2] == "//":
            pos += 2
            while pos < n and src[pos] != "\n":
                pos += 1
            continue

        # Raw math / calculus payloads: eval_expr[...], ari(...), first_der(...), etc.
        matched_raw = False
        for rw in _RAW_CALL_WORDS:
            if match_word(rw):
                start_line = line
                save = pos
                pos += len(rw)
                while pos < n and src[pos].isspace():
                    if src[pos] == "\n":
                        line += 1
                    pos += 1
                open_ch = "[" if rw == "eval_expr" else "("
                close_ch = "]" if rw == "eval_expr" else ")"
                if pos < n and src[pos] == open_ch:
                    pos += 1
                    start = pos
                    depth = 1
                    while pos < n and depth > 0:
                        if src[pos] == "\n":
                            line += 1
                        if src[pos] == open_ch:
                            depth += 1
                        elif src[pos] == close_ch:
                            depth -= 1
                        if depth > 0:
                            pos += 1
                    if depth != 0:
                        raise CSLError("SyntaxErr", f"Line {start_line}: unterminated {rw}{open_ch}...{close_ch}")
                    raw_text = src[start:pos]
                    pos += 1
                    out.append(Token(f"RAW_{rw.upper()}", raw_text, start_line))
                    matched_raw = True
                    break
                pos = save
                line = start_line
        if matched_raw:
            continue

        # String literals
        if ch == '"':
            start_line = line
            pos += 1
            buf: list[str] = []
            while pos < n and src[pos] != '"':
                if src[pos] == "\\" and pos + 1 < n:
                    pos += 1
                    esc = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}.get(src[pos], src[pos])
                    buf.append(esc)
                    pos += 1
                else:
                    if src[pos] == "\n":
                        line += 1
                    buf.append(src[pos])
                    pos += 1
            if pos >= n:
                raise CSLError("SyntaxErr", f"Line {start_line}: unterminated string")
            pos += 1
            out.append(Token("STR", "".join(buf), start_line))
            continue

        # Numeric literals (hex, bin, float, int)
        if ch.isdigit():
            start = pos
            if ch == "0" and pos + 1 < n and src[pos + 1] in "xX":
                pos += 2
                while pos < n and src[pos] in "0123456789abcdefABCDEF":
                    pos += 1
                out.append(Token("HEX", src[start:pos], line))
            elif ch == "0" and pos + 1 < n and src[pos + 1] in "bB":
                pos += 2
                while pos < n and src[pos] in "01":
                    pos += 1
                out.append(Token("BIN", src[start:pos], line))
            else:
                is_float = False
                while pos < n and src[pos].isdigit():
                    pos += 1
                if pos + 1 < n and src[pos] == "." and src[pos + 1].isdigit():
                    is_float = True
                    pos += 1
                    while pos < n and src[pos].isdigit():
                        pos += 1
                out.append(Token("FLOAT" if is_float else "INT", src[start:pos], line))
            continue

        # Identifiers & dedicated keywords (NULL, undefined)
        if ch.isalpha() or ch == "_":
            start = pos
            while pos < n and (src[pos].isalnum() or src[pos] == "_"):
                pos += 1
            word = src[start:pos]
            if word == "NULL":
                out.append(Token("NULL", word, line))
            elif word == "undefined":
                out.append(Token("UNDEFINED", word, line))
            else:
                out.append(Token("IDENT", word, line))
            continue

        # Two-char operators
        two = src[pos : pos + 2]
        if two in ("==", "!=", "<=", ">=", "&&", "||"):
            out.append(Token("OP", two, line))
            pos += 2
            continue

        # Single-char tokens
        single_map = {
            "@": "AT",
            ":": "COLON",
            ";": "SEMI",
            ",": "COMMA",
            ".": "DOT",
            "(": "LPAREN",
            ")": "RPAREN",
            "{": "LBRACE",
            "}": "RBRACE",
            "[": "LBRACKET",
            "]": "RBRACKET",
            "=": "ASSIGN",
        }
        if ch in single_map:
            out.append(Token(single_map[ch], ch, line))
        elif ch in "+-*/%<>!":
            out.append(Token("OP", ch, line))
        else:
            raise CSLError("SyntaxErr", f"Line {line}: unexpected character '{ch}'")
        pos += 1

    out.append(Token("END", "", line))
    return out
