#!/usr/bin/env python3
"""curl 下载视频号明文直链 + ffprobe/文件头验证。
用法: python sph_download.py "<直链>" "输出.mp4"
"""
import sys, subprocess, os

def main():
    if len(sys.argv) < 3:
        print("用法: python sph_download.py <直链> <输出.mp4>", file=sys.stderr)
        sys.exit(1)
    url, out = sys.argv[1], sys.argv[2]
    ua = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
          "AppleWebKit/605.1.15 Mobile/15E148 MicroMessenger/8.0.40")
    cmd = ["curl", "-fsSL", "-H", f"User-Agent: {ua}",
           "-H", "Referer: https://channels.weixin.qq.com/", url, "-o", out]
    print("下载中...", flush=True)
    r = subprocess.run(cmd)
    if r.returncode != 0:
        print(f"curl 失败 exit={r.returncode}", file=sys.stderr)
        sys.exit(r.returncode)
    sz = os.path.getsize(out)
    with open(out, "rb") as f:
        head = f.read(32)
    ok_mp4 = b"ftyp" in head
    print(f"文件: {out}")
    print(f"大小: {sz} 字节 ({sz/1024/1024:.1f} MB)")
    print(f"文件头: {head[:16].hex()}")
    print("明文 MP4 ✓" if ok_mp4 else "⚠ 非标准 MP4 文件头，可能加密或下载失败")
    if not ok_mp4:
        sys.exit(3)

if __name__ == "__main__":
    main()
