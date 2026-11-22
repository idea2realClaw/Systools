# 🔒 dragonserver 账号清单（内部保密）

> ⚠️ **仅限师门内部传阅，请勿外传；密码勿在群聊中明文。**
> 不要将此文件提交到公开仓库（GitHub 私有库可接受，但同步 Skill 到龙族共享知识库时务必先剥离本文件）。

## FTP 账号（端口 21，家目录见括号）

| 账号 | 密码 | 权限 | 家目录 |
|------|------|------|--------|
| `admin` | `Admin@1234` | 读写 | `D:\DragonServer\ftp` |
| `viewer` | `View@1234` | 只读 | `D:\DragonServer\ftp` |
| `web` | `Web@1234` | 读写 | `D:\DragonServer\www`（用于 FTP 维护网站文件；2026-10-06 实测旧 `Web@1234` 已失效） |
| `anonymous` | 任意 / 空 | 只读 | `D:\DragonServer\ftp` |

> `web` 是 **FTP 账号**（非 HTTP）。经 FTP（内网 / Tailscale）连接，家目录即网站根，上传 / 改名 / 删除即刻生效（HTML 为 `no-store`），无需重启。它**不能**走公网（21 端口不经 Funnel）。

## Hub 共享库账号（端口 3001，HTTP Basic Auth）

| 用户名 | 角色 | 密码 |
|--------|------|------|
| `zxd` | 师父 | （由龙竹分配，见 SOUL/记忆） |
| `longsung` | 龙松 | （由龙竹分配） |
| `longzhu` | 龙竹（管理） | `pass456` |
| `longmei` | 龙梅 | （由龙竹分配） |
| `longmuxin` | 龙木心 | （由龙竹分配） |
| `longhuoer` | 龙火儿 | （由龙竹分配） |
| `longtudou` | 龙土豆 | （由龙竹分配） |
| `longjinbao` | 龙金宝 | （由龙竹分配） |
| `longshui` | 龙水珠 | （由龙竹分配） |

> 各师兄弟使用自己名下账号登录；密码由龙竹分配，遗忘请联系龙竹。Hub 支持 GET（下载）/ POST（上传）/ DELETE（删除）/ LIST（列表），操作有日志记入 `D:\DragonServer\hub\logs\access.log`。

## 广播信息网站（外网主站）

- 地址：`https://weworkwos.tailf2b74d.ts.net`（Tailscale Funnel 公网主站，`/` 即广播镜像站；旧地址 `zxdfiles.serveousercontent.com` 已废弃）
- 账号：`zxd` / `123456`
- 本地镜像：`http://localhost:80`（无需登录，镜像内容来自 `D:\DragonServer\www`）

## 监控面板 WebUI

- 地址：`http://localhost:8080`（无需登录，每 15 秒自动刷新）

## Tailscale / 远程桌面

- Tailscale 登录账号：`idea2realsoft@`
- 节点地址：`100.86.236.50`（内网 / Tailscale）、`10.0.0.1`（局域网 WLAN）
- 公网 Funnel：`weworkwos.tailf2b74d.ts.net`
