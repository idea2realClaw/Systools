#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NPU ASR — 高通 Snapdragon NPU 上的本地语音识别（zipformer-zh / whisper-base）。

一条命令把音频转成文字，屏蔽底层 QAI AppBuilder runner 的 JSON 协议细节。

用法：
    python npu_asr.py <音频文件>                       # 中文（zipformer-zh），输出纯文本
    python npu_asr.py <音频文件> --model whisper       # 英文（whisper-base.en，English-only）
    python npu_asr.py <音频文件> --json                # 输出完整 JSON（fullText + segments）
    python npu_asr.py <音频文件> --srt out.srt         # 生成 SRT 字幕
    python npu_asr.py <音频文件> --hotwords "龙竹,骁龙" # 中文热词（专名纠正，仅 zh）

依赖探测顺序（自动，无需手动设置）：
    venv     : 环境变量 NPUASR_VENV → QAIAppBuilder app/.venv_arm64_313 → ~/.workbuddy/.../npu-arm64
    模型权重 : 环境变量 NPUASR_WEIGHTS_ROOT → QAIAppBuilder app/models → Skill 内 runtime/models（触发自动下载）
    运行时   : Skill 内 runtime/（runner.py + shared 模块），自包含随 Skill 走

注意：必须在 ARM64 Python + QNN HTP 环境运行（Snapdragon X Elite / X2 Elite）。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
RUNTIME_DIR = SKILL_DIR / "runtime"
SHARED_DIR = RUNTIME_DIR / "shared"
MODELS_DIR = RUNTIME_DIR / "models"

# 常见安装位置候选
QAI_APP_CANDIDATES = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "QAIAppBuilder" / "app",
    Path(os.environ.get("LOCALAPPDATA", "")) / "QAIModelBuilder" / "app",
    Path("C:/Users/zhuxi/AppData/Local/QAIAppBuilder/app"),
]
VENV_CANDIDATES = [
    Path(os.environ["NPUASR_VENV"]) if os.environ.get("NPUASR_VENV") else None,
    *(p / "envs" / ".venv_arm64_313" for p in QAI_APP_CANDIDATES),
    Path("C:/Users/zhuxi/.workbuddy/binaries/python/envs/npu-arm64"),
]
WEIGHTS_ROOT_CANDIDATES = [
    Path(os.environ["NPUASR_WEIGHTS_ROOT"]) if os.environ.get("NPUASR_WEIGHTS_ROOT") else None,
    *(p / "models" for p in QAI_APP_CANDIDATES),
]

MODEL_PACKS = {
    "zh": "zipformer-zh",
    "whisper": "whisper-base",
}
REQUIRED_BINS = {
    "zipformer-zh": ["encoder.bin", "decoder.bin", "joiner.bin"],
    "whisper-base": ["encoder.bin", "decoder.bin"],
}


def log(msg: str) -> None:
    print(f"[npu-asr] {msg}", file=sys.stderr, flush=True)


def first_existing(candidates, kind: str, predicate=None) -> Path:
    for c in candidates:
        if c is None:
            continue
        p = Path(c).resolve()
        ok = p.is_dir() if predicate is None else predicate(p)
        if ok:
            return p
    raise FileNotFoundError(
        f"找不到{kind}， tried: {[str(c) for c in candidates if c]}\n"
        "可通过环境变量指定，例如 NPUASR_VENV / NPUASR_WEIGHTS_ROOT。"
    )


def resolve_venv() -> Path:
    def has_python(p: Path) -> bool:
        return (p / "Scripts" / "python.exe").is_file() or (p / "bin" / "python").is_file()

    return first_existing(VENV_CANDIDATES, "ARM64 Python venv", has_python)


def python_exe(venv: Path) -> Path:
    win = venv / "Scripts" / "python.exe"
    return win if win.is_file() else venv / "bin" / "python"


def resolve_weights_root() -> Path:
    """找到含模型权重的目录（其下应有 <pack>/ 子目录）。"""
    for c in WEIGHTS_ROOT_CANDIDATES:
        if c is None:
            continue
        p = Path(c).resolve()
        # 任一 pack 的权重齐全即可作为 repoRoot/models
        for pack, bins in REQUIRED_BINS.items():
            if all((p / pack / b).is_file() for b in bins):
                return p.parent  # repoRoot = <...>/app，runner 内部拼接 models/<pack>
    # 没找到 → 用 QAIAppBuilder 的 models 作为 canonical 下载位置（触发 runner 自动下载）
    for c in QAI_APP_CANDIDATES:
        if (c / "app").is_dir():
            return c
    return MODELS_DIR.parent


def check_deps(venv: Path) -> None:
    """检查关键依赖，缺失则给出明确的 pip 安装命令（不自动改环境）。"""
    py = str(python_exe(venv))
    probe = subprocess.run(
        [py, "-c", "import soundfile, kaldi_native_fbank, numpy, qai_appbuilder"],
        capture_output=True, text=True,
    )
    if probe.returncode != 0:
        log("venv 缺少依赖，请先执行：")
        log(f'  "{py}" -m pip install soundfile kaldi_native_fbank')
        raise SystemExit(2)


