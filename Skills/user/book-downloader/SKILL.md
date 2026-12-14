---
name: book-downloader
description: 书籍下载和PDF转TXT/OCR工具。当用户需要下载图书、搜索电子书、下载PDF、将PDF转换为TXT文本（含扫描件OCR），或校对 OCR 识别文本时使用此Skill。支持通过 Anna's Archive Mirror Index API 动态发现可用镜像，从Z-Library、Anna's Archive、Project Gutenberg、鸠摩搜索等图书库搜索和下载中英文书籍，并支持智能校对功能。
---

# 书籍下载 Skill v5（2026-12-14）

> v5 重大升级：**动态镜像发现**。不再硬编码会失效的域名，改为调用
> Anna's Archive Mirror Index 公开 API（`/api/mirrors`）实时获取
> Anna's Archive / Z-Library / LibGen / Sci-Hub 的在线镜像，按可用率+
> 响应时间排序。API 失败自动降级到本地缓存 → 内置列表。

## 功能概述

| 步骤 | 功能 | 说明 |
|------|------|------|
| 0 | **动态镜像发现**（v5） | API 实时拉取可用镜像，彻底解决"镜像都不可达" |
| 1 | 搜索书籍 | Z-Library（推荐）、Project Gutenberg、鸠摩搜索 |
| 2 | 下载书籍 | 自动识别格式（PDF/EPUB/TXT），保存到 `~/Downloads/books/` |
| 3 | PDF 转 TXT | **智能双路径**：文字版直接提取，扫描件自动 OCR |
| 4 | **智能校对** | 通过 LLM 重写 OCR 文本，纠正错字乱码，生成通顺文字 |

## EPUB 提取 + 批量中译（v5.1 新增）

英文 EPUB（`archive.org` 扫描转文本版）可一键提取并批量翻译：

```bash
# 1. 提取英文纯文本（去 Page N 标记与 OCR 噪声）
python3 scripts/epub_extract.py The_Secret_EN.epub -o The_Secret_EN.txt

# 2. 配置翻译后端（OpenAI 兼容端点，key 走环境变量不写死）
export LLM_API_KEY="你的key"
export LLM_BASE_URL="https://api.siliconflow.cn/v1"   # 或 deepseek / openai
export LLM_MODEL="Qwen/Qwen3-8B"

# 3. 先试译 5 段验证质量，再跑全书
python3 scripts/translate_book.py The_Secret_EN.txt -o 中文.txt --limit 5
python3 scripts/translate_book.py The_Secret_EN.txt -o 中文.txt --resume
```

`translate_book.py` 按 ~1200 字符分段，支持断点续传（中途失败不重头）。
默认端点硅基流动，可通过 `LLM_BASE_URL` / `LLM_MODEL` 切到 DeepSeek / OpenAI。

**本地 Ollama（零费用、全离线）**——本机已装 `qwen3:8b`，实测可用：

```bash
export LLM_BASE_URL="http://127.0.0.1:11434/v1"
export LLM_MODEL="qwen3:8b"
export LLM_API_KEY="ollama"        # 本地占位即可
```

实测速度：约 30 秒/段（M1 Pro 8B），全书 310 段约 2-3 小时。
Ollama `/v1` 端点已把思考内容分离到 `reasoning_content`，脚本只读 `content`；
另内置 `＜think＞...＜/think＞` 清理以兼容 LM Studio 等其他本地端点。

> **版权提醒**：翻译产物仅限个人阅读学习，请勿公开发布或再分发。

## 动态镜像发现（v5 核心）

镜像域名经常失效，v5 由 `scripts/mirror_index.py` 统一管理：

```bash
# 查看 API 实时发现的可用镜像（首选入口）
python3 scripts/mirror_index.py --list
python3 scripts/mirror_index.py --project zlibrary --primary
python3 scripts/mirror_index.py --project annas_archive --list

# 本机实测连通性（API 说 up 不代表你所在网络可达）
python3 scripts/mirror_index.py --verify

# 强制刷新缓存
python3 scripts/mirror_index.py --refresh
```

