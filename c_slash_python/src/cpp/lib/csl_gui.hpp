#pragma once
// C slash (C/) Native C++17 Standard Library — gui
// Windows native Win32 GDI renderer with RoundRect border_radius support, hover colors,
// onclick callbacks, custom fonts, alignment, Input boxes, and green square default icon.

#include "csl_runtime.hpp"

#include <algorithm>
#include <cctype>
#include <functional>
#include <iostream>
#include <string>
#include <vector>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#ifdef RGB
#undef RGB
#endif
#endif

namespace csl::gui {

#ifdef _WIN32
inline COLORREF make_colorref(int r, int g, int b) {
    return static_cast<COLORREF>(
        (static_cast<DWORD>(static_cast<BYTE>(r))) |
        (static_cast<DWORD>(static_cast<BYTE>(g)) << 8) |
        (static_cast<DWORD>(static_cast<BYTE>(b)) << 16)
    );
}
#endif

struct GuiLabel {
    std::string text;
    std::string font_family = "Segoe UI";
    std::string font_style = "normal";
    std::string widget_id;
    std::string color = "#e6e9f0";
    std::string bgcolor;
    int size = 12;
    std::string for_input;
    std::string align = "left";
    int border_radius = 0;
    int padding = 6;
};

struct GuiButton {
    std::string text = "Button";
    std::string bgcolor = "#2563eb";
    std::string hover = "#1d4ed8";
    std::string color = "#ffffff";
    std::string font_family = "Segoe UI";
    std::string font_style = "normal";
    std::string align = "center";
    std::string transition = "150ms";
    int border_radius = 6;
    int size = 13;
    int width = 0; // 0 = auto
    int height = 38;
    bool close_on_click = false;
    std::function<void()> onclick;
};

struct GuiInput {
    std::string widget_id;
    std::string placeholder;
    std::string font_family = "Segoe UI";
    std::string font_style = "normal";
    std::string color = "#e6e9f0";
    std::string bgcolor = "#0f172a";
    std::string align = "center";
    int size = 13;
    int border_radius = 6;
    int width = 260;
    int height = 36;
};

struct GuiTextBox {
    std::string widget_id;
    std::string text;
    std::string font_family = "Segoe UI";
    std::string font_style = "normal";
    std::string color = "#e6e9f0";
    std::string bgcolor = "#0f172a";
    std::string align = "center";
    int size = 13;
    int border_radius = 6;
    int width = 320;
    int height = 120;
    int maxcol = 0; // 0 = unlimited
    int maxrow = 0; // 0 = unlimited
};

struct GuiWidget {
    enum Kind { LABEL, BUTTON, INPUT, TEXTBOX } kind = LABEL;
    GuiLabel label;
    GuiButton button;
    GuiInput input;
    GuiTextBox textbox;
};

struct GuiForm {
    std::vector<GuiWidget> widgets;
    std::string bgcolor = "#1e2433";
    int border_radius = 12;

