# Changelog

## 1.2.0 (2026-12-05)

- **Schedule:** a new *Schedule* button in the slider panel (also in the right-click menu) opens a
  Windows 11-style panel for changing the brightness and warm tint automatically at up to six times a day.
  Each change fades in over about a minute, a brightness you set by hand is kept until the next time, and
  if the PC was asleep or off, the right setting is applied when it wakes or you log in. Edits apply
  immediately; the menu shows the next scheduled change. Scroll on a time to move it 15 minutes,
  or hold Shift for 5-minute steps.
- The slider panel is a little wider to fit the third button.

## 1.1.0 (2026-12-05)

- **Scroll to dim:** point at the tray icon and roll the mouse wheel (or scroll with two fingers) to
  change brightness in 5% steps. Works on the taskbar and inside the hidden-icons flyout, and can be
  turned off in the right-click menu. The wheel is only listened to while the pointer is on the icon.
- Fixed the tray tooltip showing "Â·" instead of "·" when the warm tint is on.

## 1.0.0 (2026-12-02)

First public release.

- Dims every app and every connected display below Windows' minimum brightness using the
  graphics driver's gamma ramp: no overlay window, so no flicker.
- Brightness slider panel (left-click the tray icon), presets in the right-click menu, 10% safety floor.
- Warm evening tint with Low / Medium / High strength.
- Hotkeys: Ctrl+Alt+Up / Down, Ctrl+Alt+T, Ctrl+Alt+0.
- Re-applies the dim automatically after games, resolution changes, sleep/unlock or driver resets.
- Remembers level and tint between restarts.
- Optional Start with Windows (per-user Task Scheduler logon task, no admin).
- Optional "Allow dimming below 50%" (sets GdiIcmGammaRange through the Windows admin prompt; undoable).
- Always restores the normal screen on quit, sign-out, shutdown, error, or if the process is killed (watchdog).
- One-click "Uninstall GammaDim..." in the tray menu: restores the screen, removes the startup task and settings,
  optionally restores the Windows 50% limit, and opens the folder so the .exe can be deleted.
- Help & updates link in the tray menu.
- About 35 MB RAM, 0% CPU when idle; no network access.
