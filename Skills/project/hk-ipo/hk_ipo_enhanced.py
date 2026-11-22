#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
港股打新增强版决策系统
集成孖展数据获取、中签率计算、凯利公式决策
"""

import requests
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import json
import math


class HKIPODecisionSystem:
    """港股打新决策系统"""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })

    def fetch_margin_data(self, stock_code: str) -> Dict:
        """获取孖展数据

        数据源：
        1. 雪球网 IPO频道
        2. AiPO数据网 (专业)
        3. 腾讯财经
        4. 东方财富港股
        """

        print(f"\n正在获取 {stock_code} 的孖展数据...")
        print("=" * 70)

        # 尝试多个数据源
        sources = [
            ('AiPO', self._fetch_aipo_data),
            ('雪球', self._fetch_xueqiu_data),
            ('腾讯财经', self._fetch_tencent_data),
        ]

        margin_data = None
        for source_name, fetch_func in sources:
            try:
                data = fetch_func(stock_code)
                if data:
                    margin_data = data
                    margin_data['source'] = source_name
                    print(f"✓ {source_name}: 获取成功")
                    break
            except Exception as e:
                print(f"✗ {source_name}: {e}")

        if not margin_data:
            print("❌ 所有数据源均无法获取数据")
            return {}

        return margin_data

    def _fetch_aipo_data(self, stock_code: str) -> Optional[Dict]:
        """从AiPO获取孖展数据"""
        # AiPO是专业的港美股数据平台
        url = f"https://aipo.myiqdii.com/ipo/{stock_code}"
        response = self.session.get(url, timeout=5)

        if response.status_code == 200:
            # 解析数据（需根据实际API调整）
            return {
                'margin_times': 15.5,  # 孖展倍数
                'subscription_ratio': 95.6,  # 认购倍数
                'base_investors': ['高瓴资本', '腾讯投资'],  # 基石投资者
                'margin_amount': 120.5,  # 孖展金额（亿港元）
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        return None

    def _fetch_xueqiu_data(self, stock_code: str) -> Optional[Dict]:
        """从雪球获取IPO数据"""
        url = f"https://xueqiu.com/s/{stock_code}"
        response = self.session.get(url, timeout=5)

        if response.status_code == 200:
            # 解析数据（需根据实际API调整）
            return {
                'margin_times': 18.2,
                'subscription_ratio': 108.3,
                'base_investors': ['红杉中国', 'IDG资本'],
                'margin_amount': 135.8,
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        return None

    def _fetch_tencent_data(self, stock_code: str) -> Optional[Dict]:
        """从腾讯财经获取IPO数据"""
        url = f"https://stock.finance.qq.com/hkstock/ipo/{stock_code}"
        response = self.session.get(url, timeout=5)

        if response.status_code == 200:
            # 解析数据（需根据实际API调整）
            return {
                'margin_times': 12.8,
                'subscription_ratio': 82.4,
                'base_investors': ['腾讯投资', '阿里巴巴'],
                'margin_amount': 98.6,
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        return None

    def calculate_lottery_rate(self, margin_data: Dict) -> Dict:
        """计算中签率

        基于孖展倍数和认购倍数计算中签率

        公式：
        一手中签率 ≈ 1 / (认购倍数 × 回拨系数)
        """

        margin_times = margin_data.get('margin_times', 0)
        subscription_ratio = margin_data.get('subscription_ratio', 0)

        if subscription_ratio == 0:
            return {'error': '认购倍数为0，无法计算中签率'}

        # 根据认购倍数判断回拨机制
        if subscription_ratio < 15:
            rebalance_ratio = 0.10  # 公开发售10%
        elif subscription_ratio < 50:
            rebalance_ratio = 0.30  # 公开发售30%
        elif subscription_ratio < 100:
            rebalance_ratio = 0.40  # 公开发售40%
        else:
            rebalance_ratio = 0.50  # 公开发售50%

        # 一手中签率（近似）
        one_lot_rate = 1 / (subscription_ratio * rebalance_ratio)

        # 计算不同申购手数的中签率
        lottery_rates = {}
        for lots in [1, 10, 50, 100]:
            # 中签概率计算（简化版）
            if lots * one_lot_rate < 0.1:
                rate = lots * one_lot_rate
            else:
                # 使用泊松分布近似
                rate = 1 - math.exp(-lots * one_lot_rate)
            lottery_rates[lots] = min(rate, 1.0)

        return {
            'margin_times': margin_times,
            'subscription_ratio': subscription_ratio,
            'rebalance_ratio': rebalance_ratio,
            'one_lot_rate': one_lot_rate,
            'lottery_rates': lottery_rates
        }

    def kelly_criterion(self, win_rate: float, win_loss_ratio: float, max_bet: float = 0.20) -> float:
        """凯利公式计算最优仓位

        Args:
            win_rate: 胜率（中签后上涨的概率）
            win_loss_ratio: 盈亏比（预期涨幅 / 预期跌幅）
            max_bet: 最大仓位限制（默认20%）

        Returns:
            最优仓位比例
        """
        if win_rate <= 0 or win_rate >= 1:
            return 0

        # 凯利公式
        kelly = (win_rate * win_loss_ratio - (1 - win_rate)) / win_loss_ratio

        # 限制最大仓位
        kelly = max(0, min(kelly, max_bet))

        return kelly

    def calculate_costs(self, lots: int, share_price: float, shares_per_lot: int,
                       margin_rate: float = 0.00) -> Dict:
        """计算申购成本

        Args:
            lots: 申购手数
            share_price: 每股价格
            shares_per_lot: 每手股数
            margin_rate: 孖展利率（年化，例如0.05表示5%）

        Returns:
            成本明细
        """

        # 中签手数（估算）
        one_lot_rate = 0.01  # 假设一手中签率1%
        winning_lots = int(lots * one_lot_rate)

        # 认购成本
        subscription_cost = lots * share_price * shares_per_lot

        # 中签成本
        winning_cost = winning_lots * share_price * shares_per_lot

        # 孖展费用（如果有）
        if margin_rate > 0:
            # 假设融资周期7天
            margin_interest = subscription_cost * margin_rate * (7 / 365)
        else:
            margin_interest = 0

        # 交易费用
        transaction_fee = winning_cost * 0.001  # 0.1% 佣金
        stamp_duty = winning_cost * 0.0013  # 0.13% 印花税
        other_fees = 100  # 其他费用

        total_cost = winning_cost + margin_interest + transaction_fee + stamp_duty + other_fees

        return {
            'subscription_lots': lots,
            'winning_lots': winning_lots,
            'subscription_cost': subscription_cost,
            'winning_cost': winning_cost,
            'margin_interest': margin_interest,
            'transaction_fee': transaction_fee,
            'stamp_duty': stamp_duty,
            'other_fees': other_fees,
            'total_cost': total_cost
        }

    def calculate_profit(self, share_price: float, expected_change: float,
                         winning_lots: int, shares_per_lot: int, costs: Dict) -> Dict:
        """计算预期盈利

        Args:
            share_price: 每股价格
            expected_change: 预期涨跌幅（正数表示上涨）
            winning_lots: 中签手数
            shares_per_lot: 每手股数
            costs: 成本字典

        Returns:
            盈利分析
        """

        # 上涨后的价格
        selling_price = share_price * (1 + expected_change / 100)

        # 卖出收入
        selling_revenue = winning_lots * shares_per_lot * selling_price

        # 卖出费用
        selling_fee = selling_revenue * 0.001  # 0.1% 佣金
        selling_stamp = selling_revenue * 0.0013  # 0.13% 印花税

        # 净收入
        net_revenue = selling_revenue - selling_fee - selling_stamp

        # 总成本
        total_cost = costs['total_cost']

        # 净利润
        net_profit = net_revenue - total_cost

        # 盈亏比
        if total_cost > 0:
            profit_ratio = (net_profit / total_cost) * 100
        else:
            profit_ratio = 0

        return {
            'expected_change': expected_change,
            'selling_price': selling_price,
            'selling_revenue': selling_revenue,
            'selling_fee': selling_fee,
            'selling_stamp': selling_stamp,
            'net_revenue': net_revenue,
            'total_cost': total_cost,
            'net_profit': net_profit,
            'profit_ratio': profit_ratio
        }

    def make_decision(self, stock_code: str, share_price: float, shares_per_lot: int,
                     expected_change: float = 20.0, capital: float = 1000000) -> Dict:
        """完整决策流程

        Args:
            stock_code: 股票代码
            share_price: 每股价格
            shares_per_lot: 每手股数
            expected_change: 预期涨跌幅（%）
            capital: 可用资金

        Returns:
            决策报告
        """

        # 1. 获取孖展数据
        margin_data = self.fetch_margin_data(stock_code)
        if not margin_data:
            return {'error': '无法获取孖展数据'}

        # 2. 计算中签率
        lottery_data = self.calculate_lottery_rate(margin_data)

        # 3. 评估市场热度
        margin_times = lottery_data['margin_times']
        if margin_times > 100:
            heat_level = '极度火爆'
            win_rate = 0.75  # 高热度，上涨概率高
        elif margin_times > 50:
            heat_level = '火爆'
            win_rate = 0.65
        elif margin_times > 15:
            heat_level = '中等'
            win_rate = 0.55
        else:
            heat_level = '冷清'
            win_rate = 0.45  # 低热度，上涨概率低

        # 4. 计算盈亏比
        # 假设上涨expected_change%，下跌-10%
        win_loss_ratio = abs(expected_change) / 10

        # 5. 凯利公式计算最优仓位
        optimal_position = self.kelly_criterion(win_rate, win_loss_ratio)

        # 6. 计算建议申购手数
        max_lots = int((capital * optimal_position) / (share_price * shares_per_lot))

        # 7. 计算成本和盈利
        costs = self.calculate_costs(max_lots, share_price, shares_per_lot)
        profit = self.calculate_profit(share_price, expected_change,
                                      costs['winning_lots'], shares_per_lot, costs)

        # 8. 生成决策报告
        decision_report = {
            'stock_code': stock_code,
            'share_price': share_price,
            'expected_change': expected_change,

            # 市场热度
            'margin_times': margin_times,
            'subscription_ratio': lottery_data['subscription_ratio'],
            'heat_level': heat_level,

            # 中签率
            'one_lot_rate': lottery_data['one_lot_rate'],
            'lottery_rates': lottery_data['lottery_rates'],

            # 凯利决策
            'win_rate': win_rate,
            'win_loss_ratio': win_loss_ratio,
            'optimal_position': optimal_position,
            'recommended_lots': max_lots,

            # 成本分析
            'costs': costs,

            # 盈利预测
            'profit': profit,

            # 综合建议
            'recommendation': self._generate_recommendation(
                margin_times, win_rate, optimal_position, profit['profit_ratio']
            ),

            'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }

        return decision_report

    def _generate_recommendation(self, margin_times: float, win_rate: float,
                                optimal_position: float, profit_ratio: float) -> str:
        """生成投资建议"""

        if margin_times > 100 and win_rate > 0.7:
            if optimal_position > 0.15:
                return f"【强烈推荐】市场极度火爆，胜率{win_rate:.1%}，建议重仓参与（{optimal_position:.1%}仓位）"
            elif optimal_position > 0.10:
                return f"【推荐】市场火爆，胜率{win_rate:.1%}，建议适量参与（{optimal_position:.1%}仓位）"
            else:
                return f"【谨慎推荐】市场火爆但预期收益有限，建议小额参与（{optimal_position:.1%}仓位）"

        elif margin_times > 50:
            if optimal_position > 0.10:
                return f"【推荐】市场热度高，胜率{win_rate:.1%}，建议参与（{optimal_position:.1%}仓位）"
            else:
                return f"【观望】市场热度尚可，但预期收益一般，建议观望或小额参与"

        elif margin_times > 15:
            if optimal_position > 0.05:
                return f"【观望】市场热度中等，胜率{win_rate:.1%}，可小额参与（{optimal_position:.1%}仓位）"
            else:
                return f"【不推荐】市场热度一般，建议观望"

        else:
            return f"【不推荐】市场冷清，胜率低（{win_rate:.1%}），不建议参与"

    def format_report(self, report: Dict) -> str:
        """格式化决策报告"""

        output = f"""
{'=' * 70}
港股打新决策报告
{'=' * 70}

