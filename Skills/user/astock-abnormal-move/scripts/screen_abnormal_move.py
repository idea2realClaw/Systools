#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股异动分析筛查脚本
使用AKShare获取数据，筛查前一天涨幅低于5%，今天涨幅超过5%，换手率大于3%，成交量放大的股票

筛选标准：
- 前日涨幅：< 5%
- 今日涨幅：> 5%
- 换手率：> 3%
- 成交量：≥ 20日均量 × 2倍
- 排除ST股
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import akshare as ak

# ========== 可调整参数 ==========
PREV_DAY_MAX_CHANGE = 5.0   # 前日最大涨幅限制（%）
TODAY_MIN_CHANGE = 5.0      # 今日最小涨幅要求（%）
MIN_TURNOVER = 3.0          # 最小换手率要求（%）
VOLUME_RATIO = 2.0          # 放量倍数要求
VOLUME_MA_PERIOD = 20       # 成交量均线周期
EXCLUDE_ST = True           # 是否排除ST股
# ================================

def get_stock_list():
    """获取A股股票列表"""
    print("正在获取A股股票列表...")
    
    # 尝试多个数据源
    data_sources = [
        # 数据源1: 新浪财经
        ("sina", lambda: ak.stock_info_a_code_name()),
        # 数据源2: 东方财富
        ("em", lambda: ak.stock_info_a_code_name_em() if hasattr(ak, 'stock_info_a_code_name_em') else None),
    ]
    
    for source_name, fetch_func in data_sources:
        try:
            print(f"  尝试 {source_name} 数据源...")
            stock_df = fetch_func()
            
            if stock_df is None:
                continue
            
            if 'code' in stock_df.columns:
                # 标准格式：直接有code列
                stock_info = stock_df
            elif '股票代码' in stock_df.columns:
                # 东方财富格式：重命名列
                stock_info = stock_df.rename(columns={'股票代码': 'code', '股票名称': 'name'})
            else:
                continue
            
            # 过滤沪深股票（6开头、0开头、3开头）
            stock_info = stock_info[
                stock_info['code'].astype(str).str.match(r'^[036]\d{5}$')
            ]
            
            result = stock_info[['code', 'name']].drop_duplicates().to_dict('records')
            print(f"  成功获取 {len(result)} 只股票")
            return result
            
        except Exception as e:
            print(f"  {source_name} 数据源失败: {e}")
            continue
    
    print("所有数据源均失败，返回空列表")
    return []

def get_recent_data(stock_code, period=300):
    """获取股票近期历史数据用于计算"""
    try:
        end_date = datetime.now().strftime('%Y%m%d')
        start_date = pd.Timestamp(end_date) - pd.Timedelta(days=period*2)
        start_date = start_date.strftime('%Y%m%d')

        df = ak.stock_zh_a_hist(
            symbol=stock_code,
            period="daily",
            start_date=start_date,
            end_date=end_date,
            adjust="qfq"
        )
        return df
    except Exception:
        return None

def calculate_indicators(df):
    """计算技术指标"""
    if df is None or len(df) < VOLUME_MA_PERIOD + 5:
        return None

    # 确保数据按日期排序
    df = df.sort_values('日期').copy()
    
    # 需要至少2天的数据
    if len(df) < 2:
        return None

    # 提取需要的列
    close = df['收盘'].values
    volume = df['成交量'].values
    change_pct = df['涨跌幅'].values
    turnover = df['换手率'].values if '换手率' in df.columns else None

    # 今日数据（最后一根K线）
    today_close = close[-1]
    today_volume = volume[-1]
    today_change = change_pct[-1]
    today_turnover = turnover[-1] if turnover is not None else 0

    # 前日数据（倒数第二根K线）
    prev_change = change_pct[-2] if len(change_pct) >= 2 else 0
    prev_close = close[-2] if len(close) >= 2 else 0

    # 计算20日均量
    vol_ma20 = volume[-VOLUME_MA_PERIOD:].mean() if len(volume) >= VOLUME_MA_PERIOD else volume.mean()

    # 计算量比
    volume_ratio = today_volume / vol_ma20 if vol_ma20 > 0 else 0

    # 2日涨跌（从前日到今日）
    change_2d = (today_close / prev_close - 1) * 100 if prev_close > 0 else 0

    return {
        '前日涨幅%': round(prev_change, 2),
        '今日涨幅%': round(today_change, 2),
        '2日涨跌%': round(change_2d, 2),
        '换手率%': round(today_turnover, 2),
        '量比': round(volume_ratio, 2),
        '20日均量': round(vol_ma20, 0),
        '今日收盘': round(today_close, 2),
        '今日成交量': round(today_volume, 0),
    }

