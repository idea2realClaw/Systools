#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
disk_scan.py —— 快速磁盘空间扫描工具

功能:
  1. 快速扫描指定磁盘/目录(多线程并行, 跳过符号链接与无权限项)
  2. 剪枝扫描: 目录"本级文件"低于阈值(默认 1G)时不再深入其子目录, 只深挖大目录
  3. 找出占用空间最大的前 N 个目录(默认 Top 5), 按占用从大到小排序
  4. 对每个大目录, 再列出其中占用最大的前 N 个子目录
  5. 扫描过程中每 N 秒输出一次当前 Top 排名快照(流式输出, 10s 内可见部分结果)

用法:
    python disk_scan.py D:/                 # 扫描 D 盘: 低于 1G 的目录自动剪枝
    python disk_scan.py D:/ --prune 500M    # 剪枝阈值改为 500M
    python disk_scan.py D:/ --prune 0       # 关闭剪枝: 完整扫描所有目录
    python disk_scan.py D:/ --force-depth 3 # 前 3 层强制展开, 从第 3 层起才剪枝
    python disk_scan.py D:/ --file-size 500M --file-top 10   # 列出 D 盘最大的 10 个大文件
    python disk_scan.py C:/Users --top 10   # 只看 Top 10
    python disk_scan.py D:/ --sub 8         # 每个大目录下列 Top 8 个子目录
    python disk_scan.py D:/ --threads 32    # 指定并行线程数
    python disk_scan.py D:/ --deep          # 全局模式: 全盘占用最大的 Top-N 目录(不限于直接子目录)
    python disk_scan.py D:/ --interval 3    # 扫描过程中每 3 秒输出一次当前 Top 排名快照

说明:
  剪枝按"本级文件大小"判断(目录里直接放的文件), 低于阈值的目录不进入其子目录;
  因此"本级很小但深层藏大文件"的目录可能被跳过, 报告数值对剪枝过的分支是近似值。
  增大 --force-depth 或 --prune 0 可提高准确性, 代价是更慢。
  大文件列表同样受剪枝影响: 被剪枝目录内的文件不会被记录, 如需完整大文件列表请 --prune 0。
