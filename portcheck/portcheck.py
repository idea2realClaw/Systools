#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""portcheck.py - Find the process (PID + name) using a given local port.

Cross-platform:
    - Windows : uses `netstat -ano` for port->PID and `tasklist` for PID->name
    - macOS   : uses `lsof` for port->PID and `ps` for PID->name
    - Linux   : uses `ss` for port->PID and /proc/<pid>/comm for PID->name

Usage:
    python portcheck.py <port>
    python portcheck.py -p <port>
    python portcheck.py               # prints usage, then lists ALL in-use ports
    python portcheck.py --json        # lists ALL in-use ports as JSON
    python portcheck.py <port> --json # single port result as JSON

Add `--json` (or `-j`) to any invocation to get machine-readable output
(UTF-8, pretty-printed). For a single port, exit code is 0 when a process
is found and 1 when nothing uses the port (handy for scripting).

No third-party packages required.
"""
import json
import re
import subprocess
import sys

IS_WINDOWS = sys.platform.startswith("win")
IS_MACOS = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")


def _run(cmd):
    """Run a command, return stdout as text (errors ignored)."""
    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
        ).stdout
    except Exception as e:  # pragma: no cover
        print("[ERROR] failed to run {0}: {1}".format(cmd, e), file=sys.stderr)
        return ""


def parse_local_address(local):
    """Return (ip, port) from a local address string.

    Handles IPv4 ('0.0.0.0:2026' / '127.0.0.1:2026' / '*:2026') and
    IPv6 ('[::]:2026' / '[::1]:3737') forms. Returns (None, None) on failure.
    """
    if local.startswith("["):
        rb = local.rfind("]:")
        if rb == -1:
            return None, None
        ip = local[1:rb]
        port = local[rb + 2:]
    else:
        colon = local.rfind(":")
        if colon == -1:
            return None, None
        ip = local[:colon]
        port = local[colon + 1:]
    if ip in ("*", ""):
        ip = "*"
    return ip, port


# --------------------------------------------------------------------------
# Windows backends
# --------------------------------------------------------------------------
def find_pids_for_port_windows(port):
    """Return a set of PIDs that have `port` bound as a local port (TCP/UDP)."""
    pids = set()
    out = _run(["netstat", "-ano"])
    target = ":{0}".format(port)
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        proto = parts[0].upper()
        local = parts[1]
        if proto in ("TCP", "UDP") and local.endswith(target):
            pid_str = parts[-1]
            if pid_str.isdigit():
                pids.add(int(pid_str))
    return pids


def pid_to_name_windows(pid):
    """Resolve a PID to its process image name via tasklist."""
    out = _run(["tasklist", "/FI", "PID eq {0}".format(pid)])
    for line in out.splitlines():
        cols = line.split()
        if len(cols) >= 2 and cols[1].isdigit() and int(cols[1]) == pid:
            return cols[0]
    return "unknown"


def list_all_ports_windows():
    """Return every port currently in use (TCP + UDP) on Windows as rows."""
    out = _run(["netstat", "-ano"])
    rows = []
    seen = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        proto = parts[0].upper()
        if proto not in ("TCP", "UDP"):
            continue
        local = parts[1]
        pid_str = parts[-1]
        if not pid_str.isdigit():
            continue
        pid = int(pid_str)
        if pid <= 0:
            continue
        ip, port = parse_local_address(local)
        if port is None:
            continue
        key = (proto, ip, port, pid)
        if key in seen:
            continue
        seen.add(key)
        rows.append((proto, ip, port, pid))
    rows.sort(key=lambda r: (int(r[2]) if r[2].isdigit() else 0, r[0], r[1]))
    return rows


# --------------------------------------------------------------------------
# macOS backends
# --------------------------------------------------------------------------
def find_pids_for_port_mac(port):
    """Return a set of PIDs using `port` (TCP or UDP) via lsof."""
    pids = set()
    for proto in ("TCP", "UDP"):
        out = _run(["lsof", "-nP", "-i{0}:{1}".format(proto, port), "-t"])
        for line in out.splitlines():
            line = line.strip()
            if line.isdigit():
                pids.add(int(line))
    return pids


def _lsof_addr(parts):
    """Extract the address token from an lsof row.

    macOS lsof appends the TCP state in parentheses at the end of the NAME
    field (e.g. '127.0.0.1:2026 (LISTEN)'), so the address is the token
    BEFORE the '(...)' suffix. For UDP there is no suffix.
    """
    last = parts[-1]
    if last.startswith("(") and last.endswith(")"):
        return parts[-2]
    return last


def pid_to_name_mac(pid):
    """Resolve a PID to its command name via ps."""
    out = _run(["ps", "-p", str(pid), "-o", "comm="])
    name = out.strip()
    return name if name else "unknown"


def list_all_ports_mac():
    """Return every listening port (TCP) and bound port (UDP) on macOS as rows."""
    rows = []
    seen = set()
    for proto in ("TCP", "UDP"):
        if proto == "TCP":
            out = _run(["lsof", "-nP", "-iTCP", "-sTCP:LISTEN"])
        else:
            out = _run(["lsof", "-nP", "-iUDP"])
        for line in out.splitlines():
            parts = line.split()
            if len(parts) < 9:
                continue
            if parts[0] == "COMMAND":  # lsof header
                continue
            try:
                pid = int(parts[1])
            except ValueError:
                continue
            if pid <= 0:
                continue
            addr = _lsof_addr(parts)
            ip, port = parse_local_address(addr)
            if port is None:
                continue
            key = (proto, ip, port, pid)
            if key in seen:
                continue
            seen.add(key)
            rows.append((proto, ip, port, pid))
    rows.sort(key=lambda r: (int(r[2]) if r[2].isdigit() else 0, r[0], r[1]))
    return rows


# --------------------------------------------------------------------------
# Linux backends (ss + /proc)
# --------------------------------------------------------------------------
_SS_PID_RE = re.compile(r"pid=(\d+)")
_SS_NAME_RE = re.compile(r'"([^"]+)"\s*,\s*pid=')


def _iter_ss(out):
    """Yield (netid, ip, port, pid, name) tuples from `ss -tulnp` output."""
    for line in out.splitlines():
        if line.startswith("Netid") or line.startswith("State"):
            continue
        parts = line.split()
        if len(parts) < 5:
            continue
        netid = parts[0]
        if netid not in ("tcp", "udp"):
            continue
        local = parts[4]
        m_pid = _SS_PID_RE.search(line)
        if not m_pid:
            continue
        pid = int(m_pid.group(1))
        m_name = _SS_NAME_RE.search(line)
        name = m_name.group(1) if m_name else None
        ip, port = parse_local_address(local)
        if port is None:
            continue
        yield netid, ip, port, pid, name


def find_pids_for_port_linux(port):
    """Return a set of PIDs using `port` (TCP or UDP) via `ss`."""
    pids = set()
    target = str(port)
    for _netid, _ip, p, _pid, _name in _iter_ss(_run(["ss", "-tulnp"])):
        if p == target:
            pids.add(_pid)
    return pids


def pid_to_name_linux(pid):
    """Resolve a PID to its command name via /proc/<pid>/comm, fallback to ps."""
    try:
        with open("/proc/{0}/comm".format(pid), "r", encoding="utf-8", errors="ignore") as fh:
            name = fh.read().strip()
            if name:
                return name
    except OSError:
        pass
    out = _run(["ps", "-p", str(pid), "-o", "comm="])
    name = out.strip()
    return name if name else "unknown"


def list_all_ports_linux():
    """Return every listening port (TCP) and bound port (UDP) on Linux as rows."""
    rows = []
    seen = set()
    for netid, ip, p, pid, _name in _iter_ss(_run(["ss", "-tulnp"])):
        proto = netid.upper()
        key = (proto, ip, p, pid)
        if key in seen:
            continue
        seen.add(key)
        rows.append((proto, ip, p, pid))
    rows.sort(key=lambda r: (int(r[2]) if r[2].isdigit() else 0, r[0], r[1]))
    return rows


# --------------------------------------------------------------------------
# Shared helpers / dispatch
# --------------------------------------------------------------------------
def _print_rows(rows):
    """Render the (proto, ip, port, pid) rows with resolved process names."""
    print("")
    print("{0:<6} {1:<22} {2:<8} {3:<10} {4}".format(
        "Proto", "LocalAddress", "Port", "PID", "Process"))
    print("-" * 64)
    name_cache = {}
    for proto, ip, port, pid in rows:
        name = name_cache.get(pid)
        if name is None:
            name = pid_to_name(pid)
            name_cache[pid] = name
        print("{0:<6} {1:<22} {2:<8} {3:<10} {4}".format(proto, ip, port, pid, name))


def _rows_to_entries(rows):
    """Convert (proto, ip, port, pid) rows into resolved JSON-friendly dicts."""
    name_cache = {}
    entries = []
    for proto, ip, port, pid in rows:
        name = name_cache.get(pid)
        if name is None:
            name = pid_to_name(pid)
            name_cache[pid] = name
        entries.append({
            "proto": proto,
            "address": ip,
            "port": int(port) if port.isdigit() else port,
            "pid": pid,
            "process": name,
        })
    return entries


def find_pids_for_port(port):
    if IS_WINDOWS:
        return find_pids_for_port_windows(port)
    if IS_MACOS:
        return find_pids_for_port_mac(port)
    if IS_LINUX:
        return find_pids_for_port_linux(port)
    return set()


def pid_to_name(pid):
    if IS_WINDOWS:
        return pid_to_name_windows(pid)
    if IS_MACOS:
        return pid_to_name_mac(pid)
    if IS_LINUX:
        return pid_to_name_linux(pid)
    return "unknown"


def query_port(port):
    """Return a JSON-friendly dict for a single port lookup."""
    pids = find_pids_for_port(port)
    return {
        "port": port,
        "found": bool(pids),
        "processes": [
            {"pid": p, "name": pid_to_name(p)} for p in sorted(pids)
        ],
    }


def collect_all_ports():
    """Return (rows, os_name) for all in-use ports on the current platform."""
    if IS_WINDOWS:
        return list_all_ports_windows(), "windows"
    if IS_MACOS:
        return list_all_ports_mac(), "macos"
    if IS_LINUX:
        return list_all_ports_linux(), "linux"
    return [], "unsupported"


def list_all_ports(json_out=False):
    rows, os_name = collect_all_ports()
    if os_name == "unsupported":
        msg = "[ERROR] unsupported OS: {0} (only Windows, macOS and Linux are supported)".format(sys.platform)
        if json_out:
            print(json.dumps({"error": msg}, ensure_ascii=False))
        else:
            print(msg)
        return
    if json_out:
        print(json.dumps(_rows_to_entries(rows), ensure_ascii=False, indent=2))
    else:
        if not rows:
            print("No active ports found.")
            return
        _print_rows(rows)


def main():
    args = sys.argv[1:]
    json_out = False
    port = None
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("--json", "-j"):
            json_out = True
        elif a in ("-p", "--port"):
            if i + 1 < len(args) and args[i + 1].isdigit():
                port = int(args[i + 1])
                i += 1
        elif a.isdigit():
            port = int(a)
        i += 1

    if port is None:
        if json_out:
            list_all_ports(json_out=True)
            sys.exit(0)
        print("Usage: python portcheck.py <port>")
        print("       python portcheck.py -p <port>")
        print("       python portcheck.py --json          # all ports as JSON")
        print("       python portcheck.py <port> --json   # single port as JSON")
        list_all_ports()
        sys.exit(2)

    if not (1 <= port <= 65535):
        print("[ERROR] port must be between 1 and 65535", file=sys.stderr)
        sys.exit(2)

    result = query_port(port)
    if json_out:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(0 if result["found"] else 1)
    if not result["found"]:
        print("No process is using port {0}.".format(port))
        sys.exit(0)
    print("Port {0} is used by:".format(port))
    for proc in result["processes"]:
        print("  PID {0:<8} {1}".format(proc["pid"], proc["name"]))


if __name__ == "__main__":
    main()
