#!/usr/bin/env python3
"""Graphical installer for Local Ollama Chat."""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox
from tkinter import ttk

from recommend_models import detect_hardware, hardware_summary, installation_command, recommendation_reason, recommend_models


APP_DIR = Path(__file__).resolve().parent
LAUNCHER = APP_DIR / "LocalOllamaChat"
ICON_SOURCE = APP_DIR / "assets" / "llama-icon.png"
DATA_HOME = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
DESKTOP_DIR = DATA_HOME / "applications"
ICON_DIR = DATA_HOME / "icons"
BIN_DIR = Path.home() / ".local/bin"
DESKTOP_FILE = DESKTOP_DIR / "local-ollama-chat.desktop"
ICON_TARGET = ICON_DIR / "local-ollama-chat.png"
BIN_LINK = BIN_DIR / "LocalOllamaChat"

BG = "#f3f6fb"
SURFACE = "#ffffff"
TEXT = "#172033"
MUTED = "#667085"
ACCENT = "#2563eb"
ACCENT_DARK = "#1d4ed8"
BORDER = "#d7dee8"


class InstallerGui(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Install Local Ollama Chat")
        self.geometry("820x640")
        self.minsize(760, 560)
        self.configure(bg=BG)
        self.recommended_models = []
        self.icon_image = None
        self.small_icon = None
        self.status_label = None

        self._set_icon()
        self._configure_style()
        self._build_layout()
        self.after(150, self.scan_environment)

    def _set_icon(self) -> None:
        if not ICON_SOURCE.exists():
            return
        try:
            self.icon_image = tk.PhotoImage(file=str(ICON_SOURCE))
            self.small_icon = self.icon_image.subsample(3, 3)
            self.iconphoto(True, self.icon_image)
        except tk.TclError:
            self.icon_image = None
            self.small_icon = None

    def _configure_style(self) -> None:
        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        self.style.configure(".", font=("Segoe UI", 10), foreground=TEXT)
        self.style.configure("TButton", padding=(12, 8), relief="flat")
        self.style.configure("Accent.TButton", background=ACCENT, foreground="#ffffff")
        self.style.map("Accent.TButton", background=[("active", ACCENT_DARK), ("disabled", "#a8b8d8")])

    def _build_layout(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = tk.Frame(self, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1)
        header.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 10))
        header.columnconfigure(1, weight=1)
        if self.small_icon is not None:
            tk.Label(header, image=self.small_icon, bg=SURFACE).grid(row=0, column=0, rowspan=2, padx=(18, 12), pady=12)
        tk.Label(header, text="Local Ollama Chat Installer", bg=SURFACE, fg=TEXT, font=("Segoe UI", 18, "bold")).grid(row=0, column=1, sticky="sw", padx=(0, 18), pady=(14, 0))
        tk.Label(header, text="Install the desktop launcher and choose local models for this machine", bg=SURFACE, fg=MUTED).grid(row=1, column=1, sticky="nw", padx=(0, 18), pady=(0, 12))

        body = tk.Frame(self, bg=BG)
        body.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 10))
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(1, weight=1)

        checks = self._section(body, "Install Checks")
        checks.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 10))
        checks.columnconfigure(0, weight=1)
        recommendation = self._section(body, "Hardware Recommendation")
        recommendation.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=(0, 10))
        recommendation.columnconfigure(0, weight=1)
        log = self._section(body, "Installation Log")
        log.grid(row=1, column=0, columnspan=2, sticky="nsew")
        log.rowconfigure(0, weight=1)
        log.columnconfigure(0, weight=1)

        self.checks_text = self._text_box(checks, 10)
        self.checks_text.grid(row=0, column=0, sticky="nsew")
        self.recommend_text = self._text_box(recommendation, 10)
        self.recommend_text.grid(row=0, column=0, sticky="nsew")
        self.log_text = self._text_box(log, 12)
        self.log_text.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(log, orient="vertical", command=self.log_text.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=scrollbar.set)

        command_row = tk.Frame(self, bg=BG)
        command_row.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 10))
        command_row.columnconfigure(0, weight=1)
        self.command_var = tk.StringVar(value="Model install command will appear after scan.")
        tk.Label(command_row, textvariable=self.command_var, bg="#f8fafc", fg=TEXT, anchor="w", justify="left", padx=12, pady=10, font=("DejaVu Sans Mono", 10)).grid(row=0, column=0, sticky="ew")

        buttons = tk.Frame(self, bg=BG)
        buttons.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 12))
        buttons.columnconfigure(5, weight=1)
        self.install_button = ttk.Button(buttons, text="Install App", style="Accent.TButton", command=self.install_app)
        self.install_button.grid(row=0, column=0, padx=(0, 8))
        self.models_button = ttk.Button(buttons, text="Pull Recommended Models", command=self.pull_models)
        self.models_button.grid(row=0, column=1, padx=(0, 8))
        self.copy_button = ttk.Button(buttons, text="Copy Model Command", command=self.copy_command)
        self.copy_button.grid(row=0, column=2, padx=(0, 8))
        self.launch_button = ttk.Button(buttons, text="Launch App", command=self.launch_app)
        self.launch_button.grid(row=0, column=3, padx=(0, 8))
        self.uninstall_button = ttk.Button(buttons, text="Uninstall", command=self.uninstall_app)
        self.uninstall_button.grid(row=0, column=6)

        self.status_var = tk.StringVar(value="Ready")
        self.status_label = tk.Label(self, textvariable=self.status_var, bg=BG, fg=MUTED, anchor="w")
        self.status_label.grid(row=4, column=0, sticky="ew", padx=18, pady=(0, 14))

    def _section(self, parent: tk.Widget, title: str) -> tk.LabelFrame:
        return tk.LabelFrame(parent, text=title, bg=SURFACE, fg=TEXT, padx=14, pady=12)

    def _text_box(self, parent: tk.Widget, height: int) -> tk.Text:
        text = tk.Text(parent, height=height, wrap="word", bg=SURFACE, fg=TEXT, relief="flat", borderwidth=0, font=("Segoe UI", 10))
        text.configure(state="disabled")
        return text

    def scan_environment(self) -> None:
        self._set_status("Scanning environment...")
        self._set_buttons("disabled")
        threading.Thread(target=self._scan_worker, daemon=True).start()

    def _scan_worker(self) -> None:
        checks = [
            self._check_line("Python 3", shutil.which("python3") is not None, "Required"),
            self._check_line("Tkinter", True, "Ready"),
            self._check_line("Ollama", shutil.which("ollama") is not None, "Required before model downloads"),
            self._check_line("Launcher", LAUNCHER.exists(), str(LAUNCHER)),
            self._check_line("Icon", ICON_SOURCE.exists(), str(ICON_SOURCE)),
            self._check_line("Menu entry", DESKTOP_FILE.exists(), str(DESKTOP_FILE)),
            self._check_line("Command", BIN_LINK.exists(), str(BIN_LINK)),
        ]
        try:
            profile = detect_hardware()
            self.recommended_models = recommend_models(profile)
            recommendation = hardware_summary(profile) + "\n\n" + recommendation_reason(profile, self.recommended_models)
            command = installation_command(self.recommended_models)
        except Exception as exc:
            recommendation = f"Could not scan hardware: {exc}"
            command = "./install-models.sh gemma3:270m"
        self.after(0, self._scan_done, "\n".join(checks), recommendation, command)

    def _scan_done(self, checks: str, recommendation: str, command: str) -> None:
        self._set_text(self.checks_text, checks)
        self._set_text(self.recommend_text, recommendation)
        self.command_var.set(command)
        self._set_buttons("normal")
        self._set_status("Ready to install.")

    def install_app(self) -> None:
        self._set_buttons("disabled")
        self._append_log("Starting user installation...")
        threading.Thread(target=self._install_worker, daemon=True).start()

    def _install_worker(self) -> None:
        try:
            if not shutil.which("python3"):
                raise RuntimeError("python3 is required")
            if not LAUNCHER.exists():
                raise RuntimeError(f"Launcher missing: {LAUNCHER}")
            if not ICON_SOURCE.exists():
                raise RuntimeError(f"Icon missing: {ICON_SOURCE}")
            for directory in (DESKTOP_DIR, ICON_DIR, BIN_DIR):
                directory.mkdir(parents=True, exist_ok=True)
                self._queue_log(f"Created directory: {directory}")
            for path in (LAUNCHER, APP_DIR / "install-models.sh", APP_DIR / "recommend_models.py", APP_DIR / "installer.py"):
                path.chmod(path.stat().st_mode | 0o111)
                self._queue_log(f"Marked executable: {path.name}")
            shutil.copy2(ICON_SOURCE, ICON_TARGET)
            self._queue_log(f"Installed icon: {ICON_TARGET}")
            if BIN_LINK.exists() or BIN_LINK.is_symlink():
                BIN_LINK.unlink()
            BIN_LINK.symlink_to(LAUNCHER)
            self._queue_log(f"Installed command: {BIN_LINK}")
            DESKTOP_FILE.write_text(self._desktop_entry(), encoding="utf-8")
            DESKTOP_FILE.chmod(0o755)
            self._queue_log(f"Installed menu entry: {DESKTOP_FILE}")
            self._update_desktop_database()
            self.after(0, self._finish_action, "Installation complete. Open it from Programming/Development or run LocalOllamaChat.", True)
        except Exception as exc:
            self.after(0, self._finish_action, f"Installation failed: {exc}", False)

    def pull_models(self) -> None:
        if not self.recommended_models:
            messagebox.showwarning("No Recommendations", "Scan the machine before pulling models.")
            return
        if not shutil.which("ollama"):
            messagebox.showwarning("Ollama Missing", "Install Ollama first, then pull models.")
            return
        names = [model.name for model in self.recommended_models]
        self._set_buttons("disabled")
        joined_names = ", ".join(names)
        self._append_log(f"Pulling models: {joined_names}")
        threading.Thread(target=self._models_worker, args=(names,), daemon=True).start()

    def _models_worker(self, names: list[str]) -> None:
        try:
            process = subprocess.Popen([str(APP_DIR / "install-models.sh"), *names], cwd=str(APP_DIR), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            assert process.stdout is not None
            for line in process.stdout:
                self._queue_log(line.rstrip())
            return_code = process.wait()
            message = "Model installation complete." if return_code == 0 else f"Model installer exited with code {return_code}."
        except Exception as exc:
            message = f"Could not pull models: {exc}"
        self.after(0, self._finish_action, message, return_code == 0 if "return_code" in locals() else False)

    def copy_command(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self.command_var.get().strip())
        self._set_status("Model command copied.")

    def launch_app(self) -> None:
        if not LAUNCHER.exists():
            messagebox.showwarning("Missing Launcher", "Install the app before launching it.")
            return
        subprocess.Popen([str(LAUNCHER)], cwd=str(APP_DIR))
        self._set_status("Launched Local Ollama Chat.")

    def uninstall_app(self) -> None:
        removed = []
        for path in (BIN_LINK, DESKTOP_FILE, ICON_TARGET):
            if path.exists() or path.is_symlink():
                path.unlink()
                removed.append(str(path))
        self._update_desktop_database()
        self._append_log("Removed app registration. Ollama models were not deleted." if removed else "Nothing was installed for this user.")
        self.scan_environment()

    def _finish_action(self, message: str, ok: bool) -> None:
        self._append_log(message)
        self._set_buttons("normal")
        self._set_status(message)
        self.scan_environment()
        if ok:
            messagebox.showinfo("Local Ollama Chat", message)
        else:
            messagebox.showerror("Local Ollama Chat", message)

    def _desktop_entry(self) -> str:
        return "\n".join(("[Desktop Entry]", "Type=Application", "Name=Local Ollama Chat", "Comment=Chat with local Ollama models", f"Exec=\"{LAUNCHER}\"", f"Icon={ICON_TARGET}", "Terminal=false", "Categories=Development;Utility;", "StartupNotify=true", ""))

    def _update_desktop_database(self) -> None:
        if shutil.which("update-desktop-database"):
            subprocess.run(["update-desktop-database", str(DESKTOP_DIR)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._queue_log("Updated desktop menu database.")

    def _check_line(self, name: str, ok: bool, detail: str) -> str:
        marker = "OK" if ok else "MISSING"
        return f"{marker:8} {name}: {detail}"

    def _set_text(self, widget: tk.Text, text: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("end", text)
        widget.configure(state="disabled")

    def _append_log(self, text: str) -> None:
        self.log_text.configure(state="normal")
        if self.log_text.index("end-1c") != "1.0":
            self.log_text.insert("end", "\n")
        self.log_text.insert("end", text)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _queue_log(self, text: str) -> None:
        self.after(0, self._append_log, text)

    def _set_status(self, text: str) -> None:
        self.status_var.set(text)
        if self.status_label is not None:
            self.status_label.configure(fg=MUTED)

    def _set_buttons(self, state: str) -> None:
        for button in (self.install_button, self.models_button, self.copy_button, self.launch_button, self.uninstall_button):
            button.configure(state=state)


def main() -> None:
    InstallerGui().mainloop()


if __name__ == "__main__":
    main()
