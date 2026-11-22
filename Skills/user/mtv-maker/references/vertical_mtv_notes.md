# 竖屏 MTV 实战笔记（2026-11-08）

素材：YouTube《Nick Jonas – How To Write A Song Without You (Official Video)》，
1920×1080 / 60fps / AV1+Opus / 197.47s / 11847 帧。
两条成片：横屏 1920×1080 白色手写体字幕版、竖屏 720×1000 人脸跟随防抖 + 橘色手写体字幕版。

本笔记记录从下载到验收的完整链路与踩过的坑，配合 `face-track-vertical-mtv` skill 使用。

---

## 1. 下载

```bash
/usr/local/bin/python3 -m yt_dlp --no-playlist \
  -f "bv*[height<=1080]+ba/b[height<=1080]" --merge-output-format mp4 --no-part \
  -o "/path/工作目录/<name>.%(ext)s" "<youtube-url>"
```

**坑**：merger 最后一步 rename 可能被沙箱 `file-unlink` 策略拒绝（rc=1），但
`<name>.temp.mp4` 已是完整合并文件。先 ffprobe 验证流信息（1080p60 / 有音轨 / 时长），
确认后直接用 `.temp.mp4`，不要重下。

## 2. 歌词时间轴：优先强制对齐，别单跑 Whisper

该 MV 无官方字幕、无自动字幕轨，且开头有电影对白「This song changed my life.」。

- Whisper `small` 全曲识别**漏掉开头 Verse 1 七句**（只识别出对白和 30s 之后的副歌）。
- 正解：`stable_whisper`（stable-ts）`load_model('small', device='cpu').align(原混音, 官方歌词,
  language='en', original_split=True)`，一次补齐 **38 句 9.54~190.16s**，与已识别段逐个吻合。
- 交叉验证：0~40s 局部 Whisper `medium` + `demucs -n htdemucs --two-stems=vocals` 人声能量包络。
  人声轨 6.39s 起有持续能量，判定是漏识别而非静音。
- 按真实演唱校词：Genius 版 `so damn loud` 实际唱的是 `so loud`（视频是 Nick Jonas / 电影版）。

结论：**歌曲 MV 一律用 stable-ts 对原混音做逐句强制对齐**；Whisper 单跑会漏段、会幻觉。

## 3. 手写体 / 彩色字幕

`scripts/fit_subtitles.py` 把 ASS `Fontname` 写死 `Songti SC`，手写体与彩色都用不了。
本次不改原脚本，新增 `scripts/build_ass_handwriting.py`（规则全部沿用，参数全开放）。

| 规范 | 横屏默认 | 竖屏 720×1000 |
|---|---|---|
| 字体 | `Bradley Hand Bold` | 同 |
| 字号 | 72px（`max(24, H/15)`） | **44px**（手工标定：副歌句一行、最长句两行） |
| 安全宽 | `(W-80)*0.96 = 1766px` | `(720-80)*0.96 = 614px` |
| 主色 | 白 `&H00FFFFFF` | 橘 `&H00008CFF`（ASS 是 `&HAABBGGRR`，BGR 序） |
| 描边 / 挡板 | 黑 2.5px / `&H80808080` 半透明灰 | 同 |
| `BorderStyle` / `Alignment` | 4 / 2（底部居中） | 同 |
| `MarginV` | 50 | **60** |

- 逐行用 PIL `ImageFont.truetype(...).getlength()` 测宽，超宽先缩字号再按英文词折行，最多 2 行。
- 竖屏 38 句实测：25 条单行、13 条双行，最长句 `When every song I ever wrote in my life's about you`
  两行完整不超宽。
- 字体缺字先过 `scripts/fontcheck.py`。

## 4. 片头双卡（首句人声 9.54s，卡头必须 < 9.0s）

`scripts/make_cards_vertical.py`（竖屏）/ 原有 `intro_overlay.py`（横屏）。

- 简介滚动卡 4.4s → 歌名卡 4.5s，共 8.9s；滚动表达式
  `overlay=x=(W-w)/2:y='H-h-10-H*t/4.4':enable='between(t,0,4.4)'`，歌名卡固定 `y=600`（竖屏）。
- PNG 只画文字区域的圆角半透明暗底 `(0,0,0,165)`，**绝不压暗整个画面、不加 fade**
  （PNG 加 fade 会静默消失，本 skill 记过这个坑）。
- 中文简介首行缩进两个全角空格；英文专名（`Nick Jonas` / `Power Ballad`）用 `\u00a0`
  连成整体，避免折行把词组拆开。竖屏字号 28px、卡片宽 648px。

## 5. 人脸跟随 + 防抖（60fps 特别注意）

由 `face-track-vertical-mtv` v1.1.0 完成，本 skill 只负责字幕层。

- 跟踪：`track.py --step 10 --max-step 4`（**60fps 下 max-step 相对 30fps 减半**），
  11847 帧命中率 91.7%，scene 检测 28 个切点参与保护。
- 防抖：**Q5 是按 30fps 标定的**，60fps 直接套会让平滑时间窗腰斩、速度上限翻倍。
  60fps 用 `smooth.py --preset F60 --half-cut 24`（σ=50 / V=6 / A=0.4 / T=15 / v_dead=0.15）。
  实测 flips 0、hf_RMS 6.424→**1.202**、单帧最大 4px、行程 −57%，全面优于 Q5。
- 编码：用 `face-track-vertical-mtv/scripts/encode_native.py` 做**原分辨率直裁**，
  不要走默认 `encode.py` 的 0.5x 降采样再 2x 放大（1080p 源会明显糊）。

## 6. 渲染

`/opt/homebrew/bin/ffmpeg` 是精简版，**没有 libass**（`ass/subtitles/drawtext` 都没有）。
装静态全功能版：

```bash
/usr/local/bin/python3 -m pip install --user imageio-ffmpeg
# → /Users/<user>/Library/Python/3.10/lib/python/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v9.0
```

烧录用 `ass=xxx.ass:fontsdir=/System/Library/Fonts/Supplemental`，配合两个 PNG 输入的
`filter_complex` + `overlay` + `enable='between(t,...)'`。先做 14s 小样目视，再跑全片。

## 7. 验收

```bash
yes | /usr/local/bin/python3 scripts/verify_delivery.py <成片> \
  --ref <16k 单声道 wav> --nosub <无字幕中间版> --tmp <全新目录>
```

`verify_delivery.py` 有个缺陷：帧差验证两轮都写同名 `f1.raw/f2.raw` 却没加 `-y`，
第二轮必卡在 `Overwrite? [y/N]`，用 `yes |` 绕过（**未改 skill 源码**）。

本次全项 PASS：RMS 0.24864、音画时长差 −0.010s、corr=0.99463、
t=30s/100s 帧差证明字幕已烧入；另抽 7 帧目视（1.5/6/11/58/100/140/186s）。

## 8. 其它坑

- 原片自带电影宽银幕上下黑边，竖屏后仍可见；若要去掉需要单独 `cropdetect` + 重构轨迹，本次未做。
- 卡片 PNG 的 `overlay` 变量是 `w/h`，不是 `tw/th`（后者是 drawtext 专用）。
- 所有临时脚本、抽帧、报告一律写 `/tmp`，不落进业务项目目录。
