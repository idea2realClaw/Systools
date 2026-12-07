import os
import torch


def get_device():
    """选择推理设备：优先 CUDA，其次 Apple MPS（Metal GPU），最后 CPU。
    可用环境变量 COSYVOICE_DEVICE=cpu/mps/cuda 强制指定。"""
    forced = os.environ.get('COSYVOICE_DEVICE', '').lower()
    if forced in ('cpu', 'mps', 'cuda'):
        return torch.device(forced)
    if torch.cuda.is_available():
        return torch.device('cuda')
    if hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
        return torch.device('mps')
    return torch.device('cpu')
