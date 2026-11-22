#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段一 · 人脸跟踪：生成逐帧裁剪坐标 crop.cmd.npy (N,2) int32。

算法（吸收龙族 FTP 原版 face_x_pan.py 的粘性状态机，并修复其兼容问题）：
  YuNet 双阈值检测（主 0.7 / 低 0.35 兜底）
  -> 首次锁定取最大人脸
  -> 后续按「最近候选」跟随，1 张脸变 2 张脸时按面积 0.9x 滞回切换、
     面积差超过 1.3x 才抢回主角（不对称滞回，防反复横跳）
  -> 每帧朝目标最多平移 --max-step 像素（线性限幅，消除逐帧跳变）

坐标空间约定：Ht = max(H0, OH)，Wt = round(W0 * Ht / H0)。
输出的 (x0, y0) 是 Wt x Ht 工作空间里 720x1000 裁剪框的左上角。
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

SKILL_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL = SKILL_ROOT / "models" / "face_yunet.onnx"
FF = os.environ.get("FFMPEG") or "ffmpeg"
VERSION = "1.0.0"


def parse_args():
    p = argparse.ArgumentParser(description="人脸跟踪生成逐帧裁剪坐标")
    p.add_argument("input", help="源视频路径")
    p.add_argument("-o", "--out", default="", help="输出 npy，默认 <输入名>.crop.raw.npy")
    p.add_argument("--width", type=int, default=720, help="竖屏输出宽，默认 720")
    p.add_argument("--height", type=int, default=1000, help="竖屏输出高，默认 1000")
    p.add_argument("--step", type=int, default=10, help="每 N 帧检测一次，默认 10")
    p.add_argument("--max-step", type=int, default=8,
                   help="每帧最大平移像素，默认 8；原版 1 跟不住快速横移，6~10 较稳")
    p.add_argument("--main-thr", type=float, default=0.7, help="YuNet 主阈值，默认 0.7")
    p.add_argument("--low-thr", type=float, default=0.35, help="YuNet 兜底阈值，默认 0.35")
    p.add_argument("--model", default=str(DEFAULT_MODEL), help="YuNet ONNX 模型路径")
    p.add_argument("--max-frames", type=int, default=0, help="只处理前 N 帧（0=全片），用于试跑")
    return p.parse_args()


def build_detectors(model_path, main_thr, low_thr):
    """OpenCV 5.0 已移除 CascadeClassifier，兜底改用 YuNet 低阈值重检。"""
    main_det = low_det = None
    if not os.path.exists(model_path):
        print("[warn] 找不到 YuNet 模型:", model_path, file=sys.stderr)
        return None, None
    try:
        main_det = cv2.FaceDetectorYN.create(model_path, "", (0, 0), main_thr, 0.3, 0)
        low_det = cv2.FaceDetectorYN.create(model_path, "", (0, 0), low_thr, 0.3, 0)
        print(f"[detector] YuNet ONNX 就绪 (主 {main_thr} / 兜底 {low_thr})", flush=True)
    except Exception as e:
        print("[warn] YuNet 加载失败:", e, file=sys.stderr)
    return main_det, low_det


def detect_candidates(frame, detectors, map_x, map_y):
    """返回 [(cx, cy, area)]，已映射回 Wt x Ht 工作坐标系。"""
    h, w = frame.shape[:2]
    for det in detectors:
        if det is None:
            continue
        cands = []
        try:
            det.setInputSize((w, h))
            _, faces = det.detect(frame)
            if faces is not None and len(faces):
                for f in faces:
                    cands.append((
                        float((f[0] + f[2] / 2.0) * map_x),
                        float((f[1] + f[3] / 2.0) * map_y),
                        float(f[2] * f[3] * map_x * map_y),
                    ))
        except Exception:
            cands = []
        if cands:
            return cands
    return []


def choose_target(cands, locked, focused_on_second, subj_cx, subj_cy):
    """粘性状态机 + 不对称滞回，返回 (cx, cy, focused_on_second)。"""
    if not locked:
        c = max(cands, key=lambda c: c[2])
        return c[0], c[1], False

    nearest = min(cands, key=lambda c: (c[0] - subj_cx) ** 2 + (c[1] - subj_cy) ** 2)
    chosen = None
    if focused_on_second:
        biggest = max(cands, key=lambda c: c[2])
        if biggest[2] > 1.3 * nearest[2]:
            chosen = biggest
            focused_on_second = False
        else:
            chosen = nearest
    else:
        if len(cands) >= 2:
            others = [c for c in cands if c is not nearest]
            second = max(others, key=lambda c: c[2])
            if second[2] >= 0.9 * nearest[2]:
                chosen = second
                focused_on_second = True
        if chosen is None:
            biggest = max(cands, key=lambda c: c[2])
            chosen = biggest if biggest[2] > 1.3 * nearest[2] else nearest
    return chosen[0], chosen[1], focused_on_second


