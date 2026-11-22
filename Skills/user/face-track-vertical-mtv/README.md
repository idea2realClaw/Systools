# 人脸跟踪防抖竖屏编辑 Skill · 说明

操作手册见 [SKILL.md](SKILL.md)。本文件记录算法出处、相对龙族原版的修复清单、防抖层设计与版本历史。

## 1. 来源

| 通道 | 位置 | 内容 |
|---|---|---|
| 龙族 FTP | `ftp://100.86.236.50/` → `/mtv/face-track-vertical-mtv.zip` | 人脸跟踪竖屏裁剪算法（4 种跟踪策略 + 逐帧裁剪编码 + 可视化），无 SKILL.md |
| 龙族共享信息库 | `https://weworkwos.tailf2b74d.ts.net/hub/` → `skills/mtv-maker.zip` | MTV 自动生成；只有静态 Haar / fit+pad / zoompan，**无人脸跟踪** |

两者是不同通道：FTP 走匿名 21 端口且依赖 Tailscale；共享库走 HTTP Basic Auth，入口必须带 `/hub/`。FTP 地址不写在共享库的 `resources/URLS.md` 里。

原版源码原样保留在 `reference/face-track-vertical-mtv/`，仅供查阅。

## 2. 相对原版的修复

| 问题 | 原版表现 | 本 skill |
|---|---|---|
| `FF` 命令字符串损坏 | ffmpeg 调用失败 | 统一 `FF = os.environ.get("FFMPEG") or "ffmpeg"` |
| 模型相对路径 | 换目录后找不到 `models/` | 用 `Path(__file__).parent.parent / "models"` |
| npy 与 meta 命名不一致 | 编码端读不到 Wt/Ht | 统一 `xxx.npy` ↔ `xxx.meta.json` |
| `cv2.CascadeClassifier` | OpenCV 5.0 已移除，直接崩 | YuNet 主 0.7 / 低 0.35 双阈值重检兜底 |
| 字幕/卡片滤镜引用缺失素材 | 编码报找不到 `lyrics_v.ass` 等 | 标准链纯裁剪 + 原音轨，字幕交给 `mtv-maker` |
| `STEP_MOVE=1` | 快速横移跟丢（420s 偏右） | `--max-step` 默认 8，可 6~10 调 |
| 每帧 `crop=x='if(...)'` | 逗号被当滤镜分隔符 | ffmpeg pipe → numpy 逐帧 crop → pipe |
| 音轨丢失无告警 | 交付无声 mp4 | 编码后 ffprobe 体检 + `verify.py` 复核 |
| pipe stdin 提前关闭 | `communicate()` 抛 `flush of closed file`，成片已生成但脚本非零退出 | 由 `communicate()` 自行 flush+close |
| `-frames:v` 位置 | 放在 `-i` 前不生效，试跑仍解码全片 | 插在输入之后、输出选项之前 |

## 3. 新增：防抖层（`smooth.py`）

原版靠「每 10 帧检测一次 + 每帧 1px 限幅」抑制抖动，属于**在跟踪器内部硬压**，代价是跟不上走位。本 skill 把防抖拆成**独立轨迹后处理层**：跟踪器只管跟准，防抖只管把轨迹修顺，两层可调、可复核。

五段管线（详见 SKILL.md）：场景切点保护 → 零相位平滑 → 微动抑制 → 速度/加速度限幅跟随 → 边界 clamp。

两个关键结论（勿回退）：

- **位置死区 `D>0` 会产生阶梯，制造 33~53 次方向反转**；改用速度死区 `v_dead`，让目标曲线连续。
- **SG 边界外推会让首帧跳 −15px**；必须 `mode="interp"` 且首帧 clamp。

`--grid` 会跑 Q1~Q5 五组参数，输出 `smooth_report.json`（含各组的 flips / hf_rms / d2_p95 / lag / travel 与综合排序），再自动采用最优组编码。全流程不重跑跟踪即可调参。

## 4. 实测记录

素材：`/Users/zhuxiaodong/Movies/CapCut/苏小元.mp4`，1316x720 / 30fps / 448.67s / 13460 帧，输出 720x1000。

| 版本 | 关键指标 |
|---|---|
| 原版标准跟踪（每帧 1px） | 420s 人物偏右，快速横移跟丢 |
| 增强跟随（`--max-step 8`） | flips=8，hf_rms=7.75，max_step=8，travel=22492 |
| **+ Q5 防抖（推荐）** | flips=0，hf_rms=1.566（−80%），d2_p95=1，max_step=6，lag_mean=7.08px，travel=10233（−54%） |

成片：

- `/Users/zhuxiaodong/Movies/CapCut/苏小元_竖屏720x1000_人脸跟踪.mp4`
- `/Users/zhuxiaodong/Movies/CapCut/苏小元_竖屏720x1000_人脸跟踪_增强跟随.mp4`
- `/Users/zhuxiaodong/Movies/CapCut/苏小元_竖屏720x1000_人脸跟踪_防抖.mp4`（Q5 推荐）
- 轨迹对比图：`/Users/zhuxiaodong/Movies/CapCut/裁剪框横向轨迹_400-440s_红色对比.png` / `.svg`

### 60fps 实测（《How To Write A Song Without You》MV，1080p60 / 197.45s / 11847 帧）

`track.py --step 10 --max-step 4` 命中率 91.7%、scene 检测 28 个切点；
`smooth.py --preset F60 --half-cut 24` 得到 flips=0、hf_rms=1.202（原 6.424）、
max_step=4、travel=11325（−57%），score 1.986 优于 Q5 的 2.986。
`encode_native.py` 原分辨率直裁 2 分 6 秒编完全片，无重采样损失。
竖屏成片 720×1000 / 60fps / H264+AAC / 45MB，再烧橘色手写体字幕与竖屏双卡后
过 `mtv-maker` 的 `verify_delivery.py` 全项验收（corr=0.99463）。

结论：**Q1~Q5 是 30fps 标定，60fps 必须换 F60 并把 `--max-step` 减半**。详见 SKILL.md「60fps 与画质」。

## 5. 复现

```bash
PY=/usr/local/bin/python3
SK=~/.workbuddy/skills/face-track-vertical-mtv
$PY $SK/scripts/pipeline.py "/Users/zhuxiaodong/Movies/CapCut/苏小元.mp4" \
    -o "/Users/zhuxiaodong/Movies/CapCut/苏小元_竖屏720x1000_人脸跟踪_防抖.mp4" \
    --grid --plot --t0 400 --t1 440
```

## 6. 版本

| 版本 | 日期 | 内容 |
|---|---|---|
| **1.1.0** | **2026-11-08** | 新增 `F60` 60fps 防抖预设与帧率换算规则、`encode_native.py` 原分辨率直裁、`build_ass_vertical.py` 彩色手写体竖屏字幕、`make_cards_vertical.py` 竖屏片头双卡；1080p60 MV 实测 + `mtv-maker` 全项验收通过。 |
| 1.0.0 | 2026-11-08 | 首版。整合 FTP 人脸跟踪算法 + 新增零相位/运动学防抖层 + 参数网格 + 指标报告 + 红色轨迹对比图 + 交付验收；原版源码作只读参考；未改动本机 `mtv-maker`。 |
