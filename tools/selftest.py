"""
Automated end-to-end test of a running GammaDim (source or .exe).

It starts the app, presses the real hotkeys with SendInput, reads the gamma
ramp back from Windows after each step, simulates a "game resetting gamma",
and finally kills the app hard to prove the watchdog restores the screen.

Your screen WILL change brightness during this test (about 20 seconds).

Run:  python tools/selftest.py            (tests gammadim.py)
      python tools/selftest.py dist\\GammaDim.exe
"""
import ctypes
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import gamma     # noqa: E402
import settings  # noqa: E402

user32 = ctypes.WinDLL("user32")
VK = {"ctrl": 0x11, "alt": 0x12, "up": 0x26, "down": 0x28, "t": 0x54, "0": 0x30}


def press(*keys):
    """Press a key combo for real (keybd_event goes through the normal input path)."""
    for k in keys:
        user32.keybd_event(VK[k], 0, 0, 0)
    for k in reversed(keys):
        user32.keybd_event(VK[k], 0, 2, 0)  # KEYEVENTF_KEYUP
    time.sleep(0.4)


def read():
    out = {}
    for name in gamma.list_displays():
        ramp = gamma.read_ramp(name)
        out[name] = gamma.ramp_brightness(ramp) if ramp else None
    return out


results = []


def check(label, expect_rgb, tol=1.0):
    state = read()
    ok = all(v is not None and all(abs(a - b) <= tol for a, b in zip(v, expect_rgb)) for v in state.values())
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {label}: expected {expect_rgb}, got {state}")


def wheel(notches):
    """Roll the real mouse wheel (+ = away from you = brighter)."""
    user32.mouse_event(0x0800, 0, 0, ctypes.c_ulong(notches * 120 & 0xFFFFFFFF), 0)  # MOUSEEVENTF_WHEEL
    time.sleep(0.4)


