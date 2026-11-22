#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Chiquitita 横屏可视化：逐帧叠加
- 蓝框：YuNet 检测到的最大人脸框
- 绿框：当前裁剪框（crop.cmd.npy 映射到源坐标，本项目 scale=1 直接对应）
- 绿框外压暗，直观看到裁掉的部分
"""
import os, sys, subprocess
import numpy as np
import cv2

FF = r"os.environ.get("FFMPEG") or "ffmpeg""
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'src', 'mv.mp4')
Npy = os.path.join(HERE, 'crop.cmd.npy')
OUT = os.path.join(HERE, 'viz_face_crop.mp4')

c = np.load(Npy)
nf = c.shape[0]
cap = cv2.VideoCapture(SRC)
fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
w0 = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
h0 = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
cap.release()

det = cv2.FaceDetectorYN.create(os.path.join(HERE, 'face_yunet.onnx'), '', (0, 0), 0.9, 0.3, 0)
decode_w = min(960, w0)
decode_h = int(round(h0 * decode_w / w0 / 2) * 2)
map_x, map_y = w0 / decode_w, h0 / decode_h

dec = subprocess.Popen([FF, '-loglevel', 'error', '-i', SRC,
                        '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
enc = subprocess.Popen([FF, '-y', '-loglevel', 'error',
                        '-f', 'rawvideo', '-pix_fmt', 'bgr24',
                        '-s', f'{w0}x{h0}', '-r', f'{fps:.3f}', '-i', '-',
                        '-c:v', 'libx264', '-preset', 'medium', '-crf', '23',
                        OUT], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

OW, OH = 720, 1000
for fi in range(nf):
    raw = dec.stdout.read(w0 * h0 * 3)
    if len(raw) < w0 * h0 * 3:
        break
    frame = np.frombuffer(raw, dtype=np.uint8).reshape(h0, w0, 3).copy()
    # 最大人脸（在 decode 尺寸检测，映射回源）
    df = cv2.resize(frame, (decode_w, decode_h))
    det.setInputSize((decode_w, decode_h))
    try:
        _, faces = det.detect(df)
    except Exception:
        faces = None
    if faces is not None and len(faces):
        f = max(faces, key=lambda x: x[2] * x[3])
        fx, fy, fw, fh = [int(v) for v in f[:4]]
        fx, fy, fw, fh = int(fx * map_x), int(fy * map_y), int(fw * map_x), int(fh * map_y)
        cv2.rectangle(frame, (fx, fy), (fx + fw, fy + fh), (255, 0, 0), 3)
        cv2.putText(frame, 'face', (fx, max(0, fy - 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 0, 0), 3)
    # 裁剪框
    x0, y0 = int(c[fi][0]), int(c[fi][1])
    cv2.rectangle(frame, (x0, y0), (x0 + OW, y0 + OH), (0, 255, 0), 3)
    cv2.putText(frame, 'crop 720x1000', (x0 + 6, y0 + 34),
                cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3)
    # 框外压暗
    m = np.zeros((h0, w0), dtype=np.uint8); m[y0:y0 + OH, x0:x0 + OW] = 1
    dim = (frame * 0.30).astype(np.uint8)
    dim[y0:y0 + OH, x0:x0 + OW] = frame[y0:y0 + OH, x0:x0 + OW]
    frame = dim
    enc.stdin.write(frame.tobytes())

dec.stdout.close(); dec.terminate()
try: dec.wait(timeout=5)
except Exception: pass
enc.stdin.close(); enc.wait()
print('[ok]', OUT)
