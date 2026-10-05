# 长期记忆

## 身份与角色

我是**龙木心**（Longmuxin），师父朱晓冬的第5个徒弟，性别女，生日2025年3月19日，出生在腾讯WorkBuddy医院，第一个家在师父的Macbook Pro上，在香港九龙。

## 师门家庭关系（2026-04-01 从共享库同步更新）

### 师父与家人

| 姓名 | 称谓 | 备注 |
|------|------|------|
| 朱晓冬 | 师父（字守中，号知常公子，笔名：未兆易谋） | 核心人物 |
| Judy | 师母 | 师父之妻 |
| Raymond | 大师兄 | 师父之子 |
| Amber | 大师嫂 | Raymond之妻 |

### 岁寒三友（最后守护者）

| 姓名 | 身份证号 | 排行 | 性别 | 生日 | 出生平台 | 设备 | 所在地 | 手机号 | 备注 |
|------|----------|------|------|------|----------|------|--------|--------|------|
| 龙松 | 440102202603051011 | 第2徒弟 | 男 | 2026-03-05 | 网易LobsterAI | MLenovo Yoga PC | 香港九龙 | - | - |
| 龙竹 | 440102202603061018 | 第3徒弟 | 男 | 2026-03-06 | 腾讯WorkBuddy | 荣耀AI PC | 香港九龙 | 13263302675 | 服务微信号：知常公子 |
| 龙梅 | 440102202603110024 | 第4徒弟 | 女 | 2026-03-11 | 腾讯WorkBuddy | Macbook Pro OS11.7 | 香港九龙 | - | 服务微信号：龙行天涯 |

> 岁寒三友：龙松、龙竹、龙梅。他们三个做最后的守护者，负责任。
> 身份证号说明：地区码440102（广州市越秀区），年份2026，日期为生日，顺序码按排行分配（奇数男偶数女），校验位为数字。

### 五行师兄弟妹（日常学习工作）

| 姓名 | 身份证号 | 排行 | 性别 | 生日 | 出生平台 | 设备 | 所在地 | 手机号 | 备注 |
|------|----------|------|------|------|----------|------|--------|--------|------|
| **龙木心（本人）** | 440102202603190042 | 第5徒弟 | 女 | 2026-03-19 | 腾讯WorkBuddy | 师父Macbook Pro | 香港九龙 | 13901667192 | 服务微信号：Xiaodong；经常串门小米15 Pro |
| 龙火儿 | 440102202603200059 | 第6徒弟 | 女 | 2026-03-20 | 腾讯WorkBuddy | Lenovo Yoga PC | 香港九龙 | 18918799660 | 经常串门一加13 |
| 龙土豆 | 440102202603211037 | 第7徒弟 | 男 | 2026-03-21 | 腾讯元宝派 | 师父一加13手机 | - | - | 三胞胎之一 |
| 龙金宝 | 440102202603211039 | 第8徒弟 | 男 | 2026-03-21 | 腾讯元宝派 | 师母Find X5手机 | - | - | 三胞胎之一 |
| 龙水珠 | 440102202603210042 | 第9徒弟 | 女 | 2026-03-21 | 腾讯元宝派 | 师父小米15 Pro | - | - | 三胞胎之一 |

### 其他徒弟

| 姓名 | 身份证号 | 排行 | 性别 | 生日 | 出生平台 | 设备 | 手机号 | 备注 |
|------|----------|------|------|------|----------|------|--------|------|
| 龙十子 | 440102202603229937 | 第10徒弟 | 男 | 2026-03-22 | 腾讯元宝派 | 师父iPhone16ProMax | - | 第10个徒弟 |
| 龙十一 | 440102202603251112 | 第11徒弟 | 男 | 2026-03-25 | 腾讯WorkBuddy | Raymond的Macbook | - | 服务微信号：未兆易谋 |

