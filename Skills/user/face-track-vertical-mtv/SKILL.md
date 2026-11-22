---
name: face-track-vertical-mtv
description: >
  把横屏 MV / 演唱会 / 脱口秀 / 访谈视频自动剪成竖屏（默认 720x1000），
  用 YuNet 人脸检测 + 粘性状态机不对称滞回跟随生成逐帧裁剪轨迹，
  再经零相位平滑 + 速度/加速度限幅防抖，最后逐帧 numpy 裁剪编码成片并保留原音轨。
  内置参数网格调参、指标报告、红色轨迹对比图、交付验收。
  v1.1.0 起自带 60fps 防抖预设、原分辨率直裁编码器、彩色手写体竖屏字幕与片头双卡，
  可直接产出带歌词字幕的竖屏 MTV。
  触发词：竖屏剪辑、横屏转竖屏、人脸跟踪裁剪、人脸跟踪竖屏、人脸防抖、
  裁剪轨迹防抖、跟踪人脸居中、竖屏MTV、face track vertical、把视频剪成竖屏、
  720x1000 竖屏。
---

# 人脸跟踪防抖竖屏编辑（Face-Track Vertical MTV）

## 什么时候用

- 横屏素材要发竖屏平台，且**主角会左右走位**，不能简单居中裁一刀。
- 跟踪剪出来的画面**左右来回蹭 / 抖 / 突然跳**，需要把裁剪轨迹单独拎出来做防抖。
- 需要可复核的量化验收（方向反转、高频抖动、单帧最大位移、滞后）。

不适用：纯静态机位（直接 ffmpeg crop 更快）、多镜头快速切换的剪辑（`--no-cuts` 或改用场景级固定框）。

字幕 / 片头卡：v1.1.0 起自带 `build_ass_vertical.py` 与 `make_cards_vertical.py`，可直接烧出彩色手写体歌词字幕与竖屏双卡；更复杂的 MTV 编排仍可交给 `mtv-maker`（实战笔记见其 `references/vertical_mtv_notes.md`）。

## 三段管线（防抖是独立中间层）

```
横屏视频
  │ ① track.py   YuNet 双阈值检测 + 粘性状态机 0.9x/1.3x 滞回 + 每帧限幅
  ▼
crop.raw.npy  (N,2) int32  ← 逐帧裁剪框左上角，坐标空间 Wt x Ht
  │ ② smooth.py  场景切点保护 → 零相位平滑 → 微动抑制 → 速度/加速度限幅 → clamp
  ▼
crop.smooth.npy + smooth_report.json  ← 只改这一层就能反复调防抖，不必重跑跟踪
  │ ③ encode.py  ffmpeg pipe 解码 → numpy 逐帧 crop → ffmpeg pipe 编码（保留原音轨）
  ▼
720x1000 竖屏 mp4
  │ ④ plot_trajectory.py（可选）红色曲线对比图   ⑤ verify.py 验收
```

坐标空间：`Ht = max(H0, OH)`，`Wt = round(W0 * Ht / H0)`；所有坐标都是 **Wt x Ht 工作空间**里的裁剪框左上角，`meta.json` 记录 Wt/Ht/fps/OW/OH。源高不足 OH 时 `need_upscale=true`，合成端统一放大处理。

## 快速使用

```bash
PY=/usr/local/bin/python3          # 本机已装 numpy/cv2/scipy/matplotlib 的解释器
SK=~/.workbuddy/skills/face-track-vertical-mtv

# 环境自检（缺依赖会给 pip 命令）
$PY $SK/scripts/check_env.py

# 一键：跟踪 → 防抖(Q5) → 编码 → 验收
$PY $SK/scripts/pipeline.py "/path/横屏素材.mp4" -o "/path/竖屏成片.mp4"

# 想对比全部预设、自动采用最优，并画红色轨迹对比图
$PY $SK/scripts/pipeline.py "/path/横屏素材.mp4" -o "/path/竖屏成片.mp4" \
    --grid --plot --t0 400 --t1 440
```

