#!/usr/bin/env python3
"""General-purpose APK pull/install helper with local ADB resolution."""
#
# Build:
#   pyinstaller apk_tool.spec
#   or set APK_TOOL_ADB_DIR to a platform-tools directory before building.

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


_ADB_NAMES = ("adb.exe", "adb") if sys.platform == "win32" else ("adb",)


def script_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def find_adb() -> str:
    """Resolve adb from the frozen bundle or script/exe directory first, then PATH."""
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        for directory in (Path(bundle_dir), script_dir()):
            for name in _ADB_NAMES:
                candidate = directory / name
                if candidate.is_file():
                    return str(candidate)

    for directory in (script_dir(),):
        for name in _ADB_NAMES:
            candidate = directory / name
            if candidate.is_file():
                return str(candidate)

    which = shutil.which("adb")
    if which:
        return which

    return "adb"


def run(cmd: list[str], *, check: bool = False) -> subprocess.CompletedProcess[str]:
    """Run a subprocess with MSYS_NO_PATHCONV enabled."""
    env = {**os.environ, "MSYS_NO_PATHCONV": "1"}
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    if check and result.returncode != 0:
        stderr = result.stderr.strip()
        if stderr:
            raise SystemExit(stderr)
        raise SystemExit(result.returncode)
    return result


def list_devices() -> list[str]:
    """Return connected device serials from `adb devices`."""
    adb = find_adb()
    result = run([adb, "devices"], check=True)
    devices: list[str] = []
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device" and parts[0] != "List":
            devices.append(parts[0])
    return devices


def list_user_packages(serial: str) -> list[str]:
    """Return third-party package names from `pm list packages -3`."""
    adb = find_adb()
    result = run([adb, "-s", serial, "shell", "pm", "list", "packages", "-3"])
    stdout = result.stdout.strip()
    stderr = result.stderr.strip()

    if result.returncode != 0:
        message = stderr or stdout or "pm list packages failed"
        raise SystemExit(f"ERROR: failed to list user packages on {serial}: {message}")

    packages: list[str] = []
    for line in stdout.splitlines():
        text = line.strip()
        if not text.startswith("package:"):
            continue
        package = text.split("package:", 1)[1].strip()
        if package:
            packages.append(package)
    return sorted(packages)


def resolve_install_devices(device: str | None) -> list[str]:
    """Resolve one or many target devices for install mode."""
    if not device:
        return [resolve_device(None)]

    selected = device.strip()
    if not selected:
        return [resolve_device(None)]
    if selected.lower() == "all":
        devices = list_devices()
        if not devices:
            raise SystemExit("ERROR: no connected devices found")
        return sorted(devices)

    return [selected]


def normalize_source_path(path_text: str) -> Path:
    source = Path(path_text).expanduser()
    if not source.exists():
        raise SystemExit(f"ERROR: {source} does not exist")
    return source


def collect_install_apks(source: Path) -> list[Path]:
    if source.is_file():
        if source.suffix.lower() != ".apk":
            raise SystemExit(f"ERROR: {source} is not an APK file")
        return [source]

    if source.is_dir():
        apks = sorted((p for p in source.glob("*.apk") if p.is_file()), key=lambda p: p.name.lower())
        if not apks:
            raise SystemExit(f"ERROR: no APK files found in {source}")
        return apks

    raise SystemExit(f"ERROR: {source} is not a file or directory")


def install_package_name(source: Path) -> str:
    base_dir = source if source.is_dir() else source.parent
    if not base_dir.name:
        raise SystemExit(f"ERROR: could not infer package name from {source}")
    return base_dir.name


def install_source_dir(source: Path) -> Path:
    return source if source.is_dir() else source.parent


