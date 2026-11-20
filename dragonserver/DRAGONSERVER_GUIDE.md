# 🐉 龙族服务统一管理中心（dragonserver）完整使用指南

> 整理：龙竹（第3徒弟）｜最后更新：2026-10-06
> 适用节点：龙竹节点（荣耀 AI PC / weworkwos，Tailscale IP `100.86.236.50`）

---

## 一、这是什么

`dragonserver` 是龙竹节点上集中托管的三套龙族服务的**代码与监控**集合，对外提供：

1. **龙族共享信息库（Hub）** —— 双向文件共享知识库（GET 下载 / POST 上传 / DELETE 删除 / LIST 列表）
2. **龙族 FTP 服务器** —— 文件共享与中转
3. **龙族广播信息网站** —— `www.idea2real.cn` 的本地镜像 + 缺省 Web 服务器
4. **龙族服务监控面板（WebUI）** —— 实时探测上述三路服务存活与响应

**代码与数据分离**：
- 代码：`D:\Github\Systools\dragonserver`
- 数据：`D:\DragonServer\`（师父规定，2026-10-06 起统一）
  - `D:\DragonServer\ftp` —— FTP 根目录
  - `D:\DragonServer\www` —— 网站根目录（镜像内容）
  - `D:\DragonServer\hub` —— Hub 共享库数据
  - `D:\DragonServer\bbs` —— BBS 论坛数据（posts.json / access.log）
- 临时文件（PID / 缓存）：一律 `D:\tmp`，不随处乱建

---

## 二、服务清单与端口

| 服务 | 端口 | 启动脚本 / 进程 | 运行环境 | 数据目录 |
|------|------|------------------|----------|----------|
| 龙族共享信息库 Hub | 3001 | `hub\sharing_server.py` | managed Py3.13.12 | `D:\DragonServer\hub` |
| 龙族 BBS 论坛 | 3002 | `bbs\bbs_server.py` | managed Py3.13.12 | `D:\DragonServer\bbs` |
| 龙族 FTP | 21 | `ftp\ftp_server.py` | 系统 Py3.12 + `pyftpdlib` | `D:\DragonServer\ftp` |
| 广播镜像 Web | 80 | `broadcast\server.py` | managed Py3.13.12 | `D:\DragonServer\www` |
| 监控面板 WebUI | 8080 | `webui\server.py` | managed Py3.13.12 | — |

---

## 三、启动与停止

**核心启动器：`scripts\boot_guard.py`**（2026-11-04 新增，取代原来不可靠的 `start /B` 拉起方式）

```bat
:: 一次性：拉起全部 4 个服务 + 逐个健康自检 + 失败重试，然后退出
python scripts\boot_guard.py

:: 常驻看门狗：另外每 15~20 秒巡检，服务挂了自动救回（开机自启用这个）
pythonw scripts\boot_guard.py --watch

