#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""portrelease.py - List processes (PID + owner user) bound to a port, then
optionally kill them.

Behavior
--------
1. Reports every process (PID, image name, owner user) that currently holds
   the given local port (TCP or UDP).
2. For each process it also prints details: startup time, the full command
   line, the executable path, the parent PID, and -- when the process is a
   Python interpreter -- which script or module it is running.
3. If ALL of those processes belong to the SAME user, it asks for confirmation
   before killing them.  If the processes belong to DIFFERENT users (or the
   owner cannot be determined), it will NOT kill anything automatically and
   tells you to handle it manually -- this avoids taking down other users'
   processes by accident.

Usage
-----
    python portrelease.py <port>
    python portrelease.py -p <port>
    python portrelease.py <port> -y     # auto-confirm kill, no prompt
    python portrelease.py <port> -n     # dry-run: list only, never kill

Notes
-----
* Killing processes may require administrator / root privileges.
* No third-party packages are required.

The "same user" gate is the safety interlock requested: a port held by a
single (consistent) owner is assumed safe to offer killing; a port shared
across several owners is not auto-killed.
"""
import csv
import io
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
# port -> PIDs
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


def find_pids_for_port_linux(port):
    """Return a set of PIDs using `port` (TCP or UDP) via `ss`."""
    pids = set()
    target = str(port)
    out = _run(["ss", "-tulnp"])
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
        m = re.search(r"pid=(\d+)", line)
        if not m:
            continue
        pid = int(m.group(1))
        _ip, port = parse_local_address(local)
        if port == target:
            pids.add(pid)
    return pids


def find_pids_for_port(port):
    if IS_WINDOWS:
        return find_pids_for_port_windows(port)
    if IS_MACOS:
        return find_pids_for_port_mac(port)
    if IS_LINUX:
        return find_pids_for_port_linux(port)
    return set()


# --------------------------------------------------------------------------
# PID -> (name, user)
# --------------------------------------------------------------------------
def pid_to_name_user_windows(pids):
    """Return dict pid -> (name, user) on Windows.

    Uses `tasklist /V` (CSV) which reliably reports the owner as
    DOMAIN\\user.  One call lists all processes; we then filter by our PIDs.
    (WMI/GetOwner was avoided: it returns empty owner strings in many
    restricted/sandboxed contexts.)
    """
    result = {}
    if not pids:
        return result

    out = _run(["tasklist", "/V", "/FO", "CSV", "/NH"])
    rows = {}
    for parts in csv.reader(io.StringIO(out)):
        # CSV order with /V:
        # ImageName, PID, SessionName, Session#, MemUsage, Status,
        # UserName, CPU, WindowTitle
        if len(parts) < 7:
            continue
        if not parts[1].isdigit():
            continue
        rows[int(parts[1])] = (parts[0], parts[6])

    for pid in pids:
        result[pid] = rows.get(pid, ("unknown", "unknown"))
    return result


def pid_to_name_user_mac(pids):
    """Return dict pid -> (name, user) on macOS via ps."""
    result = {}
    for pid in sorted(pids):
        name = _run(["ps", "-p", str(pid), "-o", "comm="]).strip()
        user = _run(["ps", "-p", str(pid), "-o", "user="]).strip()
        result[pid] = (name or "unknown", user or "unknown")
    return result


def pid_to_name_user_linux(pids):
    """Return dict pid -> (name, user) on Linux via /proc (+ps fallback)."""
    import pwd
    result = {}
    for pid in sorted(pids):
        name = ""
        user = ""
        try:
            with open("/proc/{0}/comm".format(pid),
                      "r", encoding="utf-8", errors="ignore") as fh:
                name = fh.read().strip()
        except OSError:
            name = _run(["ps", "-p", str(pid), "-o", "comm="]).strip()
        try:
            with open("/proc/{0}/status".format(pid),
                      "r", encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    if line.startswith("Uid:"):
                        uid = line.split()[1]
                        try:
                            user = pwd.getpwuid(int(uid)).pw_name
                        except Exception:
                            user = uid
                        break
        except OSError:
            user = _run(["ps", "-p", str(pid), "-o", "user="]).strip()
        result[pid] = (name or "unknown", user or "unknown")
    return result


def pid_to_name_user(pids):
    if IS_WINDOWS:
        return pid_to_name_user_windows(pids)
    if IS_MACOS:
        return pid_to_name_user_mac(pids)
    if IS_LINUX:
        return pid_to_name_user_linux(pids)
    return {pid: ("unknown", "unknown") for pid in pids}


# --------------------------------------------------------------------------
# PID -> detailed info (startup time, command line, exe, parent, python app)
# --------------------------------------------------------------------------
def pid_details_windows(pids):
    """Return dict pid -> detail dict on Windows via WMI (Get-CimInstance).

    Fields: created (startup time as 'YYYY-MM-DD HH:MM:SS'), cmdline,
    exe (ExecutablePath), parent (ParentProcessId), name.

    Owner (user) is NOT taken from WMI here -- GetOwner returns an empty
    string in many restricted/sandboxed contexts -- it is resolved by
    pid_to_name_user_windows() instead.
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
            "created": obj.get("CreationDate") or "(n/a)",
            "cmdline": obj.get("CommandLine") or "(n/a)",
            "exe": obj.get("ExecutablePath") or "",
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
            "created": created or "(n/a)",
            "cmdline": cmd or "(n/a)",
            "exe": exe,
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


