"""
The brightness slider panel that opens when you left-click the tray icon.

Styled like the Windows 11 quick-settings flyout (follows light/dark mode and
your accent colour). Everything is drawn by us onto an off-screen bitmap and
copied to the window in one go, so the panel itself never flickers either.

    drag / click the slider  : set brightness (applied live while dragging)
    mouse wheel              : +/- 5%
    arrow keys               : +/- 1%     Page Up / Page Down : +/- 10%
    Warm tint button         : tint on/off
    Strength button          : Low -> Medium -> High
    Schedule button          : opens the Schedule panel (schedulepanel.py)
    Esc or click elsewhere   : close
"""
import ctypes
import time
import winreg
from ctypes import wintypes

from win32 import *  # noqa: F401,F403 - Win32 bindings (see win32.py)

# Layout in device-independent pixels (scaled by the monitor's DPI)
WIDTH, HEIGHT, PAD = 520, 120, 16
ICON_FONT = "Segoe Fluent Icons"
TEXT_FONT = "Segoe UI"
GLYPH_SUN, GLYPH_MOON, GLYPH_WARM, GLYPH_CLOCK = "\uE706", "\uE708", "\uE790", "\uE823"  # Segoe Fluent Icons


def _rgb(r, g, b):
    return (r, g, b)


THEMES = {
    "dark": dict(bg=_rgb(44, 44, 44), border=_rgb(70, 70, 70), text=_rgb(255, 255, 255),
                 subtext=_rgb(200, 200, 200), rail=_rgb(138, 138, 138), thumb=_rgb(69, 69, 69),
                 thumb_border=_rgb(88, 88, 88), tile=_rgb(58, 58, 58), tile_hover=_rgb(66, 66, 66),
                 tile_border=_rgb(76, 76, 76), on_accent=_rgb(0, 0, 0), accent=_rgb(76, 194, 255)),
    "light": dict(bg=_rgb(243, 243, 243), border=_rgb(214, 214, 214), text=_rgb(0, 0, 0),
                  subtext=_rgb(80, 80, 80), rail=_rgb(134, 134, 134), thumb=_rgb(255, 255, 255),
                  thumb_border=_rgb(214, 214, 214), tile=_rgb(251, 251, 251), tile_hover=_rgb(245, 245, 245),
                  tile_border=_rgb(225, 225, 225), on_accent=_rgb(255, 255, 255), accent=_rgb(0, 95, 184)),
}


def _read_theme():
    """Pick light/dark like the taskbar does, and use the Windows accent colour."""
    light = False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            light = winreg.QueryValueEx(k, "SystemUsesLightTheme")[0] == 1
    except OSError:
        pass
    theme = dict(THEMES["light" if light else "dark"])
    try:  # AccentPalette = 8 RGBA colours, light shades first; Windows uses a light shade in dark mode
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent") as k:
            pal = winreg.QueryValueEx(k, "AccentPalette")[0]
        i = 4 if light else 1
        theme["accent"] = (pal[i * 4], pal[i * 4 + 1], pal[i * 4 + 2])
    except (OSError, IndexError, TypeError):
        pass
    return theme


def _argb(c, a=255):
    return (a << 24) | (c[0] << 16) | (c[1] << 8) | c[2]


def _colorref(c):
    return c[0] | (c[1] << 8) | (c[2] << 16)


def _xy(lparam):
    """Signed mouse coordinates from lParam."""
    return ctypes.c_short(lparam & 0xFFFF).value, ctypes.c_short((lparam >> 16) & 0xFFFF).value


