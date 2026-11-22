#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import cv2, numpy as np, subprocess, os, re, json

WORK = os.path.dirname(os.path.abspath(__file__))
os.chdir(WORK)
FF = r"os.environ.get("FFMPEG") or "ffmpeg""
FFP = os.environ.get("FFPROBE") or "ffprobe"
OUT = r"D:/DiskD/ClawData/WorkBuddy/mtv/Chiquitita_ABBA_720x1000.mp4"

# 1) 尺寸 + 时长
r = subprocess.run([FFP, "-v", "error", "-show_entries",
                    "format=duration:stream=width,height", "-of",
                    "default=noprint_wrappers=1", OUT], capture_output=True, text=True)
print("PROBE:", r.stdout.strip())

fd = cv2.FaceDetectorYN.create("face_yunet.onnx", "", (0, 0), 0.9, 0.3, 0)

def face_center(png):
    im = cv2.imread(png)
    if im is None:
        return None
    h, w = im.shape[:2]
    fd.setInputSize((w, h))
    _, faces = fd.detect(im)
    if faces is None or len(faces) == 0:
        return None
    b = max(faces, key=lambda f: f[2] * f[3])
    cx = (b[0] + b[2] / 2.0) / w
    cy = (b[1] + b[3] / 2.0) / h
    return (round(cx, 2), round(cy, 2))

print("=== 人脸跟踪校验 (人脸中心应靠近水平 x≈0.5) ===")
for t in [10, 30, 60, 120, 180, 240, 300]:
    p = f"_vf_{t}.png"
    subprocess.run([FF, "-ss", str(t), "-i", OUT, "-frames:v", "1", "-y", p],
                   capture_output=True)
    fc = face_center(p)
    print(f"  t={t:3d}s  face_center(x,y)={fc if fc else 'NOFACE'}")
    if os.path.exists(p):
        os.remove(p)

# 2) 卡片/字幕存在性（像素）
def pix(png, pred):
    im = cv2.imread(png)
    arr = im.astype(int)
    r_, g_, b_ = arr[:, :, 2], arr[:, :, 1], arr[:, :, 0]
    return int(pred(r_, g_, b_).sum())

print("=== 字幕/卡片校验 ===")
for t, kind in [(2, "歌名卡白字"), (60, "橙字歌词")]:
    p = f"_vc_{t}.png"
    subprocess.run([FF, "-ss", str(t), "-i", OUT, "-frames:v", "1", "-y", p],
                   capture_output=True)
    im = cv2.imread(p)
    if im is None:
        print(f"  t={t} {kind}: 无法读帧"); continue
    if kind == "歌名卡白字":
        white = pix(p, lambda r, g, b: (r > 220) & (g > 220) & (b > 220))
        print(f"  t={t} {kind}: 白字像素={white} -> {'OK' if white > 1000 else '缺失'}")
    else:
        orange = pix(p, lambda r, g, b: (r > 200) & (g > 90) & (g < 180) & (b < 90))
        print(f"  t={t} {kind}: 橙字像素={orange} -> {'OK' if orange > 300 else '缺失'}")
    if os.path.exists(p):
        os.remove(p)
print("DONE")
