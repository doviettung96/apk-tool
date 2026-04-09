# apk_tool

Standalone Windows utility for pulling installed Android APK bundles from one device and installing them on another.

## What It Does

- Pulls base APK + split APKs via `pm path`
- Preserves the package directory layout
- Installs single APKs or split APK sets
- Pushes `obb/` files when present
- Bundles ADB into the frozen Windows executable

## Build

```powershell
pyinstaller apk_tool.spec
```

Output:

```text
dist\apk_tool.exe
```

## Usage

Pull from a source device:

```powershell
apk_tool.exe pull air.vn.tpl.tgun --device 52001256e22b74dd
```

Install onto a target device:

```powershell
apk_tool.exe install .\air.vn.tpl.tgun --device 52003470fe2654a7
```

Install onto all connected devices:

```powershell
apk_tool.exe install .\air.vn.tpl.tgun --device all
```

## Requirements For End Users

- Windows
- USB debugging enabled on the Android device
- Device authorized for ADB
- Working device USB drivers
