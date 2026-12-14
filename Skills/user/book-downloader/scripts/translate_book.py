#!/usr/bin/env python3
"""
translate_book.py — 英文书批量中译（book-downloader v5.1）

把 epub_extract.py 提取的英文 txt 分段翻译成中文，支持断点续传。
使用 OpenAI 兼容 API（硅基流动 / DeepSeek / OpenAI / 任何兼容端点）。

【重要】翻译产物仅限个人阅读学习，请勿公开发布或再分发（版权风险）。

配置方式（环境变量，不写死 key）：
    export LLM_API_KEY="你的key"
    export LLM_BASE_URL="https://api.siliconflow.cn/v1"   # 或 deepseek/openai
    export LLM_MODEL="Qwen/Qwen3-8B"                       # 按端点可用模型改

用法:
    python3 translate_book.py book_en.txt -o book_zh.txt
    python3 translate_book.py book_en.txt -o book_zh.txt --limit 5   # 先试译5段
    python3 translate_book.py book_en.txt -o book_zh.txt --resume   # 断点续传
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

CONFIG = {
    "api_key": os.environ.get("LLM_API_KEY", ""),
    "base_url": os.environ.get("LLM_BASE_URL", "https://api.siliconflow.cn/v1").rstrip("/"),
    "model": os.environ.get("LLM_MODEL", "Qwen/Qwen3-8B"),
}

SYSTEM_PROMPT = (
    "你是一位专业英中图书译者。把用户给出的英文段落准确、通顺地翻译成中文，"
    "保留原意、语气和专有名词。只输出译文，不要解释、不要加标题、不要输出原文。"
)


def split_chunks(text: str, max_chars: int = 1200) -> list:
    """按段落聚合成分段，尽量不在句中切断。"""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, cur = [], ""
    for p in paras:
        if len(cur) + len(p) + 2 <= max_chars:
            cur += ("\n\n" if cur else "") + p
        else:
            if cur:
                chunks.append(cur)
            # 单段超长则按句号切
            if len(p) > max_chars:
                sentences = re.split(r"(?<=[.!?])\s+", p)
                buf = ""
                for s in sentences:
                    if len(buf) + len(s) + 1 <= max_chars:
                        buf += (" " if buf else "") + s
                    else:
                        if buf:
                            chunks.append(buf)
                        buf = s
                if buf:
                    chunks.append(buf)
                cur = ""
            else:
                cur = p
    if cur:
        chunks.append(cur)
    return chunks


def translate_chunk(text: str, retry: int = 3) -> str:
    if not CONFIG["api_key"]:
        raise RuntimeError(
            "未设置 LLM_API_KEY。请先 export LLM_API_KEY='你的key' 再运行。"
        )
    payload = {
        "model": CONFIG["model"],
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        "temperature": 0.3,
        "stream": False,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        CONFIG["base_url"] + "/chat/completions",
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + CONFIG["api_key"],
        },
    )
    last_err = None
    for attempt in range(retry):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                result = json.loads(resp.read().decode("utf-8"))
            content = result["choices"][0]["message"]["content"].strip()
            # 防御性清理：部分本地端点（LM Studio/直接 qwen3）会把思考过程
            # 混进 content 的 ＜think＞...＜/think＞ 里，必须剔除再输出。
            content = re.sub(r"＜think＞.*?＜/think＞", "", content,
                             flags=re.DOTALL).strip()
            return content
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")[:300]
            last_err = f"HTTP {e.code}: {body}"
            if e.code in (429, 500, 502, 503):
                time.sleep(2 ** attempt * 3)
                continue
            break
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
            time.sleep(2 ** attempt)
    raise RuntimeError(f"翻译失败（重试{retry}次）: {last_err}")


def main():
    ap = argparse.ArgumentParser(description="英文书批量中译（断点续传）")
    ap.add_argument("input", help="英文 txt 文件")
    ap.add_argument("-o", "--output", help="中文输出 txt 路径")
    ap.add_argument("--limit", type=int, default=0, help="只翻译前 N 段（试译用）")
    ap.add_argument("--resume", action="store_true", help="断点续传：跳过已翻译段落")
    ap.add_argument("--chunk-size", type=int, default=1200, help="每段字符数")
    args = ap.parse_args()

    out = args.output or os.path.splitext(args.input)[0] + "_中文.txt"
    text = open(args.input, encoding="utf-8").read()
    chunks = split_chunks(text, args.chunk_size)
    if args.limit:
        chunks = chunks[: args.limit]

    done = []
    if args.resume and os.path.exists(out):
        done = open(out, encoding="utf-8").read().split("\n\n---\n\n")
        print(f"📂 断点续传：已有 {len(done)}/{len(chunks)} 段")

    print(f"📖 共 {len(chunks)} 段待译 | 模型: {CONFIG['model']} | 端点: {CONFIG['base_url']}")
    if not CONFIG["api_key"]:
        print("⚠️  未设置 LLM_API_KEY，无法翻译。请先配置环境变量。")
        sys.exit(1)

    with open(out, "a" if args.resume else "w", encoding="utf-8") as f:
        for i in range(len(done), len(chunks)):
            print(f"  [{i+1}/{len(chunks)}] 翻译中...", end="", flush=True)
            try:
                zh = translate_chunk(chunks[i])
                f.write(("\n\n---\n\n" if i > 0 or (args.resume and done) else "") + zh)
                f.flush()
                print(" ✅")
            except RuntimeError as e:
                print(f" ❌ {e}")
                break
            time.sleep(0.5)  # 限流保护

    print(f"\n✅ 翻译输出: {out}")
    print("   提醒：译文仅限个人阅读，请勿公开传播。")


if __name__ == "__main__":
    main()
