#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""环境自检：依赖、ffmpeg、模型是否齐备。"""
import importlib
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ["numpy", "cv2", "scipy"]
OPTIONAL = ["matplotlib"]


def main():
    print(f"python: {sys.executable}  ({sys.version.split()[0]})", flush=True)
    ok = True
    for m in REQUIRED:
        try:
            mod = importlib.import_module(m)
            print(f"  OK   {m:<12} {getattr(mod, '__version__', '?')}", flush=True)
        except Exception as e:
            print(f"  MISS {m:<12} {e}", flush=True)
            ok = False
    for m in OPTIONAL:
        try:
            mod = importlib.import_module(m)
            print(f"  OK   {m:<12} {getattr(mod, '__version__', '?')} (绘图用)", flush=True)
        except Exception:
            print(f"  OPT  {m:<12} 未安装，轨迹对比图不可用", flush=True)
    for exe, env in (("ffmpeg", "FFMPEG"), ("ffprobe", "FFPROBE")):
        path = os.environ.get(env) or shutil.which(exe)
        print(f"  {'OK  ' if path else 'MISS'} {exe:<12} {path or '未找到'}", flush=True)
        if not path:
            ok = False
    model = ROOT / "models" / "face_yunet.onnx"
    print(f"  {'OK  ' if model.exists() else 'MISS'} model       {model}", flush=True)
    if not model.exists():
        ok = False
    if not ok:
        print("\n缺依赖时安装（用当前这个 python）：", flush=True)
        print(f"  {sys.executable} -m pip install numpy opencv-python scipy matplotlib", flush=True)
        sys.exit(1)
    print("\n环境就绪", flush=True)


if __name__ == "__main__":
    main()
