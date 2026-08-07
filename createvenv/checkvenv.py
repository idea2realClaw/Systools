#!/usr/bin/env python3
"""checkvenv.py - inspect the machine and every Python environment on it.

What it does
------------
1. Detects the OS and the CPU architecture family:
     - 'arm'  (arm64 / aarch64 / arm)
     - 'x86'  (amd64 / x86_64 / i386 / i686)
   plus the bitness (32 / 64) and a human label.
2. Reads the real host CPU model name and rated max clock speed:
     - Windows -> WMI Win32_Processor
     - macOS   -> sysctl (machdep.cpu.brand_string + cpufrequency_max)
     - Linux   -> /proc/cpuinfo (fallback)
2. Searches the whole system for Python interpreters and reports, for each
   one, its version and architecture.
3. Recommends the best base interpreter to build a virtualenv from: the
   highest-version interpreter whose architecture matches the machine's
   native family (so an arm64 box prefers an arm64 Python, an x86_64 box
   prefers an amd64 Python).

Pure stdlib, no third-party packages, cross-platform (Windows / macOS / Linux).

Usage
-----
    python checkvenv.py            # human-readable report
    python checkvenv.py --json     # machine-readable JSON
"""

import json
import os
import platform
import re
import subprocess
import sys


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _run(cmd, timeout=8):
    """Run a command, return stdout on success else empty string."""
    try:
        p = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            text=True,
            shell=False,
        )
        if p.returncode == 0:
            return p.stdout
    except Exception:
        pass
    return ""


def _can_import(path, mod):
    """Return True if <path> can `import <mod>` (module is available)."""
    try:
        p = subprocess.run(
            [path, "-c", "import {0}".format(mod)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=8,
        )
        return p.returncode == 0
    except Exception:
        return False


def _version_key(v):
    """Turn '3.13.12' into (3, 13, 12) for sorting."""
    parts = []
    for x in re.findall(r"\d+", v or ""):
        parts.append(int(x))
    return tuple(parts)


# Windows PROCESSOR_ARCHITECTURE values from GetNativeSystemInfo.
# 0=x86, 5=ARM (32), 9=AMD64 (x86-64), 12=ARM64.
_NATIVE_ARCH_MAP = {0: ("x86", 32), 5: ("arm", 32), 9: ("x86", 64), 12: ("arm", 64)}


def _windows_native_arch():
    """Return native (machine) arch family/bits, correct even when the
    running Python is an emulated x86/x64 process on ARM64 Windows.

    On ARM64 Windows, an x86_64 (AMD64) emulated process makes
    platform.machine(), PROCESSOR_ARCHITECTURE and even GetNativeSystemInfo
    all report AMD64 -- they describe the *emulated* layer, not the silicon.
    The real CPU is only revealed by:
      1. IsWow64Process2 -> nativeMachine (IMAGE_FILE_MACHINE_*; 0xAA64=ARM64).
      2. PROCESSOR_IDENTIFIER (e.g. 'ARMv8 ... Qualcomm Technologies Inc').
      3. PROCESSOR_ARCHITEW6432 ('ARM64' on emulated x86/x64 processes).
      4. GetNativeSystemInfo (fallback; can mis-report AMD64 under x64 emulation).
    Returns (family, bits) or None on total failure.
    """
    try:
        import ctypes
        k = ctypes.windll.kernel32

        # 1) IsWow64Process2 -> nativeMachine (authoritative silicon).
        try:
            fn = k.IsWow64Process2
            fn.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_ushort),
                ctypes.POINTER(ctypes.c_ushort),
            ]
            fn.restype = ctypes.c_bool
            pm = ctypes.c_ushort(0)
            nm = ctypes.c_ushort(0)
            if fn(k.GetCurrentProcess(), ctypes.byref(pm), ctypes.byref(nm)):
                # IMAGE_FILE_MACHINE_* constants.
                if nm.value == 0xAA64:
                    return ("arm", 64)
                if nm.value == 0x8664:
                    return ("x86", 64)
                if nm.value == 0x1C0:
                    return ("arm", 32)
                if nm.value == 0x14C:
                    return ("x86", 32)
        except Exception:
            pass

        # 2) PROCESSOR_IDENTIFIER (most OEMs embed 'ARM' here on WoA).
        ident = os.environ.get("PROCESSOR_IDENTIFIER", "").upper()
        if "ARM" in ident:
            return ("arm", 64)

        # 3) PROCESSOR_ARCHITEW6432.
        w6432 = os.environ.get("PROCESSOR_ARCHITEW6432", "").upper()
        if w6432 == "ARM64":
            return ("arm", 64)
        if w6432 in ("AMD64", "X86_64"):
            return ("x86", 64)
        if w6432 == "ARM":
            return ("arm", 32)

        # 4) GetNativeSystemInfo (fallback; may mis-report under x64 emulation).
        class SYSTEM_INFO(ctypes.Structure):
            _fields_ = [
                ("wProcessorArchitecture", ctypes.c_ushort),
                ("wReserved", ctypes.c_ushort),
                ("dwPageSize", ctypes.c_ulong),
                ("lpMinimumApplicationAddress", ctypes.c_void_p),
                ("lpMaximumApplicationAddress", ctypes.c_void_p),
                ("dwActiveProcessorMask", ctypes.c_void_p),
                ("dwNumberOfProcessors", ctypes.c_ulong),
                ("dwProcessorType", ctypes.c_ulong),
                ("dwAllocationGranularity", ctypes.c_ulong),
                ("wProcessorLevel", ctypes.c_ushort),
                ("wProcessorRevision", ctypes.c_ushort),
            ]

        si = SYSTEM_INFO()
        k.GetNativeSystemInfo(ctypes.byref(si))
        return _NATIVE_ARCH_MAP.get(si.wProcessorArchitecture)
    except Exception:
        return None


