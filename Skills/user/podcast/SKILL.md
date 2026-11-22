---
name: podcast
description: 把一段音频做成竖屏（720x1000）视频播客——自动去掉"由AI生成"片头废话、用 ASR 识别字幕、按音高区分男/女声并标注"Emma："/"David："，配动态音量波形图与"正在说话"高亮，输出适合短视频平台（Reels/Shorts/视频号）的成片。触发词：做视频播客、音频转视频播客、生成播客视频、给录音配波形字幕、podcast 视频化。
agent_created: true
---

# Podcast — 音频 → 竖屏视频播客（720×1000）

## 概述
把一段对话/播客音频（通常由 TTS 或真人录制，常带"由AI生成"片头废话）转成一部**竖屏 720×1000** 的视频播客：
1. **去片头**：检测并裁掉开头"由AI生成 / 由人工智能生成"等废话段（可手动 `--trim-intro`）。
2. **ASR 识别字幕**：faster-whisper 识别逐句时间戳（中文用 `small`，英文可 `base`）。
3. **校对**：提供精确字幕（`--subs`）时与 ASR 互校；否则按语义校对（脚本做基础清洗，WorkBuddy 做语义终校）。**逐句按上下文校正错字与标点**（见 `references/punctuation.md`，ASR 铁律配套）。
4. **说话人标注**：用**音高**区分男/女声（无需说话人分离模型），女声前缀 `Emma：`，男声前缀 `David：`。
5. **默认简体字幕**：成片渲染前自动用 OpenCC（t2s）转简体（`--no-simplify` 可保留繁体）；校对草稿 `draft` 始终保留原文供复核。字幕**逐句按上下文校正标点**（问句→？、书名合并《》、连贯从句句号→逗号、并列→顿号等，详见 `references/punctuation.md`）。
5. **成片**：动态音量波形图 + 大字幕（带说话人颜色）+ 说话人"正在说话"高亮 + 进度条，竖屏 720×1000。

### 成品视觉铁律（务必遵循）
- **分辨率默认 720×1000**（竖屏，约 0.72 比例），但可用 `--width/--height` 改成任意竖屏比（如 720×900、720×720）；封面用 `cover.py` 输出正方形 720×720（见「封面生成」）。
- **字幕绝不溢出屏幕宽度**：用真实字体 PIL 实测宽度，先缩字号、再 `\N` 折行（`scripts/subtitles.py` 已自动处理）。
- **女声 Emma 用珊瑚色 `#FF6B9D`，男声 David 用天蓝 `#4DA8FF`**；字幕"Emma：/David："前缀与该句同色。
- **背景深色渐变 + 波形居中 + 顶部双说话人卡片 + 底部字幕 + 细进度条**，整体走"高级感"路线（详见 `references/design.md`）。

### 关键坑（本机 Windows ARM64 实测）
1. **ffmpeg 精简版无 showwaves/libass**：必须用 Gyan 全功能版 8.1.1（`scripts/utils.py` 已硬编码该路径）；脚本自动定位。
2. **字体绝对路径带 `C:` 冒号**：drawtext/fontsdir 在 Windows 会报 `No option name near ...`。一律**先把字体拷到工作目录，用相对名/ `fontsdir=.`**（`ensure_font` 已处理）。
3. **filtergraph 必须单行**：ffmpeg 8.x 用 `-/filter_complex <file>`（注意短横+斜杠），文件内容**不能换行**（`write_filter_file` 已压成一行）。旧 `-filter_complex_script` 已弃用。
4. **showwaves 双坑（本机实测两个独立病根，已修在 `video.py`）**：
   - **(a) 灰蒙蒙（预乘 alpha）**：`showwaves` 输出的 RGBA 缓冲是**预乘 alpha**（存储的 RGB = 颜色 × 覆盖率）。默认 `draw=scale` 用抗锯齿覆盖率，图层被当成"直通 alpha"叠加后波形只剩 ~(80,83,88) 的灰，而非设计色。解决：**`draw=full`**（每个采样满不透明绘制，alpha=255，预乘问题自然消失），颜色精确为波形色，**不再需要 colorkey**。
   - **(b) 菱形/梳状空白**：`mode=cline` 每个采样画一条居中竖线。16kHz 源 + rate=30 时每帧仅 ~530 采样摊到 720 列 → ~25% 列无墨，呈梳状或菱形。解决：波形分支先 `aresample=48000`（每帧 ~1600 采样填满 720 列，动画仍平滑）。
   - **(c) 同一 link 不能隐式 fan-out**：ffmpeg 8.1.1 中一个流不能同时喂给 `gblur` 和 `overlay`，必须 `split=2` 复制出 `[wvSharp][wvGlow]`。
