#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 JSON 渲染花田摆法单卡 + 总览。

spec.json 示例：
{
  "date": "2026-12-22",
  "out_dir": "<KB>/规划/图/example-2026-12-22",
  "poster": {"file": "00-总览.png", "tag": "星布谷地 · 2026-12-22", "title": "今日升级方案", "subtitle": "..."},
  "cards": [{"file": "01-....png", "tone": "blue", "tag": "...", "title": "...", "subtitle": "...",
             "layout": ["AAA", "BBB", "AA."], "score": 24,
             "symbols": {"A": {"sp": "stock", "color": "嫣夜", "label": "嫣夜紫罗兰"}, "B": {...}},
             "note": "...", "footer_date": "2026-12-22"}]
}
"""
import argparse
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_kit as ck


def main(argv=None):
    ap = argparse.ArgumentParser(description="渲染花田摆法卡与总览")
    ap.add_argument("spec", help="摆法卡片批次 JSON")
    ap.add_argument("--out-dir", help="覆盖 spec.out_dir")
    ap.add_argument("--no-poster", action="store_true")
    a = ap.parse_args(argv)
    spec = json.load(open(a.spec, encoding="utf-8"))
    kit = ck.Kit()
    out_dir = a.out_dir or spec["out_dir"]
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for p in spec["cards"]:
        im = kit.render_layout_card(p)
        fp = os.path.join(out_dir, p["file"])
        im.save(fp)
        paths.append(fp)
        cnt = {k: sum(row.count(k) for row in p["layout"]) for k in p["symbols"]}
        print("OK", p["file"], "理论", p["score"], "用花", cnt)
    if not a.no_poster:
        po = spec["poster"]
        kit.compose_poster(paths, os.path.join(out_dir, po["file"]), po["tag"], po["title"],
                           po["subtitle"], po.get("footer"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
