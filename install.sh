#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAUNCHER="$APP_DIR/LocalOllamaChat"
INSTALLER="$APP_DIR/installer.py"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICON_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons"
BIN_DIR="$HOME/.local/bin"
DESKTOP_FILE="$DESKTOP_DIR/local-ollama-chat.desktop"
ICON_TARGET="$ICON_DIR/local-ollama-chat.png"

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 is required." >&2
  exit 1
fi

if [ "${1:-}" != "--cli" ]; then
  if [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; then
    exec python3 "$INSTALLER"
  fi

  cat <<MSG
No graphical session was detected, so the GUI installer cannot open.
Run this inside your Lubuntu desktop session, or use the terminal installer:
  ./install.sh --cli
MSG
  exit 1
fi

chmod +x "$LAUNCHER" "$APP_DIR/install-models.sh" "$APP_DIR/recommend_models.py" "$INSTALLER"
mkdir -p "$DESKTOP_DIR" "$ICON_DIR" "$BIN_DIR"
install -m 0644 "$APP_DIR/assets/llama-icon.png" "$ICON_TARGET"
ln -sfn "$LAUNCHER" "$BIN_DIR/LocalOllamaChat"

cat > "$DESKTOP_FILE" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Local Ollama Chat
Comment=Chat with local Ollama models
Exec="$LAUNCHER"
Icon=$ICON_TARGET
Terminal=false
Categories=Development;Utility;
StartupNotify=true
DESKTOP

chmod +x "$DESKTOP_FILE"
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi

cat <<DONE
Local Ollama Chat installed for this user.

Launch it from your app menu, or run:
  LocalOllamaChat

If that command is not found, add this to your shell profile:
  export PATH="$BIN_DIR:\$PATH"

Before first use, install Ollama and pull recommended models:
  ./install-models.sh --recommended
DONE