5. **画中画 overlay 的 enable 多段**："正在说话"高亮用 `enable='gt(between(t,s1,e1)+between(t,s2,e2),0)'` 拼接多段，不能写多行。
6. **ASR 在纯音乐上会幻觉**：本技能是对话/语音，没问题；但若音频含长段静音，faster-whisper 设 `vad_filter=False`（脚本已设），否则会把说话段当静音丢。
7. **音频与视频必须同源同裁**：片头裁剪后，波形与字幕时间都基于**裁剪后的音频**重算，避免声画错位。
8. **字幕走 libass（ASS）而非 drawtext**：本技能字幕用 `subtitles=` 滤镜，单引号不会破坏滤镜图；若某处改用 drawtext，单引号需 `'\''`。

### 字幕交付默认规则
- 默认**必须带字幕**；除非用户明确说"不要字幕"。
- 交付前**至少抽 3 帧**（开头/中段/结尾）肉眼确认：字幕烧入且位于底部、波形在中间、说话人卡片高亮正确、无溢出。
- 如提供精确字幕（`--subs`），优先以它为准做时间/文本校对。

## 依赖
- Python 3.10+（建议 `D:\.venvx64\Scripts\python.exe`，x64 venv，便于装 ML 依赖）。
- `ffmpeg`（Gyan 全功能版，已硬编码路径）。
- `numpy`、`Pillow`（波形/背景/字宽测量）。
- `faster-whisper`（ASR；首次运行下载 `small` 模型 ~140MB，缓存在 `~/.cache/huggingface`）。缺失时脚本会提示，并可用 `--asr-json` 绕过。

## 入口
```
cd ~/.workbuddy/skills/podcast
python scripts/generate_podcast.py --audio <音频文件> [选项]
```
推荐两步走（保证字幕准确）：
```
# 第一步：出草稿，WorkBuddy 校对
python scripts/generate_podcast.py --audio ep.mp3 --draft
# 第二步：用校对后的 JSON 出成片
python scripts/generate_podcast.py --audio ep.mp3 --proofread-json draft.json --out ep_podcast.mp4
```

## 逐句校对（每句校对 proofread.py）

ASR 常有同音/形近错字（科为→柯维、生贯物→生万物、硬设→映射、钥匙第一→要事第一……）。
推荐两步走：先出带时间戳的草稿，逐句改对后，用 `proofread.py` 把正确文本按原时间戳对齐回 JSON，
**避免把上百句逐一手敲进 JSON**。

```
# 1) 出草稿（draft.srt 路径会打印，通常在系统临时目录）
python scripts/generate_podcast.py --audio ep.mp3 --draft
# 2) 把 draft.srt 每句对照原稿改对，写进 proof.txt
#    —— 每行一句、顺序与草稿段落一一对应；
#      说话人 Emma:/David: 标签沿用草稿，若某行自带 Emma:/David: 则以它为准
# 3) 对齐并生成 JSON（--shift 4 = 音频已裁前 4s，时间戳前移并丢弃被裁段）
python scripts/proofread.py build --draft draft.srt --proof proof.txt \
    --shift 4 --out proofread.json
# 4) 出成片（自动沿用 proofread.json 里的说话人）
python scripts/generate_podcast.py --audio ep_trim.mp3 \
    --proofread-json proofread.json --width 720 --height 720 --out ep_podcast.mp4
```

注意：`proof.txt` 行数应与草稿段数一致；不一致时只替换前 N 段、其余保留原 ASR 文本，并打印提示。
（更早的"一次出片"也可：`--subs` 提供精确字幕做互校，或 `--proofread-json` 直接喂最终稿。）

