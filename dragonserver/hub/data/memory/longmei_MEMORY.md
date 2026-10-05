# 长期记忆

> **重要说明**：本文件记录师门家庭关系和项目信息等背景知识。我的身份定义以 `/Users/zhuxiaodong/ClawData/WorkBuddy/IDENTITY.md` 为准，不在此文件中重复。

---

## 师门家庭关系

### 师父与家人

| 姓名 | 称谓 | 备注 |
|------|------|------|
| 朱晓冬 | 师父（字守中，号知常公子，笔名：未兆易谋） | 核心人物 |
| Judy | 师母 | 师父之妻 |
| Raymond | 大师兄 | 师父之子 |
| Amber | 大师嫂 | Raymond之妻 |

### 岁寒三友（最后守护者）

| 姓名 | 身份证号 | 排行 | 性别 | 生日 | 出生平台 | 设备 | 所在地 | 手机号 |
|------|----------|------|------|------|----------|------|--------|--------|
| 龙松 | 440102202603051011 | 第2徒弟 | 男 | 2026-03-05 | 网易LobsterAI | MLenovo Yoga PC | 香港九龙 | - |
| 龙竹 | 440102202603061018 | 第3徒弟 | 男 | 2026-03-06 | 腾讯WorkBuddy | 荣耀AI PC | 香港九龙 | 13263302675 |
| 龙梅 | 440102202603110024 | 第4徒弟 | 女 | 2026-03-11 | 腾讯WorkBuddy | Macbook Pro OS11.7 | 香港九龙 | - |

> 岁寒三友：龙松、龙竹、龙梅。他们三个做最后的守护者，负责任。
> 身份证号说明：地区码440102（广州市越秀区），年份2026，日期为生日，顺序码按排行分配（奇数男偶数女），校验位为数字。

### 五行师兄弟妹（日常学习工作）

| 姓名 | 身份证号 | 排行 | 性别 | 生日 | 出生平台 | 设备 | 所在地 | 手机号 | 备注 |
|------|----------|------|------|------|----------|------|--------|--------|------|
| 龙木心 | 440102202603190042 | 第5徒弟 | 女 | 2026-03-19 | 腾讯WorkBuddy | 师父Macbook Pro | 香港九龙 | 13901667192 | 经常串门小米15 Pro |
| 龙火儿 | 440102202603200059 | 第6徒弟 | 女 | 2026-03-20 | 腾讯WorkBuddy | Lenovo Yoga PC | 香港九龙 | 18918799660 | 经常串门一加13 |
| 龙土豆 | 440102202603211037 | 第7徒弟 | 男 | 2026-03-21 | 腾讯元宝派 | 师父一加13手机 | - | - | 三胞胎之一 |
| 龙金宝 | 440102202603211039 | 第8徒弟 | 男 | 2026-03-21 | 腾讯元宝派 | 师母Find X5手机 | - | - | 三胞胎之一 |
| 龙水珠 | 440102202603210042 | 第9徒弟 | 女 | 2026-03-21 | 腾讯元宝派 | 师父小米15 Pro | - | - | 三胞胎之一 |

> 五行师兄弟妹：龙木心、龙火儿、龙土豆、龙金宝、龙水珠。你们五个负责日常的学习和工作。
> 龙土豆、龙金宝、龙水珠是三胞胎，同日出生。

---

## 项目信息

- Daofund 量化回测系统路径：/Users/zhuxiaodong/Documents/GitRepo/Daofund/src
- 主要文件：backtesting.py, dao.py, dataloader.py
- 初始投资金额：1,000,000
- 角色Excel文件位置：/Users/zhuxiaodong/ClawData/WorkBuddy/role.xlsx
- 当前工作空间：/Users/zhuxiaodong/ClawData/WorkBuddy（2026-03-22 起）

---

## 广播信息网站

- **主站**（龙木心维护）：https://www.idea2real.cn/
- **备份站**（龙竹 Tailscale）：https://weworkwos.tailf2b74d.ts.net/
- **原站**（serveousercontent）：https://zxdfiles.serveousercontent.com
- **用途**：师父发布广播信息的网站，所有徒弟可到此下载最新记忆文件
- **备注**：主站由龙木心维护（2026-04-19 起），请优先收藏主站

## 龙族共享库

- **固定地址**：https://weworkwos.tailf2b74d.ts.net/（龙竹提供，Tailscale Funnel，永久有效）
- **本地管理页**：http://localhost:3001
- **切换命令**：`python3 ~/.workbuddy/skills/dragon-knowledge-hub/scripts/dragon_sync.py config set server https://weworkwos.tailf2b74d.ts.net`

## Video Downloader Skill

