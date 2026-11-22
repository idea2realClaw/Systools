# 人脸跟踪竖屏编辑算法（Face-Track Vertical MTV）

把**横屏 MV / 演唱会视频**自动转成**竖屏（720×1000）**，核心是让画面主体（人脸 / 人体）**恒定居中、无逐帧抖动、无场景间乱切**，再叠加歌词字幕与简介卡片。

> 这是龙火儿（龙火儿）在 MTV 制作中沉淀的「人脸跟踪竖屏裁剪」算法实现，纯 Python + OpenCV + FFmpeg，无云依赖。

---

## 1. 整体流程（两阶段）

```
横屏视频 (W0 x H0)
   │
   ▼  [阶段一：跟踪]  face_track / face_x_track / face_x_pan / scene_track
   │   逐帧用检测器(人脸/人体)定位主体中心
   │   → 计算每帧裁剪框左上角 (x0, y0)
   │   → 输出 crop.cmd.npy  (N,2) int32，坐标空间 = Wt × Ht
   ▼
crop.cmd.npy  (每帧裁剪坐标)
   │
   ▼  [阶段二：合成]  face_crop_encode.py
   │   ffmpeg 解码 → Python 按坐标逐帧 numpy crop 出 720×1000
   │   → 叠加 ASS 歌词 / 滚动简介卡 / 歌名卡 → 编码输出
   ▼
竖屏 MTV (720×1000)
```

**坐标空间约定**：跟踪器先把源高补到 `Ht = max(H0, 1000)`、`Wt = round(W0·Ht/H0)`，所有裁剪坐标都落在 `Wt × Ht` 工作空间。源高 < 1000 时由 `scale_up` 放大，合成时一并处理（见 `meta.json` 的 `need_upscale`）。

---

## 2. 四种跟踪策略（选一个用）

| 脚本 | 检测节奏 | 特点 | 适用 |
|------|----------|------|------|
| `face_track.py` | 逐帧 | YuNet/DNN/Haar 检测最大人脸 + **锁定机制**（锁定后 LOCK_SEC 内不来回切，仅轻度跟随） | 单人主唱、镜头小幅移动 |
| `face_x_track.py` | 每 10 帧 | 每 10 帧更新一次横坐标，帧间保持，消除逐帧抖动 | 轻量、快速预览 |
| `face_x_pan.py` **（推荐）** | 每 10 帧 | **粘性状态机 + 不对称滞回切换**：人脸优先，丢失回退 YOLOv8 人体重心；"一张脸→两张脸"按面积 0.9×/1.3× 滞回切换，跟最近候选 | 多人互动、镜头切换复杂 |
| `scene_track.py` | 场景级固定框 | PySceneDetect(ffmpeg scene 滤镜) 切场景，每场景取代表帧定**一个固定裁剪框**，彻底杜绝抖动 | 多场景 MTV、追求稳如磐石 |

> 检测器链统一为：**YuNet 人脸优先 → YOLOv8 person 回退 → Haar 兜底**。YOLO 仅在人脸丢失时用于定位人体重心，避免"找不到脸就乱跳"。

---

## 3. 快速使用

```bash
# 推荐：粘性状态机 + 人体回退，生成裁剪坐标
python face_x_pan.py input.mp4 crop.cmd.npy crop.cmd.meta.json

# 或场景级固定框（最稳）
python scene_track.py input.mp4 crop.cmd.npy crop.cmd.meta.json

# 用坐标合成竖屏 MTV（歌词/卡片按需改 face_crop_encode.py 里的 FG 滤镜）
python face_crop_encode.py input.mp4 crop.cmd.npy out_vertical.mp4
```

参数（脚本顶部常量，可改）：
- `OW, OH = 720, 1000` 竖屏输出尺寸
- `STEP = 10` 每 N 帧检测一次（face_x_track / face_x_pan）
- `LOCK_SEC = 5.0` 锁定后保持秒数（face_track）
- `ALPHA_LOCK = 0.12` 锁定期内轻度跟随系数（0=冻结）

---

## 4. 诊断与可视化

- `viz_face_crop.py` —— 横屏上叠加蓝框(检测人脸) + 绿框(当前裁剪框) + 压暗框外，直观看裁掉哪部分。
- `viz_yolo.py` —— 同上，额外画白框(YuNet) / 蓝框(YOLO 人体) / 顶栏状态(face / person / hold)，排查跟踪切换逻辑。
- `verify_face_track.py` —— 校验成品尺寸、时长、逐帧人脸是否仍在裁剪框中心。

```bash
python viz_yolo.py viz_yolo.mp4
python verify_face_track.py
```

---

## 5. 依赖

```bash
pip install opencv-python numpy
# YOLOv8 人体回退（可选，不装则自动用 YuNet/ Haar 兜底）
pip install ultralytics
# FFmpeg 需在 PATH（或设环境变量 FFMPEG 指向可执行文件，FFPROBE 同理）
```

模型文件（`models/` 目录，已随包附带）：
- `face_yunet.onnx` —— OpenCV YuNet 人脸检测（主力检测器）
- `opencv_face_detector.pbtxt` —— OpenCV DNN SSD 人脸配置（备选）
- `yolov8n.pt` —— Ultralytics YOLOv8n 人体检测（人脸丢失时回退；也可首次运行时自动下载）

> 跨机器使用：脚本读取 `FFMPEG` / `FFPROBE` 环境变量，未设置则回退 PATH 中的 `ffmpeg` / `ffprobe`，无需修改代码。

---

## 6. 文件清单

```
face-track-vertical-mtv/
├── README.md
├── requirements.txt
├── face_track.py          # 逐帧锁定跟踪
├── face_x_track.py        # 每10帧横坐标跟踪
├── face_x_pan.py          # 粘性状态机+人体回退（推荐）
├── scene_track.py         # 场景级固定框
├── face_crop_encode.py    # 竖屏 MTV 合成（接 crop.cmd.npy）
├── verify_face_track.py   # 成品校验
├── viz_face_crop.py       # 可视化诊断（人脸）
├── viz_yolo.py            # 可视化诊断（人脸+人体）
└── models/
    ├── face_yunet.onnx
    ├── opencv_face_detector.pbtxt
    └── yolov8n.pt
```
