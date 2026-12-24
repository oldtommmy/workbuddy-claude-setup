#!/bin/bash
# 在新的机器上首次使用前运行：创建 .venv、安装面板依赖、生成上游 config.json、链接做任务脚本、按需编译二进制。
# 可重复执行（幂等）。需要 Python >= 3.11；二进制缺失或架构不匹配时需要 Go（brew install go）。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

PY="$(command -v python3 || true)"
if [ ! -x .venv/bin/python ]; then
  PY=""
  for c in /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3 "$(command -v python3 || true)"; do
    [ -n "$c" ] || continue
    if [ -x "$c" ] && "$c" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then PY="$c"; break; fi
  done
  [ -n "$PY" ] || { echo "需要 Python 3.11+（建议: brew install python@3.12）"; exit 1; }
  "$PY" -m venv .venv
fi
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -r app/server/requirements.txt

mkdir -p logs run data/manager data/workbuddy2api/auths data/workbuddy2api/data
CFG_DIR="$ROOT/data/workbuddy2api"
chmod +x "$ROOT/workbuddy" 2>/dev/null || true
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

# 做任务脚本（wb tasks run 依赖 app/upstream/scripts/task_runner.py）
if [ -d "$ROOT/app/upstream/scripts" ]; then
  ln -sfn ../../app/upstream/scripts "$CFG_DIR/scripts"
fi

# 上游二进制：仓库内置 arm64；缺失或架构与当前机器不符时用 Go 源码重建
BIN="$ROOT/bin/workbuddy2api"
ARCH="$(uname -m)"
need_build=0
if [ ! -f "$BIN" ]; then
  need_build=1
elif [ "$ARCH" != "arm64" ] && /usr/bin/file -b "$BIN" 2>/dev/null | grep -q "arm64" && ! /usr/bin/file -b "$BIN" 2>/dev/null | grep -q "x86_64"; then
  need_build=1
elif [ "$ARCH" = "arm64" ] && /usr/bin/file -b "$BIN" 2>/dev/null | grep -q "x86_64" && ! /usr/bin/file -b "$BIN" 2>/dev/null | grep -q "arm64"; then
  need_build=1
fi
if [ "${FORCE_GO_BUILD:-0}" = "1" ]; then need_build=1; fi
if [ "$need_build" = "1" ]; then
  GO="$(command -v go || echo /opt/homebrew/bin/go)"
  if [ -x "$GO" ]; then
    echo "正在用 Go 编译匹配 $ARCH 的 workbuddy2api ..."
    mkdir -p "$ROOT/bin"
    (cd "$ROOT/app/upstream" && "$GO" build -o "$BIN" ./cmd/server)
    chmod +x "$BIN"
  else
    echo "警告: $BIN 缺失或与 $ARCH 架构不匹配，且未找到 go。请先 brew install go 再重跑 bootstrap.sh"
    exit 1
  fi
fi
chmod +x "$BIN" 2>/dev/null || true
echo "环境已就绪: $ROOT/.venv  二进制: $BIN"