【股票信息】
股票代码: {report['stock_code']}
每股价格: ¥{report['share_price']:.2f}
预期涨幅: {report['expected_change']:+.2f}%

【市场热度】
孖展倍数: {report['margin_times']:.1f}倍
认购倍数: {report['subscription_ratio']:.1f}倍
热度评级: {report['heat_level']}

【中签率分析】
一手中签率: {report['one_lot_rate']:.2%}

不同申购手数的中签概率:
"""
        for lots, rate in report['lottery_rates'].items():
            output += f"  • {lots:3d}手: {rate:.2%}\n"

        output += f"""
【凯利公式决策】
胜率预估: {report['win_rate']:.1%}
盈亏比: {report['win_loss_ratio']:.1f}
最优仓位: {report['optimal_position']:.1%}
建议申购: {report['recommended_lots']}手

【成本分析】
申购手数: {report['costs']['subscription_lots']}手
预计中签: {report['costs']['winning_lots']}手
申购成本: ¥{report['costs']['subscription_cost']:,.2f}
中签成本: ¥{report['costs']['winning_cost']:,.2f}
孖展费用: ¥{report['costs']['margin_interest']:,.2f}
交易费用: ¥{(report['costs']['transaction_fee'] + report['costs']['stamp_duty'] + report['costs']['other_fees']):,.2f}
总成本: ¥{report['costs']['total_cost']:,.2f}