def _pe_arch(path):
    """Read the PE machine field of a Windows executable.

    Returns 'arm' / 'x86' / None. 0x8664=AMD64 -> x86, 0xAA64=ARM64 -> arm,
    0x14c=x86(32) -> x86, 0x1c0=ARM(32) -> arm. This is the binary's true
    target architecture, which beats platform.machine() (which can be wrong
    under emulation).
    """
    try:
        with open(path, "rb") as f:
            d = f.read(min(os.path.getsize(path), 4096))
        if d[:2] != b"MZ":
            return None
        off = int.from_bytes(d[0x3C:0x40], "little")
        if d[off:off + 4] != b"PE\x00\x00":
            return None
        machine = int.from_bytes(d[off + 4:off + 6], "little")
        if machine in (0x8664, 0x14C):
            return "x86"
        if machine in (0xAA64, 0x1C0):
            return "arm"
    except Exception:
        return None
    return None


# --------------------------------------------------------------------------
# system / architecture detection
# --------------------------------------------------------------------------
def detect_system():
    """Return dict describing the OS and CPU architecture."""
    system = platform.system()  # 'Windows' / 'Darwin' / 'Linux' / ...
    machine = platform.machine().lower()

    # Prefer the real native arch (correct even under x86 emulation on ARM64).
    if system == "Windows":
        native = _windows_native_arch()
        if native is not None:
            family, bits = native
            label = "ARM64" if family == "arm" else "x86_64"
            return {
                "system": system,
                "machine_raw": "arm64" if family == "arm" else "amd64",
                "arch_family": family,
                "bits": bits,
                "label": label,
            }

    if machine in ("arm64", "aarch64"):
        family, bits = "arm", 64
    elif machine == "arm":
        family, bits = "arm", 32
    elif machine in ("amd64", "x86_64"):
        family, bits = "x86", 64
    elif machine in ("x86", "i386", "i686"):
        family, bits = "x86", 32
    else:
        family, bits = "unknown", 0

    if family == "arm":
        label = "ARM64" if bits == 64 else "ARM32"
    elif family == "x86":
        label = "x86_64" if bits == 64 else "x86_32"
    else:
        label = machine or "unknown"

    return {
        "system": system,
        "machine_raw": machine,
        "arch_family": family,
        "bits": bits,
        "label": label,
    }


