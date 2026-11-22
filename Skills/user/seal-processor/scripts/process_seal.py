#!/usr/bin/env python3
"""印章分割 v2：红色通道定位(掩膜包围盒) + 红通道峰值对照，出诊断图与修正裁剪"""
import os
from PIL import Image, ImageDraw


def main():
    inp = r"C:\Users\zhuxi\.workbuddy\clipboard-images\clipboard-2026-08-12T05-33-26-857Z-577ac035.jpg"
    out = r"C:\Users\zhuxi\WorkBuddy\Claw\seal_output"
    os.makedirs(out, exist_ok=True)
    base = "seal"

    img = Image.open(inp).convert("RGB")
    W, H = img.size
    px = img.load()

    # 1) 红通道灰度图（诊断用）
    red_only = Image.new("L", (W, H))
    rpx = red_only.load()
    # 2) 红掩膜（诊断用，白=正红印章）
    mask_img = Image.new("L", (W, H), 0)
    mpx = mask_img.load()

    thr_d = 120
    red_mask_pixels = []
    for y in range(H):
        for x in range(W):
            r, g, b = px[x, y]
            rpx[x, y] = r
            if r > 150 and (r - g) > thr_d and (r - b) > thr_d:
                mpx[x, y] = 255
                red_mask_pixels.append((x, y))
    red_only.save(os.path.join(out, f"{base}_red_channel.jpg"))
    mask_img.save(os.path.join(out, f"{base}_red_mask.jpg"))

    # 掩膜包围盒
    xs = [p[0] for p in red_mask_pixels]
    ys = [p[1] for p in red_mask_pixels]
    mL, mR, mT, mB = min(xs), max(xs), min(ys), max(ys)

    # 红通道列峰值
    col_red = [sum(px[x, y][0] for y in range(H)) for x in range(W)]
    def peaks(prof, min_ratio=0.15):
        import math
        n = len(prof); m = n - 1
        d = [abs(prof[i+1]-prof[i]) for i in range(m)]
        sig=3; rad=int(3*sig+0.5)
        k=[math.exp(-(i*i)/(2*sig*sig)) for i in range(-rad,rad+1)]; t=sum(k); k=[x/t for x in k]
        ds=[]
        for i in range(m):
            s=0.0
            for j,w in enumerate(k):
                idx=i+j-rad; idx=0 if idx<0 else (m-1 if idx>=m else idx)
                s+=d[idx]*w
            ds.append(s)
        md=int(n*min_ratio)
        m1=max(range(m),key=lambda i:ds[i])
        m2,mv=-1,-1
        for i in range(m):
            if abs(i-m1)<md:continue
            if ds[i]>mv:mv=ds[i];m2=i
        if m2==-1:m2=m-1 if m1<m//2 else 0
        return sorted([m1,m2])
    cL, cR = peaks(col_red)

    # 校正（水珠版：左-10, 下+10）— 以掩膜盒为准
    left = mL - 10
    right = mR
    top = mT
    bottom = mB + 10
    crop = (max(0,left-15), max(0,top-15), min(W,right+15), min(H,bottom+15))

    # 标记图：画掩膜盒(红)、红通道峰值列(蓝虚)、校正后裁剪框(绿)
    marked = img.copy()
    d = ImageDraw.Draw(marked)
    d.rectangle([mL,mT,mR,mB], outline="red", width=3)          # 红掩膜盒
    d.line([(cL,0),(cL,H)], fill="blue", width=2)               # 红通道左峰
    d.line([(cR,0),(cR,H)], fill="blue", width=2)               # 红通道右峰
    d.rectangle(crop, outline="green", width=3)                 # 最终裁剪框
    marked.save(os.path.join(out, f"{base}_marked_v2.jpg"))

    cropped = img.crop(crop)
    cropped.save(os.path.join(out, f"{base}_cropped_v2.jpg"))

    with open(os.path.join(out, f"{base}_report_v2.txt"), "w", encoding="utf-8") as f:
        f.write(f"原图: {W}x{H}\n")
        f.write(f"红掩膜盒(Δ>120): 左={mL},右={mR},上={mT},下={mB}  像素={len(red_mask_pixels)}\n")
        f.write(f"红通道列峰值: 左={cL},右={cR}\n")
        f.write(f"校正后(左-10,下+10): 左={left},右={right},上={top},下={bottom}\n")
        f.write(f"裁剪框(±15): {crop}\n")
        f.write(f"对照我的灰度初版: 左=384,右=891,上=100,下=1368 (crop 369,85,906,1383)\n")

    print("掩膜盒:", (mL,mT,mR,mB))
    print("红通道列峰:", (cL,cR))
    print("校正后:", (left,top,right,bottom))
    print("裁剪框:", crop)


if __name__ == "__main__":
    main()
