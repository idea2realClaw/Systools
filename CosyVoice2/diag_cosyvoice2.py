import sys
sys.path.append('third_party/Matcha-TTS')
import torch
from cosyvoice.cli.cosyvoice import AutoModel

model = AutoModel(model_dir='pretrained_models/CosyVoice2-0.5B')
m = model.model

# hook flow.inference 和 hift.inference
orig_flow = m.flow.inference
def flow_hook(*a, **kw):
    out = orig_flow(*a, **kw)
    mel = out[0]
    print(f'[FLOW] mel shape={tuple(mel.shape)} min={mel.min():.4f} max={mel.max():.4f} mean={mel.mean():.4f} nan={torch.isnan(mel).any()}', flush=True)
    return out
m.flow.inference = flow_hook

orig_hift = m.hift.inference
def hift_hook(*a, **kw):
    feat = kw.get('speech_feat')
    if feat is not None:
        print(f'[HIFT IN] feat min={feat.min():.4f} max={feat.max():.4f} mean={feat.mean():.4f} nan={torch.isnan(feat).any()}', flush=True)
    out = orig_hift(*a, **kw)
    sp = out[0]
    print(f'[HIFT OUT] speech min={sp.min():.4f} max={sp.max():.4f} mean={sp.mean():.4f} nan={torch.isnan(sp).any()}', flush=True)
    return out
m.hift.inference = hift_hook

TEXT='你好，欢迎收听节目。'
prompt_text='希望你以后能够做的比我还好呦。'
prompt_wav='./asset/zero_shot_prompt.wav'
for i,r in enumerate(model.inference_zero_shot(TEXT,prompt_text,prompt_wav,stream=False)):
    sp=r['tts_speech']
    print(f'[FINAL] min={sp.min():.4f} max={sp.max():.4f} mean={sp.mean():.4f}', flush=True)
