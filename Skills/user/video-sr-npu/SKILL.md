---
name: video-sr-npu
description: >
  NPU 视频超分辨率处理 Skill。使用 Real-ESRGAN x4plus 在 Qualcomm Snapdragon
  X Elite HTP (NPU) 上做隔帧推理，并用 Farneback 稠密光流运动补偿插值生成
  中间帧，最终缩放到 720p 并合并原始音轨。触发器：视频超分、视频放大、
  提高视频清晰度、video super-resolution、upscale video。
agent_created: true
---

# Video Super-Resolution (NPU + Motion Compensation)

## Purpose

对低分辨率视频做 4x AI 超分，输出 720p 带音频的 MP4。核心策略：

- **偶数帧**（0, 2, 4, ...）：QNN HTP NPU 推理 Real-ESRGAN x4plus
- **奇数帧**（1, 3, 5, ...）：Farneback 双向稠密光流 + backward warp 运动补偿插值
- **后处理**：Lanczos 缩放至 960×720（4:3 720p）+ ffmpeg 合并原始 AAC 音轨

## When to Use

- 用户要求对视频做超分/放大/提高清晰度
- 关键词：视频超分、视频放大、提高清晰度、video super resolution、upscale video、视频画质增强
- 设备要求：Qualcomm Snapdragon X Elite (ARM64 + HTP NPU)
- 5~8 分钟处理 25 秒 480p 视频；更长视频按比例估算

## Prerequisites

### 1. NPU ARM64 Python 虚拟环境

```powershell
C:\Users\zhuxi\.workbuddy\binaries\python\envs\npu-arm64\Scripts\python.exe
```

已安装依赖：`qai_appbuilder`, `torch`, `torchvision`, `numpy`, `opencv-contrib-python-headless`, `pillow`, `pyyaml`, `qai-hub`, `tqdm`

### 2. ffmpeg（用于缩放+混音）

ffmpeg 8.1.1 full_build 已安装，绝对路径在脚本中硬编码。若路径变化需修改脚本中的 `ffmpeg_bin` 变量。

### 3. Real-ESRGAN x4plus 模型

首次运行自动从 QAI Hub 下载到 `models/real_esrgan_x4plus.bin`（约 70MB）。若下载失败，手动检查 `qai-hub configure` 的 API token。

## Usage

### 基本调用

```bash
C:\Users\zhuxi\.workbuddy\binaries\python\envs\npu-arm64\Scripts\python.exe \
  C:\Users\zhuxi\.workbuddy\skills\video-sr-npu\scripts\video_sr_realesrgan_npu.py \
  INPUT_VIDEO [OUTPUT_VIDEO]
```

### 参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `input_video` | 输入视频路径（必填） | - |
| `output_video` | 输出视频路径（可选） | input_realesrgan_mc_720p.mp4 |

### 示例

```bash
C:\Users\zhuxi\.workbuddy\binaries\python\envs\npu-arm64\Scripts\python.exe \
  C:\Users\zhuxi\.workbuddy\skills\video-sr-npu\scripts\video_sr_realesrgan_npu.py \
  "C:/Users/zhuxi/Videos/myvideo.mp4" \
  "D:/output/myvideo_720p_sr.mp4"
```

## Process Workflow

脚本按以下阶段执行：

1. **模型加载** — 检查 `models/real_esrgan_x4plus.bin` 缓存，无则从 QAI Hub 下载，初始化 QNN HTP 推理引擎
2. **逐帧处理** — 遍历所有帧：
   - 帧 0：NPU 推理 → 写入
   - 帧 1（奇数）：对帧 0 和帧 2 的**原始分辨率**版本做 Farneback 光流（pyr_scale=0.5, levels=3, winsize=15），上采样光流到 4x 分辨率，backward warp 两帧 SR 结果到中间位置，50/50 融合 → 写入
   - 帧 2（偶数）：NPU 推理 → 写入
   - 重复...
3. **后处理** — ffmpeg 将 4x 临时视频 Lanczos 缩放至 960×720，同时从原始视频提取 AAC 音轨合并，输出最终 MP4，删除临时文件

## Performance (参考值)

基于 lele02.mp4（480×360, 24fps, 618帧, 25.75s）：

| 指标 | 值 |
|------|-----|
| NPU 推理次数 | ~总帧数/2 |
| NPU 单帧耗时 | ~1.3s |
| MC 单帧耗时 | ~180ms |
| 总耗时 | ~7.5 分钟（25秒视频） |
| 输出分辨率 | 960×720 (4:3 720p) |
| 输出编码 | H.264 CRF18 + AAC (copy) |

## Output

- 最终输出：960×720 H.264 MP4，含原始 AAC 音轨
- 临时 4x 文件在合并后自动删除
- 模型缓存于脚本同级 `models/` 目录，后续运行无需重复下载

## Limitations

- 仅支持 Qualcomm HTP NPU（Snapdragon X Elite）
- 输入格式需 OpenCV 可解码（MP4/MOV/AVI 等常见格式均支持）
- 无音频的视频仍可处理，但 ffmpeg 合并阶段会失败（不影响 4x 输出）
- 光流在大幅度运动/场景切换时可能产生伪影（Farneback 算法的固有局限）
