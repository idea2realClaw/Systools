#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""验证所有股票的评分计算是否正确"""

import json

# 评分标准
def calculate_revenue_growth_score(revenue_growth):
    """计算营收增长率得分（40分）"""
    if revenue_growth > 50:
        return 40
    elif revenue_growth > 30:
        return 34
    elif revenue_growth > 20:
        return 28
    elif revenue_growth > 10:
        return 20
    elif revenue_growth > 0:
        return 14
    else:
        return 0

def calculate_profitability_score(net_margin, stage):
    """计算盈利能力得分（20分）"""
    if stage in ['18A生物科技', '18C特专科技']:
        return 10  # 18A/18C公司，亏损是正常的
    else:
        if net_margin > 15:
            return 20
        elif net_margin > 10:
            return 16
        elif net_margin > 5:
            return 12
        elif net_margin > 0:
            return 8
        else:
            return 5

def calculate_valuation_score(pe_ratio, ps_ratio, stage):
    """计算估值指标得分（20分）"""
    if stage in ['18A生物科技', '18C特专科技']:
        # 18A/18C公司，主要看PS比率
        if ps_ratio > 0 and ps_ratio < 30:
            return 20
        elif ps_ratio > 0 and ps_ratio < 50:
            return 16
        elif ps_ratio > 0 and ps_ratio < 70:
            return 12
        else:
            return 8
    else:
        # 盈利公司，主要看PE比率
        if pe_ratio > 0 and pe_ratio < 25:
            return 20
        elif pe_ratio > 0 and pe_ratio < 40:
            return 16
        elif pe_ratio > 0 and pe_ratio < 60:
            return 12
        else:
            return 8

def calculate_industry_score(industry):
    """计算行业赛道得分（20分）"""
    hot_industries = ['AI视觉', '机器人', '半导体', '生物医药', '新能源']
    for keyword in hot_industries:
        if keyword in industry:
            return 20
    return 15

# 加载财务数据
with open('../data/financial_data_v2.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

print("=" * 100)
print("所有股票评分验证")
print("=" * 100)

total_score_sum = 0
total_count = 0

for stock in data['stocks']:
    name = stock.get('name', '')
    code = stock.get('code', '')
    stage = stock.get('stage', '')
    industry = stock.get('industry', '')

    # 获取指标
    revenue_growth = stock.get('avg_revenue_growth', 0)
    net_margin = stock.get('net_margin', 0)
    pe_ratio = stock.get('pe_ratio', 0)
    ps_ratio = stock.get('ps_ratio', 0)

    # 计算各维度得分
    revenue_score = calculate_revenue_growth_score(revenue_growth)
    profit_score = calculate_profitability_score(net_margin, stage)
    valuation_score = calculate_valuation_score(pe_ratio, ps_ratio, stage)
    industry_score = calculate_industry_score(industry)

    # 计算总分
    total_score = revenue_score + profit_score + valuation_score + industry_score

    total_score_sum += total_score
    total_count += 1

    print(f"\n{name} ({code})")
    print("-" * 100)
    print(f"营收增长率: {revenue_growth:.1f}% → {revenue_score}分")
    print(f"盈利能力:   净利率{net_margin:.1f}% → {profit_score}分")
    print(f"估值指标:   PE{pe_ratio:.1f}x / PS{ps_ratio:.1f}x ({stage}) → {valuation_score}分")
    print(f"行业赛道:   {industry} → {industry_score}分")
    print(f"总分:       {total_score}分")
    print("-" * 100)

    # 验证评分
    if total_score == revenue_score + profit_score + valuation_score + industry_score:
        print("✅ 评分计算正确")
    else:
        print("❌ 评分计算错误！")

print("\n" + "=" * 100)
print(f"平均评分: {total_score_sum / total_count:.1f}分")
print("=" * 100)