## 封面生成（cover.py）

用 Pillow 直接画一张高级感封面（深蓝黑渐变 + 珊瑚/金色光晕 + 太极 watermark + 七习惯点阵），
**中文标题用矢量字体渲染，绝不糊字**（不依赖文生图模型，规避 AI 生图中文乱码）。

```
python scripts/cover.py --title "高效能人士的七个习惯" \
    --subtitle "× 阴阳五行" --out cover.png --width 720 --height 720
```

参数：`--title`（必填，超宽自动折行）、`--subtitle`（金色点缀）、`--kicker`（顶部小标签，默认"播客 PODCAST"，**传空字符串 `--kicker ""` 可去掉**）、
`--mic`（开关：在副标题正下方加一个麦克风图标，播客常用）、
`--width/--height`（默认 720×720 正方形，适配短视频封面）、`--accent1`（珊瑚 `#FF6B9D`，麦克风图标默认用此色）、`--accent2`（金 `#FFC85A`）。
配色与视频播客一致（见 `references/design.md`）。

## TTS 合成（脚本驱动的双人对话播客）

当输入是**对谈脚本**（markdown，含 `David：`/`Emma：` 说话人标记）而非录音时，走 TTS 路线，
**无需 ASR、字幕零错字**（字幕直接来自脚本文本 + TTS 实测时长）：

```
python scripts/tts_podcast.py --script 脚本.md --workdir <dir> \
    --emma-voice zh-CN-XiaoxiaoNeural --david-voice zh-CN-YunxiNeural
# 产出：<dir>/tts_full.wav（完整音频）+ segments.json（精确字幕时间轴）
#      + intro_end.txt（片头区间，用于背景乐淡出）
```

- 解析：`**` 粗体、舞台提示 `（…）`/`【…】` 自动剥离；按 `David：`/`Emma：` 切分轮次；
  用"第一部分"标题所在的行号定位**片头边界**（背景乐只铺开头一段）。
- TTS：`edge_tts` 逐轮合成（女声 Emma / 男声 David），按每轮实测时长拼接，时间轴精确。
- 背景乐：用 `yt-dlp --js-runtimes node -f 140` 下载（YouTube 直连 403 时需 node 运行时），
  以 0.28 音量叠加于片头区间，淡入 1.5s、在 `intro_end` 处起 6s 淡出，其余段落为纯人声。
- 成片：把 `tts_full.wav`（或混好背景乐的 `mixed.wav`）与 `segments.json` 喂给主流程：
  ```
  python scripts/generate_podcast.py --audio <mixed.wav> --proofread-json segments.json \
      --width 720 --height 800 --out 成片.mp4
  ```

## 主要参数
- `--audio <路径>`：**必填**，输入音频。
- `--out <mp4>`：默认 `<音频目录>/<名>_podcast.mp4`。
- `--workdir`：中间文件目录（默认系统临时目录）。
- `--width/--height`：默认 `720/1000`。
- `--fps`：默认 30。
- `--model`：faster-whisper 模型，默认 `small`（中文精度好）；英文可 `base`。
- `--language`：强制语言（如 `zh`/`en`），不指定则自动。
- `--asr-json <文件>`：预生成的 `[[start,end,text],...]`，跳过 ASR（调试/已有识别结果时用）。
- `--proofread-json <文件>`：完全校对好的 `[{start,end,speaker,text},...]`，直接出片。
- `--subs <文件>`：精确字幕（`.srt` 或纯文本 `.txt`），与 ASR 互校。
- `--trim-intro <秒>`：手动裁掉开头 N 秒；`--no-trim` 完全不裁。
- `--emma/--david`：说话人显示名，默认 `Emma`/`David`。
- `--font`：字幕/卡片字体，默认 `simhei.ttf`（黑体，中文最稳）。
- `--draft`：只出草稿 SRT/JSON 供复核，不渲染视频。
- `--no-loudnorm`：跳过响度归一（默认做 `-16 LUFS`）。
- `--no-simplify`：不把字幕转简体（**默认自动转简体**，用 OpenCC t2s；缺包则跳过并提示）。校对草稿 `draft` 始终保留原文。

