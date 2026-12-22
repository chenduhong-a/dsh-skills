#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""渲染「今日杂交收获」海报；可选直接把库存 JSON 里 harvestYYYYMMDD 转成 spec。

推荐：把 spec 存到 <KB>/规划/今日收获-<日期>.json，然后
  python harvest_card.py <KB>/规划/今日收获-2026-12-22.json
快速：
  python harvest_card.py --inventory <KB>/规划/我的花种-2026-12-22.json --date 2026-12-22
spec 字段：date,title?,subtitle?,items[{species,color,count,new?,note?}],next_steps?,next_title?,out?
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


def spec_from_inventory(kit, inv, day):
    key = "harvest" + day.replace("-", "")
    h = inv.get(key)
    if not h:
        raise SystemExit(f"库存 JSON 没有 {key}；先入库或直接提供 spec JSON")
    items = []
    for x in h["items"]:
        y = dict(x)
        y["new"] = f"{x['species']}:{x['color']}" in set(h.get("newUnlocks") or [])
        if y.get("note") is None:
            y["note"] = "今日杂交收获"
        items.append(y)
    rec = h.get("recording", "")
    sub = f"共 {sum(int(i['count']) for i in items)} 株 · {len(items)} 个花色 · 录屏/口述逐格核对，非估算"
    return {
        "date": day,
        "title": "今日杂交收获",
        "subtitle": sub,
        "items": items,
        "next_title": "下一步 / 备注",
        "next_steps": h.get("nextSteps") or [
            "入库前已备份上版库存；本次新增数量已并入总量（含已种下花株）。",
            "新到手的稀有颜色优先安排亲本床；外圈仍须留 1 整圈空地。",
            "同步本地网页数据：读 references/local-web-sync.md，勿直接改用户浏览器缓存。",
        ],
        "footer": ("来源录屏：" + os.path.basename(rec)) if rec else "星布谷地 · 花田手册 · 本机个人学习",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="渲染今日杂交收获海报")
    ap.add_argument("spec", nargs="?", help="今日收获 spec JSON")
    ap.add_argument("--inventory", help="从库存 JSON 的 harvestYYYYMMDD 字段生成")
    ap.add_argument("--date", help="配合 --inventory 的日期 YYYY-MM-DD")
    ap.add_argument("--out", help="覆盖输出 PNG 路径")
    a = ap.parse_args(argv)
    kit = ck.Kit()
    if a.inventory:
        if not a.date:
            raise SystemExit("--inventory 需要 --date")
        inv = json.load(open(a.inventory, encoding="utf-8"))
        spec = spec_from_inventory(kit, inv, a.date)
    elif a.spec:
        spec = json.load(open(a.spec, encoding="utf-8"))
    else:
        ap.error("需要 spec 或 --inventory + --date")
    out = a.out or spec.get("out") or os.path.join(kit.kb, "规划", "图", f"今日收获-{spec['date']}", "00-总览-今日杂交收获.png")
    kit.render_harvest_poster(spec, out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
