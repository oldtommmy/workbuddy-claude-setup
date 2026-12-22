#!/bin/bash
# 在新的机器上首次使用前运行：创建 .venv 并安装面板依赖（需要 Python >= 3.11）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
if [ ! -x .venv/bin/python ]; then
  PY=""
  for c in /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
    if [ -x "$c" ] && "$c" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then PY="$c"; break; fi
  done
  [ -n "$PY" ] || { echo "需要 Python 3.11+"; exit 1; }
  "$PY" -m venv .venv
fi
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -r app/server/requirements.txt
mkdir -p logs run data/manager data/workbuddy2api/auths data/workbuddy2api/data
CFG_DIR="$ROOT/data/workbuddy2api"
chmod +x "$CFG_DIR"/*.sh 2>/dev/null || true
if [ ! -f "$CFG_DIR/config.json" ]; then
  if [ -f "$CFG_DIR/config.example.json" ]; then
    cp "$CFG_DIR/config.example.json" "$CFG_DIR/config.json"
  elif [ -f "$ROOT/app/upstream/config.example.json" ]; then
    cp "$ROOT/app/upstream/config.example.json" "$CFG_DIR/config.json"
  fi
  if [ -f "$CFG_DIR/config.json" ]; then
    .venv/bin/python - "$CFG_DIR/config.json" <<'PY'
import json, secrets, sys
p = sys.argv[1]
d = json.load(open(p, encoding="utf-8"))
d["api_key"] = secrets.token_hex(24)
json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
    chmod 600 "$CFG_DIR/config.json"
    echo "已生成 config.json（随机 api_key）"
  fi
fi
echo "环境已就绪: $ROOT/.venv"