def scroll_test():
    """Expects the app at 95%. Hover the tray icon, scroll, and read the gamma back."""
    from ctypes import wintypes
    import win32
    # Same coordinate system as the app (it is per-monitor DPI aware), or the
    # cursor would land in the wrong place on a scaled display.
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    hwnd = user32.FindWindowW("GammaDimWindow", None)
    ident = win32.NOTIFYICONIDENTIFIER(cbSize=ctypes.sizeof(win32.NOTIFYICONIDENTIFIER), hWnd=hwnd, uID=1)
    rc = wintypes.RECT()

    def icon_rect():
        return hwnd and win32.shell32.Shell_NotifyIconGetRect(ctypes.byref(ident), ctypes.byref(rc)) == 0

    def hover():
        """Move onto the icon with real (relative) mouse moves, so the tray reports the hover."""
        cx, cy = (rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2
        user32.SetCursorPos(cx - 3, cy)
        for _ in range(6):
            user32.mouse_event(0x0001, 1, 0, 0, 0)  # MOUSEEVENTF_MOVE, 1 px right
            time.sleep(0.05)
        time.sleep(0.5)

    def click():
        user32.mouse_event(0x0002, 0, 0, 0, 0)
        user32.mouse_event(0x0004, 0, 0, 0, 0)
        time.sleep(1.2)

    old = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(old))
    if not icon_rect():
        print("[SKIP] scroll on tray icon: Windows doesn't report the icon's position")
        return
    in_flyout = False
    try:
        # An auto-hidden taskbar sits off-screen: touch the screen edge so it slides in.
        user32.SetCursorPos((rc.left + rc.right) // 2, user32.GetSystemMetrics(1) - 1)
        time.sleep(1.0)
        icon_rect()
        hover()
        wheel(-2)
        if any(v and abs(v[0] - 85) > 1 for v in read().values()):
            # Nothing happened: the icon is in the hidden-icons flyout, and Windows gave us
            # the position of the button that opens it. Open the flyout and try there.
            in_flyout = True
            click()
            icon_rect()
            hover()
            wheel(-2)
        where = "hidden-icons flyout" if in_flyout else "taskbar"
        check(f"scroll down 2 notches on tray icon ({where}) -> 85%", (85, 85, 85))
        wheel(1)
        check("scroll up 1 notch on tray icon -> 90%", (90, 90, 90))
        for _ in range(4):               # touchpad-style small deltas add up to one notch
            user32.mouse_event(0x0800, 0, 0, 30, 0)
            time.sleep(0.1)
        time.sleep(0.3)
        check("4 small touchpad deltas (= 1 notch) -> 95%", (95, 95, 95))
    finally:
        if in_flyout:
            user32.keybd_event(0x1B, 0, 0, 0)  # Esc closes the flyout
            user32.keybd_event(0x1B, 0, 2, 0)
        user32.SetCursorPos(old.x, old.y)


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else None
    cmd = [os.path.abspath(target)] if target else [sys.executable, os.path.join(ROOT, "gammadim.py")]

    # start from a known state: 60%, no tint
    saved = settings.load()
    settings.save({"level": 60, "tint": False, "tint_strength": "medium"})
    limited = not settings.extended_gamma_range_enabled()
    floor = 50.0 if limited else 0.0
    print(f"Windows gamma limit active: {limited}")

    proc = subprocess.Popen(cmd)
    try:
        # wait (up to 15 s) for the app to start and apply the saved level
        deadline = time.time() + 15
        while time.time() < deadline and all(v and v[0] > 99 for v in read().values()):
            time.sleep(0.25)
        time.sleep(0.5)
        check("start at saved 60%", (60, 60, 60))
        press("ctrl", "alt", "up")
        check("Ctrl+Alt+Up -> 65%", (65, 65, 65))
        press("ctrl", "alt", "down")
        press("ctrl", "alt", "down")
        check("Ctrl+Alt+Down x2 -> 55%", (55, 55, 55))
        press("ctrl", "alt", "t")
        g, b = gamma.TINT_STRENGTHS["medium"]
        check("Ctrl+Alt+T -> warm tint on", (55, max(floor, round(55 * (1 - g), 1)), max(floor, round(55 * (1 - b), 1))), tol=1.5)
        press("ctrl", "alt", "t")
        check("Ctrl+Alt+T -> tint off", (55, 55, 55))

        for _ in range(4):
            press("ctrl", "alt", "down")
        exp = max(floor, 35)
        check(f"down to 35% (expect {exp}% if Windows limits)", (exp, exp, exp))

        # simulate a game / driver resetting gamma to normal
        gamma.restore_all()
        print("      (simulated gamma reset; waiting for auto re-apply)")
        time.sleep(2.5)
        check("auto re-applied after reset", (exp, exp, exp))

        # safety floor: pressing Down many times must stop at 10%, never black
        for _ in range(8):
            press("ctrl", "alt", "down")
        lo = max(floor, 10)
        check("Ctrl+Alt+Down x8 -> stops at 10% safety floor", (lo, lo, lo))
        press("ctrl", "alt", "t")
        check("warm tint at the floor", (lo, max(floor, round(lo * (1 - g), 1)), max(floor, round(lo * (1 - b), 1))), tol=1.5)
        press("ctrl", "alt", "t")

        press("ctrl", "alt", "0")
        check("Ctrl+Alt+0 -> normal", (100, 100, 100))
        press("ctrl", "alt", "down")
        check("dim again to 95%", (95, 95, 95))

        # "Scroll to dim": put the pointer on the real tray icon and roll the wheel
        scroll_test()

        with open(settings.CONFIG_FILE, encoding="utf-8") as f:
            remembered = json.load(f)["level"]
        results.append(remembered == 95)
        print(f"[{'PASS' if remembered == 95 else 'FAIL'}] level saved to settings.json: {remembered}")

        # hard kill (like Task Manager "End task") - the watchdog must restore gamma
        # The .exe is a small launcher + the real app process: kill the real one, like
        # Task Manager's "End task" would. TerminateProcess gives it no chance to clean up.
        app_pid = proc.pid
        if target:
            out = subprocess.run(["powershell", "-NoProfile", "-Command",
                                  f"(Get-CimInstance Win32_Process -Filter \"ParentProcessId={proc.pid}\" | "
                                  f"Where-Object {{ $_.CommandLine -notmatch 'watchdog' }}).ProcessId"],
                                 capture_output=True, text=True).stdout.split()
            app_pid = int(out[0]) if out else proc.pid
        subprocess.run(["taskkill", "/F", "/PID", str(app_pid)], capture_output=True)
        time.sleep(2.0)
        check("after hard kill, watchdog restored normal", (100, 100, 100))
    finally:
        if proc.poll() is None:
            proc.kill()
        gamma.restore_all()
        settings.save(saved)

    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
