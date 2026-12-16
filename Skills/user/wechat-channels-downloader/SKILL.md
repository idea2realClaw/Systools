---
name: wechat-channels-downloader
description: "微信视频号分享链接解析并下载原画 MP4。当用户要求下载、保存、解析视频号视频、sph 短链（weixin.qq.com/sph/...）、channels.weixin.qq.com 分享链接或整段视频号分享文案，或提到视频号去水印、视频号原画保存时使用。通过公开解析通道换取 H.264/H.265 明文 MP4 直链，本地脚本自动下载并校验。"
---

# 微信视频号视频下载

把公开的微信视频号分享链接保存为本地可播放的 MP4。无需微信登录、无需抓包、无需 decode_key。

## 快速使用

脚本：`scripts/wx_sph_download.py`，依赖 `cryptography`（缺失时先 `pip3 install cryptography`）。

```bash
# 下载（默认 H.264，输出到当前目录）
python3 scripts/wx_sph_download.py "https://weixin.qq.com/sph/ATRUW207zX" -o /输出目录

# 只解析不下载：先看标题、作者、可用清晰度
python3 scripts/wx_sph_download.py ATRUW207zX --resolve-only

# 指定 H.265（体积更小）
python3 scripts/wx_sph_download.py "https://weixin.qq.com/sph/ATRUW207zX" -f h265 -o /tmp/wx_test
```

输入接受三种形式：完整分享链接、带中文的整段分享文案、纯 sph ID。脚本自动完成规范化输入、解析、选编码、下载、校验、按「作者_标题」命名（重名加序号）。

## 工作流

1. **可选：官方预览接口验活**
   `POST https://channels.weixin.qq.com/finder-preview/api/feed/get_feed_info`，body `{"baseReq":{"generalToken":""},"shortUri":"短链ID"}`。只返回文案、封面、作者和互动数据，**没有 videoUrl**，不要在这里找下载地址。

2. **公开解析通道换直链**
   脚本已封装，无需手工发请求。原理：`POST /api/parse/gate` 拿一次性 `tk` 和 AES key → 用 AES-256-GCM 加密分享链接（AAD 必须是 `tk` 字符串原文）→ `POST /api/parse` → 解密响应得到 `videos[].url` 签名直链。详见 `references/api_reference.md`。

3. **下载并校验**
   直链带 `Referer: https://channels.weixin.qq.com/` 下载。必须校验：字节数与解析结果的 `size` 一致、文件头 offset 4 是 `ftyp`、`ffprobe` 能读出编码/分辨率/时长。脚本已内置前两项。

## 关键约束

- `X-Request-ID`、加密载荷里的 `requestId`、parse body 里的 `requestId` 三处必须同一个 UUID。
- `tk` 有效期约 120 秒，不可复用；签名直链也有时效，解析后尽快下载。
- 两个解析请求都要带 `Origin` / `Referer: https://ffmpegtool.com`，否则可能报「请求来源不受信任」。
- H.264 兼容性最好（默认）；H.265 体积约小 25%，但部分播放器不支持。
- 若 `videos` 为空但 `images` 非空，是图集作品，按图片下载，不要找 MP4。

## 排错

| 现象 | 处理 |
|---|---|
| `gate_*` / 页面过期 | 重新走 gate，不要复用旧 `tk` |
| `parse_busy` / `rate_limited` | 稍后重试，避免高频请求 |
| `unsupported url` | 确认是公开视频号作品，可尝试整段分享文案 |
| 下载文件头不是 `ftyp` | 直链过期或签名失效，重新解析后再下 |
| 解析站接口整体失效 | 按 `references/api_reference.md` 的逻辑重新查看其前端 JS，核心是找 `/api/parse/gate` 和 `/api/parse` |

## 边界

只处理公开分享内容。私密、已删除、需登录可见的作品不在能力范围内。下载内容仅供个人留存或经授权使用，注意版权与平台规则。
