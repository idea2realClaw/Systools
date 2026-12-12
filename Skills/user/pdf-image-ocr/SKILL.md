---
name: pdf-image-ocr
description: 扫描版/纯图片 PDF 的全流程处理：检测无文本层、并行 OCR、逐页回原扫描图精校、按 PDF 页号切章、生成勘误表与拿不准清单、TTS 有声书、文字音频同页网站、原书插页提取、webmgr 覆盖上传与校验。触发词："OCR 这些 PDF"、"把扫描版 PDF 转成文字"、"提取图片 PDF 的文本"、"检查哪些 PDF 是纯图片"、"校对扫描书"、"扫描书做有声书"。适用于 Windows 便携 tesseract 与 macOS pdftoppm+tesseract 两套工具链。
---

# 扫描书 OCR → 精校 → 有声书架 全流程

把无文本层的扫描版 PDF 变成**可复核的精校文本**，并可选地做成**文字 + 音频同页的网站**、配齐**原书封面插图**、覆盖上传到 webmgr。核心原则只有一条：**原书扫描图是唯一真源**。

## 何时使用
- 批量找出某目录里的纯图片 PDF，OCR 成文本。
- 中文竖排/横排扫描书识别（含竖排自动判别）。
- 对已有 OCR 稿"错误太多"要求逐页精校、找其他版本对比。
- 把校对好的书做成有声书（TTS）、带自动续播的书架网页、上传后台。

## 阶段 0： detect — 找纯图片 PDF
- `pdftotext -q file.pdf -` 提取字符数 `< 100` 判为纯图片。**不要用 `pypdf.extract_text`**，大扫描 PDF 会卡死。
- Windows 环境用 PortableGit 自带的 `pdftotext.exe`；macOS 用 homebrew poppler。
- 跳过 macOS `._` 资源叉文件。

## 阶段 1： OCR — 全书识别
两条工具链，按系统选：

### A. Windows 便携方案（无管理员权限）
1. 下载官方 UB Mannheim `tesseract-ocr-w64-setup.exe`（用 `urllib.request`，curl 在 sandbox 里可能写不了临时目录）。
2. 7-Zip 解压得到 `tesseract.exe` + `tessdata/`；补 `chi_sim.traineddata`、`chi_sim_vert.traineddata`、`eng`、`osd`。`winget install tesseract` 不可靠。
3. 渲染用 `pypdfium2`（`pip install pypdfium2 pillow` 直接装，别用 `-g`）。**关键性能坑**：按页面自身 point 尺寸算 scale，让输出最长边 ≤ `MAX_SIDE≈2400`，`scale=min(DPI/72, MAX_SIDE/max(w,h))`；固定 `scale=300/72` 会把海报页渲染成 6809×10000 巨型位图。
4. 横竖排判定：只对**第 1 页**分别跑 `chi_sim+eng` 和 `chi_sim_vert+eng`，汉字数多者用于全书；不要逐页双 OCR。
5. `ProcessPoolExecutor`，workers≈`min(CPU-2, 10)`；主进程只在最后整本写一次 `.txt`，避免中途出现半成品。
6. 现成脚本：`scripts/ocr_image_pdfs.py`。

### B. macOS 方案（pdftoppm + stdin 管道）
macOS 的 tesseract **读文件路径会失败**，必须把 PNG bytes 走 stdin 传给 `tesseract stdin stdout -l chi_sim --psm 6`。
```python
r = subprocess.run(['pdftoppm','-f',str(p),'-l',str(p),'-r','240','-png','-singlefile',PDF,prefix], capture_output=True)
im = Image.open(png).convert('L')
crop = im.crop((int(w*0.05),int(h*0.06),int(w*0.96),int(h*0.92)))
crop = crop.resize((crop.width*2, crop.height*2))
buf = io.BytesIO(); crop.save(buf, format='PNG')
t = subprocess.run(['tesseract','stdin','stdout','-l','chi_sim','--psm','6'], input=buf.getvalue(), capture_output=True)
```
- 灰度 + 裁掉页边 + 放大 2x 显著提升差扫描识别率。
- 4 进程并行全书 500+ 页约 8 分钟；断点续跑：目标 `.txt` 已存在且非空就跳过。
- 现成脚本：`scripts/ocr_macos_pipeline.py`（通用参数化，支持页码范围/断点续跑）。

## 阶段 2： 精校 — 原图优先（最重要）
**唯一标准 = 原书扫描图。** OCR 只是候选，绝不是真值。两套 OCR（旧 TXT + 新 OCR）不一致处重点核对原图。