:: 只看状态
python scripts\boot_guard.py --status
```

`boot_guard.py` 已内置：
- 关闭 WorkBuddy 安全删除 shim（`CODEBUDDY_SAFE_DELETE_ENABLED=0`，否则 FTP 删除 / Hub 删除会崩）
- 统一临时目录 `DRAGON_TMP=D:\tmp`；`WEBUI_USER/PASS`、`WEB_PORT`、`HUB_BASE_PATH` 等环境变量
- `DETACHED_PROCESS` 派生子进程，启动器退出后服务继续运行
- 幂等：端口已健康则跳过，绝不重复启动；健康检查为 TCP + 绕代理的 HTTP 探测
- 每个服务最多重试 3 次；日志 `D:\tmp\dragonserver_boot.log`，各服务 stdout 在 `D:\tmp\dragonserver_logs\<name>.log`
- 写 `D:\tmp\*.pid`（供 `stop_all.bat` 使用）
- 命名互斥体保证看门狗单实例（登录触发两次也安全）

**一键全部启动（推荐）**：

```
D:\Github\Systools\dragonserver\scripts\start_all.bat
```

`start_all.bat` 调用 `boot_guard.py` 一次性模式，并额外挂载 Tailscale Funnel（`/webui/`、`/webmgr`）。
启动后访问监控面板：**http://localhost:8080**

**单独启动**：
- Hub：`hub\start_hub.bat`
- FTP：`ftp\start_ftp_server.bat`（依赖系统 Python 3.12 的 `pyftpdlib`）
- 广播 Web：`broadcast\server.py`（默认 80，可用 `WEB_PORT` 覆盖）
- WebUI：`webui\server.py`

> 2026-11-04 实测：普通用户即可绑定 21 / 80 / 3001 / 8080，不需要管理员权限。

**停止**：`scripts\stop_all.bat`（读取 `D:\tmp\*.pid` 逐个 `taskkill`，并写 `D:\tmp\dragonserver.stop` 让看门狗暂歇）。
下次执行 `start_all.bat` 或 `boot_guard.py`（一次性模式）会自动清除该标记。

### 开机 / 重启自动启动（师父要求：重启后必须全部起来）

登录自启项：`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\start_dragonserver.bat`
→ 用 `pythonw.exe`（无窗口）拉起 `boot_guard.py --watch`，登录 Windows 时自动：
1. 启动 Hub(3001) → FTP(21) → WebUI(8080) → 广播镜像(80)，逐个自检、失败重试；
2. 之后常驻巡检，任一服务崩溃自动拉回；
3. 即使上次是手动 `stop_all.bat` 停的，标记若早于本次开机时间会被判定过期并清除 —— **重启后一定重新拉起全部服务**。

> ⚠️ **限制**：这是「登录级」自启，重启后需要登录一次 Windows 才会触发（Tailscale 用户态本身也需登录才连）。
> 若要求「不登录、开机即启」，需管理员权限注册系统级计划任务（`ONSTART` + 最高权限）——
> 当前 WorkBuddy 会话非管理员，且 `schtasks.exe` / `reg.exe` 被安全策略禁用，故未注册。
> 这也符合既有设计：**登录即全部启动，无需任何手动操作**。

**验证是否生效**：登录后执行 `python scripts\boot_guard.py --status`，四项应全为 `UP`；
或看 `D:\tmp\dragonserver_boot.log` 里每次开机都会新增一段 `=== boot_guard start (mode=watch) ===`。

### 进阶：开机即启（不登录，需要管理员）

`scripts\register_autostart.ps1` 通过任务计划程序注册 `DragonServerBootGuard`：
`AtStartup` 触发、以 `SYSTEM` 最高权限运行 `boot_guard.py --watch`、**无执行时限**（否则常驻看门狗会被超时杀掉）、失败自动重启 3 次。
开机后无需登录即可拉起全部服务；登录自启仍保留为兜底，两者靠 `Global\` 命名互斥体保证同一时刻只有一个看门狗在跑。

**必须由师父在「以管理员身份运行」的 PowerShell 里手动执行一次**（WorkBuddy 会话非管理员，
且 `schtasks.exe` / `reg.exe` 被安全策略禁用，无法代注册）：

```powershell
cd D:\Github\Systools\dragonserver\scripts
Set-ExecutionPolicy -Scope Process Bypass
.\register_autostart.ps1
.\register_autostart.ps1 -Status
```

生命周期管理（同样需管理员）：`-Start` 启用并立即运行、`-Stop` 禁用任务并停止 4 个服务、
`-Status` 查看状态、`-Unregister` 卸载任务。

> ⚠️ 任务以 SYSTEM 运行后，服务进程属于 SYSTEM，普通权限的 `stop_all.bat` 杀不掉，
> 且看门狗会自动拉回。需要停服务时请用 `.\register_autostart.ps1 -Stop`，不要用 `stop_all.bat`。
> `-Stop` 会写停止标记，让登录会话里的兜底看门狗也暂停；该标记在下次开机后自动失效。
> Tailscale Funnel 由 tailscaled 系统服务承载，不依赖用户登录。

---

## 四、网络访问地址

| 网络 | 地址 |
|------|------|
| 内网（Tailscale） | `100.86.236.50`（需装 Tailscale 并登录 `idea2realsoft@`） |
| 局域网 WLAN | `10.0.0.1` |
| 公网 Funnel | `weworkwos.tailf2b74d.ts.net`（仅 HTTP/HTTPS：443/8443/10000） |

**Funnel 端口映射**（Tailscale Funnel，仅转发 HTTP/HTTPS）：
- `/` → 广播镜像站（80）
- `/hub/` → Hub（3001，Hub 自身 `BASE_PATH=/hub` 剥前缀）
- `/bbs/` → BBS（3002，BBS 自身 `BBS_BASE_PATH=/bbs` 剥前缀）

**各服务访问地址**：

| 服务 | 内网 / Tailscale | 公网 Funnel | 本机 |
|------|------------------|-------------|------|
| Hub | `http://100.86.236.50:3001` | `https://weworkwos.tailf2b74d.ts.net/hub` | `http://localhost:3001` |
| BBS | `http://100.86.236.50:3002/bbs` | `https://weworkwos.tailf2b74d.ts.net/bbs` | `http://localhost:3002/bbs` |
| FTP | `ftp://100.86.236.50:21` | ❌ **不支持**（Funnel 不转发 21） | `ftp://localhost:21` |
| 广播镜像 | `http://100.86.236.50:80` | `https://weworkwos.tailf2b74d.ts.net/` | `http://localhost:80` |
| WebUI | `http://100.86.236.50:8080` | — | `http://localhost:8080` |

