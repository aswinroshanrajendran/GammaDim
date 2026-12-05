"""
The Schedule panel: a Windows 11-style panel (same look as the slider panel) for
changing the brightness and warm tint automatically at set times of day.

    ‹ Schedule                                   Off [switch]
    Fades gently at each time. Changes you make by hand stay until the next one.
    Scroll on a time: 15 min steps (hold Shift for 5 min).
    ┌──────────────────────────────────────────────────────────┐
    │  ‹  9:00 PM  ›    ━━━━━━━●──────   70%    [moon]  [bin]  │   one card per time
    └──────────────────────────────────────────────────────────┘
    [ + Add time ]

    ‹ / ›, or the mouse wheel over the time   : 15 minutes earlier / later
    Shift + mouse wheel over the time         : 5 minutes (fine-tuning)
    drag the mini slider, or wheel over it    : brightness (10-100%)
    moon button                               : warm tint on/off for that time
    bin button                                : remove that time
    switch                                    : schedule on/off
    back arrow                                : return to the brightness slider
    Esc or click elsewhere                    : close

Every change is saved and takes effect immediately (no Save button), like Windows quick settings.
"""
import ctypes

import schedule
from popup import Panel, _Painter, _xy, WIDTH, PAD
from win32 import *  # noqa: F401,F403 - Win32 bindings (see win32.py)

ROW_H, ROW_GAP, ADD_H = 48, 8, 36
HEADER_H = 100
GLYPH_BACK, GLYPH_LEFT, GLYPH_RIGHT = "", "", ""
GLYPH_MOON, GLYPH_DELETE, GLYPH_ADD = "", "", ""
TIME_STEP = 15       # minutes per click / wheel notch
FINE_TIME_STEP = 5   # minutes per wheel notch while Shift is held
MK_SHIFT = 0x0004    # in WM_MOUSEWHEEL's wParam: Shift is down


def display_time(hhmm):
    """'23:00' -> '11:00 PM' (or '23:00'), the way the user's clock shows times."""
    st = SYSTEMTIME(wYear=2026, wMonth=1, wDay=1, wHour=int(hhmm[:2]), wMinute=int(hhmm[3:]))
    buf = ctypes.create_unicode_buffer(40)
    if kernel32.GetTimeFormatEx(None, 0x2, ctypes.byref(st), None, buf, 40):  # TIME_NOSECONDS
        return buf.value
    return hhmm


def shift_time(hhmm, minutes):
    """'23:50' + 15 -> '00:05' (wraps around midnight)."""
    total = (int(hhmm[:2]) * 60 + int(hhmm[3:]) + minutes) % (24 * 60)
    return f"{total // 60:02d}:{total % 60:02d}"


