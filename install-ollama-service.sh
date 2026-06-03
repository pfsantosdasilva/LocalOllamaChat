#!/usr/bin/env bash
set -euo pipefail

cd "/home/p/Desktop/ Engineer Projects/12-Local agents"

if ! command -v ollama >/dev/null 2>&1; then
  echo "ollama is not installed or not on PATH." >&2
  exit 1
fi

if systemctl cat ollama.service >/dev/null 2>&1; then
  if systemctl is-enabled --quiet ollama.service && systemctl is-active --quiet ollama.service; then
    systemctl status ollama.service --no-pager
    exit 0
  fi

  sudo systemctl enable --now ollama.service
  systemctl status ollama.service --no-pager
  exit 0
fi

sudo install -m 0644 ollama.service /etc/systemd/system/ollama.service
sudo systemctl daemon-reload
sudo systemctl enable --now ollama.service
systemctl status ollama.service --no-pager
