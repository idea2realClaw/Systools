"""字库缺字检测器 —— MTV 卡片/字幕渲染前必检。

背景（2026-09-26 张国荣《明星》实测踩坑）：
  PIL 渲染缺字时**不报错**，只是静默画出空白，成品上看是「字没了」，
  肉眼很难发现，往往要师父指出来才知。本例「霑」字在
  /System/Library/Fonts/Supplemental/Songti.ttc 的 **index=0 缺字形**，
  而卡片脚本恰好用的 index=0 → 简介卡与歌名卡里的「霑」全部消失。

判据（实测校准，勿改）：
  字形 mask 的包围盒 bbox 为 None，或墨迹像素数 < MIN_INK（默认 4）→ 缺字。
  ★ 绝不能用「宽高阈值」判据：`—`(em dash U+2014) 在 40px 下高度仅 4px，
    会被误判成缺字，导致所有字库都被否决。
  ★ 空白字符（空格/换行/制表）墨迹天然为 0，必须跳过；
    但全角空格 U+3000 是首行缩进基准，单独校验宽度（<10px 说明没有该字形）。

用法：
  # 1) 命令行检出一个字库是否覆盖某段文字
  python fontcheck.py --text "明星张国荣·词曲黄霑"
  python fontcheck.py --file intro.txt
  # 2) 库调用：自动挑第一个可用字库
  from fontcheck import pick_font, ensure_font
  path, idx = pick_font(text)                 # 遍历候选，返回可用 (path, index)
  f = ensure_font(text, size, tag)            # 加载 + 校验，缺字直接抛异常
"""
import os
import sys
import argparse
from PIL import ImageFont, Image

try:
    import numpy as np
    _HAS_NP = True
except ImportError:
    _HAS_NP = False

MIN_INK = 4
TEST_SIZE = 40

# macOS 系统中文候选字库（按风格偏好排序：宋体 → 黑体 → 通用）
CANDIDATES = [
    '/System/Library/Fonts/Supplemental/Songti.ttc',      # 宋体（注意 index=0 缺「霑」）
    '/System/Library/Fonts/Hiragino Sans GB.ttc',         # 冬青黑体简
    '/System/Library/Fonts/STHeiti Medium.ttc',          # 华文黑体
    '/System/Library/Fonts/Supplemental/Arial Unicode.ttf',
]


def ink(font, ch):
    """返回该字形的墨迹像素数；缺字返回 0。"""
    try:
        m = font.getmask(ch)
    except Exception:
        return 0
    if _HAS_NP:
        try:
            return int((np.asarray(m, dtype=np.uint8) > 40).sum())
        except Exception:
            pass
    bb = m.getbbox()
    return 0 if bb is None else max(1, (bb[2] - bb[0]) * (bb[3] - bb[1]))


def missing_chars(font, text):
    """返回 text 在该 font 下缺失的字符列表。"""
    miss, seen = [], set()
    for ch in text:
        if ch in seen or ch in '\n\r\t':
            continue
        seen.add(ch)
        if ch.isspace():
            if ch == '\u3000':
                try:
                    w = font.getlength(ch)
                except Exception:
                    w = 0.0
                if w < 10:
                    miss.append(ch)
            continue
        if ink(font, ch) < MIN_INK:
            miss.append(ch)
    return miss


def n_indices(path, size=TEST_SIZE):
    n = 0
    while n < 24:
        try:
            ImageFont.truetype(path, size, index=n)
            n += 1
        except Exception:
            break
    return n


def probe_all(text, size=TEST_SIZE, candidates=None, quiet=False):
    """遍历候选字库全部索引，返回可用组合 [(path, index), ...]。"""
    cands = candidates or CANDIDATES
    ok = []
    for path in cands:
        if not os.path.exists(path):
            continue
        for idx in range(n_indices(path, size)):
            try:
                f = ImageFont.truetype(path, size, index=idx)
            except Exception:
                continue
            miss = missing_chars(f, text)
            name = '%s#%d' % (os.path.basename(path), idx)
            if miss:
                if not quiet:
                    print('  %-28s 缺 %d 字: %s' % (name, len(miss), ''.join(miss)))
            else:
                if not quiet:
                    print('  %-28s 全部 %d 个唯一字符可用 OK' % (name, len(set(text))))
                ok.append((path, idx))
    return ok


def pick_font(text, size=TEST_SIZE, candidates=None):
    """挑第一个可用字库，返回 (path, index)。全不可用则抛异常。"""
    ok = probe_all(text, size, candidates)
    if not ok:
        raise RuntimeError('没有任何候选字库覆盖全部字符：%r' % sorted(set(text)))
    return ok[0]


def ensure_font(text, size, tag='', candidates=None):
    """加载并校验字库：缺字直接抛异常，绝不静默放过。返回 ImageFont。"""
    path, idx = pick_font(text, size, candidates)
    f = ImageFont.truetype(path, size, index=idx)
    miss = missing_chars(f, text)
    if miss:
        raise RuntimeError('[%s @%dpx] 字库缺字：%s —— 请更换字库'
                           % (tag, size, '、'.join('%s(U+%04X)' % (c, ord(c)) for c in miss)))
    if not quiet_print():
        print('  [字体校验] %s @%dpx -> %s#%d，无缺字 OK' % (tag, size, os.path.basename(path), idx))
    return f


def quiet_print():
    return getattr(probe_all, '_quiet', False)


def main():
    ap = argparse.ArgumentParser(description='MTV 字库缺字检测')
    ap.add_argument('--text', help='待检文字')
    ap.add_argument('--file', help='待检文字文件（utf-8）')
    ap.add_argument('--size', type=int, default=TEST_SIZE)
    ap.add_argument('--font', help='只检这一个字库路径')
    ap.add_argument('--index', type=int, default=None, help='配合 --font 指定索引')
    args = ap.parse_args()

    if args.text:
        text = args.text
    elif args.file:
        with open(args.file, encoding='utf-8') as fp:
            text = ''.join(p.strip() for p in fp.read().split('\n') if p.strip())
    else:
        ap.error('需要 --text 或 --file')

    print('=== 待检文字（%d 个唯一字符）===' % len(set(text)))
    if args.font:
        idxs = [args.index] if args.index is not None else range(n_indices(args.font, args.size))
        ok = []
        for idx in idxs:
            try:
                f = ImageFont.truetype(args.font, args.size, index=idx)
            except Exception as e:
                print('  %s 无法加载: %s' % (args.font, e)); continue
            miss = missing_chars(f, text)
            print('  %s#%d  缺 %d 字 %s'
                  % (os.path.basename(args.font), idx, len(miss), ''.join(miss) or 'OK'))
            if not miss:
                ok.append((args.font, idx))
        sys.exit(0 if ok else 1)

    ok = probe_all(text, args.size)
    print()
    if ok:
        print('推荐：%s  index=%d' % (ok[0][0], ok[0][1]))
        f = ImageFont.truetype(ok[0][0], args.size, index=ok[0][1])
        print('抽查墨迹：%s' % {c: ink(f, c) for c in ['霑', '星'] if not c.isspace()})
    else:
        print('没有任何字库可用！')
        sys.exit(1)


if __name__ == '__main__':
    main()
