#!/usr/bin/env bash
# 安装 / 更新状态栏程序到 /usr/local/bin/cc-cost-statusline（需要管理员密码）
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)/cc-cost-statusline.py"
DST="/usr/local/bin/cc-cost-statusline"
sudo install -m 755 -o root -g wheel "$SRC" "$DST"
echo "已安装: $DST"
echo "测试命令:"
echo "  echo '{\"session_id\":\"\",\"model\":{\"id\":\"claude-sonnet-5\",\"display_name\":\"Sonnet 5\"}}' | $DST"
