#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
港股打新分析工具
基于多因子打分模型的港股IPO分析助手
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict
from enum import Enum
import json


class Recommendation(Enum):
    """申购建议等级"""
    HEAVY = "重仓"
    MODERATE = "适量"
    LIGHT = "轻仓"
    SKIP = "放弃"


@dataclass
class CompanyFundamentals:
    """公司基本面数据"""
    pe_ratio: float = 0.0  # 发行市盈率
    industry_avg_pe: float = 0.0  # 行业平均PE
    revenue_growth_3y: float = 0.0  # 近三年营收复合增长率
    gross_margin: float = 0.0  # 毛利率
    industry: str = ""  # 所属行业
    is_profitable: bool = True  # 是否盈利
    
    def calculate_score(self) -> int:
        """计算基本面得分（0-30分）"""
        score = 0
        
        # PE评分（10分）
        if self.pe_ratio > 0 and self.industry_avg_pe > 0:
            pe_ratio_val = self.pe_ratio / self.industry_avg_pe
            if pe_ratio_val < 0.8:
                score += 10
            elif pe_ratio_val <= 1.2:
                score += 6
            else:
                score += 2
        else:
            score += 5  # 无法判断时给中等分
        
        # 营收增长评分（10分）
        if self.revenue_growth_3y > 30:
            score += 10
        elif self.revenue_growth_3y > 10:
            score += 6
        else:
            score += 2
        
        # 毛利率评分（10分）
        if self.gross_margin > 40:
            score += 10
        elif self.gross_margin > 20:
            score += 6
        else:
            score += 2
        
        return score


@dataclass
class MarketSentiment:
    """市场热度数据"""
    public_subscription_ratio: float = 0.0  # 公开发售超额认购倍数
    cornerstone_investors: List[Dict] = field(default_factory=list)  # 基石投资者
    cornerstone_ratio: float = 0.0  # 基石投资者认购比例
    sponsor_name: str = ""  # 保荐人
    sponsor_success_rate: float = 0.0  # 保荐人历史首日上涨率
    
    def calculate_score(self) -> int:
        """计算市场热度得分（0-40分）"""
        score = 0
        
        # 认购倍数评分（20分）
        if self.public_subscription_ratio > 100:
            score += 20
        elif self.public_subscription_ratio > 20:
            score += 16
        elif self.public_subscription_ratio > 5:
            score += 12
        else:
            score += 4
        
        # 基石投资者评分（10分）
        if self.cornerstone_ratio >= 30 and self.cornerstone_ratio <= 50:
            # 理想的基石比例
            top_tier = any(['主权基金' in str(c) or '大型机构' in str(c) for c in self.cornerstone_investors])
            score += 10 if top_tier else 6
        elif self.cornerstone_ratio > 0:
            score += 4
        else:
            score += 2
        
        # 保荐人历史评分（10分）
        if self.sponsor_success_rate > 70:
            score += 10
        elif self.sponsor_success_rate > 50:
            score += 6
        else:
            score += 2
        
        return score


@dataclass
class OfferingTerms:
    """发行条款数据"""
    has_greenshoe: bool = False  # 是否有绿鞋机制
    greenshoe_ratio: float = 0.0  # 绿鞋比例
    lot_size: int = 0  # 每手股数
    lot_price: float = 0.0  # 每手金额
    price_range_low: float = 0.0  # 发行价下限
    price_range_high: float = 0.0  # 发行价上限
    
    def calculate_score(self) -> int:
        """计算发行条款得分（0-30分）"""
        score = 0
        
        # 绿鞋机制评分（15分）
        if self.has_greenshoe and self.greenshoe_ratio >= 15:
            score += 15
        elif self.has_greenshoe:
            score += 9
        else:
            score += 3
        
        # 入场费评分（15分）
        if self.lot_price < 10000:
            score += 15
        elif self.lot_price < 20000:
            score += 9
        else:
            score += 3
        
        return score


