import sys
sys.path.append('third_party/Matcha-TTS')

import torch
import torchaudio
from cosyvoice.cli.cosyvoice import AutoModel

print("torch device check:", flush=True)
dev = torch.device('mps')
try:
    _ = (torch.randn(64, 64, device=dev) @ torch.randn(64, 64, device=dev)).sum().item()
    print("MPS OK", flush=True)
except Exception as e:
    print("MPS failed, fallback CPU:", e, flush=True)

TEXT = "各位好，欢迎收听今晚的节目。我是你们的老朋友，接下来的时间，让我们放慢脚步，聊聊那些藏在岁月里的故事。"

print("Loading CosyVoice2-0.5B ...", flush=True)
model = AutoModel(model_dir='pretrained_models/CosyVoice2-0.5B')
print("device:", model.model.device, "sample_rate:", model.sample_rate, flush=True)

# CosyVoice2 是 zero_shot 模型：文字 + 参考音频 + 参考文字
prompt_text = '希望你以后能够做的比我还好呦。'
prompt_wav = './asset/zero_shot_prompt.wav'

print("Generating (zero_shot) ...", flush=True)
out = 'demo_cosyvoice2_mps.wav'
count = 0
for i, result in enumerate(model.inference_zero_shot(TEXT, prompt_text, prompt_wav, stream=False)):
    torchaudio.save(out, result['tts_speech'], model.sample_rate)
    count += 1
    print(f"saved chunk {i} -> {out}", flush=True)

# 转 PCM
data, sr = torchaudio.load(out)
torchaudio.save('demo_cosyvoice2_mps_pcm.wav', data, sr)
print(f"Done. chunks={count}", flush=True)
