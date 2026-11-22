#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
人脸跟踪裁剪坐标生成器（竖屏 MTV 底层）
用法: python face_track.py <input.mp4> <out.cmd> [<out.meta.json>] [<max_frames>]
- 用 ffmpeg pipe 快速解码，YuNet/DNN/Haar 逐帧检测最大人脸，EMA 平滑 + 边界 clamp
- 输出 ffmpeg sendcmd 文件（每帧设置 crop 的 x/y），使输出为固定 720x1000 竖屏、画面以人脸为中心
- 若源高 < 1000，输出 meta 标记需在 ffmpeg 端先 scale 到 Ht>=1000
"""
import cv2, numpy as np, sys, os, json, subprocess

OW, OH = 720, 1000          # 竖屏输出尺寸
DET_SCALE = 0.5             # 检测用降采样比例（加速，坐标映射回原图）
ALPHA = 0.45                # (保留) EMA 平滑系数——已改为下方锁定机制
LOCK_SEC = 5.0              # 锁定人脸后至少保持的秒数（期间不来回切）
ALPHA_LOCK = 0.12           # 锁定期内“同一主体”的轻度跟随系数（0=完全冻结）
SHIFT_RATIO = 0.4           # 检测中心与已锁中心偏移超该比例(相对画幅)视为另一主体->忽略
FF = r"os.environ.get("FFMPEG") or "ffmpeg""

def main():
    SRC = sys.argv[1]
    CMD = sys.argv[2]
    META = sys.argv[3] if len(sys.argv) > 3 else (CMD + ".meta.json")
    MAXF = int(sys.argv[4]) if len(sys.argv) > 4 else 0

    cap = cv2.VideoCapture(SRC)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    w0 = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h0 = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()

    Ht = max(h0, OH)
    Wt = int(round(w0 * Ht / h0))
    scale_up = Ht / h0

    # 解码时缩小到 decode_w 宽（减少管道数据/解码负担），检测在缩略帧，坐标映射回原图
    decode_w = min(960, w0)
    decode_h = int(round(h0 * decode_w / w0 / 2) * 2)
    map_x = w0 / decode_w
    map_y = h0 / decode_h

    here = os.path.dirname(os.path.abspath(__file__))
    detector, mode = None, None
    yunet = os.path.join(here, "face_yunet.onnx")
    dnn_p = os.path.join(here, "opencv_face_detector.pbtxt")
    dnn_w = os.path.join(here, "opencv_face_detector.caffemodel")
    if os.path.exists(yunet):
        detector = cv2.FaceDetectorYN.create(yunet, "", (0, 0), 0.9, 0.3, 0)
        mode = "yunet"
        print("[detector] YuNet")
    elif os.path.exists(dnn_w) and os.path.exists(dnn_p):
        detector = cv2.dnn.readNetFromCaffe(dnn_p, dnn_w)
        mode = "dnn"
        print("[detector] DNN SSD")
    else:
        detector = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        mode = "haar"
        print("[detector] Haar cascade")

    # ffmpeg 管道快速解码（缩小到 decode_w 宽）
    proc = subprocess.Popen([FF, "-loglevel", "error", "-i", SRC,
                              "-vf", f"scale={decode_w}:{decode_h}",
                              "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    LOCK_FRAMES = max(1, int(round(LOCK_SEC * fps)))
    prev = None
    lock_center = None
    lock_until = -1
    lines, coords, fi, miss = [], [], 0, 0
    while True:
        raw = proc.stdout.read(decode_w * decode_h * 3)
        if len(raw) < decode_w * decode_h * 3:
            break
        if MAXF and fi >= MAXF:
            break
        frame = np.frombuffer(raw, dtype=np.uint8).reshape(decode_h, decode_w, 3)
        cxo = cyo = None
        small = cv2.resize(frame, None, fx=DET_SCALE, fy=DET_SCALE)
        if mode == "yunet":
            detector.setInputSize((small.shape[1], small.shape[0]))
            _, faces = detector.detect(small)
            if faces is not None and len(faces) > 0:
                b = max(faces, key=lambda f: f[2] * f[3])
                cxo = (b[0] + b[2] / 2.0) / DET_SCALE * map_x
                cyo = (b[1] + b[3] / 2.0) / DET_SCALE * map_y
        elif mode == "dnn":
            blob = cv2.dnn.blobFromImage(small, 1.0, (300, 300), (104, 177, 123))
            detector.setInput(blob)
            dets = detector.forward()
            best, ba = None, 0
            for i in range(dets.shape[2]):
                if float(dets[0, 0, i, 2]) > 0.6:
                    bb = dets[0, 0, i, 3:7] * np.array(
                        [small.shape[1], small.shape[0], small.shape[1], small.shape[0]])
                    x1, y1, x2, y2 = bb.astype(int)
                    a = (x2 - x1) * (y2 - y1)
                    if a > ba:
                        ba, best = a, ((x1 + x2) / 2.0, (y1 + y2) / 2.0)
            if best:
                cxo, cyo = best[0] / DET_SCALE * map_x, best[1] / DET_SCALE * map_y
        else:
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            faces = detector.detectMultiScale(gray, 1.1, 3, minSize=(30, 30))
            if len(faces) > 0:
                x, y, bw, bh = max(faces, key=lambda f: f[2] * f[3])
                cxo, cyo = (x + bw / 2.0) / DET_SCALE * map_x, (y + bh / 2.0) / DET_SCALE * map_y

        if cxo is None:
            miss += 1
            cx, cy = lock_center if lock_center is not None else (prev if prev else (Wt / 2.0, Ht / 2.0))
        else:
            cand = (cxo * scale_up, cyo * scale_up)
            if lock_center is None or fi >= lock_until:
                # 重新锁定到当前最大人脸主体
                lock_center = cand
                lock_until = fi + LOCK_FRAMES
                cx, cy = lock_center
            else:
                dx = abs(cand[0] - lock_center[0]) / Wt
                dy = abs(cand[1] - lock_center[1]) / Ht
                if max(dx, dy) < SHIFT_RATIO:
                    # 同一主体：轻度跟随，避免完全冻结
                    lock_center = (ALPHA_LOCK * cand[0] + (1 - ALPHA_LOCK) * lock_center[0],
                                   ALPHA_LOCK * cand[1] + (1 - ALPHA_LOCK) * lock_center[1])
                    cx, cy = lock_center
                else:
                    # 另一主体/大幅偏移：保持当前锁定，不来回切
                    cx, cy = lock_center

        px, py = cx, cy
        prev = (px, py)
        x0 = int(max(0, min(Wt - OW, px - OW / 2.0)))
        y0 = int(max(0, min(Ht - OH, py - OH / 2.0)))
        coords.append([x0, y0])
        fi += 1

    proc.stdout.close()
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        pass

    with open(CMD, "w") as f:
        f.write("\n".join(lines) + "\n")
    np.save(CMD + ".npy", np.array(coords, dtype=np.int32))
    meta = {"Wt": Wt, "Ht": Ht, "scale": round(scale_up, 4), "fps": round(fps, 3),
            "frames": fi, "miss": miss, "miss_pct": round(100 * miss / max(fi, 1), 1),
            "need_upscale": h0 < OH, "detector": mode}
    with open(META, "w") as f:
        json.dump(meta, f, indent=2)
    print(f"[done] frames={fi}/{n} mode={mode} Wt={Wt} Ht={Ht} scale={scale_up:.3f} "
          f"miss={miss}({meta['miss_pct']}%) need_upscale={h0<OH}")

if __name__ == "__main__":
    main()
