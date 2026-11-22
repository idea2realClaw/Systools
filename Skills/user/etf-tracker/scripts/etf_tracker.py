#!/usr/bin/env python3
"""
ETF Tracker - 追踪 ETF 份额规模变化趋势
数据来源：iShares 官网（精确份额）+ Yahoo Finance（价格）

用法:
  python etf_tracker.py track --symbol TLT --days 90
  python etf_tracker.py track --symbol TLT --start 2025-01-01 --end 2026-04-12
  python etf_tracker.py get   --symbol TLT --date 2026-04-09
  python etf_tracker.py report --symbol TLT --days 180 --output report.html
"""

import sys
import os
import re
import json
import time
import argparse
import requests
from datetime import date, timedelta, datetime

sys.stdout.reconfigure(encoding='utf-8')

# ─────────────────────────────────────────────────────────
# 支持的 iShares ETF 配置（productId 对应 iShares 官网 URL 中的数字）
# ─────────────────────────────────────────────────────────
ISHARES_ETF_MAP = {
    'TLT': {'productId': '239454', 'slug': 'ishares-20-year-treasury-bond-etf', 'name': 'iShares 20+ Year Treasury Bond ETF'},
    'IEF': {'productId': '239456', 'slug': 'ishares-7-10-year-treasury-bond-etf', 'name': 'iShares 7-10 Year Treasury Bond ETF'},
    'SHY': {'productId': '239452', 'slug': 'ishares-1-3-year-treasury-bond-etf', 'name': 'iShares 1-3 Year Treasury Bond ETF'},
    'LQD': {'productId': '239566', 'slug': 'ishares-iboxx-investment-grade-corporate-bond-etf', 'name': 'iShares iBoxx $ Investment Grade Corporate Bond ETF'},
    'HYG': {'productId': '239565', 'slug': 'ishares-iboxx-high-yield-corporate-bond-etf', 'name': 'iShares iBoxx $ High Yield Corporate Bond ETF'},
    'AGG': {'productId': '239458', 'slug': 'ishares-core-total-us-bond-market-etf', 'name': 'iShares Core U.S. Aggregate Bond ETF'},
    'IVV': {'productId': '239726', 'slug': 'ishares-core-sp-500-etf', 'name': 'iShares Core S&P 500 ETF'},
    'EEM': {'productId': '239637', 'slug': 'ishares-msci-emerging-markets-etf', 'name': 'iShares MSCI Emerging Markets ETF'},
    'IWM': {'productId': '239710', 'slug': 'ishares-russell-2000-etf', 'name': 'iShares Russell 2000 ETF'},
    'IEFA': {'productId': '253741', 'slug': 'ishares-core-msci-eafe-etf', 'name': 'iShares Core MSCI EAFE ETF'},
}

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/121.0.0.0 Safari/537.36',
    'Referer': 'https://www.ishares.com/',
    'Accept': 'text/csv,*/*',
}

# ─────────────────────────────────────────────────────────
# 核心数据获取函数
# ─────────────────────────────────────────────────────────

def fetch_ishares_data(symbol: str, date_str: str) -> dict:
    """
    从 iShares 官网获取指定 ETF 指定日期的持仓数据。
    date_str 格式：YYYYMMDD
    返回 dict: {date, shares_outstanding, fund_name, as_of_date}
    """
    cfg = ISHARES_ETF_MAP.get(symbol.upper())
    if not cfg:
        raise ValueError(f"不支持的ETF：{symbol}。支持的有：{list(ISHARES_ETF_MAP.keys())}")

    pid = cfg['productId']
    slug = cfg['slug']
    # iShares 官网 CSV API，固定时间戳 1467271812596
    url = (
        f"https://www.ishares.com/us/products/{pid}/{slug}"
        f"/1467271812596.ajax?fileType=csv&fileName={symbol}_nav"
        f"&dataType=navs&asOfDate={date_str}"
    )
    r = requests.get(url, headers=HEADERS, timeout=15)
    if r.status_code != 200:
        return None

    result = {'date': date_str, 'shares_outstanding': None, 'as_of_date': None, 'fund_name': None}
    for line in r.text.splitlines():
        if 'Shares Outstanding' in line:
            m = re.search(r'"([\d,\.]+)"', line)
            if m:
                result['shares_outstanding'] = float(m.group(1).replace(',', ''))
        elif 'Fund Holdings as of' in line:
            m = re.search(r'"(.+?)"', line)
            if m:
                result['as_of_date'] = m.group(1)
        elif cfg['name'][:20] in line or symbol in line[:30]:
            result['fund_name'] = line.split(',')[0].strip().strip('"')

    return result if result['shares_outstanding'] else None


