#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把某天杂交收获并入库存 JSON，保留上一版备份并可重新生成市场Markdown。

示例（先 --dry-run 看计划）：
  python update_inventory.py --inventory "../知识库/规划/我的花种-2026-12-22.json" \
    --date 2026-12-22 --add dahlia:黄=1 dahlia:青=2 --recording "录屏.mp4" \
    --method "3×5 陈列车床逐格绿色选框，共15格，每格1株" --dry-run
确认去掉 --dry-run。重复执行幂等（同一天同清单不再加）。
"""
import argparse
import json
import os
import shutil
import sys
from datetime import date as _date

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_kit as ck

QM = {"common": "普通(白)", "blue": "蓝", "purple": "紫", "gold": "金"}


def parse_add(s):
    if "=" not in s or ":" not in s:
        raise argparse.ArgumentTypeError("格式应为 species:color=正整数，如 dahlia:青=2")
    k, n = s.split("=", 1)
    sp, col = k.split(":", 1)
    try:
        n = int(n)
    except ValueError:
        raise argparse.ArgumentTypeError("数量必须为正整数")
    if n <= 0:
        raise argparse.ArgumentTypeError("数量必须为正整数")
    return sp.strip(), col.strip(), n


def write_md(j, inv_path, old_total, adds, note_day):
    kb = os.path.dirname(os.path.dirname(inv_path))
    # 库存 JSON 顶层的 date 可能是最初建档日期（历史文件里仍是 2026-12-18），
    # Markdown 标题必须用本次操作的日期，避免新一天入库时标题回退到旧日期。
    date = note_day or os.path.basename(inv_path)[5:15]
    md_path = os.path.splitext(inv_path)[0] + ".md"
    key = "harvest" + date.replace("-", "")
    h = j.get(key)
    lines = [f"# 我的花种 · {date}（revision {j['revision']}）", ""]
    lines.append(f"- 花株总数：**{j['totals']['plants']}**（上一版 {old_total}；本次新增 {j['totals']['plants'] - old_total}）")
    lines.append(f"- 种子：{j['totals'].get('seeds', 0)} 颗")
    lines.append(f"- 旧版备份：`{os.path.basename(inv_path).replace('.json', '')}-rev{j['revision'] - 1}.json`（rev{j['revision'] - 1}，{old_total} 株）")
    lines.append("")
    if h:
        lines += [f"## 最新变动：{date} 今日杂交收获（{h['total']} 株）", "",
                  "| 花 | 新增 | 入库后库存 | 备注 |", "|---|---:|---:|---|"]
        sp_map = {f"{p['species']}:{p['color']}": p for p in j["plants"]}
        unlock_set = set(h.get("newUnlocks") or [])
        for it in h["items"]:
            k = f"{it['species']}:{it['color']}"
            p = sp_map.get(k)
            if p:
                now = p["count"]
                before = now - int(it["count"])
                tag = "新图鉴" if k in unlock_set else "已有花色"
                lines.append(f"| {it.get('speciesName', it['species'])}·{it['color']} | +{it['count']} | {before} → {now} | {tag} |")
        lines += ["", f"- 来源：`{h.get('recording', '')}`", f"- 计数方法：{h.get('method', '')}",
                  f"- 备注：{h.get('note', '')}", ""]
    lines += ["## 花株明细（按品种 / 品质 / 颜色）", "",
              "| 品种 | 颜色 | 品质 | 数量 | 条目 |", "|---|---|---|---:|---|"]
    for p in j["plants"]:
        lines.append(f"| {p['speciesName']} | {p['color']} | {QM.get(p['quality'], p['quality'])} | {p['count']} | {p['itemName']} |")
    lines.append("")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("wrote md", md_path, len(lines), "lines")


def main(argv=None):
    ap = argparse.ArgumentParser(description="把今日杂交收获并入知识库库存 JSON")
    ap.add_argument("--inventory", required=True, help="当前库存 JSON，如 <KB>/规划/我的花种-YYYY-MM-DD.json")
    ap.add_argument("--date", default=_date.today().isoformat())
    ap.add_argument("--add", nargs="+", action="append", required=True, type=parse_add, metavar="species:color=N")
    ap.add_argument("--recording", default="")
    ap.add_argument("--method", default="逐格点击绿色选中框计数")
    ap.add_argument("--note", default="")
    ap.add_argument("--new-unlock", nargs="*", default=[], help="species:color 新点亮的图鉴色")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-md", action="store_true")
    a = ap.parse_args(argv)
    adds = []
    seen = {}
    for grp in a.add:
        for sp, col, n in grp:
            if (sp, col) in seen:
                seen[(sp, col)] += n
            else:
                seen[(sp, col)] = n
                adds.append((sp, col, n))
    # 如果命令行有重复项，规整总数
    adds = [(sp, col, seen[(sp, col)]) for sp, col, _ in adds]
    inv_path = os.path.abspath(a.inventory)
    j = json.load(open(inv_path, encoding="utf-8"))
    compact = a.date.replace("-", "")
    key = "harvest" + compact
    old_rev = int(j.get("revision", 0))
    old_total = sum(int(p["count"]) for p in j["plants"])
    # 新杂交花色第一次入库时，库存 plants 里还没有对应条目：
    # 从《花卉索引》按 species:color 精确匹配补一条 count=0 的新条目，再参与本次累加。
    # 必须恰好匹配 1 条，避免把近义颜色或拼写错误硬塞进库存。
    idx_path = os.path.join(os.path.dirname(os.path.dirname(inv_path)), "图鉴", "花卉索引.json")
    new_plants = []
    items = []
    for sp, col, n in adds:
        hit = [p for p in j["plants"] if p.get("species") == sp and p.get("color") == col]
        if len(hit) == 0:
            if not os.path.exists(idx_path):
                raise SystemExit(f"库存条目缺失 {sp}:{col}，且找不到花卉索引 {idx_path}")
            idx = json.load(open(idx_path, encoding="utf-8"))
            found = [e for e in idx.get("flowers", []) if e.get("species") == sp and e.get("color") == col]
            if len(found) != 1:
                raise SystemExit(f"库存条目缺失 {sp}:{col}；花卉索引匹配 {len(found)} 条（应为1条）")
            e = found[0]
            item_name = str(e.get("name") or f"{e.get('speciesName', sp)}{col}") + "花苞"
            p = {
                "species": sp, "speciesName": e.get("speciesName", sp), "color": col,
                "quality": e.get("quality", "common"), "count": 0, "itemName": item_name,
                "budSuffix": True,
                "note": f"{a.date} 首次入库：游戏内花名为「{item_name}」；此前库存0。"
            }
            new_plants.append(p)
            hit = [p]
        elif len(hit) != 1:
            raise SystemExit(f"库存条目匹配失败 {sp}:{col} -> {len(hit)} 条（先确认花卉索引/库存 JSON）")
        items.append({"species": sp, "speciesName": hit[0]["speciesName"], "color": col, "count": n})
    new_total = old_total + sum(x["count"] for x in items)
    print("旧 rev", old_rev, "总数", old_total, "→ rev", old_rev + 1, "总数", new_total)
    for p in new_plants:
        print(f"  [新条目] {p['speciesName']}·{p['color']}（{QM.get(p['quality'], p['quality'])}，itemName={p['itemName']}）：库存无旧条目，将从 0 起计")
    # 新条目只在内存中补入（dry-run 不写盘），便于下面统一回显和累加
    j["plants"].extend(new_plants)
    for it in items:
        p = [p for p in j["plants"] if p["species"] == it["species"] and p["color"] == it["color"]][0]
        print(f"  {it['speciesName']}·{it['color']} +{it['count']}  ({p['count']} → {p['count'] + it['count']})")
    if key in j:
        old = [(x["species"], x["color"], int(x["count"])) for x in j[key]["items"]]
        if old == [(sp, col, n) for sp, col, n in adds]:
            print("already applied for", a.date, "- no-op")
            return 0
        raise SystemExit(f"库存里已有 {key} 但清单不同；拒绝重复/覆盖。请核对或手工处理。")
    if a.dry_run:
        print("DRY-RUN：未写任何文件")
        return 0
    bak = os.path.join(os.path.dirname(inv_path), f"{os.path.splitext(os.path.basename(inv_path))[0]}-rev{old_rev}.json")
    if not os.path.exists(bak):
        shutil.copy2(inv_path, bak)
    for it in items:
        p = [p for p in j["plants"] if p["species"] == it["species"] and p["color"] == it["color"]][0]
        p["count"] = int(p["count"]) + it["count"]
        mark = f"harvest{compact}Added"
        p[mark] = int(p.get(mark, 0)) + it["count"]
    j["revision"] = old_rev + 1
    j.setdefault("totals", {})["plants"] = new_total
    j[key] = {
        "date": a.date, "recording": a.recording, "method": a.method, "total": sum(x["count"] for x in items),
        "items": items, "newUnlocks": a.new_unlock, "note": a.note,
    }
    j.setdefault("notes", []).append(
        f"{a.date} 今日杂交收获 {sum(x['count'] for x in items)} 株已并入（{a.method}）："
        + "、".join(f"{x['speciesName']}·{x['color']}×{x['count']}" for x in items)
        + f"；{old_total}→{new_total}（revision {j['revision']}）。")
    with open(inv_path, "w", encoding="utf-8") as f:
        json.dump(j, f, ensure_ascii=False, indent=2)
    print("wrote", inv_path, "revision", j["revision"], "total", new_total, "backup", bak)
    if not a.no_md:
        write_md(j, inv_path, old_total, adds, a.date)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
