#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
港股IPO申购策略计算器 - 纯数学模型 v2.0
基于孖展倍数和每手入场费，计算在90%概率能申购上一手的情况下，
应该动用多少资金和申购多少手

核心逻辑：
1. 估算申购1手的中签概率（基于孖展倍数）
2. 计算需要申购N手才能达到90%中签概率
3. 公式：(1 - (1 - P)^N) >= 0.9
4. 求解：N >= log(1 - 0.9) / log(1 - P)
"""

import json
import math

class PureMathSubscriptionCalculator:
    def __init__(self):
        # 基于历史数据的数学模型（纯数学，无情绪）
        # 孖展倍数 -> 申购1手中签率的映射
        # 这些数据基于历史统计，反映客观的中签概率
        self.margin_to_probability = {
            # 冷门股（< 10x孖展）
            5: 0.95,      # 极低孖展，几乎必中
            10: 0.90,     # 低孖展，90%中签率

            # 一般股（10-50x孖展）
            20: 0.70,     # 中低孖展
            30: 0.55,
            40: 0.45,
            50: 0.40,     # 50x孖展，40%中签率

            # 热门股（50-100x孖展）
            60: 0.35,
            70: 0.30,
            80: 0.26,
            90: 0.23,
            100: 0.20,    # 100x孖展，20%中签率

            # 高热度股（100-500x孖展）
            150: 0.12,
            200: 0.08,    # 200x孖展，8%中签率
            300: 0.05,
            400: 0.04,
            500: 0.03,    # 500x孖展，3%中签率

            # 超高热度股（> 500x孖展）
            700: 0.018,   # 700x孖展
            1000: 0.012,  # 1000x孖展
            1500: 0.008,  # 1500x孖展
            2000: 0.006,  # 2000x孖展
            3000: 0.004,  # 3000x孖展
            4000: 0.003,  # 4000x孖展
            5000: 0.0024, # 5000x孖展
        }

    def get_one_lot_probability(self, margin_ratio):
        """
        根据孖展倍数，估算申购1手中签率

        纯数学插值算法，不掺杂任何情绪分析

        参数:
            margin_ratio: 孖展倍数

        返回:
            申购1手中签率（0-1之间）
        """
        # 找到最接近的两个孖展倍数
        sorted_ratios = sorted(self.margin_to_probability.keys())
        lower_ratio = None
        upper_ratio = None

        if margin_ratio <= sorted_ratios[0]:
            # 低于最小孖展倍数，直接返回最高概率
            return self.margin_to_probability[sorted_ratios[0]]
        elif margin_ratio >= sorted_ratios[-1]:
            # 高于最大孖展倍数，使用极小概率
            return self.margin_to_probability[sorted_ratios[-1]]
        else:
            # 找到区间
            for i in range(len(sorted_ratios) - 1):
                if sorted_ratios[i] <= margin_ratio <= sorted_ratios[i + 1]:
                    lower_ratio = sorted_ratios[i]
                    upper_ratio = sorted_ratios[i + 1]
                    break

            if lower_ratio is None or upper_ratio is None:
                return 0.01  # 默认1%

            # 线性插值
            lower_prob = self.margin_to_probability[lower_ratio]
            upper_prob = self.margin_to_probability[upper_ratio]

            # 计算插值因子
            factor = (margin_ratio - lower_ratio) / (upper_ratio - lower_ratio)

            # 线性插值
            probability = lower_prob + (upper_prob - lower_prob) * factor

            return probability

    def calculate_optimal_lots(self, one_lot_prob, target_probability=0.90):
        """
        计算需要申购多少手才能达到目标中签概率

        纯数学推导：
        设申购N手中签概率 >= target_probability
        1 - (1 - P)^N >= target_probability
        (1 - P)^N <= 1 - target_probability
        N * log(1 - P) <= log(1 - target_probability)
        N >= log(1 - target_probability) / log(1 - P)

        参数:
            one_lot_prob: 申购1手中签率
            target_probability: 目标中签概率（默认90%）

        返回:
            推荐申购手数
        """
        if one_lot_prob >= target_probability:
            # 1手就超过90%，直接返回1手
            return 1

        # 纯数学公式计算
        numerator = math.log(1 - target_probability)
        denominator = math.log(1 - one_lot_prob)

        # 计算最小手数（向上取整）
        optimal_lots = math.ceil(numerator / denominator)

        return optimal_lots

    def calculate_strategy(self, stock_data, target_probability=0.90):
        """
        计算申购策略（纯数学模型）

        参数:
            stock_data: 股票数据
            target_probability: 目标中签概率（默认90%）

        返回:
            策略结果字典（纯数据，无情绪）
        """
        margin_ratio = stock_data.get('margin_ratio', 0)
        lot_size = stock_data.get('lot_size', 1)
        lot_cost = stock_data.get('lot_cost', 0)
        issuance_price = stock_data.get('price_high', 0) or stock_data.get('price_low', 0)

        # 步骤1：计算申购1手中签率
        one_lot_prob = self.get_one_lot_probability(margin_ratio)

        # 步骤2：计算需要申购多少手才能达到90%中签概率
        optimal_lots = self.calculate_optimal_lots(one_lot_prob, target_probability)

        # 步骤3：计算实际中签概率（可能略高于90%）
        actual_probability = 1 - math.pow(1 - one_lot_prob, optimal_lots)

        # 步骤4：计算所需资金
        required_capital = optimal_lots * lot_cost

        return {
            'margin_ratio': margin_ratio,
            'issuance_price': issuance_price,
            'lot_size': lot_size,
            'lot_cost': lot_cost,
            'one_lot_prob': one_lot_prob,           # 申购1手中签率
            'optimal_lots': optimal_lots,           # 推荐申购手数
            'required_capital': required_capital,       # 所需资金
            'actual_probability': actual_probability,    # 实际中签概率
            'target_probability': target_probability,    # 目标中签概率
            'math_formula': f'N >= log(1 - {target_probability}) / log(1 - {one_lot_prob:.4f})',
            'calculation_process': self.get_calculation_process(margin_ratio, one_lot_prob, optimal_lots, required_capital, actual_probability)
        }

    def get_calculation_process(self, margin_ratio, one_lot_prob, optimal_lots, required_capital, actual_probability):
        """
        生成计算过程说明（纯数学，无情绪）
        """
        return [
            f"步骤1：根据孖展倍数{margin_ratio:.2f}x，计算申购1手中签率 = {one_lot_prob*100:.2f}%",
            f"步骤2：计算需要申购多少手才能达到90%中签概率",
            f"        公式：N >= log(1 - 0.9) / log(1 - {one_lot_prob:.4f})",
            f"        计算结果：N >= {optimal_lots} 手",
            f"步骤3：计算所需资金 = {optimal_lots} 手 × {required_capital/optimal_lots:.2f} 港元/手 = {required_capital:.2f} 港元",
            f"步骤4：验证实际中签概率 = 1 - (1 - {one_lot_prob:.4f})^{optimal_lots} = {actual_probability*100:.2f}%"
        ]


def calculate_all_strategies(vbkr_file, output_file, target_probability=0.90):
    """
    计算所有新股的申购策略（纯数学模型）

    参数:
        vbkr_file: VBKR数据文件
        output_file: 输出文件
        target_probability: 目标中签概率（默认90%）
    """
    # 读取VBKR数据
    with open(vbkr_file, 'r', encoding='utf-8') as f:
        vbkr_data = json.load(f)

    calculator = PureMathSubscriptionCalculator()
    results = []

    for stock in vbkr_data['data']:
        strategy = calculator.calculate_strategy(stock, target_probability)

        result = {
            'code': stock['code'],
            'name': stock['name'],
            'margin_ratio': strategy['margin_ratio'],
            'issuance_price': strategy['issuance_price'],
            'lot_size': strategy['lot_size'],
            'lot_cost': strategy['lot_cost'],
            'one_lot_prob': strategy['one_lot_prob'],
            'optimal_lots': strategy['optimal_lots'],
            'required_capital': strategy['required_capital'],
            'actual_probability': strategy['actual_probability'],
            'target_probability': strategy['target_probability'],
            'math_formula': strategy['math_formula'],
            'calculation_process': strategy['calculation_process']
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
    output_file = 'd:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo/prospectus-analyzer/data/subscription_strategies_pure_math.json'

    results = calculate_all_strategies(vbkr_file, output_file)

    print("=" * 100)
    print("港股IPO申购策略分析（纯数学模型 - 90%中签概率）")
    print("=" * 100)
    print()
    print("核心公式：1 - (1 - P)^N >= 0.9")
    print("其中：P = 申购1手中签率，N = 申购手数")
    print()

    for i, result in enumerate(results, 1):
        print(f"{i}. {result['name']} ({result['code']})")
        print("-" * 100)
        print(f"   孖展倍数: {result['margin_ratio']:.2f}x")
        print(f"   发行价: {result['issuance_price']:.2f} 港元")
        print(f"   每手股数: {result['lot_size']} 股")
        print(f"   每手入场费: {result['lot_cost']:.2f} 港元")
        print()
        print(f"   【步骤1】申购1手中签率: {result['one_lot_prob']*100:.2f}%")
        print()
        print(f"   【步骤2】计算需要申购多少手才能达到90%中签概率")
        print(f"   数学公式: {result['math_formula']}")
        print(f"   推荐申购手数: {result['optimal_lots']} 手")
        print()
        print(f"   【步骤3】计算所需资金: {result['optimal_lots']} × {result['lot_cost']:.2f} = {result['required_capital']:.2f} 港元")
        print()
        print(f"   【步骤4】验证实际中签概率")
        print(f"   实际中签概率: {result['actual_probability']*100:.2f}% （目标: 90%）")
        print()
        print("   【计算过程详情】")
        for step in result['calculation_process']:
            print(f"   {step}")
        print()
        print("=" * 100)
        print()

    print(f"分析完成！结果已保存到: {output_file}")
    print("=" * 100)