# --------------------------------------------------------------------------
# cpu detection
# --------------------------------------------------------------------------
def detect_cpu():
    """Return dict {name, max_clock_mhz} describing the host CPU.

    Windows uses WMI Win32_Processor, which is the authoritative source for
    the real CPU model name and its rated max clock speed (MaxClockSpeed is
    expressed in MHz by Win32_Processor). macOS uses sysctl. Linux falls back
    to /proc/cpuinfo.

    Note: the `wmi` module is third-party on Windows. If it is not installed
    we degrade gracefully to PROCESSOR_IDENTIFIER instead of crashing.
    """
    system = platform.system()
    name = None
    max_mhz = None

    if system == "Windows":
        try:
            import wmi
            c = wmi.WMI()
            for cpu in c.Win32_Processor():
                name = cpu.Name
                try:
                    max_mhz = float(cpu.MaxClockSpeed)
                except (TypeError, ValueError):
                    max_mhz = None
                break  # first socket is enough for the report
        except Exception:
            # wmi not installed -> best-effort fallback (model only).
            name = os.environ.get("PROCESSOR_IDENTIFIER") or None
    elif system == "Darwin":
        name = _run(["sysctl", "-n", "machdep.cpu.brand_string"]).strip() or None
        for key in ("hw.cpufrequency_max", "hw.cpufrequency"):
            v = _run(["sysctl", "-n", key]).strip()
            if v and v.isdigit():
                max_mhz = float(v) / 1e6  # Hz -> MHz
                break
    else:
        # Linux / other: /proc/cpuinfo
        out = _run(["sh", "-c", "grep -m1 'model name' /proc/cpuinfo 2>/dev/null"])
        m = re.search(r"model name\s*:\s*(.+)", out)
        if m:
            name = m.group(1).strip()
        out = _run(["sh", "-c", "grep -m1 'cpu MHz' /proc/cpuinfo 2>/dev/null"])
        m = re.search(r"cpu MHz\s*:\s*([\d.]+)", out)
        if m:
            try:
                max_mhz = float(m.group(1))
            except ValueError:
                pass

    return {"name": name, "max_clock_mhz": max_mhz}


# --------------------------------------------------------------------------
# python discovery
# --------------------------------------------------------------------------
def _probe_python(path):
    """Return dict {path,version,arch,bits,prefix,scripts,site_packages,
    has_venv} for a python exe, or None.

    Besides version/arch/bits we also capture sys.prefix (the install root)
    and the site-packages directory, so the report can show each Python's
    detailed layout instead of just the exe path.
    """
    out = _run(
        [
            path, "-c",
            "import sys,platform,sysconfig,os;"
            "print(sys.version.split()[0]);"
            "print(platform.machine().lower());"
            "print('64' if sys.maxsize > 2**32 else '32');"
            "print(sys.executable);"
            "print(sys.prefix);"
            "print(sysconfig.get_paths().get('purelib',''))",
        ],
        timeout=10,
    )
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    if len(lines) < 3:
        return None
    version = lines[0]
    machine = lines[1]
    bits = int(lines[2]) if lines[2].isdigit() else 64
    exe = lines[3] if len(lines) > 3 else path
    prefix = lines[4] if len(lines) > 4 else ""
    purelib = lines[5] if len(lines) > 5 else ""
    # On Windows prefer the binary's true PE machine type: platform.machine()
    # can lie when the interpreter runs under emulation.
    if platform.system() == "Windows":
        pe = _pe_arch(path)
        if pe is not None:
            machine = "arm64" if pe == "arm" else "amd64"
    if machine in ("arm64", "aarch64"):
        arch = "arm"
    elif machine in ("amd64", "x86_64"):
        arch = "x86"
    elif machine == "arm":
        arch = "arm"
    else:
        arch = "x86"
    scripts = ""
    if prefix:
        scripts = os.path.join(prefix, "Scripts") if platform.system() == "Windows" \
            else os.path.join(prefix, "bin")
    return {
        "path": exe,
        "version": version,
        "arch": arch,
        "bits": bits,
        "prefix": prefix,
        "scripts": scripts,
        "site_packages": purelib,
        "has_venv": _can_import(path, "venv"),
    }


