#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析飞亚达和宇晶股份的详细打分
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from objective_score import calculate_objective_score

# 从报告中提取的数据
stocks_data = [
    {
        'code': '002943',
        'name': '宇晶股份',
        'change_pct': 10.0,
        'turnover': 4.0,
        'sealed_amount': 1.14e8,  # 1.14亿
        'float_cap_yi': 0.0,  # 报告中显示0.0亿，说明数据缺失
        'is_chip': False,
        'open_gap': 0,  # 假设平开
        'can_buy': True,
    },
    {
        'code': '000026',
        'name': '飞亚达',
        'change_pct': 10.0,
        'turnover': 3.1,
        'sealed_amount': 0.78e8,  # 0.78亿
        'float_cap_yi': 0.0,  # 报告中显示0.0亿，说明数据缺失
        'is_chip': False,
        'open_gap': 0,  # 假设平开
        'can_buy': True,
    },
]

print("=" * 70)
print("飞亚达 & 宇晶股份 详细打分分析")
print("=" * 70)

for stock in stocks_data:
    result = calculate_objective_score(stock)
    
    print(f"\n【{result['name']} ({result['code']})】")
    print("-" * 70)
    print(f"原始数据:")
    print(f"  涨停幅度: {result['change_pct']}%")
    print(f"  换手率: {result['turnover']}%")
    print(f"  封单金额: {result['sealed_amount']/1e8:.2f}亿")
    print(f"  流通市值: {result['float_cap_yi']:.1f}亿 (数据缺失!)")
    print(f"  封单/市值比: {result['sealed_ratio']*100:.2f}%")
    print()
    print(f"评分详情 (满分100分):")
    print(f"  1. 封单强度 (40分): {result['封单强度']}分 - {result['封单评价']}")
    print(f"  2. 换手健康 (30分): {result['换手健康度']}分 - {result['换手评价']}")
    print(f"  3. 市值弹性 (20分): {result['市值弹性']}分 - {result['市值评价']}")
    print(f"  4. 涨幅评分 (10分): {result['涨幅']}分 - {result['涨幅评价']}")
    print(f"  5. 开盘买入 (参考): {result['开盘买入']}分 - {result['开盘评价']}")
    print()
    print(f"总分: {result['总分']}分 | 等级: {result['等级']} | 仓位: {result['仓位建议']}")
    print()
    
    # 分析失分原因
    print("失分分析:")
    if result['封单强度'] < 40:
        print(f"  - 封单强度失分: 封单/市值比仅{result['sealed_ratio']*100:.2f}%，远低于15%满分标准")
    if result['换手健康度'] < 30:
        print(f"  - 换手健康失分: 换手率{result['turnover']}%不在最佳区间(3-5%)")
    if result['市值弹性'] < 20:
        print(f"  - 市值弹性失分: 流通市值数据缺失，默认只给10分")
    if result['涨幅'] < 10:
        print(f"  - 涨幅失分: 未达涨停标准")
    print()

print("=" * 70)
print("核心问题: 流通市值数据缺失!")
print("=" * 70)
print("""
从报告可以看到，所有股票的'流通市值'都显示为0.0亿，这说明：
1. 基本面数据获取失败（昨天运行时有76次连接失败）
2. 封单强度计算依赖流通市值，数据缺失导致封单/市值比计算异常
3. 市值弹性直接给了10分（数据缺失的默认分）

如果流通市值数据正常，这两只股票的评分可能会更高。
""")
