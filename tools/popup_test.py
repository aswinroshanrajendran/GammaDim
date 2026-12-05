"""
Test the slider panel without touching the real mouse.

Opens the panel, saves screenshots of it (docs/slider-panel*.png, used in the README), then sends
it synthetic mouse/keyboard messages (drag the slider, wheel, arrow keys, buttons)
and reads the gamma back from Windows after each one. Gamma is restored at the end.

Run:  python tools/popup_test.py      (close any running GammaDim first)
"""
import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import gammadim  # noqa: E402
import gamma     # noqa: E402
import settings  # noqa: E402
from win32 import (user32, WM_LBUTTONDOWN, WM_MOUSEMOVE, WM_LBUTTONUP, WM_MOUSEWHEEL,  # noqa: E402
                   WM_KEYDOWN, VK_LEFT, VK_PRIOR)

user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
results = []


def pump(seconds=0.3):
    """Run the message loop briefly so the app/panel handle what we posted."""
    msg, end = wintypes.MSG(), time.time() + seconds
    while time.time() < end:
        while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        time.sleep(0.01)


def post(hwnd, msg, wparam=0, x=0, y=0):
    user32.PostMessageW(hwnd, msg, wparam, (int(y) << 16) | (int(x) & 0xFFFF))
    pump(0.15)


def check(label, app, expected_level, expected_rgb=None):
    rgb = expected_rgb or (expected_level,) * 3
    got = {n: gamma.ramp_brightness(gamma.read_ramp(n)) for n in gamma.list_displays()}
    ok = app.level == expected_level and all(all(abs(a - b) <= 1.0 for a, b in zip(v, rgb)) for v in got.values())
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {label}: level={app.level} (want {expected_level}), gamma={got}")


def screenshot(hwnd, path):
    """Copy the panel's screen area into a PNG (pure Python: GDI BitBlt + zlib)."""
    import struct
    import zlib
    gdi32 = ctypes.WinDLL("gdi32")
    for f, res, args in (("GetDC", wintypes.HDC, [wintypes.HWND]),
                         ("ReleaseDC", ctypes.c_int, [wintypes.HWND, wintypes.HDC])):
        getattr(user32, f).restype, getattr(user32, f).argtypes = res, args
    gdi32.CreateCompatibleDC.restype, gdi32.CreateCompatibleDC.argtypes = wintypes.HDC, [wintypes.HDC]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.SelectObject.restype, gdi32.SelectObject.argtypes = wintypes.HGDIOBJ, [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.BitBlt.argtypes = [wintypes.HDC] + [ctypes.c_int] * 4 + [wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT, ctypes.c_void_p,
                                ctypes.c_void_p, wintypes.UINT]
    gdi32.DeleteObject.argtypes, gdi32.DeleteDC.argtypes = [wintypes.HGDIOBJ], [wintypes.HDC]

    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    # The visible frame (GetWindowRect also counts the invisible resize border around dialogs)
    ctypes.WinDLL("dwmapi").DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r))  # EXTENDED_FRAME_BOUNDS
    m = 0   # just the panel itself (no background from behind it)
    x, y, w, h = r.left - m, r.top - m, r.right - r.left + 2 * m, r.bottom - r.top + 2 * m
    screen = user32.GetDC(None)
    mem = gdi32.CreateCompatibleDC(screen)
    bmp = gdi32.CreateCompatibleBitmap(screen, w, h)
    gdi32.SelectObject(mem, bmp)
    gdi32.BitBlt(mem, 0, 0, w, h, screen, x, y, 0x00CC0020)
    header = struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)  # top-down BGRA
    bits = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mem, bmp, 0, h, bits, header, 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem)
    user32.ReleaseDC(None, screen)

    raw = bytearray()
    for row in range(h):
        line = bits.raw[row * w * 4:(row + 1) * w * 4]
        raw += b"\0" + bytes(b for i in range(0, len(line), 4) for b in (line[i + 2], line[i + 1], line[i]))

    PNG_SIGNATURE = bytes([137, 80, 78, 71, 13, 10, 26, 10])

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    png = (PNG_SIGNATURE + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # same DPI mode as the real app
    saved = settings.load()
    settings.save({"level": 60, "tint": False, "tint_strength": "medium"})
    app = gammadim.GammaDimApp()
    try:
        app.apply()
        p = app.popup
        p.show()
        pump(0.5)
        screenshot(p.hwnd, os.path.join(ROOT, "build", "slider-panel-plain.png"))
        check("panel opens at saved 60%", app, 60)

        lay = p._layout()
        x0, x1, cy = lay["track"]
        thumb = p._level_to_x(60, lay)
        post(p.hwnd, WM_LBUTTONDOWN, 1, thumb, cy)
        target = p._level_to_x(25, lay)
        for i in range(1, 6):  # drag in steps, like a real mouse
            post(p.hwnd, WM_MOUSEMOVE, 1, thumb + (target - thumb) * i / 5, cy)
        check("dragging slider to 25% applies live", app, 25)
        post(p.hwnd, WM_LBUTTONUP, 0, target, cy)
        check("release keeps 25% and saves", app, 25)
        results.append(settings.load()["level"] == 25)
        print(f"[{'PASS' if results[-1] else 'FAIL'}] saved level = {settings.load()['level']}")

        post(p.hwnd, WM_LBUTTONDOWN, 1, target, cy)  # grab the thumb, drag past the left end -> floor
        post(p.hwnd, WM_MOUSEMOVE, 1, x0 - 50, cy)
        post(p.hwnd, WM_LBUTTONUP, 0, x0 - 50, cy)
        check("dragging past the left end stops at 10% floor", app, 10)

        post(p.hwnd, WM_LBUTTONDOWN, 1, p._level_to_x(80, lay), cy)  # click on the track
        post(p.hwnd, WM_LBUTTONUP, 0, p._level_to_x(80, lay), cy)
        check("click on track jumps to 80%", app, 80)

        post(p.hwnd, WM_MOUSEWHEEL, (-120 & 0xFFFF) << 16, 0, 0)
        check("mouse wheel down -> 75%", app, 75)
        post(p.hwnd, WM_KEYDOWN, VK_LEFT)
        check("Left arrow -> 74%", app, 74)
        post(p.hwnd, WM_KEYDOWN, VK_PRIOR)
        check("Page Up -> 84%", app, 84)

        l, t, r, b = lay["tint"]
        post(p.hwnd, WM_LBUTTONDOWN, 1, (l + r) / 2, (t + b) / 2)
        post(p.hwnd, WM_LBUTTONUP, 0, (l + r) / 2, (t + b) / 2)
        g, bl = gamma.TINT_STRENGTHS["medium"]
        check("Warm tint button -> on", app, 84, (84, round(84 * (1 - g), 1), round(84 * (1 - bl), 1)))
        pump(0.3)
        screenshot(p.hwnd, os.path.join(ROOT, "docs", "slider-panel.png"))

        l, t, r, b = lay["strength"]
        post(p.hwnd, WM_LBUTTONDOWN, 1, (l + r) / 2, (t + b) / 2)
        g, bl = gamma.TINT_STRENGTHS["high"]
        check("Strength button -> high", app, 84, (84, round(84 * (1 - g), 1), round(84 * (1 - bl), 1)))
    finally:
        app.shutdown()
        settings.save(saved)
    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
