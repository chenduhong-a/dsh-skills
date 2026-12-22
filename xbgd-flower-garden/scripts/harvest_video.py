#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把星布谷地录屏抽帧成带时间戳的联系表；供模型用眼睛逐格核对，不自动下结论。

用法：
  python harvest_video.py <video.mp4> --out <临时目录> --every 0.5
可选：--labels 同时裁左上角 0..1000×0..200 的花名（每0.5s一条）
依赖 opencv-python(cv2) + Pillow。抽到的帧仅辅助；最终数量必须看绿色选中框实际落格。
"""
import argparse
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
import cv2
from PIL import Image, ImageDraw, ImageFont


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--every", type=float, default=0.5)
    ap.add_argument("--labels", action="store_true")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--rows", type=int, default=4)
    ap.add_argument("--thumb", type=int, default=480)
    a = ap.parse_args(argv)
    os.makedirs(os.path.join(a.out, "sheets"), exist_ok=True)
    cap = cv2.VideoCapture(a.video)
    fps = cap.get(cv2.CAP_PROP_FPS)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    dur = n / fps if fps else 0
    print(f"duration={dur:.2f}s fps={fps:.1f} size={int(cap.get(3))}x{int(cap.get(4))}")
    count = int(dur / a.every) + 1
    frames = []
    for i in range(count):
        t = i * a.every
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
        ok, fr = cap.read()
        if not ok:
            continue
        frames.append((t, fr))
        if i % max(1, round(1 / a.every)) == 0:
            cv2.imwrite(os.path.join(a.out, "t%06.2f.jpg" % t), fr, [cv2.IMWRITE_JPEG_QUALITY, 93])
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 20)
    tw = a.thumb
    th = int(tw * 1600 / 2560)
    cols, rows = a.cols, a.rows
    per = cols * rows
    for si in range(0, len(frames), per):
        part = frames[si:si + per]
        sheet = Image.new("RGB", (cols * tw, rows * th), (20, 20, 20))
        d = ImageDraw.Draw(sheet)
        for j, (t, fr) in enumerate(part):
            im = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)).resize((tw, th), Image.LANCZOS)
            x, y = (j % cols) * tw, (j // cols) * th
            sheet.paste(im, (x, y))
            d.rectangle((x + 3, y + 3, x + 84, y + 28), fill=(0, 0, 0))
            d.text((x + 7, y + 5), "%.1fs" % t, font=font, fill=(255, 235, 80))
        p = os.path.join(a.out, "sheets", "sheet%02d.jpg" % (si // per + 1))
        sheet.save(p, quality=90)
        print("saved", p, sheet.size)
    if a.labels:
        labels = []
        for t, fr in frames:
            crop = fr[0:200, 0:1000]
            labels.append((t, Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))))
        for si in range(0, len(labels), 20):
            part = labels[si:si + 20]
            W, H = 750, 120
            sheet = Image.new("RGB", (W + 100, H * len(part)), (20, 20, 20))
            d = ImageDraw.Draw(sheet)
            for j, (t, im) in enumerate(part):
                sheet.paste(im.resize((750, 150), Image.LANCZOS).crop((0, 0, 750, 120)), (0, j * H))
                d.text((W + 10, j * H + 35), "%.1fs" % t, font=font, fill=(255, 230, 80))
            p = os.path.join(a.out, "labels_%d.jpg" % (si // 20 + 1))
            sheet.save(p, quality=90)
            print("saved", p, sheet.size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
