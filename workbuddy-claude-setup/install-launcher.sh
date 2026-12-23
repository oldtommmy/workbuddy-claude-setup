#!/bin/bash
# 把 wb-api.app 安装到桌面，并记录 workbuddy-native 的实际路径
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="${1:-$(cd "$HERE/../workbuddy-native" 2>/dev/null && pwd || true)}"
if [ -z "${ROOT:-}" ] || [ ! -x "$ROOT/workbuddy" ]; then
  echo "找不到 workbuddy-native（可传入路径: $0 /path/to/workbuddy-native）"
  exit 1
fi
mkdir -p "$HOME/.config/wb-api"
printf '%s\n' "$ROOT" > "$HOME/.config/wb-api/root"
DST="$HOME/Desktop/wb-api.app"
SRC="$HERE/../wb-api.app"
rm -rf "$DST"
if [ -d "$SRC" ]; then
  cp -R "$SRC" "$DST"
elif command -v swiftc >/dev/null 2>&1 && [ -f "$HERE/../launcher/main.swift" ]; then
  "$HERE/../launcher/build.sh" "$DST"
else
  echo "缺少预编译的 wb-api.app 且没有 swiftc，跳过桌面图标"
  exit 1
fi
echo "已安装桌面启动器: $DST  (指向 $ROOT)"