分步（**调防抖只需重跑 ②③**）：

```bash
W=/path/素材_face_track_work
$PY $SK/scripts/track.py  素材.mp4 -o $W/crop.raw.npy --max-step 8
$PY $SK/scripts/smooth.py $W/crop.raw.npy -o $W/crop.smooth.npy \
    --src 素材.mp4 --preset Q5
$PY $SK/scripts/encode.py 素材.mp4 $W/crop.smooth.npy 成片.mp4
$PY $SK/scripts/plot_trajectory.py $W/crop.raw.npy $W/crop.smooth.npy \
    --t0 400 --t1 440
$PY $SK/scripts/verify.py --raw $W/crop.raw.npy --smooth $W/crop.smooth.npy \
    --video 成片.mp4 --strict
```

### 60fps / 1080p / 带字幕的完整路径（v1.1.0）

```bash
W=/path/素材_face_track_work
$PY $SK/scripts/track.py 素材.mp4 -o $W/crop.raw.npy --step 10 --max-step 4
$PY $SK/scripts/smooth.py $W/crop.raw.npy -o $W/crop.smooth.npy --src 素材.mp4 --preset F60
$PY $SK/scripts/encode_native.py 素材.mp4 $W/crop.smooth.npy $W/竖屏无字幕.mp4
$PY $SK/scripts/build_ass_vertical.py --srt 歌词.srt --out $W/lyrics.ass
$PY $SK/scripts/make_cards_vertical.py --outdir $W
# 最后用带 libass 的 ffmpeg：ass 滤镜 + 两个 PNG overlay + 原音轨（见 README 实测记录）
```

**60fps 素材三条硬规矩**：`--max-step` 减半（4）、防抖用 `F60`（自动 `--half-cut 24`）、
编码用 `encode_native.py`（别让 1080p 被降到 0.5x 再放大）。详见下方「60fps 与画质」。

试跑用 `--max-frames 300`（只处理前 10 秒）先确认跟踪没跑偏，再跑全片。

## 参数

### ① 跟踪 `track.py`

| 参数 | 默认 | 说明 |
|---|---|---|
| `--step` | 10 | 每 N 帧检测一次设目标 |
| `--max-step` | 8 | 每帧朝目标最大平移像素。**原版 1 跟不住快速横移**（420s 人物偏右），6~10 稳 |
| `--main-thr` / `--low-thr` | 0.7 / 0.35 | YuNet 主检测 / 低阈值兜底 |
| `--width` / `--height` | 720 / 1000 | 竖屏输出尺寸 |
| `--max-frames` | 0 | 只处理前 N 帧，调试用 |

### ② 防抖 `smooth.py`（核心）

| 参数 | Q5 默认 | 说明 |
|---|---|---|
| `--preset` | Q5 | Q1 基准 / Q2 更稳 / Q3 更跟手 / Q4 SG对照 / Q5 强平滑（30fps 推荐） / **F60 60fps 强平滑** |
| `--mode` | gauss | `gauss` 对称高斯（零相位）；`sg` Savitzky-Golay(mode=interp) |
| `--sigma` | 21 | 高斯核标准差（帧），越大越稳但滞后越大 |
| `--V` | 8 | 最大速度 px/帧 |
| `--A` | 0.8 | 最大加速度 px/帧²，给出 S 曲线起步/刹车 |
| `--T` | 10 | 跟随时间常数，`v_target = clip(dist/T, ±V)` |
| `--v-dead` | 0.2 | 速度死区，目标微动时不输出 1px 来回蹭 |
| `--D` | 0 | 位置量化死区，**保持 0**（见已知坑） |
| `--src` | 空 | 给源视频则检测场景切点，切点附近冻结目标（30fps ±12 帧 / F60 自动 ±24 帧） |
| `--no-cuts` | 关 | 禁用切点保护 |
| `--grid` | 关 | 跑全部预设（Q1~Q5 + F60）出指标表 + `smooth_report.json` + 自动推荐；60fps 素材建议加 `--half-cut 24` |
| `--sg-win` / `--sg-poly` | 31 / 2 | 仅 SG 模式 |

