# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for apk_tool.exe.

Build:
  pyinstaller apk_tool.spec
Test:
  dist\apk_tool.exe --help
"""

import os
import shutil

from PyInstaller.utils.hooks import collect_data_files

block_cipher = None
SCRIPT_PATH = os.path.abspath("apk_tool.py")
CUSTOMTKINTER_DATAS = collect_data_files("customtkinter")


def _find_adb_dir():
    """Locate the directory containing adb.exe for bundling."""
    env_dir = os.environ.get("APK_TOOL_ADB_DIR") or os.environ.get("ADB_PATH", "")
    if env_dir and os.path.isdir(env_dir):
        return env_dir
    if env_dir and os.path.isfile(env_dir):
        return os.path.dirname(env_dir)

    sdk_root = os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME", "")
    if sdk_root:
        pt = os.path.join(sdk_root, "platform-tools")
        if os.path.isfile(os.path.join(pt, "adb.exe")):
            return pt

    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        pt = os.path.join(local, "Android", "Sdk", "platform-tools")
        if os.path.isfile(os.path.join(pt, "adb.exe")):
            return pt

    which = shutil.which("adb")
    if which:
        return os.path.dirname(os.path.realpath(which))

    return None


_adb_dir = _find_adb_dir()
_adb_binaries = []
if _adb_dir:
    for name in ("adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll"):
        path = os.path.join(_adb_dir, name)
        if os.path.isfile(path):
            _adb_binaries.append((path, "."))
    if _adb_binaries:
        print(f"Bundling ADB from: {_adb_dir} ({len(_adb_binaries)} files)")
    else:
        print(f"WARNING: ADB dir found ({_adb_dir}) but no binaries inside")
else:
    print("WARNING: adb.exe not found. apk_tool.exe will require ADB on PATH.")

a = Analysis(
    [SCRIPT_PATH],
    pathex=[],
    binaries=_adb_binaries,
    datas=CUSTOMTKINTER_DATAS,
    hiddenimports=["customtkinter"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="apk_tool",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
