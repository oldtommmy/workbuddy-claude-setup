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

# 记录后端目录 workbuddy_dir（保留已有 url/username/password 等配置）
# 用法：./install.sh [--native /path/to/workbuddy-native]
NATIVE_ARG=""
if [ "${1:-}" = "--native" ] && [ -n "${2:-}" ]; then NATIVE_ARG="$2"; fi
python3 - "$HERE" "$NATIVE_ARG" <<'PY'
import json, os, sys

here, explicit = sys.argv[1], sys.argv[2]
cands = []
if explicit:
    cands.append(explicit)
for c in (
    os.path.join(os.path.dirname(os.path.dirname(here)), "workbuddy-native"),  # 仓库内 workbuddy-api/
    os.path.expanduser("~/workbuddy-claude-setup/workbuddy-native"),
):
    cands.append(c)

chosen = ""
for c in cands:
    c = os.path.abspath(os.path.expanduser(c))
    if os.path.isfile(os.path.join(c, "workbuddy")):
        chosen = c
        break

cfg_dir = os.path.expanduser("~/.config/workbuddy")
cfg_path = os.path.join(cfg_dir, "config.json")
cfg = {}
if os.path.isfile(cfg_path):
    try:
        with open(cfg_path, encoding="utf-8") as f:
            cfg = json.load(f) or {}
    except Exception:
        cfg = {}
if chosen:
    if cfg.get("workbuddy_dir") != chosen:
        cfg["workbuddy_dir"] = chosen
        os.makedirs(cfg_dir, exist_ok=True)
        os.chmod(cfg_dir, 0o700)
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        os.chmod(cfg_path, 0o600)
    print(f"后端目录: {cfg_path} workbuddy_dir = {chosen}")
else:
    print("提示: 未自动找到 workbuddy-native（含 workbuddy 脚本），可稍后执行 "
          "./install.sh --native /path/to/workbuddy-native 或设置 WB_NATIVE_DIR")
PY

echo
echo "自检:   wb env                 （检查 Claude / cc-switch / Python / 后端，--json 给 agent）"
echo "试一下: wb doctor"
echo "斜杠命令: /wb-model          （新会话生效；当前会话可能要重开才进补全列表）"
echo "卸载:   rm -f $BIN/wb $BIN/wb-model $SKILLS_DIR/workbuddy-api $CMDS_DIR/wb-model.md"
