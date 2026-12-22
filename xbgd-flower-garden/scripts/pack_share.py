#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重建通用分享包：只收通用离线单文件、通用 PWA app、tools、使用说明/启动脚本；
绝不含 local/真实花材素材与本地版 HTML。"""
import os
import sys
import zipfile
import argparse

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_kit as ck


def main(argv=None):
    argparse.ArgumentParser(description="重建通用分享包（排除 local 真实花材与本地版 HTML）；无额外参数").parse_args(argv)
    cfg = ck.load_config()
    root = cfg["app_dir"]
    out = os.path.join(root, "星布谷地花田工具-分享包.zip")
    files = []
    for name in ["星布谷地花田工具-离线版.html", "使用说明.md", "启动本地网页版.bat"]:
        p = os.path.join(root, name)
        if os.path.exists(p):
            files.append(p)
    for sub in ("app", "tools"):
        for dp, _, fs in os.walk(os.path.join(root, sub)):
            if "__pycache__" in dp:
                continue
            for f in fs:
                if f.endswith(".pyc"):
                    continue
                files.append(os.path.join(dp, f))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in files:
            arc = os.path.join("星布谷地花田工具", os.path.relpath(p, root)).replace("\\", "/")
            if arc.endswith("本地版.html") or "/local/" in arc.replace("\\", "/"):
                raise SystemExit("REFUSE: 分享包包含本地花材文件 " + arc)
            z.write(p, arc)
    with zipfile.ZipFile(out) as z:
        bad = z.testzip()
        names = z.namelist()
    if bad:
        raise SystemExit("zip 校验失败: " + bad)
    print("zip OK", out, "files", len(names), "bytes", os.path.getsize(out))
    print("excluded: local/*, 星布谷地花田手册-本地版.html (real assets are personal-only)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