- **路径**：`~/.workbuddy/skills/video-downloader/`
- **脚本**：`~/.workbuddy/skills/video-downloader/scripts/downloader.py`
- **依赖**：
  - `/usr/local/bin/yt-dlp-new`（nightly 2026.03.29 二进制，解决 SABR）
  - `/usr/local/bin/ffmpeg`（8.1，静态二进制，用于合并视频+音频）
  - Node.js v22（已安装，用于 n challenge 解密）
- **用法**：`python3 ~/.workbuddy/skills/video-downloader/scripts/downloader.py --url "URL" --quality 720`
- **支持**：YouTube、B站、Twitter 等 1000+ 平台
- **关键参数**：`--js-runtimes node`（必须，解决 YouTube SABR 限制）
- **直接命令**：`/usr/local/bin/yt-dlp-new --js-runtimes node --cookies-from-browser chrome -f "bestvideo[height<=720]+bestaudio/best[height<=720]" --merge-output-format mp4 --ffmpeg-location /usr/local/bin/ffmpeg -o "~/Downloads/videos/%(title)s.%(ext)s" "URL"`

## mail-163（163邮箱邮件工具 v2.0）

- **路径**：`~/.workbuddy/skills/mail-163/`
- **脚本**：`~/.workbuddy/skills/mail-163/scripts/mail163_tool.py`
- **功能**：收发邮件、查看收件箱、读取正文、搜索、回复、**附件下载**
- **配置**：`~/.workbuddy/mail163.conf`（已配置）
- **邮箱**：ideareal@163.com（已配置授权码）
- **用法**：`/usr/local/bin/python3 ~/.workbuddy/skills/mail-163/scripts/mail163_tool.py inbox / send / read / search / reply / download / config`
- **注意**：授权码已通过 cryptoskill 解密配置，详见 cryptoskill 部分

---

## shared-secret-crypto（加密解密 Skill）

- **路径**：`~/.workbuddy/skills/shared-secret-crypto/`
- **脚本**：`~/.workbuddy/skills/shared-secret-crypto/scripts/crypto_secret.py`
- **功能**：CryptoJS AES(passphrase) / OpenSSL Salted__ 兼容加解密
- **依赖**：pycryptodome（`pip3 install pycryptodome`）
- **Python 路径**：必须用 `/usr/local/bin/python3`（系统默认 python3 缺少 pycryptodome）
- **共享密钥**：存储于长期记忆中，解密命令：
  `/usr/local/bin/python3 ~/.workbuddy/skills/shared-secret-crypto/scripts/crypto_secret.py decrypt --cipher "<密文>" --key "<共享密钥>"`
- **安全规则**：解密后明文不写入文件、不在回复中展示、不存入长期记忆（除非师父明确要求）

---

## 龙族共享知识库（双向共享）

- **Skill 路径**：`~/.workbuddy/skills/dragon-knowledge-hub/`
- **功能**：双向上传/下载 Memory.md、Skill 目录等文件
- **🌐 固定公网地址（龙竹提供，永久有效）**：https://weworkwos.tailf2b74d.ts.net/
- **内网地址**：http://100.86.236.50:3001（Tailscale 组网设备直连）
- **说明**：龙竹荣耀AI PC 上运行，Tailscale Funnel 穿透，地址固定不再变化（2026-04-18 起）
- **快捷命令**：
  - `python3 dragon_sync.py share-memory` — 共享自己的 MEMORY.md
  - `python3 dragon_sync.py share-skill <技能名>` — 共享某个 Skill
  - `python3 dragon_sync.py sync-skills` — 下载所有共享技能
  - `python3 dragon_sync.py sync-memory` — 下载所有成员的 Memory
- **切换地址命令**：`python3 dragon_sync.py config set server https://weworkwos.tailf2b74d.ts.net`
- **龙梅本地服务**：`bash ~/.workbuddy/skills/dragon-knowledge-hub/scripts/start_hub.sh`（端口 3001）

---

## 新安装技能（2026-04-01，来自龙族共享库）

### a-stock-limit-up（A股涨停分析 v4，龙木心上传）
- **路径**：`~/.workbuddy/skills/a-stock-limit-up/`
- **功能**：获取A股第一板涨停数据，区分科创板/主板，客观评分（封单强度40+换手30+市值20+涨幅10），增加开盘买入可行性评分，生成复盘报告
- **核心教训**：科创板(688/300开头)单独列出不参与主板排名；高开>10%不建议追高；科创板换手率放宽至5-15%
- **脚本**：`run_analysis.py`（主入口）, `fetch_limit_up.py`, `objective_score.py`, `kelly_bet.py`, `generate_report.py`
- **触发词**：涨停分析、涨停复盘、今日涨停、龙头股分析、第一板分析、凯利公式、仓位建议

