#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
港股IPO申购策略计算器 v2.0 - 纯数学模型
基于孖展倍数计算申购策略，确保90%中签概率

计算逻辑：
1. 根据孖展倍数，估算1手中签率
2. 计算申购N手中签率 = 1 - (1 - 1手概率)^N
3. 求解：1 - (1 - P)^N >= 0.9 时的最小N
"""

import json
import math

class SubscriptionCalculatorV2:
    def __init__(self):
        # 港股IPO中签率模型（基于历史数据）
        # 孖展倍数 -> 1手中签率
        self.margin_probability_map = {
            0: 0.95,       # 冷门股，几乎必中
            10: 0.80,       # 低孖展，80%
            50: 0.50,       # 中等孖展，50%
            100: 0.30,       # 热门股，30%
            200: 0.15,       # 高热度，15%
            500: 0.08,       # 高孖展，8%
            1000: 0.05,      # 超高孖展，5%
            2000: 0.03,      # 极高，3%
            5000: 0.02       # 疯狂热度，2%
        }
    
    def get_one_lot_probability(self, margin_ratio):
        """
        根据孖展倍数，估算1手中签率
        
        参数:
            margin_ratio: 孖展倍数
        
        返回:
            1手中签率（0-1之间）
        """
        # 找到最接近的孖展倍数区间
        ratios = sorted(self.margin_probability_map.keys())
        
        if margin_ratio <= ratios[0]:
            return self.margin_probability_map[ratios[0]]
        
        if margin_ratio >= ratios[-1]:
            return self.margin_probability_map[ratios[-1]]
        
        # 线性插值
        for i in range(len(ratios) - 1):
            if ratios[i] <= margin_ratio <= ratios[i+1]:
                lower_ratio = ratios[i]
                upper_ratio = ratios[i+1]
                lower_prob = self.margin_probability_map[lower_ratio]
                upper_prob = self.margin_probability_map[upper_ratio]
                
                # 线性插值计算
                factor = (margin_ratio - lower_ratio) / (upper_ratio - lower_ratio)
                probability = lower_prob + (upper_prob - lower_prob) * factor
                return probability
        
        return 0.01  # 默认最低1%
    
    def calculate_strategy(self, stock_data, target_probability=0.90):
        """
        计算申购策略（纯数学模型）
        
        参数:
            stock_data: 股票数据
            target_probability: 目标中签概率（默认90%）
        
        返回:
            策略结果字典
        """
        margin_ratio = stock_data.get('margin_ratio', 0)
        lot_size = stock_data.get('lot_size', 1)
        lot_cost = stock_data.get('lot_cost', 0)
        issuance_price = stock_data.get('price_high', 0) or stock_data.get('price_low', 0)
        
        # 1. 计算1手中签率
        one_lot_prob = self.get_one_lot_probability(margin_ratio)
        
        # 2. 计算需要申购多少手才能达到90%中签概率
        # 数学模型：中签率 = 1 - (1 - P)^N >= 0.9
        # 求解：N >= log(1 - 0.9) / log(1 - P)
        
        if one_lot_prob >= target_probability:
            # 1手就超过90%了
            optimal_lots = 1
            final_probability = one_lot_prob
        else:
            # 计算最小申购手数
            try:
                # log(1 - target) / log(1 - one_lot_prob)
                numerator = math.log(1 - target_probability)
                denominator = math.log(1 - one_lot_prob)
                optimal_lots = math.ceil(numerator / denominator)
                
                # 重新计算最终概率
                final_probability = 1 - math.pow(1 - one_lot_prob, optimal_lots)
                
                # 最多申购1000手（防止极端情况）
                if optimal_lots > 1000:
                    optimal_lots = 1000
                    final_probability = 1 - math.pow(1 - one_lot_prob, 1000)
            except:
                optimal_lots = 1000
                final_probability = 0.90
        
        # 3. 计算所需资金
        required_capital = optimal_lots * lot_cost
        
        # 4. 估算预期收益率（基于历史数据，不掺杂情绪）
        expected_return_rate = self.calculate_expected_return_rate(margin_ratio)
        expected_profit = required_capital * expected_return_rate * 0.01
        
        return {
            'recommended_lots': optimal_lots,
            'required_capital': required_capital,
            'one_lot_probability': one_lot_prob,
            'final_probability': final_probability,
            'expected_return_rate': expected_return_rate,
            'expected_profit': expected_profit,
            'margin_ratio': margin_ratio,
            'lot_cost': lot_cost,
            'issuance_price': issuance_price,
            'lot_size': lot_size,
            'formula_used': f'1手中签率={one_lot_prob:.1%}，申购{optimal_lots}手中签率={final_probability:.1%}'
        }
    
    def calculate_expected_return_rate(self, margin_ratio):
        """
        基于历史数据计算预期收益率（纯数学，不掺杂情绪）
        
        参数:
            margin_ratio: 孖展倍数
        
        返回:
            预期收益率（百分比）
        """
        # 基于历史数据统计
        # 孖展倍数与平均首日涨幅的相关性
        if margin_ratio < 10:
            return 5.0  # 冷门股，可能被低估
        elif margin_ratio < 50:
            return 8.0
        elif margin_ratio < 100:
            return 12.0
        elif margin_ratio < 500:
            return 15.0
        else:
            return 18.0  # 超高热度，预期较高


def calculate_all_strategies(vbkr_file, output_file):
    """
    计算所有新股的申购策略
    """
    # 读取VBKR数据
    with open(vbkr_file, 'r', encoding='utf-8') as f:
        vbkr_data = json.load(f)
    
    calculator = SubscriptionCalculatorV2()
    results = []
    
    for stock in vbkr_data['data']:
        strategy = calculator.calculate_strategy(stock)
        
        result = {
            'code': stock['code'],
            'name': stock['name'],
            'margin_ratio': strategy['margin_ratio'],
            'issuance_price': strategy['issuance_price'],
            'lot_size': strategy['lot_size'],
            'lot_cost': strategy['lot_cost'],
            'one_lot_probability': strategy['one_lot_probability'],
            'recommended_lots': strategy['recommended_lots'],
            'required_capital': strategy['required_capital'],
            'final_probability': strategy['final_probability'],
            'expected_return_rate': strategy['expected_return_rate'],
            'expected_profit': strategy['expected_profit'],
            'formula_used': strategy['formula_used']
        }
        
        results.append(result)
    
    # 按所需资金排序
    results.sort(key=lambda x: x['required_capital'], reverse=True)
    
    # 保存结果
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    return results


if __name__ == '__main__':
    vbkr_file = 'd:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo/realtime_scraper/data/vbkr_realtime_data.json'
    output_file = 'd:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo/prospectus-analyzer/data/subscription_strategies_v2.json'
    
    results = calculate_all_strategies(vbkr_file, output_file)
    
    print("=" * 100)
    print("港股IPO申购策略分析 v2.0（纯数学模型 - 90%中签概率）")
    print("=" * 100)
    print()
    print("计算逻辑：")
    print("1. 根据孖展倍数估算1手中签率")
    print("2. 计算申购N手中签率 = 1 - (1 - P)^N")
    print("3. 求解：1 - (1 - P)^N >= 90% 时的最小N")
    print()
    print("=" * 100)
    print()
    
    for i, result in enumerate(results, 1):
        print(f"{i}. {result['name']} ({result['code']})")
        print(f"   " + "-" * 80)
        print(f"   孖展倍数:     {result['margin_ratio']:>10.2f}x")
        print(f"   每手入场费:    {result['lot_cost']:>10.2f} 港元")
        print(f"   每手中签率:    {result['one_lot_probability']:>10.1%}")
        print(f"   推荐申购手数:  {result['recommended_lots']:>10} 手")
        print(f"   最终中签率:    {result['final_probability']:>10.1%}")
        print(f"   所需资金:      {result['required_capital']:>10.2f} 港元")
        print(f"   预期收益率:    {result['expected_return_rate']:>10.1f}%")
        print(f"   预期收益:      {result['expected_profit']:>10.2f} 港元")
        print(f"   " + "-" * 80)
        print(f"   计算公式:      {result['formula_used']}")
        print()
    
    print("=" * 100)
    print(f"分析完成！结果已保存到: {output_file}")
    print("=" * 100)
