# -*- coding: utf-8 -*-
"""全盘归档：把所有还没进总链接的 HTML 扫进缓存区（非定版）。

    python scan_import.py            # 演练，只列不写
    python scan_import.py --apply    # 真写，并重建首页
    python scan_import.py --apply --git   # 写完提交推送

去重：内容已经存在于仓库任意页面的，跳过。
分类：历史版本 / 每日快照 / 备份 → 历史快照；模板·样例·原型 → 模板与样例；
      旧项目（FDE / 工作台 / 选题智脑） → 旧项目；其余 → 草稿与中间版。
"""
import hashlib
import re
import sys
import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

ROOTS = [Path(r"D:\工作文件夹"), Path(r"D:\个人知识库")]
NOISE = ("\\.git\\", "\\node_modules\\", "\\__pycache__\\", "_github_pages",
         "\\_acl", "\\acl-recovery", "\\.tmp\\", "\\pip-", "\\site-packages\\",
         "\\backup-", "\\Attachments\\", "\\dsh-runtimes\\")

SNAP = ("_历史版本", "历史版本", "_旧版", "旧版", "shadow", "试版", "备份", "- 副本", "_backup")
TPL = ("模板", "template", "样例", "示例", "demo", "prototype", "原型", "redesign", "风格对比")
OLD = ("\\fde\\", "工作台", "蓝图", "选题智脑", "dify", "流程图-交付")


def classify(p: Path):
    s, n = str(p).lower(), p.name.lower()
    if any(k.lower() in s for k in SNAP):
        return "历史快照"
    if any(k in n for k in TPL):
        return "模板与样例"
    if any(k in s for k in OLD):
        return "旧项目"
    if re.search(r"(日报|每日|快照)|_\d{8}", n):
        return "历史快照"
    return "草稿与中间版"


def title_of(p: Path):
    try:
        raw = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        raw = ""
    m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I)
    t = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
    t = re.sub(r"\s*[·\-|]\s*(文件库|总链接|输出报告)\s*$", "", t).strip()
    if not t or len(t) > 50:
        t = p.stem.replace("_", " · ")
    # 去掉标题里已有的日期尾巴，统一在末尾补一次
    t = re.sub(r"\s*[·\-_ ]?(20\d{2})[-_]?(\d{2})[-_]?(\d{2})\s*$", "", t).strip()
    d = re.search(r"(20\d{6})", p.stem)
    if d:
        t = "%s · %s-%s-%s" % (t, d.group(1)[:4], d.group(1)[4:6], d.group(1)[6:])
    else:
        t = "%s · %s" % (t, datetime.date.fromtimestamp(p.stat().st_mtime).isoformat())
    return t


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    apply = "--apply" in sys.argv
    do_git = "--git" in sys.argv
    limit = None
    for a in sys.argv:
        if a.startswith("--limit="):
            limit = int(a.split("=")[1])

    repo_hash = {}

    m = lib.load()
    board = lib.ensure_cache_board(m)

    if apply and "--reset" in sys.argv:
        keep = {it["id"] for b in m["boards"] if not b.get("cache")
                for g in b["groups"] for it in g["items"]}
        dropped = 0
        for g in board["groups"]:
            for it in g["items"]:
                f = lib.REPO / (it["id"] + ".html")
                if it["id"] not in keep and f.exists():
                    f.unlink()
                    dropped += 1
            g["items"] = []
        print("已清空缓存区（删掉 %d 个文件，重来）" % dropped)

    for f in lib.REPO.glob("*.html"):
        repo_hash[hashlib.sha1(f.read_bytes()).hexdigest()] = f.name

    groups = {g["name"]: g for g in board["groups"]}
    titles = {it["title"] for g in board["groups"] for it in g["items"]}   # 缓存区整体去重

    cands = []
    for root in ROOTS:
        if not root.exists():
            continue
        for p in root.rglob("*.html"):
            sp = str(p)
            if any(n.lower() in sp.lower() for n in NOISE):
                continue
            try:
                data = p.read_bytes()
            except OSError:
                continue
            h = hashlib.sha1(data).hexdigest()
            if h in repo_hash:          # 内容已存在（含同名副本），跳过
                continue
            repo_hash[h] = p.name       # 同一次扫描里也去重
            cands.append((p, data))

    cands.sort(key=lambda x: x[0].stat().st_mtime, reverse=True)
    if limit:
        cands = cands[:limit]

    total_mb = sum(len(d) for _, d in cands) / 1048576
    print("%s：%d 份，%.1f MB" % ("导入" if apply else "演练", len(cands), total_mb))
    if not apply:
        for p, d in cands[:15]:
            print("  [%s] %s  %.1f MB" % (classify(p), p, len(d) / 1048576))
        if len(cands) > 15:
            print("  …… 还有 %d 份" % (len(cands) - 15))
        print("\n加 --apply 才会写。")
        return

    added = 0
    for p, data in cands:
        gname = classify(p)
        g = groups[gname]
        name = p.name
        did = lib.doc_id(name)
        target = lib.REPO / (did + ".html")
        if target.exists() and target.read_bytes() != data:
            did = hashlib.md5((name + "|" + str(p)).encode("utf-8")).hexdigest()[:10]
            target = lib.REPO / (did + ".html")   # 换 id 就要换落点，否则覆盖别人的文件
        title = title_of(p)
        if title in titles:                 # 缓存区内重名：先补路径尾段，再补序号
            tail = " > ".join(p.parts[-3:-1])
            title = "%s（%s）" % (title, tail)
            n2 = 2
            while title in titles:
                title = "%s（%s·%d）" % (title_of(p), tail, n2)
                n2 += 1
        titles.add(title)
        target.write_bytes(data)
        g["items"].append({"id": did, "title": title,
                           "date": datetime.date.fromtimestamp(p.stat().st_mtime).isoformat(),
                           "bytes": len(data), "src": str(p), "cache": True})
        added += 1

    n = lib.build(m)
    lib.save(m)
    print("已导入 %d 份；总链接现在共 %d 份（缓存区 %d 份）"
          % (added, n, sum(len(g["items"]) for g in board["groups"])))

    if do_git:
        committed, pushed, note = lib.sync("归档：%d 份非定版进缓存区" % added)
        print("提交 %s，推送 %s %s" % (committed, pushed, note))


if __name__ == "__main__":
    main()

