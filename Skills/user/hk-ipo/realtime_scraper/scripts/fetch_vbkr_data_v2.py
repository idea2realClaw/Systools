"""
VBKR（华盛证券）港股IPO真实数据抓取工具
从 https://www.vbkr.com/ipo 获取最新的IPO数据
"""

import requests
import json
import re
import os
from datetime import datetime
from bs4 import BeautifulSoup
import sys

# 设置编码
sys.stdout.reconfigure(encoding='utf-8')


class VBKRScraper:
    """VBKR IPO数据抓取器"""

    def __init__(self):
        self.base_url = "https://www.vbkr.com"
        self.ipo_url = f"{self.base_url}/ipo/hk/v2/ipo-hk-index"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })

    def fetch_ipo_list(self):
        """获取IPO列表"""
        try:
            print(f"正在抓取: {self.ipo_url}")
            response = self.session.get(self.ipo_url, timeout=30)
            response.raise_for_status()

            # 保存HTML用于调试
            html_content = response.text

            # 尝试查找JSON数据
            # 方法1: 查找script标签中的JSON数据
            json_pattern = r'window\.__INITIAL_STATE__\s*=\s*({.*?});'
            json_match = re.search(json_pattern, html_content, re.DOTALL)

            if json_match:
                print("✅ 找到JSON数据源")
                try:
                    json_str = json_match.group(1)
                    data = json.loads(json_str)
                    return self.parse_json_data(data)
                except json.JSONDecodeError as e:
                    print(f"❌ JSON解析失败: {e}")

            # 方法2: 查找API请求的JSON数据
            api_pattern = r'data-list="({.*?})"'
            api_match = re.search(api_pattern, html_content)
            if api_match:
                print("✅ 找到API数据源")
                try:
                    json_str = api_match.group(1)
                    data = json.loads(json_str)
                    return self.parse_json_data(data)
                except json.JSONDecodeError as e:
                    print(f"❌ JSON解析失败: {e}")

            # 方法3: 解析HTML表格
            print("⚠️  未找到JSON数据，尝试解析HTML...")
            return self.parse_html_table(html_content)

        except Exception as e:
            print(f"❌ 抓取失败: {e}")
            return []

    def parse_json_data(self, data):
        """解析JSON数据"""
        ipo_list = []

        try:
            # VBKR的数据结构可能是嵌套的，需要根据实际情况调整
            # 这里假设数据在某个特定路径下
            if isinstance(data, dict):
                # 尝试找到IPO列表
                for key, value in data.items():
                    if isinstance(value, list):
                        for item in value:
                            if isinstance(item, dict) and 'ipo' in str(item).lower():
                                ipo_list.append(self.extract_ipo_info(item))
                    elif isinstance(value, dict):
                        self._recursive_find_ipos(value, ipo_list)
            elif isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        ipo_list.append(self.extract_ipo_info(item))

        except Exception as e:
            print(f"❌ JSON数据解析失败: {e}")

        return ipo_list

    def _recursive_find_ipos(self, data, ipo_list):
        """递归查找IPO数据"""
        if isinstance(data, dict):
            for key, value in data.items():
                if isinstance(value, (dict, list)):
                    self._recursive_find_ipos(value, ipo_list)
                elif isinstance(value, str) and 'ipo' in value.lower():
                    ipo_list.append(data)
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    self._recursive_find_ipos(item, ipo_list)

    def parse_html_table(self, html):
        """解析HTML表格"""
        ipo_list = []

        try:
            soup = BeautifulSoup(html, 'html.parser')

            # 查找IPO相关的表格
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                if len(rows) < 2:
                    continue

                # 检查表头是否包含IPO相关信息
                headers = [th.get_text(strip=True) for th in rows[0].find_all(['th', 'td'])]
                if not any(keyword in ' '.join(headers) for keyword in ['IPO', '代码', '价格', '孖展']):
                    continue

                # 解析数据行
                for row in rows[1:]:
                    cells = row.find_all('td')
                    if len(cells) >= 4:
                        ipo_info = {
                            'stock_code': cells[0].get_text(strip=True) if len(cells) > 0 else 'NA',
                            'company_name': cells[1].get_text(strip=True) if len(cells) > 1 else 'NA',
                            'issuance_price': cells[2].get_text(strip=True) if len(cells) > 2 else 'NA',
                            'margin': cells[3].get_text(strip=True) if len(cells) > 3 else 'NA',
                            'status': '进行中'
                        }

                        # 尝试从href或其他地方获取更多信息
                        links = row.find_all('a')
                        if links:
                            ipo_info['detail_url'] = links[0].get('href', '')

                        ipo_list.append(ipo_info)

        except Exception as e:
            print(f"❌ HTML解析失败: {e}")

        return ipo_list

    def extract_ipo_info(self, item):
        """提取IPO信息"""
        # 这个方法需要根据实际的JSON结构来调整
        info = {
            'stock_code': 'NA',
            'company_name': 'NA',
            'company_name_en': 'NA',
            'issuance_price': 'NA',
            'issuance_price_low': None,
            'issuance_price_high': None,
            'lot_size': None,
            'listing_date': 'NA',
            'margin': 'NA',
            'margin_times': None,
            'status': '进行中',
            'ipo_end_date': 'NA',
            'subscription_status': 'NA'
        }

        # 尝试常见的字段名
        field_mappings = {
            'stock_code': ['stockCode', 'stock_code', 'code', 'stockcode'],
            'company_name': ['companyName', 'company_name', 'name', 'stockName'],
            'company_name_en': ['companyNameEn', 'company_name_en', 'englishName'],
            'issuance_price': ['issuancePrice', 'price', 'issuePrice', 'ip_price'],
            'lot_size': ['lotSize', 'lot_size', 'lot', 'hand'],
            'listing_date': ['listingDate', 'listing_date', 'listDate'],
            'margin': ['margin', 'margin_times', 'marginRatio', 'marginCount'],
            'status': ['status', 'state', 'ipoStatus'],
            'ipo_end_date': ['ipoEndDate', 'endDate', 'subscriptionEndDate']
        }

        for info_key, possible_keys in field_mappings.items():
            for possible_key in possible_keys:
                if possible_key in item:
                    info[info_key] = item[possible_key]
                    break

        return info

    def parse_margin_times(self, margin_str):
        """解析孖展倍数"""
        if not margin_str or margin_str == 'NA':
            return None

        # 尝试提取数字
        # 格式可能是: "1739.52x", "1739.52倍", "1,739.52"
        matches = re.findall(r'(\d+\.?\d*)', margin_str.replace(',', ''))
        if matches:
            try:
                return float(matches[0])
            except ValueError:
                pass

        return None

    def save_to_json(self, ipo_list, filename=None):
        """保存到JSON文件"""
        if filename is None:
            date_str = datetime.now().strftime("%Y%m%d")
            filename = f"vbkr_ipo_data_{date_str}.json"

        # 确保数据目录存在
        data_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data")
        os.makedirs(data_dir, exist_ok=True)

        filepath = os.path.join(data_dir, filename)

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump({
                'fetch_time': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                'source': 'VBKR (https://www.vbkr.com/ipo)',
                'count': len(ipo_list),
                'ipo_list': ipo_list
            }, f, ensure_ascii=False, indent=2)

        print(f"✅ 数据已保存: {filepath}")
        return filepath

    def print_summary(self, ipo_list):
        """打印数据摘要"""
        print(f"\n{'='*80}")
        print(f"VBKR港股IPO数据摘要")
        print(f"{'='*80}")
        print(f"获取时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"数据来源: {self.ipo_url}")
        print(f"股票数量: {len(ipo_list)}")
        print(f"{'='*80}\n")

        if not ipo_list:
            print("⚠️  未获取到IPO数据")
            return

        for i, ipo in enumerate(ipo_list, 1):
            print(f"{i}. {ipo.get('company_name', 'NA')} ({ipo.get('stock_code', 'NA')})")
            print(f"   发行价: {ipo.get('issuance_price', 'NA')}")
            print(f"   孖展: {ipo.get('margin', 'NA')}")
            print(f"   状态: {ipo.get('status', 'NA')}")
            print()


def main():
    """主函数"""
    import os

    scraper = VBKRScraper()

    print("开始抓取VBKR港股IPO数据...")
    print(f"目标网站: {scraper.ipo_url}")
    print()

    ipo_list = scraper.fetch_ipo_list()

    if ipo_list:
        # 打印摘要
        scraper.print_summary(ipo_list)

        # 保存数据
        scraper.save_to_json(ipo_list)

        print("\n✅ 数据抓取完成！")
        print(f"📊 共获取 {len(ipo_list)} 只IPO数据")
    else:
        print("\n❌ 未获取到IPO数据")
        print("可能的原因：")
        print("1. 网站结构已变化")
        print("2. 需要登录")
        print("3. 反爬虫机制")
        print("\n建议：")
        print("- 手动访问网站查看数据")
        print("- 联系开发者更新抓取逻辑")


if __name__ == "__main__":
    main()