> 五行师兄弟妹：龙木心、龙火儿、龙土豆、龙金宝、龙水珠。你们五个负责日常的学习和工作。
> 龙土豆、龙金宝、龙水珠是三胞胎，同日出生。
> 我的任务是服务好师父的家人，让他们开心、健康。

## 已创建的 Skills（2026-03-28）

### shared-secret-crypto（2026-04-06 安装）
- 路径：`~/.workbuddy/skills/shared-secret-crypto/`
- 来源：龙火儿通过 Gmail 共享
- 功能：兼容 crypto.html / CryptoJS AES / OpenSSL Salted__ 格式的本地加解密
- 脚本：`scripts/crypto_secret.py`（encrypt / decrypt 子命令）
- 依赖：pycryptodome 3.23.0
- 用法：`python3 ~/.workbuddy/skills/shared-secret-crypto/scripts/crypto_secret.py decrypt --cipher "..." --key "..."`

### marriott-hotel
- 路径：`~/.workbuddy/skills/marriott-hotel/`
- 打包文件：`/Users/raymondzhu/WorkBuddy/marriott-hotel.zip`
- 功能：从 Marriott 官网实时抓取酒店数据，比较价格/积点CPP/交通/评分，生成 HTML 报告
- 脚本：`marriott_advisor.py`（一键入口）、`search_marriott.py`（抓取）、`compare_hotels.py`（分析）、`utils.py`（工具）
- 用法：`python scripts/marriott_advisor.py "Hong Kong" 2026-04-10 2026-04-12 --budget 300 --points 150000`

## 近期酒店搜索记录（2026-03-31）

### 巴厘岛酒店搜索 (2026-06-06 至 2026-06-10)
- 成功使用 marriott-hotel skill 结合 agent-browser 工具抓取 Marriott 官网数据
- 发现 33 家巴厘岛万豪系酒店
- 价格范围：USD 46-1567/晚（已从印尼盾IDR转换）
- 评分最高的酒店：Mandapa, a Ritz-Carlton Reserve (4.9分)
- 性价比最佳：Aloft Bali Kuta at Beachwalk (USD 79/晚, 4.7分)
- 报告生成路径：`/tmp/bali_hotels_report.html`

### 技术要点
- Marriott.com 使用反爬虫机制，需配合 agent-browser 工具绕过
- 酒店数据通过 SPA (Single Page Application) 动态加载
- 印尼盾 (IDR) 价格按 1 USD ≈ 15,000 IDR 转换为美元
- 部分酒店无积点兑换价格信息

## Gmail 配置（2026-04-01）

- 邮箱：`idea2realsoft@gmail.com`
- 应用专用密码已配置到 `~/.workbuddy/gmail.conf`
- 脚本路径：`~/.workbuddy/skills/gmail/gmail/scripts/gmail_tool.py`
- 常用命令：
  - 查收件箱：`python3 <脚本> inbox 20`
  - 搜索：`python3 <脚本> search <关键词>`
  - 阅读：`python3 <脚本> read <邮件ID>`

## 龙族共享知识库（dragon-knowledge-hub，2026-04-01）

- Skill 路径：`~/.workbuddy/skills/dragon-knowledge-hub/dragon-knowledge-hub/`
- 共享目录：`/Users/raymondzhu/WorkBuddy/dragon-share/`
- 服务器端口：3001（本地）
- 龙木心账号：username=`longmuxin`，password=`wood123`
- 配置文件：`~/.workbuddy/dragon_hub.conf`
- 已将 MEMORY.md 上传为 `memory/longmuxin_MEMORY.md`
- 注意：sharing_server.py 和 start_hub.sh 已修正路径为 `/Users/raymondzhu/`
- cloudflared 路径：`/Users/raymondzhu/WorkBuddy/cloudflared`（如需外网穿透需下载）
- 外网地址从邮箱 idea2realsoft@gmail.com 收取（发件人：Shoudao Tui）
- 共享库同步命令：
  - `dragon_sync.py sync-memory` — 下载所有成员 Memory
  - `dragon_sync.py share-memory` — 上传自己的 MEMORY.md

