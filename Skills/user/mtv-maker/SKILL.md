---
name: mtv-maker
description: 自动制作 MTV 音乐视频（任意分辨率）。提示用户输入歌曲名与视频元素要求（如某人物/主题的生平介绍），本技能自动下载歌曲音频与视频/照片素材、用 Whisper ASR 识别歌词得到逐句时间戳，生成带字幕的 MTV。字幕位于视频下方，先铺半透明灰色字幕挡板，字体为手写体，字号随视频分辨率自适应；视频中央显示手写体歌名并在 5s 后淡出。内置三大标准方案（先按决策表选）：方案1竖屏完整画面叠青色背景不裁剪、方案2竖屏人脸跟踪裁剪填满、方案3横屏完整画面不裁剪。触发词：做MTV、生成MTV、制作音乐视频、自动剪辑MV、歌曲+素材做成视频、竖屏MTV、横屏MTV、青色背景MTV。
---

# MTV Maker — 自动制作音乐视频（任意分辨率 + ASR 精确字幕）

## 概述
根据用户输入的 **歌曲名** 与 **视频元素要求**，自动完成：
1. 下载歌曲音频（mp3）
2. 按主题/人物**自动搜索并下载视频素材**（如人物生平纪录片）
3. 按主题搜集照片素材（Wikimedia Commons 自由版权）
4. 获取官方歌词（lyrics.ovh）并 **用 Whisper ASR 识别真实音频得到逐句时间戳**，把歌词文本按 ASR 边界精准对齐（兼顾"歌词精确"与"时间精确"）
5. 合成 MTV：视频片段与照片 Ken Burns 交替 + 交叉淡入淡出转场 + 背景音乐 + ASR 精确字幕 + 中央歌名（5s 后淡出）

## 三大标准方案（2026-12-14 定稿，先看这里选方案）

> 近期连续做了《出嫁》《梦中人》《Stay With Me》（完整画面叠背景）、《这些日子以来》《How To Write A Song》（人脸跟踪裁剪）、以及多支横屏 MV。把经验收敛成 **3 条标准路线**：先按下表选，再读对应方案；下面所有模式（A–H）与 `references/` 是各路线的深入细节。

### 决策表（第一件事：确认走哪条）

| 用户信号 | 走哪条 | 画幅 | 画面处理 |
|---|---|---|---|
| 给了背景图 /「放在背景上」/「不要裁剪」/「保留完整画面」 | **方案 1** | 背景图尺寸（常 720×1000） | 整帧等比缩放叠背景，**不裁剪** |
| 「人脸跟踪裁剪」/「跟随主体」/「填满竖屏」/「竖屏裁切」 | **方案 2** | 720×1000 | 人脸跟踪 + 防抖**裁剪填满** |
| 横屏 MV /「横版」/ 16:9 / 没提竖屏 | **方案 3** | 1280×720（或跟随素材） | 整帧等比缩放，**不裁剪** |

- **判断不了就先问**（师父 2026-11-22 明确）：竖屏 MTV 必须让用户三选一，不许默认裁剪。用户已明示则直接照做、不再追问。
- 用户没给背景图又走方案 1 时，默认 720×1200（不要用 720×1280）。

### 三方案通用铁律（每条都必过）

1. **音频绝不能丢**：`-filter_complex ...[vout]` 后必须同时 `-map "[vout]" -map <音轨输入>`；只写一个 map 会静默丢整条音轨（师父多次反馈"没声音"）。渲染完必须 `-vn -ac 1 -ar 16000` 解码测 RMS/dBFS/非零占比（正常约 -14~-18dBFS、≥98% 非零），有流≠有声。
2. **字幕先校对再烧**：ASR 只给时间骨架，文本必须按标准歌词逐句核对；每句 `end = 下一句 start - 0.05s`（间奏不断字幕）；事件不重叠；时间戳 2 位小数；`Dialogue` 文本不物理换行（多行用 `\N`）。
3. **单帧验证必须 output seek**：`-ss` 放在 `-i` 之后、输出之前。input seek 会 PTS 错位、一直卡第一句，误判时间轴错。
4. **字体三件套**：ASS `Fontname` 写**字体内名**（`ZhongWenShouXie.ttf` → `Zhi Mang Xing`）；字体文件复制到工作目录并 `fontsdir` 指向它；Windows 盘符冒号转义且整段单引号包裹（`fontsdir='d\:/...'`）。字库缺字用 `scripts/fontcheck.py` 先验（空格 bbox 为空是误报，不是缺字）。
5. **先备份后改、先单帧后全片**：每次改动 `cp 成品 成品_旧特征.bak.mp4`；单帧确认布局再跑全片；交付前抽 3 帧以上拼图目视 + 验音频。
6. **改 ASS 只替换目标行，不要重写整个文件**（2026-11-22 翻车：heredoc 覆盖了 33 条歌词，成品无字幕还照常交付）。改完 `grep -c "^Dialogue:"` 复核条数。

---

### 方案 1：竖屏 · 完整画面 · 青色背景版（不裁剪）

**适用**：给了背景 PNG（经典 `青色竖屏背景_720x1000_亮暖金行楷.png`），或明确"直接放背景上/不要裁剪/保留完整画面"。实战：《出嫁》《梦中人》《Stay With Me》。

**布局（720×1000）**：背景顶部金色标题 y40–110、底部 DVD 标志 y≈890–951 都保留；视频整帧叠在 **y=150**（16:9 源 1920×1080 → 720×405，占 y150–555）；字幕放底部青色安全区 **y560–820**；片头信息卡收在 y580–870，不得压 DVD 标志。

**渲染模板**（背景=输入0，视频=输入1；音频在视频流里）：

```bash
FF="C:/Users/zhuxi/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-8.1.1-full_build/bin/ffmpeg.exe"
"$FF" -v error -stats \
  -loop 1 -framerate 25 -i "背景.png" -i "原片.mp4" \
  -filter_complex \
  "[1:v]scale=720:-2:flags=lanczos,setsar=1,fps=25[v];\
   [0:v][v]overlay=0:150[vbg];\
   [vbg]subtitles=filename='D\\:/.../字幕.ass':fontsdir='D\\:/.../字体目录'[vout]" \
  -map "[vout]" -map 1:a:0 \
  -t <歌长> -c:v libx264 -crf 20 -preset medium -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -ac 2 -movflags +faststart -y "成品.mp4"
```

- `scale=720:-2` 按宽等比、整帧保留；若源过高超出预留区，改 `scale=-2:<区域高>` 后居中，**仍不 crop**。
- 叠静态背景**不要加 `shortest=1`**（会截成 1 帧）；用 `-loop 1 -i BG` + `-t <歌长>` 定长。
- **字幕**：橘色手写体 `Zhi Mang Xing` 50px、`&H00008CFF`、`Alignment=2` + `MarginV≈190`、无描边无阴影、一行放不下用 `\N` 拆两行（字号不变）。
- **片头信息卡**（若要）：歌名 80px → 演唱/发行年代 50 → 作词 50 → 作曲 50（不拆行）；`\an8` + `\pos()` 精确定位，墨迹间距 **歌名下 50px、其余各 30px**（两遍标定法见模式 H）；从 0s 显示到首句歌词前。
- **验证**：0s/中段/尾段抽帧——画面完整未裁、字幕切换正确、信息卡顺序与间距、顶部标题与底部标志完整；音频波形。

### 方案 2：竖屏 · 人脸跟踪裁剪版（填满竖屏）

**适用**：明确"人脸跟踪裁剪/跟随主体/填满竖屏"，主体是人物特写 MV。实战：《这些日子以来》、Nick Jonas《How To Write A Song》。配合 **`face-track-vertical-mtv`** skill，本 skill 只出字幕/卡片层。完整链路见 `references/vertical_mtv_notes.md`。

**四步流水线**：

1. 下载原片 → 抽 16k 音频 → **stable-ts 对原混音逐句强制对齐**（歌曲 MV 别单跑 Whisper，会漏段/幻觉）。
2. 人脸跟踪出**无字幕竖屏中间版**（在 `face-track-vertical-mtv` 里做）：
   - 30fps：`track.py --max-step 8` → `smooth.py --preset Q5` → `encode_native.py`
   - 60fps：`track.py --step 10 --max-step 4` → `smooth.py --preset F60 --half-cut 24` → `encode_native.py`（max-step 减半、F60 预设、原分辨率直裁，别用会 0.5x→2x 糊化的默认 encoder）
3. 在中间版上烧**橘色手写体字幕**：44px（手工标定：副歌一行、最长句两行）、安全宽 614px、黑描边 2.5 + `&H80808080` 半透明灰挡板、`Alignment=2`、`MarginV=60`；字体缺字先过 `fontcheck.py`。
4. 片头双卡（简介滚动卡 + 歌名卡）：卡头总长 < 首句人声且留 ≥0.5s；PNG 只画文字区半透明暗底，**不压暗全画面、不加 fade**（加 fade 会静默消失）。

**验收**：`verify_delivery.py`（有音轨/非静音/音画时长一致/与原曲同源 corr>0.95/字幕已烧入，用 `yes |` 绕开覆盖卡住）；多帧目视人脸居中、字幕不超宽、卡片完整。

### 方案 3：横屏 · 完整画面版（不裁剪）

**适用**：横屏 MV、16:9、"横版"，用户没要求竖屏/裁剪。默认 1280×720（或跟随素材最大分辨率，`mtv.py` 默认 `0=自动`）。

**画面处理**：整帧等比缩放，**不裁剪**。16:9 源 `scale=1280:720:flags=lanczos,setsar=1` 正好铺满；非 16:9 源按宽等比缩放后上下留边（或用 `scale=1280:720:force_original_aspect_ratio=reduce`），绝不强行 crop。低分辨率 4:3 源见「补充坑 5」。

**字幕**：底部居中、`MarginV=50`、字号 `max(24, round(H/15))`（720p→48）、手写体、白字 + 半透明灰挡板（用户指定色则改，如橙色 `&H0000A5FF`）；逐行 PIL 测宽，超宽先缩字号再 `\N` 折行。

**流程**：走主 `mtv.py` 三段式（素材归一化 → xfade → 字幕/卡片 + 音频），或现成 MV 用模式 C（`scripts/burn_subtitles.py` + ASR/stable-ts 时间轴）。片头双卡规则、音画 0 秒同步、禁 adelay/禁压暗画面同「通用铁律」与顶部片头双卡小节。

**验收**：帧数 ≈ 时长×帧率（concat 后显式 `-r 24/25` 防容器帧率漂移）；抽帧看字幕位置/宽度、卡片完整；音频波形 + 与原曲相关系数。

---

> 深入细节索引：方案 1 → 模式 H + `references/bilingual_mtv_notes.md`；方案 2 → 模式 G + `references/vertical_mtv_notes.md` + `face-track-vertical-mtv` skill；方案 3 → 主流程 + 模式 C/D/E/F。三方案共享的坑见「关键坑 1–48」「补充坑 1–5」。