class _Painter:
    """Small helper around GDI+ for anti-aliased shapes."""

    def __init__(self, hdc):
        self.g = ctypes.c_void_p()
        gdiplus.GdipCreateFromHDC(hdc, ctypes.byref(self.g))
        gdiplus.GdipSetSmoothingMode(self.g, 4)     # anti-alias
        gdiplus.GdipSetPixelOffsetMode(self.g, 4)   # high quality (half-pixel accurate)

    def close(self):
        gdiplus.GdipDeleteGraphics(self.g)

    def _brush(self, color):
        b = ctypes.c_void_p()
        gdiplus.GdipCreateSolidFill(_argb(color), ctypes.byref(b))
        return b

    def rect(self, x, y, w, h, color):
        b = self._brush(color)
        gdiplus.GdipFillRectangle(self.g, b, x, y, w, h)
        gdiplus.GdipDeleteBrush(b)

    def circle(self, cx, cy, r, fill, border=None, width=1.0):
        b = self._brush(fill)
        gdiplus.GdipFillEllipse(self.g, b, cx - r, cy - r, 2 * r, 2 * r)
        gdiplus.GdipDeleteBrush(b)
        if border:
            p = ctypes.c_void_p()
            gdiplus.GdipCreatePen1(_argb(border), width, 2, ctypes.byref(p))
            gdiplus.GdipDrawEllipse(self.g, p, cx - r, cy - r, 2 * r, 2 * r)
            gdiplus.GdipDeletePen(p)

    def round_rect(self, x, y, w, h, r, fill, border=None, width=1.0):
        path = ctypes.c_void_p()
        gdiplus.GdipCreatePath(0, ctypes.byref(path))
        d = 2 * r
        gdiplus.GdipAddPathArc(path, x, y, d, d, 180, 90)
        gdiplus.GdipAddPathArc(path, x + w - d, y, d, d, 270, 90)
        gdiplus.GdipAddPathArc(path, x + w - d, y + h - d, d, d, 0, 90)
        gdiplus.GdipAddPathArc(path, x, y + h - d, d, d, 90, 90)
        gdiplus.GdipClosePathFigure(path)
        b = self._brush(fill)
        gdiplus.GdipFillPath(self.g, b, path)
        gdiplus.GdipDeleteBrush(b)
        if border:
            p = ctypes.c_void_p()
            gdiplus.GdipCreatePen1(_argb(border), width, 2, ctypes.byref(p))
            gdiplus.GdipDrawPath(self.g, p, path)
            gdiplus.GdipDeletePen(p)
        gdiplus.GdipDeletePath(path)


