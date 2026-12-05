"""
Saved preferences (%APPDATA%\\GammaDim\\settings.json), the 'Start with Windows'
switch, and the optional Windows setting that allows dimming below 50%.
"""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import winreg
from ctypes import wintypes

APP_NAME = "GammaDim"
OLD_APP_NAME = "Dimmer"  # name used before the first public release; migrated automatically
CONFIG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
OLD_CONFIG_DIR = os.path.join(os.path.dirname(CONFIG_DIR), OLD_APP_NAME)
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")
LOG_FILE = os.path.join(CONFIG_DIR, "gammadim.log")

DEFAULTS = {"level": 100, "tint": False, "tint_strength": "medium", "scroll_to_dim": True,
            "schedule_on": False, "schedule": [], "schedule_last": ""}

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
GAMMA_KEY = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\ICM"


def load():
    """Load settings, falling back to defaults for anything missing or broken."""
    _migrate_old_settings()
    data = dict(DEFAULTS)
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data.update({k: v for k, v in json.load(f).items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    return data


def save(data):
    """Save settings atomically (write temp file, then replace)."""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({k: data.get(k, v) for k, v in DEFAULTS.items()}, f, indent=2)
    os.replace(tmp, CONFIG_FILE)


def _migrate_old_settings():
    """First run after the rename: copy settings from %APPDATA%\\Dimmer if we have none yet."""
    old = os.path.join(OLD_CONFIG_DIR, "settings.json")
    if not os.path.exists(CONFIG_FILE) and os.path.exists(old):
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            shutil.copyfile(old, CONFIG_FILE)
        except OSError:
            pass


# ------------------------------------------------------- start with Windows
# A Task Scheduler "at log on" task is used rather than the registry Run key:
# the task is started by the Task Scheduler service, independently of Explorer,
# which proved more reliable. Creating a task for your own account needs no admin.
TASK_NAME = "GammaDim (start at logon)"
OLD_TASK_NAME = "Dimmer (start at logon)"
AUTOSTART_ARG = "--autostart"


def launch_parts():
    """(program, arguments) that start this app: the .exe, or pythonw + script from source."""
    if getattr(sys, "frozen", False):
        return sys.executable, AUTOSTART_ARG
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return pythonw, f'"{os.path.abspath(sys.argv[0])}" {AUTOSTART_ARG}'


def escape(text):
    """Escape text for the task XML (the xml package is left out of the .exe to keep it small)."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _schtasks(*args):
    """Run schtasks.exe hidden; returns True on success."""
    result = subprocess.run(["schtasks", *args], capture_output=True,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    return result.returncode == 0


def _task_xml():
    user = os.environ.get("USERDOMAIN", "") + "\\" + os.environ.get("USERNAME", "")
    program, arguments = (escape(x) for x in launch_parts())
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Starts the GammaDim screen dimmer when you log on.</Description></RegistrationInfo>
  <Triggers>
    <LogonTrigger><Enabled>true</Enabled><UserId>{escape(user)}</UserId><Delay>PT5S</Delay></LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author"><UserId>{escape(user)}</UserId><LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel></Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>7</Priority>
    <RestartOnFailure><Interval>PT1M</Interval><Count>3</Count></RestartOnFailure>
  </Settings>
  <Actions Context="Author"><Exec><Command>{program}</Command><Arguments>{arguments}</Arguments></Exec></Actions>
</Task>
"""


def _remove_run_key_entries():
    """Remove registry Run entries left by earlier versions."""
    for name in (APP_NAME, OLD_APP_NAME):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, name)
        except OSError:
            pass


def _run_key_entry_exists():
    for name in (APP_NAME, OLD_APP_NAME):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                winreg.QueryValueEx(key, name)
                return True
        except OSError:
            pass
    return False


def startup_enabled():
    return _schtasks("/Query", "/TN", TASK_NAME)


def set_startup(enabled):
    """Create or delete the logon task. Returns True on success."""
    _remove_run_key_entries()
    if not enabled:
        return _schtasks("/Delete", "/TN", TASK_NAME, "/F") or not startup_enabled()
    os.makedirs(CONFIG_DIR, exist_ok=True)
    xml_path = os.path.join(CONFIG_DIR, "startup_task.xml")
    with open(xml_path, "w", encoding="utf-16") as f:
        f.write(_task_xml())
    try:
        return _schtasks("/Create", "/TN", TASK_NAME, "/XML", xml_path, "/F")
    finally:
        os.remove(xml_path)


def migrate_startup():
    """
    Called at every app start:
      * an old Run-key entry or an old 'Dimmer' task is switched over to the GammaDim task;
      * if the task exists, it is re-created so it always points at where the .exe is now.
    """
    had_old_task = _schtasks("/Query", "/TN", OLD_TASK_NAME)
    if had_old_task:
        _schtasks("/Delete", "/TN", OLD_TASK_NAME, "/F")
    if had_old_task or _run_key_entry_exists() or startup_enabled():
        return set_startup(True)
    return True


# ---------------------------------------------------------------- uninstall
def remove_everything():
    """
    Remove what GammaDim created for this user: the startup task (current and old name),
    any old Run-key entries, and the settings/log folders. Returns a list of problems
    (empty if all went well). The Windows 'below 50%' setting is handled separately
    because it needs an admin prompt and the user's agreement.
    """
    problems = []
    _remove_run_key_entries()
    for task in (TASK_NAME, OLD_TASK_NAME):
        if _schtasks("/Query", "/TN", task) and not _schtasks("/Delete", "/TN", task, "/F"):
            problems.append(f"couldn't remove the startup task '{task}'")
    for folder in (CONFIG_DIR, OLD_CONFIG_DIR):
        if os.path.isdir(folder):
            shutil.rmtree(folder, ignore_errors=True)
            if os.path.isdir(folder):
                problems.append(f"couldn't delete {folder}")
    return problems


# -------------------------------------------- allow dimming below 50%
# Windows rejects gamma ramps darker than about 50% unless the machine-wide value
# HKLM\...\ICM\GdiIcmGammaRange = 256 is set. Changing HKLM needs admin, so we run
# reg.exe through the normal Windows admin prompt (UAC). It takes effect after a restart.
class _SHELLEXECUTEINFOW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("fMask", wintypes.ULONG), ("hwnd", wintypes.HWND),
                ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR),
                ("lpParameters", wintypes.LPCWSTR), ("lpDirectory", wintypes.LPCWSTR),
                ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE), ("lpIDList", ctypes.c_void_p),
                ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HKEY), ("dwHotKey", wintypes.DWORD),
                ("hIconOrMonitor", wintypes.HANDLE), ("hProcess", wintypes.HANDLE)]


