"""
Test the tray menu's "Uninstall GammaDim..." flow without touching your real setup.

Settings folders and the startup-task name are pointed at throwaway copies, the
confirmation dialogs are answered automatically, and the admin-only 'below 50%'
step is skipped. Then it checks: screen back to normal, task gone, folders gone,
app closed. Your screen dims briefly during the test.

Run:  python tools/uninstall_test.py      (close any running GammaDim first)
"""
import ctypes
import os
import sys
import tempfile
import time
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import gamma     # noqa: E402
import settings  # noqa: E402

# ---- point everything at throwaway copies BEFORE the app module reads them
tmp = tempfile.mkdtemp(prefix="gammadim-uninstall-test-")
settings.CONFIG_DIR = os.path.join(tmp, "GammaDim")
settings.OLD_CONFIG_DIR = os.path.join(tmp, "Dimmer")
settings.CONFIG_FILE = os.path.join(settings.CONFIG_DIR, "settings.json")
settings.LOG_FILE = os.path.join(settings.CONFIG_DIR, "gammadim.log")
settings.TASK_NAME = "GammaDim UNINSTALL TEST (safe to delete)"
settings.OLD_TASK_NAME = "Dimmer UNINSTALL TEST (safe to delete)"
settings.extended_gamma_range_enabled = lambda: False  # skip the admin-prompt step

import gammadim  # noqa: E402
from win32 import user32  # noqa: E402

answers = []
_real_msgbox = user32.MessageBoxW


def fake_msgbox(hwnd, text, title, flags):
    answers.append(title)
    return 6  # IDYES for questions; ignored for plain messages


user32.MessageBoxW = fake_msgbox
user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
user32.IsWindow.argtypes = [wintypes.HWND]
results = []


def check(label, ok):
    results.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {label}")


def pump(seconds=0.3):
    msg, end = wintypes.MSG(), time.time() + seconds
    while time.time() < end:
        while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        time.sleep(0.01)


def main():
    # set up a "used" install: settings in both folders, a startup task, dimmed screen
    settings.save({"level": 40, "tint": True, "tint_strength": "high"})
    os.makedirs(settings.OLD_CONFIG_DIR, exist_ok=True)
    open(os.path.join(settings.OLD_CONFIG_DIR, "settings.json"), "w").write("{}")
    check("setup: throwaway startup task created", settings.set_startup(True) and settings.startup_enabled())

    app = gammadim.GammaDimApp()
    try:
        app.apply()
        dimmed = gamma.ramp_brightness(gamma.read_ramp(gamma.list_displays()[0]))
        check(f"setup: screen dimmed with tint {dimmed}", dimmed[0] < 50)

        app._uninstall()
        pump(0.5)

        rgb = [gamma.ramp_brightness(gamma.read_ramp(n)) for n in gamma.list_displays()]
        check(f"screen back to normal {rgb}", all(v == (100.0, 100.0, 100.0) for v in rgb))
        check("startup task removed", not settings.startup_enabled())
        check("settings folder deleted", not os.path.exists(settings.CONFIG_DIR))
        check("old 'Dimmer' settings folder deleted", not os.path.exists(settings.OLD_CONFIG_DIR))
        check("app window closed", not user32.IsWindow(app.hwnd))
        check(f"asked to confirm, then said done ({len(answers)} dialogs)", len(answers) == 2)
    finally:
        user32.MessageBoxW = _real_msgbox
        settings._schtasks("/Delete", "/TN", settings.TASK_NAME, "/F")  # in case a check failed
        gamma.restore_all()
        app.shutdown()
    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
