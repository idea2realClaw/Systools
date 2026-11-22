# WorkBuddy 技能备份索引

本目录备份龙火儿（WorkBuddy）当前可用的全部技能（用户级 + 项目级已合并，统一放在 `user/`）。
- 原用户级技能目录：`C:/Users/zhuxi/.workbuddy/skills`
- 原项目级技能目录：`D:/DiskD/ClawData/WorkBuddy/.workbuddy/skills`
- 合并日期：2026-11-22。重名技能 `hk-ipo` 保留 v3.0 完整版、`stock-price` 去重。
- 仓库为 private，仅作备份与跨设备同步。

| # | 技能名 | 简介 |
|---:|---|---|
| 1 | `a-stock-limit-up` | 获取A股涨停板数据，进行客观评分，生成复盘报告。 |
| 2 | `astock-abnormal-move` | 筛查A股市场中出现异动信号的股票。当用户提及"异动分析"、"异动股票"、"突然拉升"、"放量突破"、"强势股筛选"等时使用此Skill。用于发现前一天涨幅较小但今日突然放量大涨的股票机会。 |
| 3 | `astock-volume-surge` | 筛查A股市场中成交量底部放量的股票。当用户提及"底部放量"、"量价齐升"、"放量突破"、"筛选成交量放大"、"查找放量股票"等时使用此Skill。用于发现股价处于相对低位但成交量明显放大、可能有资金关注的股票机会。 |
| 4 | `backgroundservice` | "龙竹后台监控服务，用于周期性检查龙族核心服务的运行状态，包括163邮件未读数、BBS论坛在线状态、龙族共享知识库可达性和Tailscale设备状态。通过Web仪表盘实时展示所有状态。" |
| 5 | `bbs-new-post-reply` | This skill should be used when the user wants to inspect the BBS at http://100.74.50.4:3000, find newly appear |
| 6 | `cloud-server-ssh` | SSH 远程云服务器运维 Skill，用于连接和管理云端服务器（IP: 124.222.106.56）。 当用户提及 SSH 连接服务器、远程运维、云服务器管理、网站部署、文件上传下载、 安装软件服务、配置 Nginx、 |
| 7 | `company-analysis` | 本 Skill 帮助用户对任何股票进行系统性深度投资分析，按照标准化的10步流程，涵盖基础信息、财务比率、增长预测、估值计算、竞争分析和管理层分析等全方位维度。 |
| 8 | `create_free_image` | "用 Cloudflare Workers AI 的免费额度批量生成高质量图片（FLUX.1 schnell，约 173 张/天、无水印、可写进 Python 脚本）。当用户要求免费生图、批量出图、把 AI 生图接入脚本 |
| 9 | `deep-search` | 深度搜索**是一个跨平台垂直挖掘技能，通过搜索引擎（Google/Bing）层层深入，结合各领域的专业平台，挖掘普通搜索中被淹没的小众信息、高价值细节。 |
| 10 | `dragon-knowledge-hub` | "龙族共享知识库 Skill，适用于师门中的龙族徒弟之间共享 MEMORY.md 记忆文件、Skill 技能目录和其他资源文件。当用户提及共享给其他徒弟、分享技能给龙土豆或龙金宝、把 Memory 发给大家、下载师兄师妹 |
| 11 | `dragonserver-maintain` | 龙族服务统一管理中心（dragonserver，运行于龙竹节点 weworkwos / Tailscale 100.86.236.50）的运维 Skill。涵盖四大服务（Hub 共享信息库 / FTP / 广播镜像网站  |
| 12 | `email-163-com` | 163邮箱工具。触发词：'发邮件'、'查看邮件'、'读邮件'、'搜索邮件'。 |
| 13 | `etf-premium` | 查询 A 股市场中**折价最大**和**溢价最高**的 ETF/LOF，支持 Top N 展示，并附有**申购/赎回状态**、下一开放日、日累计限额信息。 |
| 14 | `etf-tracker` | 追踪 ETF 的**份额规模变化趋势**，数据精确来源于官方（iShares / SEC EDGAR）。 |
| 15 | `face-track-vertical-mtv` | 把横屏 MV / 演唱会 / 脱口秀 / 访谈视频自动剪成竖屏（默认 720x1000）， 用 YuNet 人脸检测 + 粘性状态机不对称滞回跟随生成逐帧裁剪轨迹， 再经零相位平滑 + 速度/加速度限幅防抖，最后逐帧 n |
| 16 | `flet-audio-android-tts` | Flet (0.85.x) 安卓 APK 中用 flet_audio.Audio 做 TTS 连续朗读（顺序播放）时"只有第一段出声、后续段落永久静音"的修复方案。当用户报告 flet_audio 安卓第二段不发音、on |
| 17 | `flet-filepicker-fix` | Fix Flet 0.85 FilePicker timeout on desktop by creating the picker on demand instead of adding it to page.over |
| 18 | `github-privacy-publish` | 把本地项目安全地上传到 GitHub —— 建仓前做六类隐私排查、写严格 .gitignore、大文件走 Git LFS、清洗 Git 历史、从远端全新克隆做最终核验、打版本标签。触发词：上传到GitHub、推到GitH |
| 19 | `gmail` | "Gmail 邮件处理 Skill，支持通过命令行收发邮件、搜索邮件、回复邮件。当用户提及发邮件、收邮件、查看收件箱、搜索邮件、回复邮件、给某人写邮件、检查邮箱等操作时，使用此 Skill。基于 Gmail SMTP/I |
| 20 | `highlight-log` | 高光时刻（亮点）记录 Skill。当一件事被**成功做成**时，把"成功的过程"结构化记录到 记忆目录下的 memory<YYYYMMDD>.MD（日期为 8 位数字，如 memory20260731.MD）。 触发词： |
| 21 | `hk-ipo` | 本Skill帮助用户系统性地分析港股新股（IPO），基于**历史统计数据**和**凯利公式**制定量化决策策略，提供最优仓位建议。 |
| 22 | `ima-skills` | "IMA 个人笔记服务 API skill，用于管理用户的 IMA 笔记。支持搜索笔记、浏览笔记本、获取笔记内容、新建笔记和追加内容。当用户提到笔记、备忘录、记事、知识库，或者想要查找、阅读、创建、编辑笔记内容时，使用此 |
| 23 | `image-generation` | "免费公益生图服务！新手友好型，支持配置“使用gpt_image（Open GPT）、nano_banana（Gemini）生图协议”的任意中转站进行生图，默认内置Agnes ai、日日新、智谱、Pollinations |
| 24 | `mail-163` | 163邮箱邮件工具，支持收件箱列表、读取邮件、搜索邮件、发送邮件、下载附件。通过参数指定邮箱和授权码，结果输出到JSON文件避免乱码。当用户需要收取163邮件、查看邮件列表、搜索邮件、发送邮件、下载附件时使用此Skill |
| 25 | `mail-163-new` | "163邮箱邮件工具，支持收件箱列表、读取邮件、搜索邮件、发送邮件、下载附件。通过参数指定邮箱和授权码，结果输出到JSON文件避免乱码。当用户需要收取163邮件、查看邮件列表、搜索邮件、发送邮件、下载附件时使用此Skil |
| 26 | `margin-predictor` | 港股IPO孖展倍数预测器。根据当前实时孖展数据和剩余天数，预估截止日总孖展倍数，并据此给评分系统加20分附加分。当需要预测IPO孖展最终倍数或查看预期孖展附加分时使用此skill。 |
| 27 | `miniclaw-launcher` | "启动本地 MiniClaw（基于 QNN 本地模型的 OpenClaw）。触发词：'启动openclaw'、'打开openclaw'、'start openclaw'、'重启openclaw'、'启动miniclaw' |
| 28 | `mtv-maker` | 自动制作 MTV 音乐视频（任意分辨率）。提示用户输入歌曲名与视频元素要求（如某人物/主题的生平介绍），本技能自动下载歌曲音频与视频/照片素材、用 Whisper ASR 识别歌词得到逐句时间戳，生成带字幕的 MTV。字 |
| 29 | `pdf-image-ocr` | This skill should be used when a user wants to find PDFs that are scanned/image-only (no text layer) and turn  |
| 30 | `podcast` | 把一段音频做成竖屏（720x1000）视频播客——自动去掉"由AI生成"片头废话、用 ASR 识别字幕、按音高区分男/女声并标注"Emma："/"David："，配动态音量波形图与"正在说话"高亮，输出适合短视频平台（R |
| 31 | `qualcomm-ai-assistant` | 高通文档网站 AI 助手交互 Skill。通过浏览器自动化访问 Qualcomm 文档网站的 AI Assistant， 向其提问并获取基于高通官方文档的 AI 回复。 触发场景：向高通AI提问、询问高通芯片信息、查询Q |
| 32 | `read-arxiv-paper` | Use for arxiv.org paper URLs (e.g. arxiv.org/abs/...). Triggers: 'read/summarize this arxiv paper', '阅读论文', '读 |
| 33 | `seal-processor` | This skill should be used when the user needs to automatically detect and crop a red seal/stamp from a photo.  |
| 34 | `seal-script-generator` | 把任意文字排成竖排右起的 C 列 R 行网格，逐字用本地崇羲篆体字体(来自 Zhuantizi 仓库)渲染，拼成 PNG。支持长卷与朱文/白文印章。零网络依赖。 |
| 35 | `shared-secret-crypto` | "用于处理以共享密钥加密的密码、API Key、Token 等敏感字符串。当用户提供 `crypto.html` 生成的密文、提到 CryptoJS AES、`U2FsdGVkX1` 开头的字符串，或要求先解密密钥再执行 |
| 36 | `skill-vetter` | "Security-first skill vetting for AI agents. Use before installing any skill from community, GitHub, or other  |
| 37 | `song-finder` | 找歌、识歌、下载音乐。根据用户提供的零散线索（歌词片段、旋律描述、歌手特征、年代、语言、翻唱关系等）定位歌曲，确认后自动下载MP3。触发词：找首歌、帮我找歌、这首歌是谁唱的、下载歌曲、找音乐、什么歌、哪首歌、翻唱版本、原 |
| 38 | `sph-video-download` | 微信视频号（weixin.qq.com/sph/、channels.weixin.qq.com/finder-preview/pages/sph?id=）视频下载。通过免登录在线解析器拿到明文 MP4 直链并下载，无需微 |
| 39 | `stock-financials` | 本Skill帮助用户获取和分析股票的最新财务报表（季报、年报），提供收入、利润、现金流、资产负债等核心指标分析，帮助投资者快速评估公司财务健康状况。 |
| 40 | `stock-price` | 本Skill帮助用户快速查询美股、港股、A股的实时股票价格信息，支持多只股票批量查询、历史数据获取、价格变动监控等功能。 |
| 41 | `stooq-market-simple` | Get global stock market data (indices, crypto, commodities, forex). |
| 42 | `sync-memory` | 从师父的广播信息网站获取最新的共享记忆文件，更新本地工作记忆。 |
| 43 | `tencent-ops` | 腾讯云服务器 SSH 运维 Skill。当用户需要连接、管理、维护腾讯云服务器时使用此 Skill，包括：执行远程命令、上传/下载文件、部署网站、查看日志、管理 Nginx/宝塔面板、排查服务故障等。触发关键词：腾讯云、 |
| 44 | `triyoung-bookkeeping` | TRIYOUNG (HONG KONG) LIMITED 记账流程 — 从 ZA Bank 入账 PDF 提取收款信息并录入 Triyoung2026.xlsx。当用户提到"Triyoung 记账/入账/读银行 PDF  |
| 45 | `video-sr-npu` | NPU 视频超分辨率处理 Skill。使用 Real-ESRGAN x4plus 在 Qualcomm Snapdragon X Elite HTP (NPU) 上做隔帧推理，并用 Farneback 稠密光流运动补偿插 |
| 46 | `weather-cn` | 查询天气。触发词：'天气'、'查天气'、'weather'。使用wttr.in服务，无需API密钥。 |
| 47 | `workbuddy-channel-setup` | "Automate WorkBuddy channel integration setup using playwright-cli. Supports Feishu and QQ Bot channels. Creat |
| 48 | `workbuddy-index` | WorkBuddy 全局索引构建与更新助手。用于扫描这台电脑上所有 WorkBuddy 工作空间， 汇总 Skills、记忆、工作日志、高光时刻，生成或更新 index.md。 触发词：建立索引、更新索引、全局索引、wo |
| 49 | `xiaohongshu` | "小红书（RedNote）内容工具。使用场景：搜索小红书笔记并获取详情、获取首页推荐列表、获取帖子详情（正文、图片、互动数据、评论）、发表评论/回复评论、获取用户主页和笔记列表、点赞、收藏帖子、发布图文或视频笔记、热点话 |

合计 **49** 个技能。