### 字幕硬性要求（必须满足）
- **默认位置**：**视频最底部**（底部居中），字幕**下边缘到视频底边固定留 50px 安全空间**；对应实现：ASS `MarginV=50`、drawtext `margin_v=50`。**竖屏 720×1200 与横屏 1280×720 统一适用此 50px 底边距**，不得为留白、歌名卡或视觉需要抬高字幕位置。
- **例外——覆盖原视频字幕**：若原视频/下载素材本身已带烧录歌词/对白字幕，必须先把新歌词字幕挪到**原字幕所在位置**，再用**不透明底框**（BackColour alpha=00）把它**盖住**，禁止出现“原字幕 + 新字幕”两层字幕同时显示的情况。此时 `MarginV` 按原字幕实际位置反算，不再是固定 50px；必要时在 `subtitles` 前先加 `drawbox` 绘制全宽不透明条，确保原字幕被完全擦除。
- 若用户**主动要求**半透明覆盖（如 40% 透明），可在 `subtitles` 前加 `drawbox` 半透明条：`[v1]format=rgba,drawbox=x=0:y=<Y>:w=720:h=90:color=0x40404066:t=fill,format=yuv420p[v2]`（`0x40404066` 中最后两位为 alpha，`0x66`≈40%）。注意：透明度越低，原字幕在间隙处越明显，仅当用户明确要求时才使用。
- 默认先铺一层 **半透明灰色字幕挡板**（box），再写文字；**覆盖原字幕时改为不透明深色挡板**
- 字体：**手写体**（拉丁文用 Bradley Hand / Snell Roundhand 等；含中文时回退到可用中文字体）
- **字号随视频分辨率自动缩放**：`fontsize = max(24, round(height/15))`，任意分辨率适用（720p→48，1080p→72，4K→144）
- **时间精确**：由 ASR 从真实音频识别，**不再用整首时长均分**（这正是老版本字幕对不上的根因）

### 片头双卡顺序（所有 MTV 必须遵守，2026-09-25 师父定）
**每个 MTV 开头必须先出现「滚动简介卡」，滚动结束后再出现「歌名卡」，顺序不可颠倒。**

1. **滚动简介卡**（若有歌手/歌曲简介文字；用户未提供则主动生成一段 2–4 句简介并请确认/直接使用）：
   - 时长 `DUR_INTRO = max(6, H/120)`（1080p → 9s），文字从**底部起滚、9s 内完整滚出顶部**；
   - overlay 表达式：`y='H-h-10-H*t/9'`（t=0 时文字底边贴屏幕下缘上方 10px，随 t 上移 H 像素），`x=(W-w)/2` 居中；
   - **禁止压暗原片画面**：不要对正片加 `eq=brightness=-0.3` / `color=black@x` 等任何改变原视频亮度的滤镜——原片亮度属于素材本身，不得擅自改动。文字可读性靠**文字自带的局部半透明暗底**（PIL 生成 PNG 时先 `rounded_rectangle` 画一块 `(0,0,0,165)` 圆角底板，再叠白字黑描边）解决，底板只覆盖文字区域，画面其余部分 100% 原样。
2. **歌名卡**：5s，**下半部居中**（`y = 0.75*H - h/2`），白字黑描边 PNG（歌名大字 + 歌手小字）；同样自带局部半透明暗底，**不加全画面亮度滤镜**。
3. **音频与字幕同步（音画从头同步，禁止 adelay）**：音轨**不做任何后推**——`adelay` 会让开头 N 秒没声音，用户明确反对「音频往后调」。做法：歌曲**从 0 秒起播**，卡头（简介滚动 + 歌名卡）直接叠在歌曲的**前奏画面**上；ASS 事件**不平移**（offset=0，直接用 vocals 对齐结果）。卡头总时长必须**短于首句人声起点**并留 ≥0.5s 余量，否则卡头未结束歌词就出来了。`-shortest` 收尾。
   - 验收：**交付前必须跑 `scripts/verify_delivery.py`**，逐项检查「有音轨 / 非静音 / 音视频时长一致 / 与原曲同源(corr>0.95) / 字幕已烧录」，任一 FAIL 禁止交付。
   - ⚠️ **最高频事故：中间环节把音轨丢了，交付出完全没有声音的 mp4**（2026-09-27《男儿当自强》实测：裁剪/循环出 `v_src_*.mp4` 时只剩 Video 流，一路传到成品，师父一听"怎么音频听不到"）。** ffmpeg 不报错、文件照常生成、时长/分辨率全部正常，** 只能靠体检脚本拦，不能靠肉眼看参数。
   - 补音轨的标准做法（视频流 copy，已烧的字幕无损保留）：
     ```
     ffmpeg -y -i 成品.mp4 -i 原曲.mp3 -vn -ar 48000 -ac 2 -c:a aac -b:a 192k audio_norm.m4a
     ffmpeg -y -i 成品.mp4 -i audio_norm.m4a -map 0:v:0 -map 1:a:0 -c:v copy -c:a copy -movflags +faststart 新成品.mp4
     ```
     先转一次 aac 是为了消掉 mp3 的 `start_time=0.023` 偏移，避免音轨比画面晚 23ms。**不要**用 `-c:a copy` 直接塞 mp3（mp4 容器对 mp3 支持差）。
4. **首句字幕对齐人声（必须验证）**：第一句字幕出现时间 = head + 人声真实起点，误差 <0.5s。交付前必须：① demucs 分离人声；② 对 vocals 轨 `silencedetect=noise=-35dB:d=0.8` 实测人声起点；③ 对齐人声轨得到首句起点；④ 抽帧验证成品中首句字幕位置与时间。

### 歌名卡默认样式（跨源/合成类 MTV）
- 歌名卡置于**下半部居中**、持续到正片开始（不淡出），字体与字幕同族（拉丁 Arial Bold / 中文 Songti SC）。
- 下方「歌名：视频正中央、手写体、32px、5s 淡出」保留于旧 `mtv.py` 主流程；新做 MTV 一律用下半部歌名卡。

### ffmpeg 7.1 已知坑（字幕/覆盖条）
- 透明字幕层失效：用 `color=c=black@0.0,format=rgba,subtitles=...` 生成透明字幕层再 overlay，字幕 alpha 会全变成 0、完全不可见。正确做法：用绿幕源 `color=c=green,format=rgba,subtitles=filename=...[sub]` 再用 `colorkey=0x00ff00` 抠掉绿背景得到透明字幕层，然后 overlay 到视频上。
- drawbox 顺序：把 `drawbox`（覆盖原字幕的灰条）放在 `subtitles` 滤镜之前，会导致 libass 字幕静默不渲染（视频正常但无字幕）。正确做法：覆盖条与字幕分两条独立滤镜链（[0:v]drawbox...[base] 与 透明字幕层[sub]，最后 [base][sub]overlay），或把灰色矩形直接画进 ASS 的 Drawing 事件与新字幕同层由 libass 一次渲染。
- 80% 不透明灰覆盖条颜色：`0x404040CC`（CC≈80% alpha）。
- 音视频 trim 必须同步：只 trim 视频不 trim 音频会导致开场画面与声音错位（画面已跳过静音/片头，声音还在静音中）。正确做法：先对音频裁掉开头静音（`atrim=start=T,asetpts=PTS-STARTPTS`），并用裁后音频重新跑 Whisper 得到准确时间戳；最终渲染阶段音频与视频都不要再单独 trim，直接在组合命令中 `-i audio_trimmed -i video_aligned` 使用已对齐的素材。

### 字幕宽度硬约束（适用于所有模式 A–G，必须满足）
- **任何一句字幕都绝对不能超出屏幕宽度**。处理顺序（逐级降级，不可跳过）：
  1. 烧字幕前先用真实字体（PIL `ImageFont.truetype`）测量该行渲染宽度；
  2. 若该行宽度 > 屏幕宽度 → **逐级缩小字号**（基准字号如 46px，最小降到 24px）；
  3. 缩到最小字号（24px）仍超宽 → **按词/字拆成多行**（drawtext 用 `\N` 拼接、ASS 用 `\N` 或 WrapStyle=2 折行）。
- 建议统一走 `scripts/fit_subtitles.py`（SRT → 不溢出 ASS），并加 `SCALE_SAFE=0.96` 安全系数防字体度量偏差导致溢出。
- **禁止**用「全局固定大字号 + 放任溢出」的做法；只要一行比屏幕宽，就必须先缩字号、再折行。

### 字幕交付默认规则（必须满足）
- **所有 MTV 成品默认必须带歌词字幕**，且字幕文字必须与网上标准歌词逐句核对修订；仅当用户明确说"不要字幕 / no subtitles"时才允许省略。
- **必须校验**：成品交付前必须至少抽取 3 帧（开头/中间/结尾），肉眼确认字幕已正确烧入、文字无误、位于最底部/原字幕位置、不超出屏幕宽度。若发现原视频自带字幕，必须确认新字幕已把它盖住、没有双层字幕。缺省不交付"无字幕版"。

### 竖屏画幅硬性要求（适用于所有竖屏产出）
- **画面处理方式必须先问，不许默认裁剪**（2026-11-22 师父明确纠正）。只要用户要做竖屏 MTV，且没有明说「人脸跟踪裁剪 / 不要裁剪 / 直接放背景上 / 指定裁剪区域」，就**必须先向用户确认**以下三选一：
  1. **A 完整画面直接放背景上（不裁剪）**：等比缩放整帧画面叠到背景 PNG/纯色底上，保留原画面全部内容；**这是「做背景图 + 竖屏 MTV」这类需求的默认理解**。
  2. **B 人脸跟踪裁剪**：用 `face-track-vertical-mtv` 跟随主体裁剪填满竖屏（模式 G）。
  3. **C 指定区域裁剪**：按用户给定 x/y/宽高或「多裁右边黑边」等指令裁剪后填满竖屏。
- 用户明确说「不要裁剪」「直接放在背景上」「保留完整画面」→ 直接走 A，**不要再追问**；明确说「人脸跟踪裁剪」→ 走 B；明确给出裁剪要求 → 走 C。
- **目标分辨率**：用户给了背景图就以背景图尺寸为准（如 720×1000）；未给背景图时默认 **720×1200**（不要用 720×1280）。横屏（16:9）仍为 1280×720。
- A 模式 filter：`scale=720:-2:flags=lanczos,setsar=1,format=yuv420p`（按宽度等比缩放，整帧保留），再 `overlay=x=(W-w)/2:y=<用户指定或居中>`；若源画面过高导致超出预留区域，则改用 `scale=-2:<区域高度>` 后居中，仍不裁剪。
- B/C 模式（**仅在用户明确选择后**）：`scale=<W>:<H>:force_original_aspect_ratio=increase,crop=<W>:<H>,setsar=1,format=yuv420p`，画面填满目标画幅；严禁模糊背景、黑边、镜像、纯色填充等替代原画面。
- 交付前必须确认用户选的是哪种方式；本条优先级高于下方各模式里的历史默认描述。

### 歌名
- **位置：视频正中央**
- **字体：手写体**（与字幕同字体系列）
- **字号：固定 32px**（不随分辨率缩放，遵循"歌名字号32px"的要求）
- **淡出：5s 后通过 `drawtext alpha` 在 1s 内淡出至 0**

