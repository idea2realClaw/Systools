---
name: github-privacy-publish
description: 把本地项目安全地上传到 GitHub —— 建仓前做六类隐私排查、写严格 .gitignore、大文件走 Git LFS、清洗 Git 历史、从远端全新克隆做最终核验、打版本标签。触发词：上传到GitHub、推到GitHub、创建repo、发布仓库、开源这个项目、隐私排查、脱敏后上传、gitignore隔离隐私、打标签发版。
agent_created: true
---

# GitHub 隐私安全发布

把本地项目推上 GitHub，且**不泄露任何隐私**。

## 铁律

> **无论私有库还是公开库，一律用同一套最严标准。**

私有不是免死金牌：仓库可能改公开、可能加协作者、token 可能泄露、账号可能被盗。用户（师父）2026-08-03 明确要求同一标准。

第二条铁律：**只改文件不够，Git 历史必须一起洗。** 已 push 的旧 commit 用 `git log -p` 照样翻得出来。

## 流程

### 0. 前置检查

```bash
gh auth status          # 确认已登录
git lfs version         # 若有 >50MB 文件需要
```

### 1. 六类隐私排查（建仓前必做）

用 `scripts/privacy_scan.sh <项目路径>` 一次性扫完，或手工按下表逐类查。

| # | 类别 | 典型形态 | 处置 |
|---|---|---|---|
| 1 | **凭据密钥** | api_key、token、password、`sk-xxx`、`ghp_xxx`、`.pem`/`.key` | 从代码剥离，`.gitignore` 排除 |
| 2 | **本机绝对路径** | `C:\Users\<名>\...`、`C:\WoS_AI\...`、`/home/xxx/` | 替换为 `<local-build-workspace>` 等占位符或环境变量 |
| 3 | **个人信息** | 邮箱、手机号、真实姓名、身份证 | 脱敏或删除 |
| 4 | **运行时产物** ⚠️ | `outputs/`、`uploads/` 里的**用户照片/人脸/录音** | `.gitignore` 排除，**这类往往是最大风险** |
| 5 | **内网/内部编号** | `192.168.x`、`10.x`、内部规范引用如 `edition-dual-form §8 "缺口 10"` | 删除或改写为通用表述 |
| 6 | **文档里的私人生活描述** ⚠️ | 真实踩坑：校准数据写成 `20 real face images (wedding photos)`；测试输入写成 `DOY06909.jpg (real face)` | 改为 `private local dataset, not redistributed` |

**第 4、6 类最容易漏**——它们不是"密码"，扫 `password|token` 那套正则抓不到，但泄露的是真人影像和私人生活。

**注意区分真假阳性**：
- `import secrets` / `secrets.token_hex()` 是 Python 标准库，不是泄露。
- `%LOCALAPPDATA%`、`$HOME` 是环境变量引用，**正确做法**，保留。
- 芯片型号（`X1E78100`）、SDK 版本号是公开产品信息，保留。

### 2. 写 .gitignore

把隐私类放最前面并加注释说明**为什么**。参考 `references/gitignore-template.txt`，必含：
运行时产物（`outputs/ uploads/ inputs/ runs/`）、样本媒体（`samples/ testdata/ *.heic`）、
凭据（`.env* *.pem *.key credentials*.json secrets.* id_rsa* .netrc .npmrc .pypirc`）、
本地 agent 状态（`.workbuddy/ .claude/ .cursor/ .idea/ .vscode/`）、
Python 缓存与 venv、打包产物、日志与本地数据库、OS 垃圾文件。

### 3. 大文件走 Git LFS

单文件 >50MB 触发 GitHub 警告，>100MB 直接拒收。

```bash
git init -b main
git lfs install --local
```

`.gitattributes`：
```
*.bin  filter=lfs diff=lfs merge=lfs -text
*.onnx filter=lfs diff=lfs merge=lfs -text
*.pt   filter=lfs diff=lfs merge=lfs -text
*.bat text eol=crlf      # Windows 批处理必须 CRLF，否则 cmd.exe 解析出乱码伪指令
*.cmd text eol=crlf
```

提交后**必须验证** LFS 真的接管了：
```bash
git lfs ls-files      # 应列出大文件
```

### 4. 提交并建仓

```bash
git add -A
git diff --cached --name-only     # 逐行核对清单，确认没有意外文件
git commit -m "..."
gh repo create <名> --private --source=. --remote=origin --description "..."
git push -u origin main
```

### 5. 若发现漏网之鱼 —— 清洗历史

改完文件后：

```bash
git add -A && git commit --amend --no-edit    # 单 commit 场景
git tag -d v0.0.1 && git tag -a v0.0.1 -m "..."  # commit SHA 变了，tag 要重打
```

多 commit 场景用 `git filter-repo --replace-text` 或 `git rebase -i`。

**推送前务必告知用户 force push 的局限**：
- GitHub 上被覆盖的旧 commit 变成**游离对象**，仍可通过完整 SHA 的 URL 直接访问；
- 官方不保证何时 GC，需开工单联系 GitHub Support 才能彻底清除；
- **最彻底是删库重建**（`gh repo delete` + 重新 create + push），新仓库成本极低时优先推荐。

由用户拍板后再执行：
```bash
git push --force-with-lease origin main
git push --force origin <tag>
```

### 6. 最终核验（关键，不可省）

**必须从 GitHub 全新克隆后扫描**，不能只看本地：

```bash
cd /tmp && GIT_LFS_SKIP_SMUDGE=1 git clone -q <url> verify && cd verify
git log -p --all | grep -inE "<隐私正则>"      # 全历史
grep -rniE "<隐私正则>" . --exclude-dir=.git   # 工作树
```

`GIT_LFS_SKIP_SMUDGE=1` 跳过 LFS 下载，秒级完成。

**坑**：在原仓库里跑 `git log -p --all` 会把 `refs/remotes/origin/*` 的**旧引用**也算进去，导致刚洗完的历史看起来"还有隐私"。要么单独指定分支 `git log -p main`，要么全新 clone。

核验完删掉临时目录（Windows 上 `rm -rf` 需给**绝对路径**，`/tmp/xxx` 会被安全删除机制以"relative path rejected"拒绝；用 `cygpath -w /tmp` 转换）。

### 7. 打标签

```bash
git tag -a v0.0.1 -m "v0.0.1 - initial release
<要点列表>"
git push origin v0.0.1
```

## 交付前必做

- [ ] 六类扫描全过
- [ ] `git lfs ls-files` 确认大文件走 LFS
- [ ] 从 GitHub 全新 clone 扫描，全历史零残留
- [ ] tag 已推送，`git ls-remote --tags origin` 可见
- [ ] 临时克隆目录已删

## 已知可接受项

commit 的 author email 会永久写进每个 commit。师父已明确**保留** `idea2realSoft@gmail.com` 作为开发身份邮箱、不算隐私，**不要再问是否换 GitHub noreply**。