"""

import argparse
import os
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from threading import Lock, Thread

PARALLEL_DEPTH = 4          # 该深度以内并行提交子目录任务
MAX_DEPTH = 512             # 递归深度硬上限, 防止链接循环导致失控
SIZE_UNITS = ("B", "KB", "MB", "GB", "TB", "PB")


def human_size(n):
    """字节数 -> 人类可读大小, 如 456.7 GB"""
    f = float(n)
    for u in SIZE_UNITS:
        if f < 1024.0 or u == SIZE_UNITS[-1]:
            if u == "B":
                return f"{int(f)} B"
            return f"{f:.1f} {u}"
        f /= 1024.0


def parse_size(s):
    """'1G' / '512M' / '1.5T' -> 字节数"""
    s = s.strip().upper().replace(" ", "")
    units = {"B": 1, "K": 1024, "M": 1024 ** 2, "G": 1024 ** 3, "T": 1024 ** 4}
    for u in ("B", "K", "M", "G", "T"):
        if s.endswith(u):
            try:
                return int(float(s[:-1]) * units[u])
            except ValueError:
                raise argparse.ArgumentTypeError(f"无法解析大小: {s}")
    try:
        return int(s)
    except ValueError:
        raise argparse.ArgumentTypeError(f"无法解析大小: {s}")


def disp_width(s):
    """按终端显示宽度计算字符串长度(中文字符按 2 格)"""
    return sum(2 if ord(c) > 0x2E7F else 1 for c in s)


def pad(s, width):
    """用空格补齐到指定显示宽度"""
    return s + " " * max(0, width - disp_width(s))


def aggregate(sizes, children):
    """按目录树把'本级大小'归约为'完整大小'(纯内存, 毫秒级)"""
    full = {}

    def dfs(p):
        if p in full:
            return full[p]
        t = sizes.get(p, 0)
        for c in children.get(p, []):
            t += dfs(c)
        full[p] = t
        return t

    for p in list(children.keys()) + list(sizes.keys()):
        dfs(p)
    return full


class Scanner:
    """多线程扫描目录树(fire-and-forget: 任务只提交不等待, 不会死锁)

    每个目录任务只统计本级文件大小并记录子目录列表, 然后立即返回;
    全部任务完成后由 aggregate() 一次性归约出每个目录的完整大小。
    """

    def __init__(self, threads, progress=None, prune=1 << 30, force_depth=2, file_min=0):
        self.threads = max(1, threads)
        self.progress = progress            # 可选回调 progress(count, path)
        self.prune = prune                  # 剪枝阈值: 本级文件低于该值不再深入子目录
        self.force_depth = max(0, force_depth)   # 该深度以内的目录强制展开, 不剪枝
        self.file_min = file_min            # 大文件阈值: 只记录占用 >= 该值的文件 (0 = 不记录)
        self._lock = Lock()
        self._sizes = {}                    # path -> 本级字节数
        self._children = {}                 # path -> [直接子目录]
        self._count = 0                     # 已统计的目录数
        self._pending = 0                   # 进行中的任务数
        self._files = 0                     # 已统计文件数
        self._errors = 0                    # 不可访问项数
        self._pruned = 0                    # 被剪枝(未深入)的目录数
        self._big_files = []                # [(size, path)] 占用 >= file_min 的文件
        self._full = {}                     # 扫描完成后的完整大小表
        self._total = 0                     # 根目录总占用

    def scan(self, root):
        """扫描 root; 完成后 self._full / self._total 可用"""
        sys.setrecursionlimit(max(10000, sys.getrecursionlimit()))
        if self.threads > 1:
            ex = ThreadPoolExecutor(max_workers=self.threads)
            self._kick(ex, root, 0)
            self._wait_idle()           # 等所有任务完成(任务从不阻塞等待, 故无死锁)
            ex.shutdown(wait=False)
        else:
            self._kick(None, root, 0)
            self._wait_idle()
        with self._lock:
            sizes, children = dict(self._sizes), dict(self._children)
        self._full = aggregate(sizes, children)
        self._total = self._full.get(root, 0)
        return self._total

    def _wait_idle(self):
        """等待所有已提交任务完成(pending 归零)"""
        while True:
            with self._lock:
                if self._pending == 0:
                    return
            time.sleep(0.01)

    def _kick(self, ex, path, depth):
        """提交一个目录任务: 先计数, 再入池或同步执行"""
        with self._lock:
            self._pending += 1
        try:
            if ex is not None:
                ex.submit(self._task, ex, path, depth)
            else:
                self._task(None, path, depth)
        except Exception:
            with self._lock:
                self._pending -= 1
                self._errors += 1

    def _task(self, ex, path, depth):
        try:
            try:
                entries = list(os.scandir(path))
            except OSError:
                with self._lock:
                    self._errors += 1
                return

            direct = 0
            subdirs = []
            nfiles = 0
            for e in entries:
                try:
                    if e.is_symlink():          # 跳过符号链接/联接点
                        continue
                    if e.is_dir(follow_symlinks=False):
                        subdirs.append(e.path)
                    else:
                        fsize = e.stat(follow_symlinks=False).st_size
                        direct += fsize
                        nfiles += 1
                        if self.file_min > 0 and fsize >= self.file_min:
                            with self._lock:
                                self._big_files.append((fsize, e.path))
                except OSError:
                    self._errors += 1

            with self._lock:
                self._sizes[path] = direct
                self._children[path] = subdirs
                self._count += 1
                self._files += nfiles

            # 剪枝: 深度已达标 + 本级文件低于阈值 + 还有子目录 -> 不深入
            if depth >= self.force_depth and self.prune > 0 \
                    and direct < self.prune and subdirs:
                with self._lock:
                    self._pruned += 1
                return

            # 深挖子目录: 浅层并行提交, 深层串行递归
            for s in subdirs:
                if ex is not None and depth < PARALLEL_DEPTH:
                    self._kick(ex, s, depth + 1)
                else:
                    self._task(ex, s, depth + 1)
        except Exception as e:              # pragma: no cover
            with self._lock:
                self._errors += 1
            sys.stderr.write(f"\r[错误] {path}: {e}\n")
            sys.stderr.flush()
        finally:
            with self._lock:
                self._pending -= 1
            if self.progress is not None:
                self.progress(self._count, path)

    # ---- 查询接口 ----
    def snapshot_dirs(self):
        """扫描进行中: 基于已完成部分归约出的 (path, size) 列表(近似值)"""
        with self._lock:
            sizes, children = dict(self._sizes), dict(self._children)
        return list(aggregate(sizes, children).items())

    def dirs(self):
        """扫描完成后: (path, size) 列表, size 为完整(或剪枝近似)大小"""
        return list(self._full.items())

    def count(self):
        return self._count

    def pending(self):
        return self._pending

    def files(self):
        return self._files

    def errors(self):
        return self._errors

    def big_files(self):
        """占用 >= file_min 的文件列表, 按大小降序"""
        with self._lock:
            items = list(self._big_files)
        items.sort(key=lambda x: x[0], reverse=True)
        return items

    def pruned(self):
        return self._pruned

    def total(self):
        return self._total


def make_progress(quiet):
    """返回进度回调; 非交互终端或 --quiet 时返回 None"""
    if quiet or not sys.stderr.isatty():
        return None
    last = [0.0]

    def cb(count, path):
        now = time.monotonic()
        if now - last[0] >= 0.2:
            last[0] = now
            shown = path if len(path) <= 60 else "..." + path[-57:]
            sys.stderr.write(f"\r已统计 {count:,} 个目录 | 当前: {shown}")
            sys.stderr.flush()

    return cb


def select_tops(dirs, root, n, min_size, deep=False):
    """选出要展示的大目录: 默认取 root 的直接子目录; --deep 时取全盘任意目录"""
    root_c = os.path.normcase(root)
    if deep:
        cands = [d for d in dirs if os.path.normcase(d[0]) != root_c and d[1] >= min_size]
    else:
        cands = [d for d in dirs
                 if os.path.normcase(os.path.dirname(d[0])) == root_c and d[1] >= min_size]
    cands.sort(key=lambda d: d[1], reverse=True)
    return cands[:n]


def build_children(dirs):
    """父目录 -> 其直接子目录(按占用降序)"""
    children = defaultdict(list)
    for p, s in dirs:
        parent = os.path.dirname(p)
        if os.path.normcase(parent) != os.path.normcase(p):   # 排除根目录自身
            children[parent].append((p, s))
    for k in children:
        children[k].sort(key=lambda x: x[1], reverse=True)
    return children


def rank_block(tops, children, sub, total=None):
    """打印 Top 目录排名; total 非空时附带占总量百分比"""
    pw = max(disp_width(p) for p, _ in tops)
    for i, (p, s) in enumerate(tops, 1):
        pct = f"  {100.0 * s / total:>6.1f}%" if total else ""
        print(f"{i:>3}. {pad(p, pw)}  {human_size(s):>10}{pct}")
        subs = children.get(p, [])
        if subs and sub > 0:
            shown = subs[:sub]
            sw = max(disp_width(x[0]) for x in shown)
            for sp, ss in shown:
                spct = f"  {100.0 * ss / s:>6.1f}%" if total else ""
                print(f"     └─ {pad(sp, sw)}  {human_size(ss):>10}{spct}")
        print()


def snapshot(scanner, args, root, elapsed):
    """扫描进行中: 输出截至当前的 Top 排名(部分结果, 扫描仍在继续)"""
    dirs = scanner.snapshot_dirs()
    tops = select_tops(dirs, root, args.top, args.min_size, deep=args.deep)
    print(f"\n[进度 @ {elapsed:.1f}s] 已统计 {scanner.count():,} 个目录 / {scanner.files():,} 个文件"
          + (f" / 进行中 {scanner.pending():,}" if scanner.pending() else "")
          + (f", 已跳过 {scanner.pruned():,} 个低于阈值的小目录" if scanner.pruned() else "")
          + " — 当前 Top (近似值, 扫描仍在进行):")
    if not tops:
        print("   (尚无符合条件的目录)")
        return
    rank_block(tops, build_children(dirs), args.sub)


def print_report(root, total, dirs, files, errors, args, dt, pruned=0, big_files=None):
    tops = select_tops(dirs, root, args.top, args.min_size, deep=args.deep)

    print(f"\n扫描完成: 共 {len(dirs):,} 个目录, {files:,} 个文件, 耗时 {dt:.1f}s"
          + (f", {errors:,} 个项不可访问" if errors else "")
          + (f", 跳过 {pruned:,} 个低于阈值的小目录" if pruned else ""))
    print(f"总占用: {human_size(total)} ({total:,} 字节)")
    if pruned:
        print("注: 被跳过目录的子孙未计入父目录大小, 数值为近似值; 调小 --prune 可更准确。")
    print()

    if not tops:
        print("没有符合条件的目录。")
        return

    label = "全盘占用最大的目录" if args.deep else \
        f"占用最大的前 {len(tops)} 个目录 ({root} 的直接子目录)"
    print(f"── {label} ─{'─' * 42}")
    print()

    rank_block(tops, build_children(dirs), args.sub, total)

    if big_files:
        shown = big_files[:args.file_top]
        print(f"── 最大的 {len(shown)} 个大文件 (≥ {human_size(args.file_size)}) ─{'─' * 30}")
        print()
        fw = max(disp_width(p) for _, p in shown)
        for i, (fs, fp) in enumerate(shown, 1):
            fsize_pct = f"  {100.0 * fs / total:>6.1f}%" if total else ""
            print(f"{i:>3}. {pad(fp, fw)}  {human_size(fs):>10}{fsize_pct}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description="快速扫描磁盘/目录: 找出占用空间最大的 Top-N 目录, 并列出其中最大的子目录",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("path", help="要扫描的磁盘或目录, 如 D:\\ 或 C:\\Users")
    parser.add_argument("--top", type=int, default=5, help="列出占用最大的前 N 个目录")
    parser.add_argument("--sub", type=int, default=5, help="每个大目录下再列出前 N 个子目录")
    parser.add_argument("--threads", type=int, default=0, help="并行线程数 (0 = 自动)")
    parser.add_argument("--prune", type=parse_size, default=parse_size("1G"),
                        help="剪枝阈值: 本级文件低于该值的目录不再深入子目录 (0 = 完整扫描)")
    parser.add_argument("--force-depth", type=int, default=2,
                        help="前 N 层目录强制展开, 不剪枝 (越大越准, 越慢)")
    parser.add_argument("--min-size", type=parse_size, default=0,
                        help="只显示占用大于该大小的目录 (默认跟随 --prune)")
    parser.add_argument("--file-size", type=parse_size, default=parse_size("500M"),
                        help="大文件阈值: 列出占用 >= 该值的文件 (0 = 不显示)")
    parser.add_argument("--file-top", type=int, default=10, help="列出最大的前 N 个大文件")
    parser.add_argument("--deep", action="store_true",
                        help="全局模式: 全盘占用最大的 Top-N 目录(不限于直接子目录)")
    parser.add_argument("--quiet", action="store_true", help="不显示扫描进度")
    parser.add_argument("--interval", type=float, default=3.0,
                        help="扫描过程中每隔 N 秒输出一次当前 Top 排名快照 (0 = 关闭流式输出)")
    args = parser.parse_args()

    if args.min_size == 0:
        args.min_size = args.prune   # 不单独指定时, 展示下限跟随剪枝阈值

    if args.file_size > 0 and args.file_top <= 0:
        parser.error("--file-top 必须大于 0")

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    root = os.path.abspath(args.path)
    if not os.path.exists(root):
        print(f"错误: 路径不存在: {root}", file=sys.stderr)
        sys.exit(1)
    if not os.path.isdir(root):
        print(f"错误: 不是目录: {root}", file=sys.stderr)
        sys.exit(1)

    threads = args.threads or min(16, (os.cpu_count() or 4) + 4)
    print(f"正在扫描: {root}  (线程: {threads})")
    if args.prune > 0:
        print(f"剪枝: 本级文件低于 {human_size(args.prune)} 的目录不再深入其子目录"
              + (f"; 前 {args.force_depth} 层强制展开" if args.force_depth else ""))
    else:
        print("剪枝: 关闭(完整扫描)")

    scanner = Scanner(threads, make_progress(args.quiet),
                      prune=args.prune, force_depth=args.force_depth,
                      file_min=args.file_size)
    t0 = time.perf_counter()
    error = []

    def run_scan():
        try:
            scanner.scan(root)
        except Exception as e:          # pragma: no cover
            error.append(e)

    worker = Thread(target=run_scan, daemon=True)
    worker.start()
    try:
        if args.interval > 0:
            while worker.is_alive():
                worker.join(timeout=args.interval)
                if worker.is_alive():
                    snapshot(scanner, args, root, time.perf_counter() - t0)
        worker.join()
    except KeyboardInterrupt:
        sys.stderr.write("\n扫描被中断。\n")
        os._exit(1)
    if error:
        print(f"扫描出错: {error[0]}.", file=sys.stderr)
        sys.exit(1)
    total = scanner.total()
    dt = time.perf_counter() - t0

    if sys.stderr.isatty():
        sys.stderr.write("\r" + " " * 100 + "\r")
        sys.stderr.flush()

    print_report(root, total, scanner.dirs(), scanner.files(), scanner.errors(), args, dt,
                 pruned=scanner.pruned(), big_files=scanner.big_files())


if __name__ == "__main__":
    main()
