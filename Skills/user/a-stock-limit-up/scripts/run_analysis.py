#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
涨停板分析主运行脚本

支持：
1. 工作日：获取真实涨停数据
2. 自动保存到JSON数据库
注意：非交易日（周末/节假日）不进行分析
"""

import os
import sys
import argparse
from datetime import datetime, timedelta

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fetch_limit_up import fetch_limit_up_data
from objective_score import analyze_limit_up, rank_stocks
from generate_report import generate_markdown_report
from limit_up_db import LimitUpDB
from top_stock_tracker import run_tracking


def save_to_db(stocks: list, today_str: str, db, analysis=None, dry_run: bool = False):
    """
    保存今日涨停数据到数据库，并补充昨日涨停的次日跟踪数据
    同时保存今日评分最高的股票信息（供明日跟踪使用）
    """
    if not stocks:
        return

    if dry_run:
        print(f"[DB] 演示模式，仅打印不保存")
        print(f"[DB] 应保存 {today_str} 的 {len(stocks)} 只涨停数据")
        return

    # 1. 保存今日涨停原始数据
    raw_stocks = []
    for s in stocks:
        raw = {
            'code': s.get('code', ''),
            'name': s.get('name', ''),
            'change_pct': s.get('change_pct', 0),
            'turnover': s.get('turnover', 0),
            'sealed_amount': s.get('sealed_amount', 0),
            'sealed_ratio': s.get('sealed_ratio', 0),
            'float_cap_yi': s.get('float_cap_yi', 0),
            'is_chip': s.get('is_chip', False),
            'open_gap': s.get('open_gap', 0),
            'can_buy': s.get('can_buy', True),
            'prev_close': s.get('prev_close', 0),
            'open_price': s.get('open', s.get('open_price', 0)),
            'current_price': s.get('current_price', 0),
        }
        raw_stocks.append(raw)

    # 1.1 保存评分最高的股票信息
    top_stock_info = None
    if analysis:
        # 优先取主板最高分，如果主板为空则取科创板
        all_scored = analysis.get('normal_stocks', []) + analysis.get('chip_stocks', [])
        if all_scored:
            best = all_scored[0]  # 已按分数降序排列
            top_stock_info = {
                'code': best.get('code', ''),
                'name': best.get('name', ''),
                'change_pct': best.get('change_pct', 0),
                'score': best.get('总分', 0),
                'grade': best.get('等级', '?'),
                'is_chip': best.get('is_chip', False),
            }

    db.save_day(today_str, raw_stocks, top_stock=top_stock_info)
    print(f"[DB] [OK] 已保存 {today_str} 的 {len(raw_stocks)} 只涨停原始数据")
    if top_stock_info:
        print(f"[DB] [OK] 最高分股票: {top_stock_info['name']}({top_stock_info['code']}) "
              f"{top_stock_info['score']}分 {top_stock_info['grade']}级")

    # 2. 尝试为昨天添加跟踪数据
    yesterday = (datetime.strptime(today_str, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
    yesterday_data = db.get_day(yesterday)

    if yesterday_data:
        yesterday_stocks = yesterday_data.get('stocks', [])
        if yesterday_stocks:
            print(f"[DB] 为昨天({yesterday})的 {len(yesterday_stocks)} 只涨停股添加今日跟踪...")
            followup_stocks = []

            for y_stock in yesterday_stocks:
                y_code = y_stock.get('code', '')
                y_prev_close = y_stock.get('prev_close', 0)

                today_stock = next((s for s in raw_stocks if s['code'] == y_code), None)

                if today_stock:
                    today_open = today_stock.get('open_price', 0)
                    today_close = today_stock.get('current_price', 0)
                    today_pct = today_stock.get('change_pct', 0)
                else:
                    today_open = 0
                    today_close = 0
                    today_pct = 0

                if y_prev_close > 0 and today_open > 0:
                    open_profit = (today_open - y_prev_close) / y_prev_close * 100
                    close_profit = (today_close - y_prev_close) / y_prev_close * 100 if today_close > 0 else 0
                    can_buy = y_stock.get('can_buy', True)
                else:
                    open_profit = 0
                    close_profit = 0
                    can_buy = False

                followup_stocks.append({
                    'code': y_code,
                    'name': y_stock.get('name', ''),
                    'prev_close': y_prev_close,
                    'next_open': today_open,
                    'next_close': today_close,
                    'next_pct': today_pct,
                    'open_profit': open_profit,
                    'close_profit': close_profit,
                    'can_buy': can_buy,
                })

            db.add_follow_up(yesterday, today_str, followup_stocks)

            can_buy_count = sum(1 for s in followup_stocks if s['can_buy'])
            open_profitable = sum(1 for s in followup_stocks if s['open_profit'] > 0)
            close_profitable = sum(1 for s in followup_stocks if s['close_profit'] > 0)
            print(f"[DB]   可买入 {can_buy_count} 只，开盘盈利 {open_profitable} 只，收盘盈利 {close_profitable} 只")

            for s in followup_stocks:
                tag = "[WIN]" if s['open_profit'] > 0 else "[LOSE]"
                ctag = "[WIN]" if s['close_profit'] > 0 else "[LOSE]"
                print(f"[DB]   {s['code']} {s['name']}: 开盘{s['open_profit']:+.2f}%{tag} 收盘{s['close_profit']:+.2f}%{ctag}")
    else:
        print(f"[DB] 无昨天({yesterday})的涨停数据，跳过跟踪")


def main():
    import argparse
    parser = argparse.ArgumentParser(description='A股涨停板复盘分析')
    parser.add_argument('--no-db', action='store_true', help='不保存到数据库')
    parser.add_argument('--dry-run', action='store_true', help='仅演示，不保存')
    parser.add_argument('--db-stats', action='store_true', help='显示数据库统计')
    parser.add_argument('--db-analyze', action='store_true', help='显示胜率分析')
    args = parser.parse_args()

    if args.db_stats or args.db_analyze:
        db = LimitUpDB()
        if args.db_stats:
            stats = db.get_stats()
            print("="*60)
            print("涨停数据库统计")
            print("="*60)
            print(f"数据库路径: {stats['db_path']}")
            print(f"总交易日数: {stats['total_days']}")
            print(f"总涨停股数: {stats['total_stocks']}")
            print(f"已跟踪数据: {stats['days_with_followup']} 天")
            print(f"数据范围: {stats['first_date']} ~ {stats['last_date']}")
            print()
            for d in db.get_all_days():
                day = db.get_day(d)
                count = day.get("total_count", 0)
                tag = "[TRACKED]" if day.get("followup") else ""
                print(f"  {d}: {count}只涨停 {tag}")
        if args.db_analyze:
            db = LimitUpDB()
            results = db.analyze_win_rate(min_sample=2)
            print("="*60)
            print("涨停胜率分析")
            print("="*60)
            print(results["conclusion"])
        return

    print("="*70)
    print("A股涨停板复盘分析")
    print("="*70)

    today = datetime.now()
    weekday = today.weekday()
    is_trading_day = weekday < 5
    today_str = today.strftime("%Y-%m-%d")

    print(f"\n日期: {today_str} {today.strftime('%A')}")

    if is_trading_day:
        print("状态: 交易日，获取真实数据...")
        stocks = fetch_limit_up_data(first_limit_only=True)
    else:
        print("\n今日非交易日，不进行分析（周末/节假日无交易数据）")
        print("="*70)
        return None

    if not stocks:
        print("\n没有涨停数据")
        return

    print(f"\n共获取 {len(stocks)} 只涨停股")

    print("\n正在进行客观评分...")
    analysis = analyze_limit_up(stocks)

    # 保存到数据库
    if not args.no_db:
        db = LimitUpDB()
        save_to_db(stocks, today_str, db, analysis=analysis, dry_run=args.dry_run)

        # 跟踪前一日最高分股票的今日表现
        if not args.dry_run:
            try:
                xlsx_path = os.path.expanduser('~/ClawData/WorkBuddy/top-stock-tracking.xlsx')
                run_tracking(today_str, db, xlsx_path=xlsx_path)
            except Exception as e:
                print(f"[跟踪] 跟踪过程出错: {e}")

    # 显示结果
    print("\n" + "="*70)
    print("分析结果")
    print("="*70)

    print(f"\n平均评分: {analysis['avg_score']:.1f}分")
    print(f"S级: {len(analysis['s_class'])} 只")
    print(f"A级: {len(analysis['a_class'])} 只")
    print(f"B级: {len(analysis['b_class'])} 只")
    print(f"C级: {len(analysis['c_class'])} 只")
    print(f"D级: {len(analysis['d_class'])} 只")

    print("\n" + "-"*70)
    print("评分TOP10（主板）")
    print("-"*70)
    print(f"{'排名':<4} {'代码':<8} {'名称':<10} {'涨停':<8} {'换手':<8} {'封单亿':<10} {'市值亿':<10} {'评分':<6} {'等级':<4} {'仓位'}")
    print("-"*70)

    for s in analysis['normal_stocks'][:10]:
        sealed = s.get('sealed_amount', 0) / 1e8
        cap = s.get('float_cap_yi', 0)
        pos = s.get('仓位建议', '-')
        print(f"{s['排名']:<4} {s['code']:<8} {s['name']:<10} "
              f"{s['change_pct']:>+6.1f}% {s['turnover']:>6.1f}% "
              f"{sealed:>8.2f}亿 {cap:>8.1f}亿 "
              f"{s['总分']:>5.0f}  {s['等级']:<4} {pos}")

    output_dir = os.path.expanduser('~/ClawData/WorkBuddy')
    os.makedirs(output_dir, exist_ok=True)
    report_path = os.path.join(output_dir, f'limit-up-report-{today_str}.md')

    print(f"\n正在生成报告...")
    report = generate_markdown_report(analysis, report_path)

    print(f"\n报告已保存: {report_path}")
    print("\n" + "="*70)
    print("分析完成!")
    print("="*70)

    return analysis


if __name__ == '__main__':
    main()
