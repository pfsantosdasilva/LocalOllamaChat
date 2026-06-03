# Local Ollama desktop chat GUI.

from __future__ import annotations

import json
import os
import queue
import signal
import shutil
import subprocess
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox
from tkinter import ttk
from typing import Any
from urllib import error, request

from recommend_models import (
    HardwareProfile,
    ModelRecommendation,
    detect_hardware,
    hardware_summary,
    installation_command,
    recommendation_reason,
    recommend_models,
)


APP_DIR = Path(__file__).resolve().parent
ICON_PNG = APP_DIR / "assets" / "llama-icon.png"
MODEL_INSTALLER = APP_DIR / "install-models.sh"
OLLAMA_BASE_URL = "http://localhost:11434"
REQUEST_TIMEOUT = int(os.environ.get("OLLAMA_GENERATE_TIMEOUT", "300"))
BG = "#eef2f7"
SURFACE = "#ffffff"
TEXT = "#172033"
MUTED = "#667085"
ACCENT = "#2563eb"
ACCENT_DARK = "#1d4ed8"
BORDER = "#d7dee8"
USER_COLOR = "#155e75"
ASSISTANT_COLOR = "#166534"
SYSTEM_COLOR = "#7c2d12"


class OllamaChatGui(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Local Ollama Chat")
        self.geometry("1040x760")
        self.minsize(820, 580)
        self.configure(bg=BG)
        self.events: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.messages: list[dict[str, str]] = []
        self.active_model = ""
        self.ollama_process: subprocess.Popen[bytes] | None = None
        self.hardware_profile: HardwareProfile | None = None
        self.recommended_models: list[ModelRecommendation] = []
        self._closing = False
        self._icon_image: tk.PhotoImage | None = None
        self._header_icon: tk.PhotoImage | None = None

        self._set_window_icon()
        self._configure_style()
        self._build_layout()
        self._wire_events()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(100, self._process_events)
        self.refresh_models()
        self.refresh_hardware()

    def _set_window_icon(self) -> None:
        if not ICON_PNG.exists():
            return
        try:
            self._icon_image = tk.PhotoImage(file=str(ICON_PNG))
            self._header_icon = self._icon_image.subsample(2, 2)
            self.iconphoto(True, self._icon_image)
        except tk.TclError:
            self._icon_image = None

    def _configure_style(self) -> None:
        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass

        self.style.configure(".", font=("Segoe UI", 10), foreground=TEXT)
        self.style.configure("TCombobox", padding=(8, 6), fieldbackground=SURFACE)
        self.style.configure("TButton", padding=(12, 8), relief="flat")
        self.style.map(
            "TButton",
            background=[("active", "#e7edf8"), ("disabled", "#eef1f5")],
            foreground=[("disabled", "#98a2b3")],
        )
        self.style.configure("Accent.TButton", background=ACCENT, foreground="#ffffff")
        self.style.map(
            "Accent.TButton",
            background=[("active", ACCENT_DARK), ("disabled", "#a8b8d8")],
            foreground=[("disabled", "#eef2ff")],
        )

    def _build_layout(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = tk.Frame(self, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1)
        header.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 10))
        header.columnconfigure(1, weight=1)

        if self._header_icon is not None:
            tk.Label(header, image=self._header_icon, bg=SURFACE).grid(row=0, column=0, rowspan=2, padx=(18, 12), pady=(14, 8))

        tk.Label(
            header,
            text="Local Ollama Chat",
            bg=SURFACE,
            fg=TEXT,
            font=("Segoe UI", 18, "bold"),
        ).grid(row=0, column=1, sticky="sw", padx=(0, 18), pady=(14, 0))
        tk.Label(
            header,
            text="Private desktop chat for models running on this computer",
            bg=SURFACE,
            fg=MUTED,
            font=("Segoe UI", 10),
        ).grid(row=1, column=1, sticky="nw", padx=(0, 18), pady=(0, 8))

        controls = tk.Frame(header, bg=SURFACE)
        controls.grid(row=2, column=0, columnspan=2, sticky="ew", padx=18, pady=(0, 14))
        controls.columnconfigure(1, weight=1)

        tk.Label(controls, text="Model", bg=SURFACE, fg=MUTED, font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w")
        self.model_selector = ttk.Combobox(controls, state="readonly")
        self.model_selector.grid(row=0, column=1, sticky="ew", padx=(8, 8))

        self.refresh_button = ttk.Button(controls, text="Refresh")
        self.refresh_button.grid(row=0, column=2, padx=(0, 8))

        self.new_chat_button = ttk.Button(controls, text="New Chat")
        self.new_chat_button.grid(row=0, column=3)

        self.notebook = ttk.Notebook(self)
        self.notebook.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 10))

        chat_tab = tk.Frame(self.notebook, bg=BG)
        chat_tab.rowconfigure(0, weight=1)
        chat_tab.columnconfigure(0, weight=1)
        setup_tab = tk.Frame(self.notebook, bg=BG)
        setup_tab.rowconfigure(2, weight=1)
        setup_tab.columnconfigure(0, weight=1)
        setup_tab.columnconfigure(1, weight=1)
        self.notebook.add(chat_tab, text="Chat")
        self.notebook.add(setup_tab, text="Setup")

        chat_frame = tk.Frame(chat_tab, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1)
        chat_frame.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        chat_frame.rowconfigure(0, weight=1)
        chat_frame.columnconfigure(0, weight=1)

        self.chat_text = tk.Text(
            chat_frame,
            wrap="word",
            state="disabled",
            padx=18,
            pady=18,
            bg=SURFACE,
            fg=TEXT,
            relief="flat",
            borderwidth=0,
            insertbackground=TEXT,
            font=("Segoe UI", 11),
        )
        self.chat_text.grid(row=0, column=0, sticky="nsew", padx=(0, 2), pady=0)
        chat_scroll = ttk.Scrollbar(chat_frame, orient="vertical", command=self.chat_text.yview)
        chat_scroll.grid(row=0, column=1, sticky="ns", pady=4)
        self.chat_text.configure(yscrollcommand=chat_scroll.set)
        self.chat_text.tag_configure("user", foreground=USER_COLOR, spacing1=8, spacing3=5, lmargin1=10, lmargin2=10)
        self.chat_text.tag_configure("assistant", foreground=ASSISTANT_COLOR, spacing1=8, spacing3=5, lmargin1=10, lmargin2=10)
        self.chat_text.tag_configure("system", foreground=SYSTEM_COLOR, spacing1=8, spacing3=5, lmargin1=10, lmargin2=10)

        composer = tk.Frame(chat_tab, bg=BG)
        composer.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        composer.columnconfigure(0, weight=1)

        self.message_text = tk.Text(
            composer,
            height=4,
            wrap="word",
            padx=14,
            pady=12,
            bg=SURFACE,
            fg=TEXT,
            relief="flat",
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            highlightthickness=1,
            insertbackground=TEXT,
            font=("Segoe UI", 11),
        )
        self.message_text.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.send_button = ttk.Button(composer, text="Send", style="Accent.TButton")
        self.send_button.grid(row=0, column=1, sticky="nsew", ipadx=8)

        self._build_setup_tab(setup_tab)

        footer = tk.Frame(self, bg=BG)
        footer.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 18))
        footer.columnconfigure(0, weight=1)

        self.status_var = tk.StringVar(value="Ready")
        self.status_label = tk.Label(
            footer,
            textvariable=self.status_var,
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9),
        )
        self.status_label.grid(row=0, column=0, sticky="w")

    def _build_setup_tab(self, setup_tab: tk.Frame) -> None:
        hardware_box = tk.LabelFrame(setup_tab, text="Hardware", bg=SURFACE, fg=TEXT, padx=14, pady=12)
        hardware_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 10))
        hardware_box.columnconfigure(0, weight=1)

        self.hardware_text = tk.Text(
            hardware_box,
            height=7,
            wrap="word",
            bg=SURFACE,
            fg=TEXT,
            relief="flat",
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        self.hardware_text.grid(row=0, column=0, sticky="nsew")
        self.hardware_text.configure(state="disabled")

        self.hardware_refresh_button = ttk.Button(hardware_box, text="Scan Hardware")
        self.hardware_refresh_button.grid(row=1, column=0, sticky="w", pady=(10, 0))

        recommendation_box = tk.LabelFrame(
            setup_tab,
            text="Recommended Ollama Models",
            bg=SURFACE,
            fg=TEXT,
            padx=14,
            pady=12,
        )
        recommendation_box.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=(0, 10))
        recommendation_box.columnconfigure(0, weight=1)

        self.recommendation_text = tk.Text(
            recommendation_box,
            height=7,
            wrap="word",
            bg=SURFACE,
            fg=TEXT,
            relief="flat",
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        self.recommendation_text.grid(row=0, column=0, sticky="nsew")
        self.recommendation_text.configure(state="disabled")

        command_box = tk.LabelFrame(setup_tab, text="Install Command", bg=SURFACE, fg=TEXT, padx=14, pady=12)
        command_box.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        command_box.columnconfigure(0, weight=1)

        self.install_command_text = tk.Text(
            command_box,
            height=2,
            wrap="word",
            bg="#f8fafc",
            fg=TEXT,
            relief="flat",
            borderwidth=0,
            padx=10,
            pady=8,
            font=("DejaVu Sans Mono", 10),
        )
        self.install_command_text.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.install_command_text.configure(state="disabled")

        command_buttons = tk.Frame(command_box, bg=SURFACE)
        command_buttons.grid(row=0, column=1, sticky="ne")
        self.copy_install_button = ttk.Button(command_buttons, text="Copy Command")
        self.copy_install_button.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.pull_models_button = ttk.Button(command_buttons, text="Pull Recommended", style="Accent.TButton")
        self.pull_models_button.grid(row=1, column=0, sticky="ew")

        log_box = tk.LabelFrame(setup_tab, text="Install Output", bg=SURFACE, fg=TEXT, padx=14, pady=12)
        log_box.grid(row=2, column=0, columnspan=2, sticky="nsew")
        log_box.rowconfigure(0, weight=1)
        log_box.columnconfigure(0, weight=1)

        self.setup_log_text = tk.Text(
            log_box,
            wrap="word",
            bg=SURFACE,
            fg=TEXT,
            relief="flat",
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        self.setup_log_text.grid(row=0, column=0, sticky="nsew")
        setup_scroll = ttk.Scrollbar(log_box, orient="vertical", command=self.setup_log_text.yview)
        setup_scroll.grid(row=0, column=1, sticky="ns")
        self.setup_log_text.configure(yscrollcommand=setup_scroll.set, state="disabled")
        self._append_setup_log("Use Scan Hardware to refresh recommendations. Use Pull Recommended after Ollama is installed.")

    def _wire_events(self) -> None:
        self.refresh_button.configure(command=self.refresh_models)
        self.new_chat_button.configure(command=self.new_chat)
        self.send_button.configure(command=self.send_message)
        self.hardware_refresh_button.configure(command=self.refresh_hardware)
        self.copy_install_button.configure(command=self.copy_install_command)
        self.pull_models_button.configure(command=self.pull_recommended_models)
        self.message_text.bind("<Control-Return>", self._send_from_shortcut)
        self.model_selector.bind("<<ComboboxSelected>>", self._model_changed)

    def refresh_models(self) -> None:
        self._set_status("Loading local Ollama models...")
        self.refresh_button.configure(state="disabled")
        self.send_button.configure(state="disabled")
        threading.Thread(target=self._load_models_worker, daemon=True).start()

    def refresh_hardware(self) -> None:
        self.hardware_refresh_button.configure(state="disabled")
        self._set_text(self.hardware_text, "Scanning this machine...")
        self._set_text(self.recommendation_text, "Building model recommendations...")
        threading.Thread(target=self._hardware_worker, daemon=True).start()

    def new_chat(self) -> None:
        self.messages.clear()
        self.active_model = self.model_selector.get().strip()
        self._set_chat_text("")
        if self.active_model:
            self._append_chat("system", f"New chat using {self.active_model}.")
        self._set_controls_idle()

    def send_message(self) -> None:
        model = self.model_selector.get().strip()
        prompt = self.message_text.get("1.0", "end").strip()

        if not model:
            messagebox.showwarning("No model selected", "Select an installed Ollama model first.")
            return
        if not prompt:
            messagebox.showwarning("Empty message", "Type a message before sending.")
            return

        if self.active_model != model:
            self.messages.clear()
            self.active_model = model
            self._set_chat_text("")
            self._append_chat("system", f"Chatting with {model}.")

        self.message_text.delete("1.0", "end")
        self.messages.append({"role": "user", "content": prompt})
        self._append_chat("user", f"You: {prompt}")
        self._set_status(f"Waiting for {model}...")
        self._set_busy(True)
        thread_messages = [message.copy() for message in self.messages]
        threading.Thread(target=self._chat_worker, args=(model, thread_messages), daemon=True).start()

    def copy_install_command(self) -> None:
        command = self.install_command_text.get("1.0", "end").strip()
        if not command:
            return
        self.clipboard_clear()
        self.clipboard_append(command)
        self._set_status("Install command copied.")

    def pull_recommended_models(self) -> None:
        if not self.recommended_models:
            messagebox.showwarning("No recommendations", "Scan hardware before pulling recommended models.")
            return
        if not shutil.which("ollama"):
            messagebox.showwarning("Ollama is missing", "Install Ollama first, then pull the recommended models.")
            return
        if not MODEL_INSTALLER.exists():
            messagebox.showwarning("Installer missing", f"Cannot find {MODEL_INSTALLER}.")
            return

        names = [model.name for model in self.recommended_models]
        self._append_setup_log("")
        self._append_setup_log(f"Pulling recommended models: {', '.join(names)}")
        self.pull_models_button.configure(state="disabled")
        self.copy_install_button.configure(state="disabled")
        self._set_status("Pulling recommended Ollama models...")
        threading.Thread(target=self._pull_models_worker, args=(names,), daemon=True).start()

    def _send_from_shortcut(self, _event: tk.Event) -> str:
        self.send_message()
        return "break"

    def _model_changed(self, _event: tk.Event) -> None:
        selected = self.model_selector.get().strip()
        if selected and selected != self.active_model and self.messages:
            self._set_status("Model changed. The next message will start a new chat.")

    def _load_models_worker(self) -> None:
        try:
            try:
                data = self._ollama_get("/api/tags", timeout=10)
            except error.URLError:
                if not self._try_start_ollama():
                    raise
                data = self._ollama_get("/api/tags", timeout=10)

            raw_models = data.get("models", [])
            if not isinstance(raw_models, list):
                raise RuntimeError("Ollama returned an unexpected models list.")
            models = [
                item["name"]
                for item in raw_models
                if isinstance(item, dict) and isinstance(item.get("name"), str)
            ]
            self.events.put(("models_loaded", sorted(models)))
        except Exception as exc:
            self.events.put(("error", self._format_error("Could not load Ollama models", exc)))

    def _hardware_worker(self) -> None:
        try:
            profile = detect_hardware()
            models = recommend_models(profile)
            self.events.put(("hardware_loaded", (profile, models)))
        except Exception as exc:
            self.events.put(("hardware_error", f"Hardware scan failed: {exc}"))

    def _try_start_ollama(self) -> bool:
        if not shutil.which("ollama"):
            return False
        try:
            self.ollama_process = subprocess.Popen(
                ["ollama", "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            return False

        deadline = time.time() + 8
        while time.time() < deadline:
            try:
                self._ollama_get("/api/tags", timeout=2)
                return True
            except Exception:
                time.sleep(0.5)
        self._stop_owned_ollama()
        return False

    def _chat_worker(self, model: str, messages: list[dict[str, str]]) -> None:
        try:
            payload = {"model": model, "messages": messages, "stream": False}
            data = self._ollama_post("/api/chat", payload, timeout=REQUEST_TIMEOUT)
            message = data.get("message")
            if not isinstance(message, dict):
                raise RuntimeError("Ollama returned an unexpected chat response.")
            response_text = message.get("content")
            if not isinstance(response_text, str) or not response_text.strip():
                raise RuntimeError("Ollama returned an empty response.")
            self.events.put(("assistant_message", response_text))
        except Exception as exc:
            self.events.put(("error", self._format_error("Chat failed", exc)))

    def _pull_models_worker(self, names: list[str]) -> None:
        try:
            process = subprocess.Popen(
                [str(MODEL_INSTALLER), *names],
                cwd=str(APP_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
        except OSError as exc:
            self.events.put(("model_install_done", f"Could not start model installer: {exc}"))
            return

        assert process.stdout is not None
        for line in process.stdout:
            self.events.put(("model_install_output", line.rstrip()))
        return_code = process.wait()
        if return_code == 0:
            self.events.put(("model_install_done", "Recommended models are installed. Refreshing local model list..."))
            self.events.put(("refresh_models", None))
        else:
            self.events.put(("model_install_done", f"Model installer exited with code {return_code}."))

    def _process_events(self) -> None:
        if self._closing:
            return

        while True:
            try:
                event, payload = self.events.get_nowait()
            except queue.Empty:
                break

            if event == "models_loaded":
                self._handle_models_loaded(payload)
            elif event == "assistant_message":
                self.messages.append({"role": "assistant", "content": payload})
                self._append_chat("assistant", f"Assistant: {payload}")
                self._set_status("Ready")
                self._set_busy(False)
            elif event == "hardware_loaded":
                profile, models = payload
                self._handle_hardware_loaded(profile, models)
            elif event == "hardware_error":
                self._set_text(self.hardware_text, payload)
                self._set_text(self.recommendation_text, "No recommendations available.")
                self.hardware_refresh_button.configure(state="normal")
                self._set_status(payload)
            elif event == "model_install_output":
                self._append_setup_log(payload)
            elif event == "model_install_done":
                self._append_setup_log(payload)
                self.pull_models_button.configure(state="normal")
                self.copy_install_button.configure(state="normal")
                self._set_status(payload)
            elif event == "refresh_models":
                self.refresh_models()
            elif event == "error":
                self._append_chat("system", payload)
                self._set_status(payload)
                self._set_busy(False)

        self.after(100, self._process_events)

    def _on_close(self) -> None:
        self._closing = True
        self._set_status("Closing...")
        self._stop_owned_ollama()
        self.destroy()

    def _stop_owned_ollama(self) -> None:
        process = self.ollama_process
        if process is None:
            return
        self.ollama_process = None
        if process.poll() is not None:
            return

        try:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=5)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        except OSError:
            try:
                process.terminate()
                process.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    process.kill()
                except OSError:
                    pass

    def _handle_models_loaded(self, models: list[str]) -> None:
        self.model_selector.configure(values=models)
        if models:
            current = self.model_selector.get()
            selected = current if current in models else models[0]
            self.model_selector.set(selected)
            self.active_model = self.active_model or selected
            if not self.messages:
                self._set_chat_text("")
                self._append_chat("system", f"Ready with {selected}.")
            self._set_status(f"Loaded {len(models)} local model(s).")
        else:
            self.model_selector.set("")
            self.active_model = ""
            self._set_status("No local models found. Run: ollama pull gemma3:270m")
        self._set_controls_idle()

    def _handle_hardware_loaded(self, profile: HardwareProfile, models: list[ModelRecommendation]) -> None:
        self.hardware_profile = profile
        self.recommended_models = models
        self._set_text(self.hardware_text, hardware_summary(profile))

        model_lines = [
            f"{model.name} - {model.use_case}\n  {model.note}"
            for model in models
        ]
        recommendation = f"{recommendation_reason(profile, models)}\n\n" + "\n\n".join(model_lines)
        self._set_text(self.recommendation_text, recommendation)
        self._set_text(self.install_command_text, installation_command(models))
        self.hardware_refresh_button.configure(state="normal")
        self.copy_install_button.configure(state="normal")
        self.pull_models_button.configure(state="normal")
        self._set_status("Hardware scan complete.")

    def _set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        self.refresh_button.configure(state=state)
        self.new_chat_button.configure(state=state)
        self.send_button.configure(state=state if busy else self._send_button_state())
        self.message_text.configure(state=state)

    def _set_controls_idle(self) -> None:
        self.refresh_button.configure(state="normal")
        self.new_chat_button.configure(state="normal")
        self.message_text.configure(state="normal")
        self.send_button.configure(state=self._send_button_state())

    def _send_button_state(self) -> str:
        return "normal" if self.model_selector.get().strip() else "disabled"

    def _set_chat_text(self, text: str) -> None:
        self.chat_text.configure(state="normal")
        self.chat_text.delete("1.0", "end")
        if text:
            self.chat_text.insert("end", text)
        self.chat_text.configure(state="disabled")

    def _append_chat(self, role: str, text: str) -> None:
        tag = role if role in {"user", "assistant", "system"} else "system"
        self.chat_text.configure(state="normal")
        if self.chat_text.index("end-1c") != "1.0":
            self.chat_text.insert("end", "\n\n")
        self.chat_text.insert("end", text, tag)
        self.chat_text.see("end")
        self.chat_text.configure(state="disabled")

    def _set_status(self, text: str) -> None:
        self.status_var.set(text)

    def _set_text(self, widget: tk.Text, text: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("end", text)
        widget.configure(state="disabled")

    def _append_setup_log(self, text: str) -> None:
        self.setup_log_text.configure(state="normal")
        if self.setup_log_text.index("end-1c") != "1.0":
            self.setup_log_text.insert("end", "\n")
        self.setup_log_text.insert("end", text)
        self.setup_log_text.see("end")
        self.setup_log_text.configure(state="disabled")

    def _ollama_get(self, path: str, timeout: int) -> dict[str, Any]:
        with request.urlopen(f"{OLLAMA_BASE_URL}{path}", timeout=timeout) as response:
            return self._read_json_response(response)

    def _ollama_post(self, path: str, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            f"{OLLAMA_BASE_URL}{path}",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with request.urlopen(req, timeout=timeout) as response:
            return self._read_json_response(response)

    def _read_json_response(self, response: Any) -> dict[str, Any]:
        raw = response.read().decode("utf-8")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Ollama returned invalid JSON.") from exc
        if not isinstance(data, dict):
            raise RuntimeError("Ollama returned an unexpected response.")
        return data

    def _format_error(self, prefix: str, exc: Exception) -> str:
        if isinstance(exc, (error.URLError, OSError, TimeoutError)):
            return f"{prefix}: cannot connect to Ollama at {OLLAMA_BASE_URL}."
        return f"{prefix}: {exc}"


def main() -> None:
    app = OllamaChatGui()
    app.mainloop()


if __name__ == "__main__":
    main()
