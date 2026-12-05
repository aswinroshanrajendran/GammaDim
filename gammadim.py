"""
GammaDim - dims the whole screen below Windows' minimum brightness using the
graphics driver's gamma ramp (no overlay window, so no flicker).

    Tray icon, left click           : brightness slider panel (+ warm tint / strength buttons)
    Tray icon, right click          : presets, warm tint, start with Windows, quit
    Mouse wheel over the tray icon  : brighter / dimmer in 5% steps ("Scroll to dim")
    Schedule button / menu item     : change brightness / tint automatically at set times
    Ctrl+Alt+Up / Ctrl+Alt+Down     : brighter / dimmer in 5% steps
    Ctrl+Alt+T                      : warm tint on/off
    Ctrl+Alt+0                      : back to normal instantly (100%, no tint)

How it stays light: the app is a hidden window that sleeps in GetMessage()
until something happens (a hotkey, a tray click, a display change). A timer
wakes it every 2 s to check the gamma ramp is still ours and re-apply it if a
game, resolution change or driver reset replaced it.

How it never leaves you with a dark screen:
  * normal exit, Windows shutdown/log-off and Python errors all restore gamma;
  * a tiny watchdog process waits (0% CPU) for this process to end - however
    it ends, even if killed from Task Manager - and then restores gamma.
"""
import ctypes
import os
import subprocess
import sys
import threading
import time
import traceback
from ctypes import wintypes

import datetime as dt

import gamma
import icon
import popup
import schedule
import schedulepanel
import settings
import traywheel
import version
from win32 import *  # noqa: F401,F403 - Win32 constants/structures (see win32.py)

# ------------------------------------------------------------------ tuning
PRESETS = (100, 80, 60, 40, 30, 20)   # tray menu levels (%)
MIN_LEVEL = 10                        # safety floor: never darker than this
STEP = 5                              # hotkey step (%)
WATCH_INTERVAL_MS = 2000              # how often to check the gamma wasn't reset
TIP_PREFIX = "GammaDim"

# hotkey ids
HK_UP, HK_DOWN, HK_TINT, HK_RESET = 1, 2, 3, 4
# timer ids
TIMER_WATCH, TIMER_REAPPLY_SOON = 1, 2   # (traywheel.TIMER_HOVER = 3)
TIMER_FADE = 4                          # a scheduled change fading in, 1% per tick
# menu command ids
CMD_LEVEL = 1000          # CMD_LEVEL + percent
CMD_TINT = 2000
CMD_TINT_STRENGTH = 2100  # + index into TINT_ORDER
CMD_STARTUP = 3000
CMD_RESET = 3001
CMD_DARKER = 3002
CMD_HELP = 3003
CMD_UNINSTALL = 3004
CMD_SCROLL = 3005
CMD_SCHEDULE = 3006
CMD_QUIT = 3999
TINT_ORDER = ("low", "medium", "high")
WM_TRAY = WM_APP + 1


_logging_enabled = True  # switched off during uninstall so the settings folder isn't re-created