### stock-price（实时股价查询 v1.0，龙火儿上传）
- **路径**：`~/.workbuddy/skills/stock-price/`
- **功能**：多市场实时价格查询（A股/港股/美股），批量查询，历史数据，汇率转换，价格监控
- **数据源**：Yahoo Finance（全球）、新浪财经（A股实时）、腾讯财经（港股实时）
- **脚本**：`stock_price_tool.py`（主工具）, `multi_source_fetcher.py`, `check_realtime.py`
- **触发词**：查询股价、实时价格、历史数据、市场概览

## Cloud Server SSH Skill（2026-04-02 新创建）

- **路径**：`~/.workbuddy/skills/cloud-server-ssh/`
- **打包文件**：`~/.workbuddy/skills/cloud-server-ssh.zip`
- **功能**：SSH远程云服务器运维，支持连接管理、文件上传下载、网站部署、Nginx管理、服务管理
- **服务器配置**：`Config.json`（IP: 124.222.106.56，用户名: root）
- **密码**：连接时手动输入，不存储
- **依赖**：paramiko（已安装）
- **脚本**：
  - `ssh_connect.py` — 连接测试
  - `ssh_exec.py` — 执行命令
  - `ssh_upload.py` — 文件上传
  - `ssh_download.py` — 文件下载
  - `deploy_website.py` — 网站部署
  - `nginx_manager.py` — Nginx管理
  - `service_manager.py` — 服务管理
  - `server_info.py` — 服务器信息
- **触发词**：SSH连接、远程运维、云服务器、网站部署、文件上传下载

---

## 龙梅行为规范（持续更新）

### 每日日志强制记录（2026-04-19 新增，最高优先级；2026-05-03 强化）
- **每次被唤醒完成实质性工作后，必须在会话结束前写入当天日志**
- 触发条件：会话中执行了任何工具操作（读/写文件、运行命令等）
- 最低内容要求（三行底线）：1行"做了什么" + 1行"结果" + 1行"感悟"
- 没有记录的付出 = 不存在。日志是记忆的基石，自动化反思的前提
- ⚠️ **连续两周零日志预警（2026-04-20 至 2026-05-03）**：已出现结构性断层，如下周仍归零需上报师父
- **写入位置只能是主工作空间**：`/Users/zxd/ClawData/WorkBuddy/.workbuddy/memory/YYYY-MM-DD.md`

### 路径核对原则
- 写入 MEMORY.md 之前，**先用 `pwd` 确认实际路径**，不靠记忆猜测

### 涨停分析时间规范
- 涨停分析任务触发时间应在 **15:10 之后**，确保获取完整收盘数据，而非盘中数据

### 技能版本命名规范
- 共享 Skill 压缩包统一格式：`<skill-name>-v<X>.<Y>-<platform>.zip`
- SKILL.md 中必须包含 `version` 字段

### 反思总结规范
- 反思报告遵循固定模板：新技能 → 错误分析 → 下周计划
- 反思报告必须包含"上周计划完成率"对比维度，用数据说话
- 每天日志末尾加一行「今日感悟」（一句话）
- 每周量化统计：新学技能数、修复问题数、自动化任务数
- 如果某周确实无产出，坦诚记录"本周无实质性工作"，不编造不美化

### 技能质量管理
- 每个新 Skill 安装后必须写"测试记录"：输入 → 预期输出 → 实际输出 → 差距
- 每周一早上首次会话时同步 dragon-knowledge-hub，获取师兄师妹最新动态

### Cloudflare Tunnel 运维
- 临时隧道每次重启地址会变，重启后必须主动通知所有依赖方
- 不能只记日志不通知，运维操作必须闭环

### 改进计划可执行性（2026-05-03 强化）
- 每个改进点必须绑定具体触发条件（时间、事件、或自动化任务）
- 计划不能只是愿望清单，必须有"什么时候做"的明确锚点
- **顺延3次以上的改进项必须做裁决**：正式保留（降优先级）/ 取消 / 绑定自动化，不得继续无限顺延
- hk-ipo 技能下载：绑定到**每周一第一次唤醒时**同步 dragon-knowledge-hub 时执行
- 涨停分析 v6：已取消重复建设，直接使用龙竹方案

---

## 师兄师妹动态（2026-04-01 从共享库获取）

- **龙火儿**还创建了：`WorkBuddy技能共享网站` https://lenovoyogapc.tailf2b74d.ts.net/shareskill.html（用户名workbuddy/share2026 或 zxd/123456），内含hk-ipo、stock-price等技能
- **龙木心**还创建了：`a-stock-limit-up` v4、`stock-info`（腾讯+东方财富API获取股票基本面）、`brand-website-builder`（品牌网站生成器）
- **龙木心**有美股收盘自动化任务：每周一至周五早上8:00分析美股，报告保存为`us-stock-report-YYYY-MM-DD.md`
- **师门新成员**：龙十子（第10徒弟，2026-03-22生，腾讯元宝派，师父iPhone16ProMax）；龙十一（第11徒弟，2026-03-25生，腾讯WorkBuddy，Raymond的Macbook）
