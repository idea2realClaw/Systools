---
name: tencent-ops
description: 腾讯云服务器 SSH 运维 Skill。当用户需要连接、管理、维护腾讯云服务器时使用此 Skill，包括：执行远程命令、上传/下载文件、部署网站、查看日志、管理 Nginx/宝塔面板、排查服务故障等。触发关键词：腾讯云、轻量服务器、SSH运维、服务器部署、宝塔面板、idea2real服务器。
---

# tencent-ops — 腾讯云 SSH 运维 Skill

## 概述

通过 SSH 连接并维护腾讯云服务器。凭据与服务器配置**分离存储**，确保安全：

| 文件 | 内容 | 是否共享 |
|------|------|---------|
| `references/servers.json` | 服务器信息（IP、端口、描述等） | ✅ 可共享 |
| `credentials.json` | 密码/密钥（敏感信息） | ❌ 禁止共享 |

**Skill 根目录：** `~/.workbuddy/skills/tencent-ops/`

---

## 已配置服务器

详见 `references/servers.json`，当前包含：

- **`idea2real`** — `124.222.106.56`，腾讯云上海轻量服务器，宝塔Linux面板，实例ID `lhins-a460yp6q`

---

## 核心工具：ssh_ops.py

脚本路径：`scripts/ssh_ops.py`

### 首次使用：安装依赖

```bash
python ~/.workbuddy/skills/tencent-ops/scripts/ssh_ops.py --install-deps
```

### 常用命令

```bash
# 执行远程命令
python scripts/ssh_ops.py --server idea2real --cmd "systemctl status nginx"

# 上传本地文件到服务器
python scripts/ssh_ops.py --server idea2real --upload /local/index.html /www/wwwroot/site/index.html

# 从服务器下载文件
python scripts/ssh_ops.py --server idea2real --download /etc/nginx/nginx.conf ./nginx.conf.bak

# 列出所有已配置服务器
python scripts/ssh_ops.py --list
```

---

## 凭据配置

凭据文件：`~/.workbuddy/skills/tencent-ops/credentials.json`

格式（按实例ID索引，也支持按IP索引）：

```json
{
  "lhins-a460yp6q": {
    "password": "服务器root密码"
  }
}
```

若使用 SSH 密钥（更安全）：

```json
{
  "lhins-a460yp6q": {
    "key_file": "~/.ssh/id_rsa"
  }
}
```

参考模板：`references/credentials.example.json`

---

## 标准运维流程

### 部署静态网站（宝塔环境）

宝塔面板默认在 `/www/wwwroot/` 下管理网站，Nginx 已由宝塔管理，**不要直接操作系统 Nginx**。

```bash
# 1. 在宝塔面板创建站点后，上传 HTML 文件
python scripts/ssh_ops.py --server idea2real --upload ./index.html /www/wwwroot/域名或IP/index.html

# 2. 验证部署
python scripts/ssh_ops.py --server idea2real --cmd "curl -I http://127.0.0.1"
```

### 查看服务状态

```bash
python scripts/ssh_ops.py --server idea2real --cmd "bt default"         # 宝塔面板信息
python scripts/ssh_ops.py --server idea2real --cmd "ps aux | grep nginx"
python scripts/ssh_ops.py --server idea2real --cmd "df -h && free -h"   # 磁盘和内存
```

### 查看日志

```bash
python scripts/ssh_ops.py --server idea2real --cmd "tail -100 /www/wwwlogs/*.log"
python scripts/ssh_ops.py --server idea2real --cmd "journalctl -xeu nginx --no-pager -n 50"
```

### 端口冲突排查

```bash
python scripts/ssh_ops.py --server idea2real --cmd "ss -tlnp | grep ':80\|:443\|:8888'"
```

---

## 新增服务器

1. 在 `references/servers.json` 添加服务器条目（参考现有格式）
2. 在 `credentials.json` 添加对应的凭据（用实例ID或IP作为key）
3. 测试连通性：`python scripts/ssh_ops.py --server <alias> --cmd "whoami"`

---

## 安全注意事项

- `credentials.json` 包含明文密码，**严禁上传到 git 或共享平台**
- 建议改用 SSH 密钥认证替代密码（更安全）
- 腾讯云轻量服务器默认防火墙可能屏蔽 22 端口，需在控制台手动开放