    void add_label(const GuiLabel& l) {
        GuiWidget w; w.kind = GuiWidget::LABEL; w.label = l; widgets.push_back(std::move(w));
    }
    void add_button(const GuiButton& b) {
        GuiWidget w; w.kind = GuiWidget::BUTTON; w.button = b; widgets.push_back(std::move(w));
    }
    void add_input(const GuiInput& i) {
        GuiWidget w; w.kind = GuiWidget::INPUT; w.input = i; widgets.push_back(std::move(w));
    }
    void add_textbox(const GuiTextBox& t) {
        GuiWidget w; w.kind = GuiWidget::TEXTBOX; w.textbox = t; widgets.push_back(std::move(w));
    }
};

inline std::string normalize_font_family(const std::string& raw) {
    std::string low = raw;
    std::transform(low.begin(), low.end(), low.begin(), ::tolower);
    if (low == "segoeui") return "Segoe UI";
    if (low == "timesnewroman") return "Times New Roman";
    if (low == "couriernew") return "Courier New";
    if (low == "cascadiacode") return "Cascadia Code";
    if (low == "cascadiamono") return "Cascadia Mono";
    return raw.empty() ? "Segoe UI" : raw;
}

#ifdef _WIN32

inline std::wstring utf8_to_wide(const std::string& s) {
    if (s.empty()) return {};
    int n = MultiByteToWideChar(CP_UTF8, 0, s.c_str(), static_cast<int>(s.size()), nullptr, 0);
    std::wstring ws(n, L'\0');
    MultiByteToWideChar(CP_UTF8, 0, s.c_str(), static_cast<int>(s.size()), ws.data(), n);
    return ws;
}

inline COLORREF parse_hex_color(const std::string& hex, COLORREF fallback) {
    if (hex.empty()) return fallback;
    std::string s = hex[0] == '#' ? hex.substr(1) : hex;
    if (s.size() == 3) {
        s = {s[0], s[0], s[1], s[1], s[2], s[2]};
    }
    if (s.size() != 6) return fallback;
    try {
        int r = std::stoi(s.substr(0, 2), nullptr, 16);
        int g = std::stoi(s.substr(2, 2), nullptr, 16);
        int b = std::stoi(s.substr(4, 2), nullptr, 16);
        return make_colorref(r, g, b);
    } catch (...) {
        return fallback;
    }
}

struct HitButton {
    RECT rc{};
    const GuiButton* spec = nullptr;
    bool hovered = false;
};

struct TextBoxCtrl {
    HWND hwnd = nullptr;
    HFONT font = nullptr;
    HBRUSH bg_brush = nullptr;
    COLORREF fg_color = 0;
    COLORREF bg_color = 0;
    int id = 0;
    int maxcol = 0;
    int maxrow = 0;
    bool updating = false;
};

inline std::wstring clamp_textbox_wide(const std::wstring& raw, int maxcol, int maxrow) {
    if (maxcol <= 0 && maxrow <= 0) return raw;
    std::vector<std::wstring> lines;
    size_t start = 0;
    while (true) {
        size_t nl = raw.find(L"\r\n", start);
        if (nl == std::wstring::npos) {
            lines.push_back(raw.substr(start));
            break;
        }
        lines.push_back(raw.substr(start, nl - start));
        start = nl + 2;
    }
    if (maxrow > 0 && static_cast<int>(lines.size()) > maxrow) {
        lines.resize(static_cast<size_t>(maxrow));
    }
    if (maxcol > 0) {
        for (auto& ln : lines) {
            if (static_cast<int>(ln.size()) > maxcol) {
                ln.resize(static_cast<size_t>(maxcol));
            }
        }
    }
    std::wstring out;
    for (size_t i = 0; i < lines.size(); ++i) {
        if (i) out += L"\r\n";
        out += lines[i];
    }
    return out;
}

struct GuiWindow {
    std::string title = "C/ Window";
    int width = 520;
    int height = 340;
    std::string icon;
    std::string bgcolor = "#141821";
    int border_radius = 12;
    std::vector<GuiForm> forms;
    std::vector<HitButton> hit_buttons;
    std::vector<HWND> input_hwnds;
    std::vector<TextBoxCtrl> textbox_ctrls;
    bool ctrls_created = false;

    void add_form(const GuiForm& f) { forms.push_back(f); }

    static void fill_round_rect(HDC hdc, const RECT& rc, int radius, COLORREF fill) {
        int w = rc.right - rc.left;
        int h = rc.bottom - rc.top;
        int d = std::max(0, std::min({radius * 2, w, h}));
        HBRUSH br = CreateSolidBrush(fill);
        HPEN pen = CreatePen(PS_SOLID, 1, fill);
        HGDIOBJ old_b = SelectObject(hdc, br);
        HGDIOBJ old_p = SelectObject(hdc, pen);
        if (d <= 0) {
            Rectangle(hdc, rc.left, rc.top, rc.right, rc.bottom);
        } else {
            RoundRect(hdc, rc.left, rc.top, rc.right, rc.bottom, d, d);
        }
        SelectObject(hdc, old_b);
        SelectObject(hdc, old_p);
        DeleteObject(br);
        DeleteObject(pen);
    }

