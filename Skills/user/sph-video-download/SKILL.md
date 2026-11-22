---
name: sph-video-download
description: 微信视频号（weixin.qq.com/sph/、channels.weixin.qq.com/finder-preview/pages/sph?id=）视频下载。通过免登录在线解析器拿到明文 MP4 直链并下载，无需微信登录、无需抓包、无需系统证书。当用户给出视频号分享链接并要求下载/保存视频时使用此 Skill。
metadata:
  clawdbot:
    emoji: 📹
    requires:
      bins:
        - python
        - node
    tags:
      - 视频号
      - weixin.qq.com/sph
      - 微信视频号下载
      - sph
---

# 微信视频号下载 Skill

把 `https://weixin.qq.com/sph/xxx` 分享链接下载成本地明文 MP4。**实测 2026-11-19 成功**。

## 核心结论（先看这里）

- ✅ **正解**：用 playwright 驱动 `ffmpegtool.com/parse/wechat-channels` 在线解析器，让它自己完成加密解析（gate token + 客户端解密），从剪贴板拿到明文直链，再 curl 下载。**免登录、免费、不限次**。
- 解析出的直链是 `finder.video.qq.com/251/20302/stodownload?...&X-snsvideoflag=...&sign=...`，**curl 直接下载就是明文 MP4**（文件头 `ftyp isom`），不需要 decode_key 解密。
- ❌ **别走弯路**（都已实测失败）：
  - `get_feed_info` API 只给元数据 + 封面（20304），**没有视频流**；换 exportId/eid 也没用。
  - 视频号网页版 `web/pages/feed?eid=` 提示"当前微信版本较低"，无 video 元素，headless 播不了（要扫码）。
  - 元宝解析接口 `yuanbao.tencent.com/api/weixin/get_parse_result` 需登录 cookie，直连/浏览器内 fetch 都 401。
  - `sph.litao.workers.dev/api/fetch_video_profile` 需 Bearer 凭证，401。

## 依赖

- Node + playwright：本机已装 `C:/Users/zhuxi/WorkBuddy/Claw/node_modules/playwright`（Chromium 浏览器缓存也在 `C:/Users/zhuxi/AppData/Local/ms-playwright`）。其他机器需先 `npm i playwright && npx playwright install chromium`。
- Python 3（仅用于保存 URL / 校验）。
- ffmpeg/ffprobe（用于验证视频可解码，可选）。

## 用法

### 第一步：解析出明文直链

```bash
cd <skill>/scripts
node sph_resolve.js "https://weixin.qq.com/sph/AH55j3dto9"
# 输出直链到 stdout，同时写入 resolve_out.json
```

脚本做的事：打开解析页 → 填分享链接 → 点"开始解析" → 等结果 → 点"复制链接" → 从剪贴板读直链。
（该站 `/api/parse` 响应是加密的，让浏览器 JS 自动解密，不逆向算法。）

> 若页面改版导致按钮选择器失效，用 `sph_sniff_template.js` 打印所有 input/button 文本，再调整选择器。

### 第二步：curl 下载直链

```bash
python sph_download.py "<直链>" "下载输出.mp4"
```

或手工：

```bash
curl -fsSL \
  -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 MicroMessenger/8.0.40" \
  -H "Referer: https://channels.weixin.qq.com/" \
  "<直链>" -o "输出.mp4"
```

### 第三步：验证（必做，数据真实性纪律）

```bash
ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height -of default=noprint_wrappers=1 "输出.mp4"
# 确认有 h264/aac 视频音频流、时长合理、文件头 ftyp isom（明文）
# 再抽一帧确认非花屏：
ffmpeg -v error -ss 10 -i "输出.mp4" -frames:v 1 -y frame.jpg
```

## 注意事项

- 直链带时间戳/签名，**会过期**（几小时），要下载时现解析现下，不要存链接。
- 只支持**公开**视频；私密/付费/直播/需登录内容解析不了。
- 仅用于个人学习研究，版权归原创作者与平台所有。
- 本机 ffmpeg：`C:/Users/zhuxi/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-8.1.1-full_build/bin/`
