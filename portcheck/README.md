# portcheck

查端口占用：给定端口号，返回占用该端口的 **进程 PID + 进程名**；不带参数运行时，先打印用法，再列出**当前所有使用中的端口**。

零第三方依赖，纯标准库实现，支持 **Windows / macOS / Linux** 三平台。

## 用法

```bash
# 查单个端口
python portcheck.py <port>
python portcheck.py -p <port>

# 不传参数：打印用法 + 列出全部使用中端口
python portcheck.py
```

### 示例

```bash
# 查 2026 端口被谁占用
$ python portcheck.py 2026
Port 2026 is used by:
  PID 6628     python.exe

# 端口没被占用
$ python portcheck.py 9999
No process is using port 9999.

# 列出全部端口（节选）
$ python portcheck.py

Proto  LocalAddress        Port   PID        Process
------------------------------------------------------------
TCP    127.0.0.1           2026   6628       python.exe
TCP    ::                  3737   16664      node
UDP    0.0.0.0             5353   16296      msedge
```

## 各平台实现

| 平台 | 查端口→PID | PID→进程名 | 列全部端口 |
|------|-----------|-----------|-----------|
| Windows | `netstat -ano` | `tasklist` | `netstat -ano`（含全部 TCP/UDP 状态） |
| macOS | `lsof -iTCP:port -t` / `-iUDP:port -t` | `ps -p <pid> -o comm=` | `lsof -iTCP -sTCP:LISTEN` + `lsof -iUDP` |
| Linux | `ss -tulnp`（按端口过滤） | `/proc/<pid>/comm`（回退 `ps`） | `ss -tulnp`（监听 TCP + 绑定 UDP） |

### 行为差异说明
- **Windows**：`netstat -ano` 会列出所有状态的套接字（含已建立连接），因此「列出全部端口」可能包含非监听状态的条目。
- **macOS / Linux**：只列出**监听中的 TCP** 和**已绑定的 UDP**（即服务侧视图），更接近「本机开放了哪些服务」的直觉，也避免把大量临时外连端口淹没列表。

## 输出字段说明

| 字段 | 含义 |
|------|------|
| Proto | 协议，TCP 或 UDP |
| LocalAddress | 绑定的本地地址（`*` / `0.0.0.0` / `::` 表示全部接口，`127.0.0.1` 为回环） |
| Port | 端口号 |
| PID | 进程 ID |
| Process | 进程映像名（如 `python.exe`、`node`、`sshd`） |

## 注意事项
- 查系统进程（PID 4 / `System`、部分 `svchost` 等）需要足够的读取权限；普通用户通常可读到 PID 和名称，但部分信息可能受限。
- 同端口多绑定（IPv4 + IPv6 双栈）会分别列出，属正常现象。
- Linux 需要 `iproute2` 提供的 `ss` 命令（现代发行版默认已装）。
- 其他未支持的操作系统运行时会打印 `unsupported OS` 提示。