def push_obb_files(adb: str, serial: str, source_dir: Path, package: str) -> list[Path]:
    obb_dir = source_dir / "obb"
    if not obb_dir.is_dir():
        return []

    obb_files = sorted((p for p in obb_dir.glob("*") if p.is_file()), key=lambda p: p.name.lower())
    if not obb_files:
        return []

    target_dir = f"/sdcard/Android/obb/{package}"
    run([adb, "-s", serial, "shell", "mkdir", "-p", target_dir], check=False)
    pushed: list[Path] = []
    for obb_file in obb_files:
        remote = f"{target_dir}/{obb_file.name}"
        result = run([adb, "-s", serial, "push", str(obb_file), remote], check=False)
        if result.returncode != 0:
            output = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
            message = output or f"adb push failed for {obb_file.name}"
            raise SystemExit(f"ERROR: {message}")
        pushed.append(obb_file)
        print(f"  OBB {obb_file.name}: pushed")
    return pushed


def launch_package(adb: str, serial: str, package: str) -> None:
    result = run(
        [
            adb,
            "-s",
            serial,
            "shell",
            "monkey",
            "-p",
            package,
            "-c",
            "android.intent.category.LAUNCHER",
            "1",
        ],
        check=False,
    )
    output = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
    if result.returncode != 0:
        message = output or "adb shell monkey failed"
        raise SystemExit(f"ERROR: launch check failed for {package} on {serial}: {message}")

    print("  Launch check: adb shell monkey -p {0} -c android.intent.category.LAUNCHER 1".format(package))


def install_on_device(adb: str, serial: str, source: Path, package: str, apks: list[Path]) -> bool:
    source_dir = install_source_dir(source)
    print(f"\n[{serial}] Installing {package}")
    print(f"  Source: {source}")
    print(f"  APKs: {', '.join(apk.name for apk in apks)}")

    run([adb, "-s", serial, "shell", "am", "force-stop", package], check=False)
    run([adb, "-s", serial, "uninstall", package], check=False)

    if len(apks) > 1:
        install_cmd = [adb, "-s", serial, "install-multiple"] + [str(apk) for apk in apks]
    else:
        install_cmd = [adb, "-s", serial, "install", str(apks[0])]

    result = run(install_cmd, check=False)
    output = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
    if result.returncode != 0 or "Success" not in output:
        message = output or f"adb install failed for {serial}"
        print(f"  FAILED: {message}")
        return False

    pushed_obb = push_obb_files(adb, serial, source_dir, package)
    if pushed_obb:
        print(f"  OBB files pushed: {len(pushed_obb)}")

    launch_package(adb, serial, package)
    print("  Result: OK")
    return True


def format_size(num_bytes: int) -> str:
    """Render a byte count in a compact human-readable form."""
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{int(num_bytes)} B"


def resolve_device(device: str | None) -> str:
    """Return the requested serial or auto-detect a single connected device."""
    if device:
        return device

    devices = list_devices()
    if len(devices) == 1:
        return devices[0]
    if not devices:
        raise SystemExit("ERROR: no connected devices found")

    raise SystemExit(
        "ERROR: multiple devices connected, use --device:\n" + "\n".join(f"  - {serial}" for serial in devices)
    )


def query_apk_paths(adb: str, serial: str, package: str) -> list[str]:
    """Return the remote APK file paths for a package on a device."""
    result = run([adb, "-s", serial, "shell", "pm", "path", package])
    stdout = result.stdout.strip()
    stderr = result.stderr.strip()

    if result.returncode != 0:
        message = stderr or stdout or "pm path failed"
        raise SystemExit(f"ERROR: failed to query {package} on {serial}: {message}")

    paths = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line.startswith("package:"):
            continue
        remote = line.split("package:", 1)[1].strip()
        if remote:
            paths.append(remote)

    if paths:
        return paths

    lowered = f"{stdout}\n{stderr}".lower()
    if "not found" in lowered or "unknown package" in lowered or "failure" in lowered:
        raise SystemExit(f"ERROR: {package} not found on device {serial}")

    raise SystemExit(f"ERROR: no APK paths reported for {package} on device {serial}")


def pull_remote_file(adb: str, serial: str, remote: str, local: Path) -> int:
    """Pull one remote file and return the local byte size."""
    local.parent.mkdir(parents=True, exist_ok=True)
    result = run([adb, "-s", serial, "pull", remote, str(local)])
    output = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
    if result.returncode != 0:
        message = output or f"adb pull failed for {remote}"
        raise SystemExit(f"ERROR: {message}")
    if not local.exists():
        raise SystemExit(f"ERROR: adb pull completed but {local} was not created")
    return local.stat().st_size


