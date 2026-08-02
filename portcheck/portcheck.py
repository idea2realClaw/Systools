#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""portcheck.py - Find the process (PID + name) using a given local port.

Cross-platform:
    - Windows : uses `netstat -ano` for port->PID and `tasklist` for PID->name
    - macOS   : uses `lsof` for port->PID and `ps` for PID->name

Usage:
    python portcheck.py <port>
    python portcheck.py -p <port>
    python portcheck.py          # prints usage, then lists ALL in-use ports

Examples:
    python portcheck.py 2026
    python portcheck.py 443
    python portcheck.py          # no arg -> usage + full port list

No third-party packages required.
"""
import subprocess
import sys

IS_WINDOWS = sys.platform.startswith("win")
IS_MACOS = sys.platform == "darwin"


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
    """Print every port currently in use (TCP + UDP) on Windows."""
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

    if not rows:
        print("No active ports found.")
        return
    rows.sort(key=lambda r: (int(r[2]) if r[2].isdigit() else 0, r[0], r[1]))
    _print_rows(rows, {})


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
    """Print every listening port (TCP) and bound port (UDP) on macOS."""
    rows = []
    seen = set()
    name_cache = {}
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
            if pid not in name_cache:
                name_cache[pid] = parts[0]
            rows.append((proto, ip, port, pid))

    if not rows:
        print("No active ports found.")
        return
    rows.sort(key=lambda r: (int(r[2]) if r[2].isdigit() else 0, r[0], r[1]))
    _print_rows(rows, name_cache)


# --------------------------------------------------------------------------
# Shared helpers / dispatch
# --------------------------------------------------------------------------
def _print_rows(rows, name_cache):
    """Render the (proto, ip, port, pid) rows with resolved process names."""
    print("")
    print("{0:<6} {1:<22} {2:<8} {3:<10} {4}".format(
        "Proto", "LocalAddress", "Port", "PID", "Process"))
    print("-" * 64)
    for proto, ip, port, pid in rows:
        name = name_cache.get(pid)
        if name is None:
            name = pid_to_name(pid)
            name_cache[pid] = name
        print("{0:<6} {1:<22} {2:<8} {3:<10} {4}".format(proto, ip, port, pid, name))


def find_pids_for_port(port):
    if IS_WINDOWS:
        return find_pids_for_port_windows(port)
    if IS_MACOS:
        return find_pids_for_port_mac(port)
    return set()


def pid_to_name(pid):
    if IS_WINDOWS:
        return pid_to_name_windows(pid)
    if IS_MACOS:
        return pid_to_name_mac(pid)
    return "unknown"


def list_all_ports():
    if IS_WINDOWS:
        list_all_ports_windows()
    elif IS_MACOS:
        list_all_ports_mac()
    else:
        print("[ERROR] unsupported OS: {0} (only Windows and macOS are supported)".format(sys.platform))


def main():
    args = sys.argv[1:]
    port = None
    if len(args) == 1 and args[0].isdigit():
        port = int(args[0])
    elif len(args) == 2 and args[0] in ("-p", "--port") and args[1].isdigit():
        port = int(args[1])

    if port is None:
        print("Usage: python portcheck.py <port>")
        print("       python portcheck.py -p <port>")
        list_all_ports()
        sys.exit(2)

    if not (1 <= port <= 65535):
        print("[ERROR] port must be between 1 and 65535", file=sys.stderr)
        sys.exit(2)

    pids = find_pids_for_port(port)
    if not pids:
        print("No process is using port {0}.".format(port))
        sys.exit(0)

    print("Port {0} is used by:".format(port))
    for pid in sorted(pids):
        print("  PID {0:<8} {1}".format(pid, pid_to_name(pid)))


if __name__ == "__main__":
    main()
