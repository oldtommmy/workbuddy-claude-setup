#!/bin/bash
# 重新编译 wb-api.app（需要 Xcode Command Line Tools）
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="${1:-$HERE/../wb-api.app}"
rm -rf "$OUT"
mkdir -p "$OUT/Contents/MacOS"
cp "$HERE/Info.plist" "$OUT/Contents/Info.plist"
swiftc -O -framework Cocoa "$HERE/main.swift" -o "$OUT/Contents/MacOS/wb-api-launcher"
chmod +x "$OUT/Contents/MacOS/wb-api-launcher"
codesign --force --deep --sign - "$OUT" >/dev/null 2>&1 || true
echo "已生成 $OUT"