def log(msg):
    """Append one line to %APPDATA%\\GammaDim\\gammadim.log (kept under ~200 KB)."""
    if not _logging_enabled:
        return
    try:
        os.makedirs(settings.CONFIG_DIR, exist_ok=True)
        if os.path.exists(settings.LOG_FILE) and os.path.getsize(settings.LOG_FILE) > 200_000:
            os.replace(settings.LOG_FILE, settings.LOG_FILE + ".old")
        with open(settings.LOG_FILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


# ============================================================== watchdog
def run_watchdog(parent_pid):
    """Wait for the main process to exit (any way at all), then restore normal gamma."""
    handle = kernel32.OpenProcess(SYNCHRONIZE, False, parent_pid)
    if handle:
        kernel32.WaitForSingleObject(handle, INFINITE)   # sleeps, uses no CPU
        kernel32.CloseHandle(handle)
    gamma.restore_all()


def start_watchdog():
    """Launch a copy of ourselves in watchdog mode, hidden, tied to this process id."""
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--watchdog", str(os.getpid())]
    else:
        cmd = [sys.executable, os.path.abspath(__file__), "--watchdog", str(os.getpid())]
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")  # own temp dir in the .exe build
    flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    # The .exe runs inside a Windows "job" that is killed as a whole; break away from it
    # so the watchdog survives the main process being killed. Fall back if not allowed.
    for extra in (subprocess.CREATE_BREAKAWAY_FROM_JOB, 0):
        try:
            subprocess.Popen(cmd, env=env, close_fds=True, creationflags=flags | extra)
            return
        except OSError as e:
            err = e
    log(f"watchdog failed to start: {err}")


# ============================================================== the app
class GammaDimApp:
    def __init__(self):
        self.cfg = settings.load()
        self.cfg["level"] = max(MIN_LEVEL, min(100, int(self.cfg["level"])))
        self.cfg["schedule"] = schedule.normalize(self.cfg["schedule"])
        self.fade_target = None    # level a scheduled change is fading towards, or None
        self.applied = {}          # display name -> ramp we set (to detect resets)
        self.known_displays = []   # displays seen at the last apply()
        self.effective_level = self.cfg["level"]
        self.limit_warned = False
        self.startup_on = False    # 'Start with Windows' state (checked once, not on every menu open)
        self.hicon = None
        # Set before the window exists: CreateWindowEx already sends messages to _on_message.
        self.msg_taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
        self._wndproc = WNDPROC(self._on_message)  # keep a reference: ctypes callback
        self.hwnd = self._create_window()
        self.wheel = traywheel.TrayWheel(self.hwnd, 1)  # "Scroll to dim" on the tray icon (uID 1)
        self.popup = popup.SliderPopup(self)  # the slider panel (left-click on the tray icon)
        self.schedule_panel = schedulepanel.SchedulePanel(self)  # opened from the panel or the menu

    # ---------------------------------------------------------- window
    def _create_window(self):
        hinst = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSW(lpfnWndProc=self._wndproc, hInstance=hinst, lpszClassName="GammaDimWindow")
        user32.RegisterClassW(ctypes.byref(wc))
        # A normal (never shown) top-level window, so we also receive broadcasts
        # like WM_DISPLAYCHANGE and WM_QUERYENDSESSION.
        return user32.CreateWindowExW(0, wc.lpszClassName, "GammaDim", 0, 0, 0, 0, 0, None, None, hinst, None)

    def run(self):
        self._register_hotkeys()
        self._tray(NIM_ADD)
        if wtsapi32:
            wtsapi32.WTSRegisterSessionNotification(self.hwnd, NOTIFY_FOR_THIS_SESSION)
        self.apply()
        self.check_schedule()  # apply the rule that should be active now (e.g. after a restart)
        user32.SetTimer(self.hwnd, TIMER_WATCH, WATCH_INTERVAL_MS, None)
        # Task Scheduler housekeeping runs in the background (it starts schtasks.exe a few
        # times), so hotkeys and the tray respond immediately after start-up.
        threading.Thread(target=self._startup_housekeeping, daemon=True).start()

        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _startup_housekeeping(self):
        """Background thread: update the logon task, then note whether it's on."""
        try:
            if getattr(sys, "frozen", False):
                # Move an old registry Run entry / old 'Dimmer' task to the GammaDim logon
                # task, and keep the task pointing at wherever GammaDim.exe lives now.
                if not settings.migrate_startup():
                    log("could not update the start-with-Windows task")
            self.startup_on = settings.startup_enabled()  # a plain bool: safe to set from this thread
            log(f"started; level={self.cfg['level']} tint={self.cfg['tint']} "
                f"start_with_windows={self.startup_on} autostart={settings.AUTOSTART_ARG in sys.argv}")
        except Exception:
            log("startup housekeeping failed:\n" + traceback.format_exc())

    def shutdown(self):
        """Restore gamma and remove the tray icon / hotkeys."""
        self.wheel.stop()
        gamma.restore_all()
        self.applied.clear()
        for hk in (HK_UP, HK_DOWN, HK_TINT, HK_RESET):
            user32.UnregisterHotKey(self.hwnd, hk)
        self._tray(NIM_DELETE)
        log("stopped; gamma restored")

    # ---------------------------------------------------------- dimming
    @property
    def active(self):
        """True when we are changing the screen at all (otherwise we leave gamma alone)."""
        return self.cfg["level"] < 100 or self.cfg["tint"]

    def apply(self, update_tray=True):
        """Apply the current level + tint to every display."""
        self.applied.clear()
        self.known_displays = gamma.list_displays()
        if not self.active:
            gamma.restore_all()
            self.effective_level = 100
        else:
            effective = []
            for name in self.known_displays:
                ramp, eff = gamma.apply_to_display(name, self.cfg["level"] / 100,
                                                   self.cfg["tint"], self.cfg["tint_strength"])
                if ramp is None:
                    log(f"{name}: gamma ramp rejected at every level")
                    continue
                self.applied[name] = ramp
                effective.append(round(eff * 100))
            self.effective_level = max(effective) if effective else 100
            if self.effective_level > self.cfg["level"] and not self.limit_warned:
                self.limit_warned = True
                self._balloon("Windows is limiting the dim",
                              f"Windows won't go darker than {self.effective_level}% by default. "
                              "Right-click the icon and choose 'Allow dimming below 50%'.")
        if update_tray:
            self._update_tray()

    def check_still_applied(self):
        """Timer tick: re-apply if something (game, driver, mode change) reset the gamma."""
        if not self.active:
            return
        if gamma.list_displays() != self.known_displays:
            log("display list changed; re-applying")
            self.apply()
            return
        for name, ramp in self.applied.items():
            current = gamma.read_ramp(name)
            if current is not None and not gamma.ramps_equal(current, ramp):
                log(f"{name}: gamma was reset by something else; re-applying")
                self.apply()
                return

    # ---------------------------------------------------------- schedule
    def check_schedule(self, now=None):
        """Every 2 s (and at start-up): apply a rule whose time has come since the last one."""
        if not self.cfg["schedule_on"]:
            return
        now = now or dt.datetime.now()
        due = schedule.due(self.cfg["schedule"], now, self.cfg["schedule_last"])
        if not due:
            return
        rule, key, fade = due
        self.cfg["schedule_last"] = key   # fire once: a later manual change is left alone
        log(f"schedule: {key} -> {rule['level']}% tint={rule['tint']} ({'fade' if fade else 'catch-up'})")
        self._stop_fade()
        self.cfg["tint"] = rule["tint"]
        if fade and rule["level"] != self.cfg["level"]:
            self.fade_target = rule["level"]
            interval = max(30, schedule.FADE_SECONDS * 1000 // abs(rule["level"] - self.cfg["level"]))
            user32.SetTimer(self.hwnd, TIMER_FADE, interval, None)
            self._changed()   # tint now; the level follows 1% per tick
        else:
            self.cfg["level"] = rule["level"]
            self._changed()

    def _fade_step(self):
        if self.fade_target is None:
            self._stop_fade()
            return
        diff = self.fade_target - self.cfg["level"]
        self.cfg["level"] += (diff > 0) - (diff < 0)
        if self.cfg["level"] == self.fade_target:
            self._stop_fade()
            self._changed()   # final step: update the icon and save
        else:
            self.apply()
            self.popup.refresh()

    def _stop_fade(self):
        if self.fade_target is not None:
            self.fade_target = None
            user32.KillTimer(self.hwnd, TIMER_FADE)

    def open_schedule(self, anchor=None):
        """Schedule button in the slider panel, or Schedule... in the menu."""
        self.popup.hide()
        self.schedule_panel.show(anchor)

    def update_schedule(self, on, rules):
        """Called by the Schedule panel on every edit: save, and apply the rule that's active now."""
        self.cfg["schedule_on"], self.cfg["schedule"] = on, schedule.normalize(rules)
        self.cfg["schedule_last"] = ""
        settings.save(self.cfg)
        log(f"schedule changed: on={on} rules={self.cfg['schedule']}")
        self.check_schedule()
        self.popup.refresh()

    schedule_on = property(lambda self: self.cfg["schedule_on"])
    schedule_rules = property(lambda self: self.cfg["schedule"])

    def _schedule_menu_text(self):
        if not self.cfg["schedule_on"]:
            return "Schedule..."
        rule, at = schedule.next_change(self.cfg["schedule"], dt.datetime.now())
        if rule is None:
            return "Schedule..."
        return f"Schedule...  (next: {schedulepanel.display_time(rule['time'])}\u2192 {rule['level']}%)"

    def step_level(self, steps):
        """Move by whole 5% steps (hotkeys and the mouse wheel): +1 brighter, -1 dimmer."""
        if steps > 0:
            # step up from what is actually showing, so a Windows-limited level responds at once
            self.set_level((max(self.cfg["level"], self.effective_level) // STEP + steps) * STEP)
        elif steps < 0:
            self.set_level(-(-self.cfg["level"] // STEP) * STEP + steps * STEP)

    def set_level(self, level):
        self._stop_fade()   # anything you do by hand wins over a fading scheduled change
        self.cfg["level"] = max(MIN_LEVEL, min(100, int(level)))
        self._changed()

    def preview_level(self, level):
        """While dragging the slider: change the gamma live, but don't redraw the icon or save yet."""
        self._stop_fade()
        self.cfg["level"] = max(MIN_LEVEL, min(100, int(level)))
        self.apply(update_tray=False)

    def commit_level(self):
        """Slider released: update the tray icon and save the level."""
        self._changed()

    def cycle_strength(self):
        """Low -> Medium -> High -> Low (and make sure the tint is on)."""
        self._stop_fade()
        i = TINT_ORDER.index(self.cfg["tint_strength"]) if self.cfg["tint_strength"] in TINT_ORDER else 0
        self.cfg["tint_strength"] = TINT_ORDER[(i + 1) % len(TINT_ORDER)]
        self.cfg["tint"] = True
        self._changed()

    def toggle_tint(self):
        self._stop_fade()
        self.cfg["tint"] = not self.cfg["tint"]
        self._changed()

    def reset(self):
        self._stop_fade()
        self.cfg["level"], self.cfg["tint"] = 100, False
        self._changed()

    def _changed(self):
        self.apply()
        settings.save(self.cfg)
        self.popup.refresh()

    # values the slider panel reads
    level = property(lambda self: self.cfg["level"])
    tint = property(lambda self: self.cfg["tint"])
    tint_strength = property(lambda self: self.cfg["tint_strength"])
    min_level = MIN_LEVEL

    @staticmethod
    def log_error(text):
        log(text)

    # ---------------------------------------------------------- hotkeys
    def _register_hotkeys(self):
        keys = {HK_UP: VK_UP, HK_DOWN: VK_DOWN, HK_TINT: VK_T, HK_RESET: VK_0}
        failed = []
        for hk_id, vk in keys.items():
            if not user32.RegisterHotKey(self.hwnd, hk_id, MOD_CONTROL | MOD_ALT, vk):
                failed.append(hk_id)
        if failed:
            names = {HK_UP: "Ctrl+Alt+Up", HK_DOWN: "Ctrl+Alt+Down", HK_TINT: "Ctrl+Alt+T", HK_RESET: "Ctrl+Alt+0"}
            text = ", ".join(names[i] for i in failed)
            log(f"hotkeys already in use by another app: {text}")
            self._balloon("Some hotkeys are unavailable", f"Already used by another app: {text}")

    def _on_hotkey(self, hk_id):
        if hk_id == HK_UP:
            self.step_level(1)
        elif hk_id == HK_DOWN:
            self.step_level(-1)
        elif hk_id == HK_TINT:
            self.toggle_tint()
        elif hk_id == HK_RESET:
            self.reset()

    # ---------------------------------------------------------- tray
    def _tooltip(self):
        text = f"{TIP_PREFIX}: {self.cfg['level']}%"
        if self.effective_level > self.cfg["level"]:
            text += f" (Windows limit: {self.effective_level}%)"
        if self.cfg["tint"]:
            text += f" · warm ({self.cfg['tint_strength']})"
        return text

    def _nid(self):
        nid = NOTIFYICONDATAW(cbSize=ctypes.sizeof(NOTIFYICONDATAW), hWnd=self.hwnd, uID=1)
        return nid

    def _tray(self, action):
        nid = self._nid()
        if action == NIM_ADD:
            self._refresh_icon()
            nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
            nid.uCallbackMessage = WM_TRAY
            nid.hIcon = self.hicon
            nid.szTip = self._tooltip()
        shell32.Shell_NotifyIconW(action, ctypes.byref(nid))

    def _refresh_icon(self):
        old = self.hicon
        self.hicon = icon.make_hicon(self.cfg["level"] / 100, self.cfg["tint"])
        if old:
            user32.DestroyIcon(old)

    def _update_tray(self):
        self._refresh_icon()
        nid = self._nid()
        nid.uFlags = NIF_ICON | NIF_TIP
        nid.hIcon = self.hicon
        nid.szTip = self._tooltip()
        shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

    def _balloon(self, title, text):
        nid = self._nid()
        nid.uFlags = NIF_INFO
        nid.szInfoTitle, nid.szInfo, nid.dwInfoFlags = title[:63], text[:255], NIIF_INFO
        shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

    def _show_menu(self):
        menu = user32.CreatePopupMenu()
        tint_menu = user32.CreatePopupMenu()
        try:
            add = user32.AppendMenuW
            header = f"Brightness: {self.cfg['level']}%"
            if self.effective_level > self.cfg["level"]:
                header += f"  (Windows limit {self.effective_level}%)"
            add(menu, MF_STRING | MF_GRAYED, 0, header)
            add(menu, MF_SEPARATOR, 0, None)
            levels = sorted(set(PRESETS) | {self.cfg["level"]}, reverse=True)
            for pct in levels:
                flags = MF_STRING | MFT_RADIOCHECK | (MF_CHECKED if pct == self.cfg["level"] else 0)
                label = "100%  (normal)" if pct == 100 else f"{pct}%"
                add(menu, flags, CMD_LEVEL + pct, label)
            add(menu, MF_SEPARATOR, 0, None)
            add(menu, MF_STRING | (MF_CHECKED if self.cfg["tint"] else 0), CMD_TINT, "Warm tint\tCtrl+Alt+T")
            for i, name in enumerate(TINT_ORDER):
                flags = MF_STRING | MFT_RADIOCHECK | (MF_CHECKED if name == self.cfg["tint_strength"] else 0)
                add(tint_menu, flags, CMD_TINT_STRENGTH + i, name.capitalize())
            add(menu, MF_POPUP, tint_menu, "Tint strength")
            add(menu, MF_SEPARATOR, 0, None)
            add(menu, MF_STRING, CMD_RESET, "Reset to normal\tCtrl+Alt+0")
            add(menu, MF_STRING | (MF_CHECKED if self.startup_on else 0), CMD_STARTUP,
                "Start with Windows")
            add(menu, MF_STRING | (MF_CHECKED if self.cfg["schedule_on"] else 0), CMD_SCHEDULE,
                self._schedule_menu_text())
            add(menu, MF_STRING | (MF_CHECKED if self.cfg["scroll_to_dim"] else 0), CMD_SCROLL,
                "Scroll on icon to change brightness")
            darker = settings.extended_gamma_range_enabled()
            add(menu, MF_STRING | (MF_CHECKED if darker else 0), CMD_DARKER,
                "Allow dimming below 50% (admin, restart)")
            add(menu, MF_SEPARATOR, 0, None)
            add(menu, MF_STRING, CMD_HELP, f"Help && updates (GammaDim {version.VERSION})")
            add(menu, MF_STRING, CMD_UNINSTALL, "Uninstall GammaDim...")
            add(menu, MF_STRING, CMD_QUIT, "Quit (restores normal screen)")

            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.SetForegroundWindow(self.hwnd)  # required so the menu closes when clicking away
            cmd = user32.TrackPopupMenu(menu, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY,
                                        pt.x, pt.y, 0, self.hwnd, None)
        finally:
            user32.DestroyMenu(menu)  # also destroys the attached submenu
        if cmd:
            self._on_command(cmd)

    def _on_command(self, cmd):
        if CMD_LEVEL <= cmd <= CMD_LEVEL + 100:
            self.set_level(cmd - CMD_LEVEL)
        elif cmd == CMD_TINT:
            self.toggle_tint()
        elif CMD_TINT_STRENGTH <= cmd < CMD_TINT_STRENGTH + len(TINT_ORDER):
            self.cfg["tint_strength"] = TINT_ORDER[cmd - CMD_TINT_STRENGTH]
            self.cfg["tint"] = True  # picking a strength implies you want the tint on
            self._changed()
        elif cmd == CMD_RESET:
            self.reset()
        elif cmd == CMD_STARTUP:
            want = not self.startup_on
            if settings.set_startup(want):
                self.startup_on = want
                log(f"start with Windows set to {want}")
            else:
                self._balloon("Couldn't change Start with Windows",
                              "Task Scheduler refused the change. See gammadim.log for details.")
            self.startup_on = settings.startup_enabled()
        elif cmd == CMD_SCHEDULE:
            self.open_schedule()
        elif cmd == CMD_SCROLL:
            self.cfg["scroll_to_dim"] = not self.cfg["scroll_to_dim"]
            if not self.cfg["scroll_to_dim"]:
                self.wheel.stop()
            settings.save(self.cfg)
        elif cmd == CMD_UNINSTALL:
            self._uninstall()
        elif cmd == CMD_HELP:
            os.startfile(version.REPO_URL)  # opens the project page in the default browser
        elif cmd == CMD_DARKER:
            self._toggle_darker()
        elif cmd == CMD_QUIT:
            user32.DestroyWindow(self.hwnd)

    def _uninstall(self):
        """
        One-click removal: normal screen, no startup task, no settings, optionally Windows'
        normal 50% limit back. Then open the .exe's folder so the user can delete the file.
        """
        global _logging_enabled
        text = ("Uninstall GammaDim?\n\nThis will:\n"
                "  • put your screen back to normal\n"
                "  • remove 'Start with Windows'\n"
                "  • delete GammaDim's settings\n"
                "  • close GammaDim\n\n"
                "Afterwards the folder with GammaDim.exe opens so you can delete the file.")
        if user32.MessageBoxW(self.hwnd, text, "Uninstall GammaDim", MB_YESNO | MB_ICONQUESTION) != IDYES:
            return

        # 1. normal screen first, and stop re-applying
        self.cfg["level"], self.cfg["tint"] = 100, False
        user32.KillTimer(self.hwnd, TIMER_WATCH)
        gamma.restore_all()
        self.applied.clear()

        # 2. the Windows 'below 50%' setting (only if it's on; needs admin, so ask)
        if settings.extended_gamma_range_enabled():
            ask = ("Also put back Windows' normal 50% dimming limit?\n\n"
                   "Choose No if other apps you use need it. If Yes, Windows asks for admin "
                   "permission, and it takes effect after a restart.")
            if user32.MessageBoxW(self.hwnd, ask, "Uninstall GammaDim", MB_YESNO | MB_ICONQUESTION) == IDYES:
                if not settings.set_extended_gamma_range(False, self.hwnd):
                    user32.MessageBoxW(self.hwnd, "The 50% limit wasn't changed (the admin prompt was "
                                       "cancelled). You can remove it later; see the README.",
                                       "Uninstall GammaDim", MB_ICONWARNING)

        # 3. startup task + settings folder (stop logging so the folder stays deleted)
        _logging_enabled = False
        problems = settings.remove_everything()
        self.startup_on = False

        # 4. show the .exe so the user can delete it, then quit
        exe_note = ""
        if getattr(sys, "frozen", False):
            subprocess.Popen(["explorer", "/select,", sys.executable])
            exe_note = "\n\nTo finish, delete GammaDim.exe in the folder that just opened."
        if problems:
            body = "GammaDim is mostly removed, but:\n\n" + "\n".join("• " + p for p in problems)
        else:
            body = "GammaDim has been removed. Thanks for trying it!"
        user32.MessageBoxW(self.hwnd, body + exe_note, "Uninstall GammaDim", MB_ICONINFORMATION)
        user32.DestroyWindow(self.hwnd)

    def _toggle_darker(self):
        """Turn Windows' 'gamma below 50%' setting on/off (asks for admin, needs a restart)."""
        enable = not settings.extended_gamma_range_enabled()
        if enable:
            text = ("Windows normally won't let gamma dimming go below 50%.\n\n"
                    "GammaDim can change that Windows setting (GdiIcmGammaRange) for you. "
                    "Windows will ask for admin permission, and the change works after you "
                    "restart the PC.\n\n"
                    "The screen still can't go fully black: GammaDim never goes below 10%. "
                    "You can turn this off again from the same menu.\n\nContinue?")
        else:
            text = ("Put back Windows' normal 50% limit?\n\n"
                    "Windows will ask for admin permission, and the change works after you restart the PC.")
        if user32.MessageBoxW(self.hwnd, text, "GammaDim", MB_YESNO | MB_ICONQUESTION) != IDYES:
            return
        if settings.set_extended_gamma_range(enable, self.hwnd):
            log(f"GdiIcmGammaRange set to {'256' if enable else 'default'}")
            user32.MessageBoxW(self.hwnd, "Done. Restart your PC for the change to take effect.",
                               "GammaDim", MB_ICONINFORMATION)
        else:
            user32.MessageBoxW(self.hwnd, "The setting wasn't changed (the admin prompt was "
                               "cancelled or refused).", "GammaDim", MB_ICONWARNING)

    # ---------------------------------------------------------- messages
    def _on_message(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_TRAY and lparam == WM_LBUTTONUP:
                # left click: brightness slider panel (or close the Schedule panel if that was open;
                # clicking the icon has already hidden it, so check how recently)
                if self.schedule_panel.visible or time.monotonic() - self.schedule_panel.hidden_at < 0.3:
                    self.schedule_panel.hide()
                else:
                    self.popup.toggle()
                return 0
            if msg == WM_TRAY and lparam == WM_RBUTTONUP:
                self.popup.hide()
                self.schedule_panel.hide()
                self._show_menu()     # right click: full menu
                return 0
            if msg == WM_TRAY and lparam == WM_MOUSEMOVE:
                if self.cfg["scroll_to_dim"]:
                    self.wheel.on_hover()  # pointer on the icon: listen to the wheel until it leaves
                return 0
            if msg == traywheel.WM_TRAY_WHEEL:
                self.step_level(wparam if lparam else -wparam)
                return 0
            if msg == WM_TIMER and wparam == traywheel.TIMER_HOVER:
                self.wheel.on_timer()
                return 0
            if msg == WM_HOTKEY:
                self._on_hotkey(wparam)
                return 0
            if msg == WM_TIMER and wparam == TIMER_FADE:
                self._fade_step()
                return 0
            if msg == WM_TIMER:
                if wparam == TIMER_REAPPLY_SOON:
                    user32.KillTimer(hwnd, TIMER_REAPPLY_SOON)
                self.check_still_applied()  # only re-writes gamma if it actually changed
                if wparam == TIMER_WATCH:
                    self.check_schedule()   # a scheduled time has come (or we just woke up)
                return 0
            if msg in (WM_DISPLAYCHANGE, WM_DEVICECHANGE, WM_WTSSESSION_CHANGE, WM_SETTINGCHANGE) or (
                    msg == WM_POWERBROADCAST and wparam == PBT_APMRESUMEAUTOMATIC):
                # Drivers often reset gamma shortly *after* these events: re-apply in 0.5 s.
                user32.SetTimer(hwnd, TIMER_REAPPLY_SOON, 500, None)
            elif msg == self.msg_taskbar_created:
                self._tray(NIM_ADD)  # Explorer restarted: put the tray icon back
                return 0
            elif msg == WM_QUERYENDSESSION:
                gamma.restore_all()  # Windows is shutting down / logging off
                return 1
            elif msg == WM_ENDSESSION:
                if wparam:
                    self.shutdown()
                return 0
            elif msg == WM_CLOSE:
                user32.DestroyWindow(hwnd)
                return 0
            elif msg == WM_DESTROY:
                self.shutdown()
                user32.PostQuitMessage(0)
                return 0
        except Exception:
            log("error in message handler:\n" + traceback.format_exc())
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


# ================================================================ entry
def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--watchdog":
        run_watchdog(int(sys.argv[2]))
        return

    # Only one copy at a time (two copies would fight over the gamma ramp).
    kernel32.CreateMutexW(None, False, "Local\\GammaDimApp")
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        if settings.AUTOSTART_ARG in sys.argv:
            return  # started at logon but already running: exit quietly, no popup
        user32.MessageBoxW(None, "GammaDim is already running - look for its icon in the tray.",
                           "GammaDim", MB_ICONINFORMATION)
        return

    try:
        user32.SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)
    except (AttributeError, OSError):
        pass

    start_watchdog()
    app = None
    try:
        app = GammaDimApp()
        app.run()
    except BaseException:
        log("fatal error:\n" + traceback.format_exc())
        raise
    finally:
        gamma.restore_all()  # belt and braces: whatever happened, the screen goes back to normal


if __name__ == "__main__":
    main()