def pull_obb_files(adb: str, serial: str, package: str, package_dir: Path, running_total: int) -> tuple[list[Path], int]:
    """Pull OBB files into package_dir/obb when the directory exists."""
    obb_remote_dir = f"/sdcard/Android/obb/{package}"
    result = run([adb, "-s", serial, "shell", "ls", "-1", obb_remote_dir])
    output = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
    lowered = output.lower()
    if result.returncode != 0 and (
        "no such file or directory" in lowered
        or "not found" in lowered
        or "permission denied" in lowered
    ):
        return [], running_total
    if result.returncode != 0 and not output:
        return [], running_total

    pulled = []
    obb_dir = package_dir / "obb"
    for line in result.stdout.splitlines():
        name = line.strip()
        if not name or name in (".", "..") or name.endswith("/"):
            continue
        remote = f"{obb_remote_dir}/{name}"
        local = obb_dir / name
        size = pull_remote_file(adb, serial, remote, local)
        pulled.append(local)
        running_total += size
        print(f"  {name}: {format_size(size)} ({format_size(running_total)} total)")
    return pulled, running_total


def cmd_pull(args: argparse.Namespace) -> int:
    adb = find_adb()
    serial = resolve_device(args.device)
    package = args.package
    out_root = Path(args.output_dir).expanduser()
    package_dir = out_root / package
    package_dir.mkdir(parents=True, exist_ok=True)

    remote_paths = query_apk_paths(adb, serial, package)
    print(f"Pulling {package} from {serial} into {package_dir}")

    total_bytes = 0
    pulled_files: list[Path] = []
    for remote in remote_paths:
        name = Path(remote).name
        local = package_dir / name
        size = pull_remote_file(adb, serial, remote, local)
        total_bytes += size
        pulled_files.append(local)
        print(f"  {name}: {format_size(size)} ({format_size(total_bytes)} total)")

    obb_files, total_bytes = pull_obb_files(adb, serial, package, package_dir, total_bytes)
    if obb_files:
        print(f"  Pulled {len(obb_files)} OBB file(s)")

    print(f"Done: {len(pulled_files)} APK(s) into {package_dir}")
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    adb = find_adb()
    source = normalize_source_path(args.path)
    package = install_package_name(source)
    apks = collect_install_apks(source)
    devices = resolve_install_devices(args.device)

    print(
        f"Installing {package} from {source} on {len(devices)} device(s): "
        + ", ".join(devices)
    )

    successes = 0
    failures = 0
    for serial in devices:
        try:
            if install_on_device(adb, serial, source, package, apks):
                successes += 1
            else:
                failures += 1
        except SystemExit as exc:
            print(f"  [{serial}] FAILED: {exc}")
            failures += 1

    print(f"\nDone: {successes} succeeded, {failures} failed out of {len(devices)} device(s)")
    return 0 if failures == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="apk_tool.py",
        description="Pull and install Android APK bundles with local ADB resolution.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    pull_parser = subparsers.add_parser(
        "pull",
        help="Pull installed APKs from a device",
    )
    pull_parser.add_argument("package", help="Android package name")
    pull_parser.add_argument("--device", help="ADB device serial")
    pull_parser.add_argument(
        "--output-dir",
        default=".",
        help="Directory to write pulled APKs (default: current directory)",
    )
    pull_parser.set_defaults(func=cmd_pull)

    install_parser = subparsers.add_parser(
        "install",
        help="Install APKs onto a device",
    )
    install_parser.add_argument("path", help="APK file or directory")
    install_parser.add_argument("--device", help="ADB device serial or 'all'")
    install_parser.set_defaults(func=cmd_install)

    return parser


def cli_main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


def launch_gui() -> int:
    try:
        from apk_tool_gui import main as gui_main
    except ImportError as exc:
        raise SystemExit(f"ERROR: GUI entrypoint unavailable: {exc}") from exc

    result = gui_main()
    if isinstance(result, int):
        return result
    return 0


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]

    if argv:
        return cli_main(argv)
    return launch_gui()


if __name__ == "__main__":
    raise SystemExit(main())
