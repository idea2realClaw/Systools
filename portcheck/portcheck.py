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
    python portcheck.py <port> -d     # single port, with full process details
    python portcheck.py -d            # all ports, with full process details

By default a port lookup shows the PID and process name only.  Add `-d`
(`--details`) to also print, per process: startup time, the executable
path, the full command line, the parent PID, and -- when the process is a
Python interpreter -- which script or module it is running.

Add `--json` (or `-j`) to any invocation to get machine-readable output
(UTF-8, pretty-printed). For a single port, exit code is 0 when a process
is found and 1 when nothing uses the port (handy for scripting).

No third-party packages required.
"""
import json
import os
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
                pid = int(pid_str)
                # PID 0 means the socket is in TIME_WAIT (no owning process);
                # it must NOT count as "occupied by a real process".
                if pid > 0:
                    pids.add(pid)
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


def _rows_to_entries(rows, details=False):
    """Convert (proto, ip, port, pid) rows into resolved JSON-friendly dicts."""
    name_cache = {}
    det = pid_details({r[3] for r in rows}) if details else {}
    entries = []
    for proto, ip, port, pid in rows:
        name = name_cache.get(pid)
        if name is None:
            name = pid_to_name(pid)
            name_cache[pid] = name
        entry = {
            "proto": proto,
            "address": ip,
            "port": int(port) if port.isdigit() else port,
            "pid": pid,
            "process": name,
        }
        if details:
            d = det.get(pid, {})
            entry["started"] = d.get("created")
            entry["exe"] = d.get("exe")
            entry["cmdline"] = d.get("cmdline")
            entry["parent"] = d.get("parent")
            app = python_app_of(d.get("cmdline") or "")
            if app:
                entry["python_app"] = app
        entries.append(entry)
    return entries


def _print_process_details(procs):
    """Print the per-process detail block for a list of process dicts."""
    parent_pids = set()
    for p in procs:
        par = p.get("parent")
        if par:
            parent_pids.add(par)
    parent_details = pid_details(parent_pids) if parent_pids else {}
    print("")
    print("Process details:")
    for p in procs:
        pid = p["pid"]
        print("")
        print("  [PID {0}] {1}".format(pid, p.get("name", "unknown")))
        if p.get("started"):
            print("    Started : {0}".format(p["started"]))
        if p.get("exe"):
            print("    Exe     : {0}".format(p["exe"]))
        if p.get("cmdline"):
            print("    CmdLine : {0}".format(p["cmdline"]))
        if p.get("python_app"):
            print("    Python  : {0}".format(p["python_app"]))
        par = p.get("parent")
        if par:
            pname = (parent_details.get(par) or {}).get("name") or ""
            print("    Parent  : PID {0}{1}".format(
                par, " (" + pname + ")" if pname else ""))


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


# --------------------------------------------------------------------------
# Detailed process info (startup time, command line, exe, parent, python app)
# --------------------------------------------------------------------------
def pid_details_windows(pids):
    """Return dict pid -> detail dict on Windows via WMI (Get-CimInstance).

    Fields: created (startup time as 'YYYY-MM-DD HH:MM:SS'), cmdline,
    exe (ExecutablePath), parent (ParentProcessId), name.

    Note: this uses Get-CimInstance for CreationDate/CommandLine/ExecutablePath/
    ParentProcessId.  (GetOwner is avoided -- it returns an empty owner string
    in many restricted/sandboxed contexts, so the owner is not resolved here.)
    """
    result = {}
    if not pids:
        return result

    pid_list = ",".join(str(p) for p in sorted(pids))
    ps = (
        "$pids = @({0}); "
        "Get-CimInstance Win32_Process | "
        "Where-Object {{ $pids -contains $_.ProcessId }} | "
        "ForEach-Object {{ "
        "  $cim = $_.CreationDate; $cd = ''; "
        "  if ($cim -ne $null) {{ "
        "    if ($cim -is [System.DateTime]) {{ "
        "$cd = $cim.ToString('yyyy-MM-dd HH:mm:ss') }} "
        "    else {{ try {{ $cd = "
        "[System.Management.ManagementDateTimeConverter]::ToDateTime("
        "$cim.ToString()).ToString('yyyy-MM-dd HH:mm:ss') }} "
        "catch {{ $cd = $cim.ToString() }} }} "
        "  }} "
        "  $_ | Select-Object ProcessId, Name, "
        "@{{n='CreationDate';e={{$cd}}}} , CommandLine, ExecutablePath, "
        "ParentProcessId | ConvertTo-Json -Compress "
        "}}"
    ).format(pid_list)
    out = _run([
        "powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps,
    ])
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        pid = obj.get("ProcessId")
        if not isinstance(pid, int):
            continue
        ppid = obj.get("ParentProcessId")
        result[pid] = {
            "created": obj.get("CreationDate") or None,
            "cmdline": obj.get("CommandLine") or None,
            "exe": obj.get("ExecutablePath") or None,
            "parent": int(ppid) if isinstance(ppid, int) else None,
            "name": obj.get("Name") or "unknown",
        }
    return result


def pid_details_posix(pids):
    """Return dict pid -> detail dict on macOS / Linux via `ps` (+/proc)."""
    result = {}
    for pid in sorted(pids):
        created = _run(["ps", "-p", str(pid), "-o", "lstart="]).strip()
        cmd = _run(["ps", "-p", str(pid), "-o", "command="]).strip()
        ppid = _run(["ps", "-p", str(pid), "-o", "ppid="]).strip()
        exe = ""
        if IS_LINUX:
            try:
                exe = os.readlink("/proc/{0}/exe".format(pid))
            except OSError:
                exe = ""
        result[pid] = {
            "created": created or None,
            "cmdline": cmd or None,
            "exe": exe or None,
            "parent": int(ppid) if ppid.isdigit() else None,
            "name": (cmd.split()[0] if cmd else "unknown"),
        }
    return result


def pid_details(pids):
    """Dispatch to the platform-specific detailed-info collector."""
    if IS_WINDOWS:
        return pid_details_windows(pids)
    if IS_MACOS or IS_LINUX:
        return pid_details_posix(pids)
    return {}


_PY_INTERP_RE = re.compile(r"^pythonw?(\d+(\.\d+)?)?(\.exe)?$", re.IGNORECASE)


def python_app_of(cmdline):
    """If `cmdline` runs a Python interpreter, describe what it runs.

    Returns e.g. 'script: D:\\app\\server.py', 'module: http.server',
    'inline -c code', or 'interactive / REPL'.  Returns None if the command
    line does not look like a Python invocation.
    """
    if not cmdline:
        return None
    if "python" not in cmdline.lower():
        return None
    toks = cmdline.split()
    idx = None
    for i, t in enumerate(toks):
        base = os.path.basename(t)
        if _PY_INTERP_RE.match(base) or base.lower() in ("py", "py.exe"):
            idx = i
            break
    if idx is None:
        return None
    rest = toks[idx + 1:]
    if not rest:
        return "interactive / REPL"
    if rest[0] == "-m" and len(rest) > 1:
        return "module: " + rest[1]
    if rest[0] in ("-c", "--code"):
        return "inline -c code"
    for t in rest:
        if t.startswith("-"):
            continue
        return "script: " + t
    return "interactive / REPL"


def query_port(port, details=False):
    """Return a JSON-friendly dict for a single port lookup.

    When `details` is True, each process dict also carries 'started', 'exe',
    'cmdline', 'parent' and (for Python processes) 'python_app'.
    """
    pids = find_pids_for_port(port)
    det = pid_details(pids) if details else {}
    procs = []
    for p in sorted(pids):
        d = det.get(p, {})
        proc = {
            "pid": p,
            "name": pid_to_name(p),
        }
        if details:
            proc["started"] = d.get("created")
            proc["exe"] = d.get("exe")
            proc["cmdline"] = d.get("cmdline")
            proc["parent"] = d.get("parent")
            app = python_app_of(d.get("cmdline") or "")
            if app:
                proc["python_app"] = app
        procs.append(proc)
    return {
        "port": port,
        "found": bool(pids),
        "processes": procs,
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


def list_all_ports(json_out=False, details=False):
    rows, os_name = collect_all_ports()
    if os_name == "unsupported":
        msg = "[ERROR] unsupported OS: {0} (only Windows, macOS and Linux are supported)".format(sys.platform)
        if json_out:
            print(json.dumps({"error": msg}, ensure_ascii=False))
        else:
            print(msg)
        return
    if json_out:
        print(json.dumps(_rows_to_entries(rows, details), ensure_ascii=False, indent=2))
    else:
        if not rows:
            print("No active ports found.")
            return
        _print_rows(rows)
        if details:
            all_pids = sorted({r[3] for r in rows})
            det = pid_details(all_pids)
            procs = []
            for _proto, _ip, _port, pid in rows:
                d = det.get(pid, {})
                proc = {"pid": pid, "name": pid_to_name(pid)}
                proc["started"] = d.get("created")
                proc["exe"] = d.get("exe")
                proc["cmdline"] = d.get("cmdline")
                proc["parent"] = d.get("parent")
                app = python_app_of(d.get("cmdline") or "")
                if app:
                    proc["python_app"] = app
                procs.append(proc)
            _print_process_details(procs)


def main():
    args = sys.argv[1:]
    json_out = False
    details = False
    port = None
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("--json", "-j"):
            json_out = True
        elif a in ("-d", "--details"):
            details = True
        elif a in ("-p", "--port"):
            if i + 1 < len(args) and args[i + 1].isdigit():
                port = int(args[i + 1])
                i += 1
        elif a.isdigit():
            port = int(a)
        i += 1

    if port is None:
        if json_out:
            list_all_ports(json_out=True, details=details)
            sys.exit(0)
        print("Usage: python portcheck.py <port>")
        print("       python portcheck.py -p <port>")
        print("       python portcheck.py --json          # all ports as JSON")
        print("       python portcheck.py <port> --json   # single port as JSON")
        print("       python portcheck.py -d              # all ports, with details")
        print("       python portcheck.py <port> -d       # single port, with details")
        list_all_ports(details=details)
        sys.exit(2)

    if not (1 <= port <= 65535):
        print("[ERROR] port must be between 1 and 65535", file=sys.stderr)
        sys.exit(2)

    # A single-port lookup always includes the detailed breakdown (startup
    # time, command line, python app, parent) -- that is the point of this
    # tool's upgrade.  The -d flag is only needed for the all-ports listing.
    result = query_port(port, details=True)
    if json_out:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(0 if result["found"] else 1)
    if not result["found"]:
        print("No process is using port {0}.".format(port))
        sys.exit(0)
    print("Port {0} is used by:".format(port))
    for proc in result["processes"]:
        print("  PID {0:<8} {1}".format(proc["pid"], proc["name"]))
    _print_process_details(result["processes"])


if __name__ == "__main__":
    main()
