#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票财报分析工具
获取并分析股票的季度/年度财务报表
"""

import yfinance as yf
import pandas as pd
from datetime import datetime
from typing import Dict, List, Optional


class FinancialAnalyzer:
    """财报分析器"""

    def __init__(self):
        pass

    def normalize_symbol(self, symbol: str) -> str:
        """标准化股票代码"""
        symbol = symbol.upper().strip()

        # 常见股票名称映射
        name_map = {
            '腾讯': '0700.HK',
            '阿里巴巴': '9988.HK',
            '美团': '3690.HK',
            '小米': '1810.HK',
            '京东': '9618.HK',
            '苹果': 'AAPL',
            '微软': 'MSFT',
            '谷歌': 'GOOGL',
            '亚马逊': 'AMZN',
            '特斯拉': 'TSLA',
            '英伟达': 'NVDA',
            '高通': 'QCOM',
            'AMD': 'AMD',
            '贵州茅台': '600519.SS',
            '宁德时代': '300750.SZ',
        }

        if symbol in name_map:
            symbol = name_map[symbol]

        # 美股去掉.US后缀
        if '.US' in symbol:
            symbol = symbol.replace('.US', '')

        return symbol

    def get_financials(self, symbol: str, period: str = 'quarter') -> Dict:
        """
        获取财务报表

        Args:
            symbol: 股票代码
            period: 'quarter' 或 'annual'

        Returns:
            财报数据字典
        """
        symbol = self.normalize_symbol(symbol)

        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info

            # 获取基本信息
            name = info.get('longName', info.get('shortName', symbol))
            currency = info.get('financialCurrency', 'USD')

            # 获取财务数据
            if period == 'quarter':
                # 季度数据
                financials = ticker.quarterly_income_stmt
                balance_sheet = ticker.quarterly_balance_sheet
                cash_flow = ticker.quarterly_cash_flow
            else:
                # 年度数据
                financials = ticker.income_stmt
                balance_sheet = ticker.balance_sheet
                cash_flow = ticker.cash_flow

            if financials.empty:
                return {
                    'symbol': symbol,
                    'name': name,
                    'error': '无法获取财务数据',
                    'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }

            # 最新一期数据
            latest = financials.iloc[:, 0]  # 最新季度

            # 核心数据
            result = {
                'symbol': symbol,
                'name': name,
                'currency': currency,
                'period': period,
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            }

            # 损益表数据
            result['total_revenue'] = self._safe_get_value(latest, 'Total Revenue')
            result['gross_profit'] = self._safe_get_value(latest, 'Gross Profit')
            result['operating_income'] = self._safe_get_value(latest, 'Operating Income')
            result['net_income'] = self._safe_get_value(latest, 'Net Income')
            result['eps'] = info.get('trailingEps', 0)

            # 计算指标
            if result['total_revenue'] and result['total_revenue'] != 0:
                result['gross_margin'] = (result['gross_profit'] / result['total_revenue'] * 100) if result['gross_profit'] else 0
                result['operating_margin'] = (result['operating_income'] / result['total_revenue'] * 100) if result['operating_income'] else 0
                result['net_margin'] = (result['net_income'] / result['total_revenue'] * 100) if result['net_income'] else 0

            # 资产负债表数据
            if not balance_sheet.empty:
                latest_bs = balance_sheet.iloc[:, 0]
                result['total_assets'] = self._safe_get_value(latest_bs, 'Total Assets')
                result['total_liab'] = self._safe_get_value(latest_bs, 'Total Liab')
                result['cash_equivalents'] = self._safe_get_value(latest_bs, 'Cash And Cash Equivalents')
                result['current_assets'] = self._safe_get_value(latest_bs, 'Total Current Assets')
                result['current_liab'] = self._safe_get_value(latest_bs, 'Total Current Liabilities')

                # 计算偿债能力指标
                if result['total_assets'] and result['total_assets'] != 0:
                    result['debt_ratio'] = (result['total_liab'] / result['total_assets'] * 100) if result['total_liab'] else 0

                if result['current_liab'] and result['current_liab'] != 0:
                    result['current_ratio'] = (result['current_assets'] / result['current_liab']) if result['current_assets'] else 0

            # 现金流数据
            if not cash_flow.empty:
                latest_cf = cash_flow.iloc[:, 0]
                result['operating_cashflow'] = self._safe_get_value(latest_cf, 'Operating Cash Flow')
                result['capital_expenditure'] = self._safe_get_value(latest_cf, 'Capital Expenditure')
                result['free_cashflow'] = result['operating_cashflow'] - abs(result['capital_expenditure']) if result['operating_cashflow'] and result['capital_expenditure'] else 0

            # 估值指标
            result['roe'] = info.get('returnOnEquity', 0) * 100 if info.get('returnOnEquity') else 0
            result['roa'] = info.get('returnOnAssets', 0) * 100 if info.get('returnOnAssets') else 0

            return result

        except Exception as e:
            return {
                'symbol': symbol,
                'error': str(e),
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }

    def get_historical_financials(self, symbol: str, quarters: int = 4) -> pd.DataFrame:
        """
        获取历史财务数据

        Args:
            symbol: 股票代码
            quarters: 季度数量

        Returns:
            历史财务数据DataFrame
        """
        symbol = self.normalize_symbol(symbol)

        try:
            ticker = yf.Ticker(symbol)
            financials = ticker.quarterly_financials

            if financials.empty:
                return pd.DataFrame()

            # 取最近N个季度
            hist = financials.iloc[:, :quarters].T
            hist.columns = ['Total_Revenue', 'Gross_Profit', 'Operating_Income', 'Net_Income']

            # 计算同比增长
            hist['Revenue_YoY'] = hist['Total_Revenue'].pct_change() * 100
            hist['Income_YoY'] = hist['Net_Income'].pct_change() * 100

            return hist

        except Exception as e:
            print(f"获取历史财务数据失败: {e}")
            return pd.DataFrame()

    def analyze_financial_health(self, data: Dict) -> Dict:
        """
        分析财务健康度

        Args:
            data: 财报数据

        Returns:
            健康度评分和评级
        """
        scores = {}
        total_score = 0

        # 1. 盈利能力（30分）
        profit_score = 0
        gross_margin = data.get('gross_margin', 0)
        net_margin = data.get('net_margin', 0)
        roe = data.get('roe', 0)

        # 毛利率评分
        if gross_margin > 50:
            profit_score += 10
        elif gross_margin > 30:
            profit_score += 7
        elif gross_margin > 10:
            profit_score += 4
        else:
            profit_score += 2

        # 净利率评分
        if net_margin > 15:
            profit_score += 10
        elif net_margin > 5:
            profit_score += 7
        elif net_margin > 0:
            profit_score += 4
        else:
            profit_score += 2

        # ROE评分
        if roe > 15:
            profit_score += 10
        elif roe > 10:
            profit_score += 7
        elif roe > 5:
            profit_score += 4
        else:
            profit_score += 2

        scores['盈利能力'] = profit_score
        total_score += profit_score

        # 2. 偿债能力（20分）
        debt_score = 0
        debt_ratio = data.get('debt_ratio', 0)
        current_ratio = data.get('current_ratio', 0)

        # 资产负债率评分
        if debt_ratio < 50:
            debt_score += 10
        elif debt_ratio < 70:
            debt_score += 7
        elif debt_ratio < 90:
            debt_score += 4
        else:
            debt_score += 2

        # 流动比率评分
        if current_ratio > 2:
            debt_score += 10
        elif current_ratio > 1:
            debt_score += 7
        elif current_ratio > 0.5:
            debt_score += 4
        else:
            debt_score += 2

        scores['偿债能力'] = debt_score
        total_score += debt_score

        # 3. 成长性（25分）
        growth_score = 15  # 暂时给基础分
        scores['成长性'] = growth_score
        total_score += growth_score

        # 4. 现金流（25分）
        cash_score = 0
        operating_cf = data.get('operating_cashflow', 0)
        free_cf = data.get('free_cashflow', 0)

        # 经营现金流
        if operating_cf > 0:
            cash_score += 10
        else:
            cash_score += 5

        # 自由现金流
        if free_cf > 0:
            cash_score += 10
        else:
            cash_score += 5

        # 现金充足度
        cash_eq = data.get('cash_equivalents', 0)
        if cash_eq > 1_000_000_000:  # 10亿以上
            cash_score += 5
        elif cash_eq > 100_000_000:  # 1亿以上
            cash_score += 3
        else:
            cash_score += 2

        scores['现金流'] = cash_score
        total_score += cash_score

        # 综合评分
        total_score = min(100, max(0, total_score))

        # 评级
        if total_score >= 80:
            grade = 'A级 - 财务状况优秀'
        elif total_score >= 60:
            grade = 'B级 - 财务状况良好'
        elif total_score >= 40:
            grade = 'C级 - 财务状况一般'
        else:
            grade = 'D级 - 财务状况较差'

        return {
            'total_score': total_score,
            'grade': grade,
            'scores': scores
        }

    def _safe_get_value(self, series, key: str):
        """安全获取Series中的值"""
        try:
            if key in series.index:
                value = series[key]
                if pd.isna(value):
                    return 0
                return float(value)
            return 0
        except:
            return 0

    def format_financials_output(self, data: Dict) -> str:
        """格式化财报输出"""
        if 'error' in data:
            return f"查询失败：{data['symbol']} - {data['error']}"

        name = data['name']
        symbol = data['symbol']
        currency = data['currency']
        update_time = data['update_time']

        output = f"""
{name} ({symbol}) 最新财报
{'='*60}

 【财季度概况】
  报告期：最新季度
  报告类型：季度财报

 【核心财务数据】
  营业收入：{self._format_number(data.get('total_revenue', 0))} {currency}
  毛利润：{self._format_number(data.get('gross_profit', 0))} {currency}
  毛利率：{data.get('gross_margin', 0):.1f}%
  营业利润：{self._format_number(data.get('operating_income', 0))} {currency}
  营业利润率：{data.get('operating_margin', 0):.1f}%
  净利润：{self._format_number(data.get('net_income', 0))} {currency}
  净利率：{data.get('net_margin', 0):.1f}%
  每股收益(EPS)：{data.get('eps', 0):.2f} {currency}

 【关键指标】
  ROE：{data.get('roe', 0):.1f}%
  ROA：{data.get('roa', 0):.1f}%
  资产负债率：{data.get('debt_ratio', 0):.1f}%
  流动比率：{data.get('current_ratio', 0):.2f}

 【现金流】
  经营现金流：{self._format_number(data.get('operating_cashflow', 0))} {currency}
  资本支出：{self._format_number(abs(data.get('capital_expenditure', 0)))} {currency}
  自由现金流：{self._format_number(data.get('free_cashflow', 0))} {currency}
  现金及等价物：{self._format_number(data.get('cash_equivalents', 0))} {currency}

 更新时间：{update_time}
{'='*60}
"""

        return output

    def _format_number(self, value: float) -> str:
        """格式化数字显示"""
        if abs(value) >= 1_000_000_000:
            return f"{value/1_000_000_000:.2f}亿"
        elif abs(value) >= 1_000_000:
            return f"{value/1_000_000:.2f}百万"
        elif abs(value) >= 1_000:
            return f"{value/1_000:.2f}千"
        else:
            return f"{value:.2f}"


def main():
    """主函数 - 演示用法"""
    analyzer = FinancialAnalyzer()

    print("=" * 70)
    print("股票财报分析工具 v1.0")
    print("=" * 70)

    # 示例1：获取QCOM财报
    print("\n【示例1：获取高通财报】")
    data = analyzer.get_financials('QCOM', 'quarter')
    print(analyzer.format_financials_output(data))

    # 示例2：财务健康度分析
    print("\n【示例2：财务健康度分析】")
    health = analyzer.analyze_financial_health(data)
    print(f"\n财务健康度评分：{health['total_score']}/100")
    print(f"评级：{health['grade']}")
    print("\n各维度得分：")
    for key, score in health['scores'].items():
        print(f"  {key}：{score}分")


if __name__ == "__main__":
    main()
