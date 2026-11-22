"""字幕样式：手写体解析、字号随分辨率自适应、生成 drawtext 滤镜链。
字幕要求：视频下方、半透明灰色挡板、手写体、字号随分辨率缩放。
"""
import os
import subprocess

# 手写体候选（按优先级，macOS 自带）
HANDWRITING = ["Bradley Hand", "Snell Roundhand", "Marker Felt",
               "Chalkboard SE", "Comic Sans MS", "SignPainter"]
# 中文回退字体（本机未必有手写体中文字，退而求其次）
CJK = ["Songti SC", "Hiragino Sans GB", "Heiti SC", "STHeiti"]


def resolve_fontsize(height: int) -> int:
    """字号随视频高度自适应（通用公式 max(24, round(height/15))），任意分辨率均适用，如 720p→48、1080p→72、4K→144。"""
    return max(24, round(height / 15))


def has_cjk(text: str) -> bool:
    return any('\u4e00' <= ch <= '\u9fff' for ch in text)


def resolve_font(handwriting: bool = True, text: str = "") -> tuple:
    """返回 (fontfile_path, font_name)。优先手写体；若文本含中文则附加中文字体候选。"""
    cands = list(HANDWRITING) if handwriting else ["Helvetica"]
    if has_cjk(text):
        cands = cands + list(CJK)
    for name in cands:
        try:
            out = subprocess.run(["fc-match", "--format=%{file}", name],
                                capture_output=True, text=True, timeout=20).stdout.strip()
        except Exception:
            out = ""
        if out and os.path.exists(out):
            return out, name
    # 退回默认
    out = subprocess.run(["fc-match", "--format=%{file}"],
                        capture_output=True, text=True, timeout=20).stdout.strip()
    return (out, "default")


def esc_drawtext(s: str) -> str:
    """转义 drawtext 文本中的特殊字符（text 用单引号括，ffmpeg 单引号内转义规则）。"""
    # 反斜杠先双写，确保 drawtext 看到的是单个 \
    s = s.replace("\\", "\\\\")
    # 单引号：ffmpeg 单引号内必须用 '\'' 表示字面单引号（不能用 \'）
    s = s.replace("'", "'\\''")
    # 其余字符在单引号内本是字面；这里保留为 drawtext 层转义（\, \: 等 drawtext 可解析）
    s = s.replace(":", "\\:").replace("[", "\\[").replace("]", "\\]").replace(",", "\\,")
    s = s.replace("\n", " ").replace("\r", " ")
    return s


def _wrap(text: str, max_chars: int = 34):
    """按词折行，返回行列表。"""
    words = text.split()
    lines, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > max_chars:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines


def build_drawtext_chain(lines, width, height, font_path, font_size,
                         margin_bottom=48, box_alpha=0.5):
    """lines: [(start, end, text), ...]
    返回 drawtext 滤镜链字符串（需在 filtergraph 中 [vin]...[vout]）。
    注意：本机 ffmpeg 7.1 的 drawtext 不支持 wrapmode，故在 Python 侧折行。"""
    parts = []
    for (start, end, text) in lines:
        wrapped_pieces = _wrap(text)
        t = "\\N".join(esc_drawtext(p) for p in wrapped_pieces)
        # 白字 + 半透明灰色挡板（0x808080），底部居中
        filt = (
            f"drawtext=enable='between(t,{start:.2f},{end:.2f})'"
            f":fontfile='{font_path}'"
            f":text='{t}'"
            f":fontcolor=0xFFFFFF"
            f":fontsize={font_size}"
            f":box=1:boxcolor=0x808080@{box_alpha:.2f}:boxborderw=14"
            f":line_spacing=4"
            f":x=(w-text_w)/2:y=h-text_h-{margin_bottom}"
        )
        parts.append(filt)
    return ",".join(parts)
