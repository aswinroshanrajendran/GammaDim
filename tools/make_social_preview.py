"""
Draw docs/social-preview.png (1280x640): the card shown when the GitHub repo or
website link is shared (WhatsApp, LinkedIn, Reddit, X...). Uses GDI+ through ctypes,
so it needs no extra packages. Upload it on GitHub too: repo Settings -> Social preview.

Run:  python tools/make_social_preview.py
"""
import ctypes
import os
import sys
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from win32 import gdiplus, GdiplusStartupInput  # noqa: E402

W, H = 1280, 640
P = ctypes.c_void_p


class RectF(ctypes.Structure):
    _fields_ = [("X", ctypes.c_float), ("Y", ctypes.c_float), ("Width", ctypes.c_float), ("Height", ctypes.c_float)]


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


PNG_ENCODER = GUID(0x557CF406, 0x1A04, 0x11D3, (ctypes.c_ubyte * 8)(0x9A, 0x73, 0x00, 0x00, 0xF8, 0x1E, 0xF3, 0x2E))


def check(status, what):
    if status:
        raise RuntimeError(f"GDI+ {what} failed with status {status}")


def brush(argb):
    b = P()
    check(gdiplus.GdipCreateSolidFill(ctypes.c_uint32(argb), ctypes.byref(b)), "brush")
    return b


def font(size, bold=False):
    fam, f = P(), P()
    check(gdiplus.GdipCreateFontFamilyFromName("Segoe UI", None, ctypes.byref(fam)), "font family")
    check(gdiplus.GdipCreateFont(fam, ctypes.c_float(size), 1 if bold else 0, 2, ctypes.byref(f)), "font")
    return f


def text(g, s, f, b, x, y, w, h):
    rect = RectF(x, y, w, h)
    check(gdiplus.GdipDrawString(g, s, -1, f, ctypes.byref(rect), None, b), "draw text")


def main():
    gdiplus.GdipCreateBitmapFromScan0.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, P, ctypes.POINTER(P)]
    gdiplus.GdipGetImageGraphicsContext.argtypes = [P, ctypes.POINTER(P)]
    gdiplus.GdipSetTextRenderingHint.argtypes = [P, ctypes.c_int]
    gdiplus.GdipCreateFontFamilyFromName.argtypes = [wintypes.LPCWSTR, P, ctypes.POINTER(P)]
    gdiplus.GdipCreateFont.argtypes = [P, ctypes.c_float, ctypes.c_int, ctypes.c_int, ctypes.POINTER(P)]
    gdiplus.GdipDrawString.argtypes = [P, wintypes.LPCWSTR, ctypes.c_int, P, ctypes.POINTER(RectF), P, P]
    gdiplus.GdipLoadImageFromFile.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(P)]
    gdiplus.GdipGetImageWidth.argtypes = [P, ctypes.POINTER(ctypes.c_uint)]
    gdiplus.GdipGetImageHeight.argtypes = [P, ctypes.POINTER(ctypes.c_uint)]
    gdiplus.GdipDrawImageRect.argtypes = [P, P, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float]
    gdiplus.GdipSaveImageToFile.argtypes = [P, wintypes.LPCWSTR, ctypes.POINTER(GUID), P]
    gdiplus.GdipDisposeImage.argtypes = [P]
    gdiplus.GdipCreateLineBrushI = gdiplus.GdipCreateLineBrushI

    token = ctypes.c_size_t()
    gdiplus.GdiplusStartup(ctypes.byref(token), ctypes.byref(GdiplusStartupInput(GdiplusVersion=1)), None)

    bmp, g = P(), P()
    check(gdiplus.GdipCreateBitmapFromScan0(W, H, 0, 0x26200A, None, ctypes.byref(bmp)), "bitmap")  # 32bpp ARGB
    check(gdiplus.GdipGetImageGraphicsContext(bmp, ctypes.byref(g)), "graphics")
    gdiplus.GdipSetSmoothingMode(g, 4)
    gdiplus.GdipSetTextRenderingHint(g, 4)  # anti-aliased text

    # background: dark, getting darker to the right (a visual "dimming" gradient in bands)
    for i in range(64):
        shade = int(40 - 30 * i / 63)
        b = brush(0xFF000000 | (shade << 16) | (shade << 8) | (shade + 4))
        gdiplus.GdipFillRectangle(g, b, ctypes.c_float(i * W / 64), 0.0, ctypes.c_float(W / 64 + 1), ctypes.c_float(H))
        gdiplus.GdipDeleteBrush(b)

    accent = brush(0xFF4CC2FF)
    white = brush(0xFFF5F5F5)
    grey = brush(0xFFB8B8B8)
    gdiplus.GdipFillRectangle(g, accent, 80.0, 92.0, 64.0, 6.0)
    text(g, "GammaDim", font(84, bold=True), white, 72, 110, 1100, 120)
    text(g, "Flicker-free screen dimmer for Windows", font(40), white, 76, 228, 1100, 70)
    text(g, "Darker than the lowest brightness  ·  No overlay, no flicker\n"
            "Warm tint  ·  Hotkeys  ·  Every monitor  ·  Free & open source",
         font(27), grey, 78, 300, 760, 110)

    shot = P()
    path = os.path.join(ROOT, "docs", "slider-panel.png")
    check(gdiplus.GdipLoadImageFromFile(path, ctypes.byref(shot)), "load screenshot")
    w, h = ctypes.c_uint(), ctypes.c_uint()
    gdiplus.GdipGetImageWidth(shot, ctypes.byref(w))
    gdiplus.GdipGetImageHeight(shot, ctypes.byref(h))
    target_w = 560.0
    target_h = target_w * h.value / w.value
    gdiplus.GdipDrawImageRect(g, shot, 640.0, ctypes.c_float(H - target_h - 70), target_w, ctypes.c_float(target_h))
    gdiplus.GdipDisposeImage(shot)

    text(g, "github.com/aswinroshanrajendran/GammaDim", font(24), grey, 78, H - 92, 600, 40)

    out = os.path.join(ROOT, "docs", "social-preview.png")
    check(gdiplus.GdipSaveImageToFile(bmp, out, ctypes.byref(PNG_ENCODER), None), "save png")
    for b in (accent, white, grey):
        gdiplus.GdipDeleteBrush(b)
    gdiplus.GdipDeleteGraphics(g)
    gdiplus.GdipDisposeImage(bmp)
    print("Wrote", out)


if __name__ == "__main__":
    main()