### 使用性质说明
- 本技能用于**个人自测/学习用途**的 MTV 生成。用户已明确：生成的视频仅供自己测试使用，**无需考虑版权问题**，按需求直接下载与使用素材即可。

## 输出路径约定
- 输出 MP4：`~/ClawData/WorkBuddy/mtv/<歌名>.mp4`
- 临时文件：`~/ClawData/WorkBuddy/mtv/.tmp/`（片段、背景视频、下载的音视频、Whisper 识别产物）
- **中间文件**：`<workdir>/mtv_intermediate.mp4` —— **含音乐但未烧字幕**的版本，会在运行期打印绝对路径，可直接复用

## 依赖
- Python 3.10+
- `ffmpeg`：需支持 `drawtext`（freetype）。本机 `/opt/homebrew/bin/ffmpeg` 是精简版（无 drawtext/libass），脚本自动改用 `imageio-ffmpeg` 的静态全功能 ffmpeg（7.1，含 libass+libfreetype+fontconfig），无需手动安装。
- `yt-dlp`：下载音频/视频。**必须用较新版本并挂 JS runtime**，否则 YouTube 会返回 403（见下方「关键坑」）。脚本优先使用受控 venv 里的新版。
- `whisper` CLI：用于 ASR 歌词识别。优先用系统 `/Library/Frameworks/Python.framework/Versions/3.10/bin/whisper`，否则在受控 venv 安装 `openai-whisper`（复用已有 torch）。首次运行会下载 `tiny` 模型（≈75MB，缓存在 `~/.cache/whisper/`）。
- 字体：`fc-match` 解析手写体（macOS 自带 Bradley Hand / Snell Roundhand / Marker Felt 等）。

## 入口
```
cd ~/.workbuddy/skills/mtv-maker
python3 mtv.py --song "I Will Always Love You" --artist "Whitney Houston" --theme "Dolly Parton"
```
可选参数：
- `--out <mp4路径>`：默认 `~/ClawData/WorkBuddy/mtv/<歌名>.mp4`
- `--workdir`：临时目录，默认 `.../mtv/.tmp`
- `--audio <路径或URL>`：已有音频，跳过下载
- `--images <目录>` / `--videos <目录>`：已有素材，跳过搜集
- `--lyrics <文件>`：已有歌词（.lrc 或纯文本），提供后 ASR 只用于定位时间边界，文本采用此歌词
- `--song-title "<文字>"`：中央歌名文字，默认 `歌名 · 歌手`
- `--asr-model <tiny|base|small|...>`：Whisper 模型，默认 `tiny`（可换 `base` 提升精度但更慢）
- `--no-asr`：跳过 ASR（调试用，会回退为整首时长均分）
- `--no-video`：不自动下载主题视频，只用图片
- `--width <w> --height <h> --fps 25`：分辨率/帧率。**默认 0=自动跟随素材最大分辨率**（受 `--max-height` 约束）；也可显式指定任意分辨率，如 `--width 1920 --height 1080`、`--width 3840 --height 2160`

## 工作流程
1. **解析输入**：`--song`/`--artist`/`--theme`。
2. **下载音频**：`yt-dlp -x --audio-format mp3` 搜索下载最佳音轨。
3. **下载视频**：`yt-dlp -f best` 按 `--theme` 搜索下载主题视频（如生平纪录片），默认取最高画质，不限制高度。
4. **搜图**：Wikimedia Commons API 按主题取约 12 张高清图片（1920 宽缩略图）；失败则占位图兜底。
5. **获取官方歌词**：`api.lyrics.ovh` 取纯歌词行（保证"歌词精确性"）。
6. **ASR 识别**：用 Whisper 对音频生成 SRT，得到真实演唱的逐句时间窗（保证"时间精确性"）。官方歌词按 ASR 边界均匀铺开。
7. **合成（三段式 + 两阶段输出，见下）**。
8. **交付**：输出 mp4 路径与**中间文件**绝对路径；若本次制作包含歌手/歌曲简介（intro.txt 或 `--text/--text-file`），**最后把简介原文原样打印到聊天里**供用户核对与复制（见「模式 F」收尾动作）。

## 合成管线（三段式合成 + 两阶段输出）
**三段式合成**：
1. **片段归一化**：每个素材单独渲染成统一分辨率（默认自动跟随素材）的 CFR mp4
   - 视频片段：`-ss start -t dur` 截取 + `scale/crop/fps`
   - 照片：`-loop 1` + `zoompan` Ken Burns + `trim/fps`
2. **xfade 串联**：`[i:v]settb=AVTB` 后两两 `xfade=transition=fade`，串成 `bg.mp4`
3. **字幕/标题 + 音频**：在 `bg.mp4` 上叠加 `drawtext` 链 + 音轨

**两阶段输出（满足"先有音乐无字幕的中间文件"需求）**：
- **阶段1**：背景 + 音频 → `mtv_intermediate.mp4`（**含音乐、无字幕**），**打印其绝对路径**
- **阶段2**：在中间文件上叠加 **ASR 精确字幕**（底部）+ **歌名**（中央、5s 后 alpha 淡出）→ 最终 mp4，**打印绝对路径**

这样如果对字幕时间不满意，可以直接用中间文件重新调 ASR 重烧字幕，不必重新合成背景。

> **注意**：阶段2 并非可选项。除非用户明确说"不要字幕"，否则**最终交付的 mp4 必须是阶段2 烧字幕后的版本**，并按「字幕交付默认规则」校验 3 帧以上。

## ASR 歌词识别设计（解决"字幕对不上"问题）
老版本把官方歌词**按整首时长均分**，导致字幕固定在某些秒、但演唱实际在那之后才开口 → 对不上。
新版本用 Whisper 直接识别音频，拿到真实演唱的 (start, end) 段：
- 官方歌词行按 ASR 段边界 [t0, t1] 均匀铺开：第 i 句 = `[t0 + i*step, t0 + (i+1)*step]`，step = (t1-t0)/N
- 这样**歌词内容用官方精确文本**，**时间窗用 ASR 真实演唱边界**，两者兼顾
- 若 ASR 不可用，自动回退到均分并告警

### 最精确方法：stable-ts 强制对齐（歌词已知时首选）
当**精确歌词文本已确定**（用户给出 / 官方歌词版），不要用"ASR 段边界均分"——均分仍会明显错位（实测逐句可差 1–3s）。改用 `stable-ts` 的 `align()` 把歌词**逐句强制对齐**到音频，时间戳由 Whisper 交叉注意力直接驱动：
1. 安装：系统 Python3.10 `pip install stable-ts`（复用已有 torch 即可）；**必须 `device='cpu'`**（MPS 下 DTW 报 float64 不支持，会崩）。
2. **默认先分离人声再对齐（2026-09-25 起所有 MTV 必做，不只限覆盖字幕场景）**：全曲混音里器乐前奏（钢琴/弦乐）与人声频段重叠，会掩蔽轻声起唱，ASR 首句起点可偏晚 2–3s。实测《Memory》：混音对齐首句 12.74s，demucs 人声轨 silencedetect 实测起点 9.89s、人声对齐首句 10.38s（与师父听感「10s 开唱」一致）。流程：`demucs -n htdemucs --two-stems=vocals` → vocals.wav → silencedetect 验起点 → 对齐人声轨。
3. **切成有声区切片再分别对齐**：先把音频按人声能量切成"有词段"，**跳过纯器乐间奏**，每段 `model.align(slice, text='\n'.join(lines), language='zh', original_split=True)`，每段结果加切片偏移拼回完整 SRT。不切片段会让间奏处对齐严重漂移。
4. `original_split=True` 保证每行歌词成为一个独立 segment（拿到逐句时间戳）；否则多句会被合并成大段、丢失逐句时间。
5. 参考实现：`mtv/.tmp/anon/align_lyrics.py`（达明一派《禁色》36 句强制对齐，时间轴精度显著优于手工估边界）。

## 关键坑（本机实测，务必遵守）
1. **ffmpeg 精简版**：homebrew ffmpeg 无 `drawtext`/`subtitles` → 用 `imageio-ffmpeg` 静态 7.1 二进制。
2. **drawtext 无 `wrapmode`**：ffmpeg 7.1 的 drawtext 不支持 `wrapmode`，用了会整个滤镜图解析失败 → 改在 Python 侧按词折行，用 `\N` 拼接（注意：先逐行 `esc_drawtext` 再 join `\N`，否则反斜杠被转义）。
3. **drawtext 文本里的 `'` 转义**：ffmpeg filtergraph 的单引号字符串内，`\'` 不会被转义（导致引号配对破裂报 "Filter not found"），必须用 `'\''` 表示字面单引号。`scripts/subtitles.py:esc_drawtext` 已实现。
4. **xfade 要求恒定帧率**：输入帧率 `1/0` 会报错 → 每段末尾加 `fps=25`，并在串联时加 `settb=AVTB`。
5. **超长 filtergraph**：不要作为命令行参数传 → 写入文件用 `-/filter_complex <file>`（`-filter_complex_script` 已弃用）。
6. **get_duration 对 wav 不可靠**：不要依赖 `-show_entries format=duration` → 从 `ffmpeg -i` 的 stderr 解析 `Duration: HH:MM:SS.xx`。
7. **get_ffmpeg 多解释器兼容**：PATH → venv 解释器 → 已知静态路径 → 自动 `pip install imageio-ffmpeg`。
8. **YouTube 403**：yt-dlp 旧版 + 缺 JS runtime 会导致 403。解法：用受控 venv 里的**新版 yt-dlp**（`pip install -U yt-dlp`），并加 `--js-runtimes node:<受控 node 路径>`。
9. **yt-dlp DASH 残留**：用 `bv*+ba/b` 会留下 `.webm` 纯音频流碎片，render 时会崩溃 → `build._has_video_stream` 用 ffmpeg `-i` stderr 解析 `Video:` 关键字过滤；也建议下载完成后清掉 `.part`/`.ytdl` 残留。
10. **Wikimedia 限流**：必须用合规 `User-Agent`，否则被 429 → `media.UA` 已设置；下载间留 0.8s + 429 退避重试。
11. **`_has_video_stream` 不要用 ffmpeg 的 `-select_streams`**（ffmpeg 没这选项，ffprobe 才有）→ 用 `ffmpeg -i` 解析 stderr。
12. **detect_resolution 优先视频**：避免被竖图撑成竖屏（视频分辨率 w×h 优先于图片）。

## 附加工作流（独立脚本，非主流程）

主 `mtv.py` 走「下载素材 → Ken Burns + xfade → ASR 字幕 → 歌名」全流程。下面两个独立工具处理主流程不适用的两种场景。

### 模式 B：换音轨对齐烧录字幕（`scripts/replace_audio.py`）

**场景**：原视频本身已带烧录字幕（如卡拉OK 画面），只需换音轨并让人声对齐画面里歌词起点。

**原理**：视频流 `-c:v copy` 保留烧录字幕不被重编码（重编码会糊掉烧录字）；音轨用 `adelay` 后推对齐。

