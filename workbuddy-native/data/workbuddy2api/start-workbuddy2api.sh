#!/bin/bash
# 原生启动 workbuddy2api（上游）。被 workbuddy 控制脚本和面板「重载上游」调用；
# 必须立即返回，stdout -> server.out.log（逐请求对话行），stderr -> server.err.log（业务日志）。
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
DIR="$ROOT/data/workbuddy2api"
PIDFILE="$DIR/data/workbuddy2api.pid"
BIN="$ROOT/bin/workbuddy2api"
mkdir -p "$DIR/data"
if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then exit 0; fi
cd "$DIR" || exit 1
nohup "$BIN" -config "$DIR/config.json" >> "$DIR/data/server.out.log" 2>> "$DIR/data/server.err.log" </dev/null &
echo $! > "$PIDFILE"
for _ in $(seq 1 25); do
  if ! kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then rm -f "$PIDFILE"; exit 1; fi
  if /usr/bin/curl -s -o /dev/null -m 1 http://127.0.0.1:7863/healthz 2>/dev/null; then break; fi
  sleep 0.2
done
exit 0
