#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
场景级固定框竖屏裁剪坐标生成器（借鉴 kamilstanuch/Autocrop-vertical）
- PySceneDetect 切分场景
- 每场景取代表帧，用 YOLOv8 检测人 + Haar 检测脸（无 YOLO 时回退 YuNet 人脸）
- 每个场景选定一个固定裁剪中心 -> 720x1000 窗口 -> 整场景所有帧用同一 (x0,y0)
  （即「为每个场景选一个固定裁剪框」，彻底消除逐帧抖动/来回切）
- 输出与 face_crop_encode.py 兼容的 crop.cmd.npy (N,2 int32, 工作坐标 Wt x Ht)

用法: python scene_track.py <input.mp4> <out.cmd> [<out.meta.json>] [<max_frames>]
"""
import os, sys, json, subprocess
import numpy as np
import cv2

OW, OH = 720, 1000          # 竖屏输出尺寸
FF = r"os.environ.get("FFMPEG") or "ffmpeg""


# ---------- 检测器（懒加载，失败回退） ----------
_yolo = None
_cascade = None
_yunet = None
_detector_kind = None

def _init_detector(here):
    global _yolo, _cascade, _yunet, _detector_kind
    if _detector_kind is not None:
        return
    # 优先 YOLOv8 + Haar（与 Autocrop-vertical 一致）
    try:
        from ultralytics import YOLO
        _yolo = YOLO('yolov8n.pt')
        _cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        _detector_kind = 'yolo'
        print('[detector] YOLOv8 + Haar (Autocrop-vertical style)')
        return
    except Exception as e:
        print('[detector] YOLO unavailable ->', e)
    # 回退 YuNet 人脸（本机已验证可用）
    p = os.path.join(here, 'face_yunet.onnx')
    if os.path.exists(p):
        _yunet = cv2.FaceDetectorYN.create(p, '', (0, 0), 0.9, 0.3, 0)
        _detector_kind = 'yunet'
        print('[detector] YuNet fallback')
        return
    _cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    _detector_kind = 'haar'
    print('[detector] Haar-only fallback')


def detect_targets(frame):
    """返回该帧目标框 [[x1,y1,x2,y2],...]（像素坐标）。"""
    H, W = frame.shape[:2]
    targets = []
    if _detector_kind == 'yolo' and _yolo is not None:
        try:
            res = _yolo([frame], verbose=False)
            for r in res:
                for b in r.boxes:
                    if int(b.cls[0]) == 0:           # person
                        x1, y1, x2, y2 = [int(i) for i in b.xyxy[0]]
                        roi = frame[y1:y2, x1:x2]
                        face = None
                        if roi.size and _cascade is not None:
                            g = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
                            fs = _cascade.detectMultiScale(g, 1.1, 5, minSize=(30, 30))
                            if len(fs):
                                fx, fy, fw, fh = fs[0]
                                face = [x1 + fx, y1 + fy, x1 + fx + fw, y1 + fy + fh]
                        targets.append(face if face else [x1, y1, x2, y2])
        except Exception:
            pass
    if not targets and _yunet is not None:
        small = cv2.resize(frame, (640, 480))
        _yunet.setInputSize((small.shape[1], small.shape[0]))
        _, faces = _yunet.detect(small)
        if faces is not None:
            sx, sy = W / small.shape[1], H / small.shape[0]
            for f in faces:
                x1, y1, w, h = [int(v) for v in f[:4]]
                targets.append([int(x1 * sx), int(y1 * sy),
                                int((x1 + w) * sx), int((y1 + h) * sy)])
    if not targets and _cascade is not None:
        g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        fs = _cascade.detectMultiScale(g, 1.1, 5, minSize=(30, 30))
        for (fx, fy, fw, fh) in fs:
            targets.append([fx, fy, fx + fw, fy + fh])
    return targets


def choose_center(targets, Wt, Ht):
    """从目标框选裁剪中心（工作坐标 Wt x Ht）。返回 (cx, cy) 或 None。"""
    if not targets:
        return None
    # 多人 -> enclosing box 中心；单人 -> 该框中心
    xs = [b[0] for b in targets] + [b[2] for b in targets]
    ys = [b[1] for b in targets] + [b[3] for b in targets]
    cx = (min(xs) + max(xs)) / 2.0
    cy = (min(ys) + max(ys)) / 2.0
    return cx, cy


def compute_crop(cx, cy, Wt, Ht):
    x0 = int(max(0, min(Wt - OW, round(cx - OW / 2.0))))
    y0 = int(max(0, min(Ht - OH, round(cy - OH / 2.0))))
    return x0, y0


def detect_scenes(SRC, fps, nf):
    """ffmpeg 原生 scene 滤镜切分（不依赖 scenedetect 版本 API）。
    返回 [(start_f,end_f),...] 或 None（失败/无切点）。"""
    import re
    try:
        cmd = [FF, '-hide_banner', '-i', SRC,
               '-filter:v', "select=gt(scene\\,0.35),showinfo",
               '-f', 'null', '-']
        p = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL,
                           text=True, timeout=900)
        cuts = []
        for m in re.findall(r'pts_time:([\d.]+)', p.stderr):
            c = round(float(m) * fps)
            if 1 < c < nf - 1:
                cuts.append(c)
        if not cuts:
            return None
        scenes = [(0, cuts[0])]
        for i in range(len(cuts) - 1):
            scenes.append((cuts[i], cuts[i + 1]))
        scenes.append((cuts[-1], nf))
        print(f'[scene] ffmpeg scene detect -> {len(scenes)} scenes '
              f'(thr=0.35, cuts={cuts[:12]})')
        return scenes
    except Exception as e:
        print('[scene] ffmpeg scene detect failed ->', e)
        return None


def main():
    SRC = sys.argv[1]
    CMD = sys.argv[2]
    META = sys.argv[3] if len(sys.argv) > 3 else (CMD + '.meta.json')
    MAXF = int(sys.argv[4]) if len(sys.argv) > 4 else 0

    here = os.path.dirname(os.path.abspath(__file__))
    _init_detector(here)

    cap = cv2.VideoCapture(SRC)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    w0 = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h0 = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    nf = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    cap.release()

    Ht = max(h0, OH)
    Wt = int(round(w0 * Ht / h0))
    scale_up = Ht / h0

    # 场景边界（帧号）
    scenes = detect_scenes(SRC, fps, nf)
    if not scenes:
        scenes = [(0, nf)]
    n_scenes = len(scenes)

    # 解码缩小（任意尺寸，最终坐标都映射到 Wt x Ht 空间）
    decode_w = min(960, w0)
    decode_h = int(round(h0 * decode_w / w0 / 2) * 2)
    proc = subprocess.Popen([FF, '-loglevel', 'error', '-i', SRC,
                              '-vf', f'scale={decode_w}:{decode_h}',
                              '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    crop_for_scene = [None] * n_scenes
    default_crop = (int((Wt - OW) / 2), int((Ht - OH) / 2))  # 画面中心
    last_valid = default_crop
    cur = 0
    fi = 0
    coords = []
    while True:
        raw = proc.stdout.read(decode_w * decode_h * 3)
        if len(raw) < decode_w * decode_h * 3:
            break
        if MAXF and fi >= MAXF:
            break
        # 推进场景索引
        while cur < n_scenes - 1 and fi >= scenes[cur + 1][0]:
            cur += 1
        sf, ef = scenes[cur]
        # 该场景尚未确定框 -> 在场景前 1/4 处做代表帧检测（规避开场黑场）
        if crop_for_scene[cur] is None:
            det_at = sf + max(2, (ef - sf) // 4)
            if fi >= det_at:
                frame = np.frombuffer(raw, dtype=np.uint8).reshape(decode_h, decode_w, 3)
                targets = detect_targets(frame)
                center = choose_center(targets, decode_w, decode_h)
                if center is None:
                    # 该场景无人脸/人 -> 沿用上一有效框（保持连续，不跳）
                    crop_for_scene[cur] = last_valid
                else:
                    cx = center[0] / decode_w * Wt
                    cy = center[1] / decode_h * Ht
                    crop_for_scene[cur] = compute_crop(cx, cy, Wt, Ht)
                last_valid = crop_for_scene[cur]
        x0, y0 = crop_for_scene[cur] if crop_for_scene[cur] else last_valid
        coords.append([x0, y0])
        fi += 1

    proc.stdout.close()
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        pass

    # 若末尾场景未触发检测（太短），补默认
    coords = [c if c else list(last_valid) for c in coords]
    arr = np.array(coords, dtype=np.int32)
    # 写 sendcmd 格式（遗留，无害）
    with open(CMD, 'w') as f:
        f.write('\n'.join(f'{x} {y}' for x, y in coords) + '\n')
    np.save(CMD + '.npy', arr)
    meta = {'Wt': Wt, 'Ht': Ht, 'scale': round(scale_up, 4), 'fps': round(fps, 3),
            'frames': len(coords), 'scenes': n_scenes,
            'need_upscale': h0 < OH, 'detector': _detector_kind,
            'mode': 'scene-fixed-crop'}
    with open(META, 'w') as f:
        json.dump(meta, f, indent=2)
    print(f'[done] frames={len(coords)} scenes={n_scenes} Wt={Wt} Ht={Ht} '
          f'detector={_detector_kind} scale={scale_up:.3f}')


if __name__ == '__main__':
    main()