**自动对齐算法（人声起点 vs 歌词起点）**：
- 视频侧歌词起点 **t_v**：抽帧肉眼校准（最稳）。
  - 卡拉OK 高亮变色帧 = 歌词当前演唱点（如 Garth Brooks《The Gift》第 685 帧 59.94fps = 11.43s 是 A 字变黄精确起始）。
  - 算法版兜底：取画面上半部 → 灰度 → 4fps → Laplacian 方差作边缘密度 → 找前 30s 第一个 ≥2s 低谷（intro 结束）→ 谷底之后第一个 ≥0.5s 高段（歌词开始）。**坑**：片头标题卡/动画密集段会骗出伪锚点，最终以抽帧为准。
- 音频侧人声起点 **t_a**（多频带交叉，避免钢琴前奏假阳性）：
  - 三频带：`highpass=80 + lowpass=400`（基频）、`200-2000Hz`（中频）、`300-3000Hz`（共振峰，最像人声）
  - 阈值：`base + 0.3*(peak-base)`（**不能用**基线×1.5 超低阈值，会把钢琴前奏判成人声）
  - 持续：要求 ≥1.5s 不掉（钢琴拨弦衰减是断续的，人声拖长音是持续的）
  - 三带结果 + whisper 高置信词交叉验证，全部收敛于同一窗口才是真起点
- **delay = t_v − t_a**，用 `-af adelay={delay_ms}:all=1` 后推音轨

**用法**：
```
python3 scripts/replace_audio.py \
    --video in.mp4 --audio in.mp3 --out out.mp4 \
    --delay-ms 5130          # 视频第 685 帧 A 字变黄时人声正好入场
# 视频短于音轨时加 --loop-video 让视频循环到歌曲长度
```

### 模式 C：音乐视频加卡拉OK字幕（`scripts/burn_subtitles.py`）

**场景**：现成的官方/翻唱 MV（带视频流但没字幕），按 ASR 时间轴烧入手写体卡拉OK字幕。

**流程**：
1. 抽音频：`ffmpeg -i mv.mp4 -vn -ac 1 -ar 16000 audio.wav`
2. ASR：`whisper audio.wav --model {base|small} --word_timestamps True --output_format json`
   - **原则**：每句字幕的起点 = 该句首词的时间戳（直接取 `seg.words[0].start`），不施加任何全局偏移。
   - **坑（人站在麦克风前 ≠ 在唱歌）**：不要用"抽帧看到歌手在麦克风前 → 推算演唱起点 → 反推 OFFSET"这种视觉推理。歌手在 intro/间奏/舞步时也常站在麦克风前，会被误判为"在唱"。whisper 既然把首词定在 18s，就相信它在 18s 是该词的发声时刻，字幕按这个时间显示即可。
3. 词级 JSON 切成卡拉OK式短行 SRT（按语义断句，每行 1–3 个词）
4. 烧录：`scripts/burn_subtitles.py --video mv_720p.mp4 --srt lyrics.srt --out final.mp4`

**用法**：
```
python3 scripts/burn_subtitles.py \
    --video mv_720p.mp4 --srt lyrics.srt --out mv_subtitled.mp4 \
    --font "Bradley Hand" --font-size 22 --margin-v 50
# 字幕样式固定：白字 + 黑描边 + 50% 透明灰底板 + 底部居中（margin_v=50 即字幕下边缘距视频底边 50px）
```

### 模式 D：去原字幕 + 裁 9:16 竖屏 + 换歌（纯 ffmpeg，无脚本）

**场景**：源 MV 自带硬字幕（如动态歌词），要裁掉原字幕、裁成竖屏、配另一首歌。

**流程**：
1. 抽帧定位字幕区：`ffmpeg -ss T -i in.mp4 -frames:v 1 out.jpg`（多抽几帧）。**很多歌词 MV 是遮幅黑边格式，硬字幕在底部黑条内**——裁掉黑条即可同时去掉字幕和黑边。
2. 测黑边（务必选**无字幕**的片段跑 cropdetect，白字会被当成内容干扰检测）：
   `ffmpeg -ss T -t 6 -i in.mp4 -vf cropdetect=limit=24:round=2 -f null -`
   多段采样取众数，得到内容区如 `1280x556 at y=80`。
3. 验证边缘：裁出底部条带 `crop=1280:120:0:<content_bottom-60>` 抽帧，确认字幕顶边与内容底边有间隔。
4. 一步完成裁剪+竖屏+换歌（音乐长于视频时：裁掉首尾静音后 `atempo` 微变速填满，保持音高，6% 以内基本无感）：
```
ffmpeg -i mv.mp4 -i song.webm -filter_complex \
  "[0:v]crop=<W>:<H>:<X>:<Y>,scale=720:1200:flags=lanczos,setsar=1[v];\
   [1:a]atrim=<music_start>:<music_end>,asetpts=PTS-STARTPTS,atempo=<ratio>[a]" \
  -map "[v]" -map "[a]" -c:v libx264 -crf 22 -preset medium \
  -c:a aac -b:a 192k -shortest -movflags +faststart out_9x16.mp4
```

**竖屏裁切计算**：内容区 1280×H → 竖条宽 = H×9/16（取竖屏取景窗口），居中 x=(1280−w)/2。如 H=556 → w=312（偶数优先），`crop=312:556:484:80`。**注意：最终 scale 目标是 720×1200（见上方「竖屏画幅硬性要求」），不是 720×1280。**

**横屏对偶裁切（16:9）**：同片出横版时逻辑对称：内容区 1280×H → 16:9 横条宽 = H×16/9，居中 x=(1280−w)/2。如 H=556 → w=989，`crop=989:556:145:80`，scale 1280×720 + setsar=1。字幕字号建议 22→28、MarginV 40→60 以适配宽屏。

**歌词获取（中文歌 whisper 不可靠时）**：配乐 heavy 下 whisper 中文识别大量漏句+幻觉。若源歌曲有"歌词版视频"，直接从它拿文本+时间：
1. `fps=0.5` 抽帧 → 两个子代理并行读图逐帧转写（繁体歌词逐字精确转写，标注淡入"淡"与标题文字），得每行首次可见帧时间 t_full。
2. 用 `-ss <t-4> -t 5 -vf fps=2,tile=5x2` 网格图人工校准：歌词淡入起点 ≈ t_full − 0.5s。
3. 歌词视频时间 → MTV 时间换算：若歌曲做过 atrim/atempo，mtv = (song_t − trim_start)/atempo。
4. 歌词版片头常有"歌名/演唱/詞曲"卡，可作片头卡内容与校对依据（齐豫《歡顏》：作詞沈呂百/作曲李泰祥）。
5. 片头歌名卡：PIL 画透明 PNG（Songti.ttc idx1=粗宋 idx3=细宋）→ `-loop 1 -t 7 -i title.png` + `format=rgba,fade=in:0.4,fade=out:st=5:d=1.5:alpha=1` overlay 居中。

### 关键坑（这两个模式特有，补充上文）

