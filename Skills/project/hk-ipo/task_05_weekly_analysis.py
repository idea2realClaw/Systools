#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
任务05：下周港股打新完整策略分析（终极任务）
=============================================
功能：
  - 自动执行任务01→02→03→04的完整流程
  - 搜索并录入下周新股数据（通过AI辅助或手动录入）
  - 输出本周打新策略HTML报告

这是AI每周调用的主入口，执行时会：
  1. 打印今日日期
  2. 列出下周所有港股新股
  3. 显示实时孖展数据（含距截止剩余时间）
  4. 预测截止倍数
  5. 凯利公式计算最优仓位
  6. 输出分股票的申购手数和期望收益

使用方法：
    python task_05_weekly_analysis.py
    python task_05_weekly_analysis.py --capital 100000 --leverage 5
    python task_05_weekly_analysis.py --update-only  # 仅更新孖展数据

AI调用此任务时，应先更新以下两个文件中的数据：
  - task_01_fetch_ipo_list.py 中的 get_manual_ipo_data()
  - task_02_fetch_margin_data.py 中的 MANUAL_MARGIN_DATA
"""

import json
import sys
import os
import argparse
import subprocess
from datetime import datetime, date, timedelta
from pathlib import Path


# ─── 配置 ─────────────────────────────────────────────────────────────────────

SKILL_DIR = Path(__file__).parent
DATA_DIR = SKILL_DIR / "data"
REPORTS_DIR = SKILL_DIR / "reports"

DEFAULT_CAPITAL = 100_000
DEFAULT_LEVERAGE = 5


# ─── 完整流程执行器 ───────────────────────────────────────────────────────────

def run_task(script: str, extra_args: list = None) -> bool:
    """运行子任务脚本"""
    cmd = [sys.executable, str(SKILL_DIR / script)]
    if extra_args:
        cmd.extend(extra_args)
    
    print(f"\n  ▶ 执行：{script}")
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    
    if result.returncode != 0:
        print(f"  ✗ 执行失败")
        if result.stderr:
            print(f"    错误：{result.stderr[:200]}")
        return False
    
    # 只打印关键输出行（避免刷屏）
    for line in result.stdout.strip().split("\n"):
        if any(kw in line for kw in ["✅", "💾", "❌", "⚠️", "✓", "✗", "共", "发现", "保存"]):
            print(f"  {line}")
    
    return True


def print_header():
    """打印标题和日期"""
    now = datetime.now()
    weekdays = ["一", "二", "三", "四", "五", "六", "日"]
    weekday = weekdays[now.weekday()]
    
    print("=" * 70)
    print("  🏮  港股打新周度策略分析")
    print("=" * 70)
    print(f"\n  📅 今日日期：{now.strftime('%Y年%m月%d日')}（星期{weekday}）")
    
    # 计算下周范围
    days_to_monday = (7 - now.weekday()) % 7 or 7
    next_monday = (now + timedelta(days=days_to_monday)).date()
    next_friday = next_monday + timedelta(days=4)
    print(f"  📆 分析范围：下周（{next_monday} ~ {next_friday}）")
    print()


def print_ipo_summary():
    """打印新股列表摘要"""
    ipo_file = DATA_DIR / "ipo_list.json"
    if not ipo_file.exists():
        return
    
    with open(ipo_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    ipo_list = data.get("ipo_list", [])
    if not ipo_list:
        print("  ⚠️  暂无下周新股数据，请更新 task_01_fetch_ipo_list.py")
        return
    
    print("\n  ─── 下周新股列表 ───────────────────────────────────────")
    print(f"  {'公司名称':<12} {'代码':<12} {'发行价':<12} {'入场费':<12} {'上市日'}")
    print("  " + "─" * 60)
    
    for ipo in ipo_list:
        price_str = f"{ipo.get('price_final') or ipo.get('price_high', 0):.2f}"
        lot_cost = ipo.get("lot_cost", 0)
        print(f"  {ipo['name']:<12} {ipo['code']:<12} {price_str:<12} {lot_cost:>8,.0f}港元  {ipo.get('listing_date', '')}")
    print()


def print_margin_summary():
    """打印孖展数据摘要（含距截止时间）"""
    margin_file = DATA_DIR / "margin_data.json"
    if not margin_file.exists():
        return
    
    with open(margin_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    margin_data = data.get("data", {})
    if not margin_data:
        return
    
    now = datetime.now()
    
    print("  ─── 实时孖展数据 ────────────────────────────────────────")
    print(f"  {'股票':<10} {'当前孖展':>8} {'距截止':>10} {'预测截止':>10} {'档位'}")
    print("  " + "─" * 60)
    
    for code, md in margin_data.items():
        name = md.get("name", code)
        current = md.get("current", 0)
        predicted = md.get("predicted_final", current)
        tier = md.get("tier", "")[:12]
        
        # 计算距截止时间
        ipo_end = md.get("ipo_end", "")
        if ipo_end:
            end_dt = datetime.strptime(ipo_end, "%Y-%m-%d")
            end_dt = end_dt.replace(hour=12, minute=0)  # 通常截止时间为中午12点
            delta = end_dt - now
            if delta.total_seconds() > 0:
                days = delta.days
                hours = delta.seconds // 3600
                time_left = f"{days}天{hours}时"
            else:
                time_left = "已截止"
        else:
            time_left = "未知"
        
        print(f"  {name:<10} {current:>8.0f}倍 {time_left:>10} {predicted:>8.0f}倍  {tier}")
    
    print()


def print_kelly_summary():
    """打印凯利策略摘要"""
    kelly_file = DATA_DIR / "kelly_result.json"
    if not kelly_file.exists():
        return
    
    with open(kelly_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    results = data.get("results", [])
    capital = data.get("capital", DEFAULT_CAPITAL)
    leverage = data.get("leverage", DEFAULT_LEVERAGE)
    
    print(f"  ─── 凯利策略建议（{capital:,.0f}港元 + {leverage}倍孖展）───────────")
    print(f"  {'股票':<10} {'评级':>4} {'建议手数':>8} {'期望收益/手':>12} {'仓位':>6} {'操作'}")
    print("  " + "─" * 60)
    
    for r in sorted(results, key=lambda x: x["score"], reverse=True):
        kelly = r["kelly"]
        lots = r["lots"]
        action = "✅ 申购" if kelly["should_participate"] else "❌ 跳过"
        rec_lots = lots.get("recommended_lots", 0)
        exp = f"+{lots.get('net_expected_per_lot',0):,.0f}" if kelly["should_participate"] else "—"
        pos = f"{kelly['final_position_ratio']*100:.0f}%"
        print(f"  {r['name']:<10} {kelly['rating']:>4} {rec_lots:>8}手 {exp:>12} {pos:>6}  {action}")
    
    print()
    
    # 总结
    participate = [r for r in results if r["kelly"]["should_participate"]]
    if participate:
        total_capital_deploy = sum(r["kelly"]["recommended_capital_hkd"] for r in participate)
        print(f"  📊 建议参与：{len(participate)}/{len(results)} 只")
        print(f"  💰 预计本金投入：{total_capital_deploy:,.0f} 港元（占总资金 {total_capital_deploy/capital:.0%}）")


def get_latest_report() -> str:
    """获取最新生成的Markdown报告路径"""
    if not REPORTS_DIR.exists():
        return None
    md_files = sorted(REPORTS_DIR.glob("weekly_report_*.md"), reverse=True)
    return str(md_files[0]) if md_files else None


# ─── 主流程 ───────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="港股打新完整周度分析")
    parser.add_argument("--capital", type=float, default=DEFAULT_CAPITAL)
    parser.add_argument("--leverage", type=float, default=DEFAULT_LEVERAGE)
    parser.add_argument("--update-only", action="store_true", help="仅更新数据，不重新生成报告")
    parser.add_argument("--skip-fetch", action="store_true", help="跳过数据抓取，直接用现有数据计算")
    args = parser.parse_args()
    
    print_header()
    
    # ── 步骤1：获取IPO列表 ──
    print("  【步骤1/4】获取下周新股列表...")
    if not args.skip_fetch:
        run_task("task_01_fetch_ipo_list.py")
    else:
        print("  ⏭️  跳过（使用现有数据）")
    print_ipo_summary()
    
    # ── 步骤2：获取孖展数据 ──
    print("  【步骤2/4】获取孖展实时数据...")
    if not args.skip_fetch:
        run_task("task_02_fetch_margin_data.py")
    else:
        print("  ⏭️  跳过（使用现有数据）")
    print_margin_summary()
    
    if args.update_only:
        print("  ℹ️  仅更新数据模式，跳过策略计算和报告生成")
        return
    
    # ── 步骤3：凯利公式计算 ──
    print("  【步骤3/4】凯利公式策略计算...")
    extra_args = [f"--capital={args.capital}", f"--leverage={args.leverage}"]
    run_task("task_03_kelly_calculator.py", extra_args)
    print_kelly_summary()
    
    # ── 步骤4：生成报告 ──
    print("  【步骤4/4】生成纯文本周报...")
    report_args = []
    run_task("task_04_generate_report.py", report_args)
    
    # ── 完成 ──
    report_path = get_latest_report()
    print("\n" + "=" * 70)
    print("  ✅ 分析完成！")
    if report_path:
        print(f"  📄 Markdown报告：{report_path}")
    print("=" * 70)
    
    return report_path


if __name__ == "__main__":
    main()
