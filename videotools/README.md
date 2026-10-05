# videotools — 视频处理工具集

## face_x_pan — 人脸跟踪裁剪轨迹生成

为横屏视频生成竖屏（720×1000）**人脸/主体跟踪裁剪轨迹**：逐帧用人脸（YuNet）与人体（YOLOv8）检测锁定「主体」，输出每帧裁剪框左上角坐标 `(x0,y0)`，供编码脚本逐帧 crop 生成竖屏 MTV。

### 依赖

- Python 库：`numpy`、`opencv-python`、`ultralytics`
- 本目录模型：`face_yunet.onnx`（YuNet 人脸）、`yolov8n.pt`（YOLOv8 人体）
- 外部程序：ffmpeg（脚本内 `FF` 常量指定路径，可按环境修改）

### 用法

```bash
python face_x_pan.py <input.mp4> <out.cmd> [<out.meta.json>] [<max_frames>]
```

| 参数 | 说明 |
|------|------|
| `input.mp4` | 横屏源视频 |
| `out.cmd` | 输出裁剪坐标（`np.save` 的 `(N,2) int32`，工作坐标 Wt×Ht） |
| `out.meta.json` | （可选）元信息输出，默认 `<out.cmd>.meta.json` |
| `max_frames` | （可选）只处理前 N 帧，便于调试 |

输出物：
- `<out.cmd>`：主产物，npy 坐标数组
- `<out.cmd>.txt`：同内容文本备份（调试用）
- `<out.meta.json>`：`Wt/Ht/scale/fps/frames/mode` 等

### 主体锁定策略

- 每 **10 帧**检测一次；优先 YuNet 人脸，无人脸回退 YOLOv8 所有 person
- **首次锁定**：取面积最大者，直接跳到其位置
- **连续锁定**：每帧朝目标平移 **1px** 平滑跟随（纯平移、绝不跳变）
- **不对称滞回切换**（一张脸 → 两张脸场景）：
  - 焦点在第 1 张脸：出现第 2 张脸且 `面积2 >= 0.9 × 面积1` → 切到第 2 张，平滑移过去
  - 焦点在第 2 张脸：仅当 `面积1 > 1.3 × 面积2` 才切回，否则一直追踪第 2 张
  - 其余情况按粘性规则（跟离上次主体中心最近的候选）继续
- **检测丢失**（人脸+人体都没有）：解除锁定、停在原位，下次重新检测到再直接跳

### 典型下游

生成坐标后可配合 `face_crop_encode.py`（逐帧 crop + 字幕/卡片合成）产出竖屏 MTV：

```bash
python face_x_pan.py src/mv.mp4 crop.cmd.npy
python face_crop_encode.py src/mv.mp4 crop.cmd.npy out_720x1000.mp4
```

### 说明

- 工作坐标 `Wt×Ht`：按输出高度 `max(源高, 1000)` 等比放大源视频所得；源视频 1080p 时即 1920×1080 恒等，源为标清时自动放大（`need_upscale`）。
- 坐标映射到源视频时按 `scale` 缩放；crop 输出统一 720×1000。
