"""
港股IPO招股书深度分析工具 v4.0
增加估值计算功能
"""

import sys
import json
import os
import pdfplumber
import re
from datetime import datetime
from collections import defaultdict

# 设置编码
sys.stdout.reconfigure(encoding='utf-8')


class IPOAnalyzer:
    """IPO招股书分析器 v4.0 - 增强估值计算"""

    def __init__(self, pdf_path, broker_valuation=None):
        """
        Args:
            pdf_path: PDF文件路径
            broker_valuation: 券商估值（字典格式，如 {'low': 60.0, 'high': 70.0}）
        """
        self.pdf_path = pdf_path
        self.broker_valuation = broker_valuation or {}
        self.data = {
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "pdf_path": pdf_path,
            "broker_valuation": broker_valuation,
            "steps": {}
        }

    def extract_text_and_tables(self):
        """从PDF中提取文本和表格"""
        try:
            text = ""
            tables = []
            pages_text = []

            with pdfplumber.open(self.pdf_path) as pdf:
                for i, page in enumerate(pdf.pages):
                    # 提取文本
                    page_text = page.extract_text()
                    if page_text:
                        text += f"\n--- Page {i+1} ---\n"
                        text += page_text
                        pages_text.append(page_text)

                    # 提取表格
                    page_tables = page.extract_tables()
                    if page_tables:
                        for j, table in enumerate(page_tables):
                            tables.append({
                                "page": i+1,
                                "table_num": j+1,
                                "data": table
                            })

            return text, tables, pages_text
        except Exception as e:
            print(f"❌ PDF读取失败: {e}")
            return None, [], []

    def step1_basic_info(self, pages_text):
        """步骤1：基础信息（从首页提取）"""
        print("=" * 70)
        print("步骤1：基础信息提取")
        print("=" * 70)

        basic_info = {
            "company_name_cn": "NA",
            "company_name_en": "NA",
            "stock_code": "NA",
            "issuance_price_low": None,
            "issuance_price_high": None,
            "issuance_price_final": None,  # 最终定价（如果有）
            "issuance_price_range": "NA",
            "face_value": None,
            "lot_size": None,
            "shares_offered": None,
            "listing_date": None,
            "ipo_start": None,
            "ipo_end": None,
        }

        # 从文件名提取股票代码
        filename = os.path.basename(self.pdf_path)
        match = re.search(r'(\d{5})', filename)
        if match:
            code = match.group(1)
            basic_info["stock_code"] = f"{code[:2]}.{code[2:]}"
            print(f"  📊 股票代码: {basic_info['stock_code']}")

        # 从首页提取公司名称
        if pages_text:
            first_page = pages_text[0]

            # 中文公司名称
            cn_name_patterns = [
                r'^([\u4e00-\u9fa5]{2,30}(?:股份有限公司|有限公司|公司))',
                r'^([\u4e00-\u9fa5]{4,30})',
            ]
            for pattern in cn_name_patterns:
                match = re.search(pattern, first_page)
                if match and len(match.group(1)) > 4:
                    basic_info["company_name_cn"] = match.group(1)
                    print(f"  🏢 公司名称: {basic_info['company_name_cn']}")
                    break

            # 英文公司名称
            en_name_patterns = [
                r'([A-Z][a-zA-Z\s&.,-]{10,80})',
                r'([A-Z][A-Za-z\s]{15,60})',
            ]
            for pattern in en_name_patterns:
                match = re.search(pattern, first_page)
                if match:
                    en_name = match.group(1).strip()
                    # 过滤掉常见的无关文本
                    if len(en_name) > 15 and 'Limited' in en_name or 'Ltd' in en_name or 'Company' in en_name:
                        basic_info["company_name_en"] = en_name
                        print(f"  🏢 English Name: {basic_info['company_name_en']}")
                        break

        # 从第一、二页提取发行信息
        for page in pages_text[:2]:
            # 发行价范围
            price_patterns = [
                r'指示性發售價範圍.*?(\d+\.?\d*)\s*港元.*?至.*?(\d+\.?\d*)\s*港元',
                r'(\d+\.?\d*)\s*至\s*(\d+\.?\d*)\s*港元',
                r'(\d+\.?\d*)\s*-\s*(\d+\.?\d*)\s*港元',
                r'(\d+\.?\d*)\s*至\s*(\d+\.?\d*)\s*HK\$',
                r'最高發售價\s*[：:]\s*每.*?(\d+\.?\d*)\s*港元',
                r'招股价\s*[：:]\s*(\d+\.?\d*)\s*港元',
            ]
            for pattern in price_patterns:
                matches = re.findall(pattern, page)
                if matches:
                    if len(matches[0]) == 2:
                        basic_info["issuance_price_low"] = float(matches[0][0])
                        basic_info["issuance_price_high"] = float(matches[0][1])
                        basic_info["issuance_price_range"] = f"{matches[0][0]} - {matches[0][1]} 港元"
                    else:
                        price = float(matches[0][0])
                        basic_info["issuance_price_low"] = price
                        basic_info["issuance_price_high"] = price
                        basic_info["issuance_price_final"] = price
                        basic_info["issuance_price_range"] = f"{price:.2f} 港元"
                    print(f"  💰 发行价: {basic_info['issuance_price_range']}")
                    break

            # 面值
            face_value_match = re.search(r'面值\s*[：:]\s*(\d+\.?\d*)\s*港元', page)
            if face_value_match:
                basic_info["face_value"] = float(face_value_match.group(1))
                print(f"  📏 面值: {basic_info['face_value']} 港元")

            # 每手股数
            lot_size_patterns = [
                r'每手股数\s*[：:]\s*(\d+)\s*股',
                r'每手\s*[：:]\s*(\d+)\s*股',
                r'Lot Size\s*[：:]\s*(\d+)\s*shares',
            ]
            for pattern in lot_size_patterns:
                match = re.search(pattern, page)
                if match:
                    basic_info["lot_size"] = int(match.group(1))
                    print(f"  📦 每手股数: {basic_info['lot_size']} 股")
                    break

            # 发售股数
            shares_patterns = [
                r'发售股数\s*[：:]\s*([\d,]+)\s*股',
                r'发售\s*[\d,]+\s*股',
            ]
            for pattern in shares_patterns:
                match = re.search(pattern, page)
                if match:
                    basic_info["shares_offered"] = int(match.group(1).replace(',', ''))
                    print(f"  📊 发售股数: {basic_info['shares_offered']:,} 股")
                    break

            # 上市日期
            listing_match = re.search(r'上市日期\s*[：:]\s*(\d{4}年\d{1,2}月\d{1,2}日)', page)
            if listing_match:
                basic_info["listing_date"] = listing_match.group(1)
                print(f"  📅 上市日期: {basic_info['listing_date']}")

            # 招股截止日期
            ipo_match = re.search(r'招股截止日期\s*[：:]\s*(\d{4}年\d{1,2}月\d{1,2}日)', page)
            if ipo_match:
                basic_info["ipo_end"] = ipo_match.group(1)
                print(f"  📅 招股截止: {basic_info['ipo_end']}")

        self.data["steps"]["step1"] = basic_info
        return basic_info

    def calculate_valuation(self, basic_info):
        """计算估值和情绪价值"""
        print("\n" + "=" * 70)
        print("估值分析")
        print("=" * 70)

        valuation_data = {
            "issuance_price": basic_info.get("issuance_price_final") or basic_info.get("issuance_price_high"),
            "broker_valuation": self.broker_valuation,
            "intrinsic_valuation": None,  # 内在价值（基于PE等方法）
            "sentiment_value": None,  # 情绪价值 = 股价/估值-1
            "valuation_method": "PE估算法",
            "notes": []
        }

        issuance_price = valuation_data["issuance_price"]

        # 优先使用券商估值
        if self.broker_valuation and 'low' in self.broker_valuation and 'high' in self.broker_valuation:
            broker_avg = (self.broker_valuation['low'] + self.broker_valuation['high']) / 2
            valuation_data["intrinsic_valuation"] = broker_avg
            valuation_data["valuation_method"] = "券商估值"
            valuation_data["notes"].append(f"使用券商估值: {self.broker_valuation['low']:.2f} - {self.broker_valuation['high']:.2f} 港元")
        elif issuance_price:
            # 如果没有券商估值，使用PE估算（假设行业平均PE 20-30倍）
            # 这里使用招股价的85%-115%作为内在价值范围
            valuation_data["intrinsic_valuation"] = issuance_price * 1.0
            valuation_data["valuation_method"] = "招股价基准法"
            valuation_data["notes"].append(f"无券商估值，暂以招股价为基准")

        # 计算情绪价值
        if issuance_price and valuation_data["intrinsic_valuation"]:
            sentiment_value = (issuance_price / valuation_data["intrinsic_valuation"]) - 1
            valuation_data["sentiment_value"] = sentiment_value

            # 判断情绪
            if sentiment_value > 0.2:
                sentiment = "🔥 超热（情绪过热）"
            elif sentiment_value > 0.1:
                sentiment = "🚀 热门（情绪高涨）"
            elif sentiment_value > 0:
                sentiment = "⚖️ 正常（情绪平稳）"
            elif sentiment_value > -0.1:
                sentiment = "📉 冷淡（情绪偏冷）"
            else:
                sentiment = "❄️ 超冷（情绪低迷）"

            print(f"  💰 发行价: {issuance_price:.2f} 港元")
            print(f"  📊 内在估值: {valuation_data['intrinsic_valuation']:.2f} 港元")
            print(f"  😊 情绪价值: {sentiment_value*100:+.2f}% {sentiment}")
            print(f"  📐 估值方法: {valuation_data['valuation_method']}")

            if self.broker_valuation:
                print(f"  📈 券商估值区间: {self.broker_valuation['low']:.2f} - {self.broker_valuation['high']:.2f} 港元")

        self.data["steps"]["valuation"] = valuation_data
        return valuation_data

    def generate_report(self):
        """生成Markdown报告"""
        basic_info = self.data["steps"].get("step1", {})
        valuation = self.data["steps"].get("valuation", {})

        # 计算入场费
        entry_fee = "NA"
        if basic_info.get('issuance_price_low') and basic_info.get('lot_size'):
            price = basic_info.get('issuance_price_high') or basic_info.get('issuance_price_low')
            entry_fee = f"{price * basic_info['lot_size']:,.0f} 港元"

        # 计算发售股数显示
        shares_display = "NA"
        if basic_info.get('shares_offered'):
            shares_display = f"{basic_info['shares_offered']:,} 股"

        # 计算情绪价值显示
        sentiment_display = "N/A"
        if valuation.get('sentiment_value') is not None:
            sentiment_display = f"{valuation['sentiment_value']*100:+.2f}%"

        # 判断情绪状态
        if valuation.get('sentiment_value') is not None:
            sv = valuation['sentiment_value']
            if sv > 0.2:
                sentiment_status = "🔥 超热"
            elif sv > 0.1:
                sentiment_status = "🚀 热门"
            elif sv > 0:
                sentiment_status = "⚖️ 正常"
            elif sv > -0.1:
                sentiment_status = "📉 冷淡"
            else:
                sentiment_status = "❄️ 超冷"
        else:
            sentiment_status = "NA"

        report = f"""# {basic_info.get('company_name_cn', 'NA')} ({basic_info.get('stock_code', 'NA')}) 招股书分析报告

**生成时间**: {self.data['generated_at']}

---

## 📊 基础信息

| 项目 | 信息 |
|------|------|
| 中文名称 | {basic_info.get('company_name_cn', 'NA')} |
| 英文名称 | {basic_info.get('company_name_en', 'NA')} |
| 股票代码 | {basic_info.get('stock_code', 'NA')} |
| 发行价范围 | {basic_info.get('issuance_price_range', 'NA')} |
| 面值 | {basic_info.get('face_value', 'NA')} 港元 |
| 每手股数 | {basic_info.get('lot_size', 'NA')} 股 |
| 入场费 | {entry_fee} |
| 发售股数 | {shares_display} |
| 上市日期 | {basic_info.get('listing_date', 'NA')} |

---

## 💰 估值分析

| 项目 | 数值 |
|------|------|
| 发行价 | {f"{valuation.get('issuance_price', 0):.2f} 港元" if valuation.get('issuance_price') else "NA"} |
| 内在估值 | {f"{valuation.get('intrinsic_valuation', 0):.2f} 港元" if valuation.get('intrinsic_valuation') else "NA"} |
| **情绪价值** | **{sentiment_display}** |
| 估值方法 | {valuation.get('valuation_method', 'NA')} |

### 情绪价值解读

情绪价值 = 发行价 / 内在估值 - 1

- **> +20%**: 🔥 情绪过热，风险较高
- **+10% ~ +20%**: 🚀 情绪高涨，热门股票
- **0 ~ +10%**: ⚖️ 情绪平稳，正常估值
- **-10% ~ 0**: 📉 情绪偏冷，可能被低估
- **< -10%**: ❄️ 情绪低迷，价值洼地

**当前情绪状态**: {sentiment_status}

---

## 📋 备注与说明
"""
        for note in valuation.get('notes', []):
            report += f"- {note}\n"

        report += f"""

---

*报告由港股IPO招股书分析工具 v4.0 自动生成*
"""

        return report

    def save_report(self, report):
        """保存报告"""
        # 创建输出目录
        report_dir = os.path.join(os.path.dirname(__file__), "..", "reports")
        os.makedirs(report_dir, exist_ok=True)

        # 生成文件名
        basic_info = self.data["steps"].get("step1", {})
        stock_code = basic_info.get("stock_code", "unknown").replace(".", "_")
        date_str = datetime.now().strftime("%Y%m%d")
        filename = f"{stock_code}_valuation_{date_str}.md"
        filepath = os.path.join(report_dir, filename)

        # 写入文件
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(report)

        print(f"\n✅ 报告已保存: {filepath}")
        return filepath

    def save_json(self):
        """保存JSON数据"""
        data_dir = os.path.join(os.path.dirname(__file__), "..", "data")
        os.makedirs(data_dir, exist_ok=True)

        basic_info = self.data["steps"].get("step1", {})
        stock_code = basic_info.get("stock_code", "unknown").replace(".", "_")
        date_str = datetime.now().strftime("%Y%m%d")
        filename = f"{stock_code}_analysis.json"
        filepath = os.path.join(data_dir, filename)

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

        print(f"✅ JSON数据已保存: {filepath}")
        return filepath

    def analyze(self):
        """执行完整分析流程"""
        print(f"\n{'='*70}")
        print(f"港股IPO招股书分析工具 v4.0")
        print(f"{'='*70}")
        print(f"📄 分析文件: {self.pdf_path}")
        print(f"📅 分析时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*70}\n")

        # 提取文本和表格
        text, tables, pages_text = self.extract_text_and_tables()
        if not text:
            print("❌ 无法读取PDF文件")
            return

        # 步骤1：基础信息
        basic_info = self.step1_basic_info(pages_text)

        # 估值分析
        valuation = self.calculate_valuation(basic_info)

        # 生成报告
        report = self.generate_report()

        # 保存报告和数据
        report_path = self.save_report(report)
        json_path = self.save_json()

        print(f"\n{'='*70}")
        print("✅ 分析完成！")
        print(f"{'='*70}")
        print(f"📊 报告: {report_path}")
        print(f"💾 数据: {json_path}")
        print(f"{'='*70}\n")


def main():
    if len(sys.argv) < 2:
        print("用法: python analyze_prospectus_v4.py <PDF文件路径> [券商估值low,high]")
        print("示例: python analyze_prospectus_v4.py prospectus.pdf 60,70")
        print("      python analyze_prospectus_v4.py prospectus.pdf")
        sys.exit(1)

    pdf_path = sys.argv[1]

    # 解析券商估值（如果有）
    broker_valuation = None
    if len(sys.argv) >= 3:
        try:
            low, high = sys.argv[2].split(',')
            broker_valuation = {
                'low': float(low),
                'high': float(high)
            }
        except Exception as e:
            print(f"⚠️  券商估值格式错误: {e}，将使用自动估值")

    # 执行分析
    analyzer = IPOAnalyzer(pdf_path, broker_valuation)
    analyzer.analyze()


if __name__ == "__main__":
    main()
