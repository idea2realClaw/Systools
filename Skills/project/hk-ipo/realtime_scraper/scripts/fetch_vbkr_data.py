"""
华盛证券港股打新实时数据抓取工具
从 https://www.vbkr.com/ipo/hk/v2/ipo-hk-index 获取实时孖展数据
"""

import json
import requests
from datetime import datetime
from bs4 import BeautifulSoup
import time
import sys

# 设置编码
sys.stdout.reconfigure(encoding='utf-8')

# 数据源
VBKR_URL = "https://www.vbkr.com/ipo/hk/v2/ipo-hk-index"
OUTPUT_FILE = "data/vbkr_realtime_data.json"

# 请求头（模拟浏览器）
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.8,zh-TW;q=0.7,zh-HK;q=0.6,en-US;q=0.5,en;q=0.4',
    'Accept-Encoding': 'gzip, deflate',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
}


def fetch_page(url, max_retries=3):
    """获取网页内容，支持重试"""
    for attempt in range(max_retries):
        try:
            print(f"📡 正在获取网页... (尝试 {attempt + 1}/{max_retries})")
            response = requests.get(url, headers=HEADERS, timeout=15)
            response.raise_for_status()
            response.encoding = 'utf-8'
            return response.text
        except Exception as e:
            print(f"  ❌ 获取失败: {e}")
            if attempt < max_retries - 1:
                print(f"  ⏳ 5秒后重试...")
                time.sleep(5)
    return None


def parse_margin_ratio(text):
    """
    解析孖展倍数字符串
    例如: "-7.08.73倍" → 708.73
          "46.14倍" → 46.14
          "-" → None
    """
    if not text or text.strip() == '-':
        return None

    # 移除"倍"字，提取数字
    text = text.replace('倍', '').strip()

    # 处理 "-7.08.73" 这种格式（去掉前面的负号和第一个数字）
    if text.startswith('-'):
        # 移除第一个"-"，然后找到第一个数字点
        text = text[1:]
        # 找到第一个数字和点，例如 "7.08.73" -> "708.73"
        if len(text) > 0 and text[0].isdigit():
            # 移除第一个数字，例如 "7.08.73" -> "08.73"
            first_dot = text.find('.')
            if first_dot > 0:
                # 移除第一个数字和点，例如 "7.08.73" -> "08.73" -> "08.73"
                text = text[first_dot + 1:] if first_dot > 0 else text

    try:
        ratio = float(text)
        return ratio
    except:
        return None


def parse_price_range(text):
    """
    解析招股价范围
    例如: "60.00-68.00" → {"low": 60.00, "high": 68.00}
          "40.00-40.00" → {"low": 40.00, "high": 40.00}
    """
    if not text or text.strip() == '-':
        return {"low": None, "high": None}

    parts = text.split('-')
    if len(parts) == 2:
        try:
            return {
                "low": float(parts[0].strip()),
                "high": float(parts[1].strip())
            }
        except:
            return {"low": None, "high": None}
    elif len(parts) == 1:
        try:
            val = float(parts[0].strip())
            return {"low": val, "high": val}
        except:
            return {"low": None, "high": None}

    return {"low": None, "high": None}


def parse_lot_cost(text):
    """
    解析入场费
    例如: "6,868.57" → 6868.57
    """
    if not text or text.strip() == '-':
        return None

    # 移除逗号
    text = text.replace(',', '').strip()

    try:
        return float(text)
    except:
        return None


def parse_date(text):
    """
    解析日期字符串
    例如: "2026-03-27" → "2026-03-27"
    """
    if not text or text.strip() == '-':
        return None
    return text.strip()