def get_trading_days(start_date: date, end_date: date) -> list:
    """生成交易日列表（工作日，排除周末）"""
    days = []
    cur = start_date
    while cur <= end_date:
        if cur.weekday() < 5:  # 0-4 = 周一到周五
            days.append(cur)
        cur += timedelta(days=1)
    return days


def fetch_price_history(symbol: str, start_date: date, end_date: date) -> dict:
    """
    用 yfinance 获取价格历史，返回 {date_str: close_price}
    如果 yfinance 不可用，返回空字典
    """
    prices = {}
    try:
        import yfinance as yf
        ticker = yf.Ticker(symbol)
        hist = ticker.history(start=start_date.strftime('%Y-%m-%d'),
                              end=(end_date + timedelta(days=1)).strftime('%Y-%m-%d'))
        if not hist.empty:
            for idx, row in hist.iterrows():
                d_str = idx.strftime('%Y%m%d')
                prices[d_str] = round(float(row['Close']), 4)
        return prices
    except Exception as e:
        print(f"[警告] yfinance 获取价格失败: {e}", file=sys.stderr)
        return {}


def load_cached_data(symbol: str, cache_file: str = None) -> dict:
    """
    加载本地缓存的份额历史数据，返回 {date_iso: record} 字典
    """
    if not cache_file:
        cache_file = os.path.join(os.path.dirname(__file__), '..', f'{symbol}_shares_history.json')
    cache_file = os.path.abspath(cache_file)
    if not os.path.exists(cache_file):
        return {}
    try:
        with open(cache_file, 'r', encoding='utf-8') as f:
            raw = json.load(f)
        cached = {}
        for r in raw.get('data', []):
            cached[r['date']] = r
        return cached
    except Exception:
        return {}


def save_cached_data(symbol: str, records: list, cache_file: str = None):
    """
    保存份额历史数据到本地缓存 JSON
    """
    if not cache_file:
        cache_file = os.path.join(os.path.dirname(__file__), '..', f'{symbol}_shares_history.json')
    cache_file = os.path.abspath(cache_file)
    with open(cache_file, 'w', encoding='utf-8') as f:
        json.dump({'symbol': symbol, 'data': records}, f, ensure_ascii=False, indent=2)


def fetch_shares_history(symbol: str, start_date: date, end_date: date,
                         sample_interval: int = 5, verbose: bool = True,
                         use_cache: bool = True) -> list:
    """
    批量获取指定区间内的份额历史数据。
    sample_interval: 每隔N个交易日采样一次（减少请求数）
    use_cache: 是否利用本地缓存，避免重复请求
    返回 list of {date, date_str, shares, shares_M, as_of}，按日期升序排列
    """
    trading_days = get_trading_days(start_date, end_date)
    # 采样
    sampled = trading_days[::sample_interval]
    # 始终包含最后一天
    if trading_days and trading_days[-1] not in sampled:
        sampled.append(trading_days[-1])

    # 加载缓存
    cached = load_cached_data(symbol) if use_cache else {}
    cached_dates = set(cached.keys())

    # 只获取缓存中没有的日期
    to_fetch = [d for d in sampled if d.isoformat() not in cached_dates]
    cached_hits = len(sampled) - len(to_fetch)

    if verbose:
        print(f"📊 采集 {symbol} 份额数据：共 {len(sampled)} 个时间点（{start_date} ~ {end_date}）")
        if cached_hits > 0:
            print(f"   ✅ 缓存命中 {cached_hits} 个，需要新抓取 {len(to_fetch)} 个")

    new_results = []
    total = len(to_fetch)

    for i, d in enumerate(to_fetch):
        date_str = d.strftime('%Y%m%d')
        data = fetch_ishares_data(symbol, date_str)
        if data and data['shares_outstanding']:
            rec = {
                'date': d.isoformat(),
                'date_str': date_str,
                'shares': data['shares_outstanding'],
                'shares_M': round(data['shares_outstanding'] / 1e6, 2),
                'as_of': data.get('as_of_date', ''),
            }
            new_results.append(rec)
            cached[d.isoformat()] = rec
            if verbose:
                print(f"  [{i+1:3d}/{total}] {d.isoformat()} → {data['shares_outstanding']/1e6:.1f}M shares", flush=True)
        else:
            if verbose:
                print(f"  [{i+1:3d}/{total}] {d.isoformat()} → 无数据（非交易日或休市）", flush=True)
        time.sleep(0.3)

    # 更新缓存文件（追加新数据）
    if use_cache and new_results:
        all_cached = sorted(cached.values(), key=lambda x: x['date'])
        save_cached_data(symbol, all_cached)
        if verbose:
            print(f"   💾 缓存已更新，共 {len(all_cached)} 条记录")

    # 按采样日期顺序返回最终结果（从缓存+新数据中取）
    results = []
    for d in sampled:
        d_iso = d.isoformat()
        if d_iso in cached:
            results.append(cached[d_iso])

    return results