    static HFONT make_font(HDC hdc, const std::string& family, int pt_size, const std::string& style) {
        std::string low = style;
        std::transform(low.begin(), low.end(), low.begin(), ::tolower);
        int weight = (low.find("bold") != std::string::npos) ? FW_BOLD : FW_NORMAL;
        DWORD italic = (low.find("italic") != std::string::npos) ? TRUE : FALSE;
        int px = -MulDiv(pt_size, GetDeviceCaps(hdc, LOGPIXELSY), 72);
        std::wstring wf = utf8_to_wide(normalize_font_family(family));
        return CreateFontW(px, 0, 0, 0, weight, italic, FALSE, FALSE,
                           DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                           CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_SWISS, wf.c_str());
    }

    void paint(HWND hwnd) {
        PAINTSTRUCT ps;
        HDC hdc_win = BeginPaint(hwnd, &ps);
        RECT client{};
        GetClientRect(hwnd, &client);
        int cw = std::max(1L, client.right - client.left);
        int ch = std::max(1L, client.bottom - client.top);

        HDC hdc = CreateCompatibleDC(hdc_win);
        HBITMAP bmp = CreateCompatibleBitmap(hdc_win, cw, ch);
        HGDIOBJ old_bmp = SelectObject(hdc, bmp);

        COLORREF win_bg = parse_hex_color(bgcolor, make_colorref(20, 24, 33));
        HBRUSH bg_br = CreateSolidBrush(win_bg);
        FillRect(hdc, &client, bg_br);
        DeleteObject(bg_br);
        SetBkMode(hdc, TRANSPARENT);

        hit_buttons.clear();
        size_t tb_idx = 0;
        int pad = 16;
        int y_card = pad;
        int n_forms = std::max(1, static_cast<int>(forms.size()));
        int card_h_each = (ch - pad * (n_forms + 1)) / n_forms;

        for (const auto& form : forms) {
            RECT card{pad, y_card, cw - pad, y_card + card_h_each};
            COLORREF card_bg = parse_hex_color(form.bgcolor, make_colorref(30, 36, 51));
            fill_round_rect(hdc, card, form.border_radius, card_bg);

            int cur_y = card.top + 16;
            int inner_l = card.left + 18;
            int inner_r = card.right - 18;
            int inner_w = std::max(40, inner_r - inner_l);

            for (const auto& w : form.widgets) {
                if (w.kind == GuiWidget::LABEL) {
                    const auto& lbl = w.label;
                    HFONT fnt = make_font(hdc, lbl.font_family, lbl.size, lbl.font_style);
                    HGDIOBJ old_f = SelectObject(hdc, fnt);
                    std::wstring wt = utf8_to_wide(lbl.text);
                    RECT calc{inner_l, cur_y, inner_r, cur_y + 200};
                    DrawTextW(hdc, wt.c_str(), -1, &calc, DT_CALCRECT | DT_WORDBREAK);
                    int lh = std::max(24L, calc.bottom - calc.top) + (lbl.bgcolor.empty() ? 4 : lbl.padding * 2);
                    RECT box{inner_l, cur_y, inner_r, cur_y + lh};
                    if (!lbl.bgcolor.empty()) {
                        fill_round_rect(hdc, box, lbl.border_radius, parse_hex_color(lbl.bgcolor, card_bg));
                    }
                    UINT fmt = DT_VCENTER | DT_SINGLELINE;
                    std::string al = lbl.align;
                    std::transform(al.begin(), al.end(), al.begin(), ::tolower);
                    if (al == "center") fmt |= DT_CENTER;
                    else if (al == "right") fmt |= DT_RIGHT;
                    else fmt |= DT_LEFT;
                    SetTextColor(hdc, parse_hex_color(lbl.color, make_colorref(230, 233, 240)));
                    RECT txt_rc = box;
                    if (!lbl.bgcolor.empty()) { txt_rc.left += lbl.padding; txt_rc.right -= lbl.padding; }
                    DrawTextW(hdc, wt.c_str(), -1, &txt_rc, fmt);
                    SelectObject(hdc, old_f);
                    DeleteObject(fnt);
                    cur_y += lh + 10;
                } else if (w.kind == GuiWidget::INPUT) {
                    const auto& inp = w.input;
                    int iw = std::min(inp.width, inner_w);
                    int ih = std::max(28, inp.height);
                    std::string al = inp.align;
                    std::transform(al.begin(), al.end(), al.begin(), ::tolower);
                    int ix = inner_l;
                    if (al == "center") ix = inner_l + (inner_w - iw) / 2;
                    else if (al == "right") ix = inner_r - iw;
                    RECT irc{ix, cur_y, ix + iw, cur_y + ih};
                    fill_round_rect(hdc, irc, inp.border_radius, parse_hex_color(inp.bgcolor, make_colorref(15, 23, 42)));
                    cur_y += ih + 10;
                } else if (w.kind == GuiWidget::TEXTBOX) {
                    const auto& tb = w.textbox;
                    int tw = std::min(tb.width, inner_w);
                    int th = std::max(40, tb.height);
                    std::string al = tb.align;
                    std::transform(al.begin(), al.end(), al.begin(), ::tolower);
                    int tx = inner_l;
                    if (al == "center") tx = inner_l + (inner_w - tw) / 2;
                    else if (al == "right") tx = inner_r - tw;
                    RECT trc{tx, cur_y, tx + tw, cur_y + th};
                    COLORREF tb_bg = parse_hex_color(tb.bgcolor, make_colorref(15, 23, 42));
                    fill_round_rect(hdc, trc, tb.border_radius, tb_bg);
                    int pad_in = std::max(4, std::min(10, tb.border_radius / 2 + 2));
                    if (!ctrls_created) {
                        int ctrl_id = 2000 + static_cast<int>(textbox_ctrls.size());
                        DWORD style = WS_CHILD | WS_VISIBLE | ES_MULTILINE | ES_AUTOVSCROLL | ES_WANTRETURN | WS_VSCROLL;
                        if (tb.maxcol > 0) style |= ES_AUTOHSCROLL;
                        std::wstring init_txt = clamp_textbox_wide(utf8_to_wide(tb.text), tb.maxcol, tb.maxrow);
                        HWND ed = CreateWindowExW(
                            0, L"EDIT",
                            init_txt.c_str(),
                            style,
                            tx + pad_in, cur_y + pad_in,
                            std::max(20, tw - pad_in * 2),
                            std::max(20, th - pad_in * 2),
                            hwnd, reinterpret_cast<HMENU>(static_cast<INT_PTR>(ctrl_id)),
                            GetModuleHandleW(nullptr), nullptr
                        );
                        HFONT fnt = make_font(hdc, tb.font_family, tb.size, tb.font_style);
                        SendMessageW(ed, WM_SETFONT, reinterpret_cast<WPARAM>(fnt), TRUE);
                        TextBoxCtrl ctrl;
                        ctrl.hwnd = ed;
                        ctrl.font = fnt;
                        ctrl.bg_color = tb_bg;
                        ctrl.fg_color = parse_hex_color(tb.color, make_colorref(230, 233, 240));
                        ctrl.bg_brush = CreateSolidBrush(tb_bg);
                        ctrl.id = ctrl_id;
                        ctrl.maxcol = tb.maxcol;
                        ctrl.maxrow = tb.maxrow;
                        textbox_ctrls.push_back(ctrl);
                    } else if (tb_idx < textbox_ctrls.size() && textbox_ctrls[tb_idx].hwnd) {
                        MoveWindow(textbox_ctrls[tb_idx].hwnd, tx + pad_in, cur_y + pad_in, std::max(20, tw - pad_in * 2), std::max(20, th - pad_in * 2), TRUE);
                    }
                    ++tb_idx;
                    cur_y += th + 10;
                } else if (w.kind == GuiWidget::BUTTON) {
                    const auto& btn = w.button;
                    HFONT fnt = make_font(hdc, btn.font_family, btn.size, btn.font_style);
                    HGDIOBJ old_f = SelectObject(hdc, fnt);
                    std::wstring wt = utf8_to_wide(btn.text);
                    SIZE sz{};
                    GetTextExtentPoint32W(hdc, wt.c_str(), static_cast<int>(wt.size()), &sz);
                    int bw = btn.width > 0 ? btn.width : std::max(120, static_cast<int>(sz.cx) + 38);
                    bw = std::min(bw, inner_w);
                    int bh = std::max(28, btn.height);
                    std::string al = btn.align;
                    std::transform(al.begin(), al.end(), al.begin(), ::tolower);
                    int bx = inner_l;
                    if (al == "center") bx = inner_l + (inner_w - bw) / 2;
                    else if (al == "right") bx = inner_r - bw;
                    RECT brc{bx, cur_y, bx + bw, cur_y + bh};

                    bool is_hov = false;
                    POINT pt{};
                    GetCursorPos(&pt);
                    ScreenToClient(hwnd, &pt);
                    if (PtInRect(&brc, pt)) is_hov = true;

                    COLORREF bfill = is_hov
                        ? parse_hex_color(btn.hover, make_colorref(29, 78, 216))
                        : parse_hex_color(btn.bgcolor, make_colorref(37, 99, 235));
                    fill_round_rect(hdc, brc, btn.border_radius, bfill);
                    SetTextColor(hdc, parse_hex_color(btn.color, make_colorref(255, 255, 255)));
                    DrawTextW(hdc, wt.c_str(), -1, &brc, DT_CENTER | DT_VCENTER | DT_SINGLELINE);

                    hit_buttons.push_back({brc, &btn, is_hov});
                    SelectObject(hdc, old_f);
                    DeleteObject(fnt);
                    cur_y += bh + 12;
                }
            }
            y_card += card_h_each + pad;
        }

        ctrls_created = true;
        BitBlt(hdc_win, 0, 0, cw, ch, hdc, 0, 0, SRCCOPY);
        SelectObject(hdc, old_bmp);
        DeleteObject(bmp);
        DeleteDC(hdc);
        EndPaint(hwnd, &ps);
    }

