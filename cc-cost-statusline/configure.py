#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给 Claude 桌面端写入 / 移除状态栏配置（configLibrary 当前生效的配置文件）。

用法:
  python3 configure.py                  # 添加顶层 sessionStatusLine（默认命令 /usr/local/bin/cc-cost-statusline）
  python3 configure.py --command /path  # 指定程序路径
  python3 configure.py --remove         # 移除配置

注意: sessionStatusLine 必须放在 JSON 顶层（不是 "appearance" 里面）。
修改后需要重启 Claude 桌面端。
"""
import argparse
import json
import os
import shutil
import sys
import time

BASE = os.path.expanduser("~/Library/Application Support/Claude-3p/configLibrary")
DEFAULT_CMD = "/usr/local/bin/cc-cost-statusline"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--command", default=DEFAULT_CMD)
    ap.add_argument("--remove", action="store_true")
    args = ap.parse_args()

    meta_path = os.path.join(BASE, "_meta.json")
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    applied = meta.get("appliedId")
    if not applied:
        sys.exit("未找到生效的配置 id（_meta.json 里没有 appliedId）")
    cfg = os.path.join(BASE, applied + ".json")
    if not os.path.exists(cfg):
        sys.exit("配置文件不存在: %s" % cfg)

    with open(cfg, "r", encoding="utf-8") as f:
        data = json.load(f)

    bak = cfg + ".bak-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(cfg, bak)
    print("已备份:", bak)

    # 清理以前误放在 appearance 下的配置
    if isinstance(data.get("appearance"), dict) and "sessionStatusLine" in data["appearance"]:
        data["appearance"].pop("sessionStatusLine", None)
        if not data["appearance"]:
            data.pop("appearance")

    if args.remove:
        data.pop("sessionStatusLine", None)
        print("已移除 sessionStatusLine")
    else:
        data["sessionStatusLine"] = {"command": args.command}
        print("已写入顶层 sessionStatusLine:", data["sessionStatusLine"])

    with open(cfg, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("配置:", cfg)
    print("请重启 Claude 桌面端使其生效。")
    print("注意: 程序文件及其各级父目录必须属于 root 且不可被组/其他用户写（/usr/local/bin 默认满足）。")


if __name__ == "__main__":
    main()
