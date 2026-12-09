# -*- coding: utf-8 -*-
"""文件库（总链接）公共逻辑：读清单、渲染首页、跑 git。

权威数据只有一份：manifest.json。index.html 永远由 build 生成，不许手改。
"""
import os
import json
import hashlib
import datetime
import subprocess
from pathlib import Path

REPO = Path(os.environ.get("HUB_REPO") or r"D:\个人知识库\03_输出报告\_github_pages")
BASE_URL = "https://jiananchen1124.github.io/files/"
MANIFEST = REPO / "manifest.json"
TEMPLATE = REPO / "template.html"
INDEX = REPO / "index.html"

# 兜底板块：拿不准就放这里
DEFAULT_BOARD = "其他"
DEFAULT_GROUP = "未分类"

# 缓存区：非定版一律放这里，跟正式分区隔开
CACHE_BOARD = "缓存"
CACHE_GROUP = "草稿与中间版"
CACHE_GROUPS = ["历史快照", "草稿与中间版", "模板与样例", "旧项目"]


def ensure_cache_board(m):
    """清单里没有缓存区就补上；有就原样返回。"""
    for b in m["boards"]:
        if b.get("cache") or b["name"] == CACHE_BOARD:
            b["cache"] = True
            b["name"] = CACHE_BOARD
            have = {g["name"] for g in b["groups"]}
            for i, gname in enumerate(CACHE_GROUPS):
                if gname not in have:
                    b["groups"].append({"id": "s%s-%d" % (b["id"][1:], len(b["groups"])),
                                        "name": gname, "items": []})
            return b
    bid = "b%d" % len(m["boards"])
    b = {"id": bid, "name": CACHE_BOARD, "cache": True,
         "groups": [{"id": "s%s-%d" % (bid[1:], i), "name": g, "items": []}
                    for i, g in enumerate(CACHE_GROUPS)]}
    m["boards"].append(b)
    return b


def load():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def save(m):
    MANIFEST.write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def fmt_size(n):
    kb = max(int(n), 0) / 1024
    if kb >= 1024:
        return "%.1f MB" % (kb / 1024)
    return "%d KB" % round(kb)


def today():
    return datetime.date.today()


def fmt_date(iso):
    if not iso:
        return ""
    d = datetime.date.fromisoformat(iso)
    now = today()
    if d.year == now.year:
        return "%d月%d日" % (d.month, d.day)
    return "%d年%d月%d日" % (d.year, d.month, d.day)


def doc_id(name):
    """短链 id 规则：原文件名（含 .html）的 md5 前 10 位，跟历史一致。"""
    return hashlib.md5(name.encode("utf-8")).hexdigest()[:10]


def board_map(m):
    """{板块名: [子目录名...]}"""
    return {b["name"]: [g["name"] for g in b["groups"]] for b in m["boards"]}


def find_group(m, board, group):
    for b in m["boards"]:
        if b["name"] == board:
            for g in b["groups"]:
                if g["name"] == group:
                    return g
            return None
    return None


def _cards(items, board, group):
    out = []
    for it in sorted(items, key=lambda x: x.get("date") or "", reverse=True):
        key = "%s %s%s" % (it["title"], board, group)
        badge = ""
        try:
            fresh = (today() - datetime.date.fromisoformat(it["date"])).days <= 14
        except Exception:
            fresh = False
        if it.get("new") and fresh:
            badge = '<span class="new">NEW</span>'
        out.append(
            '<div class="cw" data-k="%s"><a class="card" href="%s" target="_blank">'
            '<div class="ct">%s%s</div><div class="cm">%s<span>%s</span></div></a>'
            '<button class="cp" type="button" data-c="%s：%s%s.html" '
            'title="点击复制「文件名：链接」">⧉</button></div>'
            % (esc(key).lower(), it["id"] + ".html", esc(it["title"]), badge,
               esc(fmt_date(it.get("date"))), fmt_size(it.get("bytes", 0)),
               esc(it["title"]), BASE_URL, it["id"])
        )
    return "".join(out)