def _registry_pythons():
    """Windows: enumerate PythonCore install paths from the registry."""
    results = []
    try:
        import winreg
    except Exception:
        return results
    roots = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Python\PythonCore"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Python\PythonCore"),
    ]
    accesses = [
        winreg.KEY_READ,
        winreg.KEY_READ | winreg.KEY_WOW64_32KEY,
        winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
    ]
    for hive, base in roots:
        for access in accesses:
            try:
                key = winreg.OpenKey(hive, base, 0, access)
            except Exception:
                continue
            i = 0
            while True:
                try:
                    ver = winreg.EnumKey(key, i)
                except OSError:
                    break
                i += 1
                try:
                    ik = winreg.OpenKey(key, ver + r"\InstallPath")
                    install_path, _ = winreg.QueryValueEx(ik, None)
                    exe = os.path.join(install_path, "python.exe")
                    if os.path.isfile(exe):
                        results.append(exe)
                except Exception:
                    pass
    return results


def _candidate_paths():
    """Yield candidate python executables from every likely source."""
    system = platform.system()
    cands = []

    if system == "Windows":
        # 1) py launcher list with absolute paths
        out = _run(["py", "-0p"])
        for line in out.splitlines():
            m = re.search(r"->\s*([A-Za-z]:\\.+?\.exe)", line, re.IGNORECASE)
            if m:
                cands.append(m.group(1))

        # 2) PATH via where
        for cmd in ("python", "python3"):
            for p in _run(["where", cmd]).split():
                cands.append(p)

        # 3) registry
        cands.extend(_registry_pythons())

        # 4) known install roots
        roots = []
        local = os.environ.get("LOCALAPPDATA", "")
        if local:
            roots.append(os.path.join(local, "Programs", "Python"))
        for env in ("ProgramFiles", "ProgramFiles(x86)", "SystemDrive"):
            v = os.environ.get(env, "")
            if v:
                roots.append(v)
        for root in roots:
            if not os.path.isdir(root):
                continue
            for name in os.listdir(root):
                if name.lower().startswith("python"):
                    exe = os.path.join(root, name, "python.exe")
                    if os.path.isfile(exe):
                        cands.append(exe)

        # 5) PythonNN directories at the root of every available drive.
        # Enumerate volumes dynamically instead of hard-coding C:/D:/E:.
        for letter in range(ord("A"), ord("Z") + 1):
            drive = "{0}:\\".format(chr(letter))
            if not os.path.isdir(drive):
                continue
            try:
                names = os.listdir(drive)
            except OSError:
                continue
            for name in names:
                if re.match(r"(?i)python\d", name):
                    exe = os.path.join(drive, name, "python.exe")
                    if os.path.isfile(exe):
                        cands.append(exe)
    else:
        # 1) PATH via which
        for cmd in ("python3", "python"):
            for p in _run(["which", "-a", cmd]).split():
                cands.append(p)

        # 2) pyenv
        home = os.environ.get("HOME", "")
        pv = os.path.join(home, ".pyenv", "versions")
        if os.path.isdir(pv):
            for v in os.listdir(pv):
                exe = os.path.join(pv, v, "bin", "python3")
                if os.path.isfile(exe):
                    cands.append(exe)

        # 3) common fixed locations
        for p in (
            "/usr/bin/python3",
            "/usr/local/bin/python3",
            "/opt/homebrew/bin/python3",
            "/opt/python3/bin/python3",
        ):
            if os.path.isfile(p):
                cands.append(p)

    return cands


