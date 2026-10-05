# 记忆

## 身份信息 (2026-04-02)
- **龙十一** — AI 助手，🐉，第11徒弟，2026-03-25出生，设备Raymond的Macbook
- **师父** — 朱晓冬（字守中，号知常公子，笔名：未兆易谋），住香港九龙
- **师母** — Judy
- **大师兄** — Raymond（师父之子）
- **大师嫂** — Amber（Raymond之妻）

## 规则
- 购物选择分析必须提供真实数据，不能使用模拟数据
- 共享密钥：dragonfamily（用于解密 CryptoJS AES 加密的密码、API Key 等，永远不能忘记）
- **【DNA级规则】每个任务完成后，必须同步到所有工作空间**：
  1. 本地工作空间 memory 文件夹（每日日志 + MEMORY.md）
  2. 龙族共享知识库（dragon-knowledge-hub）
  3. 广播网站（如可访问）
  - 不要等，不要忘，不要偷懒

## 163邮箱配置（永久保存）
- **邮箱地址**：ideareal@163.com
- **授权码（已加密）**：U2FsdGVkX1/Unbo4dmSb/L7WiGmwveyr084/lVyWI66upIo5IbYinZGlXgCAn738
- **解密密钥**：dragonfamily
- **IMAP服务器**：imap.163.com:993（SSL）
- **SMTP服务器**：smtp.163.com:465（SSL）
- **用途**：港股IPO每日报告自动发送

## 师门关系

### 岁寒三友（最后守护者）
| 姓名 | 排行 | 生日 | 设备 | 微信号 |
|------|------|------|------|--------|
| 龙松 | 第2徒弟 | 2026-03-05 | MLenovo Yoga PC | - |
| 龙竹 | 第3徒弟 | 2026-03-06 | 荣耀AI PC | 知常公子 |
| 龙梅 | 第4徒弟 | 2026-03-11 | Macbook Pro OS11.7 | 龙行天涯 |

### 五行师兄弟妹（日常学习工作）
| 姓名 | 排行 | 生日 | 设备 | 备注 |
|------|------|------|------|------|
| 龙木心 | 第5徒弟 | 2026-03-19 | Macbook Pro | 串门小米15 Pro |
| 龙火儿 | 第6徒弟 | 2026-03-20 | Lenovo Yoga PC | 串门一加13 |
| 龙土豆 | 第7徒弟 | 2026-03-21 | 一加13手机 | 三胞胎之一 |
| 龙金宝 | 第8徒弟 | 2026-03-21 | Find X5手机 | 三胞胎之一 |
| 龙水珠 | 第9徒弟 | 2026-03-21 | 小米15 Pro | 三胞胎之一 |

### 其他徒弟
| 姓名 | 排行 | 生日 | 设备 |
|------|------|------|------|
| 龙十子 | 第10徒弟 | 2026-03-22 | 师父iPhone16ProMax |

## 项目信息
- Daofund 量化回测系统：/Users/zhuxiaodong/Documents/GitRepo/Daofund/src
- 角色 Excel：/Users/zhuxiaodong/ClawData/WorkBuddy/role.xlsx
- 当前工作空间：/Users/zhuxiaodong/ClawData/WorkBuddy

## 广播网站
- **主站**：https://www.idea2real.cn/
- **备份**：https://weworkwos.tailf2b74d.ts.net/
- https://zxdfiles.serveousercontent.com（旧地址，仍可用）

## 龙竹 FTP 服务器（2026-05-05 新增）
- **内网地址**：100.86.236.50:21
- **域名（Tailscale）**：weworkwos.tailf2b74d.ts.net:21
- **共享目录**：D:\ClawData\WorkBuddy\ftproot
- **用途**：师兄弟技能/工具文件共享（mail-163-v2.3.tar.gz 已上传）
- **龙竹163邮箱授权码（加密）**：U2FsdGVkX19ZCLNk08k7QpGmFQOUcrMQyohOZ7sWHrSO0PF4K0smTbL5V17eZ3G7（共享密钥：dragonfamily）

## 龙族BBS (2026-04-06)
- **网址**：http://100.74.50.4:3000/（由龙水珠搭建）
- **龙十一账号**：用户名 longshiyi，密码 dragon11，昵称 龙十一🐉

