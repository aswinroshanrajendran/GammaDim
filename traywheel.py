"""
"Scroll to dim": roll the mouse wheel over the tray icon to change brightness.

Windows tells a tray app when the pointer moves over its icon, but it never
passes on the mouse wheel. So while - and only while - the pointer is on our
icon, we listen to the wheel with a low-level mouse hook. A short timer notices
when the pointer leaves the icon and removes the hook again. The rest of the
time nothing extra runs, so the app still uses 0% CPU when idle.

The hook only looks at wheel events that happen over the icon; it swallows
those (so nothing else scrolls) and passes every other mouse event straight on.
"""
import ctypes
from ctypes import wintypes

from win32 import *  # noqa: F401,F403 - Win32 constants/structures (see win32.py)

NOTCH = 120              # wheel delta of one "click" of a normal mouse wheel
LEAVE_CHECK_MS = 150     # how often to check the pointer is still on the icon
TIMER_HOVER = 3          # timer id (must not clash with the app's other timers)
WM_TRAY_WHEEL = WM_APP + 2  # posted to the app window: wparam = notches, lparam = 1 up / 0 down


def _inside(rect, pt):
    return rect.left <= pt.x < rect.right and rect.top <= pt.y < rect.bottom


class TrayWheel:
    def __init__(self, hwnd, icon_id):
        self.hwnd, self.icon_id = hwnd, icon_id
        self.hook = None
        self.rect = None       # where the icon is on screen while we listen
        self.remainder = 0     # touchpads send small deltas: add them up to whole notches
        self._proc = HOOKPROC(self._hook_proc)  # keep a reference: ctypes callback

    @property
    def listening(self):
        return bool(self.hook)

    # ------------------------------------------------------------ icon position
    def icon_rect(self):
        """Screen rectangle of our tray icon, or None if Windows can't tell us."""
        ident = NOTIFYICONIDENTIFIER(cbSize=ctypes.sizeof(NOTIFYICONIDENTIFIER),
                                     hWnd=self.hwnd, uID=self.icon_id)
        rc = wintypes.RECT()
        if shell32.Shell_NotifyIconGetRect(ctypes.byref(ident), ctypes.byref(rc)) == 0 and rc.right > rc.left:
            return rc
        return None

    def _rect_around_cursor(self):
        """Fallback when Windows won't give the icon's position: a small box around the pointer."""
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        half = user32.GetSystemMetrics(SM_CXSMICON)  # about one icon in every direction
        return wintypes.RECT(pt.x - half, pt.y - half, pt.x + half, pt.y + half)

    # ------------------------------------------------------------ start / stop
    def on_hover(self):
        """The tray told us the pointer is over the icon: start listening to the wheel."""
        if self.hook:
            return
        self.rect = self.icon_rect() or self._rect_around_cursor()
        self.remainder = 0
        self.hook = user32.SetWindowsHookExW(WH_MOUSE_LL, self._proc, kernel32.GetModuleHandleW(None), 0)
        if self.hook:
            user32.SetTimer(self.hwnd, TIMER_HOVER, LEAVE_CHECK_MS, None)

    def on_timer(self):
        """Every 150 ms while listening: stop as soon as the pointer has left the icon."""
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        rect = self.icon_rect() or self.rect  # the icon can move (taskbar resized, icons added)
        if rect is None or not _inside(rect, pt):
            self.stop()
        else:
            self.rect = rect

    def stop(self):
        user32.KillTimer(self.hwnd, TIMER_HOVER)
        if self.hook:
            user32.UnhookWindowsHookEx(self.hook)
        self.hook = None
        self.remainder = 0

    # ------------------------------------------------------------ the hook
    def _hook_proc(self, code, wparam, lparam):
        # Keep this quick: Windows waits for it on every mouse event. The actual
        # brightness change happens later, in the app's normal message handling.
        try:
            if code == HC_ACTION and wparam == WM_MOUSEWHEEL and self.rect is not None:
                info = ctypes.cast(lparam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                if _inside(self.rect, info.pt):
                    self.remainder += ctypes.c_short((info.mouseData >> 16) & 0xFFFF).value
                    notches = int(self.remainder / NOTCH)  # rounds toward zero
                    if notches:
                        self.remainder -= notches * NOTCH
                        user32.PostMessageW(self.hwnd, WM_TRAY_WHEEL, abs(notches), 1 if notches > 0 else 0)
                    return 1  # handled: don't scroll whatever is under the taskbar
        except Exception:
            pass  # never let an error here block the mouse
        return user32.CallNextHookEx(self.hook, code, wparam, lparam)
