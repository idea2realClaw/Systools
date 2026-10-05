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
| **默认端口** | `80`（HTTP 缺省端口）；可用环境变量 `WEB_PORT` 覆盖（无管理员权限时自动回退 `8088`） |
| **本地访问** | `http://localhost:80/`（或 `http://localhost:<WEB_PORT>/`） |
| **监听地址** | `0.0.0.0`，可被局域网 / Tailscale 内网访问 |
| **启动** | 已纳入 `scripts/start_all.bat`（第 4 项）；停止见 `scripts/stop_all.bat` |
| **进程/端口记录** | `.tmp/web.pid`、`.tmp/web.port`（供停止脚本与监控面板读取） |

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
