"""
Driver-level dimming through the display gamma ramp (SetDeviceGammaRamp).

The gamma ramp is a lookup table that the graphics driver applies to every
pixel as it is sent to the panel. Scaling it down dims *everything* on that
display, with no overlay window, so nothing flickers when windows change.

Windows only accepts ramps that stay "close" to normal unless the registry
value GdiIcmGammaRange = 256 is set (the default limit is typically 50%).
`apply_to_display` handles that: if Windows refuses the requested ramp it
raises the brightness floor in 1% steps until Windows accepts it, and reports
the brightness that was actually applied.
"""
import ctypes

from win32 import (gdi32, user32, DISPLAY_DEVICEW, DISPLAY_DEVICE_ATTACHED_TO_DESKTOP, GammaRamp)

# Warm-tint strength presets: how much green and blue are reduced (0..1).
# Red is left alone, so the screen shifts toward an amber evening colour.
TINT_STRENGTHS = {
    "low":    (0.08, 0.25),
    "medium": (0.15, 0.42),
    "high":   (0.22, 0.58),
}


def list_displays():
    """Return device names (e.g. '\\\\.\\DISPLAY1') of all displays attached to the desktop."""
    names, i = [], 0
    while True:
        dd = DISPLAY_DEVICEW(cb=ctypes.sizeof(DISPLAY_DEVICEW))
        if not user32.EnumDisplayDevicesW(None, i, ctypes.byref(dd), 0):
            return names
        if dd.StateFlags & DISPLAY_DEVICE_ATTACHED_TO_DESKTOP:
            names.append(dd.DeviceName)
        i += 1


def channel_multipliers(level, tint_on, tint_strength):
    """Brightness multiplier for (red, green, blue), each 0..1."""
    g_cut, b_cut = TINT_STRENGTHS.get(tint_strength, TINT_STRENGTHS["medium"]) if tint_on else (0.0, 0.0)
    return (level, level * (1 - g_cut), level * (1 - b_cut))


def build_ramp(mults):
    """Linear ramp: entry i = i * 257 * multiplier (257 maps 0..255 onto 0..65535)."""
    ramp = GammaRamp()
    for ch, m in enumerate(mults):
        row = ramp[ch]
        for i in range(256):
            row[i] = min(65535, int(i * 257 * m))
    return ramp


def ramps_equal(a, b, tolerance=2):
    """True if two ramps match (small tolerance in case a driver rounds values)."""
    for ch in range(3):
        ra, rb = a[ch], b[ch]
        for i in range(0, 256, 5):  # sampling every 5th entry is plenty to detect a reset
            if abs(ra[i] - rb[i]) > tolerance:
                return False
    return abs(a[0][255] - b[0][255]) <= tolerance


class _DisplayDC:
    """Context manager that opens a device context for one display."""

    def __init__(self, name):
        self.name, self.hdc = name, None

    def __enter__(self):
        self.hdc = gdi32.CreateDCW(None, self.name, None, None)
        return self.hdc

    def __exit__(self, *exc):
        if self.hdc:
            gdi32.DeleteDC(self.hdc)


def read_ramp(name):
    """Read the current gamma ramp of one display (None if it can't be read)."""
    ramp = GammaRamp()
    with _DisplayDC(name) as hdc:
        if hdc and gdi32.GetDeviceGammaRamp(hdc, ctypes.byref(ramp)):
            return ramp
    return None


def set_ramp(name, ramp):
    """Write a ramp to one display. Returns True if Windows/driver accepted it."""
    with _DisplayDC(name) as hdc:
        return bool(hdc and gdi32.SetDeviceGammaRamp(hdc, ctypes.byref(ramp)))


def apply_to_display(name, level, tint_on, tint_strength):
    """
    Apply the dim + tint to one display.

    Returns (ramp_that_was_applied, effective_level) or (None, None) on failure.
    If Windows rejects the ramp (its safety limit), each channel's multiplier is
    raised to at least `floor` in 1% steps until it is accepted, so the user gets
    the darkest result Windows allows instead of nothing.
    """
    mults = channel_multipliers(level, tint_on, tint_strength)
    ramp = build_ramp(mults)
    if set_ramp(name, ramp):
        return ramp, level

    floor = min(mults)
    while floor < 1.0:
        floor = round(floor + 0.01, 2)
        clamped = tuple(max(m, floor) for m in mults)
        ramp = build_ramp(clamped)
        if set_ramp(name, ramp):
            return ramp, max(level, floor)
    return None, None


def restore_all():
    """Put every display back to a normal (identity) ramp. Safe to call any time."""
    identity = build_ramp((1.0, 1.0, 1.0))
    for name in list_displays():
        try:
            set_ramp(name, identity)
        except Exception:
            pass


def ramp_brightness(ramp):
    """Approximate per-channel brightness of a ramp as percentages (used in tests/logs)."""
    return tuple(round(ramp[ch][255] / 65535 * 100, 1) for ch in range(3))
