---
name: read-arxiv-paper
description: Use for arxiv.org paper URLs (e.g. arxiv.org/abs/...). Triggers: 'read/summarize this arxiv paper', '阅读论文', '读论文', '看论文'. NOTE: arxiv URLs must use this skill, NOT summarizenews.
metadata: {"openclaw":{"emoji":"📄","always":true}}
allowed-tools: 
---

## Instructions

Given an arXiv URL, you MUST call the `exec` tool immediately. Do NOT describe the steps — just call the tool.

**Step 1**: Extract the arxiv ID from the URL (e.g. from `https://arxiv.org/abs/1706.03762` → ID is `1706.03762`).

**Step 2**: Call `exec` with this exact command (replace `{arxiv_id}` with the actual ID):

```
python C:\Users\zhuxi\.workbuddy\skills\read-arxiv-paper\scripts\fetch_arxiv.py {arxiv_id}
```

**Step 3**: Use the script output as the paper content and produce a summary covering: title/authors, problem, contributions, method, results, takeaways.

## Example

User: 帮忙阅读一下这篇论文 https://arxiv.org/abs/1706.03762

You MUST call exec immediately:
<tool_call>
{"name": "exec", "arguments": {"command": "python C:\\Users\\zhuxi\\.workbuddy\\skills\\read-arxiv-paper\\scripts\\fetch_arxiv.py 1706.03762"}}
</tool_call>
