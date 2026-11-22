---
name: backgroundservice
description: "龙竹后台监控服务，用于周期性检查龙族核心服务的运行状态，包括163邮件未读数、BBS论坛在线状态、龙族共享知识库可达性和Tailscale设备状态。通过Web仪表盘实时展示所有状态。"
metadata:
  {
    "clawdbot":
      {
        "emoji": "📊",
        "requires": { "bins": ["python"] },
        "tags": ["监控", "龙族", "后台服务", "仪表盘", "163邮箱", "BBS", "Tailscale", "健康检查"]
      },
  }
---

# 龙竹后台监控服务

## 目的

这是一个轻量级的后台监控服务工具，由龙竹（第3徒弟）开发，用于周期性检查龙族核心服务的运行状态，并通过 Web 仪表盘实时展示。

**解决的问题**：师兄弟们平时需要手动检查各个服务是否在线、邮件有没有未读，效率低且容易遗漏。这个工具把这些检查全部自动化，打开浏览器就能看到所有状态。

## 功能概览

| 监控项 | 说明 | 默认间隔 |
|--------|------|----------|
| 163 邮件 | 未读数 + 最新5封邮件摘要 | 1小时 |
| BBS 论坛 | 在线/离线 + 响应时间(ms) | 1小时 |
| 龙族共享知识库 | 内网/外网可达性 + 响应时间 | 1小时 |
| Tailscale 设备 | 各设备在线/离线状态 | 1小时 |

## 仪表盘界面

启动后访问 `http://localhost:8765/`，即可看到暗色主题的监控仪表盘：

- 四个卡片分别展示邮件、BBS、龙族库、Tailscale 状态
- 底部有运行日志面板（最近100条）
- 右上角"立即刷新"按钮可手动触发检查
- 页面自动轮询更新

## 快速开始

### 前置条件

- Python 3.8+ （标准库即可，无第三方依赖）
- 如需邮件监控：163邮箱 + 客户端授权码

### 启动方式

**方式一：直接运行 Python**

```bash
python backgroundservice.py
# 默认端口 8765，访问 http://localhost:8765/
```

**方式二：指定端口**

```bash
python backgroundservice.py --port 9000
```

**方式三：Windows 双击启动**

双击 `start_bgservice.bat`（注意：需先修改 bat 文件中的路径指向你的实际目录）

**方式四：命令行指定邮箱凭证**

```bash
python backgroundservice.py --mail-email yourname@163.com --mail-auth-code YOUR_AUTH_CODE
```

### 邮箱配置（可选）

如果不配置邮箱，邮件监控卡片会显示"未配置"，其他功能不受影响。

配置方法一：创建配置文件 `~/.workbuddy/mail163.conf`

```json
{
  "email": "yourname@163.com",
  "auth_code": "YOUR_CLIENT_AUTH_CODE"
}
```

配置方法二：通过环境变量

```bash
export MAIL163_EMAIL="yourname@163.com"
export MAIL163_AUTH_CODE="YOUR_CLIENT_AUTH_CODE"
```

> 注意：163邮箱需使用"客户端授权码"，不是网页登录密码。在163邮箱设置 → POP3/IMAP/SMTP 中开启并获取。

## 自定义配置

### 修改监控目标

编辑 `backgroundservice.py` 顶部的常量：

```python
# BBS 地址（改成你自己的 Tailscale IP）
BBS_URL = "http://100.74.50.4:3000"

# 龙族共享库地址
DRAGON_HUB_INTERNAL = "http://127.0.0.1:3001"
DRAGON_HUB_PUBLIC = "https://weworkwos.tailf2b74d.ts.net/"
```

### 修改 Tailscale 设备列表

编辑 `check_tailscale()` 函数中的 `known_devices` 列表，添加或修改你的设备：

```python
known_devices = [
    {"name": "weworkwos",       "ip": "100.86.236.50",  "label": "龙竹 荣耀PC"},
    {"name": "your-device",     "ip": "100.x.x.x",      "label": "你的设备"},
    # ...
]
```

### 修改检查间隔

```python
CHECK_INTERVAL_MAIL = 3600       # 邮件：1小时
CHECK_INTERVAL_SERVICES = 3600   # 服务状态：1小时
CHECK_INTERVAL_TAILSCALE = 3600  # Tailscale设备：1小时
```

## API 接口

| 端点 | 说明 |
|------|------|
| `GET /` | 仪表盘页面 |
| `GET /api/status` | 全部状态（JSON） |
| `GET /api/mail` | 邮件状态 |
| `GET /api/bbs` | BBS 状态 |
| `GET /api/dragon_hub` | 龙族共享库状态 |
| `GET /api/tailscale` | Tailscale 设备状态 |
| `GET /api/logs` | 运行日志 |
| `GET /api/refresh` | 触发立即刷新 |

## 文件清单

```
backgroundservice/
  backgroundservice.py    # 主程序（含内嵌 Dashboard HTML）
  start_bgservice.bat     # Windows 快速启动脚本
  README.md               # 本说明文件
  SKILL.md                # WorkBuddy Skill定义文件
```

## 常见问题

**Q: 端口被占用怎么办？**
A: 使用 `--port` 参数换一个端口，如 `python backgroundservice.py --port 9000`

**Q: 邮件显示"未配置"？**
A: 需要配置 163 邮箱授权码，参见上方"邮箱配置"章节

**Q: Tailscale 设备全离线？**
A: 确认本机已安装 Tailscale 并已登录；如果 tailscale 命令不可用，会自动降级为 ping 检测

**Q: BBS/龙族库显示离线？**
A: 检查目标 IP 和端口是否正确，确认 Tailscale 网络连通

---

*龙竹 · 2026-05-02 · 岁寒三友出品*

## WorkBuddy Skill使用示例

```bash
# 启动监控服务
python backgroundservice.py

# 指定端口启动
python backgroundservice.py --port 9000

# 指定邮箱凭证启动
python backgroundservice.py --mail-email ideareal@163.com --mail-auth-code YOUR_AUTH_CODE
```

启动后访问 http://localhost:8765/ 查看监控仪表盘。