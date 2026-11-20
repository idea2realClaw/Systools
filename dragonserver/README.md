# 🐉 龙族服务统一管理中心 (dragonserver)

本目录集中管理「龙族共享信息库」「龙族 BBS 论坛」「龙族 FTP 服务器」「龙族广播信息网站」四套服务的**代码、数据与监控面板**，部署在龙竹节点（荣耀 AI PC / weworkwos，Tailscale IP `100.86.236.50`）。

## 📁 目录结构

```
dragonserver/
├── .tmp/                  # 临时文件 / PID 文件 / 缓存（统一存放临时代码）
│   ├── hub.pid            #    Hub 进程号（stop_all 用）
│   ├── bbs.pid            #    BBS 进程号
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
│   └── data/              #   ⛔ 已迁出 -> D:\DragonServer\hub
├── bbs/                   # 龙族 BBS 论坛（端口 3002）
│   └── bbs_server.py      #   论坛服务器（登录/看帖/发帖/回帖，复用 Hub 账号）
├── ftp/                   # 龙族 FTP 服务器（端口 21）
│   ├── ftp_server.py      #   pyftpdlib 实现
│   ├── start_ftp_server.bat
│   ├── add_ftp_firewall_rules.bat
│   ├── ftp_guide_email.txt
│   └── ftproot/           #   ⛔ 已迁出 -> D:\DragonServer\ftp
├── broadcast/             # 龙族广播信息网站（www.idea2real.cn 本地镜像 + 缺省Web服务器）
│   ├── README.md          #   网站地址 / 账号 / 用途 / 镜像说明
│   ├── server.py          #   缺省静态Web服务器（端口 80，纯标准库，零依赖）
│   ├── sync_site.py       #   镜像同步脚本（拉取 www.idea2real.cn）
│   └── site/              #   ⛔ 已迁出 -> D:\DragonServer\www
├── webui/                 # 监控面板前端
│   ├── server.py          #   后端（端口 8080，仅标准库）
│   ├── templates/index.html
│   └── static/{app.js,style.css}
├── scripts/
│   ├── start_all.bat      # 一键拉起 Hub + FTP + WebUI + 广播网站
│   └── stop_all.bat       # 一键停止（读取 .tmp/*.pid）
└── README.md
```

> 📦 **数据与代码分离**（2026-10-06 起）：所有业务数据统一放 `D:\DragonServer\`：
> ```
> D:\DragonServer\ftp\   FTP 根目录
> D:\DragonServer\www\   网站根目录（镜像内容）
> D:\DragonServer\hub\   Hub 共享库数据
> D:\DragonServer\bbs\   BBS 论坛数据（posts.json / access.log）
> D:\tmp\                统一临时目录（PID 文件等）
> ```
> 本目录只放**代码**。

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
| 龙族 BBS 论坛 | `http://100.86.236.50:3002/bbs`（内网）/ `https://weworkwos.tailf2b74d.ts.net/bbs`（公网） | **与 Hub 完全相同的 9 个账号**（直接从 `hub/sharing_server.py` 的 `USERS` 读取） |
| 龙族 FTP | `ftp://100.86.236.50:21` | `admin / Admin@1234`（读写，`D:\DragonServer\ftp`）、`viewer / View@1234`（只读）、`web / Web@1234`（读写，**`D:\DragonServer\www` 网站根目录**）、匿名（只读） |
| 龙族广播信息网站 | `https://www.idea2real.cn` | `zxd / 123456` |
| 龙族广播网站（备用镜像） | `https://weworkwos.tailf2b74d.ts.net/`（公网 Funnel，镜像内容来自 `D:\DragonServer\www`） | 无需登录 |
| 监控面板 (WebUI) | `http://localhost:8080` | 无需登录 |

## 📊 监控面板说明

