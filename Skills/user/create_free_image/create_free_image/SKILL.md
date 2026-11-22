---
name: create_free_image
description: "用 Cloudflare Workers AI 的免费额度批量生成高质量图片（FLUX.1 schnell，约 173 张/天、无水印、可写进 Python 脚本）。当用户要求免费生图、批量出图、把 AI 生图接入脚本/日报/自动化，或提到 Workers AI / FLUX.1 schnell / 免费图片 API / 加密 API Token 落地时使用。"
metadata:
  {
    "clawdbot":
      {
        "requires": { "bins": ["python3"] },
        "tags": ["免费生图", "AI绘图", "Cloudflare", "Workers AI", "FLUX", "批量", "API", "python"]
      },
  }
---

# create_free_image — 免费、可脚本化的高质量生图

把 2026-11-07 实测跑通的链路固化成一个 Skill：**Cloudflare Workers AI REST API + FLUX.1 schnell**。
免费额度约 **10,000 Neurons/天（≈173 张 1024 图）**，无水印、无需信用卡、可批量、可写进日报流程。

实测产物见 `examples/sample_output.jpg`（436 KB 商业静物，约 57.6 neurons）。

## 一、什么时候用 / 不用

| 场景 | 建议 |
|---|---|
| 批量出图、接入脚本、日报配图 | 用本 Skill（免费 API，参数化 CLI） |
| 一天几张、要最精致的单张 | 网页端 Google Flow / Bing 更省事，不必写脚本 |
| 本地部署 ComfyUI + 开源模型 | 不适用：Intel Mac / 无独显机器跑不动（需 13–16GB 显存），别踩 |
| 内置 ImageGen 工具 | 不适用：按积分扣费（约 5–10 积分/张），**不属于免费路径**，批量别用 |

## 二、快速开始（3 步）

```bash
# 1. 生成 0600 配置模板
python3 scripts/cf_image_gen.py --init-config

# 2. 填凭据（二选一）
#    a. 直接编辑 ~/.workbuddy/cf_workers_ai.conf，填 account_id / api_token
#    b. 用环境变量经脚本落盘（token 不进 shell history）
export CF_ACCOUNT_ID=<32位hex> CF_API_TOKEN=<token>
python3 scripts/cf_image_gen.py --save-credentials
#    若手上是 crypto.html / CryptoJS AES 密文（U2FsdGVkX1...），用：
cat cipher.txt | python3 scripts/cf_setup_credentials.py --stdin

# 3. 出图
python3 scripts/cf_image_gen.py --prompt "A celadon tea cup on coarse linen, morning backlight, commercial still-life photography" --out ./images
```

凭据获取：登录 `https://dash.cloudflare.com/?to=/:account/ai/workers-ai` → **Use REST API** →
**Create a Workers AI API Token**（模板会自动预填 `Workers AI - Read` 与 `Workers AI - Edit`）→
复制 Token 和 Account ID。**只给 Read 会返回 403。**

零第三方依赖即可出图（纯标准库 urllib）；只有 `--resize` 需要 `Pillow`。

## 三、参数速查

| 参数 | 作用 |
|---|---|
| `--prompt` / `--prompt-file` / `--batch-file` | 单条 / 文件 / 批量队列（三选一） |
| `--steps` | 扩散步数 1–8，默认 4（模型上限 8） |
| `--model` | 默认 `@cf/black-forest-labs/flux-1-schnell` |
| `--extra-json` | 追加符合目标模型 schema 的字段（FLUX.1 schnell 不需要） |
| `--out` / `--prefix` / `--log` | 输出目录 / 文件名前缀 / JSONL 审计日志 |
| `--resize WxH` + `--resize-mode crop\|contain` | **本地**后处理（API 没有尺寸参数） |
| `--timeout` / `--retries` / `--backoff` | 超时 / 指数退避重试（429、5xx、网络错误） |
| `--quota` | 每日 neuron 预算告警阈值 |
| `--config` | 配置文件路径，默认 `~/.workbuddy/cf_workers_ai.conf` |
| `--init-config` / `--force` / `--save-credentials` | 配置模板 / 覆盖 / 从环境变量落盘 |
| `--self-test` / `--dry-run` / `--verbose` | 10 项离线单测 / 只预览请求不调 API / 调试日志 |

批量队列 `examples/jobs.jsonl`：每行一个 JSON，**只放 `prompt` 和可选 `steps`**。
其它字段会被合并进请求体，而 REST schema 是 `additionalProperties: false`，多一个字段就 400。

