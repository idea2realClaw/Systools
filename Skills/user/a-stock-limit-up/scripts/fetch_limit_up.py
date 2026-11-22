#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
涨停板数据获取脚本 v4
修复问题：
1. 区分科创板/次新股（单独标记）
2. 增加首板/连板识别
3. 增加开盘买入可行性判断（基于昨日收盘vs今日开盘）

功能：
1. 从东方财富API获取涨停股票列表
2. 调用 stock-info 获取每只股票的股本、市值等基本面数据
3. 过滤第一板涨停（排除连板股）
4. 标记科创板/次新股
5. 预测开盘买入可行性
"""

import urllib.request
import json
import re
import os
from datetime import datetime, timedelta, timedelta
from typing import List, Dict, Optional
import sys
import time

# 添加stock-info的路径
STOCK_INFO_PATH = os.path.expanduser('~/.workbuddy/skills/stock-info/scripts')
sys.path.insert(0, STOCK_INFO_PATH)


def get_limit_up_stocks() -> List[Dict]:
    """获取今日涨停股票列表（排除上市首日新股N开头）"""
    url = 'http://push2.eastmoney.com/api/qt/clist/get'
    params = {
        'cb': 'jQuery',
        'pn': 1,
        'pz': 100,
        'po': 1,
        'np': 1,
        'ut': 'b2884a393a59ad64002292a3e90d46a5',
        'fltt': 2,
        'invt': 2,
        'fid': 'f3',
        'fs': 'm:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23',
        'fields': 'f2,f3,f4,f5,f6,f7,f8,f9,f10,f12,f13,f14,f15,f16,f17,f18,f20,f21,f23,f24,f25,f22,f11,f62,f128,f136,f115,f152',
    }

    query_string = urllib.parse.urlencode(params)
    full_url = f'{url}?{query_string}'

    try:
        req = urllib.request.Request(full_url, headers={'User-Agent': 'Mozilla/5.0'})
        response = urllib.request.urlopen(req, timeout=30)
        data = response.read().decode('utf-8')

        # 解析JSONP
        match = re.search(r'jQuery\((.*)\)', data)
        if match:
            result = json.loads(match.group(1))
            stocks = result.get('data', {}).get('diff', [])
            # 过滤涨停股（涨幅>=9.9%），排除上市首日新股（N开头）
            filtered = [s for s in stocks if s.get('f3', 0) >= 9.9]
            filtered = [s for s in filtered if not str(s.get('f14', '')).startswith('N')]
            return filtered
    except Exception as e:
        print(f"[EastMoney] 获取涨停数据失败: {e}")
        print("[EastMoney] 尝试使用备用数据源...")

    return []


def get_limit_up_stocks_akshare() -> List[Dict]:
    """备用方案：使用akshare获取涨停股票列表"""
    try:
        import akshare as ak
    except ImportError:
        print("[AKShare] akshare未安装，无法使用备用数据源")
        return []
    
    try:
        print("[AKShare] 正在获取涨停股票列表...")
        # 获取今日涨停股
        df = ak.stock_zt_pool_em(date=datetime.now().strftime('%Y%m%d'))
        
        stocks = []
        for _, row in df.iterrows():
            code = str(row.get('代码', ''))
            name = str(row.get('名称', ''))
            
            # 排除上市首日新股（N开头）
            if name.startswith('N') or name.startswith('C'):
                continue
                
            # 转换数据格式以兼容原有结构
            stock = {
                'f12': code,  # 代码
                'f14': name,  # 名称
                'f2': float(row.get('最新价', 0)),  # 当前价
                'f3': float(row.get('涨跌幅', 0)),  # 涨幅
                'f4': float(row.get('涨跌额', 0)),  # 涨跌额
                'f5': int(row.get('成交额', 0) / row.get('最新价', 1)) if row.get('最新价', 0) > 0 else 0,  # 成交量（估算）
                'f6': float(row.get('成交额', 0)),  # 成交额
                'f8': float(row.get('换手率', 0)),  # 换手率
                'f15': float(row.get('最高价', 0)),  # 最高价
                'f16': float(row.get('最低价', 0)),  # 最低价
                'f17': float(row.get('开盘价', 0)),  # 开盘价
                'f18': float(row.get('昨收', 0)),   # 昨日收盘价
                'f62': float(row.get('封单资金', 0)) * 10000,  # 封单金额（万元转元）
            }
            stocks.append(stock)
        
        print(f"[AKShare] 获取到涨停股票: {len(stocks)} 只")
        return stocks
        
    except Exception as e:
        print(f"[AKShare] 获取涨停数据失败: {e}")
        return []


def is_chip_stock(code: str) -> bool:
    """
    判断是否是创业板/科创板/次新股
    
    特征：
    - 30xxxx: 创业板
    - 68xxxx: 科创板
    - 30xxxx/68xxxx 大部分是次新股（上市时间短）
    """
    return code.startswith('30') or code.startswith('68')


def is_new_stock(code: str, days: int = 90) -> bool:
    """
    判断是否是次新股（上市不满days天）
    
    注意：这个功能需要额外API，暂时简化判断
    """
    # 简化：688开头或30开头的股票默认视为次新股
    return is_chip_stock(code)


def get_stock_basic_info(codes: List[str]) -> Dict[str, Dict]:
    """并发获取股票基本面数据（直接使用东方财富API，避免串行超时卡顿）"""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    def fetch_single(code: str) -> tuple:
        try:
            if code.startswith('6'):
                secid = f'1.{code}'
            else:
                secid = f'0.{code}'
            url = (f'https://push2.eastmoney.com/api/qt/stock/get?secid={secid}'
                   f'&fields=f57,f58,f84,f85,f116,f167,f173,f176,f177'
                   f'&ut=b2884a393a59ad64002292a3e90d46a5')
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            resp = urllib.request.urlopen(req, timeout=8)
            raw = resp.read().decode('utf-8')
            data = json.loads(raw).get('data', {})
            if data:
                return code, {
                    'code': data.get('f57', code),
                    'name': data.get('f58', ''),
                    'total_shares': data.get('f84', 0),
                    'float_shares': data.get('f85', 0),
                    'total_market_cap': data.get('f116', 0),
                    'pe_ttm': data.get('f176', 0) / 10 if data.get('f176') else None,
                    'pe_dynamic': data.get('f177', 0) / 10 if data.get('f177') else None,
                    'pb': data.get('f167', 0) / 100 if data.get('f167') else None,
                    'dividend_yield': data.get('f173', 0) if data.get('f173') else None,
                }
        except Exception:
            pass
        return code, {}

    results = {}
    max_workers = min(20, len(codes))
    print(f"并发获取 {len(codes)} 只股票基本面（{max_workers} 线程）...")

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(fetch_single, code): code for code in codes}
        done = 0
        for future in as_completed(futures):
            code, info = future.result()
            if info:
                results[code] = info
            done += 1
            if done % 20 == 0:
                print(f"  已完成 {done}/{len(codes)}...")

    print(f"基本面获取完成: {len(results)}/{len(codes)} 只")
    return results


def get_stock_basic_info_backup(codes: List[str]) -> Dict[str, Dict]:
    """备用方案：直接从东方财富API获取股票基本面"""
    results = {}

    for code in codes:
        try:
            if code.startswith('6'):
                secid = f'1.{code}'
            else:
                secid = f'0.{code}'

            url = f'https://push2.eastmoney.com/api/qt/stock/get?secid={secid}&fields=f57,f58,f84,f85,f116,f167,f173,f176,f177&ut=b2884a393a59ad64002292a3e90d46a5'

            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            response = urllib.request.urlopen(req, timeout=15)
            raw = response.read().decode('utf-8')

            match = re.search(r'jQuery\((.*)\)', raw)
            if match:
                data = json.loads(match.group(1)).get('data', {})
                if data:
                    results[code] = {
                        'code': data.get('f57', code),
                        'name': data.get('f58', ''),
                        'total_shares': data.get('f84', 0),
                        'float_shares': data.get('f85', 0),
                        'total_market_cap': data.get('f116', 0),
                        'pe_ttm': data.get('f176', 0) / 10 if data.get('f176') else None,
                        'pe_dynamic': data.get('f177', 0) / 10 if data.get('f177') else None,
                        'pb': data.get('f167', 0) / 100 if data.get('f167') else None,
                        'dividend_yield': data.get('f173', 0) if data.get('f173') else None,
                    }

            time.sleep(0.5)

        except Exception as e:
            print(f"获取 {code} 基本信息失败: {e}")

    return results


def get_stock_basic_info_api(codes: List[str]) -> Dict[str, Dict]:
    """通过东方财富API直接获取基本面数据（纯JSON响应）"""
    results = {}

    for code in codes:
        try:
            if code.startswith('6'):
                secid = f'1.{code}'
            else:
                secid = f'0.{code}'

            url = f'https://push2.eastmoney.com/api/qt/stock/get?secid={secid}&fields=f57,f58,f84,f85,f116,f167,f173,f176,f177&ut=b2884a393a59ad64002292a3e90d46a5'

            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            response = urllib.request.urlopen(req, timeout=15)
            raw = response.read().decode('utf-8')

            # 直接解析JSON（API返回纯JSON，不是JSONP）
            data = json.loads(raw).get('data', {})
            if data:
                results[code] = {
                    'code': data.get('f57', code),
                    'name': data.get('f58', ''),
                    'total_shares': data.get('f84', 0),
                    'float_shares': data.get('f85', 0),
                    'total_market_cap': data.get('f116', 0),
                    'pe_ttm': data.get('f176', 0) / 10 if data.get('f176') else None,
                    'pe_dynamic': data.get('f177', 0) / 10 if data.get('f177') else None,
                    'pb': data.get('f167', 0) / 100 if data.get('f167') else None,
                    'dividend_yield': data.get('f173', 0) if data.get('f173') else None,
                }

            time.sleep(0.15)

        except Exception as e:
            print(f"获取 {code} 基本信息失败: {e}")

    return results


def get_stock_basic_info_akshare(codes: List[str]) -> Dict[str, Dict]:
    """备用方案：使用akshare获取股票基本面数据"""
    try:
        import akshare as ak
    except ImportError:
        print("[WARN] akshare未安装，跳过备用数据源")
        return {}
    
    results = {}
    print(f"[AKShare] 尝试获取 {len(codes)} 只股票基本面数据...")
    
    try:
        # 获取所有A股实时行情（包含股本信息）
        df = ak.stock_zh_a_spot_em()
        
        for code in codes:
            try:
                # 在DataFrame中查找对应股票
                stock_row = df[df['代码'] == code]
                if not stock_row.empty:
                    row = stock_row.iloc[0]
                    
                    # 提取数据（注意单位转换）
                    total_shares = float(row.get('总市值', 0)) / float(row.get('最新价', 1)) * 1e8 if row.get('最新价', 0) > 0 else 0
                    float_shares = float(row.get('流通市值', 0)) / float(row.get('最新价', 1)) * 1e8 if row.get('最新价', 0) > 0 else 0
                    
                    results[code] = {
                        'code': code,
                        'name': row.get('名称', ''),
                        'total_shares': int(total_shares),
                        'float_shares': int(float_shares),
                        'total_market_cap': float(row.get('总市值', 0)) * 1e8,  # 亿元转元
                        'pe_ttm': float(row.get('市盈率-动态', 0)) if row.get('市盈率-动态') else None,
                        'pe_dynamic': float(row.get('市盈率-动态', 0)) if row.get('市盈率-动态') else None,
                        'pb': float(row.get('市净率', 0)) if row.get('市净率') else None,
                        'dividend_yield': None,  # akshare实时数据不包含股息率
                    }
            except Exception as e:
                print(f"[AKShare] 处理 {code} 失败: {e}")
                continue
        
        print(f"[AKShare] 成功获取 {len(results)}/{len(codes)} 只股票数据")
        
    except Exception as e:
        print(f"[AKShare] 获取数据失败: {e}")
    
    return results


def filter_first_limit_stocks(stocks: List[Dict], history_file: str) -> List[Dict]:
    """过滤第一板涨停（排除连板股）"""
    history = load_history(history_file)
    today = datetime.now().strftime('%Y-%m-%d')

    # 如果历史为空或无昨日数据，不做过滤（避免新启动时全部被过滤）
    last_date = history.get('last_update', '')
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    if not last_date or last_date < yesterday:
        print(f"历史数据过期或为空（最后更新: {last_date}），跳过连板过滤")
        return stocks

    first_limit_stocks = []

    for stock in stocks:
        code = str(stock.get('f12', ''))

        # 检查是否在历史记录中（昨天涨停过 = 今日是连板）
        is_continuous = code in history.get('last_limit_date', {})

        if not is_continuous:
            first_limit_stocks.append(stock)

    return first_limit_stocks


def load_history(filepath: str) -> Dict:
    """加载历史记录"""
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {'stocks': {}, 'last_limit_date': {}}


def save_history(filepath: str, stocks: List[Dict]):
    """保存今日涨停记录"""
    today = datetime.now().strftime('%Y-%m-%d')
    history = load_history(filepath)

    for stock in stocks:
        code = str(stock.get('f12', ''))
        history['stocks'][code] = {
            'name': stock.get('f14', ''),
            'date': today,
            'price': stock.get('f2', 0),
            'change_pct': stock.get('f3', 0),
        }
        history['last_limit_date'][code] = today

    with open(filepath, 'w') as f:
        json.dump(history, f, ensure_ascii=False, indent=2)


def enrich_stock_data(stocks: List[Dict], basic_info: Dict[str, Dict]) -> List[Dict]:
    """合并涨停数据和基本面数据"""
    enriched = []

    for stock in stocks:
        code = str(stock.get('f12', ''))

        # 基础数据
        item = {
            'code': code,
            'name': stock.get('f14', ''),
            'current_price': stock.get('f2', 0),
            'change_pct': stock.get('f3', 0),
            'volume': stock.get('f5', 0),
            'amount': stock.get('f6', 0),
            'turnover': stock.get('f8', 0),
            'sealed_amount': stock.get('f62', 0),
            'high': stock.get('f15', 0),
            'low': stock.get('f16', 0),
            'open': stock.get('f17', 0),      # 今日开盘价
            'prev_close': stock.get('f18', 0), # 昨日收盘价
        }

        # 添加基本面数据
        info = basic_info.get(code, {})
        if info:
            item['total_shares'] = info.get('total_shares', 0)
            item['float_shares'] = info.get('float_shares', 0)
            item['total_market_cap'] = info.get('total_market_cap', 0)
            
            if item['float_shares'] and item['current_price']:
                item['float_market_cap'] = item['current_price'] * item['float_shares']
            else:
                item['float_market_cap'] = 0
                
            item['pe_ttm'] = info.get('pe_ttm')
            item['pe_dynamic'] = info.get('pe_dynamic')
            item['pb'] = info.get('pb')
            item['dividend_yield'] = info.get('dividend_yield')
        else:
            item['total_shares'] = 0
            item['float_shares'] = 0
            item['total_market_cap'] = 0
            item['float_market_cap'] = 0
            item['pe_ttm'] = None
            item['pe_dynamic'] = None
            item['pb'] = None
            item['dividend_yield'] = None

        # 计算额外字段
        if item['float_market_cap'] and item['float_market_cap'] > 0:
            item['sealed_ratio'] = item['sealed_amount'] / item['float_market_cap']
        else:
            item['sealed_ratio'] = 0

        item['float_cap_yi'] = item['float_market_cap'] / 1e8 if item['float_market_cap'] else 0
        
        # 新增：标记科创板/次新股
        item['is_chip'] = is_chip_stock(code)
        
        # 新增：开盘买入可行性分析
        # 昨日收盘 = 今日昨收（prev_close）
        # 今日开盘 = open
        if item['prev_close'] and item['prev_close'] > 0:
            item['open_gap'] = (item['open'] - item['prev_close']) / item['prev_close'] * 100  # 开抢高开幅度%
        else:
            item['open_gap'] = 0
            
        # 可买入判断：
        # - 高开<5%: 可以买入（有溢价空间）
        # - 高开5-10%: 谨慎（溢价较高）
        # - 高开>10%: 不建议（溢价太高）
        # - 平开/低开: 可以买入
        if item['open_gap'] < 5:
            item['can_buy'] = True
            item['buy_advice'] = "可买入"
        elif item['open_gap'] < 10:
            item['can_buy'] = True
            item['buy_advice'] = "谨慎买入"
        else:
            item['can_buy'] = False
            item['buy_advice'] = "不建议"

        enriched.append(item)

    return enriched


def fetch_limit_up_data(first_limit_only: bool = True) -> List[Dict]:
    """获取涨停股票数据（主函数）"""
    print("正在获取涨停股票列表...")

    stocks = get_limit_up_stocks()
    
    # 如果东方财富API失败，尝试akshare备用接口
    if not stocks:
        print("[INFO] 主数据源获取失败，尝试备用数据源...")
        stocks = get_limit_up_stocks_akshare()
    
    print(f"获取到涨停股票: {len(stocks)} 只")

    if not stocks:
        return []

    codes = [str(s.get('f12', '')) for s in stocks]

    print("正在获取基本面数据...")

    basic_info = get_stock_basic_info(codes)
    
    # 检查基本面数据是否有效（市值是否为0），无效则用API补充
    missing_codes = [c for c in codes if not basic_info.get(c, {}).get('float_shares')]
    if missing_codes:
        print(f"[Backup] 补充获取 {len(missing_codes)} 只股票的基本面数据（东方财富API）...")
        api_info = get_stock_basic_info_api(missing_codes)
        basic_info.update(api_info)
    
    # 再次检查，如果还有缺失，使用akshare备用接口
    missing_codes_2 = [c for c in codes if not basic_info.get(c, {}).get('float_shares')]
    if missing_codes_2:
        print(f"[Backup] 仍有 {len(missing_codes_2)} 只缺失，尝试akshare备用接口...")
        akshare_info = get_stock_basic_info_akshare(missing_codes_2)
        basic_info.update(akshare_info)

    print(f"获取到基本面数据: {len(basic_info)} 只")
    
    # 数据真实性检查：如果仍有大量数据缺失，明确警告
    still_missing = [c for c in codes if not basic_info.get(c, {}).get('float_shares')]
    if still_missing:
        print(f"[WARN] 仍有 {len(still_missing)} 只股票基本面数据缺失: {still_missing[:5]}...")
        print("[WARN] 数据缺失将影响评分准确性！")

    if first_limit_only:
        history_file = os.path.join(os.path.dirname(__file__), 'limit_up_history.json')
        stocks = filter_first_limit_stocks(stocks, history_file)
        print(f"第一板涨停: {len(stocks)} 只")

        save_history(history_file, stocks)

    enriched = enrich_stock_data(stocks, basic_info)

    return enriched


if __name__ == '__main__':
    print("="*60)
    print("涨停板数据获取 v4")
    print("="*60)

    stocks = fetch_limit_up_data(first_limit_only=False)  # 获取所有涨停股

    print(f"\n共获取 {len(stocks)} 只涨停股")

    # 分类显示
    chip_stocks = [s for s in stocks if s.get('is_chip')]
    normal_stocks = [s for s in stocks if not s.get('is_chip')]

    print(f"\n科创板/次新股: {len(chip_stocks)} 只")
    print(f"主板/中小板: {len(normal_stocks)} 只")

    # 显示主板股票
    print("\n主板涨停股（前10只）:")
    print("-"*80)
    for i, s in enumerate(normal_stocks[:10], 1):
        cap = s.get('float_cap_yi', 0)
        cap_str = f"{cap:.1f}亿" if cap > 0 else "N/A"
        sealed = s.get('sealed_amount', 0) / 1e8
        sealed_str = f"{sealed:.2f}亿" if sealed > 0 else "N/A"
        buy_advice = s.get('buy_advice', 'N/A')
        
        print(f"{i:2d}. {s['name']:8s} ({s['code']}) "
              f"涨:{s['change_pct']:+.1f}% 换手:{s['turnover']:.1f}% "
              f"封单:{sealed_str:>8s} 市值:{cap_str:>10s} | {buy_advice}")