def screen_stocks():
    """主筛查函数"""
    print("=" * 70)
    print("A股异动分析筛查")
    print(f"筛查时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    print(f"\n筛选条件:")
    print(f"  - 前日涨幅：< {PREV_DAY_MAX_CHANGE}%")
    print(f"  - 今日涨幅：> {TODAY_MIN_CHANGE}%")
    print(f"  - 换手率：> {MIN_TURNOVER}%")
    print(f"  - 成交量：≥ 20日均量 × {VOLUME_RATIO} 倍")
    if EXCLUDE_ST:
        print(f"  - 排除ST股")
    print()

    # 获取股票列表
    stocks = get_stock_list()
    print(f"共获取 {len(stocks)} 只A股股票")

    results = []
    batch_size = 50
    total = len(stocks)

    print("\n开始筛查...")

    for i, stock in enumerate(stocks):
        code = stock['code']
        name = stock['name']

        # 进度显示
        if (i + 1) % batch_size == 0:
            print(f"  已处理 {i + 1}/{total} 只股票...")

        # 排除ST股
        if EXCLUDE_ST and (name.startswith('ST') or name.startswith('*ST')):
            continue

        # 获取数据
        df = get_recent_data(code)
        if df is None or len(df) < 2:
            continue

        # 计算指标
        indicators = calculate_indicators(df)
        if indicators is None:
            continue

        # 应用筛选条件
        # 1. 前日涨幅 < 5%
        # 2. 今日涨幅 > 5%
        # 3. 换手率 > 3%
        # 4. 量比 >= 2

        if (indicators['前日涨幅%'] < PREV_DAY_MAX_CHANGE and
            indicators['今日涨幅%'] > TODAY_MIN_CHANGE and
            indicators['换手率%'] > MIN_TURNOVER and
            indicators['量比'] >= VOLUME_RATIO):

            results.append({
                '股票代码': code,
                '股票名称': name,
                **indicators
            })

    # 按今日涨幅排序
    results.sort(key=lambda x: x['今日涨幅%'], reverse=True)

    print(f"\n筛查完成！共发现 {len(results)} 只符合条件的股票")
    print("=" * 70)

    # 显示结果
    if results:
        df_result = pd.DataFrame(results)

        # 计算综合评分（涨幅 + 换手率 + 量比）
        df_result['涨幅分'] = df_result['今日涨幅%'] * 2
        df_result['换手分'] = (df_result['换手率%'] - MIN_TURNOVER) * 3
        df_result['放量分'] = (df_result['量比'] - VOLUME_RATIO) * 5
        df_result['综合评分'] = (df_result['涨幅分'] + df_result['换手分'] + df_result['放量分']).round(1)
        df_result = df_result.sort_values('综合评分', ascending=False)

        # 选择显示列
        display_cols = ['股票代码', '股票名称', '前日涨幅%', '今日涨幅%', '换手率%', '量比', '综合评分']
        df_display = df_result[display_cols].head(30)

        print("\n【异动股票TOP30】\n")
        print(df_display.to_string(index=False))

        # 保存结果
        output_dir = Path(__file__).parent.parent / 'output'
        output_dir.mkdir(exist_ok=True)
        output_file = output_dir / f"abnormal_move_{datetime.now().strftime('%Y%m%d')}.csv"
        df_result.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"\n结果已保存至: {output_file}")

    else:
        print("\n未发现符合条件的股票")
        print("\n可能原因：")
        print("  - 今日市场异动股票较少")
        print("  - 筛选条件较为严格")
        print("  - 建议调整筛选参数")

    print("=" * 70)
    return results

if __name__ == "__main__":
    try:
        results = screen_stocks()
    except Exception as e:
        print(f"\n执行出错: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
