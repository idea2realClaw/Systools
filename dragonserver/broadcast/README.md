# 📢 龙族广播信息网站

师父发布广播信息、各徒弟下载最新记忆文件的中枢网站。

## 一、远端主站（仅监控）

| 项目 | 内容 |
|------|------|
| **网址** | https://zxdfiles.serveousercontent.com |
| **登录** | 用户名 `zxd` / 密码 `123456` |
| **用途** | 师父发布广播信息，所有徒弟可到此下载最新共享记忆（MEMORY.md 等） |
| **备注** | 定期检查此网址获取最新共享记忆；站点由 Cloudflare Tunnel 托管，属于远端服务，**无本地代码可迁移**，仅由监控面板探测其存活与标题 |

> 监控面板的「龙族广播信息网站」卡片即实时探测该 URL 的可达性与 `<title>`，需本机具备外网访问能力。

## 二、本地镜像 + 缺省 Web 服务器（新增）

为提升可用性（外网不可达时仍可用）并作为 dragonserver 的统一入口落地页，已将 `https://www.idea2real.cn`（师父广播主站）的**全部静态内容**镜像到本目录 `site/`，并由 `server.py` 作为**缺省 Web 服务器**对外提供。

| 项目 | 内容 |
|------|------|
| **Web 服务器** | `broadcast/server.py`（纯标准库，零依赖） |
| **站点根目录** | `broadcast/site/` |
| **默认端口** | `80`（HTTP 缺省端口）；可用环境变量 `WEB_PORT` 覆盖（绑定 80 需管理员权限，失败时会明确提示改用其它端口） |
| **本地访问** | `http://localhost:80/`（或 `http://localhost:<WEB_PORT>/`） |
| **监听地址** | `0.0.0.0`，可被局域网 / Tailscale 内网访问 |
| **启动** | 已纳入 `scripts/start_all.bat`（第 4 项）；停止见 `scripts/stop_all.bat` |
| **进程记录** | `.tmp/web.pid`（供 `stop_all.bat` 停止） |

### 镜像内容（`site/` 目录）

| 路径 | 说明 | 来源 |
|------|------|------|
| `index.html` | 主站首页（CSS 全内联，自包含） | `/` |
| `crypto.html` | 加密箱（共享密钥加解密工具） | `/crypto.html` |
| `zhuantizi/index.html` + `css/` + `js/` + `icons/` + `manifest.json` | 篆体字转换工具 | `/zhuantizi/` |
| **`zhuantizi/fonts/`** | **篆/草/金/甲骨四体字库**：8 个 `*.woff2`（mini 常用字 + full 全集，最大 6.8MB，合计约 20MB）+ CSS 引用的 `LXGWSeal-Regular.ttf` | `/zhuantizi/fonts/` |
| **`zhuantizi/data/`** | **字库元数据**：各体 `*-covered.json`/`*-mini.json`、`seal-online.json`、简繁映射 `simp_to_trad.json`/`s2t-complete.json` | `/zhuantizi/data/` |
| `js/crypto-js.min.js` | CryptoJS 4.2.0（已本地化，离线可用） | 原 CDN 引用已改为本地 |

> `crypto.html` 原先依赖 `cdnjs.cloudflare.com` 的 CryptoJS，已将其下载至 `site/js/crypto-js.min.js` 并改写引用，保证**完全离线可用**。`zhuantizi` 页内指向外部字典（汉达、汉典）的链接保留为外链，不影响离线核心功能。

> ⚠️ **`zhuantizi/fonts/` 与 `zhuantizi/data/` 是页面运行必需，缺一即"字库加载失败"**。
> 早期镜像曾只抓了 html/css/js/图标而漏掉这两个目录，页面打开后一直卡在「字库加载中」。
> 现已全部补齐并写入 `sync_site.py` 的 `MANIFEST`（共 30 项），后续同步不会再漏。
>
> ⚠️ **两个必须保留的服务器行为**（`server.py`，改坏了同样会"字库加载失败"）：
> 1. **字体 MIME**：Python 标准库 `mimetypes` 不认识 `.woff2/.woff/.ttf/.otf`，会降级成
>    `application/octet-stream` 而被部分浏览器拒绝加载。`server.py` 已用 `EXTRA_MIME` 补齐为
>    `font/woff2` 等，**不可移除**。
> 2. **缓存策略**：篆体字字库全集合计约 20MB，若一律 `no-store` 则每次访问都重新下载，
>    页面会长时间无响应。现为：HTML/JSON 用 `no-store`（更新即时生效），字体/图片/CSS/JS 用
>    `no-cache` + `Last-Modified`（浏览器每次校验、未变更返回 304，几乎零流量）。

### 更新镜像的方法

**推荐**：使用同步脚本（纯标准库、跨平台，自动处理 crypto.html 的 CDN→本地改写）：