### 必须遵守的裁定
1. **逐页看原图**：`pdftoppm -f N -l N -r 220 -png -singlefile book.pdf /tmp/page` → 用 ViewImage 逐字核对。模糊字裁剪放大再看。
2. **凡原图字形清晰，一律照原书保留**，哪怕看着别扭、与史实/通行说法/常见译名不符。典型：沪淞抗战（非淞沪）、察冀政务委员会、人单影只、那怕、何泽惠、新郎信、3.6 亿多万亩、Faibank 与 Fairbank 两种拼法并存——全部照抄。
3. **只有图片确实模糊辨不清字形的**，才列为"待确认"，附原图请用户判断。禁止因为"读着别扭/史实上应该"就改原书字。
4. **确定性错误直接改**（字形与原图不符）；语义存疑但字形清晰的保留并记入"拿不准清单"。
5. **每章三件套**：精校正文 `NN_proof.txt`（段落 `\n\n` 分隔）、`NN_勘误.md`（表格 # | OCR底本(错) | 精校后(对)）、`NN_拿不准.md`（页码/原句/疑问/候选）。没有就拿不准写"无"。

### 结构清洗高频坑
- **切章绝不用 `^第X章` 正则**：页眉"第一章 RARE 5"与真章首同形（真章首可能是"第 一 章"字间带空格），正则会把正文起点定位到页眉，**每章开头整页丢失**。用 PDF 页号定位章起点（`STARTS=[...]`）。
- 页眉清理要覆盖：纯页码、`页码 书名`、`第X章 章名 页码`、行首粘连的页眉、跨页粘连形式。
- 脚注常混进正文（形如 `@ 根据XX回忆...`），删除；表格被 OCR 压成一段，按原图重排；节标题（第一节…）被吞掉，按原图补回；段落按原图自然段重排。
- 复核脚本：`scripts/verify_proof.py`（检查文件齐全、字数/段落、残留错字、脚注残留、三件套交付）。

## 阶段 3： TTS — 有声书
- `edge-tts -f chunk.txt -v zh-CN-YunjianNeural --rate=-5% --write-media out.mp3`，按 1200 字分句切块，`ffmpeg -f concat -safe 0` 合并，8 并发。
- **全量重录必须隔离分片缓存目录**：沿用旧 chunks 会静默复用旧文本音频，新稿听起来还是旧的。输出目录也用新的，完成后逐章比对新旧大小确认全部不同。
- 章标题行改写成口播句式（`第一章，宗教家庭。`）；无汉字纯符号行跳过；句尾补句号避免朗读断句怪异。
- 重录完成后重建站点时，**旧音频是硬链接，先 `unlink(dst)` 再 link/copy**，否则 copyfile 会写回旧 inode，线上还是旧音频。

## 阶段 4： 建站 — 文字与音频同页
- 25 个分章页 + `full.html` 完整单文件版 + `index.html` 目录/书架卡。
- 自动续播：分章页 `<audio data-next="002/index.html">` + `ended` 事件跳转；完整版 `ended` 触发下一首 `play()` 并 `scrollIntoView`，带可关闭勾选框。
- 文字必须来自精校底本，重建后用脚本逐段校验 HTML 中是否包含每段 `html.escape(para)`，缺失 0 段才算过。
- 建站脚本模板：`scripts/build_book_site.py`（参数化书名/章名/底本目录/音频目录/模板样式）。

## 阶段 5： 插页 — 封面与照片
- 用 `pdfimages -list book.pdf` 找候选：彩色 rgb 页、JPEG 大图页（>150KB）通常是照片插页；正文多为 jbig2 小图。
- 提取：`pdftoppm -f N -l N -r 200 -jpeg -jpegopt quality=88 -singlefile book.pdf images/plate-N`。拼缩略图用 ViewImage 确认内容后再决定收录哪些页。
- **图注必须回原图逐字核对**：OCR 对图注噪声极大（人名尤甚），不能直接抄 OCR。
- 网页里放缩略图网格，`<a href="images/xx.jpg" target="_blank">` 点击看大图；图注写概要，具体说明以原图为准。

## 阶段 6： 上传与校验（webmgr）
- 登录 `/webui/api/webmgr/login` → Bearer token；上传 `/webui/api/webmgr/upload?path=...&name=...`（POST body 为文件 bytes），自动建目录。
- **覆盖上传不能按 size 跳过**：同名同大小也可能是旧内容（尤其音频改稿后大小巧合）；强制逐项传，成功后拉 list 比对远端 size。
- 密码密文只在运行时内存解密，**绝不回显明文、绝不写文件**。
- 校验：webmgr 静态服务**忽略 Range 头**（请求 `bytes=0-65535` 会返回整文件），比对线上音频必须整文件下载比 MD5。HTTP 200 + `Content-Type: image/jpeg` + MD5 一致才算通过。
- 上传脚本模板：`scripts/upload_and_verify.py`。

## Gotchas 汇总
- Bash `sleep > ~120s` 会被工具超时杀掉——长任务用后台任务等完成通知，不要长 sleep 轮询。
- `cd /d` 是 cmd.exe 语法，git bash 用 `cd "D:/path"`；sandbox 里 Bash 不能调 PowerShell，用专用工具。
- tmux/nohup 在某些 sandbox 会失效，用受管后台任务。
- 每阶段产物都写完整绝对路径，交付时给出可访问 URL 和本地目录。
- 不要让中间稿只躺在 `/tmp`：定稿后复制到项目目录或 Git 仓库。
