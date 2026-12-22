#!/usr/bin/env bash
# 卸载状态栏程序（配置文件里的 sessionStatusLine 需要手动删除或运行 configure.py --remove）
set -euo pipefail
sudo rm -f /usr/local/bin/cc-cost-statusline
echo "已删除 /usr/local/bin/cc-cost-statusline"
