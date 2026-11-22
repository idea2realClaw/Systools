#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
高光时刻记录器 —— 把"成功做成一件事"的过程追加到 memory<YYYYMMDD>.MD

用法示例：
    python log_highlight.py --title "打通 CI 自动发版" \
        --tags "BookReader,CI" \
        --goal "手动构建太慢" \
        --process "确认触发条件|对齐版本号|打 tag 推送|CI 自动建 Release" \
        --breakthrough "工作流已内置 action-gh-release，无需 gh 登录" \
        --result "Release v1.1.9 自动生成，附件含 APK" \
        --reusable "发版三步：改版本号 → 打 tag → push --tags"

仅追加，绝不覆盖已有内容。
"""

import argparse
import datetime
import os
import sys
from pathlib import Path

HEADER_TMPL = "# 高光时刻 · {date_human}\n\n> 只记成功做成的事，重点写「怎么做成的」。追加写，不覆盖。\n"


def resolve_memory_dir(explicit=None):
    """定位记忆目录：显式指定 > 环境变量 > 向上查找 .workbuddy/memory > 在 cwd 下创建。"""
    if explicit:
        p = Path(explicit).expanduser()
        p.mkdir(parents=True, exist_ok=True)
        return p

    env = os.environ.get("WB_MEMORY_DIR")
    if env:
        p = Path(env).expanduser()
        if p.is_dir():
            return p

    cur = Path.cwd().resolve()
    for d in [cur] + list(cur.parents):
        cand = d / ".workbuddy" / "memory"
        if cand.is_dir():
            return cand

    fallback = cur / ".workbuddy" / "memory"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def parse_date(s):
    """接受 YYYYMMDD / YYYY-MM-DD；缺省为今天。"""
    if not s:
        return datetime.date.today()
    s = s.strip().replace("-", "").replace("/", "")
    if len(s) != 8 or not s.isdigit():
        raise ValueError("日期格式应为 YYYYMMDD，例如 20260731")
    return datetime.date(int(s[:4]), int(s[4:6]), int(s[6:8]))


def highlight_path(mem_dir, day):
    """文件名规则：memory + 8位日期 + .MD（大写扩展名，不带连字符）。"""
    return Path(mem_dir) / "memory{}.MD".format(day.strftime("%Y%m%d"))


def build_entry(args, now):
    lines = []
    lines.append("## [{}] {}".format(now.strftime("%H:%M"), args.title.strip()))
    lines.append("")

    if args.tags:
        tags = [t.strip() for t in args.tags.replace("，", ",").split(",") if t.strip()]
        if tags:
            lines.append("**标签**：" + " ".join("#" + t for t in tags))
            lines.append("")

    if args.goal:
        lines.append("- **目标**：{}".format(args.goal.strip()))

    if args.process:
        steps = [s.strip() for s in args.process.split("|") if s.strip()]
        if steps:
            lines.append("- **过程**：")
            for i, step in enumerate(steps, 1):
                lines.append("  {}. {}".format(i, step))

    if args.breakthrough:
        lines.append("- **关键突破**：{}".format(args.breakthrough.strip()))
    if args.result:
        lines.append("- **结果**：{}".format(args.result.strip()))
    if args.reusable:
        lines.append("- **可复用**：{}".format(args.reusable.strip()))

    if args.body:
        lines.append("")
        lines.append(args.body.rstrip())

    lines.append("")
    return "\n".join(lines) + "\n"


def list_recent(mem_dir, n):
    files = sorted(
        [p for p in Path(mem_dir).glob("memory*.MD") if p.stem[6:].isdigit()],
        key=lambda p: p.stem,
        reverse=True,
    )
    if not files:
        print("[高光] 目录 {} 下暂无高光文件。".format(mem_dir))
        return
    print("[高光] 最近 {} 个高光文件（目录：{}）".format(min(n, len(files)), mem_dir))
    for p in files[:n]:
        try:
            text = p.read_text(encoding="utf-8")
        except Exception:
            text = ""
        count = sum(1 for ln in text.splitlines() if ln.startswith("## "))
        print("  - {}  （{} 条）".format(p.name, count))


def main():
    ap = argparse.ArgumentParser(
        description="把成功做成一件事的过程记录到 memory<YYYYMMDD>.MD（仅追加）"
    )
    ap.add_argument("--title", help="一句话结论式标题（写入时必填）")
    ap.add_argument("--goal", help="目标 / 背景")
    ap.add_argument("--process", help="过程步骤，用 | 分隔，自动转有序列表")
    ap.add_argument("--breakthrough", help="关键突破：为什么之前不行、改了哪一下才行")
    ap.add_argument("--result", help="结果与验证证据")
    ap.add_argument("--reusable", help="可复用要点")
    ap.add_argument("--tags", help="逗号分隔标签，自动加 #")
    ap.add_argument("--body", help="自由 Markdown 正文，追加在结构化字段之后")
    ap.add_argument("--date", help="补记日期 YYYYMMDD，缺省为今天")
    ap.add_argument("--dir", dest="mem_dir", help="记忆目录，缺省自动查找 .workbuddy/memory")
    ap.add_argument("--show", action="store_true", help="写入后打印当日文件全文")
    ap.add_argument("--recent", type=int, metavar="N", help="仅列出最近 N 个高光文件")
    args = ap.parse_args()

    mem_dir = resolve_memory_dir(args.mem_dir)

    if args.recent:
        list_recent(mem_dir, args.recent)
        return 0

    if not args.title:
        ap.error("写入高光需要 --title（或用 --recent N 仅查看）")

    try:
        day = parse_date(args.date)
    except ValueError as ex:
        print("[高光] 错误：{}".format(ex), file=sys.stderr)
        return 2

    path = highlight_path(mem_dir, day)
    now = datetime.datetime.now()
    entry = build_entry(args, now)

    is_new = not path.exists()
    if is_new:
        path.write_text(
            HEADER_TMPL.format(date_human=day.strftime("%Y-%m-%d")) + "\n",
            encoding="utf-8",
        )
    else:
        old = path.read_text(encoding="utf-8")
        if args.title.strip() in old:
            print("[高光] 提示：当日已存在同名标题，仍按追加处理（不覆盖历史）。")
        if not old.endswith("\n"):
            with path.open("a", encoding="utf-8") as f:
                f.write("\n")

    # 追加写：绝不覆盖
    with path.open("a", encoding="utf-8") as f:
        f.write(entry)

    print("[高光] {} 已写入：{}".format("新建并" if is_new else "追加到", path))
    print("[高光] 标题：{}".format(args.title.strip()))

    if args.show:
        print("-" * 60)
        print(path.read_text(encoding="utf-8"))

    return 0


if __name__ == "__main__":
    sys.exit(main())
