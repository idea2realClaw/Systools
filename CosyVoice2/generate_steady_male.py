"""用 CosyVoice2-0.5B + 男声参考音频生成沉稳男声（参数化）。

已验证可用的配置（2026-12-07 修正）：
  - 设备：CPU（MPS 上 flow 输出全 NaN，务必强制 CPU）
  - 模式：zero_shot + asset/cross_lingual_prompt.wav（男声 F0 ~154Hz）
  - 参考文字必须是参考音频里实际说的【中文】，配英文会导致发音错乱！

用法：
    .venv/bin/python generate_steady_male.py \
        --text "各位听众，晚上好……" \
        --output demo_cosyvoice2_male.wav
"""
import argparse
import os
import sys
from pathlib import Path

# MPS 上 CosyVoice2 输出全 NaN，默认强制 CPU；需要覆盖时设 COSYVOICE_DEVICE=mps/cuda
os.environ.setdefault("COSYVOICE_DEVICE", "cpu")

sys.path.append("third_party/Matcha-TTS")

import torch
import torchaudio
from torchaudio.functional import detect_pitch_frequency
from cosyvoice.cli.cosyvoice import AutoModel

# 关键：prompt_text 必须与 prompt_wav 里实际说的内容一致（whisper 转录确认是中文！）
# 之前误用官方英文文案，导致生成结果发音错乱、不像中文。
DEFAULT_PROMPT_TEXT = "在那之后，完全收购那家公司，因此保持管理的一致性，这就是我们有时不买下全部的原因。"

DEFAULT_TEXT = (
    "各位听众，晚上好。这里是深夜电台。"
    "今晚我们不谈喧嚣，只聊那些被时间悄悄收藏的故事。"
    "请把脚步放慢一点，把呼吸放轻一点。"
    "接下来的时间，让声音陪你，安静地回到自己。"
)


def parse_args():
    p = argparse.ArgumentParser(description="CosyVoice2-0.5B 男声测试")
    p.add_argument("--model-dir", default="pretrained_models/CosyVoice2-0.5B")
    p.add_argument("--prompt-wav", default="asset/cross_lingual_prompt.wav")
    p.add_argument("--mode", default="zero_shot", choices=["cross_lingual", "zero_shot"])
    p.add_argument("--prompt-text", default=DEFAULT_PROMPT_TEXT)
    p.add_argument("--text", default=DEFAULT_TEXT)
    p.add_argument("--output", default="demo_cosyvoice2_male.wav")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--speed", type=float, default=1.0)
    return p.parse_args()


def main():
    args = parse_args()
    torch.set_num_threads(args.threads)

    print(f"Loading {args.model_dir} ...", flush=True)
    model = AutoModel(model_dir=args.model_dir)
    print(f"device={getattr(model.model, 'device', 'n/a')} sample_rate={model.sample_rate}", flush=True)
    print(f"prompt_wav={args.prompt_wav} mode={args.mode}", flush=True)

    if args.mode == "zero_shot":
        assert args.prompt_text, "zero_shot 模式需要 --prompt-text"
        stream = model.inference_zero_shot(
            args.text, args.prompt_text, args.prompt_wav, stream=False, speed=args.speed
        )
    else:
        stream = model.inference_cross_lingual(
            args.text, args.prompt_wav, stream=False, speed=args.speed
        )

    print(f"Generating ...\n  text: {args.text}", flush=True)
    chunks = []
    for i, result in enumerate(stream):
        chunks.append(result["tts_speech"])
        print(f"  chunk {i}: {tuple(result['tts_speech'].shape)}", flush=True)

    speech = torch.cat(chunks, dim=-1)
    out = Path(args.output)
    torchaudio.save(str(out), speech, model.sample_rate)

    f0 = detect_pitch_frequency(speech, model.sample_rate)
    voiced = f0[f0 > 0]
    f0_med = voiced.median().item() if voiced.numel() else 0.0
    rms = speech.pow(2).mean().sqrt().item()
    duration = speech.shape[-1] / model.sample_rate
    print(
        f"Saved {out.resolve()} | {duration:.2f}s | {model.sample_rate} Hz "
        f"| F0_med={f0_med:.1f}Hz | RMS={rms:.4f}",
        flush=True,
    )


if __name__ == "__main__":
    main()
