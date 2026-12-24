#!/bin/bash
# 安装 wb CLI、/wb-model 斜杠命令和 workbuddy-api skill（符号链接到用户目录）
# 可重复执行；卸载见文末提示。
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
BIN="${WB_BIN_DIR:-$HOME/.local/bin}"
SKILLS_DIR="$HOME/.claude/skills"
SKILL_SRC="$HERE/skills/workbuddy-api"
CMDS_DIR="$HOME/.claude/commands"

chmod +x "$HERE/cli/wb" "$HERE/cli/wb-model"
mkdir -p "$BIN"
ln -sf "$HERE/cli/wb" "$BIN/wb"
echo "CLI:   $BIN/wb -> $HERE/cli/wb"
ln -sf "$HERE/cli/wb-model" "$BIN/wb-model"
echo "CLI:   $BIN/wb-model -> $HERE/cli/wb-model"

mkdir -p "$CMDS_DIR"
CMD_SRC="$HERE/commands/wb-model.md"
if [ -e "$CMDS_DIR/wb-model.md" ] && [ ! -L "$CMDS_DIR/wb-model.md" ]; then
  echo "已存在真实文件 $CMDS_DIR/wb-model.md，跳过斜杠命令链接（可手动备份后删除再重跑）" >&2
else
  ln -sfn "$CMD_SRC" "$CMDS_DIR/wb-model.md"
  echo "Command: $CMDS_DIR/wb-model.md -> $CMD_SRC  (Claude 里用 /wb-model)"
fi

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
echo "斜杠命令: /wb-model          （新会话生效；当前会话可能要重开才进补全列表）"
echo "卸载:   rm -f $BIN/wb $BIN/wb-model $SKILLS_DIR/workbuddy-api $CMDS_DIR/wb-model.md"