13. **视频流 copy 不糊烧录字幕**：换音轨时务必 `-c:v copy`；重编码会丢烧录字清晰度。
14. **人声检测阈值**：80-400Hz 极低阈值（基线×1.5 + 0.3s 持续）会把钢琴前奏误判成人声 → 改用 `base+0.3*(peak-base)` + ≥1.5s 持续 + 多频带交叉。
15. **字幕时间用每句首词锚定**：subtitle line.start = 该句第一个 word.start（whisper word_timestamps）。**不要**根据"歌手在麦克风前的画面帧"反推全局 OFFSET——人在麦前未必在唱（intro/间奏/舞步都会）。
16. **音频短于视频**：默认 `-shortest` 裁到较短者；想让视频循环加 `--loop-video`。
17. **奇数裁宽必须 `setsar=1`**：crop 出奇数宽（如 405）会让 SAR 自动写成 404:405，部分播放器轻微拉伸；filter 链末尾补 `setsar=1` 强制正方形像素。
18. **cropdetect 会被字幕骗**：硬字幕（白字）在黑条内时 cropdetect 会把字幕区算进内容。先抽帧找一段**没有字幕**的时间窗再跑 cropdetect。
19. **歌曲长于视频**：优先"裁首尾静音 + atempo 微变速填满"（保持音高，≤6% 无感），其次冻结末帧/淡出截断，最后才考虑砍歌曲结尾。
24. **全曲混音 ASR 与人声轨 ASR 都可能偏晚，必须双轨对齐 + 人声能量验收**：器乐前奏会掩蔽轻声起唱，导致混音对齐首句晚 2–3s（如《Memory》）；但人声轨也可能因 demucs 残留/ASR 保守而把首句推后（如刘欢《糊涂的爱》人声轨 19.08s 比真实起点 16.90s 晚 2.16s）。**正确做法**：按用户要求选主轨（本次师父要求「按原音频对齐」），同时跑人声轨对照，用 silencedetect（-35dB/0.8s）和 demucs 人声能量包络交叉验证每句起点。
25. **overlay 的表达式变量是 `w/h`（overlay_w/overlay_h）**，不是 `tw/th`（那是 drawtext 的 text_w/text_h）；在 overlay 里用 `tw` 会报 `Undefined constant or missing '(' in 'tw)/2'`，整个滤镜图失败。x/y 带表达式要加单引号；滚动文字用 `y='H-h-10-H*t/9'`（t 为帧时间戳，overlay 默认逐帧求值）。
26. **双卡头（简介+歌名卡）音画同步**：**音轨禁止 adelay 后推**——歌曲从 0 秒起播，卡头叠在歌曲前奏上，ASS 事件 0 平移；卡头总时长 < 首句人声起点且留 ≥0.5s 余量。`-shortest` 收尾（视频需比「head+歌长」多预留素材，跨源取段起点相应前移 head 秒）。曾错误地用 `adelay=14000` + ASS +14s 平移，导致开头 14 秒没声音，被用户指出「音频怎么又给我往后调了」。
27. **绝对禁止压暗原片画面**：曾给卡头段加 `eq=brightness=-0.3`，导致开头 14 秒整段亮度被改，用户明确抗议「不要乱调」。原视频亮度=素材本身，任何滤镜都不得擅自改动。文字可读性一律靠**文字 PNG 自带的局部半透明暗底 + 白字黑描边**（PIL `rounded_rectangle` 画 `(0,0,0,165)` 底板）解决。验收方法：抽成品与无卡中间版同时刻帧比较平均亮度，delta 应 ≤±3（重编码噪声）；若 delta 在 -20 以上即说明又压暗了。
28. **绝对禁止后推/裁剪音频**：不要用 `adelay` 把歌曲后移、不要用静音段/`apad` 垫开头——用户要「音频从视频一开始就有」。歌曲 0 秒起播，卡头叠在歌曲前奏画面上，全曲时间轴 1:1。若卡头比前奏还长，应**缩短卡头**，而不是延后音频。
29. **filter_complex 中多次引用同一中间标签会被解析回原始输入**：在 ffmpeg 7.1 中，若先 `[0:v]scale... [vmain]`，再 `[vmain]trim=0:5[h1];[vmain]trim=5:10[h2];[vmain]trim=10[main]`，部分 trim 的输入会被错误解析为原始 480×360 流而非已缩放后的 [vmain]，导致 concat 报尺寸不匹配。→ 必须先对 [vmain] 用 `split=3[v1][v2][v3]` 复制出独立的三份流，再分别 trim/overlay。完整命令示例见 `memory.md` 2026-09-26 刘欢《糊涂的爱》记录。
30. **中文歌 stable-ts 整轨 align 可靠，但需警惕人声轨把整轴推后**：刘欢《糊涂的爱》demucs 人声轨 silencedetect 前奏静音 **16.99s**，而 stable-ts 在人声轨上对齐首句 **19.08s**——后被实测比真实人声起点 16.90s 晚 2.16s（人声轨 19s 附近才达正常能量，模型误判轻声进入为间奏）。改在**原混音**上对齐后首句 **16.92s** 与 silencedetect 16.89s 吻合。中文歌词不必切片段，但**必须双轨/能量验证**。
31. **字幕颜色可按用户要求定制**：用户要求橙色字幕时，ASS `PrimaryColour=&H0000A5FF`（#FFA500 的 BGR 表示），`OutlineColour=&H00000000`，保持底部居中 `MarginV=50`，中文字体 `Songti SC`，字号按 `max(24, round(H/15))`（720p→48px）。先用 PIL 实测每行宽度，确保 ≤ 屏幕宽度 ×0.96。
32. **demucs 人声轨与原音频存在固定偏移，必须测量并交叉验证**：刘欢《糊涂的爱》实测 demucs 人声轨相对原音频**超前 23ms**（10 段互相关极差 0）。该偏移虽小，但若把字幕轴从人声轨平移到原音频轴时必须补偿。更关键的是：**demucs 对齐结果不一定比原混音对齐更准**——本次人声轨把首句从真实 16.90s 推后到 19.08s（晚 2.16s），用户一听即指出「字幕全部出晚了」。
33. **中文/强前奏歌曲必须按原音频对齐，demucs 仅作验证**：用户明确要求「按原音频对齐」时，用原混音做 stable-ts `align()`；demucs 人声轨仅用于 silencedetect 测人声起点、识别间奏区、仲裁争议句。若原混音轴某句落入人声轨的纯间奏区（<35dB 持续 1s 以上），则该句需用独立 ASR 或人声能量包络校正。
34. **ASS `Dialogue` 文本字段不允许物理换行**：`Dialogue: 0,start,end,Style,,0,0,0,,歌词` 必须把歌词紧跟在同一行；如果写成 `Dialogue: ...,,,\n歌词\n\n`，libass 会把歌词当作空文本丢弃，成品**完全没有字幕**。多行文本应使用 ASS 内联 `\N`，而非源文件里的物理换行。
35. **最终字幕必须跑「人声能量验收」**：对每句字幕起点，检查 demucs 人声轨在 ±0.4s 内的 RMS 能量是否 ≥45dB 且落在 voiced 段；任何一句落在纯间奏区（<35dB）即为异常，必须回查。首句还需与原混音 ASR / silencedetect 交叉验证，偏差应 <0.3s。
36. **低分辨率 4:3 源转竖屏：只能裁剪+放大，禁止模糊背景填充**：源只有 480×360 时，**不要**做「中央清晰主画面 + 四周模糊背景」的假竖屏。正确做法：`scale=W:H:force_original_aspect_ratio=increase,crop=W:H,setsar=1` 把原视频按比例放大后居中裁剪，让画面 100% 来自原视频。以 540×800 为例：源 480×360 → 放大到 1066×800 → 居中裁剪 540×800。竖屏卡片按目标分辨率等比缩放（540×800 下简介卡宽≈416、歌名卡宽≈242），字幕字号 `round(H/26.7)`（540×800 下约 30px）、MarginV≈70。参考 2026-09-26 刘欢《糊涂的爱》竖屏 540×800 版。
37. **ASS 时间戳必须是 2 位小数（`%05.2f`），3 位小数会让 libass 静默丢弃整条字幕**：`Dialogue: 0,0:00:39.660,0:00:45.000,...` 这种 3 位小数格式，ffmpeg `subtitles=` 滤镜解析失败且不报错、**成品一个字幕都不渲染**。正确格式 `'%d:%02d:%05.2f'`（如 `0:00:39.66`）。**排查手法**：用黑底渲染验证——`ffmpeg -f lavfi -i color=c=black:s=1280x720 -vf subtitles=x.ass -frames:v 1 t.png`，纯黑（几 KB）说明字幕没渲染；有橙色像素（十几 KB）才正常。不要靠「成品里看一眼」赌。
38. **多段 concat 的 MTV 必须在命令里显式写 `-r 24`（目标帧率）**：源是 24fps、滤镜链里也写了 `fps=24`，但 `[p1][p2][main]concat=n=3:v=1:a=0` 之后 ffmpeg 7.1 仍可能把容器帧率写成 **25fps**（6222 帧 / 4:08.84）。后果是播放器按 25fps 播放 = 画面比音频快 **4%**，到结尾音画错位约 10s。加显式 `-r 24` 后变成 24fps / 5957 帧 / 4:08.23，正常。**验收公式**：`成品帧数 ≈ 时长 × 帧率`（4:08.23×24≈5957），且 `-i` 探测必须显示目标帧率；若出现「25 fps, 25 tbr」立刻补 `-r`。用 `v_cards.mp4 -map 0:v -r 24 -f null -` 看 drop 数也能反推真实帧率。
39. **粤语/强伴奏歌曲的 stable-ts 强制对齐会整轨塌掉，改用「ASR 骨架 + 官方歌词重建」**：张国荣《明星》在 demucs 人声轨上跑 stable-ts `align()`，16 段 DTW **全部失败**、时间全部塌到同一时刻（54.70→54.70）。→ 正确路线：先用 whisper（`--model small --language Chinese --word_timestamps True`）拿 ASR 时间骨架，再用官方歌词文本按句注入重建时间轴，最后按「±0.4s 内 vocals 峰值 > -25dB」做能量验收（**低音量抒情粤语的 45dB 阈值不适用**，本曲实测量级只有 -8~-19dB）。合并 ASR 切分与官方行数不一致时（如 6 个 ASR 段对应 3 行歌词）用显式 `MERGE` 映射，并记得在循环里加 `elif k-1 in MERGE: continue`，否则合并对的第二成员会被重复推送（30 句应为 28 句）。
40. **字幕能量阈值必须按曲目音量重新校准，不要照搬旧标准**：45dB 阈值在《明星》上让 28 句全判 BAD，实为阈值错而非对齐错。判定标准应写成「每句 ±0.4s 内人声峰值 > -25dB 即有人声」，并通过打印每行 peak 值人工抽查分布。
41. **卡头时长由人声起点 T1 决定（师父 2026-09-26 定）**：先算出「开始到人声出现」的时间 T1，然后 **简介卡 = T1/2、歌名卡 = T1/2**，三段总长正好等于 T1，正片从 T1 起播（首句字幕与卡头结束对齐）。T1 的测法：对 demucs 人声轨做 20ms 窗口 RMS→dB，阈值取 `中位+6dB`，要求连续 0.3s 越限，并与「首句字幕起点」交叉验证（张国荣《明星》实测 39.50s vs 39.66s，差 0.16s）。**注意**：卡头一变长，视频素材必须重新裁够 `T1 + 歌长`（原只裁 250s 就不够，需按 289s 重裁）。
42. **简介卡排版规约（师父定）**：按**一个完整段落**渲染，首行缩进两个字，中间不手工换行。实现要点：① 缩进必须写全角空格 `\u3000\u3000`，**不能用 ASCII 空格**——实测 ASCII 两个空格只有 22px，视觉上等于没缩进（正确应 80px @40px 字号）；② 折行一律程序自动贪心折行，不写 `\n` 硬断；③ 段落**左对齐**渲染（`text((pad_x, y))`），不要逐行居中，否则首行缩进会被居中抵消；④ 首行折行预算要减掉缩进宽度（`max_w - indent`）。验收：量出首行与次行的首字 x 坐标差，应 ≈ 2 个字号。
43. **给 PNG 叠加层加 `fade` 滤镜会让卡片整块消失（致命，且无报错）**：在 `[2:v]format=rgba,fade=t=in:... fade=t=out:...[ic];[h1][ic]overlay=...[p1]` 这种「三段 concat + 卡头」的图里，加了 fade 后成品里卡片**完全不见**（差分显示成品与无卡版逐行一致），但单独把 `[p1]` 输出时又是好的。删掉 `fade` 立刻恢复。**结论：卡头不要做淡入淡出**；要柔和就靠 PNG 本身半透明底板（alpha≈172），或者淡入淡出请改在别处做。同类坑：给 `subtitles=` 用 3 位小数 ASS 时间也是「静默不渲染」。
44. **`-shortest` 这次没生效，多段 concat 一律显式写 `-t <音频时长>`**：`-shortest` 后视频仍是 5997 帧 / 4:09.88，比音频长 1.6s（尾部会有无音画的黑/静帧）。写成 `-t 248.28` 后正好 5959 帧 / 4:08.29。**验收**：`帧数 ÷ 帧率 ≈ 时长`，且差值 < 0.5s。
45. **卡片叠不上时先做「差分定位」再改代码**：把成品帧与「无卡无字幕中间版」同时刻帧相减，逐行平均亮度差 < −4 的行区间就是卡片实际覆盖位置。星野等运动剧烈的素材不能靠「看橙色像素行」定位（原画面自带橙色会污染），必须差分。

45b. **做 MTV 必须验证「画面源自带的音轨是不是你要的那首歌」，只取画面、丢掉它自带音轨往往是对的**（2026-09-27《男儿当自强》实测）：YouTube Shorts 视频 `vid_hd_*.mp4` 自带一条音轨，实测 ** correlate 与原曲 0.0016、ASR 出来是高棉语（km）重复咒语**，与《男儿当自强》毫无关系，时长也只有 158s（原曲 253s）。当时上一版成品用的是 Shorts 自带的音轨，师父反馈「字幕没有对齐」——**因为听到的根本不是这首歌**。
   - **判定手法**：把视频音轨解码成 wav 与原曲做**分段 RMS 对照 + 整段相关系数**（>0.95 才同源），必要时直接跑一遍 ASR 看识别出什么语言/内容。相关系数 <0.5 即判定「这条音轨与主题无关，必须丢弃」。
   - **做法**：只取视频画面流，音轨一律用用户指定/下载的那份 mp3，按第 34 行的补音轨流程 mux 回去。

46. **字库缺字是「静默失败」，渲染卡片前必须过 `scripts/fontcheck.py`（师父 2026-09-26 明令）**：师父原话——「字库缺字就换一个字库」。PIL 渲染缺字**不抛异常、不告警**，只是画出空白，成品上看是「字凭空消失」，极易漏过自检。**生成任何卡片/字幕前，一律先用 `fontcheck.py` 校验待渲染全文，缺字就自动换字库**。
    - 判据（实测校准，**勿改**）：字形 mask `bbox is None` 或墨迹像素数 `< 4` → 缺字。
    - ★ **绝不能用「宽高阈值」判据**：`—`(em dash U+2014) 在 40px 下高度只有 4px，会被误判成缺字，导致所有字库都被否决而误报「无可用字库」。
    - ★ **空白字符跳过**：空格/换行/制表墨迹天然为 0；但全角空格 U+3000 是首行缩进基准，要单独校验 `getlength() >= 10`。
    - 实测案例：`/System/Library/Fonts/Supplemental/Songti.ttc` 的 **index=0 缺「霑」(U+9711)**，index=1~7 全部正常。卡片脚本若写死 `index=0`，简介卡与歌名卡里的「黄霑」会整字消失。
    - 用法：`from fontcheck import pick_font, ensure_font`；或命令行 `python fontcheck.py --file intro.txt`，`--font <路径> --index <n>` 可单检某组合。
    - 建议在卡片脚本里**硬校验**（缺字直接 raise 而不是继续渲染），例如 `ensure_font(text, size, tag='简介卡')`。

