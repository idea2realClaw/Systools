"""
超详细评分调试脚本
"""

import json
from pathlib import Path

# 加载数据
financial_data_path = Path(__file__).parent.parent / 'data' / 'financial_data_v2.json'
vbkr_data_path = Path(__file__).parent.parent.parent / 'data' / 'vbkr_ipo_data_20260328.json'

with open(financial_data_path, 'r', encoding='utf-8') as f:
    financial_data = json.load(f)

with open(vbkr_data_path, 'r', encoding='utf-8') as f:
    vbkr_data = json.load(f)

print("=" * 80)
print("财务数据分析")
print("=" * 80)

for i, stock in enumerate(financial_data['stocks'][:3], 1):  # 只看前3只
    print(f"\n{i}. {stock['name']} ({stock['code']})")
    print("-" * 80)

    # 显示所有字段
    print(f"  code: {stock.get('code', 'N/A')}")
    print(f"  name: {stock.get('name', 'N/A')}")
    print(f"  stage: {stock.get('stage', 'N/A')}")
    print(f"  industry: {stock.get('industry', 'N/A')}")
    print(f"  avg_revenue_growth: {stock.get('avg_revenue_growth', 0)}")
    print(f"  net_margin: {stock.get('net_margin', 0)}")
    print(f"  latest_profit: {stock.get('latest_profit', 0)}")
    print(f"  pe_ratio: {stock.get('pe_ratio', 0)}")
    print(f"  ps_ratio: {stock.get('ps_ratio', 0)}")

    # 手动计算评分
    print("\n  【手动评分计算】")

    # 1. 营收增长率
    revenue_growth = stock.get('avg_revenue_growth', 0)
    print(f"  1. 营收增长率检查:")
    print(f"     - 值: {revenue_growth}")
    print(f"     - 类型: {type(revenue_growth)}")
    print(f"     - >50? {revenue_growth > 50}")
    print(f"     - >30? {revenue_growth > 30}")
    print(f"     - >20? {revenue_growth > 20}")
    print(f"     - >10? {revenue_growth > 10}")
    print(f"     - >0? {revenue_growth > 0}")

    revenue_score = 0
    if revenue_growth > 50:
        revenue_score = 40
    elif revenue_growth > 30:
        revenue_score = 34
    elif revenue_growth > 20:
        revenue_score = 28
    elif revenue_growth > 10:
        revenue_score = 20
    elif revenue_growth > 0:
        revenue_score = 14
    print(f"     - 得分: {revenue_score}")

    # 2. 盈利能力
    latest_profit = stock.get('latest_profit', 0)
    net_margin = stock.get('net_margin', 0)
    print(f"\n  2. 盈利能力检查:")
    print(f"     - latest_profit: {latest_profit}")
    print(f"     - net_margin: {net_margin}")
    print(f"     - latest_profit > 0? {latest_profit > 0}")
    print(f"     - net_margin > 10? {net_margin > 10}")

    profit_score = 0
    if latest_profit > 0 and net_margin > 10:
        profit_score = 20
    elif latest_profit > 0 and net_margin > 5:
        profit_score = 16
    elif latest_profit > 0:
        profit_score = 12
    elif stock.get('stage', '') in ['18A生物科技', '18C特专科技']:
        profit_score = 10
    else:
        profit_score = 5
    print(f"     - 得分: {profit_score}")

    # 3. 估值
    stage = stock.get('stage', '')
    pe_ratio = stock.get('pe_ratio', 0)
    ps_ratio = stock.get('ps_ratio', 0)
    print(f"\n  3. 估值检查:")
    print(f"     - stage: {stage}")
    print(f"     - pe_ratio: {pe_ratio}")
    print(f"     - ps_ratio: {ps_ratio}")
    print(f"     - 是18A/18C? {stage in ['18A生物科技', '18C特专科技']}")

    valuation_score = 0
    if stage in ['18A生物科技', '18C特专科技']:
        if ps_ratio > 0 and ps_ratio < 30:
            valuation_score = 20
        elif ps_ratio > 0 and ps_ratio < 50:
            valuation_score = 16
        elif ps_ratio > 0 and ps_ratio < 70:
            valuation_score = 12
        else:
            valuation_score = 8
    else:
        if pe_ratio > 0 and pe_ratio < 25:
            valuation_score = 20
        elif pe_ratio > 0 and pe_ratio < 40:
            valuation_score = 16
        elif pe_ratio > 0 and pe_ratio < 60:
            valuation_score = 12
        else:
            valuation_score = 8
    print(f"     - 得分: {valuation_score}")

    # 4. 行业
    industry = stock.get('industry', '')
    hot_industries = ['AI视觉', '机器人', '半导体', '生物医药', '新能源']
    print(f"\n  4. 行业赛道检查:")
    print(f"     - industry: {industry}")
    print(f"     - hot_industries: {hot_industries}")

    industry_score = 0
    if any(keyword in industry for keyword in hot_industries):
        industry_score = 20
    else:
        industry_score = 15
    print(f"     - 得分: {industry_score}")

    # 总分
    total_score = revenue_score + profit_score + valuation_score + industry_score
    print(f"\n  【总分】")
    print(f"     营收增长率: {revenue_score}")
    print(f"     盈利能力: {profit_score}")
    print(f"     估值: {valuation_score}")
    print(f"     行业赛道: {industry_score}")
    print(f"     ----")
    print(f"     总分: {total_score}")

    print("\n" + "=" * 80)
