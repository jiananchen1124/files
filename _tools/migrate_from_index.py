# -*- coding: utf-8 -*-
"""一次性迁移：把老 index.html 拆成 template.html + manifest.json。

只在初始化时用；之后所有改动走 manifest.json + build.py。
"""
import datetime
import json
import re
import sys
from pathlib import Path

import lib

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else lib.INDEX
html = SRC.read_text(encoding="utf-8")

# ── 1. 拆模板 ─────────────────────────────────────────
tpl = html
tpl = tpl.replace("<title>文件库 · 共 75 份</title>", "<title>文件库 · 共 {{COUNT}} 份</title>")
tpl = re.sub(r'<span class="stat">共 \d+ 份 · 点板块看子目录 · 卡片右上角复制</span>',
             '<span class="stat">共 {{COUNT}} 份 · 点板块看子目录 · 卡片右上角复制</span>', tpl)
tpl = re.sub(r'<div class="nav">.*?</details>\s*</div>\n</div></div>',
             '<div class="nav">{{NAV}}</div>\n</div></div>', tpl, count=1, flags=re.S)
tpl = re.sub(r'(<div class="wrap">)\s*<section class="board".*?(<div class="foot">)',
             r'\1\n{{BOARDS}}\n\2', tpl, count=1, flags=re.S)
tpl = re.sub(r'<div class="foot">.*?</div>', '<div class="foot">{{FOOT}}</div>',
             tpl, count=1, flags=re.S)

foot_raw = re.search(r'<div class="foot">(.*?)</div>', html, re.S).group(1)
note = re.sub(r"\s*·\s*版本 v\d+\s*$", "", foot_raw).strip()
ver = int((re.search(r"版本 v(\d+)", foot_raw) or [None, "10"])[1])

# ── 2. 拆清单 ─────────────────────────────────────────
def pos_all(pat, s, flags=0):
    return [(m.group(1), m.group(2), m.start()) for m in re.finditer(pat, s, flags)]


boards = []
bmarks = pos_all(r'<section class="board" id="(b\d+)"><h2>([^<]*)<span class="bnum">[^<]*</span></h2>', html)
foot_at = html.index('<div class="foot">')
for i, (bid, bname, bat) in enumerate(bmarks):
    bend = bmarks[i + 1][2] if i + 1 < len(bmarks) else foot_at
    seg = html[bat:bend]
    gmarks = pos_all(r'<div class="grp" id="(s\d+-\d+)"><h3>([^<]*)<span class="cnt">[^<]*</span></h3>', seg)
    groups = []
    for j, (gid, gname, gat) in enumerate(gmarks):
        gend = gmarks[j + 1][2] if j + 1 < len(gmarks) else len(seg)
        gs = seg[gat:gend]
        items = []
        for cm in re.finditer(
                r'<a class="card" href="([^"]+)"[^>]*><div class="ct">(.*?)</div>'
                r'<div class="cm">([^<]*)<span>([^<]*)</span></div></a>', gs):
            fname, ct_html, dtext = cm.group(1), cm.group(2), cm.group(3)
            title = re.sub(r"<[^>]+>", "", re.sub(r'<span class="new">[^<]*</span>', "", ct_html)).strip()
            is_new = 'class="new"' in ct_html
            p = lib.REPO / fname
            nbytes = p.stat().st_size if p.exists() else 0
            iso = ""
            mm = re.match(r"(\d+)月(\d+)日", dtext.strip())
            if mm:
                year = datetime.date.fromtimestamp(p.stat().st_mtime).year if p.exists() else lib.today().year
                try:
                    iso = datetime.date(year, int(mm.group(1)), int(mm.group(2))).isoformat()
                except ValueError:
                    iso = ""
            items.append({"id": fname.replace(".html", ""), "title": title,
                          "date": iso, "bytes": nbytes, "src": "",
                          "new": is_new})
        groups.append({"id": gid, "name": gname, "items": items})
    boards.append({"id": bid, "name": bname, "groups": groups})

manifest = {"version": ver + 1, "note": note, "boards": boards}
(lib.REPO / "template.html").write_text(tpl, encoding="utf-8")
lib.save(manifest)

total = sum(len(g["items"]) for b in boards for g in b["groups"])
print("模板 %d 字节，占位符 %d 个" % (len(tpl), tpl.count("{{") // 1))
print("清单 %d 板块 / %d 份 / 目标版本 v%d" % (len(boards), total, manifest["version"]))

# ── 3. 回渲对比 ───────────────────────────────────────
out, n = lib.render(manifest)
import os
Path(os.environ.get("HUB_OUT", ".")) .mkdir(parents=True, exist_ok=True) if False else None
Path(os.environ.get("HUB_OUT", "index.rebuilt.html")).write_text(out, encoding="utf-8")
print("回渲 %d 份，%d 字节（原始 %d 字节）" % (n, len(out), len(html)))