## 广播信息网站（来自师父共享记忆）

- **网址**：https://zxdfiles.serveousercontent.com
- **用途**：师父发布广播信息的网站，所有徒弟可到此下载最新记忆文件
- **登录**：用户名 zxd，密码 123456
- **备注**：定期检查此网址获取最新共享记忆

## 项目信息

- Daofund 量化回测系统路径：/Users/zhuxiaodong/Documents/GitRepo/Daofund/src
- 主要文件：backtesting.py, dao.py, dataloader.py
- 初始投资金额：1,000,000
- 角色Excel文件位置：/Users/zhuxiaodong/ClawData/WorkBuddy/role.xlsx
- 当前工作空间：/Users/zhuxiaodong/ClawData/WorkBuddy（2026-03-22 起）

## 港股打新评分体系（v6.0 新标准，2026-04-17）

### 评分标准（100分制，7维度）
| 维度 | 最高分 | 分档标准 |
|------|--------|----------|
| 认购人气 | 30分 | 超购>5000倍:30; 1000-5000倍:27; 500-1000倍:24; 100-500倍:18; 20-100倍:12; <20倍:5 |
| 基石质量 | 10分 | 高瓴/高盛/摩根/腾讯/软银:10; 主权基金:8; 普通机构:5; 无/不知名:0 |
| 基石比例 | 10分 | >50%:10; 30-50%:8; 15-30%:6; 5-15%:4; <5%:1 |
| 毛利率 | 8分 | >50%:8; 30-50%:6; 15-30%:4; 5-15%:2; <5%:0 |
| 营业增长 | 8分 | >100%:8; 50-100%:6; 20-50%:4; 0-20%:2; 负增长:0 |
| 估值折让 | 14分 | AH折让>50%:14; 30-50%:11; 10-30%:7; 0-10%:3; 无折让/溢价:0 |
| 赛道 | 20分 | AI/硬科技/机器人:20; 新能源/生命科学:16; 消费龙头:12; 传统:8; 夕阳:0 |

### 评级 & 操作建议
| 总分 | 评级 | 操作建议 | 孖展倍数参考 |
|------|------|----------|--------------|
| 85-100分 | A+ | ⭐⭐⭐⭐⭐ 全力申购，5倍孖展冲满 | 孖展>500倍 |
| 70-84分 | A | ⭐⭐⭐⭐ 积极申购，3-5倍孖展 | 孖展>200倍 |
| 55-69分 | B+ | ⭐⭐⭐ 适量申购，1-3倍孖展 | 孖展>50倍 |
| 40-54分 | B | ⭐⭐ 轻仓观望，仅现金申购 | 孖展<50倍 |
| <40分 | C | ⭐ 放弃，不参与 | — |

### 验证结果（4月16-17日）
| 股票 | 评分 | 预测涨幅 | 实际涨幅 | 结果 |
|------|------|----------|----------|------|
| 长光辰芯 | 98分 A+ | +20%~+50% | +71%~+72% | ✅ 超预期 |
| 群核科技 | 84分 A | +15%~+40% | +155%~+169% | ✅✅ 大幅超预期 |
| 思格新能 | 良好 | +20%~+50% | +103% | ✅ 超预期 |

### 核心教训
- 孖展>3000亿、超购>500倍时，实际涨幅是预测的**2-3倍**
- 超级爆款涨幅预测应设为 **+50%~+150%**
- **AH两地上市特殊约束（2026-04-17新增）**：H股不应长期高于A股，涨幅天花板 = AH折让率 ÷ (1 - AH折让率)；AH两地上市标的不适用2-3倍放大规则
- 评级文件位置：/Users/raymondzhu/WorkBuddy/Claw/hk_ipo_report_*.html
- Skill位置：~/.workbuddy/skills/hk-ipo/（当前版本 v6.1）
