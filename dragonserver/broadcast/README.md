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
| `js/crypto-js.min.js` | CryptoJS 4.2.0（已本地化，离线可用） | 原 CDN 引用已改为本地 |

> `crypto.html` 原先依赖 `cdnjs.cloudflare.com` 的 CryptoJS，已将其下载至 `site/js/crypto-js.min.js` 并改写引用，保证**完全离线可用**。`zhuantizi` 页内指向外部字典（汉达、汉典）的链接保留为外链，不影响离线核心功能。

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

### 2. Tailscale Funnel 公网 HTTPS（任何人可访问，无需装 Tailscale）
龙竹节点已用 Funnel 把 Hub（本地 3001）暴露为 `https://weworkwos.tailf2b74d.ts.net/`（443→3001）。
Funnel 的根路径 443 同一时间只能指向一个本地服务，因此**不要**再用 `tailscale funnel 80`（会与 Hub 抢 443）。正确做法——给本网站单独一个 Funnel 端口：

```bat
REM 以管理员身份运行；把 web 服务起在 8081，再用 Funnel 暴露
set WEB_PORT=8081
start "" /B python broadcast\server.py
tailscale funnel 8081
REM 公网地址变为: https://weworkwos.tailf2b74d.ts.net:8081/
```

- 优点：一行命令拿到公网 HTTPS 地址，无需路由器配置。
- 缺点：URL 带端口号 `:8081`；且 Funnel 依赖 Tailscale 中继，速度受节点带宽影响。

### 3. 统一入口（反向代理，推荐做"单 URL"）
若希望 Hub 与本站共用 `https://weworkwos.tailf2b74d.ts.net/` 这一个公网地址，可在本机起一个反向代理（nginx 或现有 `proxy-server.py`）监听 3001，按路径分流：
- `/` 或 `/site/` → 本站（本地 80/8081）
- `/hub` → Hub（本地 3002 内部端口）

然后只 Funnel 3001 → 该代理，外部即单一 HTTPS 域名访问全部服务。

### 4. 路由器端口映射 / 公网 IP（不推荐）
香港家宽通常走 CGNAT，公网 IP 不保证可得；即便有，还需在路由器做 `外部80 → 100.86.236.50:80` 映射并自管证书。仅在以上方案都不可行时考虑。

### 5. Cloudflare Tunnel（最稳的公网方案）
在龙竹节点安装 `cloudflared`，把本地 80/8081 穿透到 Cloudflare 边缘，可绑定自有域名（如 `broadcast.idea2real.cn`）并获得免费 HTTPS，且不依赖 Tailscale。适合长期对外正式发布。

> 小结：师门内部用 **Tailscale 内网**（方案 1）即可；要发给外人用 **Funnel 单独端口**（方案 2）最快；要做成正式公网站点用 **Cloudflare Tunnel**（方案 5）。
```
