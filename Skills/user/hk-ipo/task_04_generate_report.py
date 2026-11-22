#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
任务04：生成港股打新周报（纯文本 Markdown）
==========================================
功能：
  - 读取凯利计算结果 data/kelly_result.json
  - 生成 Markdown 文本报告（直接输出到终端 + 保存文件）
  - 输出：reports/weekly_report_YYYYMMDD.md

使用方法：
    python task_04_generate_report.py
    python task_04_generate_report.py --no-file    # 仅终端输出，不保存文件
"""

import json
import sys
import argparse
import os
from datetime import datetime
from pathlib import Path


# ─── 配置 ─────────────────────────────────────────────────────────────────────

DATA_DIR = Path(__file__).parent / "data"
REPORTS_DIR = Path(__file__).parent / "reports"
KELLY_RESULT_FILE = DATA_DIR / "kelly_result.json"
MARGIN_DATA_FILE = DATA_DIR / "margin_data.json"

TODAY = datetime.now().strftime("%Y%m%d")
MD_OUTPUT = REPORTS_DIR / f"weekly_report_{TODAY}.md"


# ─── Markdown报告生成 ─────────────────────────────────────────────────────────

def generate_markdown(data: dict, margin_data: dict) -> str:
    """生成Markdown格式报告"""
    results = data["results"]
    capital = data["capital"]
    leverage = data["leverage"]
    
    lines = []
    lines.append(f"# 港股打新周报 - {datetime.now().strftime('%Y年%m月%d日')}")
    lines.append(f"\n> 资金设置：{capital:,.0f} 港元 + {leverage}倍孖展 | 策略：半凯利公式\n")
    
    # 汇总表
    lines.append("## 📊 本周新股汇总\n")
    lines.append("| 股票 | 代码 | 预测孖展 | 综合分 | 评级 | 建议手数 | 期望收益/手 |")
    lines.append("|------|------|---------|------|------|---------|-----------|")
    
    for r in sorted(results, key=lambda x: x["score"], reverse=True):
        kelly = r["kelly"]
        lots = r["lots"]
        action = f"{lots.get('recommended_lots',0)}手" if kelly["should_participate"] else "❌跳过"
        exp = f"+{lots.get('net_expected_per_lot',0):,.0f}" if kelly["should_participate"] else "-"
        lines.append(
            f"| {r['name']} | {r['code']} | {r['predicted_ratio']:.0f}倍 | "
            f"{r['score']}分 | {kelly['rating']} {kelly['stars']} | {action} | {exp} |"
        )
    
    # 各股票详细分析
    lines.append("\n## 📋 详细分析\n")
    
    for r in sorted(results, key=lambda x: x["score"], reverse=True):
        kelly = r["kelly"]
        lots = r["lots"]
        
        lines.append(f"### {'✅' if kelly['should_participate'] else '❌'} {r['name']} ({r['code']})")
        lines.append(f"\n**评级：{kelly['rating']} {kelly['stars']} | 综合得分：{r['score']}分**\n")
        
        # 孖展数据
        md = margin_data.get(r["code"], {})
        lines.append(f"- **预测截止孖展**：{r['predicted_ratio']:.0f}倍（{md.get('tier','')}）")
        lines.append(f"- **孖展趋势**：{md.get('trend','')}")
        
        # 凯利数据
        lines.append(f"- **历史胜率**：{kelly['win_rate']:.0%}（{kelly['tier_label']}档位）")
        lines.append(f"- **盈亏比**：{kelly['odds_ratio']:.2f}:1")
        lines.append(f"- **全凯利**：{kelly['full_kelly']:.1%} → **半凯利**：{kelly['half_kelly']:.1%} → **建议仓位**：{kelly['final_position_ratio']:.1%}")
        
        if kelly["should_participate"]:
            lines.append(f"\n**操作建议（{capital:,.0f}港元 + {leverage}倍孖展）：**")
            lines.append(f"- 本金投入：{kelly['recommended_capital_hkd']:,.0f} 港元")
            lines.append(f"- 总申购资金：{lots.get('total_funds_with_leverage', kelly['total_funds_hkd']):,.0f} 港元")
            lines.append(f"- 建议申购：**{lots.get('recommended_lots',0)} 手**")
            lines.append(f"- 期望收益（每中1手）：约 **+{lots.get('net_expected_per_lot',0):,.0f} 港元**")
            lines.append(f"- 回拨机制：{lots.get('callback_trigger','')}")
            lines.append(f"- 建议孖展：{kelly['recommended_leverage']}倍")
        else:
            lines.append(f"\n> ❌ **建议跳过** - {kelly['tier_label']}，凯利值为负或评分过低")
        
        lines.append("")
    
    # 凯利说明
    lines.append("\n---\n\n## 📐 凯利公式参数（本周）\n")
    lines.append("| 孖展档位 | 胜率 | 平均涨幅 | 盈亏比 | 全凯利 | 半凯利(推荐) |")
    lines.append("|---------|-----|---------|------|------|------------|")
    
    from task_03_kelly_calculator import HISTORICAL_STATS, KellyCalculator
    for key, stats in HISTORICAL_STATS.items():
        b = stats["avg_gain"] / stats["avg_loss"]
        full = KellyCalculator.kelly_fraction(stats["win_rate"], b)
        half = full * 0.5
        lines.append(
            f"| {stats['tier_label']} | {stats['win_rate']:.0%} | "
            f"+{stats['avg_gain']:.0%} | {b:.1f}:1 | {full:.1%} | **{half:.1%}** |"
        )
    
    lines.append(f"\n---\n\n*生成时间：{data['generated_at']}*")
    lines.append("\n*免责声明：本报告仅供参考，不构成投资建议。*")
    
    return "\n".join(lines)


# ─── 主流程 ───────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="生成港股打新周报（纯文本）")
    parser.add_argument("--no-file", action="store_true", help="仅终端输出，不保存文件")
    args = parser.parse_args()
    
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    print("=" * 60)
    print("港股打新周报生成工具 - 任务04")
    print("=" * 60)
    
    # 读取数据
    for f_path in [KELLY_RESULT_FILE, MARGIN_DATA_FILE]:
        if not f_path.exists():
            print(f"❌ 缺少文件：{f_path}")
            print("请先运行任务01→02→03")
            sys.exit(1)
    
    with open(KELLY_RESULT_FILE, "r", encoding="utf-8") as f:
        kelly_data = json.load(f)
    with open(MARGIN_DATA_FILE, "r", encoding="utf-8") as f:
        margin_raw = json.load(f)
    
    margin_data = margin_raw["data"]
    
    # 生成 Markdown 报告
    md_content = generate_markdown(kelly_data, margin_data)
    
    # 打印到终端
    print()
    print(md_content)
    
    # 保存文件（除非 --no-file）
    if not args.no_file:
        with open(MD_OUTPUT, "w", encoding="utf-8") as f:
            f.write(md_content)
        print(f"\n✅ 报告已保存：{MD_OUTPUT}")
    
    print(f"\n🎉 报告生成完成！")
    
    return str(MD_OUTPUT)


if __name__ == "__main__":
    main()