或在主脚本里：

```bash
python3 run.py --list-mirrors
python3 run.py --list-mirrors --mirror-project annas_archive
```

**降级链（任一级失败自动下一级）**：
1. 实时 API `https://annas-archive.info/api/mirrors`
2. 本地缓存 `~/.cache/book-downloader/mirrors.json`（TTL 30 分钟，过期也可降级使用）
3. 内置兜底列表（域名会过期，需定期更新）

**排序规则**：在线优先 → 官方镜像优先 → 可用率降序 → 响应时间升序。

**运行时配置**（全部可用环境变量覆盖，符合"禁止硬编码"规范）：

| 环境变量 | 作用 | 默认值 |
|----------|------|--------|
| `BOOK_MIRROR_API` | Mirror Index 服务地址 | `https://annas-archive.info` |
| `BOOK_MIRROR_CACHE` | 缓存文件路径 | `~/.cache/book-downloader/mirrors.json` |
| `BOOK_MIRROR_CACHE_TTL` | 缓存有效期(秒) | `1800` |

**重要现实**：镜像 API 只能告诉你哪些域名"活着"，但 Anna's Archive 搜索页有
DDOS-GUARD、Z-Library 有 DiamWall/登录墙/反爬，会出现"域名 up 但搜不到书"。
此时按后文"备用抓取通道"处理，别反复重试同一个镜像。

## 依赖安装

```bash
# 核心（必须）
pip3 install pymupdf requests

# Z-Library SPA 搜索（必须，Playwright 动态页面）
pip3 install playwright
playwright install chromium          # 首次运行前必须执行一次

# OCR（扫描件需要）
brew install tesseract tesseract-lang poppler
pip3 install pytesseract pdf2image

# 校对（需要 LLM API Key）
# 设置环境变量或使用参数 -k 传入
export OPENAI_API_KEY=sk-xxx
```

## 使用方法

### 一键完成（搜索 → 下载 → 转 TXT）

```bash
python3 ~/.workbuddy/skills/book-downloader/scripts/run.py "书名"
```

### 分步操作

```bash
# 仅搜索
python3 run.py "太极拳" --search-only

# 下载搜索结果的第N本（从0开始）
python3 run.py --download-only --index 1

# 直接将本地 PDF 转 TXT
python3 run.py --pdf ~/Downloads/book.pdf

# PDF 转 TXT（扫描件自动 OCR）
python3 run.py --pdf ~/Downloads/book.pdf --method ocr --ocr-lang chi_sim+eng
```

### 指定搜索源

| 参数 | 搜索源 | 说明 |
|------|--------|------|
| `--source zlib` | **Z-Library** | 收录最全（默认），约 1500 万册 |
| `--source gutenberg` | Project Gutenberg | 公版书，约 7 万册 |
| `--source jiumo` | 鸠摩搜索 | 国内资源 |
| `--source all` | 全部 | 较慢 |

## 命令行参数

| 参数 | 说明 |
|------|------|
| `query` | 搜索关键词（中文或英文） |
| `--search-only, -s` | 仅搜索，不下载 |
| `--download-only, -d` | 仅下载，使用上次搜索结果 |
| `--index, -i` | 选择第几本书（从0开始，默认0） |
| `--output-dir, -o` | 下载目录（默认 ~/Downloads/books） |
| `--lang, -l` | 语言筛选 |
| `--source` | 搜索源（默认 zlib） |
| `--pdf` | 指定 PDF 文件直接转 TXT |

## PDF 转 TXT 参数

| 参数 | 说明 |
|------|------|
| `--method auto` | **智能**（默认）：文字页直提，图片页自动 OCR |
| `--method pymupdf` | 仅直提文字（快速，不含 OCR） |
| `--method ocr` | 全量 OCR（适合纯扫描件，速度慢） |
| `--start, --end` | 指定页码范围 |
| `--ocr-lang chi_sim+eng` | OCR 语言（中文+英文） |
| `--ocr-dpi 200` | OCR 渲染清晰度（默认200，越高越清晰） |

