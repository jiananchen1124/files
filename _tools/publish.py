# -*- coding: utf-8 -*-
"""把一份 HTML 放进「总链接」（文件库），并推送上线。

用法：
  # 定版：进 6 个正式分区
  python publish.py "<文件>" --board 抖音运营 --group 内容营销 [--title "标题"]

  # 非定版（历史版本 / 中间稿 / 每日快照 / 模板样例）：进缓存区
  python publish.py "<文件>" --cache [--group 历史快照] [--title "标题"]

选项：--date 2026-12-03  --no-git  --no-push  --dry-run

做的事：算短链 id → 复制进仓库 → 更新 manifest.json → 重建 index.html
        → git 提交并推送 → 打印公网直链。
"""
import argparse
import datetime
import hashlib
import re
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
    ap.add_argument("--group", default=None, help="子目录；不填时：缓存区=草稿与中间版，其他=未分类")
    ap.add_argument("--cache", action="store_true", help="放进缓存区（非定版）")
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

    # --cache 一律落到缓存区（非定版）
    if a.cache:
        a.board = lib.CACHE_BOARD
        if a.group in (None, lib.DEFAULT_GROUP) or not a.group:
            a.group = lib.CACHE_GROUP

    g = lib.find_group(m, a.board, a.group)
    if g is None:
        lines = ["板块 / 子目录不存在：%s / %s" % (a.board, a.group), "可选："]
        for b, subs in lib.board_map(m).items():
            lines.append("  %s：%s" % (b, " / ".join(subs)))
        sys.exit("\n".join(lines))

    name = src.name
    src_key = str(src)
    data = src.read_bytes()

    # 1) 同一个源文件重生成 → 沿用旧 id，原地更新（消息里也算“更新”）
    did, existed, old = None, False, None
    for b in m["boards"]:
        for gg in b["groups"]:
            for i, it in enumerate(gg["items"]):
                if it.get("src") and str(Path(it["src"])) == src_key:
                    did, existed, old = it["id"], True, gg["items"].pop(i)
                    break
            if did:
                break
        if did:
            break

    # 2) 没登记过：按文件名算 id；若撞上别的内容（同名不同文件）就加路径后缀
    if did is None:
        did = lib.doc_id(name)
        target = lib.REPO / (did + ".html")
        if target.exists() and target.read_bytes() != data:
            did = hashlib.md5((name + "|" + src_key).encode("utf-8")).hexdigest()[:10]
        for b in m["boards"]:
            for gg in b["groups"]:
                for i, it in enumerate(gg["items"]):
                    if it["id"] == did:
                        existed, old = True, gg["items"].pop(i)
                        break

    title = a.title or (old.get("title") if old else "") or pick_title(src)
    date = a.date or datetime.date.fromtimestamp(src.stat().st_mtime).isoformat()
    item = {"id": did, "title": title, "date": date,
            "bytes": len(data), "src": src_key}
    g["items"].append(item)

    if a.dry_run:
        print("【演练】%s → %s/%s  id=%s  标题=%s" % (src.name, a.board, a.group, did, item["title"]))
        return

    (lib.REPO / (did + ".html")).write_bytes(data)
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
