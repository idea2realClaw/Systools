---
name: NPUASR
description: >
  NPU 语音识别 Skill。用高通 Snapdragon X Elite/X2 Elite 的 NPU（QNN HTP）在本地把音频转成文字，
  默认中文（zipformer-zh RNN-T，INT8，带 VAD 与热词纠正），可选英文（whisper-base.en）。
  离线、低延迟（10 秒音频约 0.3 秒）、不上传任何数据。触发场景：语音转文字、录音识别、
  ASR、音频转写、生成字幕/SRT、把录音变成文字、speech to text、transcribe audio。
agent_created: true
---

# NPU ASR — 本地语音识别（Snapdragon NPU）

## Purpose

在龙竹节点（荣耀 AI PC / Snapdragon X Elite，ARM64 Windows）上，用 NPU 做**离线**语音识别。
与云端 ASR 相比：不出网、无隐私风险、延迟极低（10 秒音频约 **0.28 秒**，纯 HTP 推理）。

核心入口：`scripts/npu_asr.py` —— 一条命令把音频转成文字，屏蔽底层 QAI AppBuilder runner 的 JSON 协议。

## When to Use

- 用户要求把录音/音频转成文字、语音识别、ASR、转写、生成字幕
- 关键词：语音转文字、录音识别、音频转写、生成字幕、SRT、speech to text、transcribe
- 设备要求：**Snapdragon X Elite / X2 Elite + QNN HTP**（本机满足）；x64 机器无 NPU，不可用

## 模型选择

| `--model` | 模型 | 语言 | 特点 | 状态 |
|-----------|------|------|------|------|
| `zh`（默认） | zipformer-zh（RNN-T, INT8） | 普通话（简体） | 快、带 VAD、支持热词纠正专名 | ✅ 已验证可用 |
| `whisper` | whisper-base.en | 英语（English-only） | 多语种底模的英文版 | ⚠️ 见下方限制 |

**whisper 模式限制（如实说明）**：本 Skill 随附的 whisper runner 按 `base.en`（6 层）编译，
而本机当前缓存的权重实际是 `whisper-medium`（24 层），shape 不匹配会报 `INFER_ERROR: cannot reshape`。
要用 whisper 模式，需另外准备与 runner 匹配的 `base.en` QNN 权重（放到权重根的 `whisper-base/` 下）。
**中文场景请直接用默认的 `zh`，完全正常。**

## Prerequisites

### 1. ARM64 Python venv（含 QNN 绑定）

自动探测顺序：
1. 环境变量 `NPUASR_VENV`
2. `C:/Users/zhuxi/AppData/Local/QAIAppBuilder/app/envs/.venv_arm64_313`（本机默认，已就绪）
3. `C:/Users/zhuxi/.workbuddy/binaries/python/envs/npu-arm64`

必需依赖（缺失时脚本会打印安装命令）：
```
soundfile>=0.12  kaldi_native_fbank>=1.18  numpy  qai_appbuilder>=2.34
```
本机已装齐。若换机器缺依赖：
```powershell
& "<venv>\Scripts\python.exe" -m pip install soundfile kaldi_native_fbank
```

### 2. 模型权重（不随 Skill 入库，约 160MB）

自动探测顺序：
1. 环境变量 `NPUASR_WEIGHTS_ROOT`（应指向 `<repoRoot>/models` 的父级逻辑，脚本会处理）
2. `C:/Users/zhuxi/AppData/Local/QAIAppBuilder/app/models/zipformer-zh/`（本机已下载：`encoder.bin` 151MB / `decoder.bin` / `joiner.bin`）
3. 若无权重，底层 runner 会从 QAI Hub 公共地址**自动下载**（需联网，见 `runtime/models/zipformer-zh/weights.json`）

### 3. 随 Skill 自带（自包含，约 2.5MB）

- `runtime/shared/*.py` —— runner 依赖的共享模块（audio_io / qnn_helper / runner_protocol / pure_bpe 等）
- `runtime/models/zipformer-zh/` 与 `whisper-base/` —— runner.py、manifest、tokenizer 词表、assets
- `scripts/npu_asr.py` —— 封装入口

## Usage

用 **ARM64 venv 的 python** 调用（不能直接用工控机默认的 x64 python）：

