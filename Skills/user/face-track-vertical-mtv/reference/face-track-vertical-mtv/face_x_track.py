#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
人脸跟踪裁剪（每 10 帧更新一次横坐标）
- 解码缩小后用 YuNet 检测人脸
- 每 10 帧：取最大人脸中心 -> 作为裁剪框中心（x 与 y）
- 两帧更新之间保持上一框不变（消除逐帧抖动）
- 无人脸时保持上一框（不跳）
- 输出与 face_crop_encode.py 兼容的 crop.cmd.npy (N,2 int32, 工作坐标 Wt x Ht)

用法: python face_x_track.py <input.mp4> <out.cmd> [<out.meta.json>] [<max_frames>]
"""
import os, sys, json, subprocess
import numpy as np
import cv2

OW, OH = 720, 1000          # 竖屏输出尺寸
STEP = 10                   # 每 10 帧用人脸检测更新一次
FF = r"os.environ.get("FFMPEG") or "ffmpeg""


def main():
    SRC = sys.argv[1]
    CMD = sys.argv[2]
    META = sys.argv[3] if len(sys.argv) > 3 else (CMD + '.meta.json')
    MAXF = int(sys.argv[4]) if len(sys.argv) > 4 else 0

    here = os.path.dirname(os.path.abspath(__file__))
    cap = cv2.VideoCapture(SRC)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    w0 = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h0 = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    nf = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    cap.release()

    Ht = max(h0, OH)
    Wt = int(round(w0 * Ht / h0))
    scale_up = Ht / h0

    # YuNet 人脸检测器（本机已验证可靠）
    det = cv2.FaceDetectorYN.create(os.path.join(here, 'face_yunet.onnx'), '',
                                    (0, 0), 0.9, 0.3, 0)

    decode_w = min(960, w0)
    decode_h = int(round(h0 * decode_w / w0 / 2) * 2)
    proc = subprocess.Popen([FF, '-loglevel', 'error', '-i', SRC,
                             '-vf', f'scale={decode_w}:{decode_h}',
                             '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    map_x, map_y = Wt / decode_w, Ht / decode_h
    default = (int((Wt - OW) / 2), int((Ht - OH) / 2))
    last = default
    coords = []
    fi = 0
    while True:
        raw = proc.stdout.read(decode_w * decode_h * 3)
        if len(raw) < decode_w * decode_h * 3:
            break
        if MAXF and fi >= MAXF:
            break
        if fi % STEP == 0:
            frame = np.frombuffer(raw, dtype=np.uint8).reshape(decode_h, decode_w, 3)
            det.setInputSize((decode_w, decode_h))
            try:
                _, faces = det.detect(frame)
            except Exception:
                faces = None
            if faces is not None and len(faces):
                # 最大人脸（按面积）
                f = max(faces, key=lambda x: x[2] * x[3])
                cx = (f[0] + f[2] / 2.0) * map_x
                cy = (f[1] + f[3] / 2.0) * map_y
                x0 = int(max(0, min(Wt - OW, round(cx - OW / 2.0))))
                y0 = int(max(0, min(Ht - OH, round(cy - OH / 2.0))))
                last = (x0, y0)
            # 无人脸 -> 保持 last 不变
        coords.append(list(last))
        fi += 1

    proc.stdout.close()
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        pass

    arr = np.array(coords, dtype=np.int32)
    with open(CMD, 'w') as f:
        f.write('\n'.join(f'{x} {y}' for x, y in coords) + '\n')
    np.save(CMD + '.npy', arr)
    meta = {'Wt': Wt, 'Ht': Ht, 'scale': round(scale_up, 4), 'fps': round(fps, 3),
            'frames': len(coords), 'step': STEP, 'need_upscale': h0 < OH,
            'detector': 'yunet', 'mode': 'face-x-every-%d-frames' % STEP}
    with open(META, 'w') as f:
        json.dump(meta, f, indent=2)
    print(f'[done] frames={len(coords)} Wt={Wt} Ht={Ht} step={STEP} '
          f'detector=yunet scale={scale_up:.3f}')


if __name__ == '__main__':
    main()
