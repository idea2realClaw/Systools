# Systools — 系统小工具集合

一组**纯标准库、零第三方依赖、跨平台（Windows / macOS / Linux）**的 Python 小工具，
用于排查端口占用、释放端口，以及探测机器架构并创建架构匹配的 Python 虚拟环境。

## 目录结构

```
Systools/
├── README.md                # 本文件：总览所有工具
├── portcheck/               # 端口相关工具
│   ├── portcheck.py         # 查端口被哪个进程占用
│   ├── portrelease.py       # 查端口占用进程并可安全 kill 释放
│   └── README.md            # portcheck 的详细文档（含示例 / 各平台实现）
└── createvenv/              # 虚拟环境相关工具
    ├── checkvenv.py         # 探测系统架构 + 扫描全盘 Python + 推荐基础解释器
    └── createvenv.py        # 在指定路径创建架构匹配的 .venv
```

> 运行环境：任意 Python 3（脚本自身不需要虚拟环境）。在目标目录执行即可，例如
> `python portcheck/portcheck.py 4099`。

---

## 一、portcheck —— 端口排查工具包

### 1. `portcheck.py` —— 查端口被谁占用

**功能**
- 给定端口号，返回占用该端口的 **进程 PID + 进程名**（TCP / UDP 均可）。
- 不传端口参数时：先打印用法，再**列出当前所有使用中的端口**（含协议、地址、PID、进程名）。
- 支持 `-d / --details` 显示进程详情：启动时间、可执行路径、完整命令行、父 PID，
  若是 Python 进程还会识别它跑的是哪个脚本 / 模块（`script: xxx` / `module: xxx`）。
- 支持 `--json / -j` 输出机器可读 JSON（UTF-8 美化），方便脚本解析。
- **退出码约定**：单端口查询时，找到进程退出码 `0`，未占用退出码 `1`（便于 `if` 判断）。

**用法**

```bash
# 查单个端口
python portcheck/portcheck.py 4099
python portcheck/portcheck.py -p 4099

# 不传参数：打印用法 + 列出全部使用中端口
python portcheck/portcheck.py

# JSON 输出
python portcheck/portcheck.py --json          # 全部端口（JSON 数组）
python portcheck/portcheck.py 4099 --json     # 单个端口（JSON 对象）
python portcheck/portcheck.py -j 4099         # -j 是 --json 简写

# 带进程详情
python portcheck/portcheck.py 4099 -d
python portcheck/portcheck.py -d              # 全部端口 + 详情
```

**示例**

```bash
$ python portcheck/portcheck.py 4099
Port 4099 is used by:
  PID 6628     python.exe

$ python portcheck/portcheck.py 9999
No process is using port 9999.
```

> 更详细的字段说明、各平台实现差异、JSON 结构示例见 `portcheck/README.md`。

---

### 2. `portrelease.py` —— 查端口占用并安全释放

**功能**
- 列出占用指定端口的所有进程：**PID、进程名、所属用户**（TCP / UDP 均可）。
- 对每个进程同样打印详情（启动时间、命令行、可执行路径、父 PID、Python 应用识别）。
- 可选 **kill 释放**端口，但内置**安全联锁**：
  - 仅当占用该端口的**所有进程都属于同一用户**（且用户可确定）时，才会询问是否 kill；
  - 若进程属于**不同用户**（或用户无法确定），**拒绝自动 kill**，提示你手动处理，避免误杀他人进程。
- 支持 `-y` 自动确认 kill、`-n / --dry-run` 只列不杀。

**用法**

```bash
# 查看占用 4099 的进程（不杀）
python portcheck/portrelease.py 4099
python portcheck/portrelease.py -p 4099

# 只列出、绝不 kill（演练）
python portcheck/portrelease.py 4099 -n

# 确认后自动 kill（不再交互询问）
python portcheck/portrelease.py 4099 -y
```

**示例**

```bash
$ python portcheck/portrelease.py 4099
Processes using port 4099:
PID      Process                     User
----------------------------------------------------------------
6628     python.exe                  DESKTOP\zhuxi

All 1 process(es) belong to the same user: DESKTOP\zhuxi
Kill all 1 process(es)? [y/N] y
Killing...
  [OK]   PID 6628 killed.
Done. 1/1 process(es) killed.
```

