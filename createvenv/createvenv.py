#!/usr/bin/env python3
"""createvenv.py - create a .venv at a given path, arch-aware.

Usage
-----
    python createvenv.py <pathname>
    python createvenv.py <pathname> -y          # auto-confirm downloads
    python createvenv.py <pathname> -n          # dry-run, never download/create
    python createvenv.py <pathname> -f          # overwrite existing .venv
    python createvenv.py <pathname> --use-python <exe>   # force a base interp
    python createvenv.py <pathname> --python-version 3.13.5

Behavior
--------
1. Calls checkvenv.detect_system() and checkvenv.detect_cpu() to learn the OS,
   the native CPU architecture, and the real CPU model / max clock.
2. Picks the base interpreter, preferring the machine's native architecture:
     - On ARM machines we specifically want an arm64 Python for the venv, so a
       native arm64 interpreter (with the `venv` module) is required; if none
       exists we download the arm64 official installer.
     - On x86 machines we want an amd64 Python with `venv`; if none exists we
       download the amd64 official installer.
   The chosen interpreter is used directly:
       <python> -m venv <pathname>/.venv
3. If no native-architecture Python (with venv) is available, the
   matching-architecture official installer is downloaded (arm64 on ARM,
   amd64 on x86), installed into a temporary location, and used to build the
   venv. We never fall back to a cross-architecture interpreter for the venv
   when the native one can be obtained.

The download/install step is a real system change. By default it asks for
confirmation; pass -y to skip the prompt, or -n to only print the plan.

Pure stdlib, no third-party packages, cross-platform.
"""

import json
import os
import subprocess
import sys
import tempfile
import urllib.request

# Make sure the sibling checkvenv.py is importable regardless of CWD.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import checkvenv  # noqa: E402


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _confirm(prompt):
    try:
        ans = input(prompt).strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return ans in ("y", "yes")


def _print_plan(sys_info, cpu_info, rec, venv_dir, action):
    print("=" * 70)
    print("createvenv plan")
    print("=" * 70)
    print("  Machine arch  : {0}".format(sys_info["label"]))
    name = (cpu_info or {}).get("name")
    mhz = (cpu_info or {}).get("max_clock_mhz")
    if name:
        print("  CPU           : {0}".format(name))
        if mhz is not None:
            if mhz >= 1000:
                print("  Max clock     : {0:.2f} GHz".format(mhz / 1000))
            else:
                print("  Max clock     : {0:.0f} MHz".format(mhz))
    print("  Target venv   : {0}".format(venv_dir))
    if rec is not None:
        print("  Base Python   : {0} ({1}, {2})".format(
            rec["path"], rec["version"], rec["arch"]))
        print("  Action        : create venv with existing interpreter")
    else:
        arch = "arm64" if sys_info["arch_family"] == "arm" else "amd64"
        print("  Base Python   : (not found)")
        print("  Action        : download {0} Python, install, then create venv".format(arch))
    print("  Dry-run       : {0}".format("YES" if action == "dry" else "no"))


