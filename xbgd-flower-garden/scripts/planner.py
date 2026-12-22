#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""星布谷地 · 花田摆法评分 / 启发式搜索（理论模型，非官方）

模型来源：B站评论区 UP 主小铭同学qaQ233 的回复（用户 2026-12-17 提供截图，
见 ../机制/判定次数模型-评论区回复.md）：
  - 每朵花看周围 8 格，图外和 X 都是空地。
  - 一朵花至少有 1 个空格，并且至少有 1 个目标邻居，判定次数才等于目标邻居的个数。
  - 自交：只有一种花 F，目标是同色的 F。
  - 杂交：A 的目标是 B，B 的目标是 A，两边相加；其他种类占据的格子不算空地。

约定：
  - 布局用 / 分行，例如 "ABA/B_B/ABA"；空地字符：_ . X x 0；花用字母（A/B 或 F）。
  - 自动模式：1 种花→自交；2 种花→杂交。
  - 该模型未经游戏实测；solve 用模拟退火，是启发式搜索，不是穷举证明，不保证全局最优。
"""
import argparse
import math
import random
import sys
from typing import Dict, List, Optional, Tuple

try:  # Windows 控制台/管道统一用 UTF-8 输出，避免中文乱码
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

EMPTY = set("._Xx0")
DIRS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def parse_layout(text: str) -> List[str]:
    text = text.replace("\r", "").replace("\n", "/")
    rows = [seg.strip().replace(" ", "") for seg in text.split("/") if seg.strip() != ""]
    if not rows:
        raise ValueError("布局为空")
    width = len(rows[0])
    if any(len(r) != width for r in rows):
        raise ValueError("各行列数必须一致：" + " / ".join(f"{r}({len(r)})" for r in rows))
    return rows


def symbols_of(grid: List[str]) -> List[str]:
    return sorted({c for row in grid for c in row if c not in EMPTY})


def effective_mode(mode: Optional[str], syms: List[str]) -> str:
    if mode in (None, "auto"):
        if len(syms) == 1:
            return "self"
        if len(syms) == 2:
            return "hybrid"
        raise ValueError("自动模式只支持 1 或 2 种花，当前 %d 种：%s" % (len(syms), "".join(syms) or "（无花）"))
    if mode == "self":
        if len(syms) != 1:
            raise ValueError("自交模式应只有一种花")
        return "self"
    if mode == "hybrid":
        if len(syms) != 2:
            raise ValueError("杂交模式需要且只能有两种花")
        return "hybrid"
    raise ValueError("mode 只能是 auto/self/hybrid")


def score_grid(grid: List[str], mode: Optional[str] = None) -> Dict:
    R, C = len(grid), len(grid[0])
    syms = symbols_of(grid)
    md = effective_mode(mode, syms)
    per = [[0] * C for _ in range(R)]
    cells = []
    total = 0
    for r in range(R):
        for c in range(C):
            ch = grid[r][c]
            if ch in EMPTY:
                continue
            empties = 0
            targets = 0
            for dr, dc in DIRS:
                rr, cc = r + dr, c + dc
                if rr < 0 or rr >= R or cc < 0 or cc >= C:
                    empties += 1
                    continue
                n = grid[rr][cc]
                if n in EMPTY:
                    empties += 1
                elif md == "self":
                    if n == ch:
                        targets += 1
                else:  # hybrid：只有两种符号，非空且与己不同即目标
                    if n != ch:
                        targets += 1
            contrib = targets if (empties >= 1 and targets >= 1) else 0
            per[r][c] = contrib
            total += contrib
            cells.append({"r": r, "c": c, "flower": ch, "empty_neighbors": empties,
                          "target_neighbors": targets, "contribution": contrib})
    return {"mode": md, "symbols": syms, "rows": R, "cols": C, "total": total,
            "per_cell": per, "cells": cells}


def print_score(grid: List[str], res: Dict, details: bool = False) -> None:
    print("布局：")
    for row in grid:
        print("  " + " ".join(row))
    print("模式：" + ("自交" if res["mode"] == "self" else "杂交"))
    cnt = {s: sum(row.count(s) for row in grid) for s in res["symbols"]}
    print("朵数：" + "，".join("%s=%d" % (s, n) for s, n in cnt.items()))
    print("每株判定次数（. 为空地）：")
    for r in range(res["rows"]):
        print("  " + " ".join("." if grid[r][c] in EMPTY else str(res["per_cell"][r][c]) for c in range(res["cols"])))
    print("总判定次数：%d" % res["total"])
    if details:
        print("逐株明细：")
        for x in res["cells"]:
            print("  (r%d,c%d) %s 空格=%d 目标邻居=%d 判定=%d" % (
                x["r"], x["c"], x["flower"], x["empty_neighbors"], x["target_neighbors"], x["contribution"]))


def fast_score(arr: List[str], R: int, C: int, mode: str) -> int:
    total = 0
    for i, ch in enumerate(arr):
        if ch in EMPTY:
            continue
        r, c = divmod(i, C)
        empties = 0
        targets = 0
        for dr, dc in DIRS:
            rr, cc = r + dr, c + dc
            if rr < 0 or rr >= R or cc < 0 or cc >= C:
                empties += 1
                continue
            n = arr[rr * C + cc]
            if n in EMPTY:
                empties += 1
            elif mode == "self":
                if n == ch:
                    targets += 1
            elif n != ch:
                targets += 1
        if empties >= 1 and targets >= 1:
            total += targets
    return total


def solve(rows: int, cols: int, a: int, b: int = 0, mode: str = "auto",
          iters: int = 20000, restarts: int = 3, seed: int = 1) -> Tuple[List[str], int]:
    if rows <= 0 or cols <= 0:
        raise ValueError("rows/cols 必须为正")
    if a < 0 or b < 0:
        raise ValueError("朵数不能为负")
    if a + b > rows * cols:
        raise ValueError("朵数超过格子数")
    if mode == "auto":
        mode = "self" if b == 0 else "hybrid"
    if mode == "self":
        if b != 0 or a < 1:
            raise ValueError("自交模式：只给 --a（=F 的朵数），不要给 --b")
    elif mode == "hybrid":
        if a < 1 or b < 1:
            raise ValueError("杂交模式：--a 与 --b 都要 ≥1")
    else:
        raise ValueError("mode 只能是 auto/self/hybrid")

    rng = random.Random(seed)
    n = rows * cols
    best_score = -1
    best_arr: List[str] = []
    for _ in range(max(1, restarts)):
        arr = (["A"] * a) + (["B"] * b if mode == "hybrid" else []) + ["."] * (n - a - b)
        rng.shuffle(arr)
        cur = fast_score(arr, rows, cols, mode)
        if cur > best_score:
            best_score, best_arr = cur, arr[:]
        if iters <= 0:
            continue
        for it in range(iters):
            T = 2.0 * (0.02 ** (it / max(1, iters - 1)))  # 2.0 -> 0.04
            i = rng.randrange(n)
            j = rng.randrange(n)
            if i == j or arr[i] == arr[j]:
                continue
            arr[i], arr[j] = arr[j], arr[i]
            ns = fast_score(arr, rows, cols, mode)
            d = ns - cur
            if d >= 0 or rng.random() < math.exp(d / T):
                cur = ns
                if cur > best_score:
                    best_score, best_arr = cur, arr[:]
            else:
                arr[i], arr[j] = arr[j], arr[i]
    grid = ["".join(best_arr[r * cols:(r + 1) * cols]) for r in range(rows)]
    return grid, best_score


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="星布谷地花田判定评分 / 启发式摆法搜索（理论模型，非官方）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("score", help="给一个布局打分")
    p1.add_argument("--layout", required=True, help='如 "ABA/B_B/ABA" 或 "AAAAA/AAAAA"')
    p1.add_argument("--mode", default="auto", choices=["auto", "self", "hybrid"])
    p1.add_argument("--details", action="store_true")

    p2 = sub.add_parser("solve", help="在 rows×cols 网格里搜给定朵数的摆法（启发式）")
    p2.add_argument("--rows", type=int, required=True)
    p2.add_argument("--cols", type=int, required=True)
    p2.add_argument("--a", type=int, required=True, help="自交=花 F 的朵数；杂交=A 的朵数")
    p2.add_argument("--b", type=int, default=0, help="杂交=B 的朵数")
    p2.add_argument("--mode", default="auto", choices=["auto", "self", "hybrid"])
    p2.add_argument("--iters", type=int, default=20000)
    p2.add_argument("--restarts", type=int, default=3)
    p2.add_argument("--seed", type=int, default=1)

    args = ap.parse_args(argv)
    try:
        if args.cmd == "score":
            grid = parse_layout(args.layout)
            res = score_grid(grid, args.mode)
            print_score(grid, res, args.details)
        else:
            grid, best = solve(args.rows, args.cols, args.a, args.b, args.mode,
                               args.iters, args.restarts, args.seed)
            res = score_grid(grid, args.mode)
            if res["total"] != best:
                raise RuntimeError("内部校验失败：搜索分数与复算不一致")
            print("[启发式搜索结果] 模拟退火，非穷举证明，不保证全局最优")
            print_score(grid, res)
    except ValueError as e:
        print("错误：" + str(e), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
