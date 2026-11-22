"""
招股书财务数据提取工具
从港股IPO招股书中提取关键财务指标，用于估值分析
"""

import pdfplumber
import re
import json
import os
from datetime import datetime
from typing import Dict, List, Optional

class FinancialDataExtractor:
    """财务数据提取器"""
    
    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.financial_data = {
            "company_name": "",
            "stock_code": "",
            "revenue_history": [],      # 历史营收（百万港元）
            "profit_history": [],        # 历史净利润（百万港元）
            "revenue_growth": [],        # 营收增长率
            "profit_growth": [],         # 净利润增长率
            "gross_margin": [],          # 毛利率
            "net_margin": [],            # 净利率
            "latest_revenue": 0,         # 最新营收
            "latest_profit": 0,          # 最新净利润
            "issuance_price": 0,         # 发行价
            "shares_outstanding": 0,     # 发行后总股本
            "market_cap": 0,             # 估值（发行价 × 总股本）
            "pe_ratio": 0,               # 市盈率
            "ps_ratio": 0,               # 市销率
            "valuation_metrics": {},
            "growth_metrics": {},
            "profitability": {},
            "notes": []
        }
    
    def extract_financials(self) -> Dict:
        """提取财务数据"""
        with pdfplumber.open(self.pdf_path) as pdf:
            # 提取公司基本信息
            self._extract_basic_info(pdf)
            
            # 提取发行信息
            self._extract_issuance_info(pdf)
            
            # 提取营收数据
            self._extract_revenue_data(pdf)
            
            # 提取利润数据
            self._extract_profit_data(pdf)
            
            # 计算增长率和估值指标
            self._calculate_metrics()
        
        return self.financial_data
    
    def _extract_basic_info(self, pdf):
        """提取基本信息"""
        # 尝试从第一页提取
        first_page = pdf.pages[0]
        text = first_page.extract_text()
        
        # 提取公司名称
        company_patterns = [
            r'公司名稱[：:]\s*(.+)',
            r'公司名称[：:]\s*(.+)',
            r'(.+)\s+招股书',
            r'(.+)\s+Prospectus'
        ]
        for pattern in company_patterns:
            match = re.search(pattern, text)
            if match:
                self.financial_data["company_name"] = match.group(1).strip()
                break
        
        # 提取股票代码
        code_patterns = [
            r'股票代號[：:]\s*(\d+)',
            r'股票代码[：:]\s*(\d+)',
            r'Stock Code[：:]\s*(\d+)',
            r'(\d{5})\.HK'
        ]
        for pattern in code_patterns:
            match = re.search(pattern, text)
            if match:
                self.financial_data["stock_code"] = match.group(1).strip()
                break
    
    def _extract_issuance_info(self, pdf):
        """提取发行信息"""
        second_page = pdf.pages[1] if len(pdf.pages) > 1 else pdf.pages[0]
        text = second_page.extract_text()
        
        # 提取发行价
        price_patterns = [
            r'最高發售價.*?每.*?(\d+\.?\d*)\s*港元',
            r'招股價\s*[：:]\s*(\d+\.?\d*)\s*港元',
            r'發售價範圍.*?(\d+\.?\d*)\s*港元',
            r'發行價\s*[：:]\s*(\d+\.?\d*)\s*港元'
        ]
        for pattern in price_patterns:
            match = re.search(pattern, text)
            if match:
                price = float(match.group(1))
                self.financial_data["issuance_price"] = price
                break
        
        # 提取总股本
        share_patterns = [
            r'發售後總股本.*?(\d+\.?\d*[亿万千]*?)\s*股',
            r'總股本.*?(\d+\.?\d*[亿万千]*?)\s*股',
            r'已發行股份.*?(\d+\.?\d*[亿万千]*?)\s*股'
        ]
        for pattern in share_patterns:
            match = re.search(pattern, text)
            if match:
                share_str = match.group(1)
                # 转换股本单位
                shares = self._parse_shares(share_str)
                self.financial_data["shares_outstanding"] = shares
                break
    
    def _parse_shares(self, share_str: str) -> int:
        """解析股数字符串，返回股数"""
        share_str = share_str.strip()
        
        # 移除中文字符
        share_str = share_str.replace('亿', '00000000').replace('千', '000').replace('万', '0000')
        
        # 提取数字
        numbers = re.findall(r'[\d.]+', share_str)
        if not numbers:
            return 0
        
        base_num = float(numbers[0])
        
        # 计算总位数
        if '亿' in share_str:
            return int(base_num * 100000000)
        elif '万' in share_str:
            return int(base_num * 10000)
        elif '千' in share_str:
            return int(base_num * 1000)
        else:
            return int(base_num)
    
    def _extract_revenue_data(self, pdf):
        """提取营收数据"""
        # 通常在财务数据章节
        for page in pdf.pages[3:15]:  # 财务数据通常在前15页
            text = page.extract_text()
            
            # 查找营收相关的表格或文本
            revenue_patterns = [
                r'營業總收入.*?(\d+\.?\d*)\s*百萬',
                r'營業收入.*?(\d+\.?\d*)\s*百萬',
                r'收入.*?(\d+\.?\d*)\s*百萬',
                r'Revenue.*?(\d+\.?\d*)\s*million'
            ]
            
            for pattern in revenue_patterns:
                matches = re.findall(pattern, text)
                if matches:
                    revenues = [float(m) for m in matches]
                    self.financial_data["revenue_history"] = revenues
                    if revenues:
                        self.financial_data["latest_revenue"] = revenues[-1]
                    break
            
            if self.financial_data["revenue_history"]:
                break
    
    def _extract_profit_data(self, pdf):
        """提取利润数据"""
        for page in pdf.pages[3:15]:
            text = page.extract_text()
            
            # 查找净利润相关的表格或文本
            profit_patterns = [
                r'淨利潤.*?(\d+\.?\d*)\s*百萬',
                r'純利.*?(\d+\.?\d*)\s*百萬',
                r'利潤總額.*?(\d+\.?\d*)\s*百萬',
                r'Net Profit.*?(\d+\.?\d*)\s*million',
                r'溢利.*?(\d+\.?\d*)\s*百萬'
            ]
            
            for pattern in profit_patterns:
                matches = re.findall(pattern, text)
                if matches:
                    profits = [float(m) for m in matches]
                    self.financial_data["profit_history"] = profits
                    if profits:
                        self.financial_data["latest_profit"] = profits[-1]
                    break
            
            if self.financial_data["profit_history"]:
                break
    
    def _calculate_metrics(self):
        """计算关键指标"""
        # 计算营收增长率
        if len(self.financial_data["revenue_history"]) >= 2:
            revenues = self.financial_data["revenue_history"]
            for i in range(1, len(revenues)):
                growth = (revenues[i] - revenues[i-1]) / revenues[i-1] * 100
                self.financial_data["revenue_growth"].append(growth)
        
        # 计算净利润增长率
        if len(self.financial_data["profit_history"]) >= 2:
            profits = self.financial_data["profit_history"]
            for i in range(1, len(profits)):
                growth = (profits[i] - profits[i-1]) / max(profits[i-1], 0.01) * 100
                self.financial_data["profit_growth"].append(growth)
        
        # 计算估值指标
        if self.financial_data["issuance_price"] > 0 and self.financial_data["shares_outstanding"] > 0:
            # 估值 = 发行价 × 总股本
            market_cap = self.financial_data["issuance_price"] * self.financial_data["shares_outstanding"] / 1000000  # 转为百万港元
            self.financial_data["market_cap"] = market_cap
            
            # 市盈率 = 估值 / 净利润
            if self.financial_data["latest_profit"] > 0:
                self.financial_data["pe_ratio"] = market_cap / self.financial_data["latest_profit"]
            
            # 市销率 = 估值 / 营收
            if self.financial_data["latest_revenue"] > 0:
                self.financial_data["ps_ratio"] = market_cap / self.financial_data["latest_revenue"]
        
        # 总结增长指标
        if self.financial_data["revenue_growth"]:
            avg_revenue_growth = sum(self.financial_data["revenue_growth"]) / len(self.financial_data["revenue_growth"])
            self.financial_data["growth_metrics"]["avg_revenue_growth"] = avg_revenue_growth
            self.financial_data["growth_metrics"]["latest_revenue_growth"] = self.financial_data["revenue_growth"][-1] if self.financial_data["revenue_growth"] else 0
        
        if self.financial_data["profit_growth"]:
            avg_profit_growth = sum(self.financial_data["profit_growth"]) / len(self.financial_data["profit_growth"])
            self.financial_data["growth_metrics"]["avg_profit_growth"] = avg_profit_growth
            self.financial_data["growth_metrics"]["latest_profit_growth"] = self.financial_data["profit_growth"][-1] if self.financial_data["profit_growth"] else 0
        
        # 总结估值指标
        self.financial_data["valuation_metrics"] = {
            "market_cap": self.financial_data["market_cap"],
            "pe_ratio": self.financial_data["pe_ratio"],
            "ps_ratio": self.financial_data["ps_ratio"]
        }
        
        # 总结盈利能力
        if self.financial_data["latest_revenue"] > 0:
            net_margin = self.financial_data["latest_profit"] / self.financial_data["latest_revenue"] * 100
            self.financial_data["profitability"]["net_margin"] = net_margin
            self.financial_data["net_margin"].append(net_margin)
        
        self.financial_data["profitability"]["latest_revenue"] = self.financial_data["latest_revenue"]
        self.financial_data["profitability"]["latest_profit"] = self.financial_data["latest_profit"]


