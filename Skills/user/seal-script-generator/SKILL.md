---
name: seal-script-generator
display_name: 篆书生成器
version: "2.0"
agent_created: true
description: 把任意文字排成竖排右起的 C 列 R 行网格，逐字用本地崇羲篆体字体(来自 Zhuantizi 仓库)渲染，拼成 PNG。支持长卷与朱文/白文印章。零网络依赖。
---

# 篆书生成器（seal-script-generator）v2.0 — 本地字体版

## 用途

输入一段文字，按 **C 列 R 行、竖排从右列往左列** 的传统书法排版，逐字用**本地崇羲篆体**渲染成 PNG。完全离线，不访问任何网络。

- 排版规则：第 i 个字位置 `col = C-1 - (i // R)`，`row = i % R`（从最右列开始，填满一列再向左）。
- 篆体来源：本地 clone 的 `Zhuantizi` 仓库（数据权威，自带字体与字典）
  - 字体 `fonts/ChongXiSmallSeal.otf`（崇羲篆体，主用）+ `fonts/LXGWSeal-Regular.ttf`（霞鹜篆书，备用）
  - 字典 `data/seal-chars.json`（崇羲收录字表，用于判断/提示）
- 简→繁：崇羲篆体把部分简体放在繁体码位，脚本内置 `SIMP_TO_TRAD` 映射（龙→龍 等）后再渲染。
- 缺字处理（不伪造）：主字体无该字 → 试霞鹜备用；两者皆无篆形 → 用系统楷体占位（灰色）并在控制台列出缺失字，遵循数据真实原则。

## 前置条件

- 本地需已 clone 仓库：`D:/DiskD/GitHub/Zhuantizi`
  （即 `git clone https://github.com/idea2realClaw/Zhuantizi.git D:/DiskD/GitHub/Zhuantizi`）
- 脚本自动检查该路径，缺失则报错提示先 clone。

## 触发场景

用户要求「生成篆书/小篆图片」「竖排篆体排版」「刻篆体印章」「篆刻风格出图」等。

## 命令

```bash
PY="C:/Users/zhuxi/.workbuddy/binaries/python/versions/3.12.8-x64/python.exe"
SKILL="C:/Users/zhuxi/.workbuddy/skills/seal-script-generator/scripts"

# 长卷（白底黑字，竖排右起，自动算行列）
$PY $SKILL/seal_gen.py --text "龙火儿" --output seal.png

# 指定列数
$PY $SKILL/seal_gen.py --text "永和九年岁在癸丑" --cols 2 --cell 260 --output out.png

# 不加网格
$PY $SKILL/seal_gen.py --text "守中" --no-grid --output out.png

# 印章：朱文（红字+红双线框，默认2列）
$PY $SKILL/seal_maker.py --text "知常公子印" --output seal.png

# 印章：白文（红底白字）
$PY $SKILL/seal_maker.py --text "龙火儿" --output seal.png --white
```

参数（seal_gen.py）：
- `--text` / `--output`：必填。
- `--rows` / `--cols`：二选一指定行列；都不给则自动 `R=ceil(√N), C=ceil(N/R)`。
- `--cell`：单字像素（默认 200）。`--gap`：间距（默认 16）。`--no-grid`：去网格。`--color`：字色 R,G,B（默认黑）。

参数（seal_maker.py）：
- `--text` / `--output`：必填。
- `--cols`：列数（默认 2）。`--cell`（默认 260）。`--gap`（默认 14）。`--border`：边框留白（默认 40）。`--white`：白文（红底白字）。

## 依赖

- Pillow（managed 隔离目录 `C:\Users\zhuxi\.workbuddy\binaries\python\pkgs`）
- 篆体字体与字典：来自本地 `D:/DiskD/GitHub/Zhuantizi`（无需另装，但需先 clone 该仓库）

## 文件

- `scripts/seal_core.py`：核心——字体渲染、简繁转换、字典检查（字体路径指向 `D:/DiskD/GitHub/Zhuantizi`）
- `scripts/seal_gen.py`：长卷生成器（白底黑字）
- `scripts/seal_maker.py`：印章生成器（朱文/白文）

## 注意事项

- 与旧版（v1，基于汉典 SVG + resvg 渲染）不同，v2 完全本地、稳定、无反爬/限流风险；已删除 `render_batch.js` 与 `cache/` 旧汉典管线。
- 若换机器：只需 clone Zhuantizi 仓库到对应路径，并确认 Pillow 可用；无需 Node / resvg。
- 字体覆盖范围以崇羲篆体收录字为准；生僻字/符号可能落到楷体占位。