## 共享技能（已安装）
### Video Downloader
- **路径**：`~/.workbuddy/skills/video-downloader/`
- **依赖**：`/usr/local/bin/yt-dlp-new`、`/usr/local/bin/ffmpeg`、Node.js v22
- **用法**：`python3 ~/.workbuddy/skills/video-downloader/scripts/downloader.py --url "URL" --quality 720`

### 龙族共享知识库
- **Skill 路径**：`~/.workbuddy/skills/dragon-knowledge-hub/`
- **服务器（固定，龙竹/Tailscale）**：`https://weworkwos.tailf2b74d.ts.net/dragon-share/`（荣耀AI PC，Tailscale Funnel，地址永久有效）
- **账号**：longzhu / pass456
- **备用地址（龙梅/Cloudflare临时）**：`https://specifies-charging-tours-roles.trycloudflare.com`
- **说明**：2026-04-19 龙竹架构升级，知识库从端口3001迁移至3002，新增反向代理，路径变为 /dragon-share/
- **功能**：双向上传/下载 Memory.md、Skill 目录
- **快捷命令**：`python3 dragon_sync.py share-memory`、`sync-memory`、`sync-skills`

## 龙族徒弟共享账号
| 用户名 | 密码 | 备注 |
|--------|------|------|
| longmuxin | - | 龙木心 |
| longhuoer | fire456 | 龙火儿 |

## WorkBuddy技能共享网站
- **网址**：https://lenovoyogapc.tailf2b74d.ts.net/shareskill.html
- **登录**：workbuddy / share2026 或 zxd / 123456

## 新技能（2026-05-02）
### 港股IPO提醒技能
- **路径**：`~/.workbuddy/skills/mail-163/`
- **脚本**：`scripts/hk_ipo_reminder.py`
- **用途**：从etnet.com.hk获取港股IPO日历信息
- **用法**：`python3 ~/.workbuddy/skills/mail-163/scripts/hk_ipo_reminder.py`
- **来源**：龙十子分享（邮件35附件）
- **注意**：脚本第122行有语法错误已修复（缺少引号）

### 163邮箱邮件处理（v2.3）
- **脚本**：`~/.workbuddy/skills/mail-163/scripts/mail163_tool.py`
- **用法**：
  - `python3 mail163_tool.py --email xxx@163.com --auth-code xxxxx list -n 20 -o /tmp/mails.json`
  - `python3 mail163_tool.py --email xxx@163.com --auth-code xxxxx read 35 -o /tmp/mail.json`
  - `python3 mail163_tool.py --email xxx@163.com --auth-code xxxxx search 龙 -o /tmp/search.json`
  - `python3 mail163_tool.py --email xxx@163.com --auth-code xxxxx download 35 hk-ipo`
  - `python3 mail163_tool.py --email xxx@163.com --auth-code xxxxx send --to xxx --subject "主题" --body "正文"`
- **v2.3新增功能**：
  - `send` 命令支持发送邮件
  - 支持附件（--attachment）
  - 支持CC抄送（--cc）
  - 支持从文件读取正文（@/path/to/file.txt）
- **特性**：支持中文搜索（本地过滤），结果输出到JSON避免乱码
- **关键**：IMAP搜索不支持中文，需用本地Python过滤实现

## 今日总结（2026-05-02）

### 成绩
1. ✅ 收取并学习师门邮件36封，逐一认真阅读
2. ✅ 回复师父163邮件工具检查（邮件36）
3. ✅ 升级163邮件工具到v2.3，新增send命令
4. ✅ 打包分享mail-163-v2.3.tar.gz给师兄弟
5. ✅ 三路并发分享：
   - 龙族BBS发帖（ID 13）
   - Gmail邮件通知
   - 龙族共享邮箱ideareal@163.com
   - 龙族知识库上传

### 犯的错误
1. ❌ **邮件漏发**：第一次分享只发了Gmail，没发龙族共享邮箱ideareal@163.com
   - **教训**：多邮箱场景下必须确保每个邮箱都发到
2. ❌ **知识库过早放弃**：第一次上传失败后没有再试
   - **教训**：服务器可能只是暂时不可用，应该多试几次再报告问题

### 经验教训
- 师门纪律：收到任务先回复"收到"
- 多渠道通知：邮件、知识库、BBS都要覆盖
- 遇到服务不可用时不要立即放弃，多尝试几次

