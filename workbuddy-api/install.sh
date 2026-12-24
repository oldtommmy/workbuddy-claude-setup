#!/bin/bash
# 安装 wb CLI 和 workbuddy-api skill（符号链接到用户目录）
# 可重复执行；卸载见文末提示。
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
BIN="${WB_BIN_DIR:-$HOME/.local/bin}"
SKILLS_DIR="$HOME/.claude/skills"
SKILL_SRC="$HERE/skills/workbuddy-api"

chmod +x "$HERE/cli/wb"
mkdir -p "$BIN"
ln -sf "$HERE/cli/wb" "$BIN/wb"
echo "CLI:   $BIN/wb -> $HERE/cli/wb"

mkdir -p "$SKILLS_DIR"
# 迁移旧名字：旧链接若指向本仓库的 skill 目录则移除
if [ -L "$SKILLS_DIR/workbuddy" ]; then
  old_target="$(readlink "$SKILLS_DIR/workbuddy" || true)"
  case "$old_target" in
    "$HERE/skill"|"$HERE/skills/workbuddy-api") rm -f "$SKILLS_DIR/workbuddy" ;;
  esac
fi
if [ -e "$SKILLS_DIR/workbuddy-api" ] && [ ! -L "$SKILLS_DIR/workbuddy-api" ]; then
  echo "已存在真实目录 $SKILLS_DIR/workbuddy-api，跳过 skill 链接（可手动备份后删除再重跑）" >&2
else
  ln -sfn "$SKILL_SRC" "$SKILLS_DIR/workbuddy-api"
  echo "Skill: $SKILLS_DIR/workbuddy-api -> $SKILL_SRC"
fi

case ":$PATH:" in
  *":$BIN:"*) ;;
  *) echo "提示: $BIN 不在 PATH 里，请把它加进 PATH（或直接用 $HERE/cli/wb）" ;;
esac

echo
echo "试一下: wb doctor"
echo "卸载:   rm -f $BIN/wb $SKILLS_DIR/workbuddy-api"
