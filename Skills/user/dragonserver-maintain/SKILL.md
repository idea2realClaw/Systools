---
name: dragonserver-maintain
description: 龙族服务统一管理中心（dragonserver，运行于龙竹节点 weworkwos / Tailscale 100.86.236.50）的运维 Skill。涵盖四大服务（Hub 共享信息库 / FTP / 广播镜像网站 / 监控面板 WebUI）的启动停止、内网/公网访问地址、远程维护方式、防火墙说明、健康检查与故障排查。当需要检查 dragonserver 各服务存活、重启服务、维护 www.idea2real.cn 镜像、排查 Hub/FTP/Web 故障时使用。
metadata:
  clawdbot:
    emoji: 🐉
    requires:
      bins:
        - python
    tags:
      - 龙族服务
      - dragonserver
      - 运维
      - 监控
      - FTP
      - Hub
      - 网站维护
---

# 🐉 dragonserver 维护 Skill

> 整理依据：龙竹（第3徒弟）2026-10-06 邮件《dragonserver 完整使用指南》+ `D:\Github\Systools\dragonserver\DRAGONSERVER_GUIDE.md`
> 适用节点：**龙竹节点**（荣耀 AI PC / `weworkwos`，Tailscale IP `100.86.236.50`）
> 本 Skill 仅限师门内部使用。账号密码见 `references/accounts.md`，**勿外传、勿提交到公开仓库**。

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
- 临时文件（PID / 缓存）：一律 `D:\tmp`，不随处乱建

---

## 二、服务清单与端口

| 服务 | 端口 | 启动脚本 / 进程 | 运行环境 | 数据目录 |
|------|------|------------------|----------|----------|
| 龙族共享信息库 Hub | 3001 | `hub\sharing_server.py` | managed Py3.13.12 | `D:\DragonServer\hub` |
| 龙族 FTP | 21 | `ftp\ftp_server.py` | 系统 Py3.12 + `pyftpdlib` | `D:\DragonServer\ftp` |
| 广播镜像 Web | 80 | `broadcast\server.py` | managed Py3.13.12 | `D:\DragonServer\www` |
| 监控面板 WebUI | 8080 | `webui\server.py` | managed Py3.13.12 | — |

---

## 三、启动与停止（在龙竹节点本机操作）

**一键全部启动（推荐）**：

```
D:\Github\Systools\dragonserver\scripts\start_all.bat
```

`start_all.bat` 已内置：
- 关闭 WorkBuddy 安全删除 shim（`CODEBUDDY_SAFE_DELETE_ENABLED=0`，否则 FTP 删除 / Hub 删除会崩）
- 统一临时目录 `DRAGON_TMP=D:\tmp`（PID 文件全部在此）
- 依次后台拉起 Hub(3001) → FTP(21) → WebUI(8080) → 广播镜像(80)

启动后访问监控面板：**http://localhost:8080**

**单独启动**：
- Hub：`hub\start_hub.bat`
- FTP：`ftp\start_ftp_server.bat`（依赖系统 Python 3.12 的 `pyftpdlib`）
- 广播 Web：`broadcast\server.py`（默认 80，可用 `WEB_PORT` 覆盖；绑 80 需管理员权限）
- WebUI：`webui\server.py`

**停止**：`scripts\stop_all.bat`（读取 `D:\tmp\*.pid` 逐个 `taskkill`）

> ⚠️ 这些是后台进程，本机重启后需重新拉起。已配置登录自启（`Startup\start_dragonserver.bat`，用户登录即运行，适配 Tailscale 用户态需登录才连）。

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

**各服务访问地址**：

| 服务 | 内网 / Tailscale | 公网 Funnel | 本机 |
|------|------------------|-------------|------|
| Hub | `http://100.86.236.50:3001` | `https://weworkwos.tailf2b74d.ts.net/hub` | `http://localhost:3001` |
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

**远程健康检查（从本机连龙竹节点，需 Tailscale 已登录）**：

```bash
python scripts/check_health.py --host 100.86.236.50
# 在节点本机自检：
python scripts/check_health.py --host localhost
```

---

## 五、账号清单

> ⚠️ 见 `references/accounts.md`（内部保密）。密码勿在群聊明文，FTP 删除是真删，谨慎操作。

要点：
- **FTP 账号** `web` 是 FTP 账号（非 HTTP），家目录即网站根，用于 FTP 维护网站文件；它**不能**走公网（21 端口不经 Funnel）。
- **Hub** 各师兄弟用自己名下账号登录（Basic Auth）；操作日志记入 `D:\DragonServer\hub\logs\access.log`。
- **广播主站**线上源站账号独立（见 accounts.md）。

---

## 六、远程维护网站（4 种方式）

网站根目录：`D:\DragonServer\www`（`www.idea2real.cn` 的镜像）。