## 输出位置

- **下载目录**: `~/Downloads/books/`
- **搜索结果缓存**: `/tmp/book_search_results.json`
- **TXT 文件**: 与 PDF 同目录

## 经验总结（2026-04-04）

### Z-Library SPA 技术要点

**关键发现**：Z-Library 使用 Web Components（Svelte/Vue），书籍数据渲染在 `<Z-BOOKCARD>` 自定义元素中，**无法通过普通 HTTP 请求获取，必须使用 Playwright**。

**搜索流程**：
1. Playwright 打开搜索页 `https://zh.z-lib.fm/s/关键词`
2. 等待 SPA 加载（6秒）
3. 用 `document.querySelectorAll('z-bookcard')` 提取数据
4. 从 `href` 属性获取书籍详情页路径 `/book/xxxxx/title.html`

**下载链接提取**：通过 HTTP 访问书籍详情页，直接从 HTML 中匹配 `href="/dl/xxxxx"`。

### 镜像可用性（2026-12-14 更新，以上海本机实测）

旧版记录的 `zh.z-lib.fm` / `zh.z-lib.gs` 已失效，**不要再硬编码**。
现在统一用 `mirror_index.py` 从 API 实时获取。当时 API 返回的在线镜像：

| 项目 | 镜像 | API 状态 |
|------|------|----------|
| Z-Library | z-lib.sk / z-lib.id | ✅ up（本机 `z-lib.id` 搜索页可打开但内容空，`z-lib.sk` 有 DiamWall） |
| Anna's Archive | annas-archive.gd / .pk / .gl | ✅ up（本机 HTTP 200，但搜索页被 DDOS-GUARD 拦截） |

> 结论：**镜像发现靠 API（可靠），搜索下载仍受各站反爬影响（不稳定）**。
> 域名可达 ≠ 能搜到书。这是 v5 必须理解的边界。

### 备用抓取通道（2026-12-01 实测，Z-Library 失效时走这条）

Z-Library 有反爬与登录墙，实测常出现「页面能打开但 `z-bookcard` 一个都取不到」的空结果。此时不要死磕，改用在线阅读站抓全文：

| 站点 | 状态 | 说明 |
|------|------|------|
| `mybook285.com`（梦远书城） | ✅ 全本可用 | 正文在 `<article class="article-content">` 的 `<p>` 里；**429 限流严重**，必须串行 + 每章间隔 1.2s + 遇 429 退避 8/16s |
| `wenxue100.com` | ❌ 不可用 | 每章只放前 500 字（付费墙），抓下来是残章 |
| Anna's Archive | ❌ 不可达 | 香港网络环境 DNS NXDOMAIN |

梦远书城的通用抓法（目录 + 正文两段）：
1. 取目录页，正则 `/zhuanji/\d+/\d+\.html` 拿章节链接（同站不同书 `\d+` 段会变）；
2. 逐章抓正文，`<p>` 抽段后 `html.unescape` + 空白归一；
3. 按目录顺序拼接，正则 `={60}\n(.+?)\n={60}` 之类分隔符标章节，方便后续按章切片。

> 注意：这类站点多承载受版权作品。抓到的全文**仅供个人阅读/创作参考，不得再分发或公开**；能给正版入口就给正版入口，公版书优先 Project Gutenberg / archive.org / 维基文库。

### OCR 扫描件处理

- 智能判断：每页文字 < 50 字符 → 触发 OCR
- 中文识别：需要 `tesseract-lang` 包含 `chi_sim`（简体中文）
- 高清扫描件：建议 `--ocr-dpi 300` 提高识别准确率
- **重要**：必须执行 `playwright install chromium` 才能启用 Z-Library 搜索

## 经验教训

