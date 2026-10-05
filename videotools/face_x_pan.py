#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
人脸跟踪裁剪（竖屏 MTV 主体追踪）

为横屏视频生成竖屏(720x1000)裁剪轨迹：逐帧用人脸/人体检测锁定「主体」，
输出每帧的裁剪框左上角坐标 (x0,y0)（工作坐标 Wt x Ht），供后续编码脚本
(如 face_crop_encode.py) 逐帧 crop 生成竖屏视频。

检测节奏与主体策略
- 每 STEP=10 帧检测一次；优先 YuNet 人脸，无人脸回退 YOLOv8 所有 person
- 首次检测到主体 -> 取面积最大者，直接跳到其位置
- 连续锁定：每帧朝目标平移 1px 平滑跟随（纯平移、绝不跳变）
- 不对称滞回切换（一张脸 -> 两张脸场景）：
    * 焦点在第1张脸：出现第2张脸且 面积2 >= 0.9*面积1 -> 焦点切到第2张，平滑移过去
    * 焦点在第2张脸：仅当 面积1 > 1.3*面积2 才切回第1张，否则一直追踪第2张
    * 其余情况按粘性规则(跟离上次主体中心最近的候选)继续
- 检测丢失(人脸+人体都没有) -> 解除锁定，停在原位，等下次重新检测到再直接跳

模型
- 本目录下的 face_yunet.onnx（YuNet 人脸）与 yolov8n.pt（YOLOv8 人体）
- 依赖 ffmpeg 可执行文件（见 FF 常量，可按需修改）

输出
- <out.cmd>            ：np.save 的 (N,2) int32 裁剪坐标（主产物）
- <out.cmd>.txt        ：同内容的文本备份（调试用）
- <out.meta.json>      ：元信息（Wt/Ht/scale/fps/frames/mode 等）