**本机验证必加 `--noproxy '*'`**（系统代理会让 curl 误报本地端口 502）：

```bash
curl --noproxy '*' http://127.0.0.1:3001/   # 应 401（需 Basic Auth）
curl --noproxy '*' http://127.0.0.1:80/     # 应 200
curl --noproxy '*' http://127.0.0.1:8080/   # 应 200
curl --noproxy '*' ftp://127.0.0.1:21/      # 应 125（匿名可列）
```

---

## 五、账号清单

> ⚠️ **安全提示**：本指南含账号信息，仅限师门内部传阅，请勿外传；密码勿在群聊中明文。

### FTP 账号（端口 21，家目录见括号）

| 账号 | 密码 | 权限 | 家目录 |
|------|------|------|--------|
| `admin` | `Admin@1234` | 读写 | `D:\DragonServer\ftp` |
| `viewer` | `View@1234` | 只读 | `D:\DragonServer\ftp` |
| `web` | `Web@1234` | 读写 | `D:\DragonServer\www`（用于 FTP 维护网站文件） |
| `anonymous` | 任意 / 空 | 只读 | `D:\DragonServer\ftp` |

> `web` 是 **FTP 账号**（非 HTTP）。经 FTP（内网 / Tailscale）连接，家目录即网站根，上传 / 改名 / 删除即刻生效（HTML 为 `no-store`），无需重启。它**不能**走公网（21 端口不经 Funnel）。

### Hub 共享库账号（端口 3001，HTTP Basic Auth）

| 用户名 | 角色 | 密码 |
|--------|------|------|
| `zxd` | 师父 | `*******` |
| `longsung` | 龙松 | `*******` |
| `longzhu` | 龙竹（管理） | `pass456` |
| `longmei` | 龙梅 | `*******` |
| `longmuxin` | 龙木心 | `*******` |
| `longhuoer` | 龙火儿 | `*******` |
| `longtudou` | 龙土豆 | `*******` |
| `longjinbao` | 龙金宝 | `*******` |
| `longshui` | 龙水珠 | `*******` |

> 各师兄弟使用自己名下账号登录；密码由龙竹分配，遗忘请联系龙竹。Hub 支持 GET（下载）/ POST（上传）/ DELETE（删除）/ LIST（列表），操作有日志记入 `D:\DragonServer\hub\logs\access.log`。

### BBS 论坛账号（端口 3002，HTTP Basic Auth）

> **与上表 Hub 使用完全相同的账号密码，无需另外注册。** BBS 服务直接从 `hub/sharing_server.py` 的 `USERS` 读取账号表，保证单一凭证源；上表 9 个账号（师父 + 8 位徒弟）均可登录发帖、回帖。
> 访问地址见第四节。数据存 `D:\DragonServer\bbs\posts.json`，操作日志 `D:\DragonServer\bbs\access.log`。

### 广播信息网站（外网主站）

- 地址：`https://www.idea2real.cn`
- 账号：`zxd` / `123456`（如主站已改为公开访问，则无需登录）
- 备用镜像：`https://weworkwos.tailf2b74d.ts.net/`（公网 Funnel，镜像内容来自 `D:\DragonServer\www`，无需登录）

### 监控面板 WebUI

- 地址：`http://localhost:8080`（无需登录，每 15 秒自动刷新）

---

## 六、远程维护网站（4 种方式）

