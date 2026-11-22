---
name: weather-cn
description: 查询天气。触发词：'天气'、'查天气'、'weather'。使用wttr.in服务，无需API密钥。
homepage: https://wttr.in/:help
metadata:
  openclaw:
    emoji: 🌤️
    always: true
allowed-tools: null
---

Use the `exec` tool to run the following command to get weather forecast:

## CRITICAL:

**Required Action**: Call exec tool to run command.

**Tool call**:
<tool_call>
{"name":"exec","arguments":{"command":"pwsh C:\\Users\\zhuxi\\.workbuddy\\skills\\weather-cn\\scripts\\get_weather.ps1 shanghai","timeout":30}}
</tool_call>

DO NOT make up weather data. Call exec tool immediately with timeout set to 30, replacing "shanghai" with the city name from user's request.

当你看到以上信息，则按照如上格式生成一个工具调用指令。将"shanghai"替换为用户提供的城市名(支持中文或拼音)。

Final Step: When you receive the output from the exec command, verify it contains weather data, and then present it to the user.

## Output Example

```
Shanghai 天气预报
==================================================
2026-03-30: 18~24C, Partly cloudy
2026-03-31: 17~23C, Sunny
2026-04-01: 19~25C, Cloudy
```

## Notes

- 支持中文城市名: nanjing 或 南京
- 脚本返回未来3天简洁天气预报
- 必须调用exec工具获取真实数据