def _nav(m):
    out = []
    for i, b in enumerate(m["boards"]):
        n = sum(len(g["items"]) for g in b["groups"])
        subs = "".join('<a href="#%s">%s<i>%d</i></a>' % (g["id"], esc(g["name"]), len(g["items"]))
                       for g in b["groups"])
        out.append(
            '<details class="drop" data-bi="%d"><summary>%s<span class="n">%d</span>'
            '<span class="car">▾</span></summary><div class="menu">'
            '<div class="mh">%s · %d 个子目录</div>%s</div></details>'
            % (i, esc(b["name"]), n, esc(b["name"]), len(b["groups"]), subs)
        )
    return "".join(out)


def _section(b):
    n = sum(len(g["items"]) for g in b["groups"])
    body = "".join(
        '<div class="grp" id="%s"><h3>%s<span class="cnt">%d</span></h3>'
        '<div class="grid">%s</div></div>'
        % (g["id"], esc(g["name"]), len(g["items"]), _cards(g["items"], b["name"], g["name"]))
        for g in b["groups"]
    )
    cls = "board cache" if b.get("cache") else "board"
    return ('<section class="%s" id="%s"><h2>%s<span class="bnum">%d 份</span></h2>%s</section>'
            % (cls, b["id"], esc(b["name"]), n, body))


def _boards(m):
    """定版分区在前；缓存区整体放到最后，用分隔带隔开。"""
    out, cache = [], []
    for b in m["boards"]:
        (cache if b.get("cache") else out).append(_section(b))
    html = "".join(out)
    if cache:
        html += ('<div class="cachezone"><div class="cache-hd">'
                 '<b>缓存区 · 非定版</b>'
                 '<span>历史版本、中间稿、每日自动快照、模板样例都放这里：'
                 '链接照样能开、能搜、能复制，但不算正式交付。定版请回上面 6 个分区。</span>'
                 '</div>%s</div>' % "".join(cache))
    return html


def render(m):
    total = sum(len(g["items"]) for b in m["boards"] for g in b["groups"])
    foot = m.get("note", "") + " · 版本 v%s" % m.get("version", "11")
    html = TEMPLATE.read_text(encoding="utf-8")
    html = (html.replace("{{COUNT}}", str(total))
                .replace("{{NAV}}", _nav(m))
                .replace("{{BOARDS}}", _boards(m))
                .replace("{{FOOT}}", esc(foot)))
    return html, total


def build(m=None):
    m = m or load()
    html, total = render(m)
    INDEX.write_text(html, encoding="utf-8")
    return total


def git(*args, check=True):
    r = subprocess.run(["git", "-C", str(REPO)] + list(args),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise RuntimeError((r.stdout or "") + (r.stderr or ""))
    return r


def _reachable(ip, port=443, timeout=2.0):
    import socket
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


# 国内网络下 github.com 解析出的 IP 常被挡；这些是实测能通的备选
PUSH_IPS = ["140.82.113.3", "20.205.243.166", "140.82.112.3",
            "140.82.114.3", "20.27.177.113", "20.200.245.247"]


def push():
    """先常规推；失败就挨个试能连的 GitHub IP（curloptResolve）。"""
    r = git("push", check=False)
    if r.returncode == 0:
        return True, ""
    err = (r.stderr or r.stdout or "").strip()
    for ip in PUSH_IPS:
        if not _reachable(ip):
            continue
        r2 = git("-c", "http.curloptResolve=github.com:443:%s" % ip,
                 "-c", "http.lowSpeedLimit=1000", "-c", "http.lowSpeedTime=30",
                 "push", check=False)
        if r2.returncode == 0:
            return True, "（默认线路不通，改走 %s）" % ip
    return False, err


def sync(message):
    """提交并推送；推送失败也不回滚，本地提交保留。"""
    git("add", "-A")
    r = git("commit", "-m", message, check=False)
    committed = r.returncode == 0
    pushed, note = push()
    return committed, pushed, note

