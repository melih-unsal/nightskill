#!/usr/bin/env bash
# Starts the nightskill daemon on macOS, so nightskill can learn Mac apps through the
# Accessibility API. Best run inside a macOS VM (for example tart or UTM), so the agents
# explore a throwaway desktop.
#
#   scripts/macos/start-daemon.sh [PORT]
#
# The first run asks for two permissions in System Settings > Privacy & Security:
# Accessibility (read the UI and send input) and Screen Recording (screenshots).
# Give them to the app this runs in (Terminal, iTerm, ...), then start it again.
set -euo pipefail
PORT="${1:-7101}"
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="${PYTHON:-python3.12}"
command -v "$PY" >/dev/null || { echo "Python 3.12 is needed: brew install python@3.12 (or set PYTHON=...)"; exit 1; }

[ -d "$REPO/.venv-daemon" ] || "$PY" -m venv "$REPO/.venv-daemon"
"$REPO/.venv-daemon/bin/python" -m pip install --quiet --upgrade pip
"$REPO/.venv-daemon/bin/python" -m pip install --quiet -e "$REPO[macos]"

: "${NIGHTSKILL_DAEMON_TOKEN:=$(openssl rand -hex 12)}"
export NIGHTSKILL_DAEMON_TOKEN
IP="$(ipconfig getifaddr en0 2>/dev/null || echo localhost)"
echo
echo "Add this to .env on the machine that runs docker compose, then restart api and worker:"
echo "  NIGHTSKILL_EXTRA_SLOTS=mac1=http://${IP}:${PORT}      (same Mac: http://host.docker.internal:${PORT})"
echo "  NIGHTSKILL_DAEMON_TOKEN=${NIGHTSKILL_DAEMON_TOKEN}"
echo
exec "$REPO/.venv-daemon/bin/nightskill" daemon --host 0.0.0.0 --port "$PORT"
