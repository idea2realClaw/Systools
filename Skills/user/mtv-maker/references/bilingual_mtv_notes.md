# 双语字幕竖屏 MTV 实战笔记（2026-11-22，Windows 本机）

素材：YouTube《Miki Matsubara - Stay With Me (Club Mix)》，ID `QNYT9wVwQ8A`，
1920×1080 / 30fps / 343s，真实演唱画面（打鼓+演唱）。
成品：`D:/DiskD/video/MTV/StayWithMe_松原美纪_竖屏720x1000_日中双语.mp4`
（720×1000 / 30fps / 343s / 40MB，音频 aac 48k 双声道）。

配合 SKILL.md「模式 H」使用。工作目录 `D:/DiskD/ClawData/WorkBuddy/tmp/stay/`。

> ⚠️ 画面处理默认改为 **A 模式（完整画面、不裁剪）**：`scale=720:-2` 后整帧叠到背景上。
> 只有师父明确说「人脸跟踪裁剪 / 指定区域裁剪」时才改回 `scale=720:405:force_original_aspect_ratio=increase,crop=720:405`。
> 需求里出现「用这张背景图做竖屏 MTV」而没说裁剪时，一律先问或直接按 A 处理，不再默认裁剪。

---

## 0. 环境路径（本机 Windows）

```bash
FF=C:/Users/zhuxi/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-8.1.1-full_build/bin/ffmpeg.exe
FFP=...同目录/ffprobe.exe
PY=D:/.venvx64/Scripts/python.exe          # 有 faster-whisper / PIL / numpy
YTD=C:/Users/zhuxi/.workbuddy/binaries/python/versions/3.12.8-x64/Scripts/yt-dlp.exe
```

下载：`"$YTD" --js-runtimes node --no-update -f "bv*[height<=1080]+ba/b" --merge-output-format mp4 -o "out/%(title)s.%(ext)s" "<url>"`

---

## 1. 日语 ASR（伴奏强的 Club Mix）

`stay_asr2.py` 关键参数（默认 VAD 会把人声滤到只剩 1 段 "To you"）：

```python
from faster_whisper import WhisperModel
model = WhisperModel("small", device="cpu", compute_type="int8")  # medium 文件损坏用 small
segs, info = model.transcribe(
    "audio.wav", language="ja", vad_filter=False,
    condition_on_previous_text=False,
    initial_prompt="Stay with me 私貴方グレイジャケット見覚コーヒーしみ 真夜中ドア叩 帰泣 季節 口ぐせ 瞬間抱 忘 大事 恋愛 違 冬 離 心 振返 淋 レコード針 メロディ 暖",
    word_timestamps=True,
)
```

- 先 `ffmpeg -i V -vn -ac 1 -ar 16000 audio.wav` 再用 numpy 验波形，确认不是静音。
- ASR 结果存 `asr_ja2.json`：`[{"s":起,"e":止,"text":...,"words":[{"s","e","w"}]}]`。
- 标准歌词对照表 `STD`（按 ASR 段索引）用 Genius 日语原词 + 微信日语歌翻译中文对照纠正同音错字。
- 段0 合并了 intro 和第一句 → 用词级时间戳拆：`0-4.2s "To you..."`、`20.74-27.52s "私は私 貴方は貴方と"`。

## 2. 双语 ASS 生成（build_bilingual.py）

两行样式（同文件、两种字体）：

```python
JP_FS, CN_FS = 44, 50
FONTS_DIR = r"D:/DiskD/ClawData/WorkBuddy/tmp/stay"  # 两字体都复制到这里
# 样式行（ASS 颜色 BGR 序 &HAABBGGRR）:
# JP: Yu Gothic 白字 + 描边（青底白字需描边）
"Style: JP,Yu Gothic,44,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,2,20,20,280,1"
# CN: Zhi Mang Xing 手写体 原生金色 #FFD479=&H0079D4FF 无描边无阴影
"Style: CN,Zhi Mang Xing,50,&H0079D4FF,&H0079D4FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,2,20,20,225,1"
```

