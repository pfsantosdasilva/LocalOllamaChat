#!/usr/bin/env bash
set -euo pipefail

if ! command -v ollama >/dev/null 2>&1; then
  cat >&2 <<MSG
Ollama is not installed or is not on PATH.
Install it first from https://ollama.com/download, then run this script again.
MSG
  exit 1
fi

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ "$#" -gt 0 ] && [ "$1" = "--recommended" ]; then
  shift
  if [ "$#" -gt 0 ]; then
    echo "--recommended does not accept extra model names." >&2
    exit 1
  fi
  mapfile -t models < <(python3 "$APP_DIR/recommend_models.py" --names --limit 3)
elif [ "$#" -gt 0 ]; then
  models=("$@")
else
  models=("gemma3:270m")
fi

if [ "${#models[@]}" -eq 0 ]; then
  echo "No models were recommended for this machine." >&2
  exit 1
fi

echo "Models to pull:"
printf "  %s\n" "${models[@]}"
echo

for model in "${models[@]}"; do
  echo "Pulling $model"
  ollama pull "$model"
done

echo
ollama list