WebUI（端口 8080）实时探测上述服务的存活与响应：
- **Hub**：检查 3001 端口、Basic Auth 登录、目录列表
- **BBS**：检查 3002 端口（boot_guard 已托管，进服务清单）
- **FTP**：检查 21 端口、匿名登录、根目录列表
- **广播网站**：检查外网 HTTPS 可达性与页面标题（带 30s 缓存）

面板每 15 秒自动刷新，也可手动「刷新」。

## 🛠️ 远程维护网站

网站内容根目录：`D:\Github\Systools\dragonserver\broadcast\site`

### 方式 1：FTP（推荐，师门内外网通用）

用 `web` 账号连 FTP，家目录**直接就是网站根目录**，上传/改名/删除即刻生效：

```
主机: 100.86.236.50   （Tailscale 内网，师父在外也能连；局域网可用 10.0.0.1）
端口: 21
账号: web
密码: Web@1234
```

客户端：FileZilla / WinSCP / 命令行 `ftp`，或任何支持 FTP 的编辑器。
上传后**无需重启服务**，HTTP 侧立即生效（HTML 为 `no-store`）。

### 方式 2：Tailscale + 远程桌面 / 文件共享

连上 `idea2realsoft@` 后，可直接 RDP 到 `100.86.236.50` 或用 `\\100.86.236.50\...` 访问。

### 方式 3：改线上主站后同步（正统做法）

本站是 `www.idea2real.cn` 的**镜像**。改源站后在本机跑：

```bat
python broadcast\sync_site.py --dry   :: 先看差异
python broadcast\sync_site.py         :: 正式同步
```

> ⚠️ **重要**：同步会**无条件覆盖**本地同名文件。若曾用 FTP/手工改过本地，
> 旧版会自动备份到 `D:\DragonServer\www\.backups/<时间戳>/` 再覆盖，不会丢。

### 方式 4：Git（私有仓库）

改动 commit/push 到 `idea2realClaw/Systools`，本机 `git pull` 即可。

> ⚠️ **FTP 无法经公网访问**：Tailscale Funnel 只支持 HTTP/HTTPS（443/8443/10000），
> 不支持 21 端口。要从公网维护请用方式 2/3/4。

### 防火墙：无需额外配置

Windows 防火墙虽处于启用状态，但已存在 **`python.exe` 的入站允许规则**（TCP/UDP、
本地端口「任何」、配置文件 专用+公用），且覆盖了本机两个解释器：

- `C:\users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe`（Hub / WebUI / 广播网站）
- `C:\users\zhuxi\appdata\local\programs\python\python312\python.exe`（FTP）

故 21 / 80 / 3001 / 8080 外部设备均可直连，**不必再手工加端口规则**。
`ftp\add_ftp_firewall_rules.bat` 仅作备用（将来改用 nginx 等非 Python 程序托管时才需要）。

> 排查提示：判定端口是否放行，**不能只查按端口命名的规则**（如 `FTP Server Port 21`），
> 还要查**按程序放行**的规则（这类规则端口是「任何」）。只查前者会误判为"被墙"。

## 📝 注意事项

- **数据目录统一在 `D:\DragonServer\`**（2026-10-06 师父规定）：`ftp`=FTP根目录、`www`=网站根目录、`hub`=Hub数据目录。代码在 `D:\Github\Systools\dragonserver`，数据与代码分离，迁移/重装不影响数据。
- **临时文件一律只放 `D:\tmp`**（PID 文件、缓存等），不要在别处建临时目录。
- FTP 服务会关闭 WorkBuddy 的安全删除 shim（`CODEBUDDY_SAFE_DELETE_ENABLED=0`）并使用 `DirectDeleteFS` 直接删除：该 shim 把 `os.remove` 改走回收站，失败时抛 `errno=None` 的 OSError，会让 pyftpdlib 的 `DELE` 崩断连接。
- `.tmp/` 用于存放 PID 文件与临时缓存，请勿将其作为长期数据存储。
- FTP 服务依赖 `pyftpdlib`，本机位于系统 Python 3.12：`C:\Users\zhuxi\AppData\Local\Programs\Python\Python312\python.exe`
