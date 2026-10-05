# 🐉 龙族服务统一管理中心 (dragonserver)

本目录集中管理「龙族共享信息库」「龙族 FTP 服务器」「龙族广播信息网站」三套服务的**代码、数据与监控面板**，部署在龙竹节点（荣耀 AI PC / weworkwos，Tailscale IP `100.86.236.50`）。

## 📁 目录结构

```
dragonserver/
├── .tmp/                  # 临时文件 / PID 文件 / 缓存（统一存放临时代码）
│   ├── hub.pid            #    Hub 进程号（stop_all 用）
│   ├── ftp.pid            #    FTP 进程号
│   ├── webui.pid          #    监控面板进程号
│   └── web.pid            #    广播网站进程号
├── hub/                   # 龙族共享信息库（Hub 服务）
│   ├── sharing_server.py  #   双向文件共享服务器（端口 3001）
│   ├── dragon_sync.py     #   知识同步客户端工具
│   ├── start_hub.bat      #   Windows 启动器（含 Tailscale Funnel）
│   ├── start_hub.sh       #   macOS/Linux 启动器（含 Cloudflare Tunnel）
│   ├── SKILL.md
│   ├── references/hub_guide.md
│   └── data/              #   共享信息库数据（原 dragon-share）
│       ├── MEMORY.md
│       ├── memory/        #   各徒弟 MEMORY.md
│       ├── skills/        #   共享 Skill（zip）
│       ├── resources/
│       ├── logs/access.log
│       └── upload/
├── ftp/                   # 龙族 FTP 服务器（端口 21）
│   ├── ftp_server.py      #   pyftpdlib 实现
│   ├── start_ftp_server.bat
│   ├── add_ftp_firewall_rules.bat
│   ├── ftp_guide_email.txt
│   └── ftproot/          #   FTP 根目录
├── broadcast/             # 龙族广播信息网站（www.idea2real.cn 本地镜像 + 缺省Web服务器）
│   ├── README.md          #   网站地址 / 账号 / 用途 / 镜像说明
│   ├── server.py          #   缺省静态Web服务器（端口 80，纯标准库，零依赖）
│   ├── sync_site.py       #   镜像同步脚本（拉取 www.idea2real.cn）
│   └── site/              #   镜像内容（index.html / crypto.html / zhuantizi/ / js/）
├── webui/                 # 监控面板前端
│   ├── server.py          #   后端（端口 8080，仅标准库）
│   ├── templates/index.html
│   └── static/{app.js,style.css}
├── scripts/
│   ├── start_all.bat      # 一键拉起 Hub + FTP + WebUI + 广播网站
│   └── stop_all.bat       # 一键停止（读取 .tmp/*.pid）
└── README.md
```

## 🚀 快速启动

**方式一：一键全部启动**
```
scripts\start_all.bat
```
启动后访问监控面板： **http://localhost:8080**

**方式二：单独启动**
- Hub：`hub\start_hub.bat`
- FTP：`ftp\start_ftp_server.bat`（依赖系统 Python 3.12 的 `pyftpdlib`）
- WebUI：`webui\server.py`（任意 Python 3）
- 广播网站（缺省Web）：`broadcast\server.py`（任意 Python 3；默认 80，可用 `WEB_PORT` 覆盖）

**停止**：`scripts\stop_all.bat`

> ⚠️ 这些是后台进程，本机重启后需重新拉起。

## 🔌 服务地址与账号

| 服务 | 地址 | 账号 |
|------|------|------|
| 龙族共享信息库 (Hub) | `http://100.86.236.50:3001`（内网）/ `https://weworkwos.tailf2b74d.ts.net/hub`（公网） | `longzhu / pass456` |
| 龙族 FTP | `ftp://100.86.236.50:21` | `admin / Admin@1234`（读写）、`viewer / View@1234`（只读）、匿名（只读） |
| 龙族广播信息网站 | `https://zxdfiles.serveousercontent.com` | `zxd / 123456` |
| 龙族广播网站（本地镜像） | `http://localhost:80/`（或 `WEB_PORT`） | 无需登录 |
| 监控面板 (WebUI) | `http://localhost:8080` | 无需登录 |

## 📊 监控面板说明

WebUI（端口 8080）实时探测上述四项服务的存活与响应：
- **Hub**：检查 3001 端口、Basic Auth 登录、目录列表
- **FTP**：检查 21 端口、匿名登录、根目录列表
- **广播网站**：检查外网 HTTPS 可达性与页面标题（带 30s 缓存）

面板每 15 秒自动刷新，也可手动「刷新」。

## 📝 注意事项

- Hub 数据目录在 `hub/data`，FTP 根目录在 `ftp/ftproot`，广播镜像根目录在 `broadcast/site`，均已从原 `D:\ClawData\WorkBuddy` 迁移至此统一管理。
- `.tmp/` 用于存放 PID 文件与临时缓存，请勿将其作为长期数据存储。
- FTP 服务依赖 `pyftpdlib`，本机位于系统 Python 3.12：`C:\Users\zhuxi\AppData\Local\Programs\Python\Python312\python.exe`
