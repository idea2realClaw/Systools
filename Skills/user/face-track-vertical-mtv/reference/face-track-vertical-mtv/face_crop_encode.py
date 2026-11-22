r"""竖屏 MTV 合成 (720x1000)：人脸跟踪裁剪(Python numpy 逐帧 crop, 绕开 sendcmd) + 烧橙字歌词 + 滚动简介卡 + 歌名卡
用法: python face_crop_encode.py <src.mp4> <crop.npy> <out.mp4> [<audio.mp4/.webm>]
- 用 ffmpeg 解码为缩小帧(rawvideo pipe) -> Python 按 crop.npy 坐标(Wt x Ht 空间) numpy 裁出竖屏区域 -> 写回 pipe
- ffmpeg 另一端读裁剪帧, scale 到 720x1000, 叠加字幕/卡片, 编码输出
- crop.npy 坐标空间: Wt,Ht (若源高<1000 则已先放大到 Ht>=1000, 见 face_track meta)
- 解码缩小到 Wt/2 x Ht/2, 裁剪坐标与尺寸均 /2
"""
import os, sys, subprocess, numpy as np, cv2, json

FF = r"os.environ.get("FFMPEG") or "ffmpeg""
OW, OH = 720, 1000

WORK = os.path.dirname(os.path.abspath(__file__))
os.chdir(WORK)
SRC = sys.argv[1]
NPY = sys.argv[2]
OUT = sys.argv[3]
AUDIO = sys.argv[4] if len(sys.argv) > 4 else SRC   # 默认取源文件音轨

coords = np.load(NPY)  # (N,2) 原图/放大后坐标系 x0,y0
cap = cv2.VideoCapture(SRC)
fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
w0 = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
h0 = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
cap.release()

# 坐标空间 Wt,Ht（face_track 输出）
meta_path = NPY.replace(".npy", ".meta.json")
if os.path.exists(meta_path):
    meta = json.load(open(meta_path))
    Wt, Ht = meta["Wt"], meta["Ht"]
else:
    Wt, Ht = w0, h0

decode_w = Wt // 2
decode_h = Ht // 2
fx = fy = 0.5                      # 解码缩小 1/2
cw = OW // 2                       # 360
ch = OH // 2                       # 500
print(f"[prep] src={w0}x{h0} coord_space={Wt}x{Ht} decode={decode_w}x{decode_h} "
      f"crop_in_decode={cw}x{ch} frames={len(coords)} audio={'EXT' if AUDIO!=SRC else 'SRC'}")

FG = (
    "[0:v]scale=720:1000[vt];"
    "[vt]subtitles=lyrics_v.ass:fontsdir=fonts[vsub];"
    "[vsub]drawtext=fontfile='simhei.ttf':textfile='intro_card.txt':fontcolor=white:"
    "fontsize=24:line_spacing=6:box=1:boxcolor=black@0.55:boxborderw=12:"
    "x='(w-tw)/2':y='H-(t-5)*(H+th)/12':enable='gte(t,5)'[vint];"
    "[vint]drawtext=fontfile='Inkfree.ttf':text='Chiquitita':fontcolor=white:fontsize=80:"
    "x='(w-tw)/2':y='(h/2)-70':"
    "alpha='if(lte(t,0),0,if(lte(t,1.5),(t)/1.5,if(lte(t,4),1,if(lte(t,5),(5-t),0))))':"
    "enable='lte(t,5)'[vt1];"
    "[vt1]drawtext=fontfile='Inkfree.ttf':text='ABBA':fontcolor=white:fontsize=36:"
    "x='(w-tw)/2':y='(h/2)+44':"
    "alpha='if(lte(t,0),0,if(lte(t,1.5),(t)/1.5,if(lte(t,4),1,if(lte(t,5),(5-t),0))))':"
    "enable='lte(t,5)'[vout];"
    "[1:a]loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
)

proc1 = subprocess.Popen([FF, "-loglevel", "error", "-i", SRC,
                           "-vf", f"scale={decode_w}:{decode_h}",
                           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
proc2 = subprocess.Popen([FF, "-loglevel", "error",
                           "-f", "rawvideo", "-pix_fmt", "bgr24",
                           "-s", f"{cw}x{ch}", "-r", f"{fps:.3f}", "-i", "-",
                           "-i", AUDIO,
                           "-filter_complex", FG,
                           "-map", "[vout]", "-map", "[aout]",
                           "-c:v", "libx264", "-crf", "20", "-preset", "medium",
                           "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
                           "-movflags", "+faststart", "-y", OUT],
                          stdin=subprocess.PIPE, stderr=subprocess.PIPE)

fi = 0
while fi < len(coords):
    raw = proc1.stdout.read(decode_w * decode_h * 3)
    if len(raw) < decode_w * decode_h * 3:
        break
    frame = np.frombuffer(raw, dtype=np.uint8).reshape(decode_h, decode_w, 3)
    x0d = int(np.clip(round(coords[fi, 0] * fx), 0, decode_w - cw))
    y0d = int(np.clip(round(coords[fi, 1] * fy), 0, decode_h - ch))
    crop = frame[y0d:y0d + ch, x0d:x0d + cw]
    proc2.stdin.write(crop.tobytes())
    fi += 1

proc1.stdout.close()
proc1.terminate()
try:
    proc1.wait(timeout=5)
except Exception:
    pass
proc2.stdin.close()
err = proc2.communicate(timeout=180)[1]
print(f"[done] wrote {fi} frames -> {OUT}")
if proc2.returncode != 0:
    print("STDERR:", err[-2000:].decode(errors="ignore"))
    raise SystemExit(f"encode failed rc={proc2.returncode}")
print("DONE")
