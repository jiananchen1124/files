# -*- coding: utf-8 -*-
"""体检：哪些 HTML 成品还没进总链接。

用法：python report.py [--limit 60]
"""
import argparse
import hashlib
import re
import sys
from pathlib import Path

import lib

ROOTS = [
    Path(r"D:\工作文件夹\个人\SKILL"),
    Path(r"D:\工作文件夹\个人\健衡\output"),
    Path(r"D:\个人知识库\03_输出报告\output"),
]

# 不是成品的目录 / 文件
SKIP_DIR = re.compile(r"(\\\.tmp\\|\\\.dsh\\|\\node_modules\\|\\_github_pages\\|\\_旧版\\|"
                      r"\\_定稿归档\\|\\preview\\|\\assets\\|\\\.git\\)", re.I)

RULES = [
    (r"抖音|爆款|拆解|达人|分镜|蝉妈妈", "抖音运营"),
    (r"招聘|简历|薪资|薪酬|绩效|培训|OKR|人资|JD", "人力资源"),
    (r"产品|货盘|品类|SOP", "产品开发"),
    (r"供应链|库存|看板", "供应链"),
    (r"纠纷|投诉|律师|调解|法务|会议|主持|规划|数据|复盘", "经营管理"),
]


def suggest(name):
    for pat, board in RULES:
        if re.search(pat, name):
            return board
    return lib.DEFAULT_BOARD


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=80)
    a = ap.parse_args()

    seen = set()
    for f in lib.REPO.glob("*.html"):
        try:
            seen.add(hashlib.sha1(f.read_bytes()).hexdigest())
        except OSError:
            pass

    misses = []
    for root in ROOTS:
        if not root.exists():
            continue
        for p in root.rglob("*.html"):
            sp = str(p)
            if SKIP_DIR.search(sp):
                continue
            try:
                h = hashlib.sha1(p.read_bytes()).hexdigest()
            except OSError:
                continue
            if h in seen:
                continue
            misses.append(p)

    misses.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    print("未进总链接的 HTML：%d 份（按修改时间倒序，最多列 %d）\n" % (len(misses), a.limit))
    for p in misses[:a.limit]:
        st = p.stat()
        print("%s  %6s  [建议 %s]  %s" % (
            lib.fmt_date(__import__("datetime").date.fromtimestamp(st.st_mtime).isoformat()),
            lib.fmt_size(st.st_size), suggest(p.name), p))


if __name__ == "__main__":
    main()
