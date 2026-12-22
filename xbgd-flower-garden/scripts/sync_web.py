#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""同步并验证星布谷地花田网页：KB → app data.js → 通用/本地单文件 → 测试。

日常：
  python sync_web.py
只构建： python sync_web.py --skip-tests
先改好 <APP>/tools/build_data.py（最新库存、今日收获、seedId/迁移）再运行。
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_kit as ck


def run(cmd, cwd=None, env=None):
    print("\n$", " ".join(map(str, cmd)))
    r = subprocess.run(cmd, cwd=cwd, env=env)
    if r.returncode != 0:
        raise SystemExit(f"FAILED exit {r.returncode}: {cmd}")
    return r


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--skip-tests", action="store_true")
    ap.add_argument("--skip-local", action="store_true", help="不重建/不测试本地花材版")
    ap.add_argument("--allow-stale-builder", action="store_true")
    a = ap.parse_args(argv)
    cfg = ck.load_config()
    py, node = cfg["python"], cfg["node"]
    kb, root = cfg["kb_dir"], cfg["app_dir"]
    tools, tests = os.path.join(root, "tools"), os.path.join(root, "tests")
    # 0) preflight: build_data.py 是否引用当前最新库存 / 是否已有当日收获记录
    jsons = sorted(glob.glob(os.path.join(kb, "规划", "我的花种-????-??-??.json")))
    if not jsons:
        raise SystemExit("在 KB/规划 没找到 我的花种-YYYY-MM-DD.json")
    latest = os.path.basename(jsons[-1])
    inv = json.load(open(os.path.join(kb, "规划", latest), encoding="utf-8"))
    print("最新库存 JSON:", latest, "revision", inv.get("revision"), "总量", inv.get("totals", {}).get("plants"))
    builder_src = open(os.path.join(tools, "build_data.py"), encoding="utf-8").read()
    if latest not in builder_src:
        msg = f"build_data.py 未引用最新库存 {latest}（可能仍写旧日期）；先改 builder 的库存路径、收获记录、seedId 与 app 迁移。"
        if not a.allow_stale_builder:
            raise SystemExit("PREFLIGHT FAIL: " + msg)
        print("WARNING:", msg)
    if not a.skip_build:
        run([py, os.path.join(tools, "build_data.py")], cwd=root)
        run([py, os.path.join(tools, "build_singlefile.py")], cwd=root)
        if not a.skip_local:
            run([py, os.path.join(tools, "build_local_assets.py")], cwd=root)
            run([py, os.path.join(tools, "build_local_singlefile.py")], cwd=root)
            local_html = os.path.join(root, "星布谷地花田手册-本地版.html")
            if not os.path.exists(local_html):
                raise SystemExit("LOCAL BUILD FAIL: 本地版 HTML 缺失；不能静默跳过。若只做通用版请显式 --skip-local。")
    if not a.skip_tests:
        run([node, os.path.join(tests, "test_planner.js")], cwd=root)
        env = dict(os.environ)
        env["XBGD_SHOT_PREFIX"] = ""
        run([node, os.path.join(tests, "ui_smoke.js")], cwd=root, env=env)
        run([node, os.path.join(tests, "test_pwa.js")], cwd=root, env=env)
        if not a.skip_local:
            local_html = os.path.join(root, "星布谷地花田手册-本地版.html")
            if not os.path.exists(local_html):
                raise SystemExit("LOCAL TEST FAIL: 本地版 HTML 缺失；不能静默跳过。若只测通用版请显式 --skip-local。")
            env2 = dict(os.environ)
            env2["XBGD_HTML"] = local_html
            env2["XBGD_SHOT_PREFIX"] = "local-"
            run([node, os.path.join(tests, "ui_smoke.js")], cwd=root, env=env2)
    print("\nSYNC OK — 若改了 seedId，确认 app/js/app.js 的一次性迁移/幂等测试覆盖旧缓存；截图与单文件已更新。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
