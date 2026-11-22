#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
港股IPO申购策略计算器
计算在90%概率能申购上一手的情况下，应该动用多少资金和申购多少手
"""

import json
import math

class SubscriptionStrategyCalculator:
    def __init__(self):
        # 港股IPO分配参数（基于历史数据和港交所规则）
        self.base_lot_size = 1  # 基础配发单位
        self.high_demand_multiplier = 1.5  # 高热度股分配系数
        self.very_high_demand_multiplier = 2.0  # 超高热度股分配系数
    
    def calculate_allocation_probability(self, subscription_lots, margin_ratio, total_lots):
        """
        计算中签率
        
        参数:
            subscription_lots: 申购手数
            margin_ratio: 孖展倍数
            total_lots: 总发行手数
        """
        # 港股IPO分配机制简化模型
        # 1. 基础分配：每申购一定手数保证中1手
        # 2. 孖展倍数越高，中签率越低
        # 3. 一手中签率参考值
        
        if margin_ratio < 10:
            # 冷门股，中签率高
            base_lots = 1
        elif margin_ratio < 50:
            # 一般股
            base_lots = 10
        elif margin_ratio < 100:
            # 热门股
            base_lots = 50
        elif margin_ratio < 500:
            # 高热度股
            base_lots = 200
        else:
            # 超高热度股
            base_lots = 1000
        
        # 计算中签概率（基于申购手数和基础要求）
        if subscription_lots >= base_lots:
            probability = 0.90 + min(0.10, (subscription_lots - base_lots) / (base_lots * 10))
        else:
            probability = (subscription_lots / base_lots) * 0.90
        
        # 孖展倍数调整
        if margin_ratio > 1000:
            probability *= 0.7  # 超高孖展，中签率降低
        elif margin_ratio > 500:
            probability *= 0.8  # 高孖展
        elif margin_ratio > 100:
            probability *= 0.9
        
        return min(1.0, probability)
    
    def calculate_strategy(self, stock_data, target_probability=0.90):
        """
        计算申购策略
        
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
        
        # 计算推荐申购手数（基于二分查找法找到达到目标概率的最小申购手数）
        low = 1
        high = 10000
        optimal_lots = 1
        
        while low <= high:
            mid = (low + high) // 2
            probability = self.calculate_allocation_probability(mid, margin_ratio, 100000)
            
            if probability >= target_probability:
                optimal_lots = mid
                high = mid - 1
            else:
                low = mid + 1
        
        # 计算所需资金
        required_capital = optimal_lots * lot_cost
        
        # 计算预期收益（假设首日涨跌幅）
        expected_return_rate = self.estimate_expected_return(margin_ratio)
        expected_profit = required_capital * expected_return_rate * 0.01
        
        # 计算风险等级
        risk_level = self.assess_risk_level(margin_ratio, required_capital)
        
        return {
            'recommended_lots': optimal_lots,
            'required_capital': required_capital,
            'expected_return_rate': expected_return_rate,
            'expected_profit': expected_profit,
            'risk_level': risk_level,
            'margin_ratio': margin_ratio,
            'lot_cost': lot_cost,
            'issuance_price': issuance_price,
            'lot_size': lot_size,
            'strategy_justification': self.get_strategy_justification(margin_ratio, optimal_lots, required_capital)
        }
    
    def estimate_expected_return(self, margin_ratio):
        """
        估算预期收益率（基于历史数据）
        
        参数:
            margin_ratio: 孖展倍数
        """
        # 基于历史数据，高孖展不一定意味着高收益
        if margin_ratio < 10:
            return 5.0  # 冷门股，可能被低估
        elif margin_ratio < 50:
            return 8.0
        elif margin_ratio < 100:
            return 10.0
        elif margin_ratio < 500:
            return 12.0
        else:
            return 15.0  # 超高热度，预期较高但风险也高
    
    def assess_risk_level(self, margin_ratio, required_capital):
        """
        评估风险等级
        
        参数:
            margin_ratio: 孖展倍数
            required_capital: 所需资金
        """
        risk_score = 0
        
        # 孖展倍数风险
        if margin_ratio > 1000:
            risk_score += 3
        elif margin_ratio > 500:
            risk_score += 2
        elif margin_ratio > 100:
            risk_score += 1
        
        # 资金占用风险
        if required_capital > 100000:
            risk_score += 2
        elif required_capital > 50000:
            risk_score += 1
        
        if risk_score >= 4:
            return '高风险'
        elif risk_score >= 2:
            return '中风险'
        else:
            return '低风险'
    
    def get_strategy_justification(self, margin_ratio, lots, capital):
        """
        获取策略说明
        """
        if margin_ratio > 1000:
            return f"超高热度股，孖展{margin_ratio:.0f}x。建议申购{lots}手，资金{capital:.0f}港元。由于中签率低，需要较大申购量确保90%中签概率。"
        elif margin_ratio > 500:
            return f"高热度股，孖展{margin_ratio:.0f}x。建议申购{lots}手，资金{capital:.0f}港元。中签率中等偏低，适度申购。"
        elif margin_ratio > 100:
            return f"热门股，孖展{margin_ratio:.0f}x。建议申购{lots}手，资金{capital:.0f}港元。中签率正常，理性申购。"
        elif margin_ratio > 50:
            return f"中等人气，孖展{margin_ratio:.0f}x。建议申购{lots}手，资金{capital:.0f}港元。中签率较高，资金压力小。"
        else:
            return f"冷门股，孖展{margin_ratio:.0f}x。建议申购{lots}手，资金{capital:.0f}港元。中签率高，可能被低估。"


def calculate_all_stategies(vbkr_file, output_file):
    """
    计算所有新股的申购策略
    """
    # 读取VBKR数据
    with open(vbkr_file, 'r', encoding='utf-8') as f:
        vbkr_data = json.load(f)
    
    calculator = SubscriptionStrategyCalculator()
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
            'recommended_lots': strategy['recommended_lots'],
            'required_capital': strategy['required_capital'],
            'expected_return_rate': strategy['expected_return_rate'],
            'expected_profit': strategy['expected_profit'],
            'risk_level': strategy['risk_level'],
            'strategy_justification': strategy['strategy_justification']
        }
        
        results.append(result)
    
    # 按推荐申购手数排序
    results.sort(key=lambda x: x['required_capital'], reverse=True)
    
    # 保存结果
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    return results


if __name__ == '__main__':
    vbkr_file = 'd:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo/realtime_scraper/data/vbkr_realtime_data.json'
    output_file = 'd:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo/prospectus-analyzer/data/subscription_strategies.json'
    
    results = calculate_all_stategies(vbkr_file, output_file)
    
    print("=" * 80)
    print("港股IPO申购策略分析（90%中签概率）")
    print("=" * 80)
    print()
    
    for i, result in enumerate(results, 1):
        print(f"{i}. {result['name']} ({result['code']})")
        print(f"   孖展倍数: {result['margin_ratio']:.2f}x")
        print(f"   每手入场费: {result['lot_cost']:.2f} 港元")
        print(f"   推荐申购手数: {result['recommended_lots']} 手")
        print(f"   所需资金: {result['required_capital']:.2f} 港元")
        print(f"   预期收益率: {result['expected_return_rate']:.1f}%")
        print(f"   预期收益: {result['expected_profit']:.2f} 港元")
        print(f"   风险等级: {result['risk_level']}")
        print(f"   策略说明: {result['strategy_justification']}")
        print()
    
    print("=" * 80)
    print(f"分析完成！结果已保存到: {output_file}")
    print("=" * 80)
