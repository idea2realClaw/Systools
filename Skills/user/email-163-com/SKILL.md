---
name: email-163-com
description: 163邮箱工具。触发词：'发邮件'、'查看邮件'、'读邮件'、'搜索邮件'。
metadata:
  openclaw:
    emoji: 📧
    always: false
allowed-tools: null
---

## CRITICAL: 必须调用exec工具

看到此技能时,你必须根据用户需求立即调用exec工具。不要输出代码块,不要描述步骤。

## 1. 读取邮件

读取最新5封:
<tool_call>
{"name":"exec","arguments":{"command":"python C:\\Users\\zhuxi\\.workbuddy\\skills\\email-163-com\\main.py read"}}
</tool_call>

读取指定数量:
<tool_call>
{"name":"exec","arguments":{"command":"python C:\\Users\\zhuxi\\.workbuddy\\skills\\email-163-com\\main.py read --count 10"}}
</tool_call>

读取完整邮件(含正文):
<tool_call>
{"name":"exec","arguments":{"command":"python C:\\Users\\zhuxi\\.workbuddy\\skills\\email-163-com\\main.py read --id 123"}}
</tool_call>

## 2. 发送邮件

简单发送:
<tool_call>
{"name":"exec","arguments":{"command":"python C:\\Users\\zhuxi\\.workbuddy\\skills\\email-163-com\\main.py send --to friend@example.com --subject \"Hello\" --body \"Hi!\""}}
</tool_call>
