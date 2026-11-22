#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Chiquitita 横屏诊断可视化：逐帧叠加检测与裁剪框，生成 viz_yolo.mp4
- 白框：YuNet 人脸检测结果（较粗的一框=当前用于定位的「最大人脸」）
- 蓝框：YOLOv8 人体(person)检测结果（人脸找不到时的回退依据）
- 绿框：当前裁剪框（来自 crop.cmd.npy，映射到源坐标）
- 顶部状态：本帧的定位依据（face 最大人脸 / person 多人重心 / hold 保持）
- 绿框外压暗，便于观察裁剪是否对准
检测按算法同款节奏（每 10 帧一次），帧间沿用上次框，避免闪烁。
用法: python viz_yolo.py [out.mp4]
"""
import os, sys, subprocess
import numpy as np
import cv2

FF = r"os.environ.get("FFMPEG") or "ffmpeg""
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'src', 'mv.mp4')
Npy = os.path.join(HERE, 'crop.cmd.npy')
META = os.path.join(HERE, 'crop.cmd.meta.json')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'viz_yolo.mp4')

import json
OW, OH = 720, 1000
STEP = 10                     # 与 face_x_pan.py 同款检测节奏

c = np.load(Npy)
nf = c.shape[0]
cap = cv2.VideoCapture(SRC)
fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
w0 = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
h0 = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
cap.release()

if os.path.exists(META):
    meta = json.load(open(META))
    Wt, Ht = meta['Wt'], meta['Ht']
else:
    Wt, Ht = w0, h0
sx, sy = w0 / Wt, h0 / Ht        # 工作坐标 -> 源坐标
# 裁剪框尺寸（源坐标）
OWs, OHs = int(round(OW * sx)), int(round(OH * sy))

det = cv2.FaceDetectorYN.create(os.path.join(HERE, 'face_yunet.onnx'), '', (0, 0), 0.9, 0.3, 0)
decode_w = min(960, w0)
decode_h = int(round(h0 * decode_w / w0 / 2) * 2)
mx, my = w0 / decode_w, h0 / decode_h     # decode -> 源

from ultralytics import YOLO
yolo = YOLO(os.path.join(HERE, 'yolov8n.pt'))

dec = subprocess.Popen([FF, '-loglevel', 'error', '-i', SRC,
                        '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
enc = subprocess.Popen([FF, '-y', '-loglevel', 'error',
                        '-f', 'rawvideo', '-pix_fmt', 'bgr24',
                        '-s', f'{w0}x{h0}', '-r', f'{fps:.3f}', '-i', '-',
                        '-c:v', 'libx264', '-preset', 'medium', '-crf', '23',
                        '-pix_fmt', 'yuv420p', OUT],
                       stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

WHITE, BLUE, GREEN = (255, 255, 255), (255, 0, 0), (0, 255, 0)
faces_src, persons_src, status, target = [], [], 'hold', None

for fi in range(nf):
    raw = dec.stdout.read(w0 * h0 * 3)
    if len(raw) < w0 * h0 * 3:
        break
    frame = np.frombuffer(raw, dtype=np.uint8).reshape(h0, w0, 3).copy()

    if fi % STEP == 0:
        df = cv2.resize(frame, (decode_w, decode_h))
        det.setInputSize((decode_w, decode_h))
        try:
            _, faces = det.detect(df)
        except Exception:
            faces = None
        # 人脸
        faces_src = []
        if faces is not None and len(faces):
            for f in faces:
                fx, fy, fw, fh = [int(v) for v in f[:4]]
                faces_src.append((int(fx * mx), int(fy * my), int(fw * mx), int(fh * my)))
        # 人体
        res = yolo(df, verbose=False)[0]
        persons_src = []
        for b in res.boxes:
            if int(b.cls) == 0:
                x1, y1, x2, y2 = b.xyxy[0].tolist()
                persons_src.append((int(x1 * mx), int(y1 * my),
                                    int(x2 * mx), int(y2 * my)))
        # 状态与目标（复刻 face_x_pan 逻辑）
        if faces_src:
            mf = max(faces_src, key=lambda r: r[2] * r[3])
            cx = mf[0] + mf[2] / 2.0
            cy = mf[1] + mf[3] / 2.0
            status = 'face(max)'
        elif persons_src:
            cx = sum((b[0] + b[2]) / 2.0 for b in persons_src) / len(persons_src)
            cy = sum((b[1] + b[3]) / 2.0 for b in persons_src) / len(persons_src)
            status = f'person x{len(persons_src)}'
        else:
            status = 'hold(no det)'
            cx = cy = None
        if cx is not None:
            target = (int(cx), int(cy))

    # 人体蓝框
    for x1, y1, x2, y2 in persons_src:
        cv2.rectangle(frame, (x1, y1), (x2, y2), BLUE, 3)
    # 人脸白框（最大人脸更粗 + 标注）
    mf = max(faces_src, key=lambda r: r[2] * r[3]) if faces_src else None
    for r in faces_src:
        x, y, ww, hh = r
        if r is mf:
            cv2.rectangle(frame, (x, y), (x + ww, y + hh), WHITE, 4)
        else:
            cv2.rectangle(frame, (x, y), (x + ww, y + hh), WHITE, 2)
    # 目标点
    if target is not None:
        cv2.drawMarker(frame, target, (0, 255, 255), cv2.MARKER_CROSS, 26, 3)
    # 裁剪绿框
    x0, y0 = int(c[fi][0] * sx), int(c[fi][1] * sy)
    cv2.rectangle(frame, (x0, y0), (x0 + OWs, y0 + OHs), GREEN, 3)
    cv2.putText(frame, 'crop 720x1000', (x0 + 6, y0 + 34),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, GREEN, 3)
    # 顶部状态
    cv2.putText(frame, f'f{fi}  det:{status}', (16, 46),
                cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 255, 255), 3)
    # 框外压暗
    dim = (frame * 0.30).astype(np.uint8)
    dim[y0:y0 + OHs, x0:x0 + OWs] = frame[y0:y0 + OHs, x0:x0 + OWs]
    frame = dim
    enc.stdin.write(frame.tobytes())
    if fi % 500 == 0:
        print('frame', fi, '/', nf, flush=True)

dec.stdout.close(); dec.terminate()
try: dec.wait(timeout=5)
except Exception: pass
enc.stdin.close(); enc.wait()
print('[ok]', OUT)
