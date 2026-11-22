"""
ETF/LOF 折溢价追踪脚本
数据源：
  - ETF列表：akshare fund_etf_fund_daily_em
  - LOF列表：akshare fund_lof_spot_em（含白银/原油等QDII LOF）
  - 申购赎回状态：akshare fund_purchase_em
  - 净值：天天基金实时估算 / 历史净值
  - 市价：腾讯财经实时行情

折溢价率 = (市价 - 净值) / 净值 × 100%
  负值 = 折价（市价 < 净值）
  正值 = 溢价（市价 > 净值）
"""
import requests
import pandas as pd
import sys
import re
import time

sys.stdout.reconfigure(encoding='utf-8')


def get_latest_nav_pingzhong(fund_code):
    """从天天基金 pingzhongdata 获取最新净值（适用 ETF 和 LOF）"""
    url = f'http://fund.eastmoney.com/pingzhongdata/{fund_code}.js?v=1'
    try:
        r = requests.get(url, headers={'Referer': 'https://fund.eastmoney.com/'}, timeout=6)
        text = r.text
        m = re.search(r'Data_netWorthTrend\s*=\s*\[(.*?)\]', text, re.DOTALL)
        if m:
            items = re.findall(r'"y":([\d.]+)', m.group(1))
            if items:
                return float(items[-1])
    except:
        pass
    return None


def get_realtime_nav_gz(fund_code):
    """天天基金实时估算净值（交易日盘中有效，收盘后返回昨日净值）"""
    url = f'https://fundgz.1234567.com.cn/js/{fund_code}.js'
    try:
        r = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=5)
        text = r.text.strip()
        if text.startswith('jsonpgz'):
            m = re.search(r'\((.+)\)', text)
            if m:
                d = eval(m.group(1))
                gsz = float(d.get('gsz', 0))
                dwjz = float(d.get('dwjz', 0))
                return gsz if gsz > 0 else dwjz
    except:
        pass
    return None


def get_nav(code):
    """先用实时估算，失败则用历史净值"""
    nav = get_realtime_nav_gz(code)
    if nav and nav > 0:
        return nav
    return get_latest_nav_pingzhong(code)


def get_tencent_price(codes):
    """腾讯财经批量获取实时市价"""
    price_dict = {}

    def prefix(c):
        return 'sh' if c.startswith(('5', '6', '9')) else 'sz'

    batches = [codes[i:i+50] for i in range(0, len(codes), 50)]
    for batch in batches:
        qcodes = [prefix(c) + c for c in batch]
        url = f'https://qt.gtimg.cn/q={",".join(qcodes)}'
        try:
            r = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=8)
            for line in r.text.strip().split('\n'):
                line = line.strip()
                if not line or '=' not in line:
                    continue
                var_m = re.match(r'v_(\w+)="(.+)"', line)
                if not var_m:
                    continue
                var_name = var_m.group(1)
                parts = var_m.group(2).split('~')
                if len(parts) < 5:
                    continue
                code = var_name[2:] if var_name.startswith(('sz', 'sh')) else var_name
                try:
                    price = float(parts[3])
                    if price > 0:
                        price_dict[code] = price
                except:
                    pass
        except Exception as e:
            print(f'  腾讯接口批次失败: {e}')
        time.sleep(0.1)

    return price_dict


def get_purchase_status():
    """获取申购赎回状态表（akshare fund_purchase_em）"""
    import akshare as ak
    print('获取申购赎回状态（东方财富）...')
    df = ak.fund_purchase_em()
    df['基金代码'] = df['基金代码'].astype(str).str.zfill(6)

    def fmt_limit(v):
        try:
            v = float(v)
            if v >= 1e10:
                return '无限额'
            elif v >= 1e8:
                return f'{v/1e8:.0f}亿'
            elif v >= 1e4:
                return f'{v/1e4:.0f}万'
            else:
                return f'{v:.0f}元'
        except:
            return '—'

    def fmt_date(v):
        try:
            if pd.isna(v):
                return '—'
            return str(v)[:10]
        except:
            return '—'

    status_map = {}
    for _, r in df.iterrows():
        code = r['基金代码']
        status_map[code] = {
            '申购': r.get('申购状态', '—'),
            '赎回': r.get('赎回状态', '—'),
            '下一开放日': fmt_date(r.get('下一开放日')),
            '日限额': fmt_limit(r.get('日累计限定金额')),
        }
    print(f'  获取状态: {len(status_map)} 只')
    return status_map


