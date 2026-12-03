# -*- coding: utf-8 -*-
"""把一份 HTML 成品放进「总链接」（文件库），并推送上线。

用法：
  python publish.py "<文件绝对路径>" --board 抖音运营 --group 内容营销 [--title "标题"]
                    [--date 2026-12-03] [--no-git] [--no-push] [--dry-run]

做的事：算短链 id → 复制进仓库 → 更新 manifest.json → 重建 index.html
        → git 提交并推送 → 打印公网直链。
"""
import argparse
import datetime
import re
import shutil
import sys
from pathlib import Path

import lib


def pick_title(src: Path):
    """优先用 HTML 里的 <title>，去掉「· 文件库」这类尾巴。"""
    raw = src.read_text(encoding="utf-8", errors="replace")
    t = ""
    m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I)
    if m:
        t = re.sub(r"\s+", " ", m.group(1)).strip()
    t = re.sub(r"\s*[·\-|]\s*(文件库|总链接|输出报告)\s*$", "", t).strip()
    if not t or len(t) > 60:
        t = src.stem.replace("_", " · ")
    return t


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("src")
    ap.add_argument("--board", default=lib.DEFAULT_BOARD)
    ap.add_argument("--group", default=lib.DEFAULT_GROUP)
    ap.add_argument("--title")
    ap.add_argument("--date", help="YYYY-MM-DD，默认取文件修改日期")
    ap.add_argument("--no-git", action="store_true", help="只改本地文件，不提交")
    ap.add_argument("--no-push", action="store_true", help="提交但不推送")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    src = Path(a.src).expanduser()
    if not src.is_absolute():
        src = Path.cwd() / src
    if not src.exists():
        sys.exit("找不到文件：%s" % src)
    if src.suffix.lower() not in (".html", ".htm"):
        sys.exit("只收 HTML 成品：%s" % src)

    m = lib.load()
    g = lib.find_group(m, a.board, a.group)
    if g is None:
        lines = ["板块 / 子目录不存在：%s / %s" % (a.board, a.group), "可选："]
        for b, subs in lib.board_map(m).items():
            lines.append("  %s：%s" % (b, " / ".join(subs)))
        sys.exit("\n".join(lines))

    name = src.name
    did = lib.doc_id(name)
    title = a.title or pick_title(src)
    date = a.date or datetime.date.fromtimestamp(src.stat().st_mtime).isoformat()
    item = {"id": did, "title": title, "date": date,
            "bytes": src.stat().st_size, "src": str(src)}

    existed = False
    old = None
    for b in m["boards"]:
        for gg in b["groups"]:
            for i, it in enumerate(gg["items"]):
                if it["id"] == did:
                    existed = True
                    old = gg["items"].pop(i)
                    if b["name"] == a.board and gg["name"] == a.group and old.get("title"):
                        item["title"] = a.title or old["title"]
                    break
    g["items"].append(item)

    if a.dry_run:
        print("【演练】%s → %s/%s  id=%s  标题=%s" % (src.name, a.board, a.group, did, item["title"]))
        return

    shutil.copyfile(src, lib.REPO / (did + ".html"))
    n = lib.build(m)
    lib.save(m)

    url = lib.BASE_URL + did + ".html"
    print("%s %s/%s：%s" % ("更新" if existed else "新增", a.board, a.group, item["title"]))
    print("  直链：%s" % url)
    print("  总链接：%s（共 %d 份）" % (lib.BASE_URL, n))

    if a.no_git:
        print("  已改本地，未提交（--no-git）")
        return
    committed, pushed, note = lib.sync("%s《%s》（%s/%s）" % ("更新" if existed else "加", item["title"], a.board, a.group))
    if not committed:
        print("  无变化，跳过提交")
    elif pushed:
        print("  已推送%s，1-2 分钟后线上生效" % (" " + note if note else ""))
    else:
        print("  ⚠ 已本地提交，但 push 失败：%s" % (note.splitlines()[-1] if note else ""))
        print("  稍后重跑：python \"%s\" --no-git 之后手动 push，或" % __file__)
        print("  git -C \"%s\" -c http.curloptResolve=github.com:443:140.82.113.3 push origin master" % lib.REPO)


if __name__ == "__main__":
    main()