    static HICON make_green_icon() {
        HDC screen = GetDC(nullptr);
        HDC mem = CreateCompatibleDC(screen);
        HBITMAP color_bmp = CreateCompatibleBitmap(screen, 32, 32);
        HBITMAP mask_bmp = CreateBitmap(32, 32, 1, 1, nullptr);
        HGDIOBJ old = SelectObject(mem, color_bmp);
        RECT rc{0, 0, 32, 32};
        HBRUSH br = CreateSolidBrush(make_colorref(34, 197, 94));
        FillRect(mem, &rc, br);
        DeleteObject(br);
        SelectObject(mem, old);
        DeleteDC(mem);
        ReleaseDC(nullptr, screen);
        ICONINFO ii{};
        ii.fIcon = TRUE;
        ii.hbmMask = mask_bmp;
        ii.hbmColor = color_bmp;
        HICON ic = CreateIconIndirect(&ii);
        DeleteObject(color_bmp);
        DeleteObject(mask_bmp);
        return ic;
    }

    static LRESULT CALLBACK wnd_proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
        auto* self = reinterpret_cast<GuiWindow*>(GetWindowLongPtrW(hwnd, GWLP_USERDATA));
        if (msg == WM_NCCREATE) {
            auto* cs = reinterpret_cast<CREATESTRUCTW*>(lp);
            self = reinterpret_cast<GuiWindow*>(cs->lpCreateParams);
            SetWindowLongPtrW(hwnd, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(self));
            return DefWindowProcW(hwnd, msg, wp, lp);
        }
        if (!self) return DefWindowProcW(hwnd, msg, wp, lp);
        switch (msg) {
            case WM_PAINT:
                self->paint(hwnd);
                return 0;
            case WM_MOUSEMOVE: {
                POINT pt{static_cast<short>(LOWORD(lp)), static_cast<short>(HIWORD(lp))};
                bool any_hov = false;
                bool changed = false;
                for (auto& hb : self->hit_buttons) {
                    bool h = PtInRect(&hb.rc, pt) != 0;
                    if (h != hb.hovered) { hb.hovered = h; changed = true; }
                    if (h) any_hov = true;
                }
                SetCursor(LoadCursor(nullptr, any_hov ? IDC_HAND : IDC_ARROW));
                if (changed) InvalidateRect(hwnd, nullptr, FALSE);
                return 0;
            }
            case WM_LBUTTONDOWN: {
                POINT pt{static_cast<short>(LOWORD(lp)), static_cast<short>(HIWORD(lp))};
                for (const auto& hb : self->hit_buttons) {
                    if (PtInRect(&hb.rc, pt) && hb.spec) {
                        if (hb.spec->close_on_click) {
                            DestroyWindow(hwnd);
                            return 0;
                        }
                        if (hb.spec->onclick) {
                            try {
                                hb.spec->onclick();
                            } catch (const CSLError& err) {
                                std::cerr << "csl: " << err.err_type << ": " << err.what() << std::endl;
                            }
                        }
                        return 0;
                    }
                }
                return 0;
            }
            case WM_COMMAND: {
                int ctrl_id = LOWORD(wp);
                int code = HIWORD(wp);
                if (code == EN_CHANGE) {
                    for (auto& tc : self->textbox_ctrls) {
                        if (tc.id == ctrl_id && !tc.updating && (tc.maxcol > 0 || tc.maxrow > 0)) {
                            int len = GetWindowTextLengthW(tc.hwnd);
                            std::wstring raw(static_cast<size_t>(len), L'\0');
                            GetWindowTextW(tc.hwnd, raw.data(), len + 1);
                            std::wstring clamped = clamp_textbox_wide(raw, tc.maxcol, tc.maxrow);
                            if (clamped != raw) {
                                DWORD sel_s = 0, sel_e = 0;
                                SendMessageW(tc.hwnd, EM_GETSEL, reinterpret_cast<WPARAM>(&sel_s), reinterpret_cast<LPARAM>(&sel_e));
                                tc.updating = true;
                                SetWindowTextW(tc.hwnd, clamped.c_str());
                                DWORD npos = std::min<DWORD>(sel_s, static_cast<DWORD>(clamped.size()));
                                SendMessageW(tc.hwnd, EM_SETSEL, npos, npos);
                                tc.updating = false;
                            }
                            break;
                        }
                    }
                }
                return 0;
            }
            case WM_CTLCOLOREDIT: {
                HDC ehdc = reinterpret_cast<HDC>(wp);
                HWND ehwnd = reinterpret_cast<HWND>(lp);
                for (const auto& tc : self->textbox_ctrls) {
                    if (tc.hwnd == ehwnd) {
                        SetTextColor(ehdc, tc.fg_color);
                        SetBkColor(ehdc, tc.bg_color);
                        return reinterpret_cast<LRESULT>(tc.bg_brush);
                    }
                }
                break;
            }
            case WM_ERASEBKGND:
                return 1;
            case WM_DESTROY:
                for (auto& tc : self->textbox_ctrls) {
                    if (tc.font) DeleteObject(tc.font);
                    if (tc.bg_brush) DeleteObject(tc.bg_brush);
                }
                self->textbox_ctrls.clear();
                PostQuitMessage(0);
                return 0;
        }
        return DefWindowProcW(hwnd, msg, wp, lp);
    }