- 金色取值：`PIL` 采样背景标题亮金像素中位 RGB(255,212,121)=#FFD479 → BGR 反写 `&H0079D4FF`。
- 折行：PIL `ImageFont.getlength()` 找最佳中点，`SAFE_W=640`，超宽用 `\N` 硬换行，字号不变。
- 结束时间延长：每句 `e = min(下一句s - 0.05, 原e + 8)`。
- 字体准备（关键）：

```bash
cp tmp/tds_asr/ZhongWenShouXie.ttf tmp/stay/    # 内名 Zhi Mang Xing
cp C:/Windows/Fonts/YuGothM.ttc tmp/stay/
# fontsdir 指向 stay 目录，Windows 盘符冒号转义 + 单引号包裹：
FONTS = "d\\:/DiskD/ClawData/WorkBuddy/tmp/stay"
```

## 3. 单帧测试（sub_probe.py，必须 output seek）

```python
fc = ("[0:v]scale=720:-2:flags=lanczos,setsar=1[vid];"   # A 模式：整帧保留，不裁剪
      "[1:v][vid]overlay=0:150[base];"
      "[base]subtitles=bilingual.ass:fontsdir='" + FONTS + "'[out]")
# -ss 放输入后、输出前 = output seek（input seek 会 PTS 错位卡第一句）
subprocess.run([FF,"-v","error","-i",V,"-loop","1","-i",BG,
                "-filter_complex",fc,"-map","[out]","-ss",str(t),
                "-frames:v","1","-y",out])
```

## 4. 全片渲染（render_full.py）

```python
fc = ("[0:v]scale=720:-2:flags=lanczos,setsar=1,fps=30[vid];"  # A 模式：整帧保留，不裁剪
      "[1:v][vid]overlay=0:150[base];"
      "[base]subtitles=bilingual.ass:fontsdir='" + FONTS + "',format=yuv420p[vout]")
cmd = [FF,"-v","error","-stats","-i",V,"-loop","1","-i",BG,
       "-filter_complex",fc,
       "-map","[vout]","-map","0:a:0",          # ← 两个 map 缺一不可！只写 [vout] 会丢音频
       "-c:v","libx264","-crf","20","-preset","medium",
       "-c:a","aac","-b:a","192k","-ar","48000","-ac","2",
       "-t","343","-movflags","+faststart","-y",OUT]
```

## 5. 验收（每次改动先备份旧成品再覆盖）

```bash
cp OUT OUT_旧特征.bak.mp4
# 流清单：ffprobe 确认 1 视频 + 1 音频
# 音频波形（有流≠有声）:
ffmpeg -v error -i OUT -vn -ac 1 -ar 16000 -t 30 -y chk.wav
python -c "import wave,numpy as np; w=wave.open('chk.wav'); d=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(float); print('dBFS',20*np.log10(np.sqrt((d**2).mean())/32768+1e-10),'非零%',(d!=0).mean()*100)"
# 多时间点抽帧拼图目视双语切换/不重叠/标题标志完整
```

正常音频约 -18dBFS、100% 非零。

---

## 6. 迭代记录（师父逐条微调，供理解偏好）

| 轮次 | 需求 | 实现 |
|---|---|---|
| V1→V2 | 视频下移50px、日语下移50px、中文字体与日语一样 | overlay 150→200；JP MarginV 320→270；中文改 Yu Gothic（后来证明不对，师父要的是手写体）|
| V3 | 中文要橙色手写体 | 中文回 Zhi Mang Xing + 橙 #FF8C00；两字体同目录 + fontsdir |
| V4 | 中文也用44号、日语上移10px | CN_FS 44；JP MarginV 270→280 |
| V5 | 换背景图 | 只改 render/sub_probe 的 BG 路径，布局不用动 |
| V6 | 中文有黑边看不清、改50号、原生金色无修饰 | 中文 Outline=0 Shadow=0；CN_FS 50；色改 #FFD479 |

**经验**：师父对字幕字号/颜色/位置/字体逐项精调，改动频繁 → 每次改动先备份，单帧确认再跑全片，避免反复全片渲染。
