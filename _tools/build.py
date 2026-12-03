# -*- coding: utf-8 -*-
"""从 manifest.json 重新生成 index.html。单独跑：python build.py"""
import sys
import lib

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = lib.load()
    n = lib.build(m)
    print("已重建 index.html：%d 份 / %d 个板块" % (n, len(m["boards"])))