```powershell
$py = "C:\Users\zhuxi\AppData\Local\QAIAppBuilder\app\envs\.venv_arm64_313\Scripts\python.exe"
$s  = "D:\Github\Systools\Skills\user\NPUASR\scripts\npu_asr.py"

# 中文转文字（默认，输出纯文本）
& $py $s "D:\path\to\recording.mp3"

# 完整 JSON（fullText + 带时间戳的 segments）
& $py $s "recording.mp3" --json

# 生成 SRT 字幕
& $py $s "recording.mp3" --srt "D:\out\subtitle.srt"

# 中文热词纠正（专名/技术词，逗号分隔，最多约 50 个）
& $py $s "recording.mp3" --hotwords "龙竹,骁龙,高通"

# 英文（需匹配的 base.en 权重，见限制）
& $py $s "speech.wav" --model whisper
```

Bash (Git Bash) 下：
```bash
PY="C:/Users/zhuxi/AppData/Local/QAIAppBuilder/app/envs/.venv_arm64_313/Scripts/python.exe"
SKILL="D:/Github/Systools/Skills/user/NPUASR/scripts/npu_asr.py"
"$PY" "$SKILL" "recording.mp3" --json
```

### 参数

| 参数 | 说明 |
|------|------|
| `audio`（位置） | 音频路径，支持 wav/mp3/m4a/flac/webm，≤120 秒 |
| `--model {zh,whisper}` | `zh`=中文（默认），`whisper`=英文 |
| `--json` | 输出完整 JSON（含 `fullText` 与 `segments[]`） |
| `--srt PATH` | 额外生成 SRT 字幕文件 |
| `--hotwords "..."` | 中文热词，逗号分隔（仅 `zh`） |
| `--quiet` | 不打印诊断日志（stderr），只留正文 |

### 输出契约（--json）

```jsonc
{
  "fullText": "第一句。 第二句。",
  "segments": [ { "start": 0.0, "end": 3.4, "text": "第一句。" }, ... ]
}
```
- 中文输出**恒为简体**；段间 `fullText` 用单个空格拼接（写给人读时可替换为无空格）
- **没有** `conf` / `language` / `task` / `speaker` 字段——RNN-T 贪婪解码不提供置信度
- 时间戳为秒（相对音频起点），精度约 ±0.2–0.4 秒

## 实测（2026-12-03）

用本 Skill 识别 `recording_20261203_101315.mp3`（9.97 秒中文）：
- 设备 `htp`（NPU），延迟 **287.98 ms**，内存约 245 MB
- 输出：`去去验证了你第一步先回答我你是按照多少余量去验证把第二步你`
- 三种输出模式（纯文本 / JSON / SRT）均验证通过

## Known Limitations

- **仅普通话**：粤语/方言/重口音效果差；中英夹杂时英文被音译（"React"→"锐艾克特"）。这类场景应换多语种模型。
- **安静环境**：背景音乐、多人同时说话、远场（>2m）会产生幻觉/漏段。
- **≤120 秒**：更长音频需客户端切分。
- **无说话人分离、无词级时间戳、无置信度**（见输出契约）。
- **whisper 模式**：权重与 runner 版本需匹配，当前本机权重不兼容（见模型选择表）。
- **依赖 NPU 环境**：必须在 ARM64 Windows + QNN HTP 上；普通 x64 PC 不可用。

## 文件结构

```
NPUASR/
├── SKILL.md                     # 本文件
├── scripts/
│   └── npu_asr.py               # 封装入口（CLI）
├── runtime/
│   ├── shared/                  # runner 共享依赖（随 Skill 走）
│   └── models/
│       ├── zipformer-zh/        # runner + weights.json + assets（权重外置/自动下载）
│       └── whisper-base/        # runner + tokenizer 词表 + assets
└── references/                  # （可选）扩展资料
```

## 维护说明

- 底层 runner 来自 QAI AppBuilder 的 App Builder Model Pack（高通官方，只读参考）；本 Skill 只做了 CLI 封装与依赖清单整理。
- 权重不入库（体积大、设备相关）；换设备时脚本自动探测或走 QAI Hub 下载。
- 若 QAI AppBuilder 升级导致 runner 协议变化，重新从 `C:/Users/zhuxi/AppData/Local/QAIAppBuilder/app/factory/chat_features/app-builder/` 同步 `runner.py` 与 `shared/*.py`。
