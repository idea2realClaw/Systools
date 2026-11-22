---
name: cloud-server-ssh
description: |
  SSH 远程云服务器运维 Skill，用于连接和管理云端服务器（IP: 124.222.106.56）。
  当用户提及 SSH 连接服务器、远程运维、云服务器管理、网站部署、文件上传下载、
  安装软件服务、配置 Nginx、启动 Web 服务、重启服务器等操作时使用此 Skill。
  该安全版不再在配置文件中保存密码，默认在终端中交互输入密码，并在首次连接时确认主机指纹。
---

# Cloud Server SSH Skill（安全版）

通过 SSH 安全连接和运维云端服务器，支持网站部署、文件管理、服务配置等操作。

## 配置文件

路径：`~/.workbuddy/skills/cloud-server-ssh/Config.json`

```json
{
  "host": "124.222.106.56",
  "port": 22,
  "username": "root",
  "description": "腾讯云轻量应用服务器（宝塔 Linux 面板）"
}
```

### 安全规则

- `Config.json` 只保留主机、端口、用户名等可共享信息
- **密码不落盘**，默认在 terminal 中安全输入
- 首次连接会显示主机指纹，并询问是否写入 `~/.ssh/known_hosts`
- 高级用法仍支持环境变量 `SSH_PASSWORD`，但默认推荐手动输入

## 依赖安装

```bash
python -m pip install -r ~/.workbuddy/skills/cloud-server-ssh/requirements.txt
```

## 常用脚本

### 1. 测试连接

```bash
python ~/.workbuddy/skills/cloud-server-ssh/scripts/ssh_connect.py
```

### 2. 执行命令

```bash
python ~/.workbuddy/skills/cloud-server-ssh/scripts/ssh_exec.py --cmd "uname -a"
```

### 3. 上传文件或目录

```bash
python ~/.workbuddy/skills/cloud-server-ssh/scripts/ssh_upload.py --local "./dist" --remote "/var/www/html"
```

### 4. 下载文件或目录

```bash
python ~/.workbuddy/skills/cloud-server-ssh/scripts/ssh_download.py --remote "/var/log/nginx" --local "./logs"
```

### 5. 查看服务器信息

```bash
python ~/.workbuddy/skills/cloud-server-ssh/scripts/server_info.py
```

### 6. 管理 Nginx

```bash
python ~/.workbuddy/skills/cloud-server-ssh/scripts/nginx_manager.py --action status
python ~/.workbuddy/skills/cloud-server-ssh/scripts/nginx_manager.py --action test
python ~/.workbuddy/skills/cloud-server-ssh/scripts/nginx_manager.py --action reload
```

### 7. 管理 systemd 服务

```bash
python ~/.workbuddy/skills/cloud-server-ssh/scripts/service_manager.py --service nginx --action status
python ~/.workbuddy/skills/cloud-server-ssh/scripts/service_manager.py --service nginx --action restart
```

### 8. 部署静态网站

```bash
python ~/.workbuddy/skills/cloud-server-ssh/scripts/deploy_website.py --local "./site" --remote "/www/wwwroot/demo"
```

## 典型使用流程

1. 编辑 `Config.json`，确认主机、端口、用户名无误
2. 运行任一脚本
3. 首次连接时确认主机指纹
4. 在 terminal 中输入 SSH 密码
5. 查看脚本输出结果

## PowerShell 快速开始

适合师父现在直接在 Windows PowerShell 里照着跑：

```powershell
python C:\Users\zhuxi\.workbuddy\skills\cloud-server-ssh\scripts\ssh_connect.py
python C:\Users\zhuxi\.workbuddy\skills\cloud-server-ssh\scripts\server_info.py
python C:\Users\zhuxi\.workbuddy\skills\cloud-server-ssh\scripts\nginx_manager.py --action status
```

如果要执行远程命令：

```powershell
python C:\Users\zhuxi\.workbuddy\skills\cloud-server-ssh\scripts\ssh_exec.py --cmd "df -h"
```

如果要上传站点：

```powershell
python C:\Users\zhuxi\.workbuddy\skills\cloud-server-ssh\scripts\deploy_website.py --local "D:\site\dist" --remote "/www/wwwroot/demo"
```

首次连接会先要求确认主机指纹，然后再提示输入 SSH 密码。密码输入时终端不显示字符，属正常现象。

## WebUI 本地运维面板

如果师父更喜欢在浏览器里点按钮运维，而不是一直敲命令行，可以直接启动本地 WebUI：

```powershell
python -m pip install -r C:\Users\zhuxi\.workbuddy\skills\cloud-server-ssh\requirements.txt
python C:\Users\zhuxi\.workbuddy\skills\cloud-server-ssh\scripts\web_ui.py
```

启动后访问：

```text
http://127.0.0.1:8765
```

WebUI 当前支持：

- 检查主机指纹并写入 `known_hosts`
- 测试 SSH 连接
- 查看服务器信息
- 一键执行宝塔 / Nginx 冲突排查
- 快捷执行 Nginx 操作（status / test / reload / restart）
- 管理任意 systemd 服务
- 上传本地整个目录到远端目录
- 浏览器内 Bash 命令行终端（支持 `cd` 切目录，并保留当前目录）

WebUI 新增用法：

- **目录上传**：在页面里填本地目录路径（如 `D:\site\dist`）和远端目录（如 `/www/wwwroot/demo`），点“上传整个目录”
- **Bash 终端**：直接输入命令，例如 `pwd`、`ls -lah`、`cd /www/wwwroot && ls`

安全规则保持不变：


- WebUI 默认只监听 `127.0.0.1`
- SSH 密码只在当前请求里使用，不写入配置文件
- 首次使用建议先在页面里检查并信任主机指纹

## 宝塔 / Nginx 冲突一键排查


如果师父要优先检查宝塔面板和系统 Nginx 是否互相打架，直接运行：

```powershell
python C:\Users\zhuxi\.workbuddy\skills\cloud-server-ssh\scripts\check_bt_nginx_conflict.py
```

这个脚本会自动检查：

- 宝塔面板是否存在
- 80 / 443 / 8888 端口占用情况
- Nginx 进程与 systemd 状态
- 系统 Nginx 与宝塔 Nginx 是否双套并存
- `idea2real` 是否被写进了 `/etc/nginx/...` 和 `/var/www/...` 这类系统路径

如果要把结果交给我继续分析，也可以输出 JSON：

```powershell
python C:\Users\zhuxi\.workbuddy\skills\cloud-server-ssh\scripts\check_bt_nginx_conflict.py --json
```

## 建议

- 优先使用 root 以外的普通运维用户，必要时再 sudo
- 重要修改前先备份目标配置或站点文件
- 对外服务建议结合域名、证书和防火墙一起维护