```bash
python3 scripts/cf_image_gen.py --batch-file examples/jobs.jsonl --out ./images
```

## 四、"效果好"的真正杠杆

不在换工具，在提示词结构。同一张免费额度，按这个顺序写出片率明显更高：

> **主体** + **场景/光线** + **镜头与景别** + **材质质感** + **风格参照** + **用途与留白**

FLUX.1 schnell 对英文提示词遵循更稳，中文容易丢细节。再补两招：
先出小图挑构图 → 再局部重绘/放大精修；不满意处用"把 X 改成 Y"接着迭代，比重新抽卡省额度。

## 五、必须记住的硬事实 / 坑

完整版见 `references/api_facts.md`，这里列会直接导致失败的：

1. **输入 schema 只收 `prompt`(1–2048) 和 `steps`(≤8)**，且 `additionalProperties: false`。
   网上带 `seed` 的示例是 Worker binding 层，**REST 调不通**；也没有 `size/width/height`。
2. **输出**是 `{"result":{"image":"<base64 JPEG>"}}`，脚本已负责解码落盘。
3. **免费额度 10,000 Neurons/天**，UTC 0 点重置。该模型按 `4.80×tile + 9.60×step` 计费，
   1024 图 4 步约 57.6 neurons ≈ 173 张/天。
4. **Google Gemini API 没有图像免费额度**（Nano Banana 全系 Free Tier 为 Not available），
   免费的是 Gemini App / Flow 网页端，不是 API；别照抄旧教程。
5. **Pollinations.ai 已非"一行 URL 无限出图"**，匿名层只剩 Sana、约 40 秒/张、可能带水印。
6. **注册账号必须人工过一次 Turnstile**：Playwright 驱动的 Chrome 四种正当方式均拿不到 challenge
   token，不做反检测伪装。结论与操作细节见 `references/signup_notes.md`。
7. Cloudflare 对新账号**自动启用邮箱 2FA**，之后每次新登录 dashboard 会发一次性验证码。

## 六、安全边界（强制）

- 共享密钥、API Token、Account ID、邮箱授权码**明文不得**出现在回复、文档、日志、脚本默认值、
  命令行 argv、公开帖子或长期记忆中。描述一律打码（如 `cfut***a842`）。
- 配置文件始终 `0600`；`--save-credentials` / `cf_setup_credentials.py` 通过子进程环境传递秘密，
  不进 shell history。
- 遇到 `U2FsdGVkX1...` 密文，用 `shared-secret-crypto` Skill 的 `crypto_secret.py` 解密；
  共享密钥从长期记忆读取，**不要再向用户索要**。提取密钥的正则必须只取 ASCII
  （`共享密钥[：:]\s*([A-Za-z0-9_-]+)`），用 `\S+` 会吞掉后面的中文说明导致 `bad decrypt`。
- 打包分发 Skill 前，确认包内**不含** `*_workers_ai.conf`、`mail163.conf` 或任何真实凭据。

## 七、组件与可选依赖

| 文件 | 作用 | 依赖 |
|---|---|---|
| `scripts/cf_image_gen.py` | 核心生图 CLI（参数化、重试、审计日志、额度估算、凭据打码） | 标准库；`--resize` 需 Pillow |
| `scripts/cf_setup_credentials.py` | 加密 Token → 自动补 Account ID → 验证 active → 落盘 0600 | `shared-secret-crypto` Skill；可选 Chrome 历史 |
| `scripts/cf_finish_signup.py` | 163 邮箱收尾：取验证链接、自动打开、检测确认邮件、取 2FA 登录码 | `mail-163` Skill（师门环境） |
| `references/api_facts.md` | 官方文档核实结果与计费口径 | — |
| `references/signup_notes.md` | 注册流程结论、Turnstile 失败记录、2FA 提醒 | — |
| `examples/` | 批量队列示例、提示词模板、实测样图 | — |

后两个脚本是师门环境的可选辅助；**核心出图只依赖 `cf_image_gen.py` + 配置文件**，
单独拷走也能用。

## 八、验证状态

- `cf_image_gen.py --self-test`：10 项离线检查全过（不发网络请求、不需要凭据）。
- `--dry-run`：正确显示打码请求体、URL 与 neuron 估算。
- **真实链路已跑通**：Token `active`、配置 0600、首张 JPEG 436,587 字节，约 57.6 neurons。
- 本 Skill 不含注册自动化助手：该路径已实测不可行，保留结论而非坏脚本。