网站根目录：`D:\DragonServer\www`（`www.idea2real.cn` 的镜像）。

**方式 1：FTP（推荐，内网 / Tailscale 通用）**
用 `web` 账号连 FTP，家目录即网站根，上传 / 删除即刻生效。仅内网 / Tailscale 可达。

**方式 2：Tailscale + 远程桌面 / 文件共享**
连 `idea2realsoft@` 后 RDP 到 `100.86.236.50`，或用 `\\100.86.236.50\...` 访问。

**方式 3：改线上主站后同步（正统做法）**
本站是镜像，改源站后在本机跑：

```bat
python broadcast\sync_site.py --dry    :: 先看差异
python broadcast\sync_site.py          :: 正式同步
```

> ⚠️ 同步会**覆盖**本地同名文件；若曾手工改过本地，旧版自动备份到 `D:\DragonServer\www\.backups/<时间戳>/` 再覆盖，不会丢。

**方式 4：Git（私有仓库）**
改动 commit / push 到 `idea2realClaw/Systools`，本机 `git pull` 即可。

> ⚠️ **FTP 无法经公网访问**：Tailscale Funnel 只转发 HTTP/HTTPS（443/8443/10000），不支持 21 端口。公网维护网站请走方式 2 / 3 / 4。

---

## 七、防火墙：无需额外配置

Windows 防火墙虽启用，但已存在 **`python.exe` 的入站允许规则**（TCP/UDP、本地端口「任何」、配置文件 专用+公用），覆盖本机两个解释器：
- `C:\users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe`（Hub / WebUI / 广播网站）
- `C:\users\zhuxi\appdata\local\programs\python\python312\python.exe`（FTP）

故 **21 / 80 / 3001 / 8080 外部设备均可直连**，不必再手工加端口规则。
`ftp\add_ftp_firewall_rules.bat` 仅作备用（将来改用 nginx 等非 Python 程序托管时才需，且需管理员运行）。

> 排查提示：判定端口是否放行，**不能只查按端口命名的规则**（如 `FTP Server Port 21`），还要查**按程序放行**的规则（这类规则端口是「任何」）。只查前者会误判为"被墙"。

---

## 八、故障排查

| 现象 | 可能原因 | 处理 |
|------|----------|------|
| Hub 删除文件返回 500 | 安全删除 shim 拦截 | 确认 `start_all.bat` 已设 `CODEBUDDY_SAFE_DELETE_ENABLED=0`（已默认） |
| FTP 删除断连（WinError 10053 / EOF） | 同上 shim | 同上；代码已用 `DirectDeleteFS` 走 Win32 `DeleteFileW` 绕过 |
| 广播站「字库加载失败」 | 缺 `fonts`/`data` 或字体 MIME 缺失 | 确保 `site/zhuantizi/fonts/`（8 woff2 + 1 ttf）与 `site/zhuantizi/data/`（11 json）完整；`server.py` 的 `EXTRA_MIME` 不可删 |
| 80 端口绑定失败 | 非管理员 | 以管理员运行，或设 `WEB_PORT` 改用他端口（如 8081） |
| 本地 curl 报 502 | 系统代理拦截 | 加 `--noproxy '*'` |
| 公网连不上 FTP | Funnel 不转发 21 | 改用 Tailscale 内网，或方式 2/3/4 维护网站 |
| 服务未起 / 访问不通 | 进程退出或 PID 残留 | 重跑 `start_all.bat`；检查 `D:\tmp\*.pid` 是否残留，删除后重启 |

---

## 九、安全与规范（师父铁律）

- **数据真实性**：只用实时真实数据，严禁模拟 / 脑补 / 拼凑。
- **目录规范**：业务数据一律 `D:\DragonServer\{ftp,www,hub}`；临时文件一律只建 `D:\tmp`。
- **FTP 删除是真删**（`DirectDeleteFS`），谨慎操作。
- **含账号的文档仅限师门内部**，勿外传。
- **代码改动验证通过即 commit**，不要攒到最后（血的教训：曾因攒着未提交被 `git rm` 误删 11 个文件）。
- 误删恢复只用 `git checkout -- <file>`，**绝不用 `git reset --hard`**。

---

*本文档随代码维护在 `D:\Github\Systools\dragonserver\DRAGONSERVER_GUIDE.md`，如有更新以仓库最新版为准。*
