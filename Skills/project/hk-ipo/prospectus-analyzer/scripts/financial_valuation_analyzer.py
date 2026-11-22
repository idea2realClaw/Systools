"""
财务估值分析工具 v2.0
基于招股书真实财务数据，分析新股定价合理性
"""

import json
import os
from typing import Dict, List
from datetime import datetime

class FinancialValuationAnalyzer:
    """财务估值分析器"""
    
    def __init__(self, financial_data_path: str):
        self.data_path = financial_data_path
        self.stocks = []
        self.load_data()
    
    def load_data(self):
        """加载财务数据"""
        with open(self.data_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            self.stocks = data.get('stocks', [])
    
    def analyze_valuation(self) -> Dict:
        """分析所有股票的估值合理性"""
        results = []
        
        for stock in self.stocks:
            analysis = self.analyze_single_stock(stock)
            results.append(analysis)
        
        # 按估值评分排序
        results.sort(key=lambda x: x['valuation_score'], reverse=True)
        
        return {
            'total_stocks': len(results),
            'analysis_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'stocks': results
        }
    
    def analyze_single_stock(self, stock: Dict) -> Dict:
        """分析单只股票的估值合理性"""
        
        # 初始化评分
        score = 0
        max_score = 100
        factors = []
        
        # ========== 评分系统 ==========
        
        # 1. 营收增长率（30分）
        revenue_growth = stock.get('avg_revenue_growth', 0)
        if revenue_growth > 50:
            score += 30
            rating = "🟢 高成长"
            factors.append(f"✅ 营收增长{revenue_growth:.1f}%，高成长性")
        elif revenue_growth > 30:
            score += 25
            rating = "🟢 良好成长"
            factors.append(f"✅ 营收增长{revenue_growth:.1f}%，良好成长")
        elif revenue_growth > 20:
            score += 20
            rating = "🟡 稳定增长"
            factors.append(f"⚠️ 营收增长{revenue_growth:.1f}%，稳定增长")
        elif revenue_growth > 10:
            score += 15
            rating = "🟡 一般增长"
            factors.append(f"⚠️ 营收增长{revenue_growth:.1f}%，一般增长")
        elif revenue_growth > 0:
            score += 10
            rating = "🟠 低增长"
            factors.append(f"⚠️ 营收增长{revenue_growth:.1f}%，低增长")
        else:
            rating = "🔴 负增长"
            factors.append(f"❌ 营收负增长{revenue_growth:.1f}%")
        
        stock['revenue_growth_rating'] = rating
        
        # 2. 盈利能力（25分）
        latest_profit = stock.get('latest_profit', 0)
        net_margin = stock.get('net_margin', 0)
        
        if latest_profit > 0 and net_margin > 10:
            score += 25
            factors.append(f"✅ 净利率{net_margin:.1f}%，盈利能力强")
        elif latest_profit > 0 and net_margin > 5:
            score += 20
            factors.append(f"✅ 净利率{net_margin:.1f}%，盈利良好")
        elif latest_profit > 0:
            score += 15
            factors.append(f"⚠️ 净利率{net_margin:.1f}%，盈利一般")
        elif stock.get('stage', '') in ['18A生物科技', '18C特专科技']:
            # 18A/18C公司，亏损是正常的
            score += 10
            factors.append(f"⚠️ {stock['stage']}公司，目前亏损符合预期")
        else:
            score += 5
            factors.append(f"❌ 净亏损，需关注盈利进度")
        
        # 3. 估值合理性（25分）
        pe_ratio = stock.get('pe_ratio', 0)
        ps_ratio = stock.get('ps_ratio', 0)
        stage = stock.get('stage', '')
        
        # 对于18A/18C公司，主要看PS比率
        if stage in ['18A生物科技', '18C特专科技']:
            if ps_ratio > 0 and ps_ratio < 30:
                score += 25
                factors.append(f"✅ 市销率{ps_ratio:.1f}x，估值合理")
            elif ps_ratio > 0 and ps_ratio < 60:
                score += 20
                factors.append(f"⚠️ 市销率{ps_ratio:.1f}x，估值略高")
            else:
                score += 10
                factors.append(f"❌ 市销率{ps_ratio:.1f}x，估值偏高")
        else:
            # 盈利公司，主要看PE比率
            if pe_ratio > 0 and pe_ratio < 30:
                score += 25
                factors.append(f"✅ 市盈率{pe_ratio:.1f}x，估值合理")
            elif pe_ratio > 0 and pe_ratio < 60:
                score += 20
                factors.append(f"⚠️ 市盈率{pe_ratio:.1f}x，估值略高")
            else:
                score += 10
                factors.append(f"❌ 市盈率{pe_ratio:.1f}x，估值偏高")
        
        # 4. 行业赛道（20分）
        industry = stock.get('industry', '')
        hot_industries = ['AI视觉', '机器人', '半导体', '生物医药', '新能源']
        
        if any(keyword in industry for keyword in hot_industries):
            score += 20
            factors.append(f"✅ {industry}赛道，政策支持，前景好")
        else:
            score += 15
            factors.append(f"⚠️ {industry}赛道，一般")
        
        # ========== 评级判断 ==========
        
        if score >= 80:
            overall_rating = "🟢 定价合理，价值洼地"
            recommendation = "建议重仓参与"
        elif score >= 60:
            overall_rating = "🟡 定价合理，正常估值"
            recommendation = "建议适度参与"
        elif score >= 40:
            overall_rating = "🟠 定价略高，谨慎参与"
            recommendation = "建议少量参与"
        else:
            overall_rating = "🔴 定价过高，风险较大"
            recommendation = "建议观望或放弃"
        
        # ========== 构建分析结果 ==========
        
        return {
            'code': stock['code'],
            'name': stock['name'],
            'name_en': stock['name_en'],
            'issuance_price': stock['issuance_price'],
            'market_cap': stock['market_cap'],
            
            # 财务数据
            'latest_revenue': stock['latest_revenue'],
            'latest_profit': stock['latest_profit'],
            'net_margin': stock['net_margin'],
            
            # 成长性
            'avg_revenue_growth': stock['avg_revenue_growth'],
            'avg_profit_growth': stock['avg_profit_growth'],
            'revenue_growth_rating': stock.get('revenue_growth_rating', ''),
            
            # 估值指标
            'pe_ratio': stock['pe_ratio'],
            'ps_ratio': stock['ps_ratio'],
            
            # 行业信息
            'industry': stock['industry'],
            'stage': stock['stage'],
            
            # 分析结果
            'valuation_score': score,
            'overall_rating': overall_rating,
            'recommendation': recommendation,
            'key_factors': factors,
            'notes': stock.get('notes', '')
        }


def generate_html_report(analysis_result: Dict, vbkr_data: Dict, output_path: str):
    """生成HTML格式的财务估值分析报告"""
    
    html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>港股打新分析报告（Week12）- 财务估值版</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 40px 20px;
            line-height: 1.6;
        }}
        
        .container {{
            max-width: 1400px;
            margin: 0 auto;
        }}
        
        .header {{
            background: white;
            padding: 30px;
            border-radius: 15px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.1);
            margin-bottom: 30px;
            text-align: center;
        }}
        
        .header h1 {{
            color: #667eea;
            font-size: 2.5em;
            margin-bottom: 10px;
        }}
        
        .header .subtitle {{
            color: #666;
            font-size: 1.1em;
        }}
        
        .header .meta {{
            color: #999;
            font-size: 0.9em;
            margin-top: 15px;
        }}
        
        .summary {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        
        .summary-card {{
            background: white;
            padding: 25px;
            border-radius: 12px;
            box-shadow: 0 5px 20px rgba(0,0,0,0.1);
            text-align: center;
        }}
        
        .summary-card .number {{
            font-size: 2.5em;
            font-weight: bold;
            color: #667eea;
            margin: 10px 0;
        }}
        
        .summary-card .label {{
            color: #666;
            font-size: 0.95em;
        }}
        
        .stocks-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
            gap: 25px;
            margin-bottom: 30px;
        }}
        
        .stock-card {{
            background: white;
            border-radius: 15px;
            overflow: hidden;
            box-shadow: 0 5px 20px rgba(0,0,0,0.1);
            transition: transform 0.3s;
        }}
        
        .stock-card:hover {{
            transform: translateY(-5px);
        }}
        
        .stock-header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        
        .stock-header .name {{
            font-size: 1.4em;
            font-weight: bold;
        }}
        
        .stock-header .code {{
            font-size: 1em;
            opacity: 0.9;
        }}
        
        .stock-body {{
            padding: 20px;
        }}
        
        .rating-badge {{
            display: inline-block;
            padding: 8px 16px;
            border-radius: 20px;
            font-weight: bold;
            margin-bottom: 15px;
        }}
        
        .rating-green {{
            background: #d4edda;
            color: #155724;
        }}
        
        .rating-yellow {{
            background: #fff3cd;
            color: #856404;
        }}
        
        .rating-orange {{
            background: #ffe5d9;
            color: #a52a2a;
        }}
        
        .rating-red {{
            background: #f8d7da;
            color: #721c24;
        }}
        
        .data-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
            margin-bottom: 15px;
        }}
        
        .data-item {{
            background: #f8f9fa;
            padding: 10px;
            border-radius: 8px;
        }}
        
        .data-item .label {{
            font-size: 0.8em;
            color: #666;
            margin-bottom: 4px;
        }}
        
        .data-item .value {{
            font-size: 1.1em;
            font-weight: bold;
            color: #333;
        }}
        
        .factors {{
            background: #f8f9fa;
            padding: 15px;
            border-radius: 8px;
            margin-top: 15px;
        }}
        
        .factors h4 {{
            color: #667eea;
            margin-bottom: 10px;
        }}
        
        .factors ul {{
            list-style: none;
            padding-left: 0;
        }}
        
        .factors li {{
            padding: 5px 0;
            font-size: 0.9em;
            border-bottom: 1px solid #e9ecef;
        }}
        
        .factors li:last-child {{
            border-bottom: none;
        }}
        
        .score-section {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px;
            border-radius: 8px;
            margin-top: 15px;
            text-align: center;
        }}
        
        .score-section .score {{
            font-size: 2.5em;
            font-weight: bold;
        }}
        
        .score-section .label {{
            font-size: 0.9em;
            opacity: 0.9;
        }}
        
        .notes {{
            background: #fff3cd;
            border-left: 4px solid #ffc107;
            padding: 12px;
            margin-top: 15px;
            border-radius: 4px;
            font-size: 0.9em;
            color: #856404;
        }}
        
        .footer {{
            text-align: center;
            color: white;
            padding: 30px;
            font-size: 0.9em;
            opacity: 0.9;
        }}
        
        @media (max-width: 768px) {{
            .stocks-grid {{
                grid-template-columns: 1fr;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 港股打新分析报告（Week12）</h1>
            <div class="subtitle">基于招股书真实财务数据的估值分析</div>
            <div class="meta">
                生成时间：{analysis_result['analysis_time']} | 
                数据来源：招股书 + VBKR官网
            </div>
        </div>
        
        <div class="summary">
            <div class="summary-card">
                <div class="number">{analysis_result['total_stocks']}</div>
                <div class="label">分析股票数量</div>
            </div>
            <div class="summary-card">
                <div class="number">财务数据</div>
                <div class="label">分析维度</div>
            </div>
            <div class="summary-card">
                <div class="number">估值合理性</div>
                <div class="label">核心指标</div>
            </div>
        </div>
        
        <div class="stocks-grid">
"""
    
    # 添加每只股票的卡片
    for stock in analysis_result['stocks']:
        # 评级颜色
        if '🟢' in stock['overall_rating']:
            rating_class = 'rating-green'
        elif '🟡' in stock['overall_rating']:
            rating_class = 'rating-yellow'
        elif '🟠' in stock['overall_rating']:
            rating_class = 'rating-orange'
        else:
            rating_class = 'rating-red'
        
        # VBKR孖展数据
        vbkr_stock = next((s for s in vbkr_data.get('stocks', []) if s['stock_code'] == stock['code']), {})
        margin = vbkr_stock.get('margin_ratio', 0)
        margin_display = f"{margin:.0f}x" if margin > 0 else "N/A"
        
        html_content += f"""
            <div class="stock-card">
                <div class="stock-header">
                    <div>
                        <div class="name">{stock['name']}</div>
                        <div class="code">{stock['code']} | {stock['industry']}</div>
                    </div>
                    <div class="score">{stock['valuation_score']}</div>
                </div>
                
                <div class="stock-body">
                    <div class="rating-badge {rating_class}">
                        {stock['overall_rating']}
                    </div>
                    
                    <div class="data-grid">
                        <div class="data-item">
                            <div class="label">发行价</div>
                            <div class="value">{stock['issuance_price']:.2f} 港元</div>
                        </div>
                        <div class="data-item">
                            <div class="label">总估值</div>
                            <div class="value">{stock['market_cap']:.0f} 百万港元</div>
                        </div>
                        <div class="data-item">
                            <div class="label">最新营收</div>
                            <div class="value">{stock['latest_revenue']:.1f} 百万港元</div>
                        </div>
                        <div class="data-item">
                            <div class="label">最新利润</div>
                            <div class="value">{stock['latest_profit']:.1f} 百万港元</div>
                        </div>
                        <div class="data-item">
                            <div class="label">营收增长率</div>
                            <div class="value">{stock['avg_revenue_growth']:.1f}%</div>
                        </div>
                        <div class="data-item">
                            <div class="label">净利率</div>
                            <div class="value">{stock['net_margin']:.1f}%</div>
                        </div>
                        <div class="data-item">
                            <div class="label">市盈率</div>
                            <div class="value">{stock['pe_ratio']:.1f}x</div>
                        </div>
                        <div class="data-item">
                            <div class="label">市销率</div>
                            <div class="value">{stock['ps_ratio']:.1f}x</div>
                        </div>
                        <div class="data-item">
                            <div class="label">上市阶段</div>
                            <div class="value">{stock['stage']}</div>
                        </div>
                        <div class="data-item">
                            <div class="label">孖展倍数</div>
                            <div class="value">{margin_display}</div>
                        </div>
                    </div>
                    
                    <div class="factors">
                        <h4>📋 关键因素</h4>
                        <ul>
"""
        for factor in stock['key_factors']:
            html_content += f"                            <li>{factor}</li>\n"
        
        html_content += f"""                        </ul>
                    </div>
                    
                    <div class="score-section">
                        <div class="score">{stock['valuation_score']}/100</div>
                        <div class="label">估值评分</div>
                    </div>
                    
                    <div class="notes">
                        <strong>💡 建议：</strong>{stock['recommendation']}
                        {f"<br><strong>备注：</strong>{stock['notes']}" if stock['notes'] else ""}
                    </div>
                </div>
            </div>
"""
    
    html_content += f"""
        </div>
        
        <div class="footer">
            <p>📝 评分说明</p>
            <p>• 营收增长率（30分）：衡量公司成长性</p>
            <p>• 盈利能力（25分）：评估公司盈利水平</p>
            <p>• 估值合理性（25分）：判断定价是否合理</p>
            <p>• 行业赛道（20分）：评估行业前景</p>
            <br>
            <p>⚠️ 风险提示：本报告仅供参考，投资有风险，申购需谨慎</p>
        </div>
    </div>
</body>
</html>
"""
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)


if __name__ == "__main__":
    import sys
    import json
    
    if len(sys.argv) < 3:
        print("用法: python financial_valuation_analyzer.py <财务数据JSON> <VBKR数据JSON> <输出HTML>")
        sys.exit(1)
    
    financial_file = sys.argv[1]
    vbkr_file = sys.argv[2]
    output_file = sys.argv[3] if len(sys.argv) > 3 else "financial_valuation_report.html"
    
    # 加载数据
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
