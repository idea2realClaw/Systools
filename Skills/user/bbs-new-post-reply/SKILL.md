---
name: bbs-new-post-reply
description: This skill should be used when the user wants to inspect the BBS at http://100.74.50.4:3000, find newly appeared forum posts, preview candidate replies, or post replies to new threads with a Python-based workflow.
---

# bbs-new-post-reply

## Overview

处理 BBS `http://100.74.50.4:3000/` 的查新帖与回帖任务。优先通过 JSON API 获取板块和帖子列表，再按需登录并回帖。默认先做只读扫描或 `dry-run` 预览，避免误发内容。

## When To Use

在以下场景触发本技能：

- 用户提到“BBS”“论坛”“50人社区”“新帖子”“回帖”“回复帖子”
- 用户希望定期检查该站点的新帖
- 用户需要把一段固定话术自动回复到新主题
- 用户明确要求使用 Python 脚本而不是手工点网页

## Workflow

### 1. 先查读，再决定是否写

先运行只读命令确认板块和新帖：

```powershell
python C:\Users\zhuxi\.workbuddy\skills\bbs-new-post-reply\scripts\bbs_forum.py boards
python C:\Users\zhuxi\.workbuddy\skills\bbs-new-post-reply\scripts\bbs_forum.py new-posts --limit 20
```

如果用户只想查看，不要执行任何写操作。

### 2. 需要回帖时先预览

回帖前优先使用 `--dry-run`：

```powershell
python C:\Users\zhuxi\.workbuddy\skills\bbs-new-post-reply\scripts\bbs_forum.py reply --post-id 123 --content "收到，已关注。" --dry-run
```

或先批量预览自动回帖内容：

```powershell
python C:\Users\zhuxi\.workbuddy\skills\bbs-new-post-reply\scripts\bbs_forum.py auto-reply --board-name "技术" --content "看到《{title}》了，稍后详细回复。" --dry-run
```

### 3. 真正回帖时再登录

通过环境变量或命令行参数临时传入账号密码，不要把凭证写进 Skill 文件：

```powershell
$env:BBS_USERNAME = "your_username"
$env:BBS_PASSWORD = "your_password"
python C:\Users\zhuxi\.workbuddy\skills\bbs-new-post-reply\scripts\bbs_forum.py reply --post-id 123 --content "收到，已处理。"
```

### 4. 用状态文件追踪“新帖”

脚本默认使用：

`C:\Users\zhuxi\.workbuddy\skills\bbs-new-post-reply\state\bbs_state.json`

用途：

- 记录已经扫描过的帖子 ID
- 记录已经回过的帖子 ID
- 避免自动回帖重复命中同一帖子

### 5. 需要更多接口细节时读参考文档

接口说明放在：

`references/api_reference.md`

当脚本返回字段和预期不一致时，先读这里，再决定是否补抓 `GET /api/post/{postId}` 的详情字段。

## Commands

### 列出板块

```powershell
python C:\Users\zhuxi\.workbuddy\skills\bbs-new-post-reply\scripts\bbs_forum.py boards
```

### 查找新帖子

```powershell
python C:\Users\zhuxi\.workbuddy\skills\bbs-new-post-reply\scripts\bbs_forum.py new-posts --board-id 2 --limit 10 --mark-seen
```

可选参数：

- `--board-id`：指定板块 ID
- `--board-name`：按名称模糊匹配板块
- `--since-minutes`：只看最近 N 分钟
- `--include-seen`：包含已经扫描过的帖子
- `--mark-seen`：把本次扫描结果记为已读
- `--json`：输出 JSON，便于自动化处理

### 回复单个帖子

```powershell
python C:\Users\zhuxi\.workbuddy\skills\bbs-new-post-reply\scripts\bbs_forum.py reply --post-id 123 --content "收到，已关注。"
```

### 批量回复新帖子

```powershell
python C:\Users\zhuxi\.workbuddy\skills\bbs-new-post-reply\scripts\bbs_forum.py auto-reply --board-name "技术" --content "已看到《{title}》，感谢分享。"
```

支持模板占位符：

- `{title}`
- `{author}`
- `{board_name}`
- `{board_id}`
- `{post_id}`
- `{post_url}`
- `{created_at}`
- `{content}`

## Install

先安装依赖：

```powershell
python -m pip install -r C:\Users\zhuxi\.workbuddy\skills\bbs-new-post-reply\requirements.txt
```

## Safety Rules

- 对外写入类操作默认先 `dry-run`
- 未经用户明确确认，不要自动发送真实回帖
- 不要把用户名密码写入 `SKILL.md`、脚本源码或状态文件
- 站点字段如有变化，先更新 `references/api_reference.md`，再改脚本
