"""
Build dist\\GammaDim.exe (single file, no console window) plus a SHA-256 checksum file.

Run:  python build.py        (needs:  pip install -r requirements-dev.txt)
"""
import hashlib
import os
import subprocess
import sys

import icon
import version

ROOT = os.path.dirname(os.path.abspath(__file__))
BUILD_DIR = os.path.join(ROOT, "build")
ICO = os.path.join(BUILD_DIR, "gammadim.ico")
VERSION_FILE = os.path.join(BUILD_DIR, "version_info.txt")
EXE = os.path.join(ROOT, "dist", "GammaDim.exe")


def write_version_file():
    """Windows file details (right-click the .exe -> Properties -> Details)."""
    nums = tuple(int(x) for x in version.VERSION.split(".")) + (0,)
    strings = {
        "CompanyName": "Aswin Roshan",
        "FileDescription": "GammaDim - flicker-free screen dimmer",
        "FileVersion": version.VERSION,
        "InternalName": "GammaDim",
        "LegalCopyright": "Copyright (c) 2026 Aswin Roshan. MIT License.",
        "OriginalFilename": "GammaDim.exe",
        "ProductName": "GammaDim",
        "ProductVersion": version.VERSION,
        "Comments": version.REPO_URL,
    }
    entries = ",\n          ".join(f"StringStruct({k!r}, {v!r})" for k, v in strings.items())
    with open(VERSION_FILE, "w", encoding="utf-8") as f:
        f.write(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
          {entries}])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
""")


def write_checksum():
    """dist\\GammaDim.exe.sha256 - lets people check their download wasn't changed."""
    digest = hashlib.sha256(open(EXE, "rb").read()).hexdigest()
    with open(EXE + ".sha256", "w", encoding="ascii") as f:
        f.write(f"{digest}  GammaDim.exe\n")
    return digest


def main():
    os.makedirs(BUILD_DIR, exist_ok=True)
    icon.write_ico_file(ICO)
    write_version_file()
    subprocess.check_call([
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--onefile",            # one self-contained .exe
        "--noconsole",          # tray app: no black console window
        "--name", "GammaDim",
        "--icon", ICO,
        "--version-file", VERSION_FILE,
        "--specpath", BUILD_DIR,
        # leave out big standard-library parts we never use (smaller exe, faster start)
        "--exclude-module", "tkinter",
        "--exclude-module", "unittest",
        "--exclude-module", "pydoc",
        "--exclude-module", "email",
        "--exclude-module", "http",
        "--exclude-module", "xml",
        "--exclude-module", "sqlite3",
        "--exclude-module", "asyncio",
        "gammadim.py",
    ], cwd=ROOT)
    digest = write_checksum()
    print(f"\nBuilt: {EXE}  (version {version.VERSION})\nSHA-256: {digest}")


if __name__ == "__main__":
    main()