class Panel:
    """
    A borderless Windows 11-style panel near the tray: rounded corners, light/dark theme,
    accent colour, per-monitor DPI, double-buffered drawing. Closes on Esc or a click elsewhere.
    Subclasses set CLASS_NAME and implement size() -> (w, h) in DIPs, _draw(hdc, w, h) and _input().
    """
    CLASS_NAME = "GammaDimPanel"
    _gdiplus_started = False

    def __init__(self, app):
        self.app = app
        self.visible = False
        self.hidden_at = 0.0
        self.hover = None
        self.tracking_leave = False
        self.scale = 1.0
        self.fonts = {}
        self.anchor = None         # screen point the panel sits above (the tray icon / cursor)
        self.theme = _read_theme()

        if not Panel._gdiplus_started:
            token, startup = ctypes.c_size_t(), GdiplusStartupInput(GdiplusVersion=1)
            gdiplus.GdiplusStartup(ctypes.byref(token), ctypes.byref(startup), None)
            Panel._gdiplus_started = True

        self._wndproc = WNDPROC(self._on_message)
        hinst = kernel32.GetModuleHandleW(None)
        self.cursor_arrow = user32.LoadCursorW(None, ctypes.c_void_p(IDC_ARROW))
        self.cursor_hand = user32.LoadCursorW(None, ctypes.c_void_p(IDC_HAND))
        wc = WNDCLASSW(lpfnWndProc=self._wndproc, hInstance=hinst, hCursor=self.cursor_arrow,
                       lpszClassName=self.CLASS_NAME)
        user32.RegisterClassW(ctypes.byref(wc))
        self.hwnd = user32.CreateWindowExW(WS_EX_TOOLWINDOW | WS_EX_TOPMOST, wc.lpszClassName, "GammaDim",
                                           WS_POPUP, 0, 0, 10, 10, None, None, hinst, None)
        pref = ctypes.c_int(DWMWCP_ROUND)  # Windows 11 rounded corners + shadow
        dwmapi.DwmSetWindowAttribute(self.hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(pref), 4)

    # ------------------------------------------------------------ show/hide
    def toggle(self):
        if self.visible:
            self.hide()
        elif time.monotonic() - self.hidden_at > 0.3:  # the click that closed it shouldn't reopen it
            self.show()

    def show(self, anchor=None):
        if anchor is None:
            anchor = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(anchor))
        self.anchor = wintypes.POINT(anchor.x, anchor.y)
        mon = user32.MonitorFromPoint(self.anchor, MONITOR_DEFAULTTONEAREST)
        dpi_x, dpi_y = wintypes.UINT(96), wintypes.UINT(96)
        shcore.GetDpiForMonitor(mon, 0, ctypes.byref(dpi_x), ctypes.byref(dpi_y))
        self._set_scale(dpi_x.value / 96)
        self.theme = _read_theme()
        self.visible = True
        self.place()
        user32.SetForegroundWindow(self.hwnd)
        self.refresh()

    def place(self):
        """Size and position: just above the taskbar near the anchor, fully inside the screen."""
        mon = user32.MonitorFromPoint(self.anchor, MONITOR_DEFAULTTONEAREST)
        info = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
        user32.GetMonitorInfoW(mon, ctypes.byref(info))
        s, work, pt = self.scale, info.rcWork, self.anchor
        dw, dh = self.size()
        w, h, m = round(dw * s), round(dh * s), round(12 * s)
        x = max(work.left + m, min(pt.x - w // 2, work.right - w - m))
        y = max(work.top + m, min(pt.y - h - m, work.bottom - h - m))
        user32.SetWindowPos(self.hwnd, HWND_TOPMOST, x, y, w, h, SWP_SHOWWINDOW if self.visible else 0)

    def hide(self):
        user32.ShowWindow(self.hwnd, SW_HIDE)
        self.visible = False
        self.hover = None
        self.hidden_at = time.monotonic()

    def refresh(self):
        """Redraw (called by the app when level/tint/schedule change elsewhere)."""
        if self.visible:
            user32.InvalidateRect(self.hwnd, None, False)

    def size(self):
        return WIDTH, HEIGHT

    def _set_scale(self, scale):
        if scale != self.scale or not self.fonts:
            for f in self.fonts.values():
                gdi32.DeleteObject(f)
            self.scale = scale

            def font(face, size, weight=400):
                return gdi32.CreateFontW(-round(size * scale), 0, 0, 0, weight, 0, 0, 0, 1, 0, 0,
                                         CLEARTYPE_QUALITY, 0, face)
            self.fonts = {"icon": font(ICON_FONT, 16), "icon_small": font(ICON_FONT, 14),
                          "text": font(TEXT_FONT, 14), "value": font(TEXT_FONT, 14, 600),
                          "title": font(TEXT_FONT, 16, 600), "small": font(TEXT_FONT, 12)}

    # ------------------------------------------------------------ painting
    def _paint(self):
        ps = PAINTSTRUCT()
        hdc = user32.BeginPaint(self.hwnd, ctypes.byref(ps))
        rc = wintypes.RECT()
        user32.GetClientRect(self.hwnd, ctypes.byref(rc))
        w, h = rc.right, rc.bottom
        mem = gdi32.CreateCompatibleDC(hdc)
        bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        old = gdi32.SelectObject(mem, bmp)
        try:
            self._draw(mem, w, h)
            gdi32.BitBlt(hdc, 0, 0, w, h, mem, 0, 0, SRCCOPY)  # one copy = no flicker
        finally:
            gdi32.SelectObject(mem, old)
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem)
            user32.EndPaint(self.hwnd, ctypes.byref(ps))

    def _text(self, hdc, rect, string, font, color, flags=0, single_line=True):
        gdi32.SetBkMode(hdc, TRANSPARENT)
        gdi32.SelectObject(hdc, self.fonts[font])
        gdi32.SetTextColor(hdc, _colorref(color))
        r = wintypes.RECT(*[round(v) for v in rect])
        flags |= DT_NOPREFIX | ((DT_VCENTER | DT_SINGLELINE) if single_line else DT_WORDBREAK)
        user32.DrawTextW(hdc, string, -1, ctypes.byref(r), flags)

    def _draw(self, hdc, w, h):
        raise NotImplementedError

    # ------------------------------------------------------------ input
    def _track_leave(self):
        if not self.tracking_leave:  # ask for WM_MOUSELEAVE so hover clears when the mouse leaves
            tme = TRACKMOUSEEVENT(cbSize=ctypes.sizeof(TRACKMOUSEEVENT), dwFlags=TME_LEAVE, hwndTrack=self.hwnd)
            self.tracking_leave = bool(user32.TrackMouseEvent(ctypes.byref(tme)))

    def _input(self, msg, wparam, lparam):
        """Handle mouse/keyboard; return True if handled."""
        return False

    def _on_message(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_PAINT:
                self._paint()
                return 0
            if msg == WM_ERASEBKGND:
                return 1  # we paint the whole window ourselves
            if msg == WM_ACTIVATE and (wparam & 0xFFFF) == 0:
                self.hide()  # clicked somewhere else
                return 0
            if msg == WM_MOUSELEAVE:
                self.tracking_leave = False
                if self.hover:
                    self.hover = None
                    self.refresh()
                return 0
            if msg == WM_KEYDOWN and wparam == VK_ESCAPE:
                self.hide()
                return 0
            if self._input(msg, wparam, lparam):
                return 0
        except Exception:
            import traceback
            self.app.log_error(f"{self.CLASS_NAME} error:\n" + traceback.format_exc())
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


class SliderPopup(Panel):
    """
    `app` must provide: level (int), min_level (int), tint (bool), tint_strength (str), schedule_on (bool),
    preview_level(level), commit_level(), set_level(level), toggle_tint(), cycle_strength(), open_schedule().
    """
    CLASS_NAME = "GammaDimSliderPopup"

    def __init__(self, app):
        self.dragging = False      # hover: 'thumb', 'tint', 'strength', 'schedule' or None
        super().__init__(app)

    def hide(self):
        if self.dragging:
            self._end_drag()
        super().hide()

    # ------------------------------------------------------------ layout
    def _layout(self):
        s = self.scale
        pad = PAD * s
        row1_top, row1_h = pad, 32 * s
        cy = row1_top + row1_h / 2
        track_x0, track_x1 = pad + 36 * s, WIDTH * s - pad - 56 * s
        row2_top, row2_h = row1_top + row1_h + 12 * s, 40 * s
        tile_w = (WIDTH * s - 2 * pad - 16 * s) / 3
        return {
            "icon": (pad, row1_top, pad + 24 * s, row1_top + row1_h),
            "value": (WIDTH * s - pad - 48 * s, row1_top, WIDTH * s - pad, row1_top + row1_h),
            "track": (track_x0, track_x1, cy),
            "tint": (pad, row2_top, pad + tile_w, row2_top + row2_h),
            "strength": (pad + tile_w + 8 * s, row2_top, pad + 2 * tile_w + 8 * s, row2_top + row2_h),
            "schedule": (pad + 2 * tile_w + 16 * s, row2_top, WIDTH * s - pad, row2_top + row2_h),
        }

    def _level_to_x(self, level, lay):
        x0, x1, _ = lay["track"]
        lo = self.app.min_level
        return x0 + (level - lo) / (100 - lo) * (x1 - x0)

    def _x_to_level(self, x, lay):
        x0, x1, _ = lay["track"]
        lo = self.app.min_level
        frac = min(1.0, max(0.0, (x - x0) / (x1 - x0)))
        return round(lo + frac * (100 - lo))

    def _hit(self, x, y):
        lay, s = self._layout(), self.scale
        x0, x1, cy = lay["track"]
        if x0 - 12 * s <= x <= x1 + 12 * s and abs(y - cy) <= 14 * s:
            return "track"
        for name in ("tint", "strength", "schedule"):
            l, t, r, b = lay[name]
            if l <= x <= r and t <= y <= b:
                return name
        return None

    # ------------------------------------------------------------ painting
    def _draw(self, hdc, w, h):
        t, s, lay, app = self.theme, self.scale, self._layout(), self.app
        active = {"tint": app.tint, "strength": False, "schedule": app.schedule_on}

        # --- shapes (GDI+, anti-aliased)
        p = _Painter(hdc)
        p.rect(0, 0, w, h, t["bg"])
        x0, x1, cy = lay["track"]
        tx = self._level_to_x(app.level, lay)
        rail_h = 4 * s
        p.round_rect(x0, cy - rail_h / 2, x1 - x0, rail_h, rail_h / 2, t["rail"])
        p.round_rect(x0, cy - rail_h / 2, max(rail_h, tx - x0), rail_h, rail_h / 2, t["accent"])
        p.circle(tx, cy, 10 * s, t["thumb"], t["thumb_border"], max(1.0, s))
        inner = 5 * s if self.dragging else (7 * s if self.hover == "thumb" else 6 * s)
        p.circle(tx, cy, inner, t["accent"])
        for name in ("tint", "strength", "schedule"):
            l, tp, r, b = lay[name]
            on = active[name]
            fill = t["accent"] if on else (t["tile_hover"] if self.hover == name else t["tile"])
            p.round_rect(l + 0.5, tp + 0.5, r - l - 1, b - tp - 1, 6 * s, fill,
                         None if on else t["tile_border"], max(1.0, s))
        p.close()

        # --- text (GDI, ClearType)
        self._text(hdc, lay["icon"], GLYPH_SUN, "icon", t["text"], DT_CENTER)
        self._text(hdc, lay["value"], f"{app.level}%", "value", t["text"], DT_RIGHT)
        labels = {
            "tint": (GLYPH_MOON, "Warm tint " + ("on" if app.tint else "off")),
            "strength": (GLYPH_WARM, f"Strength: {app.tint_strength.capitalize()}"),
            "schedule": (GLYPH_CLOCK, "Schedule " + ("on" if app.schedule_on else "off")),
        }
        for name, (glyph, label) in labels.items():
            l, tp, r, b = lay[name]
            fg = t["on_accent"] if active[name] else t["text"]
            icon_fg = fg if active[name] or name != "strength" else t["subtext"]
            self._text(hdc, (l + 12 * s, tp, l + 34 * s, b), glyph, "icon_small", icon_fg)
            self._text(hdc, (l + 38 * s, tp, r - 4 * s, b), label, "text", fg, DT_END_ELLIPSIS)

    # ------------------------------------------------------------ input
    def _drag_to(self, x):
        level = self._x_to_level(x, self._layout())
        if level != self.app.level:
            self.app.preview_level(level)  # applies gamma live, saves on release
        self.refresh()

    def _end_drag(self):
        self.dragging = False
        if user32.GetCapture() == self.hwnd:
            user32.ReleaseCapture()
        self.app.commit_level()
        self.refresh()

    def _update_hover(self, x, y):
        hit = self._hit(x, y)
        if hit == "track":
            lay = self._layout()
            near_thumb = abs(x - self._level_to_x(self.app.level, lay)) <= 12 * self.scale
            hit = "thumb" if near_thumb else None
        if hit != self.hover:
            self.hover = hit
            self.refresh()
        self._track_leave()

    def _input(self, msg, wparam, lparam):
        if msg == WM_LBUTTONDOWN:
            x, y = _xy(lparam)
            hit = self._hit(x, y)
            if hit == "track":
                self.dragging = True
                user32.SetCapture(self.hwnd)
                self._drag_to(x)
            elif hit == "tint":
                self.app.toggle_tint()
            elif hit == "strength":
                self.app.cycle_strength()
            elif hit == "schedule":
                self.app.open_schedule(self.anchor)
            return True
        if msg == WM_MOUSEMOVE:
            x, y = _xy(lparam)
            if self.dragging:
                self._drag_to(x)
            else:
                self._update_hover(x, y)
                hit = self._hit(x, y)
                user32.SetCursor(self.cursor_hand if hit in ("tint", "strength", "schedule") else self.cursor_arrow)
            return True
        if msg == WM_LBUTTONUP:
            if self.dragging:
                self._end_drag()
            return True
        if msg == WM_CAPTURECHANGED:
            if self.dragging:
                self._end_drag()
            return True
        if msg == WM_MOUSEWHEEL:
            delta = ctypes.c_short((wparam >> 16) & 0xFFFF).value
            self.app.set_level(self.app.level + (5 if delta > 0 else -5))
            return True
        if msg == WM_KEYDOWN:
            steps = {VK_RIGHT: 1, VK_UP: 1, VK_LEFT: -1, VK_DOWN: -1, VK_PRIOR: 10, VK_NEXT: -10,
                     VK_HOME: 100, VK_END: -100}
            if wparam in steps:
                self.app.set_level(self.app.level + steps[wparam])
            return True
        return False
