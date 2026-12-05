"""
Tests for the Schedule feature, without waiting for real clock times.

  1. The rule logic (schedule.py) with made-up times: midnight wrap-around,
     disabled rules, fire-once, fade vs catch-up.
  2. The real app with a fake clock: a rule fades in, a manual change is kept
     until the next rule, a missed rule is caught up at once, and the gamma is
     read back from Windows each time.
  3. The Schedule panel: opened from the slider panel, screenshotted, and every control
     clicked / scrolled / dragged like a user would.

Your screen changes brightness for a few seconds; it is restored at the end.
Run:  python tools/schedule_test.py      (close any running GammaDim first)
"""
import ctypes
import datetime as dt
import os
import sys
import time
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import gamma       # noqa: E402
import gammadim    # noqa: E402
import schedule    # noqa: E402
import settings    # noqa: E402
from popup_test import post, pump, screenshot  # noqa: E402
from win32 import (user32, WM_LBUTTONDOWN, WM_LBUTTONUP, WM_MOUSEMOVE, WM_MOUSEWHEEL,  # noqa: E402
                   WM_KEYDOWN, VK_ESCAPE)

results = []


def ok(label, cond, detail=""):
    results.append(bool(cond))
    print(f"[{'PASS' if cond else 'FAIL'}] {label}{(': ' + str(detail)) if detail else ''}")


def T(day, hhmm, sec=0):
    h, m = map(int, hhmm.split(":"))
    return dt.datetime(2026, 12, day, h, m, sec)


RULES = schedule.normalize([
    {"on": True, "time": "21:00", "level": 70, "tint": True},
    {"on": True, "time": "23:00", "level": 45, "tint": True},
    {"on": True, "time": "07:00", "level": 100, "tint": False},
    {"on": False, "time": "12:00", "level": 20, "tint": False},
])


# ------------------------------------------------------------------ 1. logic
def logic_tests():
    print("-- rule logic")
    bad = schedule.normalize([{"time": "25:00"}, {"time": "9:05", "level": 3}, "x",
                              {"time": "10:00", "level": "abc"}, {"time": "22:15", "level": 150}])
    ok("normalize drops bad rules, pads 9:05, clamps levels to 10..100",
       bad == [{"on": True, "time": "09:05", "level": 10, "tint": False},
               {"on": True, "time": "22:15", "level": 100, "tint": False}], bad)
    rule, at = schedule.active(RULES, T(6, "01:00"))
    ok("at 01:00 the 23:00 rule from yesterday is active", rule["time"] == "23:00" and at == T(5, "23:00"), at)
    ok("at 07:00 exactly the 07:00 rule is active", schedule.active(RULES, T(6, "07:00"))[0]["time"] == "07:00")
    ok("at 12:30 the disabled 12:00 rule is ignored", schedule.active(RULES, T(6, "12:30"))[0]["time"] == "07:00")
    ok("no enabled rules -> nothing active",
       schedule.active([dict(r, on=False) for r in RULES], T(6, "12:00")) == (None, None))
    nxt = schedule.next_change(RULES, T(6, "22:00"))
    ok("next change after 22:00 is 23:00 today", nxt[1] == T(6, "23:00"), nxt[1])
    d = schedule.due(RULES, T(6, "21:00", 30), "")
    ok("21:00:30 -> 21:00 rule is due, with fade", d and d[1] == "2026-12-06 21:00" and d[2], d)
    ok("same occurrence doesn't fire twice", schedule.due(RULES, T(6, "22:59"), "2026-12-06 21:00") is None)
    d = schedule.due(RULES, T(7, "09:30"), "2026-12-06 23:00")
    ok("waking at 09:30 -> 07:00 rule caught up at once (no fade)", d and d[0]["time"] == "07:00" and not d[2], d)


# ------------------------------------------------------------------ 2. app
def level_now():
    vals = [gamma.ramp_brightness(gamma.read_ramp(n)) for n in gamma.list_displays()]
    return vals[0] if vals else None