def analyze_financial_valuation(pdf_path: str) -> Dict:
    """分析新股的财务估值合理性"""
    
    extractor = FinancialDataExtractor(pdf_path)
    data = extractor.extract_financials()
    
    # 估值合理性判断
    valuation_assessment = {
        "company": data["company_name"],
        "stock_code": data["stock_code"],
        "issuance_price": data["issuance_price"],
        "market_cap": data["market_cap"],
        
        # 增长性
        "revenue_growth": data["growth_metrics"].get("avg_revenue_growth", 0),
        "profit_growth": data["growth_metrics"].get("avg_profit_growth", 0),
        
        # 估值指标
        "pe_ratio": data["pe_ratio"],
        "ps_ratio": data["ps_ratio"],
        
        # 盈利能力
        "net_margin": data["profitability"].get("net_margin", 0),
        "latest_revenue": data["latest_revenue"],
        "latest_profit": data["latest_profit"],
        
        # 估值合理性评分
        "valuation_score": 0,
        "valuation_rating": "",
        "pricing_reasonableness": "",
        "key_factors": []
    }
    
    # 估值合理性评分逻辑
    score = 0
    factors = []
    
    # 因素1：营收增长率（30分）
    revenue_growth = data["growth_metrics"].get("avg_revenue_growth", 0)
    if revenue_growth > 50:
        score += 30
        factors.append(f"营收增长{revenue_growth:.1f}%，高成长性")
    elif revenue_growth > 30:
        score += 25
        factors.append(f"营收增长{revenue_growth:.1f}%，良好成长性")
    elif revenue_growth > 20:
        score += 20
        factors.append(f"营收增长{revenue_growth:.1f}%，稳定增长")
    elif revenue_growth > 10:
        score += 15
        factors.append(f"营收增长{revenue_growth:.1f}%，一般增长")
    elif revenue_growth > 0:
        score += 10
        factors.append(f"营收增长{revenue_growth:.1f}%，低增长")
    else:
        factors.append(f"营收负增长{revenue_growth:.1f}%，需警惕")
    
    # 因素2：净利润增长率（30分）
    profit_growth = data["growth_metrics"].get("avg_profit_growth", 0)
    if profit_growth > 50:
        score += 30
        factors.append(f"利润增长{profit_growth:.1f}%，高盈利增长")
    elif profit_growth > 30:
        score += 25
        factors.append(f"利润增长{profit_growth:.1f}%，良好盈利增长")
    elif profit_growth > 20:
        score += 20
        factors.append(f"利润增长{profit_growth:.1f}%，稳定增长")
    elif profit_growth > 10:
        score += 15
        factors.append(f"利润增长{profit_growth:.1f}%，一般增长")
    elif profit_growth > 0:
        score += 10
        factors.append(f"利润增长{profit_growth:.1f}%，低增长")
    elif data["latest_profit"] > 0:
        factors.append(f"利润下降，但仍有盈利")
    else:
        factors.append("公司尚未盈利（18A/B类公司）")
    
    # 因素3：市盈率合理性（20分）
    pe = data["pe_ratio"]
    if pe > 0 and pe < 20:
        score += 20
        factors.append(f"市盈率{pe:.1f}x，估值合理")
    elif pe > 0 and pe < 30:
        score += 15
        factors.append(f"市盈率{pe:.1f}x，估值略高")
    elif pe > 0:
        score += 10
        factors.append(f"市盈率{pe:.1f}x，估值偏高")
    else:
        factors.append("未盈利公司，用其他指标判断")
    
    # 因素4：市销率（20分）
    ps = data["ps_ratio"]
    if ps > 0 and ps < 5:
        score += 20
        factors.append(f"市销率{ps:.1f}x，估值合理")
    elif ps > 0 and ps < 10:
        score += 15
        factors.append(f"市销率{ps:.1f}x，估值略高")
    elif ps > 0:
        score += 10
        factors.append(f"市销率{ps:.1f}x，估值偏高")
    else:
        factors.append("市销率数据缺失")
    
    valuation_assessment["valuation_score"] = score
    valuation_assessment["key_factors"] = factors
    
    # 评级
    if score >= 80:
        valuation_assessment["valuation_rating"] = "🟢 估值偏低，价值洼地"
        valuation_assessment["pricing_reasonableness"] = "定价合理，建议关注"
    elif score >= 60:
        valuation_assessment["valuation_rating"] = "🟡 估值合理，正常定价"
        valuation_assessment["pricing_reasonableness"] = "定价合理，可参与"
    elif score >= 40:
        valuation_assessment["valuation_rating"] = "🟠 估值略高，谨慎参与"
        valuation_assessment["pricing_reasonableness"] = "定价偏高，谨慎申购"
    else:
        valuation_assessment["valuation_rating"] = "🔴 估值过高，风险较大"
        valuation_assessment["pricing_reasonableness"] = "定价过高，建议观望"
    
    return valuation_assessment


