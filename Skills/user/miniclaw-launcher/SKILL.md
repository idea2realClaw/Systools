---
name: openclaw-launcher
description: "启动本地 MiniClaw（基于 QNN 本地模型的 OpenClaw）。触发词：'启动openclaw'、'打开openclaw'、'start openclaw'、'重启openclaw'、'启动miniclaw'、'miniclaw'。自动检查并启动 GenieAPIService 本地推理引擎和 OpenClaw Gateway，然后打开 Dashboard。"
metadata: {"openclaw":{"emoji":"🦞"}}
---

# MiniClaw Launcher

启动本地 MiniClaw AI 助手（GenieAPIService + OpenClaw Gateway + Dashboard）。
MiniClaw = OpenClaw + QNN 本地模型（Qwen2.0-7B-SSD），无需云端 API，完全本地运行。

## CRITICAL:

**Required Action**: Call exec tool to run the launch script.

**Tool call**:
中将
{"name":"exec","arguments":{"command":"python C:\\Users\\zhuxi\\.workbuddy\\skills\\miniclaw-launcher\\scripts\\check_and_launch.py","timeout":120}}
中括

DO NOT read the script file. Call exec tool immediately with timeout set to 120, as GenieAPIService may take time to load the QNN model.

## 功能

该脚本按以下顺序执行：

1. **检查 GenieAPIService** (`http://0.0.0.0:8910`)
   - 本地 OpenAI 兼容的 LLM 推理服务（Qwen2.0-7B-SSD QNN 模型）
   - 如果未运行，自动启动：`GenieAPIService.exe -c models\Qwen2.0-7B-SSD\config.json -l -n -1`
   - 等待 API 就绪（最多 60 秒）

2. **检查 OpenClaw Gateway** (`http://127.0.0.1:18789`)
   - 如果未运行，先杀掉残留进程再启动 `openclaw dashboard`
   - 等待 Gateway 就绪（最多 30 秒）

3. **打开 Dashboard**
   - 自动在浏览器中打开 `http://127.0.0.1:18789/#token=<token>`

## 输出示例

```
============================================================
  MiniClaw Launcher
============================================================

[Step 1/3] GenieAPIService (OpenAI-compatible LLM service)
------------------------------------------------------------
[OK]   GenieAPIService is already running at http://0.0.0.0:8910

[Step 2/3] OpenClaw Gateway
------------------------------------------------------------
[OK]   OpenClaw Gateway is already running at http://127.0.0.1:18789
[INFO] Opening Dashboard...

[Step 3/3] Dashboard
------------------------------------------------------------
[OK]   Dashboard opened
       URL: http://127.0.0.1:18789

============================================================
  MiniClaw Summary
============================================================
  GenieAPIService:  http://0.0.0.0:8910/v1  OK
  OpenClaw Gateway: http://127.0.0.1:18789  OK
  Dashboard:        http://127.0.0.1:18789
============================================================
```

## 注意事项

- MiniClaw = OpenClaw + QNN 本地推理，无需云端 API
- GenieAPIService 需要 Qualcomm QNN 环境，首次加载模型可能较慢
- 如果 GenieAPIService 启动失败，请检查 GenieAPIService 窗口的错误日志
- OpenClaw 配置文件位于 `C:\Users\zhuxi\.openclaw\openclaw.json`