def find_pythons():
    """Return sorted list of discovered python interpreters."""
    found = []
    seen = set()
    for p in _candidate_paths():
        try:
            ap = os.path.abspath(p)
        except Exception:
            continue
        if ap.lower() in seen:
            continue
        seen.add(ap.lower())
        # On Windows keep only the canonical python.exe (drop python3.exe / .cmd
        # wrappers which resolve to the same interpreter).
        if platform.system() == "Windows" and os.path.basename(ap).lower() != "python.exe":
            continue
        info = _probe_python(ap)
        if info:
            found.append(info)
    found.sort(key=lambda x: _version_key(x["version"]), reverse=True)
    return found


# --------------------------------------------------------------------------
# recommendation
# --------------------------------------------------------------------------
def recommend(found, sys_info):
    """Pick the best base interpreter for building a venv.

    Preference order:
      1. can create a venv (has the `venv` module),
      2. native architecture (matches the machine),
      3. highest version.
    """
    family = sys_info["arch_family"]
    native = [f for f in found if f["arch"] == family]
    pool = native if native else found
    if not pool:
        return None
    pool.sort(
        key=lambda f: (
            1 if f.get("has_venv") else 0,
            _version_key(f["version"]),
        ),
        reverse=True,
    )
    return pool[0]


# --------------------------------------------------------------------------
# reporting
# --------------------------------------------------------------------------
def build_report():
    sys_info = detect_system()
    cpu_info = detect_cpu()
    found = find_pythons()
    rec = recommend(found, sys_info)
    return {
        "system": sys_info,
        "cpu": cpu_info,
        "pythons": found,
        "recommended": rec,
    }


def _print_report(report):
    si = report["system"]
    cpu = report.get("cpu", {})
    print("=" * 70)
    print("System")
    print("=" * 70)
    print("  OS            : {0}".format(si["system"]))
    print("  Raw machine   : {0}".format(si["machine_raw"]))
    print("  Arch family   : {0}".format(si["arch_family"]))
    print("  Bits          : {0}".format(si["bits"]))
    print("  Label         : {0}".format(si["label"]))
    name = cpu.get("name")
    mhz = cpu.get("max_clock_mhz")
    if name or mhz is not None:
        print("  CPU           : {0}".format(name or "(unknown)"))
        if mhz is not None:
            if mhz >= 1000:
                print("  Max clock     : {0:.2f} GHz".format(mhz / 1000))
            else:
                print("  Max clock     : {0:.0f} MHz".format(mhz))

    print("")
    print("=" * 70)
    print("Python environments found ({0})".format(len(report["pythons"])))
    print("=" * 70)
    if not report["pythons"]:
        print("  (none)")
    else:
        for f in report["pythons"]:
            arch = "arm{0}".format(f["bits"]) if f["arch"] == "arm" else "x86_{0}".format(f["bits"])
            tag = " [venv]" if f.get("has_venv") else " [no-venv]"
            print("  {0}  {1}{2}".format(f["version"], arch, tag))
            print("    exe       : {0}".format(f["path"]))
            if f.get("prefix"):
                print("    install   : {0}".format(f["prefix"]))
            if f.get("scripts"):
                print("    scripts   : {0}".format(f["scripts"]))
            if f.get("site_packages"):
                print("    site-pkg  : {0}".format(f["site_packages"]))

    print("")
    print("=" * 70)
    print("Recommendation")
    print("=" * 70)
    rec = report["recommended"]
    if rec is None:
        print("  No Python found on this machine.")
        print("  createvenv will download a {0} Python for you.".format(si["label"]))
    else:
        print("  Use this interpreter to build .venv:")
        print("    {0}  ({1})".format(rec["path"], rec["version"]))
        if rec["arch"] != si["arch_family"]:
            print("  WARNING: recommended Python arch '{0}' differs from machine"
                  " arch '{1}'.".format(rec["arch"], si["arch_family"]))


def main():
    json_out = "--json" in sys.argv[1:] or "-j" in sys.argv[1:]
    report = build_report()
    if json_out:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_report(report)


if __name__ == "__main__":
    main()
