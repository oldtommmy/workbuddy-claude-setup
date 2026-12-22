#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给 Claude 桌面端写入 / 移除状态栏配置（configLibrary 当前生效的配置文件）。

用法:
  python3 configure.py                          # 写入顶层 sessionStatusLine
  python3 configure.py --command /path/to/bin   # 指定程序路径
  python3 configure.py --remove                 # 移除
  python3 configure.py --library <dir>          # 手动指定 configLibrary 目录

注意: sessionStatusLine 必须在 JSON 顶层，不能放在 "appearance" 里面（桌面端不认 "appearance"，
日志会写 Ignoring local configuration value "appearance"）。修改后需重启 Claude 桌面端。
"""
import argparse
import json
import os
import shutil
import sys
import time

DEFAULT_CMD = "/usr/local/bin/cc-cost-statusline"
LIB_CANDIDATES = [
    os.path.expanduser("~/Library/Application Support/Claude-3p/configLibrary"),
    os.path.expanduser("~/Library/Application Support/Claude/configLibrary"),
]


def find_library(explicit=None):
    for d in ([explicit] if explicit else LIB_CANDIDATES):
        meta = os.path.join(d, "_meta.json")
        if not os.path.isfile(meta):
            continue
        with open(meta, "r", encoding="utf-8") as f:
            m = json.load(f)
        applied = m.get("appliedId")
        if applied and os.path.isfile(os.path.join(d, applied + ".json")):
            return os.path.join(d, applied + ".json")
    sys.exit("找不到生效的 configLibrary 配置（试过: %s）" % ", ".join(LIB_CANDIDATES))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--command", default=DEFAULT_CMD)
    ap.add_argument("--remove", action="store_true")
    ap.add_argument("--library", default=None)
    args = ap.parse_args()

    cfg = find_library(args.library)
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
    print("请重启 Claude 桌面端。程序文件及各级父目录需 root 所有且组/其他不可写（/usr/local/bin 默认满足）。")


if __name__ == "__main__":
    main()