@dataclass
class IPOAnalysis:
    """港股IPO完整分析"""
    company_name: str  # 公司名称
    stock_code: str  # 股票代码
    listing_date: str  # 上市日期
    
    fundamentals: CompanyFundamentals
    sentiment: MarketSentiment
    offering: OfferingTerms
    
    # 计算属性
    total_score: int = 0
    recommendation: str = ""
    risk_factors: List[str] = field(default_factory=list)
    
    def analyze(self) -> 'IPOAnalysis':
        """执行完整分析"""
        # 计算各维度得分
        fund_score = self.fundamentals.calculate_score()
        sent_score = self.sentiment.calculate_score()
        offer_score = self.offering.calculate_score()
        
        self.total_score = fund_score + sent_score + offer_score
        
        # 检查一票否决项
        self.risk_factors = self._check_deal_breakers()
        
        # 生成建议
        if self.risk_factors:
            self.recommendation = Recommendation.SKIP.value
        else:
            if self.total_score >= 80:
                self.recommendation = Recommendation.HEAVY.value
            elif self.total_score >= 60:
                self.recommendation = Recommendation.MODERATE.value
            elif self.total_score >= 40:
                self.recommendation = Recommendation.LIGHT.value
            else:
                self.recommendation = Recommendation.SKIP.value
        
        return self
    
    def _check_deal_breakers(self) -> List[str]:
        """检查一票否决项"""
        risks = []
        
        # PE过高
        if (self.fundamentals.pe_ratio > 0 and 
            self.fundamentals.industry_avg_pe > 0 and
            self.fundamentals.pe_ratio > self.fundamentals.industry_avg_pe * 1.5):
            risks.append("发行PE显著高于行业平均50%以上")
        
        # 持续亏损
        if not self.fundamentals.is_profitable:
            risks.append("公司目前处于亏损状态")
        
        # 认购不足
        if self.sentiment.public_subscription_ratio < 1:
            risks.append("公开发售认购不足")
        
        # 保荐人表现差
        if self.sentiment.sponsor_success_rate < 40:
            risks.append("保荐人历史首日破发率过高")
        
        return risks
    
    def to_report(self) -> str:
        """生成分析报告"""
        report = f"""
╔══════════════════════════════════════════════════════════════╗
║           港股打新分析报告                                    ║
╚══════════════════════════════════════════════════════════════╝

【{self.company_name} ({self.stock_code})】

一、基本信息
  上市日期: {self.listing_date}
  发行价区间: {self.offering.price_range_low:.2f} - {self.offering.price_range_high:.2f} 港元
  每手金额: 约{self.offering.lot_price:,.0f} 港元

二、多维度评分
  ┌─────────────────────────────────────────┐
  │ 维度           │ 得分    │ 权重        │
  ├─────────────────────────────────────────┤
  │ 公司基本面     │ {self.fundamentals.calculate_score():2d}/30  │ 30%        │
  │ 市场热度       │ {self.sentiment.calculate_score():2d}/40  │ 40%        │
  │ 发行条款       │ {self.offering.calculate_score():2d}/30  │ 30%        │
  ├─────────────────────────────────────────┤
  │ 综合得分       │ {self.total_score:2d}/100 │            │
  └─────────────────────────────────────────┘

三、关键数据
  超额认购倍数: {self.sentiment.public_subscription_ratio:.1f}倍
  基石投资者: 认购{self.sentiment.cornerstone_ratio:.1f}%
  保荐人: {self.sentiment.sponsor_name} (历史首日上涨率{self.sentiment.sponsor_success_rate:.1f}%)
  绿鞋机制: {'有 (' + str(self.offering.greenshoe_ratio) + '%)' if self.offering.has_greenshoe else '无'}

四、申购建议
  【{self.recommendation}】
  
  评分解读:
  """
        
        if self.total_score >= 80:
            report += "  • 综合得分优秀，各项维度表现良好\n"
            report += "  • 建议积极参与，可配置较重仓位\n"
        elif self.total_score >= 60:
            report += "  • 综合得分良好，具备参与价值\n"
            report += "  • 建议适量参与，控制单只仓位\n"
        elif self.total_score >= 40:
            report += "  • 综合得分一般，存在一定风险\n"
            report += "  • 建议轻仓试探或观望\n"
        else:
            report += "  • 综合得分较低，风险大于机会\n"
            report += "  • 建议放弃申购\n"
        
        if self.risk_factors:
            report += "\n五、风险提示（一票否决项）\n"
            for i, risk in enumerate(self.risk_factors, 1):
                report += f"  {i}. ⚠️ {risk}\n"
        
        report += """
六、操作建议
  1. 申购时间: 建议在招股期中段申购，避开首尾
  2. 资金配置: 单只新股不超过总资金的20%
  3. 卖出策略: 首日开盘如涨幅>30%可考虑部分止盈
  4. 止损线: 首日破发超过10%建议果断止损

═══════════════════════════════════════════════════════════════
免责声明: 本分析仅供参考，不构成投资建议。投资有风险，入市需谨慎。
═══════════════════════════════════════════════════════════════
"""
        return report


def create_sample_analysis() -> IPOAnalysis:
    """创建示例分析（用于演示）"""
    return IPOAnalysis(
        company_name="示例科技",
        stock_code="01234.HK",
        listing_date="2025-04-01",
        fundamentals=CompanyFundamentals(
            pe_ratio=25.0,
            industry_avg_pe=30.0,
            revenue_growth_3y=35.0,
            gross_margin=45.0,
            industry="科技/软件",
            is_profitable=True
        ),
        sentiment=MarketSentiment(
            public_subscription_ratio=85.0,
            cornerstone_investors=[{"name": "某主权基金", "amount": "5亿港元"}],
            cornerstone_ratio=35.0,
            sponsor_name="某大型投行",
            sponsor_success_rate=65.0
        ),
        offering=OfferingTerms(
            has_greenshoe=True,
            greenshoe_ratio=15.0,
            lot_size=500,
            lot_price=12500.0,
            price_range_low=24.0,
            price_range_high=26.0
        )
    )


if __name__ == "__main__":
    # 演示用法
    print("港股打新分析工具 v1.0")
    print("=" * 50)
    
    # 创建示例分析
    analysis = create_sample_analysis()
    analysis.analyze()
    
    # 输出报告到文件避免编码问题
    report = analysis.to_report()
    with open('analysis_report.txt', 'w', encoding='utf-8') as f:
        f.write(report)
    print("分析报告已保存到 analysis_report.txt")
    print(report)