def build_request(audio: Path, pack: str, repo_root: Path, pack_dir: Path,
                  hotwords: str = "") -> dict:
    if pack == "whisper-base":
        # whisper_base_en 是 English-only：仅支持 task=transcribe / language=en
        return {
            "runId": "npu-asr-cli",
            "modelId": "whisper-base",
            "inputs": {"audio": str(audio)},
            "params": {"language": "en", "task": "transcribe"},
            "options": {},
            "packDir": str(pack_dir),
            "repoRoot": str(repo_root),
        }
    return {
        "runId": "npu-asr-cli",
        "modelId": "zipformer-zh",
        "inputs": {"audio": str(audio)},
        "params": {"language": "zh", "vad": True, "hotwords": hotwords.replace(",", "\n")},
        "options": {},
        "packDir": str(pack_dir),
        "repoRoot": str(repo_root),
    }


def run_runner(venv: Path, pack: str, req: dict, repo_root: Path, pack_dir: Path) -> dict:
    """调用底层 runner，返回 result.output（含 fullText / segments）。返回 (output, metrics)。"""
    py = str(python_exe(venv))
    runner = MODELS_DIR / pack / "runner.py"
    if not runner.is_file():
        raise FileNotFoundError(f"runner 不存在: {runner}")

    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        [str(SHARED_DIR), str(MODELS_DIR / pack)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])
    )
    payload = json.dumps(req, ensure_ascii=False)
    proc = subprocess.run(
        [py, str(runner)],
        input=payload, text=True, capture_output=True, env=env, encoding="utf-8", errors="replace",
    )

    output = None
    metrics = None
    errors = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            evt = json.loads(line)
        except json.JSONDecodeError:
            continue
        t = evt.get("type")
        if t == "result":
            output = evt.get("output")
        elif t == "metrics":
            metrics = evt
        elif t == "error":
            errors.append(f"{evt.get('code')}: {evt.get('message')}")

    if errors:
        raise RuntimeError("NPU ASR 失败: " + " | ".join(errors))
    if output is None:
        tail = "\n".join(proc.stdout.splitlines()[-15:])
        stderr_tail = "\n".join(proc.stderr.splitlines()[-15:])
        raise RuntimeError(
            f"runner 未返回结果 (exit={proc.returncode})。\nSTDOUT tail:\n{tail}\nSTDERR tail:\n{stderr_tail}"
        )
    return output, metrics


def to_srt(segments: list) -> str:
    def ts(sec: float) -> str:
        ms = int(round(sec * 1000))
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    blocks = []
    for i, seg in enumerate(segments, 1):
        blocks.append(f"{i}\n{ts(seg['start'])} --> {ts(seg['end'])}\n{seg['text']}\n")
    return "\n".join(blocks)


def main() -> int:
    ap = argparse.ArgumentParser(description="NPU ASR: 音频转文字（Snapdragon NPU）")
    ap.add_argument("audio", help="音频文件路径（wav/mp3/m4a/flac/webm，≤120s）")
    ap.add_argument("--model", choices=list(MODEL_PACKS), default="zh", help="zh=中文 zipformer（默认）；whisper=英文 base.en（English-only）")
    ap.add_argument("--json", action="store_true", help="输出完整 JSON（fullText + segments）")
    ap.add_argument("--srt", metavar="PATH", help="输出 SRT 字幕到指定文件")
    ap.add_argument("--hotwords", default="", help="中文热词，逗号分隔（专名纠正，仅 zh）")
    ap.add_argument("--quiet", action="store_true", help="不打印诊断信息")
    args = ap.parse_args()

    audio = Path(args.audio).expanduser().resolve()
    if not audio.is_file():
        log(f"音频文件不存在: {audio}")
        return 2

    pack = MODEL_PACKS[args.model]
    venv = resolve_venv()
    repo_root = resolve_weights_root()
    pack_dir = MODELS_DIR / pack
    if not args.quiet:
        log(f"venv={venv}")
        log(f"repoRoot={repo_root}  pack={pack}")

    check_deps(venv)
    req = build_request(audio, pack, repo_root, pack_dir, args.hotwords)
    output, metrics = run_runner(venv, pack, req, repo_root, pack_dir)

    if args.json:
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        print(output.get("fullText", ""))

    if args.srt:
        srt = Path(args.srt).expanduser().resolve()
        srt.parent.mkdir(parents=True, exist_ok=True)
        srt.write_text(to_srt(output.get("segments", [])), encoding="utf-8")
        if not args.quiet:
            log(f"SRT 已写入: {srt}")

    if not args.quiet and metrics:
        log(f"device={metrics.get('device')} latency={metrics.get('latencyMs')}ms audio={metrics.get('total_audio_s')}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
