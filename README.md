# Local Ollama Chat

A local desktop chat app for talking to installed Ollama models through a graphical interface. The app lists local models, lets the user choose one, and sends chat messages to Ollama on `http://localhost:11434`.

## Install From GitHub

1. Download or clone this repository, then enter the project folder:

       git clone <your-github-repo-url>
       cd <repo-folder>

2. Install Python 3. On Debian, Ubuntu, or Lubuntu, install Tkinter if it is missing:

       sudo apt install python3-tk

3. Install Ollama from the official download page:

       https://ollama.com/download

   Linux users can also follow the official Linux docs:

       https://docs.ollama.com/linux

4. From this project folder, open the graphical installer:

       ./install.sh

   The installer window shows environment checks, hardware recommendations, installation progress, and model commands. Click `Install App` to register the desktop-menu entry, install the icon, and create `~/.local/bin/LocalOllamaChat`. On Lubuntu, the app is categorized under Programming/Development.

   For terminal-only installation, run:

       ./install.sh --cli

5. In the installer window, review the hardware recommendation. It recommends Ollama models based on RAM, CPU, disk space, and detected NVIDIA VRAM.

6. Click `Pull Recommended Models` in the installer, pull recommended models from the app Setup tab later, or run the terminal installer:

       ./install-models.sh --recommended

   You can also pull explicit models:

       ./install-models.sh llama3.2:1b qwen2.5-coder:3b

   Do not use `sudo` for `ollama pull` unless your Ollama service setup specifically requires it. Pulling with sudo can put models under a different server/user than the desktop app uses.

   By default this pulls `gemma3:270m`, a small text model. You can still pull other models manually:

       ollama pull gemma3:270m

   Model pages:

       https://ollama.com/library/gemma3
       https://ollama.com/library/llama3.2

## Run

Launch `Local Ollama Chat` from your app menu, double-click `LocalOllamaChat`, or run:

    ./LocalOllamaChat

You can also run the Python file directly:

    python3 app.py

## Ollama Behavior

The app connects to `http://localhost:11434`. If Ollama is installed but not running, the app starts `ollama serve` in the background and keeps ownership of that process. When you close the app window, it stops only the `ollama serve` process it started.

If you run Ollama as a system service yourself, the app will use that existing server and will not stop the system service when the window closes.

## Optional System Service

For an always-on Ollama server, install the included systemd service:

    ./install-ollama-service.sh

This is optional. Use it only if you want Ollama to keep running outside the app.

## Using the App

1. Open Local Ollama Chat.
2. Open Setup and scan hardware if you have not installed models yet.
3. Pull recommended models from the Setup tab or run `./install-models.sh --recommended`.
4. Return to Chat and press Refresh.
5. Choose a model from the dropdown.
6. Type a message.
7. Press Send.

Press New Chat to clear the conversation. Changing the model starts a new chat on the next sent message.

## Troubleshooting

- If the status says Ollama cannot be reached, install Ollama or run `ollama serve` manually, then press Refresh.
- If no models are listed, open Setup and pull recommended models, run `./install-models.sh --recommended`, or run `ollama pull gemma3:270m`, then press Refresh.
- If Tkinter is missing, install `python3-tk`.
- Generation requests wait up to 300 seconds by default. To change that, launch with `OLLAMA_GENERATE_TIMEOUT` set to another number of seconds.
