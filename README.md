# GammaDim: flicker-free screen dimmer for Windows

**Make your Windows screen darker than the lowest brightness setting, without the flicker of overlay dimmers.**

[![Latest release](https://img.shields.io/github/v/release/aswinroshanrajendran/GammaDim)](../../releases/latest)
[![Downloads](https://img.shields.io/github/downloads/aswinroshanrajendran/GammaDim/total)](../../releases)
![Windows 10/11](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**[Download GammaDim.exe (recommended, 0.7 MB)](https://github.com/aswinroshanrajendran/GammaDim-rs/releases/latest/download/GammaDim.exe)** · [Website](https://aswinroshanrajendran.github.io/GammaDim/) · [FAQ](#faq) · [Report a problem](../../issues/new/choose)

> **Which download?** Take the **recommended** one: [GammaDim-rs](https://github.com/aswinroshanrajendran/GammaDim-rs),
> the same app feature for feature, rebuilt in Rust. It's the fastest version yet: a 0.7 MB .exe that uses about 6 MB
> of memory and starts instantly. This repository is the **classic** Python version (7 MB, about 33 MB of memory),
> still available from its [latest release](../../releases/latest). Both share the same settings; run only one at a time.

GammaDim is a tiny tray app for Windows 10/11. It dims the whole screen (every app,
every window, every connected display) by lowering the graphics driver's **gamma ramp**,
the colour lookup table the GPU applies to every pixel. It doesn't place a dark see-through
window over your screen like many "screen dimmer" apps (PangoBright, for example), so there is **no flicker or flashing**
when you switch windows, scroll, open menus or play video.

![GammaDim slider panel](docs/slider-panel.png)

## Features

- **Brightness slider** (left-click the tray icon): 10–100%, changes live as you drag.
- **Scroll to dim:** point at the tray icon and roll the mouse wheel (or scroll with two fingers) to change brightness in 5% steps, no clicks needed.
- **Schedule:** dim automatically at set times, for example 70% with warm tint at 9 PM, 45% at 11 PM and back to normal at 7 AM. Changes fade in gently, and anything you change by hand stays until the next time.
- **Warm evening tint** with three strengths (Low / Medium / High).
- **Keyboard shortcuts:** Ctrl+Alt+Up / Down (±5%), Ctrl+Alt+T (tint), Ctrl+Alt+0 (back to normal instantly).
- **Every display** is dimmed, and the dim is **re-applied automatically** if a game, a resolution
  change, sleep/unlock or a driver reset puts the screen back to normal.
- **Remembers** your level and tint between restarts.
- **Start with Windows** (optional, off by default).
- **Never leaves you stuck with a dark screen:** quitting, signing out, shutting down, an error,
  or even killing it in Task Manager all put the screen back to normal. It can't go below 10%,
  so the screen is never fully black.
- **Light:** one 0.7 MB file and about 6 MB of RAM with the recommended Rust version (classic: ~7 MB and ~33 MB), 0% CPU when idle. No installer, no internet access, no telemetry.

## What is gamma, and why doesn't it flicker?

Every pixel your PC sends to the screen goes through a small lookup table in the graphics
driver called the **gamma ramp**. It says "for input brightness X, actually send Y". Normally
it's a straight line (X → X). GammaDim scales that line down, for example X → 0.4·X, so
**everything** on the screen comes out at 40% brightness, after all apps have finished drawing.

Many other screen dimmers (PangoBright, for example) instead put a **dark, semi-transparent window on top of everything**.
Windows has to keep that overlay above every other window. When you switch apps, open a menu, scroll
or play video, the overlay is briefly redrawn or pushed behind, and you see it **flicker or flash**.
GammaDim draws nothing on screen, so there is nothing to flicker. Night Light, f.lux and games use the same gamma
mechanism for colour and brightness changes.

## How low can it go?

| Setting | Darkest GammaDim can go |
|---|---|
| Out of the box | **50%**. Windows refuses gamma ramps darker than about half by default. |
| After *Allow dimming below 50%* (one click, admin prompt, restart) | **10%**: GammaDim's own safety floor, so the screen is never black |

GammaDim's percentage comes **on top of** your normal Windows brightness: the backlight sets how bright the
panel is, and GammaDim then darkens the picture itself. So Windows brightness at 0% plus GammaDim at 10% is far
darker than Windows alone can go. That's the whole point for night-time use in a dark room.

**The problem and how GammaDim solves it, in short:**

1. *Windows' lowest brightness is still too bright.* → GammaDim darkens the picture further, below the backlight minimum.
2. *Overlay dimmers flicker.* → GammaDim uses the driver's gamma ramp, so there's no overlay window at all.
3. *Windows caps gamma dimming at 50%.* → One menu click changes that Windows setting safely (and can undo it).
4. *Games and drivers can reset gamma.* → GammaDim checks every 2 seconds and quietly re-applies.
5. *A dimmer must never leave you with a black screen.* → 10% floor, instant Ctrl+Alt+0 reset, and a watchdog that
   restores the screen even if the app is killed.

## Is it safe for my PC?

Yes. GammaDim is designed to be safe to try and easy to remove completely:

- **No installer and no admin rights** for normal use. It's one .exe that runs as your user.
- **It changes nothing permanent by itself.** The gamma ramp is a temporary setting that Windows
  resets anyway. GammaDim puts it back to normal when it quits, crashes or is killed (a small watchdog
  process makes sure of that), and the screen can never go below 10%.
- **Only two optional changes, both made only when you click them and both undoable from the same menu:**
  *Start with Windows* (a Task Scheduler task for your own account), and *Allow dimming below 50%*
  (one Windows registry value, which asks for admin permission first).
- **No internet access, no data collection, no ads.** The only web link is the *Help & updates* menu item,
  which opens this page in your browser when you click it.
- **One-click uninstall** (right-click → *Uninstall GammaDim...*) removes everything it created.
- **Open source:** every line is in this repository. You can [verify the download](#verify-your-download)
  or [build the .exe yourself](#build-from-source).
- If you ever need it: **Ctrl+Alt+0** resets the screen instantly, and **Win+Ctrl+Shift+B** restarts the
  graphics driver, which resets gamma even without GammaDim.

## Install

1. Download **[`GammaDim.exe`](https://github.com/aswinroshanrajendran/GammaDim-rs/releases/latest/download/GammaDim.exe)** (recommended, 0.7 MB). The classic Python version is in this repository's [latest release](../../releases/latest).
2. Move it somewhere permanent, for example `C:\Tools\GammaDim.exe` (not your Downloads folder).
3. Double-click it. A round icon appears in the system tray, next to the clock.

> **"Windows protected your PC"?** GammaDim isn't digitally signed (signing certificates
> cost money), so SmartScreen warns about it the first time. Click **More info → Run anyway**.
> If you'd rather not trust a downloaded .exe, [build it yourself](#build-from-source) from this source code.

### Verify your download

Each release includes `GammaDim.exe.sha256`. In PowerShell, in the folder with the download:

```powershell
Get-FileHash .\GammaDim.exe -Algorithm SHA256
```

The long code it prints should match the one in `GammaDim.exe.sha256`. You can also right-click
`GammaDim.exe` → **Properties → Details** to see the version and author.

> **Can't see the icon?** Windows hides new tray icons. Click the **^** arrow next to the clock,
> then drag the round GammaDim icon onto the taskbar, or turn it on in **Settings → Personalisation →
> Taskbar → Other system tray icons**.

## How to use it

| What | How |
|---|---|
| Brightness slider | **Left-click** the tray icon, then drag the slider. Mouse wheel ±5%, arrow keys ±1%, Page Up/Down ±10%. Esc or click elsewhere to close. |
| Scroll to dim | Point at the tray icon and **roll the mouse wheel** (or scroll with two fingers on a touchpad): 5% per notch. Works on the taskbar and inside the hidden-icons flyout. Turn it off in the right-click menu. |
| Schedule | **Schedule** button in the slider panel (or right-click → **Schedule...**): switch it on and set up to 6 times, each with a brightness and warm tint. See [Schedule](#schedule). |
| Warm tint | **Warm tint** button in the panel, or **Ctrl+Alt+T**. Change strength with the **Strength** button. |
| Presets and settings | **Right-click** the tray icon: 100 / 80 / 60 / 40 / 30 / 20%, tint, Schedule, Start with Windows, Scroll on icon, Allow dimming below 50%, Help & updates, Uninstall, Quit |
| Brighter / dimmer | **Ctrl+Alt+Up** / **Ctrl+Alt+Down** (5% steps) |
| Back to normal instantly | **Ctrl+Alt+0** |
| Quit | Right-click → **Quit** (the screen goes back to normal) |

The tray icon fills up to the current level and turns amber when the tint is on. Hover over it to see the exact level.

### Dimming below 50% (recommended)

Windows refuses gamma changes darker than about **50%** by default. Below that, GammaDim
stays at 50% and the tooltip says "Windows limit". To lift the limit:

1. Right-click the tray icon → **Allow dimming below 50% (admin, restart)**.
2. Click **Yes**, then **Yes** at the Windows admin prompt.
3. **Restart your PC.** Now you can go all the way down to 10%.

This sets one Windows registry value (`HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\ICM`,
`GdiIcmGammaRange` = 256). Click the same menu item again to put the normal limit back.
If you prefer to do it by hand, run this in an **admin** PowerShell, then restart:

```powershell
New-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\ICM' -Name GdiIcmGammaRange -PropertyType DWord -Value 256 -Force
```

### Schedule

![GammaDim schedule panel](docs/schedule-panel.png)

Click the **Schedule** button in the slider panel (or right-click the tray icon → **Schedule...**) and
switch it **On**. Each card is one time of day:

| Control | What it does |
|---|---|
| **‹ ›** or the mouse wheel over the time | 15 minutes earlier / later (hold **Shift** while scrolling for 5-minute steps) |
| Mini slider (drag, or mouse wheel) | Brightness at that time |
| Moon button | Warm tint on/off at that time |
| Bin button / **+ Add time** | Remove / add a time (up to 6) |
| Back arrow | Return to the brightness slider |

Every change is saved and takes effect straight away; there's no Save button.

- Each time repeats every day. When it comes, the brightness **fades** to the new level over about a minute.
- **You stay in control:** if you change the brightness by hand, GammaDim keeps your choice until the next time.
- If the PC was **asleep or off** at that time, GammaDim applies the right setting when you wake it or log in.
- When you switch it on or edit it, the setting that should be active right now is applied straight away.
- The right-click menu shows the next change, for example *Schedule... (next: 11:00 PM → 45%)*.
- GammaDim has to be running for the schedule to work, so turn on **Start with Windows** too.

### Start with Windows

Right-click the tray icon → **Start with Windows** (a tick appears). GammaDim then starts about
5 seconds after you log in, at your last brightness. It uses a Task Scheduler task called
**"GammaDim (start at logon)"**, which needs no admin rights and also works after a Fast Startup
shutdown. If you move `GammaDim.exe`, start it once from the new place and the task updates itself.

## Will it work on my PC?

GammaDim uses the standard Windows gamma API (`SetDeviceGammaRamp`), which most GPUs and
drivers support, but not all:

| Works | May not work |
|---|---|
| Most laptop panels and monitors on AMD, NVIDIA and Intel graphics | **HDR mode on** (Windows ignores gamma ramps in HDR) |
| Multiple monitors | Some DisplayLink / USB docks and some remote-desktop sessions |
| Games and video (re-applied if they reset it) | Some drivers that ignore gamma changes entirely |

Tested on: ASUS TUF Gaming A15 (Ryzen 9 5900HX, AMD Radeon graphics driving the panel, RTX 3060), Windows 11.
If it works or fails on your hardware, please [open an issue](../../issues) so others know.

## Troubleshooting

| Problem | Fix |
|---|---|
| Screen is too dark | **Ctrl+Alt+0** resets instantly. Or right-click the icon → Reset / Quit. |
| Screen stays dark after GammaDim closed | Shouldn't happen (a watchdog restores it), but **Win+Ctrl+Shift+B** restarts the graphics driver, which also resets gamma. |
| Dimming stops at 50% | Turn on **Allow dimming below 50%** and restart (see above). |
| Nothing changes at all | HDR may be on (Settings → Display → HDR), or your driver may not support gamma ramps. |
| Shortcuts do nothing | Another app already uses them. GammaDim shows a notification listing which ones are taken. |
| Colours look too orange | Windows **Night light** is probably on as well. Use one or the other. |
| Doesn't start with Windows | Check the tick in the right-click menu, and that the task exists in Task Scheduler → Library. |
| Antivirus flags the .exe | Single-file Python apps are sometimes falsely flagged. Build from source, or add an exception. |

A log file is kept at `%APPDATA%\GammaDim\gammadim.log`.

## Uninstall

Right-click the tray icon → **Uninstall GammaDim...** → **Yes**. In one step it:

- puts your screen back to normal,
- removes *Start with Windows* (the Task Scheduler task),
- asks whether to put back Windows' normal 50% limit, if you had turned that on (admin prompt; takes effect after a restart),
- deletes its settings folder (`%APPDATA%\GammaDim`),
- closes, and opens the folder containing `GammaDim.exe` so you can delete the file.

Nothing else is left behind: GammaDim has no installer, no services and no other files.
(If you already deleted the .exe without uninstalling, download it again, run it, and use *Uninstall*.)

## Build from source

Needs Windows and Python 3.10+ (developed on 3.12). The app itself uses only Python's standard library.

```powershell
git clone https://github.com/aswinroshanrajendran/GammaDim.git
```

```powershell
cd GammaDim
```

```powershell
python gammadim.py
```

That runs it straight from source. To build the single `.exe` (it appears in `dist\GammaDim.exe`):

```powershell
pip install -r requirements-dev.txt
```

```powershell
python build.py
```

### Tests

The tests change your screen brightness for about 20 seconds and always put it back.
Close any running GammaDim first.

| Command | What it checks |
|---|---|
| `python tools\selftest.py dist\GammaDim.exe` | Hotkeys, tint, 10% floor, auto re-apply after a reset, scrolling on the real tray icon, saved settings, and that a hard kill restores the screen. Every result is read back from Windows. |
| `python tools\schedule_test.py` | Schedule: the time rules (midnight, sleep catch-up), fades and manual changes in the real app with a fake clock, and every button, slider and wheel action in the Schedule panel. |
| `python tools\popup_test.py` | Slider panel: drag, click, wheel, keys and buttons. Also saves the screenshots in `docs\`. |
| `python tools\check_gamma.py` | Prints the gamma Windows currently reports for each display. Screenshots can't show gamma changes. |
| `python tools\uninstall_test.py` | The one-click uninstall, run against throwaway copies of the startup task and settings. |
| `python tools\probe_gamma_limit.py` | Measures how dark Windows allows on each display (briefly flashes the screen). |

### How it's built

| File | What it does |
|---|---|
| `gammadim.py` | The app: tray icon, menu, hotkeys, re-apply timer, safe shutdown, watchdog process |
| `popup.py` | The slider panel, and the shared panel base (GDI+ drawing, double-buffered, light/dark theme) |
| `schedule.py` | Schedule rules: which one is active, when the next one fires, catch-up after sleep |
| `schedulepanel.py` | The Schedule panel (same look and drawing code as the slider panel) |
| `traywheel.py` | Scroll to dim: listens to the mouse wheel only while the pointer is on the tray icon |
| `gamma.py` | Builds and applies gamma ramps per display; finds the darkest level Windows accepts |
| `settings.py` | Saved settings, Start with Windows (Task Scheduler), the below-50% setting |
| `icon.py` | Draws the tray and .exe icon in code |
| `win32.py` | ctypes declarations for the Windows API |
| `build.py` | Builds the single .exe with PyInstaller |

Everything talks to Windows directly through `ctypes` (no pywin32, Qt or Pillow). That's why it
is small and idle at 0% CPU: the app sleeps in the Windows message loop until a hotkey, a click or
a display change wakes it, plus a 2-second check that the gamma hasn't been reset. Scroll to dim
listens to the mouse wheel only while the pointer is on the tray icon, and stops as soon as it leaves.

## FAQ

**How do I make my laptop screen darker than the lowest brightness on Windows?**
Download GammaDim, run it, left-click its tray icon and drag the slider down. Turn on
*Allow dimming below 50%* once (right-click menu, then restart) to go as low as 10%.

**Can GammaDim dim my screen automatically at night?**
Yes. Click **Schedule** in the slider panel (or right-click → **Schedule...**) and set times, for example 70% with warm tint at 9 PM,
45% at 11 PM and 100% at 7 AM. Each change fades in gently. See [Schedule](#schedule).

**Can I change the brightness with the mouse wheel?**
Yes. Point at the GammaDim tray icon and roll the wheel (or scroll with two fingers on a touchpad):
each notch is 5%. If the icon is in the hidden-icons flyout, open the flyout first, or drag the icon onto the
taskbar so it's always one scroll away.

**Why does my screen dimmer flicker when I switch windows or scroll?**
Many dimmers are a dark overlay window drawn on top of everything, and Windows briefly redraws or reorders it
when windows change. GammaDim uses the graphics driver's gamma ramp instead, so there is no overlay
and nothing to flicker. See [What is gamma](#what-is-gamma-and-why-doesnt-it-flicker).

**Is it a replacement for Windows Night Light?**
It can be. GammaDim has its own warm tint (Ctrl+Alt+T) with three strengths. If you use both, the
colours stack and look very orange, so pick one.

**Does it reduce eye strain at night?**
It lets you lower brightness and warm the colours further than Windows allows, which many people find
more comfortable in a dark room. It's not a medical device.

**Does it save battery?**
No. Gamma dimming changes the image, not the backlight. To save power, lower the normal Windows
brightness first, then use GammaDim to go darker.

**Does it work with games, Netflix and full-screen video?**
Yes. Some games reset gamma when they start; GammaDim notices within 2 seconds and applies it again.

**Does it work on multiple monitors?**
Yes. Every connected display is dimmed. In HDR mode Windows ignores gamma ramps, so turn HDR off to use GammaDim.

**Can it get stuck on a black screen?**
No. It never goes below 10%. Ctrl+Alt+0 resets instantly, and quitting, crashing or being killed all restore the screen.

**Does it need admin rights or an installer?**
No. Only the optional *Allow dimming below 50%* setting asks for admin, once.

**Does it slow my PC down?**
No. The recommended Rust version uses about 6 MB of RAM (the classic version about 33 MB), and both use 0% CPU when idle.

**Which download should I choose?**
The [recommended one](https://github.com/aswinroshanrajendran/GammaDim-rs/releases/latest/download/GammaDim.exe), built in Rust: every feature, a 0.7 MB download, about 6 MB of memory and an instant start.
The classic Python version in this repository works the same and shares your settings. To switch, right-click the tray
icon → **Quit**, then run the new .exe; if you use *Start with Windows*, untick and tick it again.

**How do I uninstall it?**
Right-click the tray icon → **Uninstall GammaDim...**. It restores the screen, removes the startup task and
its settings, offers to restore the Windows 50% limit, and opens the folder so you can delete the .exe.

**Where do I give feedback or ask a question?**
Use [Issues](../../issues/new/choose) for problems or to tell us it works on your PC, and
[Discussions](../../discussions) for questions and ideas.

**Is it free?**
Yes. It's free and open source under the MIT licence.

## Licence

[MIT](LICENSE) © 2026 Aswin Roshan. Free to use, change and share, with no warranty.