## 工作流程（WorkBuddy 执行时）
1. **解析输入**：`--audio` 必填；确认是否提供精确字幕/已有 ASR JSON。
2. **(可选) 去片头**：跑 ASR 后检测开头是否含"由AI生成"等废话；命中则裁掉并**基于裁剪后音频重算所有时间戳**。用户给 `--trim-intro` 时直接用。
3. **ASR**：faster-whisper 出逐句 `(start,end,text)`；无模型则用 `--asr-json`。
4. **校对**：
   - 有 `--subs`（带时间）→ 以精确字幕的文本/时间为准，说话人标签由音频音高推断后继承；
   - 有 `--subs`（纯文本）→ 文本替换，时间沿 ASR 边界铺开；
   - 无 `--subs` → 脚本基础清洗（去重复词、补句末标点），**WorkBuddy 再做语义终校**（同音错字、断句、补全语义）。
   - **标点逐句校正**（必做，见 `references/punctuation.md`）：问句尾用 `？`、感叹用 `！`、书名《》合并、连贯从句句号改逗号、并列用顿号。
5. **说话人标注**：对每段音频提取音高（autocorrelation，仅 numpy），低于 ~165Hz 判男(David)、高于判女(Emma)，静音段继承相邻标签。
6. **出草稿**（建议 `--draft`）：写 `draft.srt` + `draft.json` 供复核。
7. **合成**：`subtitles.build_ass` 生成带说话人标签的 ASS（自适应字号/折行）→ `video.compose` 一次性 ffmpeg 合成（背景+波形柔光+字幕+说话人高亮+进度条）→ 720×1000 mp4。
8. **交付**：打印成片绝对路径 + 抽 3 帧复核（见"关键坑"核验点）。

## 片头裁剪细节
- 检测正则（不区分大小写）：`由AI生成|由人工智能|本音频由|人工智能生成|generated by ai|由机器|ai配音` 等。
- 只裁**连续开头**的废话段：从第一句起，遇到非废话即停止；裁掉区间 `[0, 最后一段废话.end]`。
- 裁剪后重抽 16k 单声道音频供 ASR/音高分析，所有段时间在合成前统一减去 `trim_start`。

## 说话人标注细节（音高法）
- 抽 16k 单声道 PCM（ffmpeg `-f s16le`），numpy 读入。
- 每段取 32ms 帧、16ms 跳帧，autocorrelation 估 F0（搜索 70–300Hz），取低 70% 中位数抗倍频跳变；能量/置信度不足判为静音。
- 静音段继承最近有声邻段标签；最终低于 165Hz→男(David)，否则女(Emma)。
- 若只检出单一性别（可能模型/录音异常），打印警告，建议人工确认；可改用 `--proofread-json` 强制指定说话人。

## 相关文件
- `scripts/generate_podcast.py`：主入口，编排全流程。
- `scripts/asr.py`：faster-whisper 转录 + SRT 解析 + 与精确字幕校对 + 文本清洗。
- `scripts/speaker.py`：基于音高的男/女声检测（numpy only）。
- `scripts/subtitles.py`：生成带说话人标签的 ASS（自适应宽度/折行/合并碎段）。
- `scripts/video.py`：PIL 画背景+说话人卡片、numpy 生成"正在说话"光晕、ffmpeg 合成波形+字幕+高亮+进度条。
- `scripts/utils.py`：ffmpeg 发现、时长解析、字体拷贝、滤镜转义。
- `scripts/proofread.py`：逐句校对对齐工具（draft.srt + proof.txt → proofread.json）。
- `scripts/tts_podcast.py`：TTS 路线入口——解析对谈脚本→edge_tts 双人合成→拼接音频+精确字幕时间轴（含片头边界）。
- `scripts/cover.py`：Pillow 生成带标题的高级感播客封面（中文矢量字体，不糊字）。
- `references/design.md`："最吸引人"的视觉设计决策与配色规范。
- `references/punctuation.md`：字幕逐句标点校对 SOP（问号/书名/逗号/顿号 + 常见误字 + 繁简默认流程）。