用法: python face_x_pan.py <input.mp4> <out.cmd> [<out.meta.json>] [<max_frames>]
"""
import os, sys, json, subprocess
import numpy as np
import cv2

OW, OH = 720, 1000          # 竖屏输出尺寸
STEP = 10                   # 每 10 帧检测一次设目标
FF = r"C:/Users/zhuxi/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-8.1.1-full_build/bin/ffmpeg.exe"
_yolo = None                # 懒加载的 YOLO 模型缓存


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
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

    det = cv2.FaceDetectorYN.create(os.path.join(here, 'face_yunet.onnx'), '',
                                    (0, 0), 0.9, 0.3, 0)

    decode_w = min(960, w0)
    decode_h = int(round(h0 * decode_w / w0 / 2) * 2)
    proc = subprocess.Popen([FF, '-loglevel', 'error', '-i', SRC,
                             '-vf', f'scale={decode_w}:{decode_h}',
                             '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    map_x, map_y = Wt / decode_w, Ht / decode_h
    # 初始横坐标 = 原视频正中；纵坐标 = 竖直居中；目标初始=同
    x0 = (Wt - OW) // 2
    y0 = (Ht - OH) // 2
    tx, ty = x0, y0

    coords = []
    fi = 0
    locked = False     # 是否已锁定主体（粘性跟踪）
    subj_cx = subj_cy = None   # 当前锁定主体的中心(源坐标)
    subj_area = 0              # 当前锁定主体的面积(源坐标)
    focused_on_second = False  # 焦点是否在「第二张脸」上(不对称滞回切换状态)
    while True:
        raw = proc.stdout.read(decode_w * decode_h * 3)
        if len(raw) < decode_w * decode_h * 3:
            break
        if MAXF and fi >= MAXF:
            break
        # 每 STEP 帧检测一次：得到本帧是否检测到主体，以及目标裁剪框中心(tx,ty)
        detected = False
        if fi % STEP == 0:
            frame = np.frombuffer(raw, dtype=np.uint8).reshape(decode_h, decode_w, 3)
            det.setInputSize((decode_w, decode_h))
            # 收集候选主体：列表 (cx, cy, area) 均为源坐标
            cands = []
            try:
                _, faces = det.detect(frame)
            except Exception:
                faces = None
            if faces is not None and len(faces):
                for f in faces:
                    fc_x = (f[0] + f[2] / 2.0) * map_x
                    fc_y = (f[1] + f[3] / 2.0) * map_y
                    cands.append((fc_x, fc_y, f[2] * f[3] * map_x * map_y))
            else:
                # 回退：YOLOv8 检测所有人(person)
                try:
                    from ultralytics import YOLO
                    global _yolo
                    if _yolo is None:
                        _yolo = YOLO(os.path.join(here, 'yolov8n.pt'))
                    res = _yolo(frame, verbose=False)[0]
                    for b in res.boxes:
                        if int(b.cls) != 0:
                            continue
                        x1, y1, x2, y2 = b.xyxy[0].tolist()
                        cands.append(((x1 + x2) / 2.0 * map_x, (y1 + y2) / 2.0 * map_y,
                                      (x2 - x1) * (y2 - y1) * map_x * map_y))
                except Exception as e:
                    if fi == 0:
                        print('[warn] detect failed:', e)
            if cands:
                detected = True
                if not locked:
                    # 首次锁定：取面积最大者，直接跳到其位置
                    subj_cx, subj_cy, subj_area = max(cands, key=lambda c: c[2])
                    tx = int(max(0, min(Wt - OW, subj_cx - OW / 2)))
                    ty = int(max(0, min(Ht - OH, subj_cy - OH / 2)))
                    x0, y0 = tx, ty
                    locked = True
                    focused_on_second = False
                else:
                    chosen = None
                    if focused_on_second:
                        # 焦点在第2张脸：仅当第1张脸 明显更大(>1.3×) 才切回，否则一直追第2张
                        # 按「离上次主体中心最近」识别第2张脸
                        subj2 = min(cands, key=lambda c: (c[0]-subj_cx)**2 + (c[1]-subj_cy)**2)
                        maxc = max(cands, key=lambda c: c[2])
                        if maxc[2] > 1.3 * subj2[2]:
                            chosen = maxc          # 第1张脸明显更大，切回第1张
                            focused_on_second = False
                        else:
                            chosen = subj2         # 第2张脸还在，继续追
                    else:
                        # 焦点在第1张脸：
                        #   a) 出现两张(或多张)脸：第2张脸面积 >= 0.9*第1张脸 -> 切到第2张
                        #   b) 否则按粘性规则跟最近候选
                        subj1 = min(cands, key=lambda c: (c[0]-subj_cx)**2 + (c[1]-subj_cy)**2)
                        if len(cands) >= 2:
                            others = [c for c in cands if c is not subj1]
                            s2 = max(others, key=lambda c: c[2])
                            if s2[2] >= 0.9 * subj1[2]:
                                chosen = s2
                                focused_on_second = True
                        if chosen is None:
                            # 粘性：仅当出现明显更大(>1.3×)的候选时才切换，否则跟最近候选
                            maxc = max(cands, key=lambda c: c[2])
                            chosen = maxc if maxc[2] > 1.3 * subj1[2] else subj1
                    subj_cx, subj_cy, subj_area = chosen
                    tx = int(max(0, min(Wt - OW, subj_cx - OW / 2)))
                    ty = int(max(0, min(Ht - OH, subj_cy - OH / 2)))
                    # 锁定中：循环外每帧 1px 平滑跟随（此处仅设目标）
            else:
                # 人脸+人体都丢失 -> 解除锁定，下次重新检测到再跳
                locked = False
        # 每帧：仅在锁定中才朝目标平移 1px（连续跟踪才平滑；起始/丢失期间停原位）
        if locked:
            if x0 > tx:
                x0 -= 1
            elif x0 < tx:
                x0 += 1
            if y0 > ty:
                y0 -= 1
            elif y0 < ty:
                y0 += 1
        coords.append([x0, y0])
        fi += 1

    proc.stdout.close()
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        pass

    arr = np.array(coords, dtype=np.int32)
    np.save(CMD, arr)                        # 主产物：<out.cmd> (npy)
    with open(CMD + '.txt', 'w') as f:       # 文本备份(调试用)
        f.write('\n'.join(f'{x} {y}' for x, y in coords) + '\n')
    meta = {'Wt': Wt, 'Ht': Ht, 'scale': round(scale_up, 4), 'fps': round(fps, 3),
            'frames': len(coords), 'step': 1, 'need_upscale': h0 < OH,
            'detector': 'yunet+yolo-person-fallback', 'mode': 'sticky-hysteresis-0.9-1.3'}
    with open(META, 'w') as f:
        json.dump(meta, f, indent=2)
    print(f'[done] frames={len(coords)} Wt={Wt} Ht={Ht} 初始x={(Wt-OW)//2} '
          f'detector=yunet+yolo-person-fallback scale={scale_up:.3f}')


if __name__ == '__main__':
    main()