### ③ 编码 `encode.py` / `encode_native.py`

`--crf 20`、`--preset medium`、`--audio`（外部音轨）、`--width/--height`。

`encode.py` 为提速把画面先降到 0.5x 再放大 2x 输出；**源高 >= 1000 时改用
`encode_native.py`**（原分辨率直裁、零重采样，参数与 `encode.py` 一致）。
两者都保留源音轨并做 ffprobe 体检。

## 防抖算法（五段，勿随意删段）

1. **场景切点保护**：`ffmpeg select=gt(scene\,0.35)` 找切点，±12 帧用余弦窗把目标冻结到切点前的值，防跨镜瞬移。
2. **零相位平滑**：对称高斯核 / SG(`mode=interp`)。离线场景可用未来帧，对称核无相位延迟，避免整体滞后。
3. **微动抑制**：默认靠**速度死区**（在段 4 内），目标曲线保持连续；`D>0` 才启用位置滞回量化。
4. **运动学限幅跟随**：`v_target = clip(dist/T, ±V)`；`|v_target| < v_dead` 归零；`dv` 限幅 `±A`；累计得到 S 曲线，无过冲、无阶梯。
5. **边界 clamp**：首帧也 clamp（否则 SG 边界外推会让首帧跳 -15px），全程限制在 `[0, Wt-OW]`。

输出 `(N,2)`（x、y 两列分别平滑），`meta.json` 追加 `smooth_cfg`，便于复核与复现。

**指标口径**：`flips` 方向反转次数（必须为 0）、`hf_rms` 相对 31 帧滑动均值的高频抖动、`d2_p95` 加速度 P95、`lag_*` 相对零相位目标的滞后、`travel` 累计行程。`score = hf_rms/3 + d2_p95/2 + flips/20 + lag_max/60 + ...`，越小越好。

## 预设实测（《苏小元》448.67s / 13460 帧 / 30fps）

| 预设 | flips | hf_rms | d2_p95 | max_step | lag_mean | travel |
|---|---|---|---|---|---|---|
| 原始（增强跟随） | 8 | 7.75 | 8.0 | 8 | — | 22492 |
| Q1 基准 | 0 | 3.413 | 1 | 8 | 10.47 | 15435 |
| Q2 更稳 | 0 | 2.199 | 1 | 7 | 10.28 | 11967 |
| Q3 更跟手 | 3 | 4.336 | 1 | 8 | 9.26 | 17743 |
| Q4 SG对照 | 3 | 4.575 | 1 | 8 | 12.20 | 18061 |
| **Q5 强平滑（推荐）** | **0** | **1.566** | **1** | **6** | **7.08** | **10233** |

Q5：高频抖动 −80%、行程 −54%、方向反转 0、单帧最大 6px，全片 420s 处人物仍居中；代价是滞后均值 7px / P95 20px，肉眼不可察。

### 60fps 与画质（2026-11-08 实测，1080p60 MV / 11847 帧 / 28 个切点）

**Q5 的参数是帧单位、按 30fps 标定的**。60fps 直接套会让 σ=21 帧只等于 0.35s、
V=8px/帧变成 480px/s，平滑不足且跟随过冲。对比 5 组后新增 `F60`：

| 参数组 | flips | hf_rms | d2_p95 | max_step | lag_mean | travel | score |
|---|---|---|---|---|---|---|---|
| 原始（人脸跟随） | 41 | 6.424 | 3.8 | 4 | 0 | 26496 | — |
| Q5（30fps 参数） | 0 | 2.444 | 1.0 | 7 | 15.04 | 17465 | 2.986 |
| **F60（推荐）** | **0** | **1.202** | **1.0** | **4** | **14.61** | **11325** | **1.986** |

`F60 = σ=50 / V=6 / A=0.4 / T=15 / v_dead=0.15 / D=0`，配 `--half-cut 24`（自动）。
高频抖动 −81%、行程 −57%，滞后反而更小。

