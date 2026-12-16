# 视频号解析通道技术参考

解析站：`https://ffmpegtool.com`，前端逻辑在 `parsePlatform-C-R5rXip.js`。全过程两个 HTTP 请求 + 一次 AES-GCM 加解密。

## 目录

- [官方预览接口为什么不够](#官方预览接口为什么不够)
- [步骤 1：gate 拿一次性密钥](#步骤-1gate-拿一次性密钥)
- [步骤 2：本地加密请求载荷](#步骤-2本地加密请求载荷)
- [步骤 3：parse 换解析结果](#步骤-3parse-换解析结果)
- [步骤 4：下载与校验](#步骤-4下载与校验)
- [参数对照表](#参数对照表)
- [本次实例](#本次实例)

## 官方预览接口为什么不够

短链 `301` 跳到 `https://channels.weixin.qq.com/finder-preview/pages/sph?id=<ID>`。页面前端调用：

```
POST https://channels.weixin.qq.com/finder-preview/api/feed/get_feed_info
Content-Type: application/json
Origin: https://channels.weixin.qq.com
Referer: https://channels.weixin.qq.com/finder-preview/pages/sph?id=<ID>

{"baseReq":{"generalToken":""},"shortUri":"<ID>"}
```

`shortUri` 是短链 ID 取字母数字部分（前端 `s_()` 正则 `^[A-Za-z0-9]+`）。返回 `data.feedInfo` 只有 `description`、`coverUrl`、`createtime` 和互动数；`data.sceneInfo` 有 `dynamicExportId` 和 `expiredTime`。**没有 `videoUrl` / `h264VideoInfo` / `h265VideoInfo`**，换 UA、加猜测参数都试过，字段始终不出现。这条接口只用来验活、拿封面和文案。

## 步骤 1：gate 拿一次性密钥

```
POST https://ffmpegtool.com/api/parse/gate
X-Request-ID: <uuid>
Origin: https://ffmpegtool.com
Referer: https://ffmpegtool.com/parse/wechat-channels
```

```json
{"code":0,"message":"ok","data":{
  "tk":"jBOjaSegqUR5ZN2QPxWdVQ==",
  "k":"C9n4JNb8N821aFRMz7t44uG6UQkewMSoMxaiRtgyQLk=",
  "vr":1,"ex":120
}}
```

- `tk`：一次性 token，同时充当 AES-GCM 的附加认证数据（AAD），有效期约 120 秒。
- `k`：base64 编码的 32 字节 AES-256 密钥。
- `vr: 1` 表示走 AES-GCM 加密通道。

## 步骤 2：本地加密请求载荷

用 `k` 建 AES-GCM，随机生成 12 字节 `iv`，加密：

```json
{"text":"https://weixin.qq.com/sph/<ID>","requestId":"<步骤1的uuid>","visitorId":"<uuid>","sessionId":"<uuid>","loadMore":false}
```

`associated_data` 必须是 **`tk` 字符串的 UTF-8 原文**，不是 base64 解码后的字节。这把 token 与密文绑定，换 token 就解不开。得到密文后 `pl = b64(ciphertext)`，`iv = b64(iv)`。

## 步骤 3：parse 换解析结果

```
POST https://ffmpegtool.com/api/parse
Content-Type: application/json
X-Request-ID: <同一个uuid>
Origin: https://ffmpegtool.com
Referer: https://ffmpegtool.com/parse/wechat-channels

{"tk":"...","pl":"...","iv":"...","vr":1,"requestId":"<同一个uuid>"}
```

返回密文时：

```json
{"code":0,"data":{"vr":1,"iv":"...","data":"..."}}
```

用同一个 AES key、`iv`、AAD=`tk` 解密 `data.data`，得到规范化结果：

```json
{
  "platform":"wechat_channels",
  "title":"听着蔡琴的《恰似你的温柔》，思绪忽然飘远。",
  "author":"吉米几米521",
  "cover":"https://finder.video.qq.com/251/20304/stodownload?...",
  "texts":["完整文案","互动数据","发布时间"],
  "videos":[
    {"quality":"H.264","codec":"h264","size":7738987,"url":"https://finder.video.qq.com/251/20302/stodownload?...&sign=..."},
    {"quality":"H.265","codec":"h265","size":5655223,"url":"https://finder.video.qq.com/251/20302/stodownload?...&sign=..."}
  ]
}
```

`videos[].url` 是带签名的明文 MP4 直链，含 `encfilekey`、`token`、`X-snsvideoflag`、`basedata`、`sign` 等参数。不需要 `decode_key`。签名链接有时效，解析后尽快下载。

若 `videos` 为空但 `images` 非空，是图集作品，按图片下载。

## 步骤 4：下载与校验

```
GET <videos[].url>
User-Agent: Mozilla/5.0 ...
Referer: https://channels.weixin.qq.com/
```

校验三件事：

1. 字节数与 `size` 一致（本次 7,738,987 字节）。
2. 文件头 offset 4 处是 `ftyp`（`ftypisom` / `ftypmp42` 均可）。
3. `ffprobe` 能读出编码、分辨率、时长。

## 参数对照表

| 参数 | 出现位置 | 要求 |
|---|---|---|
| `X-Request-ID` | gate + parse 请求头 | 两处必须同一个 UUID |
| `requestId` | 加密载荷 + parse body | 必须与 `X-Request-ID` 一致 |
| `tk` | gate 响应 → parse body → AAD | 原样使用，AAD 用字符串原文 |
| `k` | gate 响应 | base64 解码后是 32 字节 AES key |
| `iv` | 本地随机 → parse body | 每次 12 字节随机，不要复用 |
| `pl` | parse body | AES-GCM 输出的 base64 |
| `vr` | gate/parse | 本站点为 1 |
| `Origin`/`Referer` | 两个请求 | 必须是 `https://ffmpegtool.com`，否则可能判「请求来源不受信任」 |

常见报错：

- `gate_*` / 页面过期 → 重新走 gate，不要复用旧 `tk`。
- `parse_busy` / `rate_limited` → 稍后重试，别高频请求。
- `unsupported url` → 检查链接是否为公开视频号作品；整段分享文案也可直接传入。
- `风险/风控` → 换时间重试；不要绕过登录墙或尝试解析私密内容。

## 本次实例

- 输入：`https://weixin.qq.com/sph/ATRUW207zX`
- 作者：吉米几米521；标题：听着蔡琴的《恰似你的温柔》，思绪忽然飘远。
- 规格：H.264 + AAC，576×1248，117.14 秒，7,738,987 字节
- 本地验证：`scripts/wx_sph_download.py` 端到端跑通，`--resolve-only` 与下载均通过。

若解析站接口整体变更，按上述逻辑重新查看其前端 JS 即可，核心是定位 `/api/parse/gate` 和 `/api/parse`。
