---
name: pdf-image-ocr
description: 扫描版/纯图片 PDF 的全流程处理：检测无文本层、并行 OCR、逐页回原扫描图精校、四轮独立审计防漏（三重OCR共识/段落覆盖/专名聚类/标点结构）、按 PDF 页号切章、生成勘误表与拿不准清单、TTS 有声书、文字音频同页网站、原书插页提取、webmgr 强制覆盖上传与校验。触发词："OCR 这些 PDF"、"把扫描版 PDF 转成文字"、"提取图片 PDF 的文本"、"检查哪些 PDF 是纯图片"、"校对扫描书"、"扫描书做有声书"、"全文再扫一遍"、"还有没有漏改"、"标点校对"。适用于 Windows 便携 tesseract 与 macOS pdftoppm+tesseract 两套工具链。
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

### 多轮独立审计（防"已修完"错觉——血的教训）
**绝对不要宣布"全书精校完成"就收工。** 实测一本 230 页书，逐句精校后又连扫 4 轮，每轮都查出成批漏改。根因：任何单一查法都有盲区（两处错成同一个字、整段乱码、图注混入、书名号被认成括号）。正确做法是**每轮换一种独立查法，直到连续两轮无高置信发现**。四轮查法（脚本见 `scripts/audit_rounds/`）：

1. **轮1 三重 OCR 共识 + 语言打分**：每页跑 ≥3 种 PSM（psm3/psm6/psm11），对齐后取"多套一致且与底本不同"的异字候选，再用全书汉字/二元组/三元组频率打分排序（`alt_score - cur_score`），高分者回原图。工具：`consensus_scan.py` + `score_candidates.py`。
   - 注意 tesseract 会把"拳"系统性认成"源/产/学/举"，这类"高频错认"不能反向改。
2. **轮2 段落级覆盖审计**：正文按自然段切分，逐段在三套页 OCR 里做 shingles 覆盖评分 + 模糊定位 + 段内对齐，覆盖分低的段落 = 整句错/整段乱码/图注混入/漏句。**这是唯一能抓"整段级"漏改的查法**。工具：`para_audit.py` + `rank_para_consensus.py`。
   - 表格/标题/诗歌天然低分是假阳性，需人工甄别。
3. **轮3 专名/术语一致性聚类**：抽取书名号《》、"第X式"动作名、3-4gram，找"高频词只差一个字的低频变体"（如 倒卷肱→倒卷及、王宗岳→王宗时、陈清平→陈消平）。**专抓共识盲区：OCR 把两处错成同一个字时共识查不出**。工具：`name_audit.py`。
   - n-gram 聚类噪声极大（几千组），只作候选池，必须逐条回原图裁决。
4. **轮4 句级通顺 + 标点结构**：扫描书名号被 OCR 成 `（X》`/`《X）`/`《X？`/`（X）`、引号/书名号/括号配对异常、拉丁/符号噪声、半截句（分句尾虚词）。工具：`sentence_audit.py` + `focus.py`。

**裁定与修订纪律（每轮都遵守）**：
- 原图字形清晰一律照原书保留（哪怕别扭、与通行说法/史实不符）；只改有原图铁证或已确认规律处。拿不准的列"待确认清单"，附原图让用户裁决，不擅改。
- **整段重建优先于单字替换**：图号/PSM 噪声混进正文时，按原图把整句整段恢复，不要只抠单字。
- **书名号规范化只改明确书名实体**（`（X》/《X）/《X？`→`《X》`）；`（详见《九要论》第六论）`这类"括注嵌套书名"是正确写法，不可误改。
- **每轮先备份**：`{底本目录}_backup_round{N}/`，用脚本逐章 `copy2`，再改。
- **每轮结束做机械复查**：异常拉丁/符号 0 处、已知错字模式 0 命中（保留项单独说明为何保留）。
- 结论措辞：只说"本轮未发现高置信漏改"，**永远不说"绝对零漏"**。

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
- **覆盖上传不能按 size 跳过**：同名同大小也可能是旧内容（尤其音频改稿后大小巧合）；**等长替换（如"旺→蜡"单字改、书名号（）↔《》等长）size 完全不变，按 size 跳过会静默留旧稿**。强制逐项传，不依赖任何 size/MD5 短路；成功后拉 list 比对远端 size。精校多轮修订后，务必用 force-upload 脚本把每一轮变更的 HTML/音频全部重传一遍。
- 密码密文只在运行时内存解密，**绝不回显明文、绝不写文件**。
- 校验：webmgr 静态服务**忽略 Range 头**（请求 `bytes=0-65535` 会返回整文件），比对线上音频必须整文件下载比 MD5。HTTP 200 + `Content-Type: image/jpeg` + MD5 一致才算通过。
- 上传脚本模板：`scripts/upload_and_verify.py`。

## Gotchas 汇总
- **"上一轮说已完成"是最危险的错觉**：用户反复要求"全文再扫一遍"通常真有漏改。每次都要换新查法独立复核，不要复用上一轮的脚本和候选。
- **书名号 OCR 系统性损坏**：`（X》`、`《X）`、`《X？`、`（X）`几乎都是书名号误识，按书名实体规范化为《X》安全；但"（详见《九要论》第六论）""（见《XX》）"是括注套书名，属正确写法别动。
- **专名"照原书"而非"照常识"**：原书"王宗时"（非王宗岳）、"各抱为好的名称"（别扭但原书如此）、"棚捋挤按"（非通行"掤捋"）、"忽领架"（非"忽雷架"）——字形清晰就保留，不要按通行说法/史实纠字。
- **整段乱码优先整段重建**：图注/PSM 噪声混进正文（如"入4，从人）国二图38汪归ss"）时单字替换无效，必须渲染原页按图重排整段。
- **原图页码 ≠ 底本行号**：定位 PDF 页要用页级 OCR grep 关键词，别拿底本行号直接 `pdftoppm -f`（会报 "first page can not be after last page"）。
- Bash `sleep > ~120s` 会被工具超时杀掉——长任务用后台任务等完成通知，不要长 sleep 轮询。
- `cd /d` 是 cmd.exe 语法，git bash 用 `cd "D:/path"`；sandbox 里 Bash 不能调 PowerShell，用专用工具。
- tmux/nohup 在某些 sandbox 会失效，用受管后台任务。
- 每阶段产物都写完整绝对路径，交付时给出可访问 URL 和本地目录。
- 不要让中间稿只躺在 `/tmp`：定稿后复制到项目目录或 Git 仓库。
