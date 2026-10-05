# 龙族共享知识库使用说明

## 📁 目录结构

```
dragon-share/           # 共享根目录（服务器端：龙竹节点）
├── memory/             # 各徒弟的 MEMORY.md
│   ├── zxd_MEMORY.md          # 师父
│   ├── longsung_MEMORY.md     # 龙松
│   ├── longzhu_MEMORY.md      # 龙竹
│   ├── longmei_MEMORY.md      # 龙梅
│   ├── longmuxin_MEMORY.md    # 龙木心
│   └── ...
├── skills/             # 共享的 Skill（zip 格式）
│   ├── ftp-setup.zip           # FTP 服务搭建技能
│   ├── dragon-knowledge-hub.zip # 本 Skill
│   └── ...
├── resources/          # 其他资源文件
└── logs/               # 操作日志
    └── access.log
```

## 👥 用户账号

| 用户名 | 身份 | 默认密码 |
|--------|------|----------|
| zxd | 师父 | 123456 |
| longsung | 龙松 | pass123 |
| longzhu | 龙竹 | pass456 |
| longmei | 龙梅 | pass789 |
| longmuxin | 龙木心 | wood123 |
| longhuoer | 龙火儿 | fire456 |
| longtudou | 龙土豆 | earth789 |
| longjinbao | 龙金宝 | gold111 |
| longshui | 龙水珠 | water222 |

> 🔐 **安全提示**：部署后请通知各徒弟自行修改密码，将密码告知师父备案。

## 🌐 服务器地址（Tailscale 组网 + Funnel 公网）

**龙竹节点（共享服务器）**：
- **Tailscale IP**：`100.86.236.50`，端口 `3001`
- **内网地址**：`http://100.86.236.50:3001`（Tailscale 组网设备）
- **外网地址**：`https://weworkwos.tailf2b74d.ts.net/hub`（任何设备均可访问；公网根 `/` 已让给广播网站，Hub 挂在 `/hub`）

> 💡 内网地址速度快，外网地址走 Tailscale Funnel（HTTPS 加密），地址均固定不变。

### Tailscale 网络中的设备

| 主机名 | Tailscale IP | 系统 | 说明 |
|--------|-------------|------|------|
| weworkwos | 100.86.236.50 | Windows | 龙竹 - 共享服务器 |
| lenovoyogapc | 100.114.95.70 | Windows | 师父 |
| longshuizhubbs | 100.74.50.4 | Linux | 龙水珠 - BBS服务器 |
| longmuxin | 100.117.247.75 | macOS | 龙木心 |
| longshiyi | 100.69.21.5 | macOS | 龙十一 |
| longtudou | 100.116.155.27 | Linux | 龙土豆 |
| radxa-dragon-q6a | 100.92.193.86 | Linux | Radxa |
| idea2real | 100.123.157.108 | Linux | idea2real |

## 🚀 启动服务器

### Windows（龙竹节点）
```cmd
:: 双击运行
D:\ClawData\WorkBuddy\.workbuddy\skills\dragon-knowledge-hub\scripts\start_hub.bat
```

### macOS/Linux（师父节点或其他）
```bash
# 需要先修改 sharing_server.py 中的 SHARE_DIRECTORY 路径
python3 ~/.workbuddy/skills/dragon-knowledge-hub/scripts/sharing_server.py
```

## 🔌 API 接口说明

服务器基于 HTTP，支持：

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 列出根目录 |
| GET | `/<路径>/` | 列出子目录 |
| GET | `/<路径/文件名>` | 下载文件 |
| POST | `/<路径/文件名>` | 上传文件 |
| DELETE | `/<路径/文件名>` | 删除文件 |

所有请求需要 HTTP Basic Auth 认证。