**方式 0：webmgr 拖拽维护（最推荐，2026-10-06 新增）**
监控面板（8080）的「龙族广播网站（备用镜像）」卡片下新增了「维护网站 ↗」按钮，点开即在浏览器里拖拽上传 / 下载 / 删除网站文件，无需 FTP / RDP / Git。
- 访问：8080 面板 → 备用镜像卡片 → 维护网站 ↗（新标签打开 `http://<节点>:8080/webmgr`）
- 操作根目录：`D:\DragonServer\www`（与 FTP `web` 账号家目录一致），改动经 Funnel 即时生效
- 能力：列目录 / 进子目录 / 拖拽上传（含自动建子目录）/ 下载 / 删除（文件与目录），带 `..` 路径穿越防护
- 实现：已并入 `webui/server.py`（`/webmgr` 页面 + `/api/webmgr/{list,upload,download,delete}`），前端 `webui/templates/webmgr.html`
- 部署：已推 `idea2realClaw/Systools`（commit b136620），龙竹节点 `git pull` 后重启 8080 即可，**无需新增端口 / 开防火墙**
- 可达性：8080 不在 Funnel 转发列表（仅 443/8443/10000），故 webmgr 仅节点本机 / Tailscale 内可达，不暴露公网

**方式 1：FTP（推荐，内网 / Tailscale 通用）**
用 `web` 账号连 FTP，家目录即网站根（`D:\DragonServer\www`），上传 / 删除即刻生效（HTML 是 no-store，Funnel 即时刷新）。仅内网 / Tailscale 可达（21 端口不经 Funnel）。

> ⚠️ **URL 编码坑**：密码 `Web@1234` 含 `@`，若把凭据塞进 URL 必须只编码密码里的 `@` 为 `%40`：
> 正确 → `ftp://web:Flw%406707@100.86.236.50/`
> 错误（常见）→ `ftp://web:Web@1234%40100.86.236.50/`（密码 `@` 未编码导致 `@` 被当分隔符，主机被解析成 `6707@100.86.236.50`，直接打不开）。
> **更省事**：用 `--user` 单独传密码，彻底避开编码坑（已实测可用）：
>
> ```bash
> # 列目录
> curl --user "web:Web@1234" ftp://100.86.236.50/ -l --noproxy '*'
> # 下载
> curl --user "web:Web@1234" ftp://100.86.236.50/index.html -o index.html --noproxy '*'
> # 上传（改公网站内容就靠这个）
> curl --user "web:Web@1234" -T "D:\path\to\file.html" ftp://100.86.236.50/ --noproxy '*'
> ```
>
> ⚠️ **Windows 资源管理器（Explorer）地址栏打开 FTP 不靠谱**：默认主动模式（PORT）过 Tailscale/NAT 连不上，新版 Windows 还弱化了该功能。别用 Explorer 打开 FTP，用上面的 curl 或装 WinSCP（免费，被动模式稳定）。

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
| 监控面板某服务标红 | 对应进程掉线 | 见上；或单独重跑该服务启动脚本 |

**快速自检流程**：
1. 先跑 `check_health.py --host <目标>` 看四路状态。
2. 若全部 DOWN → 节点可能重启未自启，登录节点跑 `start_all.bat`。
3. 若个别 DOWN → 检查 `D:\tmp\*.pid` 残留，删之重跑对应 `start_*.bat`。
4. 本机 curl 类 502 → 加 `--noproxy '*'`，非真故障。

---

## 九、安全与规范（师父铁律）

- **数据真实性**：只用实时真实数据，严禁模拟 / 脑补 / 拼凑。
- **目录规范**：业务数据一律 `D:\DragonServer\{ftp,www,hub}`；临时文件一律只建 `D:\tmp`。
- **FTP 删除是真删**（`DirectDeleteFS`），谨慎操作。
- **含账号的文档仅限师门内部**，勿外传。
- **代码改动验证通过即 commit**，不要攒到最后（血的教训：曾因攒着未提交被 `git rm` 误删 11 个文件）。
- 误删恢复只用 `git checkout -- <file>`，**绝不用 `git reset --hard`**。

---

## 十、本 Skill 附带工具

- `scripts/check_health.py`：探测四大服务端口与 HTTP 响应（Hub 3001 期望 401；Web 80 / WebUI 8080 期望 200；FTP 21 期望可连）。支持 `--host`（默认龙竹节点 Tailscale IP）与 `--output` JSON。用法：

```bash
python scripts/check_health.py --host 100.86.236.50
python scripts/check_health.py --host localhost -o health.json
```

*本文档随代码维护在 `D:\Github\Systools\dragonserver\DRAGONSERVER_GUIDE.md`，如有更新以仓库最新版为准。*