def extended_gamma_range_enabled():
    """True if GdiIcmGammaRange=256 is set, i.e. Windows' 50% darkness limit is lifted."""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, GAMMA_KEY) as key:
            return winreg.QueryValueEx(key, "GdiIcmGammaRange")[0] == 256
    except OSError:
        return False


def set_extended_gamma_range(enabled, hwnd=None):
    """
    Turn the 'allow dimming below 50%' Windows setting on or off.
    Shows the Windows admin prompt; returns True if the setting now matches `enabled`.
    """
    key = r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\ICM"
    if enabled:
        params = f'add "{key}" /v GdiIcmGammaRange /t REG_DWORD /d 256 /f'
    else:
        params = f'delete "{key}" /v GdiIcmGammaRange /f'
    info = _SHELLEXECUTEINFOW(cbSize=ctypes.sizeof(_SHELLEXECUTEINFOW), fMask=0x40,  # NOCLOSEPROCESS
                              hwnd=hwnd, lpVerb="runas", lpFile="reg.exe", lpParameters=params, nShow=0)
    shell32 = ctypes.WinDLL("shell32")
    kernel32 = ctypes.WinDLL("kernel32")
    shell32.ShellExecuteExW.argtypes = [ctypes.POINTER(_SHELLEXECUTEINFOW)]
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    if not shell32.ShellExecuteExW(ctypes.byref(info)):
        return False  # the user said No at the admin prompt
    if info.hProcess:
        kernel32.WaitForSingleObject(info.hProcess, 30000)
        kernel32.CloseHandle(info.hProcess)
    return extended_gamma_range_enabled() == enabled