class SchedulePanel(Panel):
    """
    `app` must provide: schedule_on (bool), schedule_rules (list of rules), min_level (int),
    update_schedule(on, rules), and popup (the slider panel, for the back arrow).
    """
    CLASS_NAME = "GammaDimSchedulePanel"

    def __init__(self, app):
        self.on = False
        self.rules = []
        self.drag_row = None       # index of the rule whose brightness slider is being dragged
        super().__init__(app)

    # ------------------------------------------------------------ show / data
    def show(self, anchor=None):
        self.on = self.app.schedule_on
        # Only rules in use are shown; first time: suggested times (schedule stays off until switched on)
        rules = [dict(r) for r in self.app.schedule_rules if r["on"]] or [dict(r) for r in schedule.DEFAULT_RULES]
        self.rules = sorted(rules, key=lambda r: r["time"])
        super().show(anchor)

    def hide(self):
        if self.drag_row is not None:
            self._end_drag()
        super().hide()

    def _commit(self):
        """Save and apply (the rule that's active right now takes effect at once if the schedule is on)."""
        self.app.update_schedule(self.on, [dict(r, on=True) for r in self.rules])
        self.refresh()

    def size(self):
        n = len(self.rules)
        h = HEADER_H + n * (ROW_H + ROW_GAP)
        if n < schedule.MAX_RULES:
            h += ADD_H + ROW_GAP
        return WIDTH, h - ROW_GAP + PAD

    # ------------------------------------------------------------ layout
    def _layout(self):
        s = self.scale
        W, pad = WIDTH * s, PAD * s
        lay = {
            "back": (pad - 6 * s, pad, pad + 26 * s, pad + 32 * s),
            "title": (pad + 30 * s, pad, W - pad - 100 * s, pad + 32 * s),
            "state": (W - pad - 96 * s, pad, W - pad - 52 * s, pad + 32 * s),
            "switch": (W - pad - 44 * s, pad + 6 * s, W - pad, pad + 26 * s),
            "note": (pad, pad + 36 * s, W - pad, pad + 54 * s),
            "hint": (pad, pad + 54 * s, W - pad, pad + 72 * s),
            "rows": [],
        }
        y = HEADER_H * s
        for _ in self.rules:
            top, bot = y, y + ROW_H * s
            cy = (top + bot) / 2
            x = pad + 8 * s
            delete = (W - pad - 8 * s - 32 * s, cy - 16 * s, W - pad - 8 * s, cy + 16 * s)
            tint = (delete[0] - 6 * s - 36 * s, cy - 16 * s, delete[0] - 6 * s, cy + 16 * s)
            value = (tint[0] - 10 * s - 44 * s, top, tint[0] - 10 * s, bot)
            lay["rows"].append({
                "card": (pad, top, W - pad, bot),
                "prev": (x, cy - 16 * s, x + 28 * s, cy + 16 * s),
                "time": (x + 28 * s, top, x + 112 * s, bot),
                "next": (x + 112 * s, cy - 16 * s, x + 140 * s, cy + 16 * s),
                "track": (x + 160 * s, value[0] - 14 * s, cy),
                "value": value, "tint": tint, "delete": delete,
            })
            y = bot + ROW_GAP * s
        if len(self.rules) < schedule.MAX_RULES:
            lay["add"] = (pad, y, W - pad, y + ADD_H * s)
        return lay

    def _hit(self, x, y):
        """('switch'|'back'|'add', None) or (part, row index) or (None, None)."""
        lay, s = self._layout(), self.scale

        def inside(r, grow=0):
            return r[0] - grow <= x <= r[2] + grow and r[1] - grow <= y <= r[3] + grow

        for name in ("back", "switch", "add"):
            if name in lay and inside(lay[name], 2 * s):
                return name, None
        for i, row in enumerate(lay["rows"]):
            if not inside(row["card"]):
                continue
            x0, x1, cy = row["track"]
            if x0 - 10 * s <= x <= x1 + 10 * s and abs(y - cy) <= 14 * s:
                return "track", i
            for part in ("prev", "next", "time", "value", "tint", "delete"):
                if inside(row[part]):
                    return part, i
            return "card", i
        return None, None

    def _level_to_x(self, level, track):
        x0, x1, _ = track
        lo = self.app.min_level
        return x0 + (level - lo) / (100 - lo) * (x1 - x0)

    def _x_to_level(self, x, track):
        x0, x1, _ = track
        lo = self.app.min_level
        return round(lo + min(1.0, max(0.0, (x - x0) / (x1 - x0))) * (100 - lo))

    # ------------------------------------------------------------ painting
    def _draw(self, hdc, w, h):
        t, s, lay = self.theme, self.scale, self._layout()
        hover = self.hover or (None, None)
        lw = max(1.0, s)

        p = _Painter(hdc)
        p.rect(0, 0, w, h, t["bg"])
        if hover[0] == "back":
            l, tp, r, b = lay["back"]
            p.round_rect(l, tp, r - l, b - tp, 4 * s, t["tile_hover"])
        # on/off switch (Windows 11 toggle)
        l, tp, r, b = lay["switch"]
        rad = (b - tp) / 2
        if self.on:
            p.round_rect(l, tp, r - l, b - tp, rad, t["accent"])
            p.circle(r - rad, tp + rad, 6 * s, t["on_accent"])
        else:
            p.round_rect(l + 0.5, tp + 0.5, r - l - 1, b - tp - 1, rad, t["bg"], t["subtext"], lw)
            p.circle(l + rad, tp + rad, 5 * s, t["subtext"])
        for i, row in enumerate(lay["rows"]):
            rule = self.rules[i]
            l, tp, r, b = row["card"]
            p.round_rect(l + 0.5, tp + 0.5, r - l - 1, b - tp - 1, 6 * s, t["tile"], t["tile_border"], lw)
            for part in ("prev", "next", "delete"):
                if hover == (part, i):
                    l, tp, r, b = row[part]
                    p.round_rect(l, tp, r - l, b - tp, 4 * s, t["tile_hover"])
            l, tp, r, b = row["tint"]
            if rule["tint"]:
                p.round_rect(l, tp, r - l, b - tp, 4 * s, t["accent"])
            else:
                fill = t["tile_hover"] if hover == ("tint", i) else t["tile"]
                p.round_rect(l + 0.5, tp + 0.5, r - l - 1, b - tp - 1, 4 * s, fill, t["tile_border"], lw)
            x0, x1, cy = row["track"]
            tx = self._level_to_x(rule["level"], row["track"])
            rail = 4 * s
            p.round_rect(x0, cy - rail / 2, x1 - x0, rail, rail / 2, t["rail"])
            p.round_rect(x0, cy - rail / 2, max(rail, tx - x0), rail, rail / 2, t["accent"])
            p.circle(tx, cy, 8 * s, t["thumb"], t["thumb_border"], lw)
            dragging = self.drag_row == i
            p.circle(tx, cy, (4 if dragging else 6 if hover == ("track", i) else 5) * s, t["accent"])
        if "add" in lay:
            l, tp, r, b = lay["add"]
            fill = t["tile_hover"] if hover[0] == "add" else t["tile"]
            p.round_rect(l + 0.5, tp + 0.5, r - l - 1, b - tp - 1, 6 * s, fill, t["tile_border"], lw)
        p.close()

        self._text(hdc, lay["back"], GLYPH_BACK, "icon_small", t["text"], DT_CENTER)
        self._text(hdc, lay["title"], "Schedule", "title", t["text"])
        self._text(hdc, lay["state"], "On" if self.on else "Off", "text", t["text"], DT_RIGHT)
        self._text(hdc, lay["hint"], "Scroll on a time to move it 15 minutes (hold Shift for 5).", "small", t["subtext"])
        self._text(hdc, lay["note"], "Fades gently at each time. A change you make by hand stays until the next one.",
                   "small", t["subtext"])
        for i, row in enumerate(lay["rows"]):
            rule = self.rules[i]
            self._text(hdc, row["prev"], GLYPH_LEFT, "icon_small", t["subtext"], DT_CENTER)
            self._text(hdc, row["time"], display_time(rule["time"]), "value", t["text"], DT_CENTER)
            self._text(hdc, row["next"], GLYPH_RIGHT, "icon_small", t["subtext"], DT_CENTER)
            self._text(hdc, row["value"], f"{rule['level']}%", "value", t["text"], DT_RIGHT)
            self._text(hdc, row["tint"], GLYPH_MOON, "icon_small",
                       t["on_accent"] if rule["tint"] else t["text"], DT_CENTER)
            self._text(hdc, row["delete"], GLYPH_DELETE, "icon_small", t["subtext"], DT_CENTER)
        if "add" in lay:
            l, tp, r, b = lay["add"]
            cx = (l + r) / 2
            self._text(hdc, (cx - 48 * s, tp, cx - 26 * s, b), GLYPH_ADD, "icon_small", t["text"], DT_CENTER)
            self._text(hdc, (cx - 20 * s, tp, r, b), "Add time", "text", t["text"])

    # ------------------------------------------------------------ input
    def _drag_to(self, x):
        i = self.drag_row
        level = self._x_to_level(x, self._layout()["rows"][i]["track"])
        if level != self.rules[i]["level"]:
            self.rules[i]["level"] = level
            self.refresh()

    def _end_drag(self):
        self.drag_row = None
        if user32.GetCapture() == self.hwnd:
            user32.ReleaseCapture()
        self._commit()

    def _click(self, part, i, x):
        if part == "back":
            anchor = self.anchor
            self.hide()
            self.app.popup.show(anchor)
        elif part == "switch":
            self.on = not self.on
            self._commit()
        elif part == "add":
            last = self.rules[-1]["time"] if self.rules else "21:00"
            self.rules.append({"on": True, "time": shift_time(last, 60), "level": 50, "tint": True})
            self.place()
            self._commit()
        elif part in ("prev", "next"):
            self.rules[i]["time"] = shift_time(self.rules[i]["time"], TIME_STEP if part == "next" else -TIME_STEP)
            self._commit()
        elif part == "tint":
            self.rules[i]["tint"] = not self.rules[i]["tint"]
            self._commit()
        elif part == "delete":
            del self.rules[i]
            self.hover = None
            self.place()
            self._commit()
        elif part == "track":
            self.drag_row = i
            user32.SetCapture(self.hwnd)
            self._drag_to(x)

    def _input(self, msg, wparam, lparam):
        if msg == WM_LBUTTONDOWN:
            x, y = _xy(lparam)
            part, i = self._hit(x, y)
            if part:
                self._click(part, i, x)
            return True
        if msg == WM_MOUSEMOVE:
            x, y = _xy(lparam)
            if self.drag_row is not None:
                self._drag_to(x)
                return True
            hit = self._hit(x, y)
            if hit != self.hover:
                self.hover = hit
                self.refresh()
            self._track_leave()
            clickable = hit[0] not in (None, "card", "time", "value")
            user32.SetCursor(self.cursor_hand if clickable else self.cursor_arrow)
            return True
        if msg in (WM_LBUTTONUP, WM_CAPTURECHANGED):
            if self.drag_row is not None:
                self._end_drag()
            return True
        if msg == WM_MOUSEWHEEL:
            pt = wintypes.POINT(ctypes.c_short(lparam & 0xFFFF).value, ctypes.c_short((lparam >> 16) & 0xFFFF).value)
            user32.ScreenToClient(self.hwnd, ctypes.byref(pt))   # wheel positions are screen coordinates
            part, i = self._hit(pt.x, pt.y)
            delta = ctypes.c_short((wparam >> 16) & 0xFFFF).value
            notches = (1 if delta > 0 else -1) * max(1, abs(delta) // 120)
            if part in ("prev", "time", "next"):
                step = FINE_TIME_STEP if wparam & MK_SHIFT else TIME_STEP
                self.rules[i]["time"] = shift_time(self.rules[i]["time"], notches * step)
                self._commit()
            elif part in ("track", "value"):
                self.rules[i]["level"] = max(self.app.min_level, min(100, self.rules[i]["level"] + notches * 5))
                self._commit()
            return True
        return False