def app_tests(app):
    print("-- app with a fake clock")
    schedule.FADE_SECONDS = 1   # fast fades for the test
    app.cfg.update({"level": 100, "tint": False, "schedule_on": True, "schedule": RULES, "schedule_last": ""})
    try:
        app.apply()
        app.check_schedule(T(6, "21:00", 20))
        ok("21:00 rule starts a fade (not a jump)", app.fade_target == 70 and app.cfg["level"] > 70, app.cfg["level"])
        pump(1.6)
        g = level_now()
        ok("after the fade: 70% with warm tint", app.cfg["level"] == 70 and app.cfg["tint"] and abs(g[0] - 70) < 1
           and g[2] < g[0], g)

        app.set_level(50)   # you change it by hand
        app.check_schedule(T(6, "22:30"))
        ok("manual 50% is kept until the next rule", app.cfg["level"] == 50 and abs(level_now()[0] - 50) < 1)

        app.check_schedule(T(6, "23:00", 5))
        pump(0.3)
        app.set_level(30)   # touching it during a fade stops the fade
        pump(1.2)
        ok("a manual change during a fade wins", app.cfg["level"] == 30 and app.fade_target is None, app.cfg["level"])

        app.check_schedule(T(7, "09:30"))   # the laptop slept through 07:00
        g = level_now()
        ok("catch-up after sleep: 100%, tint off, applied at once",
           app.cfg["level"] == 100 and not app.cfg["tint"] and app.fade_target is None and abs(g[2] - 100) < 1, g)
        ok("last fired rule is saved (survives a restart)",
           settings.load()["schedule_last"] == "2026-12-07 07:00", settings.load()["schedule_last"])

        app.cfg["schedule_on"] = False
        app.check_schedule(T(7, "21:00", 10))
        ok("schedule off -> nothing happens", app.cfg["level"] == 100 and app.fade_target is None)
    finally:
        gamma.restore_all()