def main():
    a = parse_args()
    src = a.input
    if not os.path.exists(src):
        sys.exit(f"[error] 源视频不存在: {src}")
    out = a.out or (os.path.splitext(src)[0] + ".crop.raw.npy")
    meta_path = out[:-4] + ".meta.json" if out.endswith(".npy") else out + ".meta.json"
    OW, OH = a.width, a.height

    cap = cv2.VideoCapture(src)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    w0 = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h0 = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    nf = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    cap.release()
    if not w0 or not h0:
        sys.exit("[error] 无法读取视频尺寸")

    Ht = max(h0, OH)
    Wt = int(round(w0 * Ht / h0))
    scale_up = Ht / h0
    decode_w = min(960, w0)
    decode_h = int(round(h0 * decode_w / w0 / 2) * 2)
    map_x, map_y = Wt / decode_w, Ht / decode_h

    print(f"[prep] src={w0}x{h0} fps={fps:.3f} frames={nf} "
          f"coord_space={Wt}x{Ht} decode={decode_w}x{decode_h} "
          f"step={a.step} max_step={a.max_step}", flush=True)

    detectors = build_detectors(a.model, a.main_thr, a.low_thr)
    cmd = [FF, "-loglevel", "error", "-i", src,
           "-vf", f"scale={decode_w}:{decode_h}",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    if a.max_frames > 0:
        cmd[5:5] = ["-frames:v", str(a.max_frames)]  # 输入之后、输出选项之前
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    x0 = (Wt - OW) // 2
    y0 = (Ht - OH) // 2
    tx, ty = x0, y0
    coords = []
    locked = False
    focused_on_second = False
    subj_cx = subj_cy = 0.0
    n_detect = n_hit = 0
    fi = 0
    frame_bytes = decode_w * decode_h * 3
    limit = a.max_frames if a.max_frames > 0 else (nf or 1 << 60)

    while fi < limit:
        raw = proc.stdout.read(frame_bytes)
        if len(raw) < frame_bytes:
            break
        if fi % a.step == 0:
            frame = np.frombuffer(raw, dtype=np.uint8).reshape(decode_h, decode_w, 3)
            cands = detect_candidates(frame, detectors, map_x, map_y)
            n_detect += 1
            if cands:
                n_hit += 1
                subj_cx, subj_cy, focused_on_second = choose_target(
                    cands, locked, focused_on_second, subj_cx, subj_cy)
                tx = int(max(0, min(Wt - OW, subj_cx - OW / 2)))
                ty = int(max(0, min(Ht - OH, subj_cy - OH / 2)))
                locked = True
            else:
                locked = False  # 主体丢失：停原位等下次检测，不乱跳
        if locked:
            x0 += int(max(-a.max_step, min(a.max_step, tx - x0)))
            y0 += int(max(-a.max_step, min(a.max_step, ty - y0)))
        coords.append([x0, y0])
        fi += 1
        if fi % 3000 == 0:
            print(f"  progress {fi}/{nf} frames, x0={x0}", flush=True)

    proc.stdout.close()
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        pass

    if not coords:
        sys.exit("[error] 未解码到任何帧，检查 ffmpeg 与视频编码")
    arr = np.array(coords, dtype=np.int32)
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    np.save(out, arr)
    meta = {
        "skill": "face-track-vertical-mtv", "version": VERSION, "stage": "track",
        "Wt": Wt, "Ht": Ht, "OW": OW, "OH": OH,
        "scale": round(scale_up, 4), "fps": round(fps, 3), "frames": len(coords),
        "source_width": w0, "source_height": h0,
        "step": a.step, "step_move": a.max_step, "need_upscale": h0 < OH,
        "detector": f"yunet-{a.main_thr}+low-{a.low_thr}-fallback",
        "mode": "sticky-hysteresis-0.9-1.3",
        "detect_hit_rate": round(100 * n_hit / max(n_detect, 1), 1),
    }
    with open(meta_path, "w") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    print(f"[done] frames={len(coords)} detect={n_detect} hit={n_hit} "
          f"({meta['detect_hit_rate']}%) x_range=[{arr[:,0].min()},{arr[:,0].max()}] "
          f"y_range=[{arr[:,1].min()},{arr[:,1].max()}]", flush=True)
    print(f"[out] {out}\n[out] {meta_path}", flush=True)


if __name__ == "__main__":
    main()