47. **缺字修复后要用「模板匹配」证明它真的画出来了（可复核）**：单独把该字渲染成紧凑 bbox 模板（按 `np.where(T)` 裁掉空白边），在卡片/成品帧的橙色 mask 里滑动求最大重叠。把匹配到的坐标减去 overlay 偏移，应与该字在卡片 PNG 里的坐标一致。硬证据还有：**缺字版该行右边界 = 正常版右边界 − 一个字宽**。仅靠「肉眼觉得没问题」不算验收。

48. **同曲做竖屏版时，必须重新裁切底片、重新生成卡片和 ASS**：不能直接用横屏的 `video_full.mp4`、`intro2.png`、`title2.png`、`lyrics_canting.ass` 凑合竖屏。核心要点：
    - **底片从原视频 0s 开始裁，长度 = 总音频时长**（如 248.28s），不能从 T1 开始裁——否则卡头两段（0~T1）没有素材，而正片段从 T1 裁到末尾又只剩 `总长−T1`，三段 concat 总长度会短 39.5s，成品尾部被迫冻结/黑屏。
    - **竖屏尺寸优先 1080×1920（9:16）**，从 1080p 或更高原源 `scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1` 居中裁切，不用模糊背景填充。
    - **卡片按竖屏分辨率重渲染**：竖屏宽度变窄（1080 vs 1280）、高度变高（1920 vs 720），字号、行高、卡片宽高、圆角、底板 alpha 都要重新算；卡片位置重新布局（简介卡 y≈330、歌名卡 y≈660）。
    - **ASS 必须重新生成**：PlayResX/PlayResY = 1080×1920，字号按竖屏宽度取 72px（约 H/26.7），MarginV=150，歌词行重新测宽防溢出。
    - **验收**：确认三段总帧数 ≈ 时长×帧率（5959 帧@24fps），且尾段长度 = 总长 − T1；差分定位卡片覆盖区间；模板匹配关键缺字；音频相关系数 ≈ 0.999。

### 模式 E：相声/台词类视频（竖屏，字幕需语义校对 + 自适应字号）

**适用**：脱口秀、相声、小品、演讲等「以台词为主、不是歌曲」的内容。核心是**字幕必须经过语义校对**，且**烧录时永不溢出屏幕宽度**。

**整条工作流**：
1. 下载最佳画质视频：`yt-dlp -f "bv*[height<=1080]+ba/b" -o "x.%(ext)s" <url>`
2. 抽 16k 单声道音频：`ffmpeg -i x.mkv -vn -ac 1 -ar 16000 audio.wav`
3. Whisper 中文识别（small 起步，台词密集可上 medium）：
   `whisper audio.wav --model small --language Chinese --word_timestamps True --output_format json --output_dir .`
4. **语义校对（关键，禁止直接用 ASR 文本）**：读 `qzliao_sc.json` 全文（繁→简用 zhconv），
   按整体意思逐句修订——修同音错字（如「巩汉林/冯斯托罗夫斯基/头悬梁锥刺股/舍不得孩子套不着狼」）、
   合并被切碎的片段、补回缺失标点。产出**校对版 SRT**（可分句、按原时间轴按比例分配时长）。
5. **自适应字号 + 超宽折行**：`scripts/fit_subtitles.py --srt qzliao.srt --out qzliao.ass`
   - 用 PIL 以真实字体（Songti.ttc）逐行测宽，从基准字号(46px)向下逐级尝试；字幕底边距视频底边 **50px**（脚本默认 `MARGIN_BOTTOM=50`，即 ASS `MarginV=50`）；
   - **若原视频自带烧录字幕**：改用 `--margin-bottom <原字幕距底边距离>`，并把 ASS 的 `BackColour` 改为不透明（alpha=00），必要时在 `subtitles` 前先加 `drawbox` 全宽条盖住原字幕；
   - 一句话超过视频宽度时**先缩小字号**；降到最小字号(24px)仍放不下就**拆成多行**；
   - 输出 ASS（PlayRes=视频像素，WrapStyle=2 兜底），**保证每行 ≤ 屏幕宽度**。
6. 竖屏合成（原视频按比例放大 + 居中裁剪填满，禁止模糊背景）→ 中间版 `liao_9x16_nosub.mp4`；再烧 `qzliao.ass`：
   `ffmpeg ... -vf "subtitles=qzliao.ass:fontsdir=/System/Library/Fonts/Supplemental" ...`

**子脚本**：`scripts/fit_subtitles.py`（SRT→不溢出 ASS，自适应字号 + 折行）、`scripts/burn_subtitles.py`（通用烧录）。

**坑补充**：
20. **字幕不能直接用 ASR 文本**：台词类识别错字多（谐音、断句碎），必须按「整体意思」人工校对后再出 SRT，否则满屏错别字。
21. **自适应字号的测量要匹配渲染字体**：用 PIL `ImageFont.truetype(Songti.ttc, size, index=0)` 测宽，
    与 libass `FontName=Songti SC` 用同一字体，并加 `SCALE_SAFE=0.96` 安全系数防度量偏差导致溢出。
22. **ASS 里用 `{\fsN}` 行内控制字号、`\N` 折行**：这样每句可独立选字号，比全局固定字号更稳。
23. **中文无手写体时回退 Songti SC**（`/System/Library/Fonts/Supplemental/Songti.ttc` idx0 常规 / idx1 粗体）。

### 模式 F：歌手/歌曲简短介绍叠加（开头滚动简介）

**场景**：成品 MTV 需要在开头几秒（默认 5s）叠加一段歌手/歌曲简短介绍，且文字必须**滚动但不超出视频画面**。

**模式**：
- `--mode band`（默认）：简介以半透明暗色面板形式出现在画面底部，文字在面板内垂直滚动。
- `--mode fullscreen`：整屏半透明暗色底 + 文字在整屏内垂直滚动，**首帧即可见**，5s 后淡出。适合「从第一帧开始、整屏滚动」的需求。

**实现**（`scripts/intro_overlay.py`）：
1. 生成一张**高度可变、宽度贴合画面**的透明文字图（PIL 按像素宽度自动折行）。
2. 在目标区域（底部 band 或整屏）生成半透明暗色底，尺寸固定等于画面/面板范围，因此不会超出画面。
3. 把文字图叠加到底上，通过 `overlay` 的 `y` 表达式让文字在区域内**垂直滚动**；画布边界就是画面边界，ffmpeg 自动裁剪，文字**绝对不会超出视频画面**。
4. 开头 `duration` 秒显示并滚动，之后淡出，剩余视频保持不变。

**用法**：
```
# band 模式（底部面板滚动，适合视频开头已有画面）
python3 scripts/intro_overlay.py \
    --video Westlife_MyLove_横屏.mp4 \
    --text-file intro.txt \
    --out Westlife_MyLove_横屏_简介.mp4 \
    --duration 5 --font "Songti SC" --font-size 26 --mode band --band-ratio 0.32 --dim 0.5

# fullscreen 模式（整屏滚动，首帧即显示文字，适合原视频开头为黑屏/需先展示介绍）
python3 scripts/intro_overlay.py \
    --video Westlife_MyLove_横屏.mp4 \
    --text-file intro.txt \
    --out Westlife_MyLove_横屏_简介.mp4 \
    --duration 5 --font "Songti SC" --font-size 26 --mode fullscreen --dim 0.5
```

参数：
- `--video`：已成品的 MTV（含字幕+歌名卡均可）。
- `--text` / `--text-file`：简介文字（二选一）。
- `--duration`：简介显示秒数（默认 5）。
- `--font`：字体名。中文介绍默认 `Songti SC`；西文介绍可选手写体 `Snell Roundhand` / `Bradley Hand`。
- `--font-size`：字号（默认 32）。
- `--mode`：`band`（默认）或 `fullscreen`。
- `--band-ratio`：band 模式下底部面板占画面高度比例（默认 0.30）。
- `--dim`：暗色底不透明度 0–1（默认 0.5）。
- `--fade`：淡入淡出秒数（band 默认 0.6；fullscreen 强制 0，保证首帧可见）。

**重要约束**：
- 该脚本为**后处理脚本**：对已完成的 MTV 添加简介。若成品中央已有歌名卡：
  - `band` 模式下简介面板位于底部，可能与居中歌名卡轻微重叠；可通过 `--band-ratio` 减小高度或 `--font-size` 缩小字号来缓解。
  - `fullscreen` 模式下开头几秒歌名卡会被整屏暗底+文字覆盖，歌名卡将在简介淡出后照常显示。
- 如果视频长度短于 `duration`，脚本会自动把 `duration` 裁剪到视频长度。
- 只输出视频轨道（overlay 后重新编码），音频会从原视频完整保留。

**示例（Westlife - My Love，fullscreen）**：
```
# intro.txt
西城男孩（Westlife）是1998年7月成立于爱尔兰斯莱戈郡的男子演唱组合，由奇恩·伊根（Kian Egan）、马克·菲海利（Mark Feehily）、尚恩·菲南（Shane Filan）、尼基·柏恩（Nicky Byrne）四名成员组成。其创始成员还有布莱恩·麦克法登（Bryan McFadden），该五人阵容一直持续到2004年布莱恩离队。1999年4月发行首支单曲《Swear It Again》，一举登上英国单曲榜冠军；2000年单曲《My Love》登顶英国单曲榜，追平披头士乐队的连续夺冠纪录。

python3 scripts/intro_overlay.py \
    --video ~/ClawData/WorkBuddy/mtv/Westlife_MyLove_横屏.mp4 \
    --text-file intro.txt \
    --out ~/ClawData/WorkBuddy/mtv/Westlife_MyLove_横屏_简介.mp4 \
    --duration 5 --font "Songti SC" --font-size 26 --mode fullscreen --dim 0.5
```

**收尾动作（必须）**：简介叠加完成后，**把简介原文（intro.txt / `--text` / `--text-file` 的内容）原样打印到聊天里**，方便用户直接核对文字、复制留存。即使视频已把简介烧录进画面，也应在文字渠道同步输出一遍原文——用户常需要纯文本版（如本次 Vanessa Williams《Save The Best For Last》成品交付后，即把简介文字打印出来核对）。

## 示例（用户给定）
> 歌曲：Whitney Houston - I Will Always Love You
> 视频元素：Dolly Parton 生平介绍的视频
> 产出：MTV（默认跟随素材分辨率，亦可指定如 1080p/4K），**底部手写体白字 + 半透明灰挡板字幕（ASR 精确时间）** + **中央手写体歌名 32px（5s 后淡出）**

