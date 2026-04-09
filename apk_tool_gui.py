#!/usr/bin/env python3
"""CustomTkinter GUI entrypoint for apk_tool."""

from __future__ import annotations

import threading
import traceback
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from pathlib import Path
from queue import Empty, Queue
from tkinter import filedialog

import customtkinter as ctk

from apk_tool import cli_main, list_devices, list_user_packages


ctk.set_appearance_mode("system")
ctk.set_default_color_theme("blue")

_LOG_POLL_MS = 100


@dataclass(frozen=True)
class QueueEvent:
    kind: str
    payload: object


class QueueWriter:
    def __init__(self, event_queue: Queue[QueueEvent]) -> None:
        self._event_queue = event_queue

    def write(self, text: str) -> int:
        if text:
            self._event_queue.put(QueueEvent("log", text))
        return len(text)

    def flush(self) -> None:
        return None


class ApkToolGui(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("APK Tool")
        self.geometry("980x680")
        self.minsize(860, 600)

        self._event_queue: Queue[QueueEvent] = Queue()
        self._busy = False
        self._device_values: list[str] = []
        self._package_values: list[str] = []

        self.device_var = ctk.StringVar(value="Detecting devices...")
        self.pull_package_var = ctk.StringVar(value="Loading packages...")
        self.pull_output_var = ctk.StringVar(value=str(Path.cwd()))
        self.install_path_var = ctk.StringVar()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_header()
        self._build_tabs()
        self._build_log_panel()

        self.after(_LOG_POLL_MS, self._process_events)
        self.after(50, self.refresh_devices)

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, corner_radius=18)
        header.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 12))
        header.grid_columnconfigure(1, weight=1)

        title = ctk.CTkLabel(
            header,
            text="APK Tool",
            font=ctk.CTkFont(size=24, weight="bold"),
        )
        title.grid(row=0, column=0, sticky="w", padx=(18, 12), pady=(16, 4))

        subtitle = ctk.CTkLabel(
            header,
            text="Pull installed bundles from one device and install them on another.",
            anchor="w",
        )
        subtitle.grid(row=1, column=0, columnspan=3, sticky="ew", padx=18, pady=(0, 12))

        device_label = ctk.CTkLabel(header, text="Device")
        device_label.grid(row=0, column=1, sticky="sw", padx=(0, 12), pady=(14, 0))

        self.device_menu = ctk.CTkOptionMenu(
            header,
            variable=self.device_var,
            values=["Detecting devices..."],
            width=320,
            command=self._on_device_selected,
        )
        self.device_menu.grid(row=1, column=1, sticky="ew", padx=(0, 12), pady=(0, 16))

        self.refresh_button = ctk.CTkButton(
            header,
            text="Refresh",
            width=120,
            command=self.refresh_devices,
        )
        self.refresh_button.grid(row=1, column=2, sticky="e", padx=(0, 18), pady=(0, 16))

    def _build_tabs(self) -> None:
        self.tabs = ctk.CTkTabview(self, corner_radius=18)
        self.tabs.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 12))
        self.tabs.add("Pull")
        self.tabs.add("Install")

        for tab_name in ("Pull", "Install"):
            tab = self.tabs.tab(tab_name)
            tab.grid_columnconfigure(1, weight=1)

        self._build_pull_tab(self.tabs.tab("Pull"))
        self._build_install_tab(self.tabs.tab("Install"))

    def _build_pull_tab(self, tab: ctk.CTkFrame) -> None:
        package_label = ctk.CTkLabel(tab, text="Installed Package")
        package_label.grid(row=0, column=0, sticky="w", padx=18, pady=(18, 6))

        self.pull_package_menu = ctk.CTkOptionMenu(
            tab,
            variable=self.pull_package_var,
            values=["Loading packages..."],
        )
        self.pull_package_menu.grid(row=0, column=1, columnspan=2, sticky="ew", padx=(0, 18), pady=(18, 6))

        output_label = ctk.CTkLabel(tab, text="Output Directory")
        output_label.grid(row=1, column=0, sticky="w", padx=18, pady=6)

        output_entry = ctk.CTkEntry(
            tab,
            textvariable=self.pull_output_var,
            placeholder_text="Choose where pulled APKs should be saved",
        )
        output_entry.grid(row=1, column=1, sticky="ew", padx=(0, 12), pady=6)

        output_browse = ctk.CTkButton(
            tab,
            text="Browse",
            width=120,
            command=self.browse_pull_output,
        )
        output_browse.grid(row=1, column=2, sticky="e", padx=(0, 18), pady=6)

        self.pull_button = ctk.CTkButton(
            tab,
            text="Pull APK",
            height=40,
            command=self.start_pull,
        )
        self.pull_button.grid(row=2, column=0, columnspan=3, sticky="ew", padx=18, pady=(14, 18))

    def _build_install_tab(self, tab: ctk.CTkFrame) -> None:
        tab.grid_columnconfigure(2, weight=0)
        tab.grid_columnconfigure(3, weight=0)

        path_label = ctk.CTkLabel(tab, text="APK File or Folder")
        path_label.grid(row=0, column=0, sticky="w", padx=18, pady=(18, 6))

        path_entry = ctk.CTkEntry(
            tab,
            textvariable=self.install_path_var,
            placeholder_text="Select an .apk file or a folder containing APKs",
        )
        path_entry.grid(row=0, column=1, sticky="ew", padx=(0, 12), pady=(18, 6))

        path_file_browse = ctk.CTkButton(
            tab,
            text="APK",
            width=90,
            command=self.browse_install_file,
        )
        path_file_browse.grid(row=0, column=2, sticky="e", padx=(0, 8), pady=(18, 6))

        path_folder_browse = ctk.CTkButton(
            tab,
            text="Folder",
            width=90,
            command=self.browse_install_folder,
        )
        path_folder_browse.grid(row=0, column=3, sticky="e", padx=(0, 18), pady=(18, 6))

        self.install_button = ctk.CTkButton(
            tab,
            text="Install",
            height=40,
            command=self.start_install,
        )
        self.install_button.grid(row=1, column=0, columnspan=3, sticky="ew", padx=18, pady=(14, 18))

    def _build_log_panel(self) -> None:
        log_frame = ctk.CTkFrame(self, corner_radius=18)
        log_frame.grid(row=2, column=0, sticky="nsew", padx=18, pady=(0, 18))
        log_frame.grid_columnconfigure(0, weight=1)
        log_frame.grid_rowconfigure(1, weight=1)

        log_label = ctk.CTkLabel(
            log_frame,
            text="Live Log",
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        log_label.grid(row=0, column=0, sticky="w", padx=18, pady=(16, 8))

        self.log_text = ctk.CTkTextbox(log_frame, wrap="word", corner_radius=12)
        self.log_text.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 18))
        self.log_text.configure(state="disabled")

    def _append_log(self, message: str) -> None:
        if not message:
            return
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _process_events(self) -> None:
        try:
            while True:
                event = self._event_queue.get_nowait()
                if event.kind == "log":
                    self._append_log(str(event.payload))
                elif event.kind == "devices":
                    self._apply_device_list(list(event.payload))
                elif event.kind == "packages":
                    self._apply_package_list(list(event.payload))
                elif event.kind == "packages_error":
                    self._apply_package_list([])
                    self._append_log(f"[packages] {event.payload}\n")
                elif event.kind == "refresh_error":
                    self._apply_device_list([])
                    self._append_log(f"[devices] {event.payload}\n")
                elif event.kind == "operation_done":
                    self._finish_operation(str(event.payload))
        except Empty:
            pass
        finally:
            self.after(_LOG_POLL_MS, self._process_events)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        self.device_menu.configure(state=state)
        self.pull_package_menu.configure(state=state)
        self.pull_button.configure(state=state)
        self.install_button.configure(state=state)
        self.refresh_button.configure(state=state)

    def _apply_device_list(self, devices: list[str]) -> None:
        self._device_values = devices
        values = devices or ["No devices found"]
        self.device_menu.configure(values=values)
        self.device_var.set(values[0])
        self._refresh_packages_for_selected_device()

    def _apply_package_list(self, packages: list[str]) -> None:
        self._package_values = packages
        values = packages or ["No user-installed packages found"]
        self.pull_package_menu.configure(values=values)
        self.pull_package_var.set(values[0])

    def _selected_device(self) -> str | None:
        selected = self.device_var.get().strip()
        if selected and selected in self._device_values:
            return selected
        return None

    def _selected_package(self) -> str | None:
        selected = self.pull_package_var.get().strip()
        if selected and selected in self._package_values:
            return selected
        return None

    def _run_in_thread(self, target, *, daemon: bool = True) -> None:
        threading.Thread(target=target, daemon=daemon).start()

    def _on_device_selected(self, _selected: str) -> None:
        if self._busy:
            return
        self._refresh_packages_for_selected_device()

    def _refresh_packages_for_selected_device(self) -> None:
        device = self._selected_device()
        if not device:
            self._apply_package_list([])
            return

        self.pull_package_menu.configure(values=["Loading packages..."])
        self.pull_package_var.set("Loading packages...")
        self._append_log(f"[packages] Loading user-installed packages from {device}...\n")

        def worker() -> None:
            try:
                packages = list_user_packages(device)
            except SystemExit as exc:
                self._event_queue.put(QueueEvent("packages_error", str(exc)))
                return
            except Exception as exc:  # pragma: no cover - defensive
                self._event_queue.put(QueueEvent("packages_error", f"Package refresh failed: {exc}"))
                return

            self._event_queue.put(
                QueueEvent("log", f"[packages] Found {len(packages)} user-installed package(s).\n")
            )
            self._event_queue.put(QueueEvent("packages", packages))

        self._run_in_thread(worker)

    def refresh_devices(self) -> None:
        if self._busy:
            return

        self._append_log("[devices] Refreshing connected devices...\n")

        def worker() -> None:
            try:
                devices = list_devices()
            except SystemExit as exc:
                self._event_queue.put(QueueEvent("refresh_error", str(exc)))
                return
            except Exception as exc:  # pragma: no cover - defensive
                self._event_queue.put(QueueEvent("refresh_error", f"Refresh failed: {exc}"))
                return

            if devices:
                self._event_queue.put(QueueEvent("log", f"[devices] Found {len(devices)} device(s).\n"))
            else:
                self._event_queue.put(QueueEvent("log", "[devices] No connected devices detected.\n"))
            self._event_queue.put(QueueEvent("devices", devices))

        self._run_in_thread(worker)

    def browse_pull_output(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.pull_output_var.get() or str(Path.cwd()))
        if selected:
            self.pull_output_var.set(selected)

    def browse_install_file(self) -> None:
        current = self.install_path_var.get().strip()
        initial_dir = current if current and Path(current).is_dir() else str(Path.cwd())
        selected = filedialog.askopenfilename(
            title="Select APK file",
            initialdir=initial_dir,
            filetypes=[("APK files", "*.apk"), ("All files", "*.*")],
        )
        if selected:
            self.install_path_var.set(selected)

    def browse_install_folder(self) -> None:
        current = self.install_path_var.get().strip()
        initial_dir = current if current and Path(current).is_dir() else str(Path.cwd())
        selected = filedialog.askdirectory(
            title="Select folder containing APK files",
            initialdir=initial_dir,
        )
        if selected:
            self.install_path_var.set(selected)

    def start_pull(self) -> None:
        package = self._selected_package()
        output_dir = self.pull_output_var.get().strip()
        device = self._selected_device()

        if not package:
            self._append_log("[pull] Select a user-installed package before pulling.\n")
            return
        if not output_dir:
            self._append_log("[pull] Output directory is required.\n")
            return
        if not device:
            self._append_log("[pull] Select a connected device before pulling.\n")
            return

        argv = ["pull", package, "--device", device, "--output-dir", output_dir]
        self._start_operation("pull", argv)

    def start_install(self) -> None:
        install_path = self.install_path_var.get().strip()
        device = self._selected_device()

        if not install_path:
            self._append_log("[install] APK file or folder is required.\n")
            return
        if not device:
            self._append_log("[install] Select a connected device before installing.\n")
            return

        argv = ["install", install_path, "--device", device]
        self._start_operation("install", argv)

    def _start_operation(self, label: str, argv: list[str]) -> None:
        if self._busy:
            self._append_log(f"[{label}] Another operation is already running.\n")
            return

        self._set_busy(True)
        self._append_log(f"[{label}] Starting {' '.join(argv)}\n")

        def worker() -> None:
            writer = QueueWriter(self._event_queue)
            status_text = f"[{label}] Completed successfully.\n"
            try:
                with redirect_stdout(writer), redirect_stderr(writer):
                    exit_code = cli_main(argv)
                if exit_code != 0:
                    status_text = f"[{label}] Finished with exit code {exit_code}.\n"
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else 1
                message = str(exc) if str(exc) else f"Exited with code {code}"
                status_text = f"[{label}] {message}\n"
            except Exception as exc:  # pragma: no cover - defensive
                traceback_text = "".join(traceback.format_exception_only(type(exc), exc))
                self._event_queue.put(QueueEvent("log", traceback_text))
                status_text = f"[{label}] Unexpected error.\n"
            finally:
                self._event_queue.put(QueueEvent("operation_done", status_text))

        self._run_in_thread(worker)

    def _finish_operation(self, status_text: str) -> None:
        self._append_log(status_text)
        self._set_busy(False)


def main() -> int:
    app = ApkToolGui()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