if __name__ == "__main__":
    # 测试
    import sys
    
    if len(sys.argv) < 2:
        print("用法: python extract_financials.py <PDF文件路径>")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    
    if not os.path.exists(pdf_path):
        print(f"错误：文件不存在 - {pdf_path}")
        sys.exit(1)
    
    result = analyze_financial_valuation(pdf_path)
    
    # 输出结果
    print(f"\n{'='*60}")
    print(f"{result['company']} ({result['stock_code']}) 财务估值分析")
    print(f"{'='*60}\n")
    
    print(f"发行价: {result['issuance_price']:.2f} 港元")
    print(f"总估值: {result['market_cap']:.0f} 百万港元")
    print(f"\n财务数据:")
    print(f"  最新营收: {result['latest_revenue']:.2f} 百万港元")
    print(f"  最新利润: {result['latest_profit']:.2f} 百万港元")
    print(f"  净利率: {result['net_margin']:.2f}%")
    print(f"\n成长性:")
    print(f"  营收增长率: {result['revenue_growth']:.2f}%")
    print(f"  利润增长率: {result['profit_growth']:.2f}%")
    print(f"\n估值指标:")
    print(f"  市盈率: {result['pe_ratio']:.1f}x")
    print(f"  市销率: {result['ps_ratio']:.1f}x")
    print(f"\n估值评级: {result['valuation_rating']}")
    print(f"定价合理性: {result['pricing_reasonableness']}")
    print(f"\n关键因素:")
    for factor in result['key_factors']:
        print(f"  • {factor}")
    print(f"\n综合评分: {result['valuation_score']}/100")
    print(f"{'='*60}\n")
