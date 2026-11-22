"""
Video Super-Resolution using Real-ESRGAN x4plus on QNN HTP (NPU).
Strategy: even frames (0,2,4,...) → NPU inference; odd frames (1,3,5,...) →
    Farneback optical flow motion estimation + motion-compensated interpolation
    from the two adjacent SR frames.

Motion compensation: compute dense optical flow between original-frame(t-1)
and original-frame(t+1), scale it to SR resolution, then backward-warp both
SR neighbors to the mid position and blend.

Usage:
    python video_sr_realesrgan_npu.py <input_video> <output_video>
"""
import os
import sys
import time
import math
import numpy as np
import cv2
from PIL import Image
from PIL.Image import fromarray as ImageFromArray

import torch
import torchvision.transforms as transforms
from torch.nn.functional import interpolate as torch_interpolate, pad as torch_pad

# ============================================================
# Image preprocessing (unchanged from npu_super_resolution.py)
# ============================================================

def preprocess_PIL_image(image: Image) -> torch.Tensor:
    transform = transforms.Compose([transforms.PILToTensor()])
    img: torch.Tensor = transform(image)
    img = img.float().unsqueeze(0) / 255.0
    return img

def torch_tensor_to_PIL_image(data: torch.Tensor) -> Image:
    out = torch.clip(data, min=0.0, max=1.0)
    np_out = (out.permute(1, 2, 0).detach().numpy() * 255).astype(np.uint8)
    if np_out.shape[2] == 1:
        np_out = np_out.squeeze(2)
    return ImageFromArray(np_out)

