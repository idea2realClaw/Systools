"""
运行财务估值分析
"""

import json
import os
import sys

# 添加脚本路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'prospectus-analyzer', 'scripts'))

from financial_valuation_analyzer import FinancialValuationAnalyzer, generate_html_report

# 数据路径
financial_data_path = 'd:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo/prospectus-analyzer/data/financial_data_v2.json'
vbkr_data_path = 'd:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo/realtime_scraper/data/vbkr_realtime_data.json'
output_path = 'd:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo/reports/港股打新分析报告_Week12_财务版.html'

# 加载VBKR数据
with open(vbkr_data_path, 'r', encoding='utf-8') as f:
    vbkr_data = json.load(f)

# 分析估值
analyzer = FinancialValuationAnalyzer(financial_data_path)
result = analyzer.analyze_valuation()

# 生成HTML报告
generate_html_report(result, vbkr_data, output_path)

print(f"\n✅ 财务估值分析完成！")
print(f"📄 报告已生成：{output_path}")
print(f"📊 共分析 {result['total_stocks']} 只股票")
print(f"\n📈 评分排行：")
for stock in result['stocks']:
    print(f"  {stock['code']} {stock['name']}: {stock['valuation_score']}/100 - {stock['overall_rating']}")