```
python3 mtv.py --song "I Will Always Love You" --artist "Whitney Houston" --theme "Dolly Parton"
```

运行中会打印两个绝对路径：
```
[stage1] 已生成（含音乐、无字幕）：/…/mtv/.tmp/mtv_intermediate.mp4
[stage4] 已完成（含字幕+歌名）：/…/mtv/I_Will_Always_Love_You.mp4
```

## 模式 E：多段视频拼接 + 换歌 + 统一画幅
当用户给出**多段视频 URL**并要求「接上 / 拼接」，再指定另一首音频时：

1. **分别下载**所有视频片段， probing 分辨率/时长/帧率。
2. **统一画幅预处理**：每段进入 concat 前必须同分辨率、同 SAR、同 FPS、同 pix_fmt。示例（竖屏 9:16）：
   ```
   [0:v]scale=720:1200:force_original_aspect_ratio=increase,crop=720:1200,setsar=1,fps=30,format=yuv420p[v0];
   [1:v]scale=720:1200:force_original_aspect_ratio=increase,crop=720:1200,setsar=1,fps=30,format=yuv420p[v1];
   [v0][v1]concat=n=2:v=1:a=0[cat];
   ```
3. **注意源片内部遮幅**：4:3 容器里可能还套一层 16:9 黑边。先用 `cropdetect` 测出实际内容区，先 `crop` 掉内部黑边，再 cover 到 9:16；否则成品中间会留黑条。
4. **换歌 + 烧字幕**：在 concat 后的 `[cat]` 上接 `subtitles=...` 和 title card overlay；audio 用独立 WAV/MP3 输入，`-shortest` 让视频跟随音频长度收尾。
5. **时长不匹配**：拼接后视频常比音频长，直接用 `-shortest` 裁到音频结束即可。

## 注意事项
- 素材用于个人自测，按用户要求可直接使用下载的歌曲与视频。
- ASR 在纯音乐上识别文本会失真（Whisper 主要面向语音），但**时间边界**通常较准；这是该方案的核心取舍——用 ASR 时间 + 官方歌词文本，规避识别错误。
- 若主题搜不到图片，会补占位图并提示，不中断流程。
- 中文歌词在无手写体中文字体时回退到 Songti/Hiragino。

## 补充坑（2026-11-07 从长期记忆迁移，避免重复维护）

> 以下技巧原散落在长期记忆，现统一归位到本 Skill。删除长期记忆中的 MTV 段时以本段为准。

### 1. `overlay=...:shortest=1` 叠加静态 PNG 会截断输出成 1 帧
静态 PNG 只有 1 帧，`shortest=1` 让输出长度被 PNG 的 1 帧限制，整段 head 变黑/0.08s。→ 叠加静态图时**绝不加 `shortest=1`**，交给定长视频流决定长度。

### 2. 官方 LRC 优先 + htdemucs_ft 人声轨验证法（无 ASR / 粤语等 ASR 失效时首选）
- **优先找官方 LRC 作为时间轴真源**：若已有精确到字的 `.lrc`（如 37 条时间戳），直接用 LRC 生成 SRT 时间轴，比 ASR/DTW 更稳、无累积漂移。LRC 秒级时间与 `htdemucs_ft` 人声轨实测起唱沿偏差可控制在 ±0.2s 内。
- **用 htdemucs_ft 人声轨验证关键边界**：对开头、间奏、长间奏后的第一句做能量包络（50ms/帧，300-3000Hz 频段占比），确认 LRC 时间戳处确实出现人声跃变，避免把间奏残留误判为人声。
- **警惕人声分离残留**：`htdemucs` 标准版间奏区残留伴奏可达 -15dB，会被误判为人声；`htdemucs_ft` 质量更高，但仍需频段分析。
- **LRC 与歌词文本对齐**：LRC 里的括号间奏提示和 U+00A0 不换行空格需归一化；字差异（如「即/既」「做/作」）应主动指出并保留原词，不擅自统一。
- **跨间奏句的显示策略**：LRC 标准行为会让句子悬挂到间奏结束，起点对齐人声但显示过久。MTV 成品若需观感更好，应额外加淡出；若严格按 LRC 原样，需在报告中明确说明保留。
- **SRT→ASS 时间格式**：SRT 毫秒（`,620`）→ ASS 厘秒（`.62`），`cc = ms//10`；WrapStyle=2 防超宽，BorderStyle=3 + BackColour 半透明黑底框提升可读性。
- **首句被拆成两行导致对齐失败/叠字**：若歌词首句被拆成多行（如 `Midnight` / `Not a sound...`），ASR 对孤立短词常对齐失败（0 时长），转换时又被迫与下一句合并成双行块，字幕起点被推后且叠字。→ 把首句**合并成一行**再对齐（单行、无合并）。
- **多证据交叉验证人声起点（师父二次纠正）**：没有放之四海皆准的「人声轨一定更准」。工作流：① 按用户要求的主轨对齐，或同时跑「原混音 + 人声轨」双轴；② demucs 人声轨仅用于**交叉验证人声起点**和检测间奏；③ 对两句以上大偏差（|mix−voc|>2s）用 **Whisper 独立识别 / 人声能量包络** 仲裁；④ 最终字幕每句都须跑「人声能量验收」：该句起点处 demucs 人声轨 RMS 必须 ≥45dB 且落在 voiced 段，否则修正。

### 3. 跨源 MTV 最简 ffmpeg 命令（音频 A + 视频 B 从某偏移起，铺满整首）
若视频 B 已是目标画幅（如 1920×1080 16:9），无需缩放裁切，直接：
`ffmpeg -ss 15 -i 视频B -i 音频A -map 0:v -map 1:a -shortest -c:v libx264 -c:a aac 输出`
`-ss 15` 让视频从 15s 起与歌曲 0s 对齐，`-shortest` 令视频跟随音频长度收尾（视频须长于 15s+歌长）。无需 concat/filter_complex。视频短于音频时用 `-stream_loop -1` 循环输入并 `-t <音频秒数>` 截断。

### 4. overlay 表达式变量坑：`tw/th` 是 drawtext 专用，overlay 里用 `w/h`
overlay 的变量是 `w/h`（overlay_w/overlay_h），`tw/th` 是 drawtext 专用（text_w/text_h），在 overlay 里用 `tw` 必报 `Undefined constant ... in 'tw)/2'`。→ 用 `w/h`（如 `x=(W-w)/2`），带 `t` 的滚动表达式加单引号（如 `y='H-h-10-H*t/9'`，overlay 逐帧求值）；保险起见也可直接写字面像素坐标。

### 5. 低分辨率 4:3 源转 16:9 横屏
源只有 480×360 时，先 `scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,setsar=1` 放大裁切成 16:9（画面会糊，但源画质已决定上限），再叠加卡头/字幕。

---

## 模式 G：竖屏 + 彩色手写体歌词字幕 MTV（2026-11-08 新增）

**适用**：已有横屏 MV，要 ① 人脸跟随 + 防抖剪成 720×1000 竖屏，② 重新烧彩色手写体歌词字幕。
配合 `face-track-vertical-mtv` skill：它出「无字幕竖屏中间版 + 防抖轨迹」，本 skill 出字幕层。
完整实战记录见 `references/vertical_mtv_notes.md`。

### 新增脚本（均为新增，未改动任何原有脚本）

| 脚本 | 作用 |
|---|---|
| `scripts/build_ass_handwriting.py` | 手写体 / 彩色 ASS 生成器。字体名、字体文件、主色、画幅、字号、底边距全参数化；默认横屏 1920×1080 / 72px / 白字 / `MarginV=50`，与原规范一致 |
| `scripts/make_cards_vertical.py` | 竖屏 720×1000 片头双卡 PNG（简介滚动卡 + 手写体歌名卡） |
| `references/vertical_mtv_notes.md` | 下载 → 歌词对齐 → 字幕 → 卡片 → 防抖裁剪 → 渲染 → 验收全链路与坑 |

### 硬性规范（沿用本 skill，别回退）

- `Alignment=2` 底部居中、`BorderStyle=4` + `BackColour=&H80808080` 半透明灰挡板、黑描边、
  白字（或指定彩色）、`SCALE_SAFE=0.96`、`MARGIN_X=40`、ASS 时间戳 2 位小数。
- **逐行 PIL 测宽 → 超宽缩字号 → 按英文词折行，永不超宽**；竖屏最多 2 行。
- ASS 颜色是 `&HAABBGGRR`（**BGR 序**）：白 `&H00FFFFFF`、橘 `#FF8C00` = `&H00008CFF`。
- 片头卡只画文字区圆角半透明暗底 `(0,0,0,165)`，**不加 fade、不压暗全画面**；
  卡头必须短于首句人声（实测 9.54s → 双卡共 8.9s）。
- 字体缺字先过 `scripts/fontcheck.py`；烧录先做 14s 小样目视，再跑全片。

### 竖屏橘色字幕命令

```bash
PY=/usr/local/bin/python3
SK=~/.workbuddy/skills/mtv-maker
$PY $SK/scripts/build_ass_handwriting.py --srt 歌词.srt --out lyrics.ass \
    --video-w 720 --video-h 1000 --font-size 44 --margin-bottom 60 \
    --color '&H00008CFF'
$PY $SK/scripts/make_cards_vertical.py --outdir /path/工作目录
```

竖屏 44px 是手工标定：副歌句刚好一行、最长句两行（38 句中 25 条单行 / 13 条双行），
安全宽 `(720-80)*0.96 = 614px`。

### 模式 G 新增已知坑

6. **`fit_subtitles.py` 把 `Fontname` 写死 `Songti SC`**：手写体/彩色字幕用不了 → 用
   `build_ass_handwriting.py`，不要改原脚本（保持旧流程兼容）。
7. **`verify_delivery.py` 帧差验证卡住**：两轮都写同名 `f1.raw/f2.raw` 却没 `-y`，第二轮停在
   `Overwrite? [y/N]` → 用 `yes | python3 scripts/verify_delivery.py ...` 绕过，并给全新 `--tmp`。
8. **homebrew 精简版 ffmpeg 没有 libass**（`ass/subtitles/drawtext` 全无）→ 用
   `pip install --user imageio-ffmpeg` 提供的静态全功能版，
   `ass=xxx.ass:fontsdir=/System/Library/Fonts/Supplemental`。
9. **歌曲 MV 别单跑 Whisper**：电影对白 + 混音会让它漏掉整段 Verse（实测漏 7 句）→
   用 `stable-ts` 把官方歌词逐句强制对齐到原混音，再用局部 Whisper medium + demucs 人声能量交叉验证。
10. **60fps 素材**：人脸跟踪 `--max-step` 减半、防抖用 `face-track-vertical-mtv` 的 `F60` 预设 +
    `--half-cut 24`、编码用其 `encode_native.py` 原分辨率直裁（默认编码器会 0.5x→2x 糊化）。

---

## 模式 H：双语字幕竖屏 MTV（外语+中文，2026-11-22 新增，Windows 本机实战）

