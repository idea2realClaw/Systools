"""
运行财务估值分析
"""

import json
import sys
from financial_valuation_analyzer import FinancialValuationAnalyzer, generate_html_report

# 配置路径
financial_file = 'data/financial_data_v2.json'
vbkr_file = '../../realtime_scraper/data/vbkr_realtime_data.json'
output_file = '../../reports/港股打新分析报告（Week12）_财务估值版.html'

# 加载VBKR数据
with open(vbkr_file, 'r', encoding='utf-8') as f:
    vbkr_data = json.load(f)

# 分析估值
analyzer = FinancialValuationAnalyzer(financial_file)
result = analyzer.analyze_valuation()

# 生成HTML报告
generate_html_report(result, vbkr_data, output_file)

print(f"\n✅ 财务估值分析完成！")
print(f"📄 报告已生成：{output_file}")
print(f"📊 共分析 {result['total_stocks']} 只股票")
print(f"\n📈 估值评分排名：")
for i, stock in enumerate(result['stocks'], 1):
    print(f"  {i}. {stock['code']} {stock['name']}: {stock['valuation_score']}/100 - {stock['overall_rating']}")