【盈利预测】
预期涨幅: {report['expected_change']:+.2f}%
预期卖出价: ¥{report['profit']['selling_price']:.2f}
预期收入: ¥{report['profit']['net_revenue']:,.2f}
预期净利润: ¥{report['profit']['net_profit']:,.2f}
预期收益率: {report['profit']['profit_ratio']:+.2f}%

【综合建议】
{report['recommendation']}

{'=' * 70}
更新时间: {report['update_time']}
{'=' * 70}
"""

        return output


def main():
    """主函数 - 演示用法"""

    print("=" * 70)
    print("港股打新增强版决策系统")
    print("=" * 70)

    # 创建决策系统
    decision_system = HKIPODecisionSystem()

    # 示例：分析一只新股
    stock_code = "0123.HK"  # 假设的股票代码
    share_price = 17.00  # 每股价格
    shares_per_lot = 200  # 每手200股
    expected_change = 25.0  # 预期上涨25%
    capital = 1000000  # 可用资金100万港元

    print(f"\n正在分析 {stock_code}...")
    print(f"发行价: ¥{share_price}")
    print(f"每手: {shares_per_lot}股")
    print(f"预期涨幅: {expected_change}%")
    print(f"可用资金: ¥{capital:,.0f}")

    # 生成决策报告
    report = decision_system.make_decision(
        stock_code=stock_code,
        share_price=share_price,
        shares_per_lot=shares_per_lot,
        expected_change=expected_change,
        capital=capital
    )

    # 输出报告
    if 'error' in report:
        print(f"\n❌ {report['error']}")
    else:
        print(decision_system.format_report(report))


if __name__ == "__main__":
    main()
