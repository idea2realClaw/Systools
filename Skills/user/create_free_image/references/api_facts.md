# Workers AI 生图 API 核实结果（2026-11-07）

全部来自 `developers.cloudflare.com` 官方文档与本机实测，**不要凭记忆改参数**。

## Endpoint 与认证

```
POST https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/run/{MODEL}
Authorization: Bearer {API_TOKEN}
Content-Type: application/json
```

- 官方直达页：`https://dash.cloudflare.com/?to=/:account/ai/workers-ai` → Use REST API
- 模板 token 自动预填 **`Workers AI - Read` + `Workers AI - Edit`**；手工建 token 只给 Read 会 403。
- 模板 token 权限很窄：`GET /accounts` 返回空列表，`GET /user`、`GET /user/tokens` 全 403，
  **不能用来反查 Account ID**。Account ID 需从 dashboard 页面复制，或从已访问的 dashboard URL 中解析。
- `GET /user/tokens/verify` 可用，返回 `{"result":{"id":"...","status":"active"}}`，适合验证 token 是否有效。

## 模型：FLUX.1 schnell

- 模型 ID：`@cf/black-forest-labs/flux-1-schnell`
- 输入 schema（`additionalProperties: false`）：

| 字段 | 类型 | 约束 |
|---|---|---|
| `prompt` | string | 1–2048 字符，必填 |
| `steps` | integer | 1–8，默认 4 |

**不存在** `seed` / `size` / `width` / `height` / `image` / `guidance` 等字段。
网上带 `seed` 的示例来自 Worker binding / AI Gateway 层，REST 直调会被 schema 拒绝。
尺寸只能出图后本地处理（Pillow），脚本的 `--resize` 就是这么做的。

- 输出 schema：`{"result":{"image":"<base64 字符串>"}}`，实际是 **JPEG**，不是 PNG。
  脚本会校验 base64、按内容判定扩展名并落盘。

## 免费额度与计费

| 项 | 值 |
|---|---|
| 免费额度 | 10,000 Neurons / 天，**UTC 00:00 重置** |
| FLUX.1 schnell 计费 | `4.80 neurons / 512px tile` + `9.60 neurons / step` |
| 1024 图、4 步 | 约 **57.6 neurons** |
| 折算 | 约 **173 张/天** |

网上流传的"50–230 张/天"是模糊区间，按上面公式算才准。脚本 `--dry-run` 会给出每张估算，
`--quota` 用于在接近预算时告警。

## 错误处理

| HTTP | 常见原因 | 处理 |
|---|---|---|
| 400 | 请求体多字段 / prompt 超长 / steps>8 | 检查 `--extra-json` 与 batch JSONL 的字段 |
| 401 | token 无效或已撤销 | `/user/tokens/verify` 复核 |
| 403 | token 缺 `Workers AI - Edit`，或 Account ID 错 | 用官方模板重建 token |
| 429 | 额度耗尽或限流 | 脚本自动指数退避；次日 UTC 0 点重置 |

脚本对 429 / 5xx / 网络异常做指数退避重试（`--retries` / `--backoff`），
每次结果写 JSONL 审计日志（含 prompt、steps、估算 neurons、状态、输出路径或错误）。

## 排除掉的其它"免费"路径

| 通道 | 结论 |
|---|---|
| Gemini API（Nano Banana 全系） | Free Tier 标注 Not available，新 key 首调即 429/计费；免费的是 Gemini App / Flow 网页端 |
| Pollinations.ai 匿名层 | 2026 年只剩 Sana 模型、约 40 秒/张、可能带水印；新版 `gen.pollinations.ai` 要 key |
| 本地 ComfyUI + Z-Image / FLUX.2 | 需 13–16GB 显存，ComfyUI 桌面版只支持 Apple Silicon；Intel Mac CPU 模式无实用价值 |
| 内置 ImageGen 工具 | 按积分计费（约 5–10 积分/张），不是免费路径 |

网页端免费额度（Google Flow 约 20 张 Nano Banana Pro/天、Bing/MS Designer 15 张快速/天、
Leonardo 150 tokens/天、Ideogram 约 10 张/天）适合少量精品单张，不适合批量与脚本化。
各家商用授权条款口径不一，商用前查官网条款。
