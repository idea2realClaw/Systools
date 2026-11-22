"""
详细评分计算过程调试脚本 v2
用于检查评分计算是否正确
"""

import json
import sys
from pathlib import Path

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from financial_valuation_analyzer_v3 import FinancialValuationAnalyzerV3

# 加载数据
financial_data_path = Path(__file__).parent.parent / 'data' / 'financial_data_v2.json'
vbkr_data_path = Path(__file__).parent.parent.parent / 'data' / 'vbkr_ipo_data_20260328.json'

with open(financial_data_path, 'r', encoding='utf-8') as f:
    financial_data = json.load(f)

with open(vbkr_data_path, 'r', encoding='utf-8') as f:
    vbkr_data = json.load(f)

# 创建分析器
analyzer = FinancialValuationAnalyzerV3(str(financial_data_path))

# 分析所有股票
results = analyzer.analyze_valuation(vbkr_data)

print("=" * 80)
print("港股打新财务估值评分详细计算过程")
print("=" * 80)
print()

for stock_result in results['stocks']:
    print("=" * 80)
    print(f"股票：{stock_result.get('name', '未知')} ({stock_result.get('stock_code', stock_result.get('code', '未知'))})")
    print("=" * 80)
    print(f"最终评分：{stock_result.get('valuation_score', 0)} 分")
    print(f"评级：{stock_result.get('rating', '未知')}")
    print()

    print("【基础数据】")
    print(f"  发行价：HKD {stock_result.get('issue_price', 0)}")
    print(f"  市值：{stock_result.get('market_cap', 0)} 亿")
    print(f"  最新营收：{stock_result.get('latest_revenue', 0)} 亿")
    print(f"  净利润：{stock_result.get('net_profit', 0)} 亿")
    print(f"  净利率：{stock_result.get('net_margin', 0)}%")
    if stock_result.get('pe_ratio'):
        print(f"  PE倍数：{stock_result.get('pe_ratio', 0)}x")
    if stock_result.get('ps_ratio'):
        print(f"  PS倍数：{stock_result.get('ps_ratio', 0)}x")
    print(f"  营收增长率：{stock_result.get('avg_revenue_growth', 0)}%")
    print()

    print("【评分详情】")
    print(f"  1. 营收增长率（40分）：{stock_result.get('revenue_score', 0)} 分")
    print(f"     原始值：{stock_result.get('avg_revenue_growth', 0)}%")

    print(f"  2. 盈利能力（20分）：{stock_result.get('profit_score', 0)} 分")
    print(f"     净利率：{stock_result.get('net_margin', 0)}%")

    if stock_result.get('valuation_score'):
        if stock_result.get('ps_ratio'):
            print(f"  3. 估值指标 - PS（20分）：{stock_result.get('valuation_score', 0)} 分")
            print(f"     PS倍数：{stock_result.get('ps_ratio', 0)}x")
        elif stock_result.get('pe_ratio'):
            print(f"  3. 估值指标 - PE（20分）：{stock_result.get('valuation_score', 0)} 分")
            print(f"     PE倍数：{stock_result.get('pe_ratio', 0)}x")

    print(f"  4. 行业赛道（20分）：{stock_result.get('industry_score', 0)} 分")
    print(f"     行业：{stock_result.get('industry', '未知')}")

    print()

    print("【评分因素】")
    for factor in stock_result.get('factors', []):
        print(f"  - {factor}")
    print()

    print("-" * 80)
    print()

print("=" * 80)
print("评分权重说明：")
print("  - 营收增长率：40分（>50%得40分，>30%得34分，>20%得28分，>10%得20分，>0%得14分）")
print("  - 盈利能力：20分（净利率>15%得20分，>10%得16分，>5%得12分，>0%得8分）")
print("  - 估值指标：20分（PS<30或PE<25得20分，PS<50或PE<40得16分，PS<70或PE<60得12分，否则8分）")
print("  - 行业赛道：20分（根据行业前景评分）")
print("=" * 80)