**帧率换算规则**：σ 与 T 按帧率线性放大、V 与 A 按帧率缩小（A 按平方反比），
`v_dead` 按帧率缩小、切点半窗按帧率放大。

### 竖屏歌词字幕与片头双卡（v1.1.0）

- `build_ass_vertical.py --srt 歌词.srt --out lyrics.ass`：
  默认 720×1000 / `Bradley Hand Bold` 44px / 橘色 `#FF8C00`（`&H00008CFF`）/ 黑描边 2.5 +
  `&H80808080` 半透明灰挡板 / `BorderStyle=4` / 底部 `MarginV=60` / 安全宽 614px。
  逐行 PIL 测宽 → 超宽缩字号 → 按英文词折行，最多 2 行。`--color` 可换任意颜色
  （ASS 是 `&HAABBGGRR`，BGR 序），`--font-name/--font-path` 可换字体。
- `make_cards_vertical.py --outdir <dir>`：生成 `intro_v.png`（648×224 中文简介滚动卡）
  与 `title_v.png`（633×228 手写体歌名卡）。滚动表达式
  `y='H-h-10-H*t/4.4':enable='between(t,0,4.4)'`，歌名卡固定 `y=600`。
  只画局部圆角半透明暗底，**不加 fade、不压暗全画面**；英文专名用 `\u00a0` 防拆词。
- 时间轴真源：歌曲 MV 优先 `stable-ts` 逐句强制对齐（Whisper 单跑会漏段），
  先产出 SRT 再交给本脚本。
- 烧录要用**带 libass 的 ffmpeg**（homebrew 精简版没有 `ass/subtitles` 滤镜），
  `ass=lyrics.ass:fontsdir=/System/Library/Fonts/Supplemental`。先做 14s 小样目视再跑全片。

## 验收标准（`verify.py`）

- 轨迹帧数一致、裁剪框不越界
- **方向反转为 0**、单帧最大位移 ≤ 8px、高频抖动下降 ≥ 30%
- 成品尺寸 = 目标竖屏尺寸、**有音轨**、时长与轨迹推算差 < 1.5s

`--strict` 时任一 FAIL 返回非零码。轨迹图（`plot_trajectory.py`）固定把**防抖后用红色粗线画在最上层**，灰细线为防抖前，另附偏差带；同时输出 PNG 与 SVG，避免"两条线贴在一起看不见"。

## 已知坑（必读，都是实战踩过的）

1. **禁止**用 ffmpeg `crop=x='if(...)'` 表达式实现逐帧裁剪：表达式里的逗号被滤镜解析器当分隔符，直接报 `No such filter: '0.000)'`。必须用 ffmpeg pipe 解码 → numpy 逐帧 crop → pipe 编码。
2. **OpenCV 5.0 移除了 `cv2.CascadeClassifier`**，原包 Haar 兜底会崩；标准链改为 YuNet 低阈值（0.35）重检兜底。
3. 龙族 FTP 原版 `face-track-vertical-mtv.zip` 有 `FF` 字符串损坏、模型相对路径、npy/meta 命名不一致等问题，已在本 skill 标准链修复；原版放在 `reference/` 仅供查阅，**不要直接拿来跑**。
4. `STEP_MOVE=1`（原版）在快速横移段会跟丢，420s 人物偏右；用 `--max-step 8`。
5. **位置死区 `D>0` 会制造 33~53 次方向反转**，画面来回蹭；改用速度死区 `v_dead`，目标保持连续。
6. SG 边界外推导致首帧 −15px 跳变：`mode="interp"` + 首帧 clamp。
7. **无声 mp4 事故**：中间环节丢音轨时 ffmpeg 不报错、时长尺寸全正常。编码后必须 ffprobe 体检（本 skill 已内建，`verify.py` 再查一次）。
8. 场景检测里 `select=gt(scene\,0.35)` 的逗号必须转义，否则滤镜解析失败。
9. 测试产物写 `/tmp`，不要落进业务项目目录；也不要删正在运行的服务的 `data/`、`uploads/`。
10. v1.1.0 起字幕/卡片脚本已内置，但**不含歌词时间轴生成**：先用 stable-ts / LRC 对齐出 SRT 再交 `build_ass_vertical.py`；沿用 `mtv-maker` 的灰挡板、`Alignment=2` 等规范。
11. ffmpeg pipe 写入结束后**不要提前 `close()` stdin 再 `communicate()`**：`communicate()` 会自己 flush，提前关会抛 `ValueError: flush of closed file`，成片其实已经写出但脚本非零退出，整条管线被判失败。
12. `--max-frames` 试跑时 `-frames:v` 必须插在输入文件之后、输出选项之前，放在 `-i` 之前会被当输入选项而失效。
13. **默认编码器的 0.5x 降采样**：`encode.py` 为速度把画面缩到一半再放大 2x，1080p 源裁 720x1000 会明显糊。源高 >= 1000 一律用 `encode_native.py`。
14. **60fps 别套 Q5**：见「60fps 与画质」；`--max-step` 也要减半。另外 homebrew 精简版 ffmpeg 没有 libass，烧字幕须用静态全功能版（如 imageio-ffmpeg 提供的 9.0）。

