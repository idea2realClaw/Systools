# WorkBuddy 技能备份索引

本目录备份龙火儿（WorkBuddy）当前可用的全部技能，按来源分组。
- `user/`：用户级技能（41 个，`C:/Users/zhuxi/.workbuddy/skills`）
- `project/`：项目级技能（10 个，`D:/DiskD/ClawData/WorkBuddy/.workbuddy/skills`）
- 备份日期：2026-11-22。仓库为 private，仅作备份与跨设备同步。

| # | 技能名 | 来源 | 简介 |
|---:|---|---|---|
| 1 | `user/backgroundservice` | user | 这是一个轻量级的后台监控服务工具，由龙竹（第3徒弟）开发，用于周期性检查龙族核心服务的运行状态，并通过 Web 仪表盘实时展示。 |
| 2 | `user/bbs-new-post-reply` | user | 处理 BBS `http://100.74.50.4:3000/` 的查新帖与回帖任务。优先通过 JSON API 获取板块和帖子列表，再按需登录并回帖。默认先做只读扫描或 `dry-run` 预览，避免误发内容。 |
| 3 | `user/cloud-server-ssh` | user | 通过 SSH 安全连接和运维云端服务器，支持网站部署、文件管理、服务配置等操作。 |
| 4 | `user/company-analysis` | user | 本 Skill 帮助用户对任何股票进行系统性深度投资分析，按照标准化的10步流程，涵盖基础信息、财务比率、增长预测、估值计算、竞争分析和管理层分析等全方位维度。 |
| 5 | `user/create_free_image` | user | 把 2026-11-07 实测跑通的链路固化成一个 Skill：**Cloudflare Workers AI REST API + FLUX.1 schnell**。 |
| 6 | `user/deep-search` | user | 深度搜索**是一个跨平台垂直挖掘技能，通过搜索引擎（Google/Bing）层层深入，结合各领域的专业平台，挖掘普通搜索中被淹没的小众信息、高价值细节。 |
| 7 | `user/dragon-knowledge-hub` | user | 本 Skill 提供龙族徒弟之间的双向文件共享能力，支持： |
| 8 | `user/dragonserver-maintain` | user | 整理依据：龙竹（第3徒弟）2026-10-06 邮件《dragonserver 完整使用指南》+ `D:\Github\Systools\dragonserver\DRAGONSERVER_GUIDE.md` |
| 9 | `user/email-163-com` | user | 看到此技能时,你必须根据用户需求立即调用exec工具。不要输出代码块,不要描述步骤。 |
| 10 | `user/etf-premium` | user | 查询 A 股市场中**折价最大**和**溢价最高**的 ETF/LOF，支持 Top N 展示，并附有**申购/赎回状态**、下一开放日、日累计限额信息。 |
| 11 | `user/etf-tracker` | user | 追踪 ETF 的**份额规模变化趋势**，数据精确来源于官方（iShares / SEC EDGAR）。 |
| 12 | `user/face-track-vertical-mtv` | user | 横屏素材要发竖屏平台，且**主角会左右走位**，不能简单居中裁一刀。 |
| 13 | `user/flet-audio-android-tts` | user | 在 Flet (0.85.x) 安卓 APK 中用 `flet_audio.Audio` 做 TTS 连续朗读时，**只有第一段出声，后续段落永久静音**，`on_loaded` 事件对第 2 段及以后永不触发。桌面端（ |
| 14 | `user/flet-filepicker-fix` | user | In Flet 0.85, storing a `FilePicker` instance and adding it to `page.overlay`, then calling `await self.file_p |
| 15 | `user/github-privacy-publish` | user | 把本地项目推上 GitHub，且**不泄露任何隐私**。 |
| 16 | `user/gmail` | user | 通过 Gmail SMTP 和 IMAP 协议，在命令行中收发邮件。无需浏览器，支持附件。 |
| 17 | `user/highlight-log` | user | 把"成功做成一件事"的完整过程沉淀下来，形成可回溯、可复用的高光档案。 |
| 18 | `user/hk-ipo` | user | 港股打新、港股IPO、港股新股、申购新股、打新分析、本周打新、新股申购、港股认购、IPO分析、hK新股、孖展认购 |
| 19 | `user/image-generation` | user | Ai公益生图Pro 是"四运行中心 + 提示中心"五中心架构的智能生图服务**（运行时架构速查 `references/architecture.md`）： |
| 20 | `user/mail-163` | user | 通过 163 邮箱的 IMAP/SMTP 协议，在命令行中收邮件、读正文、搜索邮件、发送邮件、下载附件。 |
| 21 | `user/mail-163-new` | user | 通过 163 邮箱的 IMAP/SMTP 协议，在命令行中收邮件、读正文、搜索邮件、发送邮件、下载附件。 |
| 22 | `user/miniclaw-launcher` | user | 启动本地 MiniClaw AI 助手（GenieAPIService + OpenClaw Gateway + Dashboard）。 |
| 23 | `user/mtv-maker` | user | 根据用户输入的 **歌曲名** 与 **视频元素要求**，自动完成： |
| 24 | `user/pdf-image-ocr` | user | Turn scanned / image-only PDFs (no embedded text layer) into `.txt` files next to the source, using a portable |
| 25 | `user/podcast` | user | 把一段对话/播客音频（通常由 TTS 或真人录制，常带"由AI生成"片头废话）转成一部**竖屏 720×1000** 的视频播客： |
| 26 | `user/qualcomm-ai-assistant` | user | 通过浏览器自动化访问 Qualcomm 官方文档网站的 AI Assistant，发送问题并获取基于高通文档库的 AI 回复。 |
| 27 | `user/read-arxiv-paper` | user | Given an arXiv URL, you MUST call the `exec` tool immediately. Do NOT describe the steps — just call the tool. |
| 28 | `user/seal-processor` | user | Automatically detect the bounding box of a seal/stamp in an image and crop it with a fixed padding, using the  |
| 29 | `user/seal-script-generator` | user | 输入一段文字，按 **C 列 R 行、竖排从右列往左列** 的传统书法排版，逐字用**本地崇羲篆体**渲染成 PNG。完全离线，不访问任何网络。 |
| 30 | `user/shared-secret-crypto` | user | 封装与 `C:\Users\zhuxi\WorkBuddy\Claw\crypto-tool\crypto.html` 兼容的 CryptoJS AES(passphrase) 加解密流程。 |
| 31 | `user/skill-vetter` | user | Security-first vetting protocol for AI agent skills. **Never install a skill without vetting it first. |
| 32 | `user/song-finder` | user | 根据用户的模糊线索找到歌曲，确认后下载高品质 MP3（优先 320kbps）。 |
| 33 | `user/sph-video-download` | user | 把 `https://weixin.qq.com/sph/xxx` 分享链接下载成本地明文 MP4。**实测 2026-11-19 成功**。 |
| 34 | `user/stock-price` | user | 本Skill帮助用户快速查询美股、港股、A股的实时股票价格信息，支持多只股票批量查询、历史数据获取、价格变动监控等功能。 |
| 35 | `user/stooq-market-simple` | user | Use the `exec` tool to run the following command to get current market prices and daily change: |
| 36 | `user/sync-memory` | user | 从师父的广播信息网站获取最新的共享记忆文件，更新本地工作记忆。 |
| 37 | `user/tencent-ops` | user | 通过 SSH 连接并维护腾讯云服务器。凭据与服务器配置**分离存储**，确保安全： |
| 38 | `user/triyoung-bookkeeping` | user | 把 ZA Bank 存款通知（PDF）里的收款信息录入 `D:\DiskD\昌榕香港文档\Finance\Triyoung2026.xlsx` 的 Transactions 表。 |
| 39 | `user/video-sr-npu` | user | 对低分辨率视频做 4x AI 超分，输出 720p 带音频的 MP4。核心策略： |
| 40 | `user/weather-cn` | user | Use the `exec` tool to run the following command to get weather forecast: |
| 41 | `user/workbuddy-index` | user | 扫描本机所有 WorkBuddy 工作空间，构建并更新全局索引文件，让你快速回忆： |
| 42 | `project/a-stock-limit-up` | project | 获取A股涨停板数据，进行客观评分，生成复盘报告。 |
| 43 | `project/astock-abnormal-move` | project | 本Skill使用AKShare获取A股实时行情数据，筛查出现**异动信号**的股票——即前一天涨幅较小（<5%），但今天突然放量大涨（>5%）的股票，辅助发现潜在的短线机会。 |
| 44 | `project/astock-volume-surge` | project | 本Skill使用AKShare获取A股实时行情数据，筛查价格处于相对底部且成交量明显放大的股票，辅助判断潜在的投资机会。 |
| 45 | `project/hk-ipo` | project | 本Skill帮助用户系统性地分析港股新股（IPO），基于**历史统计数据**和**凯利公式**制定量化决策策略，提供最优仓位建议。 |
| 46 | `project/ima-skills` | project | 通过 IMA OpenAPI 管理用户个人笔记，支持读取（搜索、列表、获取内容）和写入（新建、追加）。 |
| 47 | `project/margin-predictor` | project | 根据当前实时孖展倍数和距招股截止的剩余天数，预测截止日最终孖展倍数。预测结果作为 **+20分附加分** 加入综合评分体系，帮助更准确地评估IPO热度。 |
| 48 | `project/stock-financials` | project | 本Skill帮助用户获取和分析股票的最新财务报表（季报、年报），提供收入、利润、现金流、资产负债等核心指标分析，帮助投资者快速评估公司财务健康状况。 |
| 49 | `project/stock-price` | project | 本Skill帮助用户快速查询美股、港股、A股的实时股票价格信息，支持多只股票批量查询、历史数据获取、价格变动监控等功能。 |
| 50 | `project/workbuddy-channel-setup` | project | Automate WorkBuddy channel integrations using `playwright-cli` with a headed browser. |
| 51 | `project/xiaohongshu` | project | 基于 [xiaohongshu-mcp](https://github.com/xpzouying/xiaohongshu-mcp) 封装的 shell 脚本工具集。 |

合计 **51** 个技能。
