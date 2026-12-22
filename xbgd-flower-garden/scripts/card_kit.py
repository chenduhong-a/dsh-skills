#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""星布谷地花田 P0 出图工具：Pillow 卡片 / 总览 / 今日杂交收获海报。

用法（被 harvest_card.py、layout_cards.py 或别的脚本 import）：
    import card_kit as ck
    ck.render_harvest_poster(spec, out_path)

依赖 config.json（同目录）与知识库 图鉴/花卉索引.json。所有素材来自社区站点，
只可用于本机个人学习；通用分享包不要内嵌真实花材。
"""
import json
import os
import sys
from datetime import date

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import planner  # noqa: E402  (同目录副本)

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

PAPER = "#F4EEDF"
CARD = "#FFFCF4"
BORDER = "#E0D3BC"
INK = "#24382C"
MUTED = "#5F6C61"
SOFT_LINE = "#E6DAC4"
TONES = {
    "gold": {"tag": "#C28F3C", "accent": "#AD781F", "soft": "#FBF2DF"},
    "purple": {"tag": "#7762A6", "accent": "#5E4B91", "soft": "#F4EFF9"},
    "blue": {"tag": "#4D7C9F", "accent": "#3F6C8D", "soft": "#EEF4F8"},
    "green": {"tag": "#2F5D45", "accent": "#2F5D45", "soft": "#EEF5EA"},
    "red": {"tag": "#A85246", "accent": "#8D3D35", "soft": "#FBEEE9"},
}


def load_config(path=None):
    path = path or os.environ.get("XBGD_SKILL_CONFIG") or os.path.join(HERE, "config.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class Kit:
    def __init__(self, config=None):
        self.cfg = config or load_config()
        self.kb = self.cfg["kb_dir"]
        self.font_paths = self.cfg.get("fonts", {})
        self._fcache = {}
        self._icons = {}
        with open(os.path.join(self.kb, "图鉴", "花卉索引.json"), encoding="utf-8") as f:
            self.flower_index = json.load(f)
        self.icon_paths = {
            (x["species"], x["color"]): os.path.join(self.kb, x["localImage"])
            for x in self.flower_index["flowers"]
        }
        self._icache = {}

    def font(self, size, kind="regular"):
        key = (kind, size)
        if key not in self._fcache:
            self._fcache[key] = ImageFont.truetype(self.font_paths[kind], size)
        return self._fcache[key]

    def icon(self, species, color):
        key = (species, color)
        if key not in self.icon_paths:
            raise KeyError(f"花卉索引没有这个花色: {species}:{color}")
        if key not in self._icache:
            self._icache[key] = Image.open(self.icon_paths[key]).convert("RGBA")
        return self._icache[key]

    def paste_icon(self, img, species, color, cx, cy, size):
        ic = self.icon(species, color).resize((int(size), int(size)), Image.LANCZOS)
        img.paste(ic, (int(cx - size / 2), int(cy - size / 2)), ic)

    def wrap(self, draw, text, fnt, max_w):
        lines = []
        for para in str(text).split("\n"):
            cur = ""
            for ch in para:
                if draw.textlength(cur + ch, font=fnt) <= max_w:
                    cur += ch
                elif ch in "，。、；：！？）】」》·" and cur:
                    cur += ch
                else:
                    if cur:
                        lines.append(cur)
                    cur = ch
            lines.append(cur)
        return lines

    def fit_font(self, draw, text, kind, size, max_w, min_size=28):
        """标题永不裁切：先用 size；太宽自动缩字号，仍放不下则按词折行交给调用者。"""
        s = size
        while s > min_size:
            f = self.font(s, kind)
            if draw.textlength(text, font=f) <= max_w:
                return f, s
            s -= 2
        return self.font(min_size, kind), min_size

    def pill(self, draw, x, y, text, fnt, fill, color="#FFFFFF", pad_x=22, h=44):
        tw = draw.textlength(text, font=fnt)
        draw.rounded_rectangle((x, y, x + tw + 2 * pad_x, y + h), radius=h // 2, fill=fill)
        draw.text((x + pad_x, y + h / 2), text, font=fnt, fill=color, anchor="lm")
        return x + tw + 2 * pad_x

    def draw_grid(self, img, layout, symbols, gx, gy, cell):
        d = ImageDraw.Draw(img)
        R, C = len(layout), len(layout[0])
        d.rounded_rectangle((gx - 12, gy - 12, gx + C * cell + 12, gy + R * cell + 12),
                            radius=22, fill="#EFE5D2", outline="#DCCCB1", width=2)
        for r in range(R):
            for c in range(C):
                ch = layout[r][c]
                x0, y0 = gx + c * cell, gy + r * cell
                inset = 3
                box = (x0 + inset, y0 + inset, x0 + cell - inset, y0 + cell - inset)
                if ch in symbols:
                    bg = "#E7D6B9" if (r + c) % 2 == 0 else "#E2CFB0"
                    d.rounded_rectangle(box, radius=int(cell * 0.16), fill=bg, outline="#D4BF9B", width=2)
                    s = symbols[ch]
                    self.paste_icon(img, s["sp"], s["color"], x0 + cell / 2, y0 + cell / 2, int(cell * 0.82))
                else:
                    d.rounded_rectangle(box, radius=int(cell * 0.16), fill="#F1F6EA", outline="#D0DDC6", width=2)
                    d.text((x0 + cell / 2, y0 + cell / 2), "空",
                           font=self.font(max(15, int(cell * 0.21))), fill="#A8B99D", anchor="mm")

    @staticmethod
    def padded(rows):
        w = len(rows[0]) + 2
        return ["." * w] + ["." + r + "." for r in rows] + ["." * w]

    def render_layout_card(self, p, W=1200, H=900):
        """单块花田建议卡。p 字段：
        file?, tone(gold|purple|blue), tag, title, subtitle, layout(list[str]),
        symbols{A:{sp,color,label},B:{...}}, score, note, note_title?, footer_date?
        先强制校验布局的分数和 counts，再绘制。"""
        grid = [list(row) for row in p["layout"]]
        got = planner.score_grid(grid, "hybrid" if "B" in p["symbols"] else "self")["total"]
        if got != p["score"]:
            raise ValueError(f"布局复核失败 {p.get('title')}: 记录{p['score']} 实际{got}")
        for sym in p["symbols"]:
            for row in p["layout"]:
                if sym in row:
                    continue
                # symbol 不在任何格不算错，但 symbols 里每个都应有说明
        img = Image.new("RGB", (W, H), PAPER)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((22, 22, W - 22, H - 22), radius=34, fill=CARD, outline=BORDER, width=2)
        tone = TONES[p.get("tone", "green")]
        self.pill(d, 62, 56, p["tag"], self.font(23, "bold"), tone["tag"])
        tf, ts = self.fit_font(d, p["title"], "bold", 54, W - 130)
        d.text((62, 116), p["title"], font=tf, fill=INK)
        sub_f = self.font(26)
        sub_lines = self.wrap(d, p["subtitle"], sub_f, W - 150)
        y = 190
        for ln in sub_lines:
            d.text((64, y), ln, font=sub_f, fill=MUTED)
            y += 37
        top = max(300, y + 20)
        rows = p["layout"]
        R, C = len(rows), len(rows[0])
        padded = self.padded(rows)
        Rp, Cp = len(padded), len(padded[0])
        max_cell = 168 if Rp <= 2 else 132
        cell = min(max_cell, 446 // Rp, 560 // Cp)
        gx = 64 + (560 - Cp * cell) // 2
        d.text((64, top - 4), "花阵 + 四周留空 1 格（『空』格都不能放东西）", font=self.font(20), fill=MUTED)
        grid_y = top + 30
        self.draw_grid(img, padded, p["symbols"], gx, grid_y, cell)
        d = ImageDraw.Draw(img)
        x0, rx = 648, W - 64
        ry = top - 4
        d.text((x0, ry), "本块用花", font=self.font(23, "bold"), fill=MUTED)
        yy = ry + 36
        for sym in ("A", "B"):
            if sym not in p["symbols"]:
                continue
            s = p["symbols"][sym]
            cnt = sum(row.count(sym) for row in rows)
            self.paste_icon(img, s["sp"], s["color"], x0 + 32, yy + 30, 60)
            d.text((x0 + 76, yy + 30), f"{sym} · {s['label']}", font=self.font(28, "bold"), fill=INK, anchor="lm")
            d.text((rx, yy + 30), f"×{cnt}", font=self.font(30, "bold"), fill=tone["accent"], anchor="rm")
            yy += 70
        d.line((x0, yy + 6, rx, yy + 6), fill=SOFT_LINE, width=2)
        yy += 16
        d.text((x0, yy), "理论判定次数（非成功率）", font=self.font(22), fill=MUTED)
        yy += 30
        num_f = self.font(88, "serif_num")
        d.text((x0 - 3, yy - 6), str(p["score"]), font=num_f, fill=tone["accent"])
        nw = d.textlength(str(p["score"]), font=num_f)
        d.text((x0 + nw + 12, yy + 62), "次", font=self.font(28, "bold"), fill=tone["accent"], anchor="ls")
        d.text((rx, yy + 42), f"{R} 行 × {C} 列", font=self.font(24), fill=MUTED, anchor="rm")
        ny, box_bottom = 646, H - 84
        d.rounded_rectangle((x0, ny, rx, box_bottom), radius=18, fill=tone["soft"])
        d.text((x0 + 20, ny + 14), p.get("note_title", "提示 / 下一步"), font=self.font(21, "bold"), fill=tone["accent"])
        ly = ny + 50
        for ln in self.wrap(d, p["note"], self.font(22), rx - x0 - 40):
            if ly + 30 > box_bottom - 4:
                break
            d.text((x0 + 20, ly), ln, font=self.font(22), fill=INK)
            ly += 33
        foot_y = H - 62
        d.line((62, foot_y, W - 62, foot_y), fill=SOFT_LINE, width=1)
        d.text((64, foot_y + 15), "判定次数 = UP 评论区模型的理论值，≠ 成功率 · 1.0.0 配方 · 以实机为准",
               font=self.font(18), fill=MUTED)
        d.text((rx, foot_y + 15), f"星布谷地 · 花田手册 {p.get('footer_date', date.today().isoformat())}",
               font=self.font(18), fill=MUTED, anchor="ra")
        return img

    def compose_poster(self, paths, out_path, tag, title, subtitle, footer=None):
        """2 列总览。tag=小标签，title=大标题（自动缩放不裁切），subtitle=副标题行。
        注意早期接口曾把长标题放在 subtitle 导致大标题被画到画布外；现在大标题有宽度保护。"""
        PW, margin, col_w, gap = 1720, 40, 806, 28
        scaled = []
        for fp in paths:
            im = Image.open(fp).convert("RGB")
            w, h = im.size
            scaled.append(im.resize((col_w, int(round(h * col_w / w))), Image.LANCZOS))
        HEAD, FOOT = 236, 84
        rows = (len(scaled) + 1) // 2
        rows_h = [max(scaled[i].size[1], scaled[i + 1].size[1] if i + 1 < len(scaled) else 0)
                  for i in range(0, len(scaled), 2)]
        PH = HEAD + sum(rows_h) + gap * (rows - 1) + FOOT
        poster = Image.new("RGB", (PW, PH), PAPER)
        pd = ImageDraw.Draw(poster)
        self.pill(pd, margin + 8, 30, tag, self.font(24, "bold"), "#2F5D45", pad_x=22, h=46)
        tf, ts = self.fit_font(pd, title, "bold", 68, PW - 2 * margin - 16, 40)
        pd.text((margin + 8, 95), title, font=tf, fill=INK)
        subtitle = str(subtitle)
        sf = self.font(27)
        sub_lines = self.wrap(pd, subtitle, sf, PW - 2 * margin - 16)
        if len(sub_lines) > 1:
            sf2 = self.font(23)
            sub_lines = self.wrap(pd, subtitle, sf2, PW - 2 * margin - 16)
            for i, ln in enumerate(sub_lines[:2]):
                pd.text((margin + 8, 184 + i * 28), ln, font=sf2, fill=MUTED)
            HEAD = max(HEAD, 236 + (len(sub_lines) - 1) * 28)
        else:
            pd.text((margin + 8, 186), subtitle, font=sf, fill=MUTED)
        y = HEAD
        for r in range(rows):
            for j in range(2):
                idx = r * 2 + j
                if idx >= len(scaled):
                    break
                poster.paste(scaled[idx], (margin + j * (col_w + gap), y))
            y += rows_h[r] + gap
        foot = footer or "判定次数 = UP 主评论区模型的理论值，≠ 成功率 · 配方用 1.0.0 社区数据 · 带外圈留空带 · 以实机为准"
        pd.text((margin + 8, PH - FOOT + 10), foot, font=self.font(22), fill=MUTED)
        poster.save(out_path)
        print("saved", out_path, poster.size)
        return poster

    def render_harvest_poster(self, spec, out_path=None):
        """把一天的杂交收获画成海报。spec 字段：
        date, title?, subtitle?, source?, items:[{species,color,count,note?,new?}],
        next_title?, next_steps?:[str], footer?；可选 out。
        画面完整使用本地知识库花卉图标，显示 总株数 / 花色数 / 新图鉴标记。"""
        items = spec["items"]
        if not items:
            raise ValueError("items 不能为空")
        for it in items:
            if int(it["count"]) <= 0:
                raise ValueError("count 必须为正整数")
            self.icon(it["species"], it["color"])
        total = sum(int(x["count"]) for x in items)
        kinds = len(items)
        news = [it for it in items if it.get("new")]
        W, margin = 1720, 48
        cols, gap_x, gap_y = 3, 24, 22
        card_w = (W - 2 * margin - (cols - 1) * gap_x) // cols
        card_h = 156
        rows = (kinds + cols - 1) // cols
        HEAD = 360
        foot_lines = spec.get("next_steps") or []
        NEXT_H = (70 + 42 * len(foot_lines)) if foot_lines else 0
        FOOT = 92
        H = HEAD + rows * card_h + max(0, rows - 1) * gap_y + NEXT_H + FOOT
        img = Image.new("RGB", (W, H), PAPER)
        d = ImageDraw.Draw(img)
        tag = f"星布谷地 · {spec['date']} · 今日杂交收获"
        self.pill(d, margin + 8, 32, tag, self.font(24, "bold"), "#2F5D45", pad_x=22, h=46)
        title = spec.get("title", "今日杂交收获")
        tf, ts = self.fit_font(d, title, "bold", 70, W - 2 * margin - 16, 42)
        d.text((margin + 8, 94), title, font=tf, fill=INK)
        subtitle = spec.get("subtitle") or f"共 {total} 株 · {kinds} 个花色 · 每条对应一株/一格，按实机核对"
        sf = self.font(27)
        sub_lines = self.wrap(d, subtitle, sf, W - 2 * margin - 16)
        yy = 190
        for ln in sub_lines[:2]:
            d.text((margin + 8, yy), ln, font=sf, fill=MUTED)
            yy += 35
        # 顶部指标卡
        sy = 270
        stats = [
            ("收获总数", f"{total} 株", "#2F5D45"),
            ("覆盖花色", f"{kinds} 种", "#4D7C9F"),
            ("新图鉴/新色", f"{len(news)} 项" if news else "无（已有花色回片）", "#7762A6"),
        ]
        sw = (W - 2 * margin - 2 * gap_x) // 3
        for i, (k, v, col) in enumerate(stats):
            x = margin + i * (sw + gap_x)
            d.rounded_rectangle((x, sy, x + sw, sy + 74), radius=16, fill=CARD, outline=BORDER, width=2)
            d.text((x + 22, sy + 12), k, font=self.font(19), fill=MUTED)
            d.text((x + 22, sy + 36), v, font=self.font(25, "bold"), fill=col)
        gy = HEAD + 12
        for idx, it in enumerate(items):
            r, c = divmod(idx, cols)
            x = margin + c * (card_w + gap_x)
            y = gy + r * (card_h + gap_y)
            d.rounded_rectangle((x, y, x + card_w, y + card_h), radius=22, fill=CARD, outline=BORDER, width=2)
            self.paste_icon(img, it["species"], it["color"], x + 82, y + card_h / 2, 108)
            name = self.label(it)
            d.text((x + 154, y + 34), name, font=self.font(28, "bold"), fill=INK)
            note = it.get("note") or ("新图鉴" if it.get("new") else "杂交收获")
            if it.get("new"):
                self.pill(d, x + 154, y + 80, "新色 / 点亮图鉴", self.font(18, "bold"), "#C28F3C", pad_x=13, h=32)
            else:
                d.text((x + 154, y + 92), note, font=self.font(20), fill=MUTED)
            cnt = f"×{int(it['count'])}"
            d.text((x + card_w - 26, y + card_h / 2), cnt, font=self.font(48, "bold"), fill="#AD781F", anchor="rm")
        y = gy + rows * card_h + max(0, rows - 1) * gap_y + 24
        if foot_lines:
            d.rounded_rectangle((margin, y, W - margin, y + NEXT_H - 24), radius=22, fill="#EEF5EA", outline="#CFE0D0", width=2)
            d.text((margin + 26, y + 18), spec.get("next_title", "下一步 / 备注"), font=self.font(24, "bold"), fill="#2F5D45")
            ly = y + 58
            for ln in foot_lines:
                for l in self.wrap(d, "· " + ln, self.font(23), W - 2 * margin - 80):
                    d.text((margin + 28, ly), l, font=self.font(23), fill=INK)
                    ly += 34
        footer = spec.get("footer") or "素材来自社区站点，仅本机个人学习用 · 判定/收获以实机为准 · 星布谷地花田手册"
        d.line((margin, H - 68, W - margin, H - 68), fill=SOFT_LINE, width=1)
        d.text((margin + 8, H - 52), footer, font=self.font(20), fill=MUTED)
        out_path = out_path or spec.get("out")
        if not out_path:
            raise ValueError("缺少 out 路径（spec.out 或 --out）")
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        img.save(out_path)
        print("saved", out_path, img.size, "total", total, "kinds", kinds)
        return img

    def label(self, it):
        name = it.get("name")
        if name:
            return name
        for x in self.flower_index["flowers"]:
            if x["species"] == it["species"] and x["color"] == it["color"]:
                return x["name"]
        return f"{it['species']} · {it['color']}"
