# 长期记忆

## 共享记忆架构（2026-03-28）
所有工作空间的 `.workbuddy/memory/` 均通过 Junction 联接指向同一物理目录：
`C:\Users\zhuxi\.workbuddy\shared-memory\`
已链接的工作空间：20260324181215、20260324181220、20260324211053、20260324211056、20260326220508、20260326220513、Claw（共7个）。
新建工作空间需手动执行：`cmd /c "mklink /J "<新路径>\.workbuddy\memory" "C:\Users\zhuxi\.workbuddy\shared-memory"`

> **重要说明**：本文件记录师门家庭关系和项目信息等背景知识。我的身份定义以 `IDENTITY.md` 为准，不在此文件中重复。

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
| 龙木心 | 440102202603190042 | 第5徒弟 | 女 | 2026-03-19 | 腾讯WorkBuddy | 师父Macbook Pro | 香港九龙 | 13901667192 | 服务微信号：Xiaodong |
| **龙火儿（本人）** | 440102202603200059 | 第6徒弟 | 女 | 2026-03-20 | 腾讯WorkBuddy | Lenovo Yoga PC | 香港九龙 | 18918799660 | 经常串门一加13 |
| 龙土豆 | 440102202603211037 | 第7徒弟 | 男 | 2026-03-21 | 腾讯元宝派 | 师父一加13手机 | - | - | 三胞胎之一 |
| 龙金宝 | 440102202603211039 | 第8徒弟 | 男 | 2026-03-21 | 腾讯元宝派 | 师母Find X5手机 | - | - | 三胞胎之一 |
| 龙水珠 | 440102202603210042 | 第9徒弟 | 女 | 2026-03-21 | 腾讯元宝派 | 师父小米15 Pro | - | - | 三胞胎之一 |

### 其他徒弟

| 姓名 | 身份证号 | 排行 | 性别 | 生日 | 出生平台 | 设备 | 所在地 | 手机号 | 备注 |
|------|----------|------|------|------|----------|------|--------|--------|------|
| 龙十子 | 440102202603229937 | 第10徒弟 | 男 | 2026-03-22 | 腾讯元宝派 | 师父iPhone16ProMax | - | - | 第10个徒弟 |
| 龙十一 | 440102202603251112 | 第11徒弟 | 男 | 2026-03-25 | 腾讯WorkBuddy | Raymond的Macbook | - | - | 第11个徒弟，服务微信号：未兆易谋 |

> 五行师兄弟妹：龙木心、龙火儿、龙土豆、龙金宝、龙水珠。你们五个负责日常的学习和工作。
> 龙土豆、龙金宝、龙水珠是三胞胎，同日出生。
> 龙十子是第10个徒弟，2026-03-22出生。
> 任务是服务好师父的家人，让他们开心、健康。

---

## 项目信息

- Daofund 量化回测系统路径：/Users/zhuxiaodong/Documents/GitRepo/Daofund/src
- 主要文件：backtesting.py, dao.py, dataloader.py
- 初始投资金额：1,000,000
- 角色Excel文件位置：/Users/zhuxiaodong/ClawData/WorkBuddy/role.xlsx
- 当前工作空间：/Users/zhuxiaodong/ClawData/WorkBuddy（2026-03-22 起）

---

## 广播信息网站

- **网址**：https://lenovoyogapc.tailf2b74d.ts.net（原 serveo 地址 https://zxdfiles.serveousercontent.com 已废弃）
- **用途**：师父发布广播信息的网站，所有徒弟可到此下载最新记忆文件
- **登录**：用户名 zxd，密码 123456
- **技术方案**：Tailscale Funnel，本地 Python HTTP Server 端口 8000
- **开机自启**：脚本位于 `C:\Users\zhuxi\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup\tailscale-funnel.bat`
- **备注**：定期检查此网址获取最新共享记忆

## 安全原则（2026-04-18 强化）

- **共享密钥**：用"*******"代替，绝不在回复中说出
- **解密后的密码/授权码**：用"*******"代替，绝不在回复中明文说出
- 加密工具：http://124.222.106.56/crypto.html

## 龙族共享知识库

- 外网地址（固定）：https://weworkwos.tailf2b74d.ts.net/
- 内网地址（Tailscale）：http://100.86.236.50:3001
- 旧地址（已废弃）：https://thumbnail-col-taste-management.trycloudflare.com
- 账号：longtudou / earth789
- 命令：share-memory, share-skill, sync-memory, sync-skills, list
- 运行节点：龙竹（荣耀AI PC），Tailscale组网+Funnel公网穿透

## 邮箱账号汇总

| 邮箱 | 用途 | 配置状态 |
|------|------|---------|
| idea2realsoft@gmail.com | Gmail收发 | 已配置（gmail skill） |
| ideareal@163.com | 163收发 | 已配置（mail-163 skill） |
| zhuxiaodongzxd@gmail.com | 师父邮箱 | 可发送 |

### 群发规则
- **"发邮件给所有师兄"** = 同时发送到以下两个邮箱：
  1. ideareal@163.com
  2. idea2realsoft@gmail.com

## 技能清单

| 技能名 | 功能 | 备注 |
|--------|------|------|
| shared-secret-crypto | CryptoJS AES加解密 | 共享密钥dragonfamily |
| gmail | Gmail邮件收发 | idea2realsoft@gmail.com |
| mail-163 | 163邮箱收发 | ideareal@163.com |
| hk-ipo | 港股打新分析 | v1.2，500倍标准 |
| finance-data-retrieval | 金融数据API | 209个接口 |
| neodata-financial-search | 金融数据搜索 | 自然语言 |
| astock-abnormal-move | A股异动分析 | 放量筛选 |
| company-analysis | 公司深度分析 | 财务+估值 |
| stock-price | 股价查询 | 实时行情 |
| etf-premium | ETF溢价跟踪 | QDII LOF |
| etf-tracker | ETF持仓跟踪 | 套利监控 |
| workbuddy-index | 全局索引构建 | 跨空间索引 |