    void show() {
        const wchar_t* cls_name = L"CSlashNativeWindow";
        WNDCLASSW wc{};
        wc.lpfnWndProc = wnd_proc;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.lpszClassName = cls_name;
        wc.hCursor = LoadCursor(nullptr, IDC_ARROW);
        wc.hIcon = make_green_icon();
        RegisterClassW(&wc);

        std::wstring wt = utf8_to_wide(title);
        HWND hwnd = CreateWindowExW(
            0, cls_name, wt.c_str(),
            WS_OVERLAPPEDWINDOW,
            CW_USEDEFAULT, CW_USEDEFAULT, width, height,
            nullptr, nullptr, wc.hInstance, this
        );
        if (!hwnd) {
            std::cerr << "csl: gui: failed to create Win32 window" << std::endl;
            return;
        }
        if (wc.hIcon) {
            SendMessageW(hwnd, WM_SETICON, ICON_SMALL, reinterpret_cast<LPARAM>(wc.hIcon));
            SendMessageW(hwnd, WM_SETICON, ICON_BIG, reinterpret_cast<LPARAM>(wc.hIcon));
        }
        ShowWindow(hwnd, SW_SHOW);
        UpdateWindow(hwnd);

        MSG msg{};
        while (GetMessageW(&msg, nullptr, 0, 0) > 0) {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
    }
};

#else

struct GuiWindow {
    std::string title = "C/ Window";
    int width = 520;
    int height = 340;
    std::string icon;
    std::string bgcolor = "#141821";
    int border_radius = 12;
    std::vector<GuiForm> forms;
    void add_form(const GuiForm& f) { forms.push_back(f); }
    void show() {
        std::cout << "[GUI] " << title << " (" << width << "x" << height << ", border_radius=" << border_radius << ")" << std::endl;
    }
};

#endif

} // namespace csl::gui