# Matches python.exe / python3.exe / python3.12.exe / pythonw.exe / python /
# python3 (case-insensitive).  Deliberately does NOT match "python_tool.py" or
# "mypython.exe" -- those are scripts, not the interpreter.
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


# --------------------------------------------------------------------------
# kill
# --------------------------------------------------------------------------
def kill_pid(pid, force=True, tree=True):
    """Kill one PID. Returns (success: bool, message: str)."""
    if IS_WINDOWS:
        cmd = ["taskkill", "/PID", str(pid)]
        if force:
            cmd.append("/F")
        if tree:
            cmd.append("/T")
    elif IS_MACOS or IS_LINUX:
        cmd = ["kill"]
        if force:
            cmd.append("-9")
        cmd.append(str(pid))
    else:
        return False, "unsupported OS"

    proc = subprocess.run(
        cmd, capture_output=True, text=True,
        encoding="utf-8", errors="ignore",
    )
    if proc.returncode == 0:
        return True, proc.stdout.strip()
    return False, (proc.stderr.strip() or proc.stdout.strip())


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main():
    args = sys.argv[1:]
    auto_yes = False
    dry_run = False
    port = None
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("-y", "--yes"):
            auto_yes = True
        elif a in ("-n", "--dry-run", "--no-kill"):
            dry_run = True
        elif a in ("-p", "--port"):
            if i + 1 < len(args) and args[i + 1].isdigit():
                port = int(args[i + 1])
                i += 1
        elif a.isdigit():
            port = int(a)
        i += 1

    if port is None:
        print("Usage: python portrelease.py <port>")
        print("       python portrelease.py -p <port>")
        print("       python portrelease.py <port> -y     # auto-confirm kill")
        print("       python portrelease.py <port> -n     # dry-run (list only)")
        sys.exit(2)

    if not (1 <= port <= 65535):
        print("[ERROR] port must be between 1 and 65535", file=sys.stderr)
        sys.exit(2)

    pids = find_pids_for_port(port)
    if not pids:
        print("No process is using port {0}.".format(port))
        sys.exit(0)

    info = pid_to_name_user(pids)
    details = pid_details(pids)

    print("")
    print("Processes using port {0}:".format(port))
    print("{0:<8} {1:<28} {2}".format("PID", "Process", "User"))
    print("-" * 64)
    for pid in sorted(info):
        name, user = info[pid]
        print("{0:<8} {1:<28} {2}".format(pid, name[:28], user))
    print("")

    shown = [p for p in sorted(info) if details.get(p)]
    if shown:
        print("Process details:")
        for pid in shown:
            name, user = info[pid]
            det = details[pid]
            print("")
            print("  [PID {0}] {1}  (user: {2})".format(pid, name, user))
            print("    Started : {0}".format(det.get("created", "(n/a)")))
            if det.get("exe"):
                print("    Exe     : {0}".format(det["exe"]))
            print("    CmdLine : {0}".format(det.get("cmdline", "(n/a)")))
            app = python_app_of(det.get("cmdline", ""))
            if app:
                print("    Python  : {0}".format(app))
            par = det.get("parent")
            if par:
                pname = (details.get(par) or {}).get("name") or ""
                print("    Parent  : PID {0}{1}".format(
                    par, " (" + pname + ")" if pname else ""))
    print("")

    if dry_run:
        print("[dry-run] No processes were killed.")
        sys.exit(0)

    # Safety interlock: only offer to kill when every process is owned by the
    # same, determinable user.
    has_unknown = any(u in ("unknown", "") for (_n, u) in info.values())
    valid_users = set(u for (_n, u) in info.values() if u and u != "unknown")
    same_user = (not has_unknown) and len(valid_users) == 1

    if not same_user:
        print("These processes belong to DIFFERENT users (or the owner could "
              "not be determined):")
        for u in sorted(valid_users):
            print("  - {0}".format(u))
        if has_unknown:
            print("  - (some owners unknown)")
        print("Refusing to kill automatically. Please terminate them manually "
              "(e.g. Task Manager / kill) to avoid affecting other users.")
        sys.exit(0)

    user = next(iter(valid_users))
    print("All {0} process(es) belong to the same user: {1}".format(
        len(pids), user))

    if auto_yes:
        do_kill = True
    else:
        try:
            ans = input("Kill all {0} process(es)? [y/N] ".format(len(pids)))
        except EOFError:
            ans = ""
        do_kill = ans.strip().lower() in ("y", "yes")

    if not do_kill:
        print("Aborted. No processes were killed.")
        sys.exit(0)

    print("Killing...")
    ok = 0
    for pid in sorted(pids):
        success, msg = kill_pid(pid)
        if success:
            ok += 1
            print("  [OK]   PID {0} killed.".format(pid))
        else:
            print("  [FAIL] PID {0}: {1}".format(pid, msg))
    print("Done. {0}/{1} process(es) killed.".format(ok, len(pids)))
    sys.exit(0 if ok == len(pids) else 1)


if __name__ == "__main__":
    main()