def resize_pad(image: torch.Tensor, dst_size):
    height, width = image.shape[-2:]
    dst_h, dst_w = dst_size
    h_ratio = dst_h / height
    w_ratio = dst_w / width
    scale = min(h_ratio, w_ratio)
    new_h = math.floor(height * scale)
    new_w = math.floor(width * scale)
    pad_h = dst_h - new_h
    pad_w = dst_w - new_w
    pad_top = int(pad_h // 2)
    pad_bottom = int(pad_h // 2 + pad_h % 2)
    pad_left = int(pad_w // 2)
    pad_right = int(pad_w // 2 + pad_w % 2)
    rescaled = torch_interpolate(image, size=[new_h, new_w], mode="bilinear")
    padded = torch_pad(rescaled, (pad_left, pad_right, pad_top, pad_bottom), mode="constant")
    return padded, scale, (pad_left, pad_top)

def undo_resize_pad(image: torch.Tensor, orig_size_wh, scale, padding):
    w, h = orig_size_wh
    rescaled = torch_interpolate(image, scale_factor=1/scale, mode="bilinear")
    scaled_pad = [int(round(padding[0]/scale)), int(round(padding[1]/scale))]
    cropped = rescaled[..., scaled_pad[1]:scaled_pad[1]+h, scaled_pad[0]:scaled_pad[0]+w]
    return cropped

def pil_resize_pad(image: Image, dst_size):
    torch_img = preprocess_PIL_image(image)
    padded, scale, padding = resize_pad(torch_img, dst_size)
    return torch_tensor_to_PIL_image(padded[0]), scale, padding

def pil_undo_resize_pad(image: Image, orig_size_wh, scale, padding):
    torch_img = preprocess_PIL_image(image)
    result = undo_resize_pad(torch_img, orig_size_wh, scale, padding)
    return torch_tensor_to_PIL_image(result[0])

# ============================================================
# NPU Super-Resolution engine
# ============================================================

MODEL_ID = "mnz1l2exq"
MODEL_NAME = "real_esrgan_x4plus"
IMAGE_SIZE = 512
SCALE = 4

QNN_LIBS_DIR = os.path.join(
    os.path.dirname(__import__("qai_appbuilder").__file__), "libs"
)

def download_model(model_dir):
    model_path = os.path.join(model_dir, MODEL_NAME + ".bin")
    if os.path.exists(model_path):
        print(f"[OK] Model cached: {model_path}", flush=True)
        return model_path

    os.makedirs(model_dir, exist_ok=True)
    print(f"[...] Downloading {MODEL_NAME} from QAI Hub...", flush=True)

    import qai_hub
    from pathlib import Path

    hub_config_dir = os.path.join(str(Path.home()), ".qai_hub")
    hub_config = os.path.join(hub_config_dir, "client.ini")
    saved_original = None
    if os.path.isfile(hub_config):
        try:
            with open(hub_config, "r", encoding="utf-8") as f:
                saved_original = f.read()
        except Exception:
            pass

    HUB_ID = "a916bc04400e033f60fdd73c615e5780e2ba206a"
    try:
        import subprocess
        os.makedirs(hub_config_dir, exist_ok=True)
        subprocess.run(["qai-hub", "configure", "--api_token", HUB_ID],
                       capture_output=True, shell=True)
        model = qai_hub.get_model(MODEL_ID)
        model.download(filename=model_path)
        print(f"[OK] Downloaded: {model_path}", flush=True)
    except Exception as e:
        print(f"[ERR] Download failed: {e}", flush=True)
        sys.exit(1)
    finally:
        if saved_original is not None:
            try:
                with open(hub_config, "w", encoding="utf-8") as f:
                    f.write(saved_original)
            except Exception:
                pass
    return model_path


class NPUSuperRes:
    """NPU super-resolution engine - load once, upsample many frames."""

    def __init__(self, model_dir):
        from qai_appbuilder import (QNNContext, QNNConfig,
                                     Runtime, LogLevel, ProfilingLevel)

        model_path = download_model(model_dir)
        QNNConfig.Config(QNN_LIBS_DIR, Runtime.HTP, LogLevel.WARN, ProfilingLevel.BASIC)
        self.model = QNNContext("realesrgan", model_path)
        print(f"[OK] NPU engine ready", flush=True)

    def upsample(self, frame_bgr):
        from qai_appbuilder import PerfProfile

        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        orig_image = Image.fromarray(rgb)
        orig_w, orig_h = orig_image.size

        image, scale, padding = pil_resize_pad(orig_image, (IMAGE_SIZE, IMAGE_SIZE))
        image_np = np.array(image).astype(np.float32)
        image_np = np.clip(image_np, 0, 255) / 255.0
        image_np = np.expand_dims(image_np, axis=0)

        PerfProfile.SetPerfProfileGlobal(PerfProfile.BURST)
        output = self.model.Inference([image_np])[0]
        PerfProfile.RelPerfProfileGlobal()

        output = output.reshape(IMAGE_SIZE * SCALE, IMAGE_SIZE * SCALE, 3)
        output = np.clip(output, 0.0, 1.0)
        output = (output * 255).astype(np.uint8)
        output_image = ImageFromArray(output)

        new_size = (orig_w * SCALE, orig_h * SCALE)
        new_padding = (padding[0] * SCALE, padding[1] * SCALE)
        final_image = pil_undo_resize_pad(output_image, new_size, scale, new_padding)

        final_rgb = np.array(final_image)
        final_bgr = cv2.cvtColor(final_rgb, cv2.COLOR_RGB2BGR)
        return final_bgr

    def close(self):
        del self.model


# ============================================================
# Optical Flow Motion Estimation & Compensation
# ============================================================

def compute_bidirectional_flow(prev_orig, next_orig):
    """
    Compute dense optical flow in both directions between two original frames.

    Args:
        prev_orig, next_orig: BGR numpy arrays at ORIGINAL resolution (HxW)

    Returns:
        flow_fwd: (H, W, 2) float32 — displacement from prev to next
        flow_bwd: (H, W, 2) float32 — displacement from next to prev
    """
    prev_gray = cv2.cvtColor(prev_orig, cv2.COLOR_BGR2GRAY)
    next_gray = cv2.cvtColor(next_orig, cv2.COLOR_BGR2GRAY)

    # Farneback parameters: balance speed vs quality
    # pyr_scale=0.5, levels=3, winsize=15, iterations=3, poly_n=5, poly_sigma=1.2
    flow_fwd = cv2.calcOpticalFlowFarneback(
        prev_gray, next_gray, None,
        0.5, 3, 15, 3, 5, 1.2, 0
    )
    flow_bwd = cv2.calcOpticalFlowFarneback(
        next_gray, prev_gray, None,
        0.5, 3, 15, 3, 5, 1.2, 0
    )
    return flow_fwd, flow_bwd


def upscale_flow(flow, scale):
    """
    Upscale optical flow field by integer factor using bilinear interpolation.

    flow: (H, W, 2) float32 — displacement at original resolution
    returns: (H*scale, W*scale, 2) float32 — displacement scaled to SR resolution
    """
    h, w = flow.shape[:2]
    new_h, new_w = h * scale, w * scale
    # Resize with bilinear, then multiply displacements by scale
    flow_up = cv2.resize(flow, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    flow_up[:, :, 0] *= scale  # dx
    flow_up[:, :, 1] *= scale  # dy
    return flow_up


def motion_compensated_interpolation(sr_prev, sr_next, orig_prev, orig_next,
                                      scale=SCALE):
    """
    Generate intermediate frame using motion-compensated interpolation.

    For odd frame at time t (between even frames t-1 and t+1):
    1. Compute bidirectional optical flow on ORIGINAL resolution frames
    2. Upscale flow fields to SR resolution (multiply by scale factor)
    3. Backward-warp SR(t-1) forward by 0.5 * flow_fwd
    4. Backward-warp SR(t+1) backward by 0.5 * flow_bwd
    5. Blend both warped frames (50/50)

    Backward warping via cv2.remap:
      dst(x,y) = src(map_x(x,y), map_y(x,y))
      For source→mid at alpha=0.5:
        map[x,y] = (x - 0.5*flow[x,y].dx, y - 0.5*flow[x,y].dy)
      This approximates: mid(x,y) ≈ src(x - flow/2) using flow at (x,y) as proxy.

    Args:
        sr_prev, sr_next: SR frames (4x resolution, BGR numpy)
        orig_prev, orig_next: original frames (1x resolution, BGR numpy)
        scale: super-resolution scale factor (4)

    Returns:
        interpolated BGR numpy array at SR resolution
    """
    # Step 1: compute optical flow at original resolution
    flow_fwd, flow_bwd = compute_bidirectional_flow(orig_prev, orig_next)

    # Step 2: upscale flow to SR resolution
    flow_fwd_sr = upscale_flow(flow_fwd, scale)
    flow_bwd_sr = upscale_flow(flow_bwd, scale)

    # Step 3: build coordinate grids for remap
    h_sr, w_sr = sr_prev.shape[:2]
    y_coords, x_coords = np.mgrid[0:h_sr, 0:w_sr].astype(np.float32)

    # Step 4a: warp sr_prev forward to mid (backward warping: mid → prev)
    #   mid(x,y) ≈ prev(x - flow_fwd[y,x,0]/2, y - flow_fwd[y,x,1]/2)
    map_x_prev = x_coords - 0.5 * flow_fwd_sr[:, :, 0]
    map_y_prev = y_coords - 0.5 * flow_fwd_sr[:, :, 1]
    warped_prev = cv2.remap(sr_prev, map_x_prev, map_y_prev,
                             cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    # Step 4b: warp sr_next backward to mid
    #   mid(x,y) ≈ next(x - flow_bwd[y,x,0]/2, y - flow_bwd[y,x,1]/2)
    map_x_next = x_coords - 0.5 * flow_bwd_sr[:, :, 0]
    map_y_next = y_coords - 0.5 * flow_bwd_sr[:, :, 1]
    warped_next = cv2.remap(sr_next, map_x_next, map_y_next,
                             cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    # Step 5: blend — equal weight from both directions
    mid = cv2.addWeighted(warped_prev, 0.5, warped_next, 0.5, 0)
    return mid


# ============================================================
# Video processing (motion-compensated version)
# ============================================================

def process_video(input_path, output_path_4x, model_dir):
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        print(f"[ERR] Cannot open: {input_path}")
        sys.exit(1)

    src_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    src_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    dst_w, dst_h = src_w * SCALE, src_h * SCALE

    print(f"{'='*60}", flush=True)
    print(f"Video: {src_w}x{src_h} -> {dst_w}x{dst_h} ({SCALE}x)", flush=True)
    print(f"FPS: {fps:.2f}, Total frames: {total}", flush=True)
    print(f"Strategy: even frames=NPU, odd frames=optical-flow MC interpolation", flush=True)
    print(f"NPU inferences: {(total + 1) // 2}", flush=True)
    print(f"{'='*60}", flush=True)

    # Initialize NPU engine
    print(f"\n[1/3] Loading NPU engine...", flush=True)
    engine = NPUSuperRes(model_dir)

    # Video writer (temp: no audio, 4x resolution)
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path_4x, fourcc, fps, (dst_w, dst_h))
    if not out.isOpened():
        print("[ERR] Cannot create video writer")
        engine.close()
        cap.release()
        sys.exit(1)

    print(f"\n[2/3] Processing with motion-compensated interpolation...", flush=True)
    t_start = time.time()
    npu_count = 0
    npu_times = []
    mc_times = []

    # --- Frame 0: always NPU ---
    ret, frame0 = cap.read()
    if not ret:
        print("[ERR] No frames")
        sys.exit(1)

    t0 = time.time()
    up0 = engine.upsample(frame0)
    npu_times.append(time.time() - t0)
    npu_count += 1
    out.write(up0)
    prev_sr = up0
    prev_orig = frame0
    frame_idx = 1
    print(f"  Frame 0: NPU {npu_times[-1]:.2f}s | written", flush=True)

    # --- Remaining frames in pairs (odd → MC, even → NPU) ---
    while True:
        # Read odd frame (t, to be motion-compensated)
        ret1, orig_mid = cap.read()   # the odd frame's original (not used directly)
        if not ret1:
            break

        # Read next even frame (t+1, to be NPU-processed)
        ret2, orig_next = cap.read()

        if ret2:
            # NPU on the next even frame
            t0 = time.time()
            sr_next = engine.upsample(orig_next)
            npu_times.append(time.time() - t0)
            npu_count += 1

            # Motion-compensated interpolation for odd frame
            t_mc = time.time()
            mid_frame = motion_compensated_interpolation(
                prev_sr, sr_next, prev_orig, orig_next, scale=SCALE
            )
            mc_times.append(time.time() - t_mc)

            # Write both frames
            out.write(mid_frame)   # odd  (MC-interpolated)
            out.write(sr_next)      # even (NPU)

            # Update state for next pair
            prev_sr = sr_next
            prev_orig = orig_next
            frame_idx += 2

            if npu_count % 30 == 0:
                elapsed = time.time() - t_start
                avg_npu = np.mean(npu_times[-30:])
                avg_mc = np.mean(mc_times[-15:]) if mc_times else 0
                remaining_npu = ((total + 1) // 2) - npu_count
                eta = avg_npu * remaining_npu + avg_mc * remaining_npu
                pct = frame_idx / total * 100
                print(f"  [{pct:.0f}%] Frame {frame_idx}/{total} | "
                      f"NPU {npu_count}th avg {avg_npu:.2f}s | "
                      f"MC avg {avg_mc:.3f}s | "
                      f"elapsed {elapsed:.0f}s | ETA {eta:.0f}s", flush=True)
        else:
            # Last odd frame, no next even → duplicate prev SR
            out.write(prev_sr)
            break

    cap.release()
    out.release()

    total_t = time.time() - t_start
    avg_npu = np.mean(npu_times) if npu_times else 0
    avg_mc = np.mean(mc_times) if mc_times else 0

    print(f"\n[3/3] Done!", flush=True)
    print(f"  NPU inferences: {npu_count} | avg {avg_npu:.2f}s each", flush=True)
    print(f"  MC interpolations: {len(mc_times)} | avg {avg_mc*1000:.1f}ms each", flush=True)
    print(f"  Total time: {total_t:.1f}s ({total_t/60:.1f} min)", flush=True)
    print(f"  Output (4x): {output_path_4x}", flush=True)

    engine.close()
    return total_t, npu_count, avg_npu, avg_mc


def merge_audio_and_scale(video_4x_path, audio_source_path, output_final_path):
    ffmpeg_bin = r"C:\Users\zhuxi\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin\ffmpeg.exe"

    if not os.path.exists(ffmpeg_bin):
        print("[WARN] ffmpeg not found, skipping scale+audio merge")
        return False

    print(f"\n[4/4] Scaling to 720p + merging audio...", flush=True)
    import subprocess
    result = subprocess.run([
        ffmpeg_bin,
        "-i", video_4x_path,
        "-i", audio_source_path,
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-vf", "scale=960:720:flags=lanczos",
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-c:a", "copy",
        "-movflags", "+faststart",
        "-y", output_final_path,
    ], capture_output=True, text=True)

    if result.returncode == 0:
        size_mb = os.path.getsize(output_final_path) / 1024 / 1024
        print(f"  Output: {output_final_path} ({size_mb:.1f} MB)", flush=True)
        return True
    else:
        print(f"[ERR] ffmpeg failed: {result.stderr[-300:]}", flush=True)
        return False


# ============================================================
# Main
# ============================================================

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: python {sys.argv[0]} <input_video> [output_video]")
        sys.exit(1)

    input_path = sys.argv[1]
    output_final = sys.argv[2] if len(sys.argv) > 2 else \
        os.path.splitext(input_path)[0] + "_realesrgan_mc_720p.mp4"

    script_dir = os.path.dirname(os.path.abspath(__file__))
    model_dir = os.path.join(script_dir, "models")
    output_4x = os.path.splitext(output_final)[0] + "_4x_temp.mp4"

    total_t, npu_count, avg_npu, avg_mc = process_video(input_path, output_4x, model_dir)
    merge_audio_and_scale(output_4x, input_path, output_final)

    # Cleanup temp 4x file
    if os.path.exists(output_4x):
        os.remove(output_4x)
        print(f"  Cleaned up temp: {output_4x}", flush=True)

    print(f"\n{'='*60}", flush=True)
    print(f"ALL DONE: {output_final}", flush=True)
    print(f"NPU: {total_t:.1f}s, {npu_count} inferences, avg {avg_npu:.2f}s", flush=True)
    print(f"MC:  avg {avg_mc*1000:.1f}ms per interpolation", flush=True)
    print(f"{'='*60}", flush=True)
