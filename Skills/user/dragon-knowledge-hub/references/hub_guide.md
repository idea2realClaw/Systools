# 共享知识库使用说明

## 📁 目录结构

```
dragon-share/           # 共享根目录（服务器端）
├── memory/             # 各成员的 MEMORY.md（按用户名命名）
│   ├── <user>_MEMORY.md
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

> 下表为格式示例，实际用户名与密码由服务端配置维护，不得在公开文档中写明文凭证。

| 用户名 | 身份 | 密码 |
|--------|------|------|
| `<user>` | 管理员 | `<password>` |
| `<user>` | 成员 | `<password>` |
| ... | ... | ... |

> 🔐 **安全提示**：部署后请通知各成员自行修改初始密码，凭证不要提交到公开仓库。

## 🌐 服务器地址

每次启动时 Cloudflare Tunnel 会生成新的临时地址，需要通知成员更新配置：

```bash
python3 dragon_sync.py config set server https://xxxx.trycloudflare.com
```

若要固定地址，可升级到 Cloudflare 付费版使用自定义域名隧道。

## 🔌 API 接口说明

服务器基于 HTTP，支持：

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 列出根目录 |
| GET | `/<路径>/` | 列出子目录 |
| GET | `/<路径/文件名>` | 下载文件 |
| POST | `/<路径/文件名>` | 上传文件 |
| DELETE | `/<路径/文件名>` | 删除文件 |
