"""
C slash (C/) Recursive-Descent Parser -> Tuple AST.
Supports:
  - Dedicated `NULL` and `undefined` literal keywords
  - Empty typed variable declarations: `var name:type;` (initialized to `undefined`)
  - Full GUI syntax: `@main Window(...) { @form[(...)] Label/Button/Input ... @endform }`
    including `border_radius`, `bgcolor`, `hover`, `transition`, `align`, `for`, `id`, `onclick`
"""

from __future__ import annotations

from typing import Any

from .lexer import Token
from .types import Bin, CSLError, Hex, NULL, UNDEFINED


class Parser:
    def __init__(self, tokens: list[Token]):
        self.toks = tokens
        self.pos = 0

    def peek(self, off: int = 0) -> Token:
        idx = self.pos + off
        return self.toks[idx] if idx < len(self.toks) else self.toks[-1]

    def advance(self) -> Token:
        t = self.toks[self.pos]
        self.pos += 1
        return t

    def check(self, kind: str) -> bool:
        return self.peek().kind == kind

    def check_id(self, text: str) -> bool:
        t = self.peek()
        return t.kind == "IDENT" and t.text == text

    def match(self, kind: str) -> bool:
        if self.check(kind):
            self.advance()
            return True
        return False

    def match_id(self, text: str) -> bool:
        if self.check_id(text):
            self.advance()
            return True
        return False

    def expect(self, kind: str, msg: str) -> Token:
        if not self.check(kind):
            t = self.peek()
            raise CSLError("SyntaxErr", f"Line {t.line}: expected {msg}, got '{t.text}'")
        return self.advance()

    def parse_program(self) -> list[Any]:
        stmts = []
        while not self.check("END"):
            stmts.append(self.parse_stmt())
        return stmts

    def parse_block(self) -> list[Any]:
        self.expect("LBRACE", "'{'")
        stmts = []
        while not self.check("RBRACE") and not self.check("END"):
            stmts.append(self.parse_stmt())
        self.expect("RBRACE", "'}'")
        return stmts

    def parse_var_decl(self) -> tuple:
        self.expect("IDENT", "'var'")
        name = self.expect("IDENT", "variable name").text
        self.expect("COLON", "':'")
        ty = self.expect("IDENT", "type name").text
        if ty in ("rgb", "hsv") and self.match("LPAREN"):
            args = []
            if not self.check("RPAREN"):
                args.append(self.parse_expr())
                while self.match("COMMA"):
                    args.append(self.parse_expr())
            self.expect("RPAREN", "')'")
            return ("var_ctor", name, ty, args)
        if not self.match("ASSIGN"):
            # `var name:type;` declares an empty variable initialized to `undefined`
            return ("var", name, ty, ("lit", UNDEFINED))
        init = self.parse_expr()
        return ("var", name, ty, init)

    def parse_func(self) -> tuple:
        self.expect("IDENT", "'func'")
        name = self.expect("IDENT", "function name").text
        self.expect("LPAREN", "'('")
        params: list[tuple[str, str | None]] = []
        if not self.check("RPAREN"):
            while True:
                pname = self.expect("IDENT", "parameter name").text
                ptype = None
                if self.match("COLON"):
                    ptype = self.expect("IDENT", "parameter type").text
                params.append((pname, ptype))
                if not self.match("COMMA"):
                    break
        self.expect("RPAREN", "')'")
        body = self.parse_block()
        self.match("SEMI")
        return ("func", name, params, body)

    def _parse_font_prop(self) -> tuple[str, str]:
        fam = self.expect("IDENT", "font family").text
        style = "normal"
        if self.match("DOT"):
            style = self.expect("IDENT", "font style").text
        return (fam, style)

    def _parse_prop_key(self) -> str:
        t = self.peek()
        if t.kind == "IDENT":
            return self.advance().text
        raise CSLError("SyntaxErr", f"Line {t.line}: expected property name, got '{t.text}'")

    def parse_gui_prop_value(self) -> Any:
        t = self.peek()
        if t.kind == "NULL":
            self.advance()
            return NULL
        if t.kind == "UNDEFINED":
            self.advance()
            return UNDEFINED
        if t.kind == "STR":
            return self.advance().text
        if t.kind == "OP" and t.text == "-" and self.peek(1).kind in ("INT", "FLOAT"):
            self.advance()
            num_tok = self.advance()
            return -int(num_tok.text) if num_tok.kind == "INT" else -float(num_tok.text)
        if t.kind == "INT":
            return int(self.advance().text)
        if t.kind == "FLOAT":
            return float(self.advance().text)
        if t.kind == "IDENT":
            if t.text == "true":
                self.advance()
                return True
            if t.text == "false":
                self.advance()
                return False
            if t.text == "var" and self.peek(1).kind == "LPAREN":
                self.advance()
                self.advance()
                vname = self.expect("IDENT", "variable name").text
                self.expect("RPAREN", "')'")
                return ("var", vname)
            return self.advance().text
        raise CSLError("SyntaxErr", f"Line {t.line}: unexpected property value '{t.text}'")

    def parse_gui_form(self, form_opts: dict[str, Any] | None = None) -> dict[str, Any]:
        widgets: list[dict[str, Any]] = []
        while not self.check("END"):
            if self.match("AT"):
                if self.match_id("endform"):
                    self.match("SEMI")
                    break
                raise CSLError("SyntaxErr", f"Line {self.peek().line}: expected 'endform' after '@'")
            if self.match_id("Label"):
                self.expect("LPAREN", "'('")
                props: dict[str, Any] = {}
                text: Any = ""
                if not self.check("RPAREN"):
                    if self.match_id("var"):
                        self.expect("LPAREN", "'('")
                        vname = self.expect("IDENT", "variable name").text
                        self.expect("RPAREN", "')'")
                        text = ("var", vname)
                    elif self.check("NULL"):
                        self.advance()
                        text = NULL
                    elif self.check("UNDEFINED"):
                        self.advance()
                        text = UNDEFINED
                    elif self.check_id("vi"):
                        text = ("expr", self.parse_expr())
                    elif self.check("STR"):
                        text = self.advance().text
                    elif self.check("IDENT") and self.peek(1).kind == "COLON":
                        # Allow Label(color:"#fff", ...) without positional text
                        while True:
                            key = self._parse_prop_key()
                            self.expect("COLON", "':'")
                            if key == "font":
                                props["font"] = self._parse_font_prop()
                            else:
                                props[key] = self.parse_gui_prop_value()
                            if not self.match("COMMA") or self.check("RPAREN"):
                                break
                        text = props.get("value", props.get("text", ""))
                    else:
                        text = ("expr", self.parse_expr())
                    while self.match("COMMA"):
                        if self.check("RPAREN"):
                            break
                        key = self._parse_prop_key()
                        self.expect("COLON", "':'")
                        if key == "font":
                            props["font"] = self._parse_font_prop()
                        else:
                            props[key] = self.parse_gui_prop_value()
                self.expect("RPAREN", "')'")
                self.match("SEMI")
                widgets.append({"kind": "label", "text": text, "props": props})
            elif self.match_id("Button"):
                self.expect("LPAREN", "'('")
                props = {}
                if not self.check("RPAREN"):
                    while True:
                        if self.check("RPAREN"):
                            break
                        key = self._parse_prop_key()
                        self.expect("COLON", "':'")
                        if key == "font":
                            props["font"] = self._parse_font_prop()
                        elif key == "onclick":
                            if self.check("NULL"):
                                self.advance()
                                props["onclick"] = None
                            elif self.check("UNDEFINED"):
                                self.advance()
                                props["onclick"] = None
                            elif self.check("IDENT") and self.peek(1).kind == "LPAREN":
                                fn_name = self.advance().text
                                self.advance()  # '('
                                fn_args = []
                                if not self.check("RPAREN"):
                                    fn_args.append(self.parse_expr())
                                    while self.match("COMMA"):
                                        fn_args.append(self.parse_expr())
                                self.expect("RPAREN", "')'")
                                props["onclick"] = ("call", fn_name, fn_args)
                            else:
                                props["onclick"] = ("keyword", self.expect("IDENT", "onclick handler").text)
                        elif key == "transition":
                            tval = self.parse_gui_prop_value()
                            if self.check("IDENT") and self.peek().text in ("ms", "s"):
                                tval = f"{tval}{self.advance().text}"
                            props[key] = tval
                        else:
                            props[key] = self.parse_gui_prop_value()
                        if not self.match("COMMA"):
                            break
                self.expect("RPAREN", "')'")
                self.match("SEMI")
                widgets.append({"kind": "button", "text": props.get("value", "Button"), "props": props})
            elif self.match_id("Input") or self.match_id("Entry"):
                self.expect("LPAREN", "'('")
                props = {}
                if not self.check("RPAREN"):
                    while True:
                        if self.check("RPAREN"):
                            break
                        key = self._parse_prop_key()
                        self.expect("COLON", "':'")
                        if key == "font":
                            props["font"] = self._parse_font_prop()
                        else:
                            props[key] = self.parse_gui_prop_value()
                        if not self.match("COMMA"):
                            break
                self.expect("RPAREN", "')'")
                self.match("SEMI")
                widgets.append({"kind": "input", "text": props.get("placeholder", ""), "props": props})
            elif self.match_id("TextBox") or self.match_id("Textbox"):
                self.expect("LPAREN", "'('")
                props = {}
                if not self.check("RPAREN"):
                    while True:
                        if self.check("RPAREN"):
                            break
                        key = self._parse_prop_key()
                        self.expect("COLON", "':'")
                        if key == "font":
                            props["font"] = self._parse_font_prop()
                        else:
                            props[key] = self.parse_gui_prop_value()
                        if not self.match("COMMA"):
                            break
                self.expect("RPAREN", "')'")
                self.match("SEMI")
                widgets.append({"kind": "textbox", "text": props.get("text", props.get("value", "")), "props": props})
            elif self.check("RBRACE"):
                break
            else:
                t = self.peek()
                raise CSLError("SyntaxErr", f"Line {t.line}: unexpected token '{t.text}' inside @form")
        return {"opts": form_opts or {}, "widgets": widgets}

    def parse_stmt(self) -> Any:
        if self.match("AT"):
            if self.match_id("import"):
                path = self.expect("STR", "import path").text
                self.match("SEMI")
                return ("import", path)
            if self.match_id("main"):
                win_name = self.expect("IDENT", "Window").text
                self.expect("LPAREN", "'('")
                args = []
                win_opts: dict[str, Any] = {}
                if not self.check("RPAREN"):
                    while True:
                        if self.check("IDENT") and self.peek(1).kind == "COLON":
                            k = self.advance().text
                            self.advance()  # ':'
                            win_opts[k] = self.parse_expr()
                        else:
                            args.append(self.parse_expr())
                        if not self.match("COMMA"):
                            break
                self.expect("RPAREN", "')'")
                self.expect("LBRACE", "'{'")
                forms = []
                while not self.check("RBRACE") and not self.check("END"):
                    if self.match("AT") and self.match_id("form"):
                        form_opts: dict[str, Any] = {}
                        if self.match("LPAREN"):
                            if not self.check("RPAREN"):
                                while True:
                                    fk = self._parse_prop_key()
                                    self.expect("COLON", "':'")
                                    form_opts[fk] = self.parse_gui_prop_value()
                                    if not self.match("COMMA"):
                                        break
                            self.expect("RPAREN", "')'")
                        forms.append(self.parse_gui_form(form_opts))
                    else:
                        t = self.peek()
                        raise CSLError("SyntaxErr", f"Line {t.line}: expected '@form' inside @main {win_name}, got '{t.text}'")
                self.expect("RBRACE", "'}'")
                self.match("SEMI")
                return ("gui_main", win_name, args, win_opts, forms)
            t = self.peek()
            raise CSLError("SyntaxErr", f"Line {t.line}: expected 'import' or 'main' after '@', got '{t.text}'")

        if self.check_id("func"):
            return self.parse_func()

        if self.check_id("class"):
            self.advance()
            cname = self.expect("IDENT", "class name").text
            if self.match("LPAREN"):
                self.match("RPAREN")
            self.expect("LBRACE", "'{'")
            methods = []
            while not self.check("RBRACE") and not self.check("END"):
                if self.check_id("func"):
                    methods.append(self.parse_func())
                else:
                    methods.append(self.parse_stmt())
            self.expect("RBRACE", "'}'")
            self.match("SEMI")
            return ("class", cname, methods)

        if self.check_id("var") and self.peek(1).kind != "LPAREN":
            node = self.parse_var_decl()
            self.match("SEMI")
            return node

        if self.match_id("new"):
            if self.match_id("counter"):
                self.expect("LBRACKET", "'['")
                name = self.expect("IDENT", "counter name").text
                self.expect("ASSIGN", "'='")
                init = self.parse_expr()
                self.expect("RBRACKET", "']'")
                self.match("SEMI")
                return ("counter", name, init)
            if self.match_id("List"):
                self.expect("LPAREN", "'('")
                name = self.expect("IDENT", "list name").text
                self.expect("RPAREN", "')'")
                self.expect("ASSIGN", "'='")
                self.expect("LBRACKET", "'['")
                items = []
                if not self.check("RBRACKET"):
                    items.append(self.parse_expr())
                    while self.match("COMMA"):
                        items.append(self.parse_expr())
                self.expect("RBRACKET", "']'")
                self.match("SEMI")
                return ("list", name, items)
            if self.match_id("Struct"):
                self.expect("LBRACKET", "'['")
                name = self.expect("IDENT", "struct name").text
                self.expect("RBRACKET", "']'")
                self.expect("LBRACE", "'{'")
                entries = []
                while not self.check("RBRACE") and not self.check("END"):
                    k = self.parse_expr()
                    self.expect("COLON", "':'")
                    v = self.parse_expr()
                    entries.append((k, v))
                    if not self.match("COMMA"):
                        self.match("SEMI")
                self.expect("RBRACE", "'}'")
                self.match("SEMI")
                return ("struct", name, entries)
            raise CSLError("SyntaxErr", f"Line {self.peek().line}: unknown 'new' target '{self.peek().text}'")

        if self.match_id("return"):
            val = None
            if self.match("LBRACKET"):
                val = self.parse_expr()
                self.expect("RBRACKET", "']'")
            elif not self.check("SEMI") and not self.check("RBRACE"):
                val = self.parse_expr()
            self.match("SEMI")
            return ("return", val)

        if self.match_id("if"):
            self.expect("LPAREN", "'('")
            cond = self.parse_expr()
            self.expect("RPAREN", "')'")
            self.match_id("then")
            then_b = self.parse_block()
            self.match("SEMI")
            else_b = []
            if self.match_id("else"):
                self.match_id("then")
                else_b = self.parse_block()
                self.match("SEMI")
            return ("if", cond, then_b, else_b)

        if self.match_id("for"):
            if self.match_id("each_item"):
                self.expect("LBRACKET", "'['")
                cvar = self.expect("IDENT", "counter variable").text
                self.expect("RBRACKET", "']'")
                if not self.match_id("in"):
                    raise CSLError("SyntaxErr", f"Line {self.peek().line}: expected 'in'")
                container = self.expect("IDENT", "container name").text
                self.match_id("do")
                body = self.parse_block()
                self.match("SEMI")
                return ("foreach", cvar, container, body)
            self.expect("LPAREN", "'('")
            init = self.parse_var_decl()
            self.expect("SEMI", "';'")
            cond = self.parse_expr()
            if not self.match("COMMA"):
                self.expect("SEMI", "',' or ';'")
            step = self.parse_expr()
            self.expect("RPAREN", "')'")
            self.match_id("do")
            body = self.parse_block()
            self.match("SEMI")
            return ("for", init, cond, step, body)

        if self.match_id("while"):
            self.expect("LPAREN", "'('")
            cond = self.parse_expr()
            self.expect("RPAREN", "')'")
            self.match_id("do")
            body = self.parse_block()
            self.match("SEMI")
            return ("while", cond, body)

        if self.match_id("try"):
            expr_str = self.expect("STR", "try expression string").text
            self.expect("LBRACE", "'{'")
            catches = []
            while self.match_id("catch"):
                err_name = self.expect("IDENT", "error name").text
                cbody = self.parse_block()
                self.match("SEMI")
                catches.append((err_name, cbody))
            self.expect("RBRACE", "'}'")
            self.match("SEMI")
            return ("try", expr_str, catches)

        if self.match_id("set"):
            name = self.expect("IDENT", "variable name").text
            self.expect("ASSIGN", "'='")
            val = self.parse_expr()
            self.match("SEMI")
            return ("assign", name, val)

        if self.check("IDENT") and self.peek(1).kind == "ASSIGN":
            name = self.advance().text
            self.advance()
            val = self.parse_expr()
            self.match("SEMI")
            return ("assign", name, val)

        expr = self.parse_expr()
        self.match("SEMI")
        return ("expr", expr)

    def parse_expr(self) -> Any:
        return self.parse_or()

    def parse_or(self) -> Any:
        left = self.parse_and()
        while self.check("OP") and self.peek().text == "||":
            op = self.advance().text
            left = ("bin", op, left, self.parse_and())
        return left

    def parse_and(self) -> Any:
        left = self.parse_eq()
        while self.check("OP") and self.peek().text == "&&":
            op = self.advance().text
            left = ("bin", op, left, self.parse_eq())
        return left

    def parse_eq(self) -> Any:
        left = self.parse_cmp()
        while self.check("OP") and self.peek().text in ("==", "!="):
            op = self.advance().text
            left = ("bin", op, left, self.parse_cmp())
        return left

    def parse_cmp(self) -> Any:
        left = self.parse_add()
        while self.check("OP") and self.peek().text in ("<", ">", "<=", ">="):
            op = self.advance().text
            left = ("bin", op, left, self.parse_add())
        return left

    def parse_add(self) -> Any:
        left = self.parse_mul()
        while self.check("OP") and self.peek().text in ("+", "-"):
            op = self.advance().text
            left = ("bin", op, left, self.parse_mul())
        return left

    def parse_mul(self) -> Any:
        left = self.parse_unary()
        while self.check("OP") and self.peek().text in ("*", "/", "%"):
            op = self.advance().text
            left = ("bin", op, left, self.parse_unary())
        return left

    def parse_unary(self) -> Any:
        if self.check("OP") and self.peek().text in ("!", "-", "+"):
            op = self.advance().text
            return ("un", op, self.parse_unary())
        return self.parse_postfix()

    def parse_postfix(self) -> Any:
        expr = self.parse_primary()
        while True:
            if self.match("DOT"):
                member = self.expect("IDENT", "member name").text
                if self.match("LBRACKET"):
                    idx = self.parse_expr()
                    self.expect("RBRACKET", "']'")
                    expr = ("index", expr, member, idx)
                elif self.match("LPAREN"):
                    args = []
                    if not self.check("RPAREN"):
                        args.append(self.parse_expr())
                        while self.match("COMMA"):
                            args.append(self.parse_expr())
                    self.expect("RPAREN", "')'")
                    expr = ("method", expr, member, args)
                else:
                    expr = ("method", expr, member, [])
            elif self.match("LBRACKET"):
                if self.check("IDENT") and self.peek(1).kind == "RBRACKET":
                    key_expr = ("lit", self.advance().text)
                else:
                    key_expr = self.parse_expr()
                self.expect("RBRACKET", "']'")
                expr = ("index", expr, "", key_expr)
            else:
                break
        return expr

    def parse_primary(self) -> Any:
        t = self.peek()
        if t.kind == "INT":
            self.advance()
            return ("lit", int(t.text))
        if t.kind == "FLOAT":
            self.advance()
            return ("lit", float(t.text))
        if t.kind == "STR":
            self.advance()
            return ("lit", t.text)
        if t.kind == "HEX":
            self.advance()
            return ("lit", Hex(t.text))
        if t.kind == "BIN":
            self.advance()
            return ("lit", Bin(t.text))
        if t.kind == "NULL":
            self.advance()
            return ("lit", NULL)
        if t.kind == "UNDEFINED":
            self.advance()
            return ("lit", UNDEFINED)
        if t.kind in ("RAW_EVAL_EXPR", "RAW_ARI"):
            self.advance()
            return ("raw_math", t.text)
        if t.kind == "RAW_FIRST_DER":
            self.advance()
            return ("raw_der", t.text)
        if t.kind == "RAW_INTEGRAL":
            self.advance()
            return ("raw_integral", t.text)
        if t.kind == "RAW_EQ":
            self.advance()
            return ("raw_eq", t.text)
        if t.kind == "RAW_QEQ":
            self.advance()
            return ("raw_qeq", t.text)
        if t.kind == "RAW_PEQ":
            self.advance()
            return ("raw_peq", t.text)
        if self.match("LPAREN"):
            e = self.parse_expr()
            self.expect("RPAREN", "')'")
            return e
        if self.match("LBRACKET"):
            self.expect("LPAREN", "'(' inside comparison bracket")
            words = []
            while not self.check("RPAREN") and not self.check("END"):
                words.append(self.expect("IDENT", "comparison word").text)
            self.expect("RPAREN", "')'")
            self.expect("LPAREN", "'(' for comparison args")
            args = []
            if not self.check("RPAREN"):
                args.append(self.parse_expr())
                while self.match("COMMA"):
                    args.append(self.parse_expr())
            self.expect("RPAREN", "')'")
            self.expect("RBRACKET", "']'")
            return ("call", "_".join(words), args)
        if t.kind == "IDENT":
            self.advance()
            if t.text == "true":
                return ("lit", True)
            if t.text == "false":
                return ("lit", False)
            if t.text == "var" and self.match("LPAREN"):
                name = self.expect("IDENT", "variable name").text
                self.expect("RPAREN", "')'")
                return ("id", name)
            if t.text == "vi":
                if self.match("LPAREN"):
                    s = self.expect("STR", "vi string").text
                    self.expect("RPAREN", "')'")
                    return ("vi", s)
                if self.check("STR"):
                    s = self.advance().text
                    return ("vi", s)
            if self.match("LPAREN"):
                args = []
                if not self.check("RPAREN"):
                    args.append(self.parse_expr())
                    while self.match("COMMA"):
                        args.append(self.parse_expr())
                self.expect("RPAREN", "')'")
                return ("call", t.text, args)
            return ("id", t.text)
        raise CSLError("SyntaxErr", f"Line {t.line}: unexpected token '{t.text}'")
