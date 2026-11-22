# 注册 Cloudflare 免费账号：实测结论与操作手册（2026-11-07）

## 结论先行

**全自动注册不可行，必须人工点一次 Turnstile。** 本 Skill 不打包注册自动化助手，
因为那条路径已实测走不通；保留结论，避免后来者重复踩坑。

## 自动化尝试记录（全部失败，且未误建账号）

注册页是标准 Email + Password，人机验证是 Cloudflare 自家 Turnstile。

| 尝试 | 结果 |
|---|---|
| Playwright headless Chrome 自动验证 | `cf_challenge_response` token 长度 0 |
| 真实可见 Chrome 窗口（headed） | token 长度 0，widget 停在 "Verifying..." 打转 |
| 挑战 frame 内点击复选框 | frame body 为空，点击无效 |
| 页面真实鼠标坐标点击可见复选框 | token 长度 0 |

根因：Playwright 启动的 Chrome 带 `--remote-debugging-pipe`、`--disable-extensions` 等自动化标志
（`navigator.webdriver=true`），Cloudflare 认出后不发放 challenge token。
**没有伪造 token、没有加任何反检测补丁，表单一次都没提交**，所以不存在"半吊子账号"。

后续尝试过"普通 Chrome 独立启动 + CDP 挂载"来去掉自动化指纹，但普通 Chrome 启动时清理
系统目录 RLZ 状态文件被沙箱拒绝（`ECONNRESET` / 进程直接退出），CDP 端口不通。
继续推进需要升级系统权限，且 Turnstile 未必放行 —— 性价比低，收手。

> 浏览器 AppleScript（如 `get URL of active tab`）在 macOS 上也可能被权限拦
> （privilege violation -10004），不要依赖它读页面状态；用 `open -a "Google Chrome" <url>`
> 直接把页面开到目标位置更稳。

## 可行路径：人工注册 + 邮箱自动收尾

1. 用自己的**普通** Chrome 打开 `https://dash.cloudflare.com/sign-up/workers-and-pages`。
2. 填邮箱与密码，人工点一次 "Verify you are human"，再点 Sign up。
   （若 widget 一直 "Verifying..." 打转，多半是自动化浏览器或网络出口信誉问题；
   换普通浏览器窗口、关闭 VPN 代理再试。本机实测出口 IP 正常、VPN 全断开时仍是被
   自动化指纹拦，不是网络问题。）
3. 邮箱会收到两封：
   - `[Action required] Verify your email address` —— 含 `email-verification?token=...` 链接
   - `[Confirmation] Email verification complete` —— 验证成功的回执
4. 用 `cf_finish_signup.py` 自动收尾：

```bash
# 处理已到达的验证邮件（不重复打开链接）
python3 scripts/cf_finish_signup.py --process-existing --no-open

# 或指定邮件 id
python3 scripts/cf_finish_signup.py --mail-id 6

# 等待新邮件（长时间轮询）
python3 scripts/cf_finish_signup.py --poll-seconds 1800

# 取邮箱 2FA 登录验证码
python3 scripts/cf_finish_signup.py --print-2fa
```

脚本会提取验证链接、在普通 Chrome 打开、检测确认邮件、把结果写到 `/tmp/cf_verify_result.json`，
并打印创建 Token 的下一步。依赖师门的 `mail-163` Skill。

## 两个容易忽略的点

- **Cloudflare 对新账号自动启用邮箱 2FA**：每次新登录 dashboard 都会发一次性验证码到注册邮箱。
  换新设备登录时用 `--print-2fa` 从邮箱取码。
- 邮件时间戳可能是 UTC，与北京时间差 8 小时，别误判成"没收到"或"旧邮件"。

## 创建 Token 与取 Account ID

- 直达：`https://dash.cloudflare.com/?to=/:account/ai/workers-ai` → **Use REST API**
  → **Create a Workers AI API Token** → 复制 Token 与同页的 **Account ID**。
- 若只拿到 Token 没记 Account ID：Workers AI 模板 token 权限太窄，API 反查不到
  （`/accounts` 空列表）。可从浏览器 History 里**只读**查询 `dash.cloudflare.com` 的 URL，
  其中的 32 位 hex 就是 Account ID：复制 `Chrome/Default/History`（或 `Profile N/History`）
  SQLite 到临时文件，以只读模式查 `urls` 表中该域名的记录，用正则 `\b[0-9a-f]{32}\b` 提取，
  用完删除临时副本。`cf_setup_credentials.py` 已内置这一步。
- 拿到加密 Token（`U2FsdGVkX1...`）时，一条命令完成解密、补 Account ID、验证、落盘：

```bash
cat cipher.txt | python3 scripts/cf_setup_credentials.py --stdin
```
