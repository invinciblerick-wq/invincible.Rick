#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8765}"

echo "============================================================"
echo " 台／中／美 進出口管制合規審查中心 (Web UI)"
echo " URL: http://${HOST}:${PORT}"
echo " 按 Ctrl+C 可停止伺服器"
echo "============================================================"

exec python3 webapp/server.py --host "$HOST" --port "$PORT"
