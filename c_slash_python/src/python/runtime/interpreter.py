"""
C slash (C/) Tree-Walking Interpreter.
Connects the core runtime to the modular Python standard library:
  - math/expressions (src/python/libs/expressions.py)
  - math/calculus    (src/python/libs/calculus.py)
  - filesystem/      (src/python/libs/filesystem.py)
  - gui              (src/python/libs/gui.py)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

from ..libs import calculus as _calc_lib
from ..libs import expressions as _expr_lib
from ..libs import filesystem as _fs_lib
from ..libs import gui as _gui_lib
from .lexer import tokenize
from .parser import Parser
from .types import (
    Bin,
    CSLError,
    CSLInstance,
    CSLList,
    CSLStruct,
    HSV,
    Hex,
    NULL,
    RGB,
    ReturnSignal,
    UNDEFINED,
    cast_value,
    format_value,
    is_empty_value,
    sizeof_value,
    value_type_name,
)


class Interpreter:
    def __init__(self, base_dir: Path | None = None):
        self.base_dir = base_dir or Path.cwd()
        self.globals: dict[str, Any] = {"fs": _fs_lib.CSLFilesystem()}
        self.global_types: dict[str, str] = {}
        self.funcs: dict[str, tuple[list[tuple[str, str | None]], list[Any]]] = {}
        self.classes: dict[str, dict[str, tuple[list[tuple[str, str | None]], list[Any]]]] = {}
        self.counters: set[str] = set()
        self._loaded_imports: set[Path] = set()

    def run(self, stmts: list[Any]) -> None:
        self.exec_block(stmts, self.globals, self.global_types)

    def _find_counter(self, expr: Any) -> str | None:
        if not isinstance(expr, tuple):
            return None
        if expr[0] == "id" and expr[1] in self.counters:
            return expr[1]
        for sub in expr[1:]:
            if isinstance(sub, tuple):
                r = self._find_counter(sub)
                if r:
                    return r
            elif isinstance(sub, list):
                for item in sub:
                    r = self._find_counter(item)
                    if r:
                        return r
        return None

    def _block_mutates(self, body: list[Any], var: str) -> bool:
        for st in body:
            if st[0] == "assign" and st[1] == var:
                return True
            if st[0] == "expr" and st[1][0] == "call" and st[1][1] in ("inc", "dec"):
                if st[1][2] and st[1][2][0] == ("id", var):
                    return True
        return False

    def _resolve_gui_prop(self, val: Any, env: dict[str, Any], allow_env_ident: bool = False) -> Any:
        if isinstance(val, tuple) and len(val) == 2 and val[0] == "var":
            return env.get(val[1], UNDEFINED)
        if allow_env_ident and isinstance(val, str) and val in env:
            return env[val]
        return val

    def _resolve_gui_int(self, val: Any, env: dict[str, Any], default: int) -> int:
        resolved = self._resolve_gui_prop(val, env, allow_env_ident=True)
        if is_empty_value(resolved):
            return default
        try:
            return int(resolved)
        except (ValueError, TypeError) as exc:
            raise CSLError("TypeErr", f"Expected integer GUI property, got {format_value(resolved)!r}") from exc

    def _resolve_gui_text(self, raw_text: Any, env: dict[str, Any]) -> str:
        if isinstance(raw_text, tuple):
            if raw_text[0] == "var":
                return format_value(env.get(raw_text[1], UNDEFINED))
            if raw_text[0] == "expr":
                return format_value(self.eval_expr(raw_text[1], env))
        return format_value(raw_text)

    def _build_gui_window(
        self,
        win_name: str,
        arg_exprs: list[Any],
        win_opts: dict[str, Any],
        forms_data: list[dict[str, Any]],
        env: dict[str, Any],
    ) -> _gui_lib.GuiWindow:
        args = [self.eval_expr(a, env) for a in arg_exprs]
        opts = {k: self.eval_expr(v, env) for k, v in win_opts.items()}

        if "name" in opts and not is_empty_value(opts["name"]):
            title = format_value(opts["name"])
        elif len(args) >= 1 and not is_empty_value(args[0]):
            title = format_value(args[0])
        else:
            title = f"C/ {win_name}"

        w = int(opts["width"]) if "width" in opts and not is_empty_value(opts["width"]) else (
            int(args[1]) if len(args) >= 2 and not is_empty_value(args[1]) else 520
        )
        h = int(opts["height"]) if "height" in opts and not is_empty_value(opts["height"]) else (
            int(args[2]) if len(args) >= 3 and not is_empty_value(args[2]) else 340
        )
        raw_icon = opts.get("icon", None)
        icon = None if is_empty_value(raw_icon) else str(raw_icon)
        win_bg = str(opts["bgcolor"]) if "bgcolor" in opts and not is_empty_value(opts["bgcolor"]) else "#141821"
        win_br = int(opts["border_radius"]) if "border_radius" in opts and not is_empty_value(opts["border_radius"]) else 12

        win = _gui_lib.GuiWindow(
            title=title,
            width=w,
            height=h,
            icon=icon,
            bgcolor=win_bg,
            border_radius=win_br,
        )

        for form_spec in forms_data:
            fopts = form_spec.get("opts", {})
            form_bg = self._resolve_gui_prop(fopts.get("bgcolor", "#1e2433"), env, allow_env_ident=True)
            form_br = self._resolve_gui_int(fopts.get("border_radius", win_br), env, win_br)
            form = _gui_lib.GuiForm(
                bgcolor="#1e2433" if is_empty_value(form_bg) else format_value(form_bg),
                border_radius=form_br,
            )

            for item in form_spec.get("widgets", []):
                props = item["props"]
                fam, style = props.get("font", ("Segoe UI", "normal"))
                color_val = self._resolve_gui_prop(props.get("color", "#e6e9f0"), env, allow_env_ident=True)
                color_str = "#e6e9f0" if is_empty_value(color_val) else format_value(color_val)
                kind = item.get("kind")

                if kind == "button":
                    bg_val = self._resolve_gui_prop(props.get("bgcolor", "#2563eb"), env, allow_env_ident=True)
                    hover_val = self._resolve_gui_prop(props.get("hover", "#1d4ed8"), env, allow_env_ident=True)
                    icon_val = self._resolve_gui_prop(props.get("icon", None), env)
                    if is_empty_value(icon_val):
                        icon_val = None
                    val_text = self._resolve_gui_prop(item["text"], env)
                    onclick_spec = props.get("onclick", None)
                    action_cb: Any = None
                    if isinstance(onclick_spec, tuple) and onclick_spec[0] == "keyword":
                        kw = onclick_spec[1]
                        if kw in ("close", "exit", "quit"):
                            action_cb = "close"
                        elif kw in self.funcs:
                            params, body = self.funcs[kw]
                            action_cb = lambda _r, p=params, b=body: self._safe_gui_callback(p, b, [])
                    elif isinstance(onclick_spec, tuple) and onclick_spec[0] == "call":
                        _, fn_name, fn_arg_exprs = onclick_spec
                        if fn_name in self.funcs:
                            params, body = self.funcs[fn_name]
                            action_cb = lambda _r, p=params, b=body, ae=fn_arg_exprs, e=env: self._safe_gui_callback(
                                p, b, [self.eval_expr(x, e) for x in ae]
                            )
                        elif fn_name in ("close", "exit", "quit"):
                            action_cb = "close"

                    width_val = None
                    if "width" in props:
                        width_val = self._resolve_gui_int(props["width"], env, 120)

                    form.add_widget(
                        _gui_lib.GuiButton(
                            text=format_value(val_text),
                            icon=icon_val,
                            onclick=action_cb,
                            bgcolor="#2563eb" if is_empty_value(bg_val) else format_value(bg_val),
                            font_family=str(fam),
                            font_style=str(style),
                            color=color_str,
                            hover="#1d4ed8" if is_empty_value(hover_val) else format_value(hover_val),
                            transition=str(props.get("transition", "150ms")),
                            border_radius=self._resolve_gui_int(props.get("border_radius", 6), env, 6),
                            align=str(props.get("align", "center")),
                            size=self._resolve_gui_int(props.get("size", 13), env, 13),
                            width=width_val,
                            height=self._resolve_gui_int(props.get("height", 38), env, 38),
                        )
                    )
                elif kind == "input":
                    bg_val = self._resolve_gui_prop(props.get("bgcolor", "#0f172a"), env, allow_env_ident=True)
                    ph_val = self._resolve_gui_prop(item["text"], env)
                    form.add_widget(
                        _gui_lib.GuiInput(
                            widget_id=str(props.get("id", "")),
                            placeholder="" if is_empty_value(ph_val) else format_value(ph_val),
                            font_family=str(fam),
                            font_style=str(style),
                            color=color_str,
                            bgcolor="#0f172a" if is_empty_value(bg_val) else format_value(bg_val),
                            size=self._resolve_gui_int(props.get("size", 13), env, 13),
                            border_radius=self._resolve_gui_int(props.get("border_radius", 6), env, 6),
                            width=self._resolve_gui_int(props.get("width", 260), env, 260),
                            height=self._resolve_gui_int(props.get("height", 36), env, 36),
                            align=str(props.get("align", "center")),
                        )
                    )
                elif kind == "textbox":
                    bg_val = self._resolve_gui_prop(props.get("bgcolor", "#0f172a"), env, allow_env_ident=True)
                    txt_val = self._resolve_gui_prop(item["text"], env)
                    maxcol_val = None
                    if "maxcol" in props:
                        mc = self._resolve_gui_int(props["maxcol"], env, 0)
                        maxcol_val = mc if mc > 0 else None
                    maxrow_val = None
                    if "maxrow" in props:
                        mr = self._resolve_gui_int(props["maxrow"], env, 0)
                        maxrow_val = mr if mr > 0 else None
                    form.add_widget(
                        _gui_lib.GuiTextBox(
                            widget_id=str(props.get("id", "")),
                            text="" if is_empty_value(txt_val) else format_value(txt_val),
                            font_family=str(fam),
                            font_style=str(style),
                            color=color_str,
                            bgcolor="#0f172a" if is_empty_value(bg_val) else format_value(bg_val),
                            size=self._resolve_gui_int(props.get("size", 13), env, 13),
                            border_radius=self._resolve_gui_int(props.get("border_radius", 6), env, 6),
                            width=self._resolve_gui_int(props.get("width", 320), env, 320),
                            height=self._resolve_gui_int(props.get("height", 120), env, 120),
                            maxcol=maxcol_val,
                            maxrow=maxrow_val,
                            align=str(props.get("align", "center")),
                        )
                    )
                else:
                    lbl_bg_raw = props.get("bgcolor", None)
                    lbl_bg_val = self._resolve_gui_prop(lbl_bg_raw, env, allow_env_ident=True) if lbl_bg_raw is not None else None
                    lbl_bg = None if is_empty_value(lbl_bg_val) else format_value(lbl_bg_val)
                    form.add_widget(
                        _gui_lib.GuiLabel(
                            text=self._resolve_gui_text(item["text"], env),
                            font_family=str(fam),
                            font_style=str(style),
                            widget_id=str(props.get("id", "")),
                            color=color_str,
                            bgcolor=lbl_bg,
                            size=self._resolve_gui_int(props.get("size", 12), env, 12),
                            for_input=str(props.get("for", "")),
                            align=str(props.get("align", "left")),
                            border_radius=self._resolve_gui_int(props.get("border_radius", 0), env, 0),
                            padding=self._resolve_gui_int(props.get("padding", 6), env, 6),
                        )
                    )

            win.add_form(form)
        return win

    def _safe_gui_callback(self, params: list[tuple[str, str | None]], body: list[Any], args: list[Any]) -> None:
        try:
            self._call_func(params, body, args)
        except CSLError as err:
            print(f"csl: {err.err_type}: {err}", file=sys.stderr, flush=True)

    def exec_block(self, stmts: list[Any], env: dict[str, Any], types: dict[str, str] | None = None) -> None:
        tmap = self.global_types if types is None else types
        for st in stmts:
            self.exec_stmt(st, env, tmap)

    def exec_stmt(self, st: Any, env: dict[str, Any], types: dict[str, str] | None = None) -> None:
        tmap = self.global_types if types is None else types
        kind = st[0]

        if kind == "gui_main":
            _, win_name, arg_exprs, win_opts, forms_data = st
            win = self._build_gui_window(win_name, arg_exprs, win_opts, forms_data, env)
            win.show()
            return

        if kind == "import":
            path_str = st[1].strip()
            if path_str.endswith(".csl"):
                target = (self.base_dir / path_str).resolve()
                if target not in self._loaded_imports:
                    if not target.is_file():
                        raise CSLError("FileNotFoundErr", f"Imported file not found: {path_str}")
                    self._loaded_imports.add(target)
                    sub_tokens = tokenize(target.read_text(encoding="utf-8"))
                    sub_ast = Parser(sub_tokens).parse_program()
                    self.exec_block(sub_ast, env, tmap)
            return

        if kind == "func":
            _, name, params, body = st
            self.funcs[name] = (params, body)
            return

        if kind == "class":
            _, cname, members = st
            methods = {}
            for m in members:
                if m[0] == "func":
                    methods[m[1]] = (m[2], m[3])
            self.classes[cname] = methods
            return

        if kind == "var":
            _, name, ty, init_expr = st
            val = self.eval_expr(init_expr, env)
            tmap[name] = ty
            env[name] = cast_value(val, ty)
            return

        if kind == "var_ctor":
            _, name, ty, arg_exprs = st
            args = [self.eval_expr(a, env) for a in arg_exprs]
            tmap[name] = ty
            env[name] = RGB(*args) if ty == "rgb" else HSV(*args)
            return

        if kind == "counter":
            _, name, init_expr = st
            val = self.eval_expr(init_expr, env)
            tmap[name] = "int"
            env[name] = int(val)
            self.counters.add(name)
            return

        if kind == "list":
            _, name, item_exprs = st
            tmap[name] = "List"
            env[name] = CSLList([self.eval_expr(e, env) for e in item_exprs])
            return

        if kind == "struct":
            _, name, entry_exprs = st
            tmap[name] = "Struct"
            env[name] = CSLStruct([(self.eval_expr(k, env), self.eval_expr(v, env)) for k, v in entry_exprs])
            return

        if kind == "assign":
            _, name, val_expr = st
            val = self.eval_expr(val_expr, env)
            declared_ty = tmap.get(name)
            env[name] = cast_value(val, declared_ty)
            return

        if kind == "return":
            val = self.eval_expr(st[1], env) if st[1] is not None else UNDEFINED
            raise ReturnSignal(val)

        if kind == "expr":
            self.eval_expr(st[1], env)
            return

        if kind == "if":
            _, cond, then_b, else_b = st
            if self.eval_expr(cond, env):
                self.exec_block(then_b, env, tmap)
            elif else_b:
                self.exec_block(else_b, env, tmap)
            return

        if kind == "for":
            _, init, cond, step, body = st
            self.exec_stmt(init, env, tmap)
            while self.eval_expr(cond, env):
                self.exec_block(body, env, tmap)
                self.eval_expr(step, env)
            return

        if kind == "foreach":
            _, cvar, cname, body = st
            container = env.get(cname, UNDEFINED)
            if not isinstance(container, (CSLList, CSLStruct)):
                raise CSLError("TypeErr", f"'{cname}' is not iterable (got {value_type_name(container)})")
            for i in range(container.len()):
                env[cvar] = i
                self.exec_block(body, env, tmap)
            return

        if kind == "while":
            _, cond, body = st
            ctr = self._find_counter(cond)
            auto_inc = ctr is not None and not self._block_mutates(body, ctr)
            guard = 0
            while self.eval_expr(cond, env):
                self.exec_block(body, env, tmap)
                if auto_inc and ctr is not None:
                    env[ctr] += 1
                guard += 1
                if guard > 1_000_000:
                    raise CSLError("RuntimeErr", "While loop exceeded safety limit")
            return

        if kind == "try":
            _, expr_str, catches = st
            try:
                sub_tokens = tokenize(expr_str)
                sub_ast = Parser(sub_tokens).parse_program()
                self.exec_block(sub_ast, env, tmap)
            except CSLError as err:
                handled = False
                for cname, cbody in catches:
                    if cname == err.err_type or cname == "AnyErr":
                        self.exec_block(cbody, env, tmap)
                        handled = True
                        break
                if not handled:
                    raise
            return

    def _eval_vi(self, raw: str, env: dict[str, Any]) -> str:
        def repl(m: re.Match[str]) -> str:
            inner = m.group(1).strip()
            sub_toks = tokenize(inner)
            sub_expr = Parser(sub_toks).parse_expr()
            val = self.eval_expr(sub_expr, env)
            return format_value(val)

        return re.sub(r"\$\{([^}]+)\}", repl, raw)

    def _call_func(
        self,
        params: list[tuple[str, str | None]],
        body: list[Any],
        args: list[Any],
    ) -> Any:
        local = dict(self.globals)
        local_types = dict(self.global_types)
        for (pname, ptype), aval in zip(params, args):
            if ptype:
                local_types[pname] = ptype
            local[pname] = cast_value(aval, ptype) if ptype else aval
        try:
            self.exec_block(body, local, local_types)
        except ReturnSignal as ret:
            return ret.value
        return UNDEFINED

    @staticmethod
    def _ensure_comparable(op: str, l: Any, r: Any) -> None:
        if is_empty_value(l) or is_empty_value(r):
            raise CSLError(
                "TypeErr",
                f"Cannot apply '{op}' to {value_type_name(l)} and {value_type_name(r)}",
            )

    def eval_expr(self, expr: Any, env: dict[str, Any]) -> Any:
        kind = expr[0]
        if kind == "lit":
            return expr[1]
        if kind == "id":
            name = expr[1]
            if name in env:
                return env[name]
            if name in self.globals:
                return self.globals[name]
            raise CSLError("NameErr", f"Undefined variable '{name}'")
        if kind == "vi":
            return self._eval_vi(expr[1], env)
        if kind == "raw_math":
            return _expr_lib.eval_math_expr(expr[1], env)
        if kind == "raw_der":
            return _calc_lib.first_der(expr[1])
        if kind == "raw_integral":
            return _calc_lib.integral(expr[1])
        if kind == "raw_eq":
            return _calc_lib.eq(expr[1])
        if kind == "raw_qeq":
            return _calc_lib.qeq(expr[1])
        if kind == "raw_peq":
            return _calc_lib.peq(expr[1])
        if kind == "un":
            op, rhs = expr[1], self.eval_expr(expr[2], env)
            if op == "!":
                return not rhs
            if is_empty_value(rhs):
                raise CSLError("TypeErr", f"Cannot apply unary '{op}' to {value_type_name(rhs)}")
            if op == "-":
                return -rhs
            return +rhs
        if kind == "bin":
            op = expr[1]
            l = self.eval_expr(expr[2], env)
            if op == "&&":
                return bool(l) and bool(self.eval_expr(expr[3], env))
            if op == "||":
                return bool(l) or bool(self.eval_expr(expr[3], env))
            r = self.eval_expr(expr[3], env)
            if op == "==":
                return l == r
            if op == "!=":
                return l != r
            if op in ("<", ">", "<=", ">="):
                self._ensure_comparable(op, l, r)
                if op == "<":
                    return l < r
                if op == ">":
                    return l > r
                if op == "<=":
                    return l <= r
                return l >= r
            if is_empty_value(l) or is_empty_value(r):
                if op == "+" and (isinstance(l, str) or isinstance(r, str)):
                    return format_value(l) + format_value(r)
                raise CSLError(
                    "TypeErr",
                    f"Cannot apply '{op}' to {value_type_name(l)} and {value_type_name(r)}",
                )
            if op == "+":
                return l + r
            if op == "-":
                return l - r
            if op == "*":
                return l * r
            if op == "/":
                if r == 0:
                    raise CSLError("DivisionByZeroErr", "cannot divide by zero")
                return l / r
            if op == "%":
                if r == 0:
                    raise CSLError("DivisionByZeroErr", "cannot modulo by zero")
                return l % r
        if kind == "index":
            obj = self.eval_expr(expr[1], env)
            member = expr[2]
            key = self.eval_expr(expr[3], env)
            if member == "":
                return obj[key]
            return getattr(obj, member)[int(key)]
        if kind == "method":
            obj_expr, mname, arg_exprs = expr[1], expr[2], expr[3]
            if mname == "instantiate" and obj_expr[0] == "id":
                field_name = obj_expr[1]
                self_obj = self.eval_expr(arg_exprs[0], env)
                self_obj[field_name] = env.get(field_name, UNDEFINED)
                return UNDEFINED
            obj = self.eval_expr(obj_expr, env)
            if obj is NULL:
                raise CSLError("NullErr", f"Cannot call '.{mname}()' on NULL")
            if obj is UNDEFINED:
                raise CSLError("UndefinedErr", f"Cannot call '.{mname}()' on undefined")
            args = [self.eval_expr(a, env) for a in arg_exprs]
            if isinstance(obj, CSLInstance):
                methods = self.classes[obj.cls_name]
                if mname in methods:
                    params, body = methods[mname]
                    return self._call_func(params, body, [obj] + args)
                raise CSLError("AttrErr", f"Class '{obj.cls_name}' has no method '{mname}'")
            if mname == "to_hex" and isinstance(obj, (int, float)):
                return str(Hex(int(obj)))
            if mname == "to_bin" and isinstance(obj, (int, float)):
                return str(Bin(int(obj)))
            return getattr(obj, mname)(*args)
        if kind == "call":
            callee, arg_exprs = expr[1], expr[2]
            if callee == "inc":
                target = arg_exprs[0][1]
                step = self.eval_expr(arg_exprs[1], env) if len(arg_exprs) > 1 else 1
                env[target] = env[target] + step
                return env[target]
            if callee == "dec":
                target = arg_exprs[0][1]
                step = self.eval_expr(arg_exprs[1], env) if len(arg_exprs) > 1 else 1
                env[target] = env[target] - step
                return env[target]
            args = [self.eval_expr(a, env) for a in arg_exprs]
            if callee == "output":
                for a in args:
                    print(format_value(a), flush=True)
                return UNDEFINED
            if callee == "uinput":
                prompt = format_value(args[0]) if args else ""
                print(prompt, end="", flush=True)
                line = sys.stdin.readline()
                return line.rstrip("\r\n")
            if callee == "type":
                return value_type_name(args[0])
            if callee == "sizeof":
                return sizeof_value(args[0])
            if callee == "is_null":
                return args[0] is NULL
            if callee == "is_undefined":
                return args[0] is UNDEFINED
            if callee == "bigger":
                self._ensure_comparable("bigger", args[0], args[1])
                return args[0] > args[1]
            if callee == "smaller":
                self._ensure_comparable("smaller", args[0], args[1])
                return args[0] < args[1]
            if callee == "equals":
                return args[0] == args[1]
            if callee == "bigger_or_equals":
                self._ensure_comparable("bigger_or_equals", args[0], args[1])
                return args[0] >= args[1]
            if callee == "smaller_or_equals":
                self._ensure_comparable("smaller_or_equals", args[0], args[1])
                return args[0] <= args[1]
            if callee in self.funcs:
                params, body = self.funcs[callee]
                return self._call_func(params, body, args)
            if callee in self.classes:
                inst = CSLInstance(callee)
                methods = self.classes[callee]
                if "__init__" in methods:
                    params, body = methods["__init__"]
                    self._call_func(params, body, [inst] + args)
                return inst
            raise CSLError("NameErr", f"Unknown function or class '{callee}'")
        raise CSLError("RuntimeErr", f"Unknown expression node: {expr}")


def run_source(src: str, base_dir: Path | None = None) -> Interpreter:
    tokens = tokenize(src)
    ast = Parser(tokens).parse_program()
    interp = Interpreter(base_dir=base_dir)
    interp.run(ast)
    return interp