# --------------------------------------------------------------------------
# download / install (Windows-focused; best-effort elsewhere)
# --------------------------------------------------------------------------
def _get_windows_installer_url(arch, version=None):
    """Return (url, version) for the official Windows installer."""
    if version:
        base = "https://www.python.org/ftp/python/{0}/".format(version)
        return base + "python-{0}-{1}.exe".format(version, arch), version

    try:
        req = urllib.request.Request(
            "https://www.python.org/api/v2/downloads/release/?is_latest=true",
            headers={"User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode())
        items = data if isinstance(data, list) else [data]
        for item in items:
            for f in item.get("files", []):
                if (f.get("os") == "windows"
                        and f.get("arch") == arch
                        and str(f.get("name", "")).endswith(".exe")):
                    return f["url"], item.get("version")
    except Exception:
        pass

    # Fallback: a known recent release.
    ver = "3.13.5"
    return ("https://www.python.org/ftp/python/{0}/python-{0}-{1}.exe".format(ver, arch), ver)


def _download_and_install(sys_info, version=None):
    """Download + silently install a matching Python, return its exe path.

    Currently implemented for Windows (amd64 / arm64). On other platforms this
    prints guidance and raises, because those usually have a system Python or
    pyenv already.
    """
    if sys_info["system"] != "Windows":
        raise RuntimeError(
            "Automatic Python download is only implemented for Windows. "
            "Please install Python for your platform, then re-run with "
            "--use-python <path-to-python>.")

    arch = "arm64" if sys_info["arch_family"] == "arm" else "amd64"
    url, ver = _get_windows_installer_url(arch, version)
    print("  Downloading {0} Python {1} ...".format(arch, ver))
    print("    {0}".format(url))

    tmp = tempfile.mkdtemp(prefix="createvenv_")
    exe = os.path.join(tmp, "python-installer.exe")
    urllib.request.urlretrieve(url, exe)

    target = os.path.join(tmp, "py")
    print("  Installing quietly to {0} ...".format(target))
    subprocess.run(
        [exe, "/quiet", "InstallAllUsers=0", "PrependPath=0",
         "Include_launcher=0", "TargetDir=" + target],
        check=True,
    )
    py_exe = os.path.join(target, "python.exe")
    if not os.path.isfile(py_exe):
        raise RuntimeError("Python install finished but exe not found: " + py_exe)
    return py_exe


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main():
    args = sys.argv[1:]
    pathname = None
    yes = False
    dry = False
    force = False
    use_python = None
    py_version = None

    i = 0
    while i < len(args):
        a = args[i]
        if a in ("-y", "--yes"):
            yes = True
        elif a in ("-n", "--dry-run"):
            dry = True
        elif a in ("-f", "--force"):
            force = True
        elif a in ("--use-python",):
            if i + 1 < len(args):
                use_python = args[i + 1]
                i += 1
        elif a in ("--python-version",):
            if i + 1 < len(args):
                py_version = args[i + 1]
                i += 1
        elif pathname is None and not a.startswith("-"):
            pathname = a
        i += 1

    if pathname is None:
        print("Usage: python createvenv.py <pathname> [-y] [-n] [-f] "
              "[--use-python EXE] [--python-version X.Y.Z]", file=sys.stderr)
        sys.exit(2)

    sys_info = checkvenv.detect_system()
    cpu_info = checkvenv.detect_cpu()
    found = checkvenv.find_pythons()
    rec = checkvenv.recommend(found, sys_info)

    venv_dir = os.path.join(pathname, ".venv")

    # Resolve base interpreter.
    # We want a *native-architecture* interpreter for the venv: on ARM the venv
    # must be built by an arm64 Python, on x86 by an amd64 Python. A
    # cross-architecture interpreter is never used to build the venv -- if no
    # native one with `venv` exists, we download the native installer instead.
    family = sys_info["arch_family"]

    base = None
    display = None  # what _print_plan shows; None => "download native installer"

    if use_python:
        base = use_python
        display = {"path": use_python, "version": "?", "arch": "?"}
        print("Using forced base interpreter: {0}".format(base))
    elif rec is not None and rec.get("has_venv") and rec["arch"] == family:
        base = rec["path"]
        display = rec
    else:
        # Look for a native-architecture interpreter that can create a venv;
        # pick the highest version among them.
        cands = [f for f in found
                 if f.get("has_venv") and f["arch"] == family]
        if cands:
            cands.sort(key=lambda f: checkvenv._version_key(f["version"]),
                       reverse=True)
            base = cands[0]["path"]
            display = cands[0]
            print("Using native ({0}) interpreter (has venv): {1}".format(
                family, base))
        else:
            base = None
            display = None

    _print_plan(sys_info, cpu_info, display, venv_dir, "dry" if dry else "run")

    if dry:
        print("\n[dry-run] nothing was created or downloaded.")
        sys.exit(0)

    if os.path.exists(venv_dir):
        if not force:
            print("\nERROR: {0} already exists. Use -f to overwrite.".format(venv_dir),
                  file=sys.stderr)
            sys.exit(1)
        import shutil
        shutil.rmtree(venv_dir)

    if base is None:
        # Need to obtain a Python first.
        if not yes:
            if not _confirm("Download and install a {0} Python? [y/N] ".format(
                    "arm64" if sys_info["arch_family"] == "arm" else "amd64")):
                print("Aborted.")
                sys.exit(1)
        try:
            base = _download_and_install(sys_info, py_version)
        except Exception as e:
            print("ERROR: failed to obtain Python: {0}".format(e), file=sys.stderr)
            sys.exit(1)

    os.makedirs(pathname, exist_ok=True)
    print("\nCreating venv: {0}".format(venv_dir))
    try:
        subprocess.run([base, "-m", "venv", venv_dir], check=True)
    except subprocess.CalledProcessError as e:
        print("ERROR: venv creation failed: {0}".format(e), file=sys.stderr)
        sys.exit(1)

    print("Done. Activate with:")
    if sys_info["system"] == "Windows":
        print("  {0}\\Scripts\\activate".format(venv_dir))
    else:
        print("  source {0}/bin/activate".format(venv_dir))


if __name__ == "__main__":
    main()
