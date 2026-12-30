"""
C slash (C/) Standard Library — gui (CustomTkinter + Rounded Tkinter Fallback)
Supports:
  @import "gui";
  @main Window(name: "My App", icon: NULL, bgcolor: "#141821", border_radius: 12) {
      @form(bgcolor: "#1e2433", border_radius: 14)
      Label(var(greeting), font:SegoeUI.bold, id:greet_lbl, color:"#22c55e", size:18, for:input_id, align:center, border_radius:8);
      Input(id:input_id, placeholder:"Type here...", border_radius:10);
      Button(value:"Say Hello", icon:NULL, onclick:say_hello(), bgcolor:"#22c55e", font:SegoeUI.bold, color:"#ffffff", hover:"#16a34a", transition:150ms, border_radius:12, align:right);
      @endform
  };
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_FONT_ALIASES = {
    "segoeui": "Segoe UI",
    "timesnewroman": "Times New Roman",
    "couriernew": "Courier New",
    "cascadiacode": "Cascadia Code",
    "cascadiamono": "Cascadia Mono",
    "jetbrainsmono": "JetBrains Mono",
    "comicms": "Comic Sans MS",
}


def normalize_font_family(name: str) -> str:
    return _FONT_ALIASES.get(name.strip().lower(), name.strip() or "Segoe UI")


def _parse_transition_ms(val: str) -> int:
    s = str(val).strip().lower()
    if s.endswith("ms"):
        try:
            return max(0, int(float(s[:-2])))
        except ValueError:
            return 0
    if s.endswith("s"):
        try:
            return max(0, int(float(s[:-1]) * 1000))
        except ValueError:
            return 0
    try:
        return max(0, int(float(s)))
    except ValueError:
        return 0


def _hex_to_rgb(hx: str) -> tuple[int, int, int] | None:
    s = hx.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        return None
    try:
        return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    except ValueError:
        return None


def _blend_hex(c1: str, c2: str, t: float) -> str:
    r1 = _hex_to_rgb(c1)
    r2 = _hex_to_rgb(c2)
    if r1 is None or r2 is None:
        return c2 if t >= 0.5 else c1
    r = round(r1[0] + (r2[0] - r1[0]) * t)
    g = round(r1[1] + (r2[1] - r1[1]) * t)
    b = round(r1[2] + (r2[2] - r1[2]) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


def _rounded_rect_points(x1: float, y1: float, x2: float, y2: float, r: float) -> list[float]:
    r = max(0.0, min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    return [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]


@dataclass
class GuiLabel:
    text: str
    font_family: str = "Segoe UI"
    font_style: str = "normal"
    widget_id: str = ""
    color: str = "#e6e9f0"
    bgcolor: str | None = None
    size: int = 12
    for_input: str = ""
    align: str = "left"
    border_radius: int = 0
    padding: int = 6


@dataclass
class GuiButton:
    text: str
    icon: Any = None
    onclick: Any = None
    bgcolor: str = "#2563eb"
    font_family: str = "Segoe UI"
    font_style: str = "normal"
    color: str = "#ffffff"
    hover: str = "#1d4ed8"
    transition: str = "150ms"
    border_radius: int = 6
    align: str = "center"
    size: int = 13
    width: int | None = None
    height: int = 38


@dataclass
class GuiInput:
    widget_id: str = ""
    placeholder: str = ""
    font_family: str = "Segoe UI"
    font_style: str = "normal"
    color: str = "#e6e9f0"
    bgcolor: str = "#0f172a"
    size: int = 13
    border_radius: int = 6
    width: int = 240
    height: int = 36
    align: str = "center"


@dataclass
class GuiTextBox:
    widget_id: str = ""
    text: str = ""
    font_family: str = "Segoe UI"
    font_style: str = "normal"
    color: str = "#e6e9f0"
    bgcolor: str = "#0f172a"
    size: int = 13
    border_radius: int = 6
    width: int = 320
    height: int = 120
    maxcol: int | None = None
    maxrow: int | None = None
    align: str = "center"


@dataclass
class GuiForm:
    labels: list[GuiLabel] = field(default_factory=list)
    buttons: list[GuiButton] = field(default_factory=list)
    inputs: list[GuiInput] = field(default_factory=list)
    textboxes: list[GuiTextBox] = field(default_factory=list)
    widgets: list[Any] = field(default_factory=list)
    bgcolor: str = "#1e2433"
    border_radius: int = 12

    def add_widget(self, widget: Any) -> None:
        self.widgets.append(widget)
        if isinstance(widget, GuiLabel):
            self.labels.append(widget)
        elif isinstance(widget, GuiButton):
            self.buttons.append(widget)
        elif isinstance(widget, GuiInput):
            self.inputs.append(widget)
        elif isinstance(widget, GuiTextBox):
            self.textboxes.append(widget)

    def iter_widgets(self) -> list[Any]:
        if self.widgets:
            return self.widgets
        return [*self.labels, *self.inputs, *self.textboxes, *self.buttons]


def _clamp_textbox_text(raw: str, maxcol: int | None, maxrow: int | None) -> str:
    lines = raw.split("\n")
    if maxrow is not None and maxrow > 0 and len(lines) > maxrow:
        lines = lines[:maxrow]
    if maxcol is not None and maxcol > 0:
        lines = [ln[:maxcol] for ln in lines]
    return "\n".join(lines)


def _attach_textbox_limits(tw: Any, maxcol: int | None, maxrow: int | None) -> None:
    if (maxcol is None or maxcol <= 0) and (maxrow is None or maxrow <= 0):
        return

    def _on_return(_event: Any = None) -> str | None:
        if maxrow is not None and maxrow > 0:
            raw = tw.get("1.0", "end-1c")
            if raw.count("\n") + 1 >= maxrow:
                return "break"
        return None

    def _enforce(_event: Any = None) -> None:
        raw = tw.get("1.0", "end-1c")
        clamped = _clamp_textbox_text(raw, maxcol, maxrow)
        if clamped != raw:
            cur = tw.index("insert")
            cur_r, cur_c = (int(p) for p in cur.split("."))
            tw.delete("1.0", "end-1c")
            tw.insert("1.0", clamped)
            new_lines = clamped.split("\n")
            nr = max(1, min(cur_r, len(new_lines)))
            nc = max(0, min(cur_c, len(new_lines[nr - 1])))
            tw.mark_set("insert", f"{nr}.{nc}")

    tw.bind("<Return>", _on_return, add="+")
    tw.bind("<KeyRelease>", _enforce, add="+")
    tw.bind("<<Paste>>", lambda _e: tw.after_idle(_enforce), add="+")


class GuiWindow:
    def __init__(
        self,
        title: str = "C/ Window",
        width: int = 520,
        height: int = 340,
        icon: Any = None,
        bgcolor: str = "#141821",
        border_radius: int = 12,
    ):
        self.title = title
        self.width = width
        self.height = height
        self.icon = icon
        self.bgcolor = bgcolor
        self.border_radius = max(0, int(border_radius))
        self.forms: list[GuiForm] = []
        self._input_vars: dict[str, Any] = {}

    def add_form(self, form: GuiForm) -> None:
        self.forms.append(form)

    def _apply_icon(self, root: Any, tk_mod: Any) -> None:
        if isinstance(self.icon, str) and self.icon.strip():
            icon_path = Path(self.icon)
            if icon_path.is_file():
                try:
                    if icon_path.suffix.lower() == ".ico":
                        root.iconbitmap(str(icon_path))
                    else:
                        img = tk_mod.PhotoImage(file=str(icon_path))
                        root.iconphoto(True, img)
                        root._csl_icon_img = img
                    return
                except Exception:
                    pass
        try:
            root.iconbitmap("")
        except Exception:
            pass
        try:
            icon_img = tk_mod.PhotoImage(width=32, height=32)
            icon_img.put("#22c55e", to=(0, 0, 32, 32))
            root.iconphoto(True, icon_img)
            root._csl_icon_img = icon_img
        except Exception:
            pass

    @staticmethod
    def _font_tuple(family: str, size: int, style: str) -> tuple[Any, ...]:
        parts = style.lower().replace(",", " ").split()
        norm = normalize_font_family(family)
        weight = "bold" if "bold" in parts else "normal"
        slant = "italic" if "italic" in parts else "roman"
        if slant == "italic":
            return (norm, int(size), weight, slant)
        return (norm, int(size), weight)

    def _attach_hover_transition(self, root: Any, widget: Any, base_bg: str, hover_bg: str, ms: int) -> None:
        if ms <= 0 or base_bg.lower() == hover_bg.lower():
            return
        state: dict[str, Any] = {"job": None, "t": 0.0}
        steps = max(1, min(12, ms // 16))
        interval = max(10, ms // steps)

        def animate(target: float) -> None:
            if state["job"] is not None:
                try:
                    root.after_cancel(state["job"])
                except Exception:
                    pass
                state["job"] = None
            cur = state["t"]
            delta = (1.0 / steps) if target > cur else (-1.0 / steps)
            nxt = min(1.0, max(0.0, cur + delta))
            state["t"] = nxt
            try:
                widget.configure(fg_color=_blend_hex(base_bg, hover_bg, nxt))
            except Exception:
                return
            if abs(target - nxt) > 1e-3:
                state["job"] = root.after(interval, lambda: animate(target))

        widget.bind("<Enter>", lambda _e: animate(1.0), add="+")
        widget.bind("<Leave>", lambda _e: animate(0.0), add="+")

    def build_ctk(self, ctk: Any, tk: Any) -> Any:
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        root = ctk.CTk()
        root.title(self.title)
        root.geometry(f"{self.width}x{self.height}")
        root.minsize(320, 220)
        try:
            root.configure(fg_color=self.bgcolor)
        except Exception:
            pass
        self._apply_icon(root, tk)

        if not self.forms:
            empty = ctk.CTkFrame(root, fg_color="#1e2433", corner_radius=self.border_radius)
            empty.pack(fill="both", expand=True, padx=16, pady=16)
            ctk.CTkLabel(
                empty,
                text=f"{self.title}",
                font=("Segoe UI", 16, "bold"),
                text_color="#e6e9f0",
            ).pack(pady=36)
            return root

        for form in self.forms:
            card_radius = max(0, int(form.border_radius))
            card = ctk.CTkFrame(root, fg_color=form.bgcolor, corner_radius=card_radius)
            card.pack(fill="both", expand=True, padx=16, pady=16)

            items = form.iter_widgets()
            if not items:
                ctk.CTkLabel(
                    card,
                    text=f"{self.title} (empty form)",
                    font=("Segoe UI", 15, "bold"),
                    text_color="#facc15",
                ).pack(pady=28)

            for item in items:
                if isinstance(item, GuiLabel):
                    anchor = {"left": "w", "center": "center", "right": "e"}.get(item.align.lower(), "w")
                    justify = item.align.lower() if item.align.lower() in ("left", "center", "right") else "left"
                    lbl_kwargs: dict[str, Any] = {
                        "text": item.text,
                        "font": self._font_tuple(item.font_family, item.size, item.font_style),
                        "text_color": item.color,
                        "anchor": anchor,
                        "justify": justify,
                        "corner_radius": max(0, int(item.border_radius)),
                    }
                    if item.bgcolor:
                        lbl_kwargs["fg_color"] = item.bgcolor
                    lbl = ctk.CTkLabel(card, **lbl_kwargs)
                    lbl.pack(fill="x", padx=18, pady=(12, 6), ipadx=item.padding if item.bgcolor else 0, ipady=4 if item.bgcolor else 0)
                elif isinstance(item, GuiInput):
                    anchor = {"left": "w", "center": "center", "right": "e"}.get(item.align.lower(), "center")
                    entry = ctk.CTkEntry(
                        card,
                        placeholder_text=item.placeholder,
                        font=self._font_tuple(item.font_family, item.size, item.font_style),
                        text_color=item.color,
                        fg_color=item.bgcolor,
                        corner_radius=max(0, int(item.border_radius)),
                        width=int(item.width),
                        height=int(item.height),
                    )
                    entry.pack(anchor=anchor, padx=18, pady=6)
                    if item.widget_id:
                        self._input_vars[item.widget_id] = entry
                elif isinstance(item, GuiTextBox):
                    anchor = {"left": "w", "center": "center", "right": "e"}.get(item.align.lower(), "center")
                    wrap_mode = "none" if (item.maxcol is not None and item.maxcol > 0) else "word"
                    tb = ctk.CTkTextbox(
                        card,
                        font=self._font_tuple(item.font_family, item.size, item.font_style),
                        text_color=item.color,
                        fg_color=item.bgcolor,
                        corner_radius=max(0, int(item.border_radius)),
                        width=int(item.width),
                        height=int(item.height),
                        wrap=wrap_mode,
                    )
                    if item.text:
                        tb.insert("1.0", _clamp_textbox_text(item.text, item.maxcol, item.maxrow))
                    _attach_textbox_limits(tb._textbox, item.maxcol, item.maxrow)
                    tb.pack(anchor=anchor, padx=18, pady=6)
                    if item.widget_id:
                        self._input_vars[item.widget_id] = tb
                elif isinstance(item, GuiButton):
                    anchor = {"left": "w", "center": "center", "right": "e"}.get(item.align.lower(), "center")
                    btn_radius = max(0, int(item.border_radius))

                    def _fire(cb=item.onclick, r=root) -> None:
                        if callable(cb):
                            cb(r)
                        elif cb == "close":
                            r.destroy()

                    trans_ms = _parse_transition_ms(item.transition)
                    btn_kwargs: dict[str, Any] = {
                        "text": item.text,
                        "font": self._font_tuple(item.font_family, item.size, item.font_style),
                        "fg_color": item.bgcolor,
                        "hover_color": item.hover,
                        "hover": trans_ms <= 0,
                        "text_color": item.color,
                        "corner_radius": btn_radius,
                        "height": int(item.height),
                        "command": _fire,
                    }
                    if item.width is not None:
                        btn_kwargs["width"] = int(item.width)
                    btn = ctk.CTkButton(card, **btn_kwargs)
                    btn.pack(anchor=anchor, padx=18, pady=7)
                    if trans_ms > 0:
                        self._attach_hover_transition(root, btn, item.bgcolor, item.hover, trans_ms)

        return root

    def build_tk(self, tk: Any) -> Any:
        from tkinter import font as tkfont

        root = tk.Tk()
        root.title(self.title)
        root.geometry(f"{self.width}x{self.height}")
        root.minsize(320, 220)
        root.configure(bg=self.bgcolor)
        self._apply_icon(root, tk)

        for form in self.forms:
            outer = tk.Canvas(root, bg=self.bgcolor, highlightthickness=0)
            outer.pack(fill="both", expand=True, padx=14, pady=14)
            frame = tk.Frame(outer, bg=form.bgcolor, padx=16, pady=14)
            win_id = outer.create_window(0, 0, window=frame, anchor="nw")

            def _resize_card(event: Any, cvs: Any = outer, wid: int = win_id, r: int = form.border_radius, bg: str = form.bgcolor) -> None:
                w, h = max(2, event.width), max(2, event.height)
                cvs.delete("card_bg")
                pts = _rounded_rect_points(1, 1, w - 1, h - 1, min(r, 24))
                cvs.create_polygon(pts, smooth=True, fill=bg, outline=bg, tags="card_bg")
                cvs.tag_lower("card_bg")
                pad = max(6, min(14, r // 2))
                cvs.coords(wid, pad, pad)
                cvs.itemconfigure(wid, width=max(10, w - 2 * pad), height=max(10, h - 2 * pad))

            outer.bind("<Configure>", _resize_card)

            for item in form.iter_widgets():
                if isinstance(item, GuiLabel):
                    weight = "bold" if "bold" in item.font_style.lower() else "normal"
                    slant = "italic" if "italic" in item.font_style.lower() else "roman"
                    fnt = tkfont.Font(family=normalize_font_family(item.font_family), size=int(item.size), weight=weight, slant=slant)
                    anc = {"left": "w", "center": "center", "right": "e"}.get(item.align.lower(), "w")
                    tk.Label(
                        frame,
                        text=item.text,
                        font=fnt,
                        fg=item.color,
                        bg=item.bgcolor or form.bgcolor,
                        anchor=anc,
                        padx=6,
                        pady=4,
                    ).pack(fill="x", pady=6)
                elif isinstance(item, GuiInput):
                    anc = {"left": "w", "center": "center", "right": "e"}.get(item.align.lower(), "center")
                    ent = tk.Entry(
                        frame,
                        fg=item.color,
                        bg=item.bgcolor,
                        insertbackground=item.color,
                        relief="flat",
                        font=(normalize_font_family(item.font_family), int(item.size)),
                    )
                    ent.pack(anchor=anc, pady=6, ipadx=8, ipady=6)
                    if item.widget_id:
                        self._input_vars[item.widget_id] = ent
                elif isinstance(item, GuiTextBox):
                    anc = {"left": "w", "center": "center", "right": "e"}.get(item.align.lower(), "center")
                    wrap_mode = "none" if (item.maxcol is not None and item.maxcol > 0) else "word"
                    holder = tk.Frame(frame, bg=item.bgcolor, width=int(item.width), height=int(item.height))
                    holder.pack_propagate(False)
                    tb = tk.Text(
                        holder,
                        fg=item.color,
                        bg=item.bgcolor,
                        insertbackground=item.color,
                        relief="flat",
                        wrap=wrap_mode,
                        font=(normalize_font_family(item.font_family), int(item.size)),
                    )
                    if item.text:
                        tb.insert("1.0", _clamp_textbox_text(item.text, item.maxcol, item.maxrow))
                    _attach_textbox_limits(tb, item.maxcol, item.maxrow)
                    tb.pack(fill="both", expand=True, padx=6, pady=6)
                    holder.pack(anchor=anc, pady=6)
                    if item.widget_id:
                        self._input_vars[item.widget_id] = tb
                elif isinstance(item, GuiButton):
                    anc = {"left": "w", "center": "center", "right": "e"}.get(item.align.lower(), "center")
                    weight = "bold" if "bold" in item.font_style.lower() else "normal"
                    fnt = tkfont.Font(family=normalize_font_family(item.font_family), size=int(item.size), weight=weight)
                    bw = int(item.width) if item.width is not None else max(120, fnt.measure(item.text) + 34)
                    bh = int(item.height)
                    rad = max(0, int(item.border_radius))
                    cvs = tk.Canvas(frame, width=bw, height=bh, bg=form.bgcolor, highlightthickness=0, cursor="hand2")
                    pts = _rounded_rect_points(1, 1, bw - 1, bh - 1, rad)
                    poly = cvs.create_polygon(pts, smooth=True, fill=item.bgcolor, outline=item.bgcolor)
                    cvs.create_text(bw / 2, bh / 2, text=item.text, fill=item.color, font=fnt)

                    def _fire(_e: Any = None, cb=item.onclick, r=root) -> None:
                        if callable(cb):
                            cb(r)
                        elif cb == "close":
                            r.destroy()

                    cvs.bind("<Button-1>", _fire)
                    cvs.bind("<Enter>", lambda _e, c=cvs, p=poly, hv=item.hover: c.itemconfigure(p, fill=hv, outline=hv))
                    cvs.bind("<Leave>", lambda _e, c=cvs, p=poly, bg=item.bgcolor: c.itemconfigure(p, fill=bg, outline=bg))
                    cvs.pack(anchor=anc, pady=6)

        return root

    def show(self) -> None:
        import tkinter as tk

        try:
            import customtkinter as ctk
        except ImportError:
            root = self.build_tk(tk)
            root.update_idletasks()
            root.deiconify()
            root.lift()
            root.mainloop()
            return

        root = self.build_ctk(ctk, tk)
        root.update_idletasks()
        root.deiconify()
        root.lift()
        root.mainloop()
