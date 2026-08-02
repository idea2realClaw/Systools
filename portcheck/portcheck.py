#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""portcheck.py - Find the process (PID + name) using a given local port on Windows.

Usage:
    python portcheck.py <port>
    python portcheck.py -p <port>

Examples:
    python portcheck.py 2026
    python portcheck.py 443

Dependency-free: uses `netstat -ano` for port->PID and `tasklist` for PID->name.
Works on Windows without installing any third-party package.
"""
import subprocess
import sys


def find_pids_for_port(port):
    """Return a set of PIDs that have `port` bound as a local port (TCP or UDP)."""
    pids = set()
    try:
        out = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
        ).stdout
    except Exception as e:  # pragma: no cover
        print("[ERROR] failed to run netstat: {0}".format(e), file=sys.stderr)
        return pids

    target = ":{0}".format(port)
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        proto = parts[0].upper()
        local = parts[1]
        # TCP/UDP local address ends with ":port" (e.g. 0.0.0.0:2026 or [::]:2026)
        if proto in ("TCP", "UDP") and local.endswith(target):
            pid_str = parts[-1]
            if pid_str.isdigit():
                pids.add(int(pid_str))
    return pids


def pid_to_name(pid):
    """Resolve a PID to its process image name via tasklist (no external deps)."""
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "PID eq {0}".format(pid)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
        ).stdout
        for line in out.splitlines():
            cols = line.split()
            # Skip header / separator lines; data rows look like:
            #   python.exe   6628  Console   1   12,345 K
            if len(cols) >= 2 and cols[1].isdigit() and int(cols[1]) == pid:
                return cols[0]
    except Exception:  # pragma: no cover
        pass
    return "unknown"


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
