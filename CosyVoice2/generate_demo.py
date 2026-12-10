import sys
sys.path.append('third_party/Matcha-TTS')

import torch
import torchaudio
from cosyvoice.cli.cosyvoice import AutoModel

# 强制 CPU 推理（这台 Intel Mac 无 CUDA）
torch.set_num_threads(4)

TEXT = "各位好，欢迎收听今晚的节目。我是你们的老朋友，接下来的时间，让我们放慢脚步，聊聊那些藏在岁月里的故事。"

print("Loading CosyVoice-300M-SFT on CPU...", flush=True)
model = AutoModel(model_dir='pretrained_models/CosyVoice-300M-SFT')

print("Available speakers:", model.list_available_spks(), flush=True)
spk = '中文男'
print(f"Generating with speaker '{spk}'...", flush=True)

out = 'demo_cosyvoice_male.wav'
count = 0
for i, result in enumerate(model.inference_sft(TEXT, spk, stream=False)):
    speech = result['tts_speech']
    torchaudio.save(out, speech, model.sample_rate)
    count += 1
    print(f"saved chunk {i} -> {out}", flush=True)
print(f"Done. chunks={count}, sample_rate={model.sample_rate}", flush=True)