# ------------------------------------------------------------------ 3. panel
def window_tests(app):
    print("-- schedule panel (opened from the slider panel's Schedule button)")
    schedule.FADE_SECONDS = 1
    app.cfg.update({"level": 100, "tint": False, "schedule_on": False, "schedule": [], "schedule_last": ""})
    settings.save(app.cfg)
    sp = app.schedule_panel
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]

    def wrect(hwnd):
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        return r

    def click(panel, rect):
        l, t, r, b = rect
        post(panel.hwnd, WM_LBUTTONDOWN, 1, (l + r) / 2, (t + b) / 2)
        post(panel.hwnd, WM_LBUTTONUP, 0, (l + r) / 2, (t + b) / 2)

    def wheel(panel, rect, notches):
        l, t, r, b = rect
        w = wrect(panel.hwnd)   # wheel messages carry screen coordinates
        post(panel.hwnd, WM_MOUSEWHEEL, (notches * 120 & 0xFFFF) << 16, w.left + (l + r) / 2, w.top + (t + b) / 2)

    def saved():
        return [(r["time"], r["level"], r["tint"]) for r in settings.load()["schedule"]]

    try:
        app.apply()
        work = wintypes.RECT()
        user32.SystemParametersInfoW(0x30, 0, ctypes.byref(work), 0)   # SPI_GETWORKAREA
        anchor = wintypes.POINT(work.right - 200, work.bottom - 4)      # like a click on a tray icon
        app.popup.show(anchor)
        pump(0.4)
        screenshot(app.popup.hwnd, os.path.join(ROOT, "build", "slider-panel-schedule-off.png"))
        click(app.popup, app.popup._layout()["schedule"])
        pump(0.3)
        ok("Schedule button opens the Schedule panel (and closes the slider)", sp.visible and not app.popup.visible)
        ok("first time: suggested times, sorted, schedule still off",
           [(r["time"], r["level"], r["tint"]) for r in sp.rules] ==
           [("07:00", 100, False), ("21:00", 70, True), ("23:00", 45, True)] and not sp.on,
           [(r["time"], r["level"]) for r in sp.rules])

        click(sp, sp._layout()["switch"])
        pump(1.5)
        rule, _ = schedule.active(schedule.normalize(schedule.DEFAULT_RULES), dt.datetime.now())
        ok("switch on: saved, and the rule active right now is applied",
           settings.load()["schedule_on"] and app.cfg["level"] == rule["level"] and app.cfg["tint"] == rule["tint"],
           f"now -> {rule['time']} {rule['level']}%, app at {app.cfg['level']}%")
        pump(0.3)
        screenshot(sp.hwnd, os.path.join(ROOT, "docs", "schedule-panel.png"))

        rows = sp._layout()["rows"]
        click(sp, rows[0]["next"])
        ok("> on 7:00 AM -> 7:15 AM (saved at once)", saved()[0][0] == "07:15", saved()[0])
        click(sp, rows[0]["prev"])
        click(sp, rows[0]["prev"])
        ok("< twice -> 6:45 AM", saved()[0][0] == "06:45", saved()[0])
        wheel(sp, rows[1]["time"], 1)
        ok("mouse wheel up over 9:00 PM -> 9:15 PM", saved()[1][0] == "21:15", saved()[1])
        l, t, r, b = rows[1]["time"]
        w = wrect(sp.hwnd)
        post(sp.hwnd, WM_MOUSEWHEEL, ((120 & 0xFFFF) << 16) | 0x0004, w.left + (l + r) / 2, w.top + (t + b) / 2)
        ok("Shift + wheel up -> 9:20 PM (5-minute step)", saved()[1][0] == "21:20", saved()[1])
        post(sp.hwnd, WM_MOUSEWHEEL, ((-120 & 0xFFFF) << 16) | 0x0004, w.left + (l + r) / 2, w.top + (t + b) / 2)
        ok("Shift + wheel down -> back to 9:15 PM", saved()[1][0] == "21:15", saved()[1])
        wheel(sp, rows[1]["value"], -2)
        ok("mouse wheel down x2 over 70% -> 60%", saved()[1][1] == 60, saved()[1])

        x0, x1, cy = rows[2]["track"]
        post(sp.hwnd, WM_LBUTTONDOWN, 1, (x0 + x1) / 2, cy)
        post(sp.hwnd, WM_MOUSEMOVE, 1, x0 - 40, cy)
        post(sp.hwnd, WM_LBUTTONUP, 0, x0 - 40, cy)
        ok("dragging the 11 PM slider past the left end -> 10% floor", saved()[2][1] == 10, saved()[2])
        click(sp, rows[2]["tint"])
        ok("moon button turns the 11 PM warm tint off", saved()[2][2] is False, saved()[2])

        h3 = wrect(sp.hwnd).bottom - wrect(sp.hwnd).top
        click(sp, sp._layout()["add"])
        pump(0.2)
        h4 = wrect(sp.hwnd).bottom - wrect(sp.hwnd).top
        ok("Add time adds a 4th time and the panel grows", len(saved()) == 4 and h4 > h3, (saved()[-1], h3, h4))
        click(sp, sp._layout()["rows"][3]["delete"])
        ok("bin button removes it again", len(saved()) == 3, saved())
        for _ in range(3):
            click(sp, sp._layout()["add"])
        ok("at most 6 times: the Add button disappears", len(saved()) == 6 and "add" not in sp._layout())

        click(sp, sp._layout()["back"])
        pump(0.2)
        ok("back arrow returns to the slider panel", app.popup.visible and not sp.visible)
        app.popup.hide()
        app.open_schedule(anchor)
        pump(0.2)
        ok("menu item opens it too, showing the saved times", sp.visible and len(sp.rules) == 6)
        post(sp.hwnd, WM_KEYDOWN, VK_ESCAPE)
        ok("Esc closes it", not sp.visible)
    finally:
        gamma.restore_all()


def main():
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # same DPI mode as the real app
    saved = settings.load()
    try:
        logic_tests()
        settings.save({"level": 100, "tint": False, "tint_strength": "medium"})
        app = gammadim.GammaDimApp()   # one app: its windows can only be created once per process
        try:
            app_tests(app)
            window_tests(app)
        finally:
            app.shutdown()
    finally:
        gamma.restore_all()
        settings.save(saved)
    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