| 时间 | 教训 |
|------|------|
| 2026-04-04 | Anna's Archive 在香港网络完全不可达（DNS NXDOMAIN） |
| 2026-04-04 | Z-Library 是 SPA 页面（`<Z-BOOKCARD>` Web Component），**必须用 Playwright 搜索**，普通 HTTP 请求无法提取书籍列表 |
| 2026-04-04 | 下载链接在书籍详情页 HTML 中，用正则 `href="/dl/xxx"` 可直接提取（无需 Playwright） |
| 2026-04-04 | 很多 PDF 是扫描图片，PyMuPDF 文字提取为空（0字符），OCR 智能回退正常工作 |
| 2026-04-04 | Tesseract 中文识别需要 `chi_sim` 语言包，否则 OCR 输出乱码 |
| 2026-04-04 | 校对脚本 proofread.py 按页面分块（~3500字），避免 LLM 单次输入过长 |
| 2026-04-04 | 校对 LLM 调用温度 0.3，保持忠实原文不过度创意发挥 |
| 2026-12-01 | **脚本原写死 `p.firefox.launch`**，macOS 只装了 Chromium 时直接报错；已改为 `p.chromium.launch(headless=True)`，并在 `new_page()` 加 `ignore_https_errors=True` 才能过镜像证书错误 |
| 2026-12-01 | `playwright install chromium` 末段可能报缓存锁清理失败，但浏览器本体已装好，可先跑 `p.chromium.launch()` 验证，不要重复安装 |
| 2026-12-01 | Z-Library 镜像常「打得开、搜不到」，`z-bookcard` 为空即视为反爬命中，转备用通道（见上节）别反复重试 |
| 2026-12-01 | 抓全本前先抽一章验字数：单章只有几百字基本是付费墙残章，别等全书抓完才发现 |

## 示例操作

```bash
# 1. 下载《武当赵堡太极拳大全》第2版（Z-Library）
python3 run.py "武当赵堡太极拳大全"

# 2. 下载公版书（Project Gutenberg）
python3 run.py "Meditations" --source gutenberg

# 3. 搜索但不下
python3 run.py "Python 编程" --search-only

# 4. PDF 直接转 TXT（自动判断是否需要 OCR）
python3 run.py --pdf ~/Downloads/book.pdf

# 5. 扫描件 PDF 全量 OCR
python3 run.py --pdf ~/Downloads/scan.pdf --method ocr --ocr-dpi 300

# 6. 仅转第 1-100 页
python3 run.py --pdf ~/Downloads/book.pdf --start 1 --end 100

### 智能校对（新增 v4）

校对功能通过 LLM 自动纠正 OCR 识别错误、修复乱码、润色语句，使文字通顺准确。

**先决条件**：设置 `OPENAI_API_KEY` 环境变量（或通过参数传入）。

```bash
# 方式1：通过 run.py 调用（自动找文件）
python3 run.py --proofread ~/Downloads/books/武当赵堡太极拳大全.txt

# 方式2：直接调用校对脚本
python3 ~/.workbuddy/skills/book-downloader/scripts/proofread.py ~/Downloads/book.txt

# 指定输出文件名
python3 run.py --proofread ~/Downloads/book.txt -o ~/Downloads/校对版.txt

# 指定模型（默认 gpt-4o-mini）
python3 run.py --proofread ~/Downloads/book.txt --proofread-model gpt-4o

# 预览模式（只处理第一块）
python3 run.py --proofread ~/Downloads/book.txt --proofread-dry-run

# 自定义 API 端点（如硅基流动）
OPENAI_BASE_URL=https://api.siliconflow.cn/v1 \
OPENAI_API_KEY=xxx \
python3 proofread.py ~/Downloads/book.txt
```

**校对工作原理**：
1. 按页面边界将文本分成 ~3500 字符的块
2. 每块交给 LLM 重写（纠正 OCR 错误、润色语句、保留专有名词）
3. 合并所有块输出到 `xxx_校对版.txt`