```bash
python broadcast/sync_site.py            # 拉取并覆盖更新
python broadcast/sync_site.py --dry      # 仅检查远端是否有更新（不改变文件）
```

脚本会逐一比对远端与本地，仅更新有差异的文件，并把 `crypto.html` 中的 CryptoJS CDN 引用改写为本地 `js/crypto-js.min.js`（保证离线可用）。

如需手工抓取（保持相对路径结构）：

```bash
curl -sS "https://www.idea2real.cn/"          -o site/index.html
curl -sS "https://www.idea2real.cn/crypto.html" -o site/crypto.html
# 注意：若 crypto.html 仍含 cdnjs 引用，需改为本地 js/crypto-js.min.js
```

> ❗ 手工抓取**极易漏掉** `site/zhuantizi/fonts/`（9 个字体文件）与 `site/zhuantizi/data/`（11 个 JSON），
> 一漏就会"字库加载失败"。**请优先用 `sync_site.py`**，它的 `MANIFEST` 已覆盖全部 30 项。

## 三、从外部访问本网站

本服务运行在龙竹节点（荣耀 AI PC，Tailscale IP `100.86.236.50`）。根据访问者身份与网络环境，有以下几种方式：

### 1. Tailscale 内网访问（师门内部 / 师父在外，推荐）
只要访问设备也装了 Tailscale 并登录同一账号（`idea2realsoft@`），即可直接访问，**无需公网 IP、无需端口映射**：

```
http://100.86.236.50:80/        # 用 Tailscale IP
http://weworkwos:80/            # 或用机器名
```

> ⚠️ 注意：Hub 占用 3001、FTP 占用 21、监控面板占用 8080；本网站默认 80。
> 在"缺省 80 端口"无法绑定（无管理员权限）时，用 `WEB_PORT=8081` 启动，则访问 `:8081`。

### 2. 公网 HTTPS（已实现：根给本站，Hub 挪到 /hub）

**当前公网布局（2026-10-05 配置并实测通过）**：

| 公网地址 | 指向 | 本地服务 |
|---|---|---|
| `https://weworkwos.tailf2b74d.ts.net/` | 广播网站（缺省站） | `localhost:80` |
| `https://weworkwos.tailf2b74d.ts.net/hub/` | 龙族 Hub 共享库 | `localhost:3001` |

用 Tailscale Funnel 自带的 `--set-path` 做路径分流即可，**无需额外反向代理**：

```bat
tailscale funnel --bg --https=443 --set-path=/      localhost:80
tailscale funnel --bg --https=443 --set-path=/hub/  localhost:3001
```

> ⚠️ **两个关键坑（实测确认）**：
> 1. Funnel 公网端口**只允许 `443 / 8443 / 10000`**，不是任意端口。
> 2. Funnel **不会剥除 `/hub` 前缀**——它会把 `/hub/memory/x.md` 原样转发给后端。
>    所以 Hub 服务端必须具备"剥前缀"能力，否则会去找 `data/hub/memory/...` 而 404。
>    `hub/sharing_server.py` 已内置该处理（见下方「Hub 前缀剥除」）。

**验证方式**：

```bat
curl https://weworkwos.tailf2b74d.ts.net/            :: 应返回本站首页
curl https://weworkwos.tailf2b74d.ts.net/hub/        :: 未认证 -> 401
curl -u longzhu:pass456 https://weworkwos.tailf2b74d.ts.net/hub/memory  :: 应返回 Hub 的 memory 列表
```

### 3. Hub 前缀剥除（配合 /hub 挂载）

`hub/sharing_server.py` 新增 `BASE_PATH`（默认 `/hub`，可用环境变量 `HUB_BASE_PATH` 覆盖）：

- 收到 `/hub/memory/x.md` → 剥成 `memory/x.md` 再路由（Funnel 保留前缀时）
- 收到 `/memory/x.md` → 保持不变（直连 `http://100.86.236.50:3001/` 时）

两种入口都能正常工作。若改回根部署，设 `HUB_BASE_PATH=`（空）即可。

> 同时修正了一处隐患：共享目录原先硬编码为迁移前的旧路径，现已改为**按脚本自身位置推导**（`hub/data`），
> 迁移/改名都不会再失效；也可用 `HUB_DATA_DIR` 环境变量覆盖。

### 4. 备选方案

- **Cloudflare Tunnel**：要绑定自有域名（如 `broadcast.idea2real.cn`）、脱离 Tailscale 时用，最稳。
- **路由器端口映射**：香港家宽多为 CGNAT，公网 IP 不保证可得，不推荐。
- **Funnel 其它端口（8443/10000）**：若不想动根路径，可把本站单独挂到
  `tailscale funnel --bg --https=8443 localhost:80` → `https://weworkwos.tailf2b74d.ts.net:8443/`。

> 小结：师门内部用 **Tailscale 内网**（方案 1）；要发给外人直接用**公网根地址**（方案 2，本站）与 `/hub`（Hub）。