> 注意：kill 进程可能需要管理员 / root 权限。

---

## 二、createvenv —— 虚拟环境工具包

### 3. `checkvenv.py` —— 探测系统与 Python 环境

**功能**
- 检测操作系统与 **CPU 架构族**（`arm` / `x86` + 位数），并给出人类可读标签。
  - 在 ARM64 Windows 上能穿透 x86 模拟层，识别真实硅基架构（arm64），而非被模拟层骗报成 amd64。
- 读取**真实 CPU 型号名**与**额定最大主频**（Windows→WMI、macOS→sysctl、Linux→/proc/cpuinfo）。
- **扫描全盘** Python 解释器，逐个报告：版本、架构（arm64 / amd64）、是否带 `venv` 模块、安装路径、scripts 与 site-packages 目录。
- 给出**推荐的基础解释器**：优先「能建 venv + 架构与机器原生匹配 + 版本最高」。

**用法**

```bash
# 人类可读报告
python createvenv/checkvenv.py

# 机器可读 JSON（含 system / cpu / pythons / recommended）
python createvenv/checkvenv.py --json
python createvenv/checkvenv.py -j
```

**示例**

```bash
$ python createvenv/checkvenv.py
======================================================================
System
======================================================================
  OS            : Windows
  Arch family   : arm
  Bits          : 64
  Label         : ARM64
  CPU           : Snapdragon X Elite ...
  Max clock     : 3.40 GHz

Python environments found (3)
======================================================================
  3.13.12  arm64 [venv]
    exe       : C:\Users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe
  ...

Recommendation
======================================================================
  Use this interpreter to build .venv:
    C:\Users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe  (3.13.12)
```

---

### 4. `createvenv.py` —— 创建架构匹配的虚拟环境

**功能**
- 在指定路径下创建 `.venv`：**架构感知**——ARM 机器用 arm64 Python 建 venv，x86 用 amd64；
  **绝不**用跨架构解释器去建 venv（否则包不兼容）。
- 自动调用 `checkvenv` 检测并挑选最佳基础解释器；若本机没有原生架构且带 `venv` 的 Python，
  则**下载对应架构的官方安装包**（Windows 下实现，arm64 / amd64），静默安装到临时目录后再建 venv。
- 支持 `-y` 跳过下载确认、`-n` 演练（只打印计划不下载不创建）、`-f` 覆盖已存在的 `.venv`、
  `--use-python <exe>` 强制指定基础解释器、`--python-version X.Y.Z` 指定下载版本。

**用法**

```bash
# 在 ./myproject 下创建 .venv（自动选最佳解释器）
python createvenv/createvenv.py ./myproject

# 自动确认可能触发的下载
python createvenv/createvenv.py ./myproject -y

# 只打印计划，不下载、不创建
python createvenv/createvenv.py ./myproject -n

# 覆盖已存在的 .venv
python createvenv/createvenv.py ./myproject -f

# 强制用某个解释器（跳过自动探测）
python createvenv/createvenv.py ./myproject --use-python C:\Python313\python.exe

# 明确要下载的版本
python createvenv/createvenv.py ./myproject --python-version 3.13.5
```

**创建后激活（示例）**

```bash
# Windows
.\myproject\.venv\Scripts\activate

# macOS / Linux
source ./myproject/.venv/bin/activate
```

---

## 通用说明

- **零依赖**：所有脚本仅用 Python 标准库，无需 `pip install` 任何东西。
- **跨平台**：Windows / macOS / Linux 均支持；端口类工具按平台自动切换底层命令
  （Windows `netstat`+`tasklist`、macOS `lsof`+`ps`、Linux `ss`+`/proc`）。
- **运行方式**：直接用系统任意 Python 3 执行对应脚本即可，无需先建虚拟环境。
- 与 `Systools` 同级的私有仓库（GitHub: `idea2realClaw/Systools`）已包含这些工具。