**适用**：外语歌曲 MV 做竖屏双语 MTV（上行外语白字 + 下行中文彩色手写体），视频以**横条叠加到背景 PNG**方式呈现（与模式 G 的"人脸跟随填满竖屏"不同，不用 face-track）。

**完整实战案例**：松原美纪《Stay With Me》(Club Mix)，YouTube `QNYT9wVwQ8A`，1920×1080/30fps/343s。成品 `D:/DiskD/video/MTV/StayWithMe_松原美纪_竖屏720x1000_日中双语.mp4`。全程脚本在 `tmp/stay/`：`stay_asr2.py`(日语ASR) → `build_bilingual.py`(双语ASS) → `sub_probe.py`(单帧测试) → `render_full.py`(全片渲染)。本机 ffmpeg/ffprobe 在 `C:/Users/zhuxi/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-8.1.1-full_build/bin/`。

### 布局（背景横条法，720×1000）
- 背景 PNG（如 `青色竖屏背景_720x1000_亮暖金行楷.png`）：顶部金色标题 y40–110、底部 DVD 标志 y820–950 都保留，中间青色空白 y560–820 放双语字幕。
- 视频画面：**默认 A 模式（完整画面、不裁剪）**。`scale=720:-2:flags=lanczos,setsar=1,fps=30` → `overlay=(ow-iw)/2:200`；16:9 源自然得到 720×405，恰好落在 y=200–605。若源不是 16:9，按宽度等比缩放后整帧居中，宁可上下留青色背景，也**不要 crop**；只有师父明确说「人脸跟踪裁剪 / 指定区域裁剪」才改 B/C 模式。
- 叠加静态背景 PNG **不要加 `shortest=1`**（见补充坑 1），用 `-loop 1 -i BG` + `-t <歌长>` 定长。

### 日语 ASR（Club Mix / 伴奏强，默认 VAD 会误滤人声）
- faster-whisper 必须：`vad_filter=False`、`condition_on_previous_text=False`（防幻觉循环）、`initial_prompt` 塞标准歌词。
- `medium` 模型文件损坏报 `File model.bin is incomplete` → 改用已缓存完整的 `small`（日语识别够用，桂 word timestamps）。
- 先解码音频验波形（RMS/dBFS/分段）确认不是静音，再排查 ASR。
- ASR 出 38 段骨架覆盖全曲，个别同音错字（夢→昨夜、趣味→しみ）用标准歌词纠正；段0 把 intro 与第一句合并时，用**词级时间戳**拆开（intro 0–4.2s、`私は私 貴方は貴方と` 20.74–27.52s）。

### 片头歌曲信息卡（2026-11-22 新增，两次返工后定稿）
- **内容**：歌名、演唱、发行年代、词曲作者，全部橘色手写体（`Zhi Mang Xing`，`&H00008CFF`）。
- **顺序与字号**（师父最终要求，务必照此）：从上到下 = 歌名(80px，`TITLE` 样式) → 演唱＋发行年代(50) → 作词(50) → 作曲(50)，作曲**不拆行**（实测 50 号整行宽 618px < 640 安全宽）。
- **起止时间**：从 `0:00:00.00` 就开始一起显示（"歌名卡从头一起打印出来"），`End` = 第一条歌词开始时间 - 0.05s。
- **定位必须用 `\an8`（顶对齐）+ `\pos(x,y)`**，不要用 `Alignment=2` + MarginV 堆叠：底部对齐的多个同时事件会**从下往上、按事件序逆序**排列，歌名会被排到最下面（2026-11-22 真实翻车）。顶对齐时 `\pos` 的 y 是**行框顶**，墨迹顶 = y + 字体上行偏移。
- **间距目标（师父定的标准）**：歌名墨迹底 → 演唱墨迹顶 = **50px**；演唱→作词、作词→作曲 = **各 30px**。⚠️ 间距指**墨迹到墨迹**，不是 `\pos` 坐标差值，也不能拿坐标差当间距（曾算出"48px"实际只有 30px 空隙、且三处间距 30/90/10 全不一致）。
- **两遍标定法（唯一可靠做法）**：
  1. 先用 `\an8\pos(360,100/300/500/700)` 渲染一张标定帧，用 numpy 求出每行的 `offset = 墨迹顶 - pos_y` 与墨迹高 `h`；
  2. 再按目标间距递推：`ink_top[i+1] = ink_top[i] + h[i] + gap`，反算 `pos_y = ink_top - offset`；
  3. 渲染验收帧，用 numpy 量出真实 `gap_above`，差 1–3px 就微调 `pos_y` 一次；±1px 属抗锯齿抖动，不必再追。
  4. 720×1000 背景实测（2026-12-15 numpy 复测，以 `青色竖屏背景_720x1000_亮暖金行楷.png` 为准）：顶部标题 y56–111；底部 DVD 标志框 y834–869、小字 y893–924、最底图标 y942–951 → 中间可用区 **y115–832**，信息卡墨迹底必须 ≤832。
  5. **4:3 源 + 5 行信息卡**（2026-12-15《没有你，我活不下去》实战）：完整画面若拉满 720 宽会高 540（y115–655），下方放不下 5 行卡（墨迹约 305px）。做法：视频改 **528×396**（x=96,y=115，等比不裁剪），卡从 y523 起：`\an8\pos(360,512)`歌名80px → `615` → `674` → `733` → `792`，实测墨迹 523–571 / 622–651 / 682–709 / 740–769 / 800–827，gap 50/30/30/30。
  6. 长人名：`演唱：AA、BB　发行年代：2026` 50px 实测 899px > 720，**必须拆两行**（演唱一行、发行年代一行），别缩字号。
  ```
  Dialogue: 0,0:00:00.00,0:00:31.88,TITLE,,0,0,0,,{\an8\pos(360,570)\fsp6}梦中人
  Dialogue: 0,0:00:00.00,0:00:31.88,CN,,0,0,0,,{\an8\pos(360,669)}演唱：王菲　发行年代：1994
  Dialogue: 0,0:00:00.00,0:00:31.88,CN,,0,0,0,,{\an8\pos(360,728)}作词：周礼茂
  Dialogue: 0,0:00:00.00,0:00:31.88,CN,,0,0,0,,{\an8\pos(360,785)}作曲：Dolores O'Riordan/Noel Hogan
  ```
- **致命坑：改 ASS 不要重写整个文件**。2026-11-22 用 heredoc 只写入 4 条信息卡事件，覆盖掉了 33 条歌词事件，成品**完全没有歌词字幕**却还交付了。正确做法：在原有完整 ASS 上**只替换那 4 行**（Python 读全文 → 按 `startswith('Dialogue:')` 定位前 4 条 → 原位替换），改完 `grep -c "^Dialogue:"` 复核条数（本例应为 4 + 33 = 37）。
- **手写体空格不坑**：PIL `getmask(c).getbbox() is None` 对空格返回空是**误报**（空格无笔画），libass 渲染空格正常，英文人名照写空格。真正要查的是汉字/假名/特殊符号（间隔号・等）缺字形。
- **验证**：numpy 提取橘色像素（`r>200 & 100<g<180 & b<80`）→ 按行聚成横带 → 打印每带 `top/bottom/h/gap_above`，一次看清"顺序对不对 + 间距对不对 + 有没有和标志重叠"。

### 双语 ASS 字幕（两种字体同文件）
- 日语行：`Yu Gothic`（含假名汉字），44 号白字，保留描边 `Outline=2`（青底上白字需描边才清晰）。
- 中文行：`Zhi Mang Xing` 手写体，50 号原生金色，**无描边无修饰** `Outline=0, Shadow=0`。
- 颜色是 `&HAABBGGRR`（**BGR 序**）；金色取自背景标题：PIL 采样标题像素 RGB(255,212,121)=#FFD479 → 反写 `&H0079D4FF`。橘色 `#FF8C00` = `&H00008CFF`。
- **字号统一，一行放不下就 `\N` 硬换行成两行，绝不缩字号**（师父明确要求字号一致）。用 PIL `ImageFont.getlength()` 找最佳中点拆分，安全宽 `SAFE_W=640`。
- 每句结束时间延长到下一句起点 -0.05s（间奏期字幕保持显示，不一闪而过）。
- 垂直定位：`Alignment=2` 底对齐，`MarginV` 越小越靠下；中文 `MarginV=225`、日语 `MarginV=280`。字号变大后位置要重测，可用 numpy 检测文字像素中心对齐目标区域。

### 字体三大坑（今日核心，务必遵守）
11. **手写体缺日文假名**：中文手写体 `ZhongWenShouXie.ttf`（Zhi Mang Xing）缺大量假名/日文汉字（グ、ジャ、コーヒー…），日语用它显示成方块 → 日语必须用 `Yu Gothic`/`Noto Sans CJK JP` 等日文字体。用 PIL `font.getmask(c).getbbox() is None` 逐字测缺字，别凭猜。
12. **ASS `Fontname` 必须写字体内名，不是文件名**：`ZhongWenShouXie.ttf` 的内名是 `Zhi Mang Xing`。用 fontTools 读 `name` 表 nameID 1/4/6 确认。写文件名会回退默认印刷体（曾误判为"手写体没生效"）。
13. **同一 ASS 两种字体必须同目录 + fontsdir**：把两个字体文件（手写体 ttf + YuGothM.ttc）都复制到工作目录，`fontsdir` 指向该目录；libass 不自动扫 cwd，也不跨多个目录找字体。Windows 盘符冒号要转义并整段单引号包裹：`fontsdir='d\:/DiskD/ClawData/WorkBuddy/tmp/stay'`。

### 渲染（音频绝不能丢）
- `-filter_complex ...[vout]` 后必须 `-map "[vout]" -map 0:a:0`；**只写 `-map "[v]"` 会静默丢音频**（曾在片头标题叠加步丢失整条音轨，师父连续反馈"没声音"）。
- 音频 `-c:a aac -b:a 192k -ar 48000 -ac 2`，加 `-movflags +faststart`。
- **音频验证不能只看流清单**：有流≠有声音。必须 `-vn -ac 1 -ar 16000` 解码成 WAV，用 numpy 测 RMS/dBFS/非零占比/分段 RMS（正常约 -18dBFS、100% 非零）。若玩家仍报无声，换新文件名 + faststart 绕开预览缓存（目录里相似备份文件易点错，如 `_无音频.bak.mp4`）。

### 单帧验证坑
14. **烧字幕单帧测试必须 output seek**：`-ss` 放 `-i` 之后、输出之前（`-i V -vf subtitles -ss 45 -frames:v 1`）。用 input seek（`-ss 45 -i V`）会导致字幕 PTS 错位、一直卡在第一句，误判时间轴错误。
15. **`drawbox` + `subtitles` 同链静默失败**：拆成两个独立 ffmpeg 进程（先画框出中间文件，再烧字幕）；且 libass 的 ASS Drawing 画黑框不可靠，用 `drawbox` 或 PIL 图层。

### 验收
多时间点抽帧拼图（如 45/130/290s）目视：双语内容随时间切换、上下行不重叠、标题/标志完整、竖屏画幅；再验音频波形与流清单。每次改动先备份旧成品（`cp 成品 成品_旧特征.bak.mp4`）再覆盖。