# ─────────────────────────────────────────────────────────
# 命令：get（单日查询）
# ─────────────────────────────────────────────────────────

def cmd_get(args):
    symbol = args.symbol.upper()
    date_str = args.date.replace('-', '')
    print(f"🔍 查询 {symbol} 在 {args.date} 的数据...")
    data = fetch_ishares_data(symbol, date_str)
    if data and data['shares_outstanding']:
        shares = data['shares_outstanding']
        print(f"\n📌 {ISHARES_ETF_MAP[symbol]['name']}")
        print(f"   日期：{data.get('as_of_date', args.date)}")
        print(f"   份额：{shares/1e6:.2f}M（{shares:,.0f} shares）")
    else:
        print(f"❌ 无数据（{args.date} 可能是非交易日或iShares暂无数据）")


# ─────────────────────────────────────────────────────────
# 命令：track（批量历史追踪）
# ─────────────────────────────────────────────────────────

def cmd_track(args):
    symbol = args.symbol.upper()

    if hasattr(args, 'start') and args.start:
        start_date = date.fromisoformat(args.start)
    else:
        start_date = date.today() - timedelta(days=getattr(args, 'days', 90))

    if hasattr(args, 'end') and args.end:
        end_date = date.fromisoformat(args.end)
    else:
        end_date = date.today()

    interval = getattr(args, 'interval', 5)
    results = fetch_shares_history(symbol, start_date, end_date, sample_interval=interval, use_cache=True)

    if not results:
        print("❌ 没有获取到任何数据")
        return

    print(f"\n{'─'*55}")
    print(f"{'日期':<14} {'份额(百万)':<14} {'变化(百万)':<14}")
    print(f"{'─'*55}")
    prev = None
    for r in results:
        chg = ''
        if prev is not None:
            delta = r['shares_M'] - prev
            sign = '+' if delta >= 0 else ''
            chg = f"{sign}{delta:.1f}M"
        print(f"{r['date']:<14} {r['shares_M']:>10.1f}M   {chg}")
        prev = r['shares_M']
    print(f"{'─'*55}")

    # 统计
    if len(results) >= 2:
        first = results[0]
        last = results[-1]
        total_change = last['shares_M'] - first['shares_M']
        pct_change = total_change / first['shares_M'] * 100
        print(f"\n📈 区间统计 ({first['date']} ~ {last['date']}):")
        print(f"   期初份额：{first['shares_M']:.1f}M")
        print(f"   期末份额：{last['shares_M']:.1f}M")
        print(f"   净变化：  {total_change:+.1f}M ({pct_change:+.1f}%)")
        max_r = max(results, key=lambda x: x['shares_M'])
        min_r = min(results, key=lambda x: x['shares_M'])
        print(f"   峰值：    {max_r['shares_M']:.1f}M ({max_r['date']})")
        print(f"   谷值：    {min_r['shares_M']:.1f}M ({min_r['date']})")

    # 保存 JSON
    out_path = os.path.join(os.path.dirname(__file__), '..', f'{symbol}_shares_history.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump({'symbol': symbol, 'data': results}, f, ensure_ascii=False, indent=2)
    print(f"\n💾 数据已保存：{os.path.abspath(out_path)}")

    return results


# ─────────────────────────────────────────────────────────
# 命令：report（HTML 可视化报告）
# ─────────────────────────────────────────────────────────

def cmd_report(args):
    symbol = args.symbol.upper()

    if hasattr(args, 'start') and args.start:
        start_date = date.fromisoformat(args.start)
    else:
        days = getattr(args, 'days', 180)
        start_date = date.today() - timedelta(days=days)

    if hasattr(args, 'end') and args.end:
        end_date = date.fromisoformat(args.end)
    else:
        end_date = date.today()

    interval = getattr(args, 'interval', 5)

    print(f"🔄 获取 {symbol} 份额历史数据...")
    shares_data = fetch_shares_history(symbol, start_date, end_date, sample_interval=interval, use_cache=True)

    if not shares_data:
        print("❌ 没有获取到数据，无法生成报告")
        return

    print(f"🔄 获取 {symbol} 价格历史数据...")
    prices = fetch_price_history(symbol, start_date, end_date)

    # 合并价格到份额数据
    for r in shares_data:
        r['price'] = prices.get(r['date_str'])
        if r['price'] and r['shares']:
            r['total_assets_B'] = round(r['price'] * r['shares'] / 1e9, 3)
        else:
            r['total_assets_B'] = None

    # 统计
    etf_name = ISHARES_ETF_MAP[symbol]['name']
    first = shares_data[0]
    last = shares_data[-1]
    total_change = last['shares_M'] - first['shares_M']
    pct_change = total_change / first['shares_M'] * 100
    max_r = max(shares_data, key=lambda x: x['shares_M'])
    min_r = min(shares_data, key=lambda x: x['shares_M'])

    # 构建图表数据
    dates_js = json.dumps([r['date'] for r in shares_data])
    shares_js = json.dumps([r['shares_M'] for r in shares_data])
    prices_js = json.dumps([r.get('price') for r in shares_data])
    assets_js = json.dumps([r.get('total_assets_B') for r in shares_data])

    html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{symbol} ETF 份额追踪报告</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
          background: #0f1117; color: #e8eaed; min-height: 100vh; padding: 24px; }}
  h1 {{ font-size: 1.8em; font-weight: 700; margin-bottom: 6px; color: #fff; }}
  .subtitle {{ color: #8d9498; margin-bottom: 28px; font-size: 0.95em; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 16px; margin-bottom: 28px; }}
  .card {{ background: #1c1e26; border: 1px solid #2a2d38; border-radius: 12px;
           padding: 20px 24px; }}
  .card-label {{ font-size: 0.78em; color: #8d9498; text-transform: uppercase;
                 letter-spacing: 0.08em; margin-bottom: 8px; }}
  .card-value {{ font-size: 1.8em; font-weight: 700; color: #fff; }}
  .card-sub {{ font-size: 0.82em; color: #8d9498; margin-top: 4px; }}
  .up {{ color: #ff4d4f; }}
  .down {{ color: #52c41a; }}
  .chart-container {{ background: #1c1e26; border: 1px solid #2a2d38; border-radius: 12px;
                      padding: 24px; margin-bottom: 20px; }}
  .chart-title {{ font-size: 1.05em; font-weight: 600; margin-bottom: 16px; color: #ccc; }}
  canvas {{ max-height: 320px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.87em; }}
  th, td {{ padding: 10px 14px; text-align: right; border-bottom: 1px solid #2a2d38; }}
  th {{ color: #8d9498; font-weight: 500; text-align: right; background: #1c1e26; }}
  td:first-child, th:first-child {{ text-align: left; }}
  tr:hover td {{ background: #232636; }}
  .footer {{ text-align: center; color: #555; font-size: 0.78em; margin-top: 28px; }}
</style>
</head>
<body>
<h1>📊 {symbol} ETF 份额追踪报告</h1>
<p class="subtitle">{etf_name} &nbsp;|&nbsp; {first['date']} 至 {last['date']} &nbsp;|&nbsp; 数据来源：iShares 官网</p>

<div class="cards">
  <div class="card">
    <div class="card-label">最新份额</div>
    <div class="card-value">{last['shares_M']:.0f}M</div>
    <div class="card-sub">截至 {last['date']}</div>
  </div>
  <div class="card">
    <div class="card-label">区间净变化</div>
    <div class="card-value {'up' if total_change < 0 else 'down'}">{total_change:+.0f}M</div>
    <div class="card-sub">{pct_change:+.1f}% / {abs((date.fromisoformat(last['date']) - date.fromisoformat(first['date'])).days)}天</div>
  </div>
  <div class="card">
    <div class="card-label">峰值份额</div>
    <div class="card-value">{max_r['shares_M']:.0f}M</div>
    <div class="card-sub">{max_r['date']}</div>
  </div>
  <div class="card">
    <div class="card-label">谷值份额</div>
    <div class="card-value">{min_r['shares_M']:.0f}M</div>
    <div class="card-sub">{min_r['date']}</div>
  </div>
  {"" if not last.get('price') else f'''
  <div class="card">
    <div class="card-label">最新价格 (USD)</div>
    <div class="card-value">${last['price']:.2f}</div>
    <div class="card-sub">{last['date']}</div>
  </div>
  '''}
  {"" if not last.get('total_assets_B') else f'''
  <div class="card">
    <div class="card-label">估算总资产</div>
    <div class="card-value">${last['total_assets_B']:.1f}B</div>
    <div class="card-sub">价格 × 份额</div>
  </div>
  '''}
</div>

<div class="chart-container">
  <div class="chart-title">📈 份额规模趋势（百万份）</div>
  <canvas id="sharesChart"></canvas>
</div>

{"" if not any(r.get('price') for r in shares_data) else '''
<div class="chart-container">
  <div class="chart-title">💹 价格 vs 份额（双轴）</div>
  <canvas id="dualChart"></canvas>
</div>
'''}

<div class="chart-container">
  <div class="chart-title">📋 详细数据</div>
  <table>
    <thead>
      <tr>
        <th>日期</th>
        <th>份额 (M)</th>
        <th>价格 (USD)</th>
        <th>估算总资产 (B)</th>
        <th>较前次变化 (M)</th>
      </tr>
    </thead>
    <tbody>
""" + ''.join([
    f"""      <tr>
        <td>{r['date']}</td>
        <td>{r['shares_M']:.1f}</td>
        <td>{"$" + str(r['price']) if r.get('price') else "—"}</td>
        <td>{"$" + str(r.get('total_assets_B')) + "B" if r.get('total_assets_B') else "—"}</td>
        <td class="{'up' if shares_data[i]['shares_M'] - shares_data[i-1]['shares_M'] < 0 else 'down' if i > 0 and shares_data[i]['shares_M'] != shares_data[i-1]['shares_M'] else ''}">{
            ('+' if shares_data[i]['shares_M'] >= shares_data[i-1]['shares_M'] else '') +
            f"{shares_data[i]['shares_M'] - shares_data[i-1]['shares_M']:+.1f}"
            if i > 0 else "—"
        }</td>
      </tr>
"""
    for i, r in enumerate(reversed(shares_data))
]) + """    </tbody>
  </table>
</div>

<div class="footer">数据来源：iShares 官网 · 生成时间：""" + datetime.now().strftime('%Y-%m-%d %H:%M') + """ · ETF Tracker Skill</div>

<script>
const labels = """ + dates_js + """;
const sharesData = """ + shares_js + """;
const pricesData = """ + prices_js + """;
const assetsData = """ + assets_js + """;

// 配置共用
Chart.defaults.color = '#8d9498';
Chart.defaults.borderColor = '#2a2d38';

// 份额趋势图
const sharesCtx = document.getElementById('sharesChart').getContext('2d');
new Chart(sharesCtx, {
  type: 'line',
  data: {
    labels: labels,
    datasets: [{
      label: '份额 (M)',
      data: sharesData,
      borderColor: '#4dabf7',
      backgroundColor: 'rgba(77,171,247,0.08)',
      borderWidth: 2,
      pointRadius: 3,
      pointHoverRadius: 6,
      fill: true,
      tension: 0.3,
    }]
  },
  options: {
    responsive: true,
    interaction: { mode: 'index', intersect: false },
    plugins: { legend: { display: false } },
    scales: {
      x: { grid: { color: '#2a2d38' }, ticks: { maxTicksLimit: 12 } },
      y: {
        grid: { color: '#2a2d38' },
        ticks: { callback: v => v + 'M' }
      }
    }
  }
});

// 双轴图（价格 + 份额）
const dualEl = document.getElementById('dualChart');
if (dualEl && pricesData.some(v => v !== null)) {
  new Chart(dualEl.getContext('2d'), {
    type: 'line',
    data: {
      labels: labels,
      datasets: [
        {
          label: '价格 (USD)',
          data: pricesData,
          borderColor: '#ffd43b',
          backgroundColor: 'rgba(255,212,59,0.05)',
          borderWidth: 2,
          pointRadius: 2,
          yAxisID: 'yPrice',
          tension: 0.3,
        },
        {
          label: '份额 (M)',
          data: sharesData,
          borderColor: '#4dabf7',
          backgroundColor: 'rgba(77,171,247,0.05)',
          borderWidth: 2,
          pointRadius: 2,
          yAxisID: 'yShares',
          tension: 0.3,
        }
      ]
    },
    options: {
      responsive: true,
      interaction: { mode: 'index', intersect: false },
      scales: {
        x: { grid: { color: '#2a2d38' }, ticks: { maxTicksLimit: 12 } },
        yPrice: {
          type: 'linear', position: 'left',
          grid: { color: '#2a2d38' },
          ticks: { callback: v => '$' + v }
        },
        yShares: {
          type: 'linear', position: 'right',
          grid: { drawOnChartArea: false },
          ticks: { callback: v => v + 'M' }
        }
      }
    }
  });
}
</script>
</body>
</html>"""

    out_file = getattr(args, 'output', None) or f'{symbol}_etf_report.html'
    if not os.path.isabs(out_file):
        out_file = os.path.join(os.getcwd(), out_file)

    with open(out_file, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"\n✅ HTML 报告已生成：{out_file}")
    return out_file


# ─────────────────────────────────────────────────────────
# 主入口
# ─────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='ETF 份额规模追踪工具')
    subparsers = parser.add_subparsers(dest='command', required=True)

    # get 命令
    p_get = subparsers.add_parser('get', help='查询单日份额数据')
    p_get.add_argument('--symbol', required=True, help='ETF代码，如 TLT')
    p_get.add_argument('--date', required=True, help='日期，如 2026-04-09 或 20260409')

    # track 命令
    p_track = subparsers.add_parser('track', help='批量追踪历史份额趋势')
    p_track.add_argument('--symbol', required=True, help='ETF代码，如 TLT')
    p_track.add_argument('--days', type=int, default=90, help='向前回溯天数（默认90天）')
    p_track.add_argument('--start', help='起始日期 YYYY-MM-DD')
    p_track.add_argument('--end', help='结束日期 YYYY-MM-DD')
    p_track.add_argument('--interval', type=int, default=5, help='采样间隔（工作日数，默认5=每周）')

    # report 命令
    p_report = subparsers.add_parser('report', help='生成 HTML 可视化报告')
    p_report.add_argument('--symbol', required=True, help='ETF代码，如 TLT')
    p_report.add_argument('--days', type=int, default=180, help='向前回溯天数（默认180天）')
    p_report.add_argument('--start', help='起始日期 YYYY-MM-DD')
    p_report.add_argument('--end', help='结束日期 YYYY-MM-DD')
    p_report.add_argument('--interval', type=int, default=5, help='采样间隔（工作日数，默认5=每周）')
    p_report.add_argument('--output', help='输出文件名（默认 SYMBOL_etf_report.html）')

    args = parser.parse_args()

    if args.command == 'get':
        cmd_get(args)
    elif args.command == 'track':
        cmd_track(args)
    elif args.command == 'report':
        cmd_report(args)


if __name__ == '__main__':
    main()