def extract_ipo_data(html):
    """从HTML中提取新股数据"""
    soup = BeautifulSoup(html, 'html.parser')
    ipo_list = []

    # 查找所有表格
    tables = soup.find_all('table')
    print(f"  📊 找到 {len(tables)} 个表格")

    for table_idx, table in enumerate(tables):
        print(f"  🔍 正在解析表格 {table_idx + 1}...")

        # 查找表头
        thead = table.find('thead')
        if not thead:
            print(f"    ⚠️ 表格 {table_idx + 1} 没有表头，跳过")
            continue

        headers = [th.get_text(strip=True) for th in thead.find_all('th')]
        print(f"    📋 表头列数: {len(headers)}")

        # 查找数据行
        tbody = table.find('tbody')
        if not tbody:
            print(f"    ⚠️ 表格 {table_idx + 1} 没有数据体，跳过")
            continue

        rows = tbody.find_all('tr')
        print(f"    📊 数据行数: {len(rows)}")

        # 列索引映射（根据华盛证券实际列顺序）
        # 0:股票代码 1:名称 2:操作 3:招价 4:每手 5:入场费 6:孖展 7:截止/暗盘 8:结果 9:上市 10:招股书
        for row in rows:
            cols = row.find_all('td')
            if len(cols) >= 10:
                try:
                    # 根据实际列位置提取数据
                    code = cols[0].get_text(strip=True)
                    name = cols[1].get_text(strip=True)
                    price_text = cols[3].get_text(strip=True)  # 招股价
                    lot_size_text = cols[4].get_text(strip=True)  # 每手
                    lot_cost_text = cols[5].get_text(strip=True)  # 入场费
                    margin_text = cols[6].get_text(strip=True)  # 孖展
                    end_text = cols[7].get_text(strip=True)  # 截止/暗盘
                    listing_text = cols[9].get_text(strip=True)  # 上市

                    # 解析数据
                    price_range = parse_price_range(price_text)
                    lot_cost = parse_lot_cost(lot_cost_text)
                    margin_ratio = parse_margin_ratio(margin_text)
                    ipo_end = parse_date(end_text)
                    listing_date = parse_date(listing_text)

                    # 尝试解析每手股数
                    lot_size = None
                    try:
                        lot_size = int(lot_size_text)
                    except:
                        pass

                    # 过滤掉表头行（如果thead解析失败）
                    if code == "股票代码" or code == "--":
                        continue

                    ipo_list.append({
                        "code": code,
                        "name": name,
                        "price_low": price_range["low"],
                        "price_high": price_range["high"],
                        "lot_size": lot_size,
                        "lot_cost": lot_cost,
                        "margin_ratio": margin_ratio,
                        "ipo_end": ipo_end,
                        "listing_date": listing_date,
                        "margin_status": "ongoing" if margin_ratio else "unknown"
                    })

                except Exception as e:
                    print(f"    ⚠️ 解析行数据失败: {e}")
                    continue

    return ipo_list


def main():
    print("=" * 70)
    print("华盛证券港股打新实时数据抓取工具")
    print("=" * 70)
    print(f"数据源: {VBKR_URL}")
    print()

    # 获取网页
    html = fetch_page(VBKR_URL)
    if not html:
        print("❌ 无法获取网页数据，请检查网络连接或URL")
        return

    print("✅ 网页获取成功")
    print()

    # 解析数据
    print("📊 正在解析数据...")
    ipo_list = extract_ipo_data(html)

    if not ipo_list:
        print("⚠️ 未找到新股数据，页面结构可能已变化，需要手动调整")
        # 输出HTML片段用于调试
        print("\n📝 HTML片段（前500字符）：")
        print(html[:500])
        return

    print(f"✅ 解析完成，共找到 {len(ipo_list)} 只新股")
    print()

    # 显示数据摘要
    print("─" * 80)
    print(f"{'股票名称':<12} {'代码':<12} {'招股价':<15} {'入场费':<12} {'预计孖展倍数':<12} {'上市日期'}")
    print("─" * 80)
    print("⚠️ 注意：以下为华盛证券「预计孖展倍数」，最终数据以港交所披露为准")
    print("─" * 80)

    for ipo in ipo_list:
        price_str = f"{ipo['price_low']}-{ipo['price_high']}" if ipo['price_low'] and ipo['price_high'] else "N/A"
        margin_str = f"{ipo['margin_ratio']}倍" if ipo['margin_ratio'] else "N/A"
        lot_cost_str = f"{ipo['lot_cost']}" if ipo['lot_cost'] else "N/A"
        listing_str = ipo['listing_date'] if ipo['listing_date'] else "N/A"

        print(f"{ipo['name']:<12} {ipo['code']:<12} {price_str:<15} {lot_cost_str:<12} {margin_str:<12} {listing_str}")

    print("─" * 80)
    print()

    # 保存JSON
    output_data = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "data_source": VBKR_URL,
        "data_type": "预计孖展倍数（Estimated Margin Ratio）",
        "disclaimer": "以下数据为华盛证券公布的预计孖展倍数，仅供认购期间参考。最终认购数据以港交所披露的配售结果为准。",
        "count": len(ipo_list),
        "data": ipo_list
    }

    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    print(f"💾 数据已保存到: {OUTPUT_FILE}")
    print()
    print("🎉 抓取完成！")


if __name__ == "__main__":
    main()