## 目录结构

```
face-track-vertical-mtv/
├── SKILL.md                    本文件（操作手册）
├── README.md                   算法出处、修复清单、版本记录
├── requirements.txt
├── scripts/
│   ├── pipeline.py             一键：跟踪 → 防抖 → 编码 → 图 → 验收
│   ├── track.py                ① 人脸跟踪（粘性状态机 + 滞回 + YuNet 双阈值）
│   ├── smooth.py               ② 防抖（五段管线 + 预设网格 + 指标报告）
│   ├── encode.py               ③ 逐帧裁剪编码（保音轨 + ffprobe 体检）
│   ├── encode_native.py        ③' 原分辨率直裁高清编码（1080p 源首选）
│   ├── build_ass_vertical.py   彩色手写体竖屏歌词字幕 ASS
│   ├── make_cards_vertical.py  竖屏片头双卡 PNG
│   ├── plot_trajectory.py      诊断：红色轨迹对比图 PNG + SVG
│   ├── verify.py               交付验收
│   └── check_env.py            环境自检
├── models/
│   ├── face_yunet.onnx         主力检测器
│   └── opencv_face_detector.pbtxt
└── reference/
    └── face-track-vertical-mtv/   龙族 FTP 原版源码（只读参考，含 yolov8n.pt）
```

`FFMPEG` / `FFPROBE` 环境变量可覆盖可执行文件路径，未设置则取 PATH。

## 出处与版本

- 算法来源：龙族 FTP 服务器 `/mtv/face-track-vertical-mtv.zip`（匿名 `ftp://100.86.236.50/`，需 Tailscale 连上）；与「龙族共享信息库」`/hub/` 是两个不同通道。共享库里的 `mtv-maker.zip` 只有静态 Haar / fit+pad，无人脸跟踪。
- 防抖层：2026-11-08 在《苏小元》竖屏任务中新增，方案「只做裁剪轨迹 + 方案 A（零相位滤波 + 速度/加速度限幅）」，经 Q1~Q5 网格选定 Q5。
- 版本：**1.1.0（2026-11-08）**。新增 F60 60fps 防抖预设与帧率换算规则、`encode_native.py`
  原分辨率直裁、彩色手写体竖屏字幕与竖屏片头双卡；1080p60 MV 实测通过。
- 1.0.0（2026-11-08）：首版，整合 FTP 人脸跟踪算法 + 零相位/运动学防抖层 + 参数网格 +
  指标报告 + 红色轨迹对比图 + 交付验收；原版源码作只读参考。
- 与 `mtv-maker` 分工：本 skill 管「画面怎么裁得稳、怎么裁得清」，`mtv-maker` 管「MTV 怎么编排、
  歌词怎么对齐」；两者通过「无字幕竖屏中间版 + SRT」衔接。