def build_universe():
    """合并 ETF + LOF 全量代码"""
    import akshare as ak
    rows = []

    print('获取ETF列表...')
    df_etf = ak.fund_etf_fund_daily_em()
    df_etf.columns = [c.strip() for c in df_etf.columns]
    for _, r in df_etf.iterrows():
        rows.append({'code': str(r['基金代码']), 'name': str(r['基金简称']), 'type': 'ETF'})
    print(f'  ETF: {len(df_etf)} 只')

    print('获取LOF列表...')
    df_lof = ak.fund_lof_spot_em()
    etf_codes = set(df_etf['基金代码'].astype(str))
    for _, r in df_lof.iterrows():
        code = str(r['代码'])
        if code not in etf_codes:
            rows.append({'code': code, 'name': str(r['名称']), 'type': 'LOF'})
    lof_count = len([x for x in rows if x['type'] == 'LOF'])
    print(f'  LOF（ETF外新增）: {lof_count} 只')

    return pd.DataFrame(rows)


def fmt_status(申购, 赎回, 下一开放日, 日限额):
    """格式化申购赎回状态为简短字符串"""
    申购_s = '✅申购' if '开放' in str(申购) else '🚫申购'
    赎回_s = '✅赎回' if '开放' in str(赎回) else '🚫赎回'
    parts = [申购_s, 赎回_s]
    if 日限额 not in ('无限额', '—', ''):
        parts.append(f'限{日限额}/日')
    if 下一开放日 != '—':
        parts.append(f'下次:{下一开放日}')
    return ' | '.join(parts)


def main(top=20):
    import argparse
    parser = argparse.ArgumentParser(description='ETF/LOF 折溢价追踪')
    parser.add_argument('--top', type=int, default=top, help='显示Top N（默认20）')
    args = parser.parse_args()
    top_n = args.top

    print('=' * 70)
    print(f'ETF/LOF 折溢价追踪（Top {top_n}，含白银/原油等QDII LOF）')
    print('折价 = 市价 < 净值 | 溢价 = 市价 > 净值')
    print('=' * 70)

    universe = build_universe()
    all_codes = universe['code'].tolist()
    print(f'\n合计 {len(all_codes)} 只（ETF + LOF）')

    status_map = get_purchase_status()

    print('\n获取腾讯实时行情...')
    price_dict = get_tencent_price(all_codes)
    print(f'市价获取成功: {len(price_dict)} 只')

    universe = universe[universe['code'].isin(price_dict)].copy()
    universe['市价'] = universe['code'].map(price_dict)

    print(f'\n获取净值（{len(universe)} 只）...')
    nav_list = {}
    total = len(universe)
    for i, (_, row) in enumerate(universe.iterrows()):
        code = row['code']
        nav = get_nav(code)
        if nav:
            nav_list[code] = nav
        if (i + 1) % 100 == 0:
            print(f'  进度: {i+1}/{total}')
        time.sleep(0.03)

    print(f'净值获取成功: {len(nav_list)} 只')

    universe['净值'] = universe['code'].map(nav_list)
    valid = universe.dropna(subset=['净值', '市价']).copy()
    valid = valid[(valid['净值'] > 0) & (valid['市价'] > 0)]
    valid['折溢价率'] = (valid['市价'] - valid['净值']) / valid['净值'] * 100

    discount = valid[valid['折溢价率'] < 0].nsmallest(top_n, '折溢价率')
    premium  = valid[valid['折溢价率'] > 0].nlargest(top_n, '折溢价率')

    sep = '─' * 80

    def print_table(title, rows_df):
        print('\n' + sep)
        print(title)
        print(sep)
        print(f'{"#":<3} {"代码":<8} {"名称":<18} {"净值":>8} {"市价":>8} {"折溢价率":>8}  {"申购/赎回状态"}')
        print(sep)
        for i, (_, r) in enumerate(rows_df.iterrows(), 1):
            s = status_map.get(r['code'], {})
            申购 = s.get('申购', '—')
            赎回 = s.get('赎回', '—')
            下一开放日 = s.get('下一开放日', '—')
            日限额 = s.get('日限额', '—')
            status_str = fmt_status(申购, 赎回, 下一开放日, 日限额)
            print(f'{i:<3} {r["code"]:<8} {r["name"]:<18} '
                  f'{r["净值"]:>8.4f} {r["市价"]:>8.3f} '
                  f'{r["折溢价率"]:>+7.2f}%  {status_str}')

    print_table(f'⬇️  折价TOP{top_n}（买入机会：市价 < 净值，折扣最大）', discount)
    print_table(f'⬆️  溢价TOP{top_n}（赎回机会：市价 > 净值，溢价最高）', premium)

    print('\n注：折溢价率=(市价-净值)/净值×100%，负值=折价，正值=溢价')
    print('净值：天天基金实时估算/历史净值；市价：腾讯财经；申购赎回状态：东方财富')


if __name__ == '__main__':
    main(top=20)
