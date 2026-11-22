---
name: email-163-com
description: 163 邮箱的相关操作，包括查询、发送、总结等（通过 Python 运行 main.py）
---

## 1. 基本使用

```
# 读取邮件
python main.py read

# 发送邮件
python main.py send --to friend@example.com --subject "Hello" --body "Hi!"

# 发送附件
python main.py send --to friend@example.com --subject "File" --attach file.pdf

# 列出文件夹
python main.py folders
```

---

## 📖 命令参考

### ✉️ 发送邮件

```
# 简单发送
python main.py send --to --subject --body

# 发送 HTML 邮件
python main.py send --to --subject --html "
<h2>Hello</h2>
<p>This is a test mail.</p>
"

# 发送附件
python main.py send --to --subject   --attach file1.pdf   --attach file2.txt
```

---

### 📬 读取邮件

```
# 读取最新 5 封
python main.py read

# 读取指定数量
python main.py read --count 10

# 读取指定文件夹
python main.py read --folder "已发送" --count 5

# 读取完整邮件（含正文）
python main.py read --id 123 --full
```

---

### 📁 文件夹管理

```bash
# 列出所有文件夹
python main.py folders

# 创建文件夹
python main.py folder create "MyFolder"

# 删除文件夹
python main.py folder delete "MyFolder"
```

---

### 🔍 邮件搜索

```bash
# 按发件人搜索
python main.py search --from "Cloudflare"

# 按主题搜索
python main.py search --subject "verify"

# 组合搜索
python main.py search   --from "阿里云"   --subject "通知"   --count 10
```

---

### 🗂️ 邮件操作

```bash
# 删除邮件
python main.py delete --id 123

# 移动邮件
python main.py move --id 123 --to "已删除"

# 标记已读
python main.py flag --id 123 --set seen

# 标记未读
python main.py flag --id 123 --unset seen
```

---

### 📎 附件管理

```bash
# 列出邮件附件
python main.py attachments --id 123

# 下载附件
python main.py attachments --id 123   --download   --output ~/Downloads/
```

---

## 🔧 配置文件

### 配置文件位置

```text
~/.config/email-163-com/config.json
```

---

## 💡 使用示例

### 示例 1：发送日常工作邮件

```bash
python main.py send --to colleague@example.com   --subject "项目进度更新"   --file report.txt   --attach progress.pdf
```

---

### 示例 2：查看未读邮件

```bash
python main.py read --count 10 --unread
```

---

### 示例 3：搜索特定邮件

```bash
python main.py search   --from "Cloudflare"   --subject "verify"   --count 5
```

---

### 示例 4：清理垃圾邮件

```bash
# 搜索垃圾邮件
python main.py search --folder "垃圾邮件" --count 100

# 删除垃圾邮件
python main.py delete --folder "垃圾邮件" --all
```

---

## 📋 输出格式示例

### 读取邮件

```
📬 INBOX: 16 messages total

📧 From: 阿里云
Subject: 域名信息修改成功通知
Date: Wed, 18 Feb 2026 22:00:53
ID: 16
Flags: \Seen
--------------------------------------------------
📧 From: "Cloudflare" <noreply@notify.cloudflare.com>
Subject: [Action required] Verify your email address
Date: Wed, 18 Feb 2026 14:17:02
ID: 15
Flags:
--------------------------------------------------
```

---

### 发送邮件

```
✅ Message sent successfully!
To: friend@example.com
Subject: Hello
Attachments: file.pdf (1.2 MB)
```

---

## ✅ 端侧 / openclaw 使用建议

- 推荐使用 **短参数 + 明确子命令**
- 避免交互式输入（如 input()）
- 所有错误应直接 stdout 输出，避免 traceback
- 建议 `main.py` 中使用：

```python
if __name__ == "__main__":
    main()
```
