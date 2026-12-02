"""
Draws the tray icon in code (no image files needed).

The icon is a round "gauge": the circle fills from the bottom up to the current
brightness level. It is white normally and amber when the warm tint is on.
`write_ico_file` saves the same artwork as a .ico for the .exe (used by build.py).
"""
import ctypes
import struct

from win32 import user32


def _pixels(size, level, warm):
    """Return BGRA bytes, rows top-to-bottom, for a size x size icon."""
    ring = (255, 196, 90) if warm else (235, 235, 235)   # RGB
    fill = (255, 170, 60) if warm else (255, 255, 255)
    c = (size - 1) / 2
    radius = size * 0.46
    width = max(1.0, size / 14)                         # ring thickness
    fill_top = (c + radius) - 2 * radius * level        # y above which the disc is empty
    ss = 4                                              # 4x4 supersampling = smooth edges
    out = bytearray()
    for y in range(size):
        for x in range(size):
            ring_hits = fill_hits = 0
            for sy in range(ss):
                for sx in range(ss):
                    px, py = x + (sx + 0.5) / ss - 0.5, y + (sy + 0.5) / ss - 0.5
                    d = ((px - c) ** 2 + (py - c) ** 2) ** 0.5
                    if radius - width <= d <= radius:
                        ring_hits += 1
                    elif d < radius - width and py >= fill_top:
                        fill_hits += 1
            n = ss * ss
            a_ring, a_fill = ring_hits / n, fill_hits / n
            alpha = a_ring + a_fill
            if alpha == 0:
                out += b"\0\0\0\0"
                continue
            r = (ring[0] * a_ring + fill[0] * a_fill) / alpha
            g = (ring[1] * a_ring + fill[1] * a_fill) / alpha
            b = (ring[2] * a_ring + fill[2] * a_fill) / alpha
            out += bytes((int(b), int(g), int(r), int(min(1, alpha) * 255)))
    return bytes(out)


def _dib(size, level, warm):
    """Icon image in the format Windows icons use: BITMAPINFOHEADER + bottom-up BGRA + AND mask."""
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
    rows = _pixels(size, level, warm)
    stride = size * 4
    bottom_up = b"".join(rows[y * stride:(y + 1) * stride] for y in reversed(range(size)))
    mask = b"\0" * (((size + 31) // 32) * 4 * size)     # all-zero mask: alpha channel decides
    return header + bottom_up + mask


def make_hicon(level, warm):
    """Create a Windows icon handle sized for the tray at the current DPI."""
    size = user32.GetSystemMetrics(49) or 16             # SM_CXSMICON
    data = _dib(size, level, warm)
    buf = ctypes.create_string_buffer(data, len(data))
    return user32.CreateIconFromResourceEx(buf, len(data), True, 0x00030000, size, size, 0)


def write_ico_file(path, level=0.6, warm=False):
    """Write a multi-size .ico file (16..256 px) for the executable."""
    sizes = (16, 24, 32, 48, 64, 128, 256)
    images = [_dib(s, level, warm) for s in sizes]
    offset = 6 + 16 * len(sizes)
    out = struct.pack("<HHH", 0, 1, len(sizes))
    for s, img in zip(sizes, images):
        out += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(img), offset)
        offset += len(img)
    with open(path, "wb") as f:
        f.write(out + b"".join(images))
