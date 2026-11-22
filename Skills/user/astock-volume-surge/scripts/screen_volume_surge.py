#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股成交量底部放量股票筛查脚本
使用AKShare获取数据，筛查价格处于相对底部且成交量明显放大的股票

筛选标准：
- 底部：价格不超过过去一年平均价格的130%
- 放量：今日成交量超过20日均量的2倍
- 涨幅：>3%
- 排除ST股
"""

import os
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import akshare as ak

# ========== 可调整参数 ==========
BOTTOM_THRESHOLD = 1.3      # 底部阈值（年均价倍数）
VOLUME_RATIO = 2.0         # 放量倍数要求
MIN_CHANGE_PCT = 3.0       # 最小涨幅要求（%）
MA_PERIOD = 250            # 年均线周期（交易日）
VOLUME_MA_PERIOD = 20      # 成交量均线周期
EXCLUDE_ST = True          # 是否排除ST股
# ================================

def get_trading_dates(count=300):
    """获取最近N个交易日日期"""
    try:
        trade_cal = ak.tool_trade_date_hist_sina()
        dates = trade_cal['trade_date'].tolist()
        dates = sorted([d for d in dates if str(d) <= datetime.now().strftime('%Y%m%d')])
        return dates[-count:]
    except Exception as e:
        print(f"获取交易日历失败: {e}")
        return []

def get_stock_list():
    """获取A股股票列表"""
    print("正在获取A股股票列表...")
    
    # 尝试多个数据源
    data_sources = [
        # 数据源1: 东方财富（推荐）
        ("em", lambda: ak.stock_info_a_code_name_em()),
        # 数据源2: 新浪财经
        ("sina", lambda: ak.stock_info_a_code_name()),
        # 数据源3: 腾讯财经
        ("tencent", lambda: ak.stock_zh_a_spot_em()),
    ]
    
    for source_name, fetch_func in data_sources:
        try:
            print(f"  尝试 {source_name} 数据源...")
            stock_df = fetch_func()
            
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

def get_daily_data(stock_code):
    """获取单只股票历史日线数据"""
    try:
        df = ak.stock_zh_a_hist(
            symbol=stock_code,
            period="daily",
            start_date=(datetime.now().strftime('%Y%m%d')),
            end_date=(datetime.now().strftime('%Y%m%d')),
            adjust="qfq"
        )
        return df
    except Exception:
        return None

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
    if df is None or len(df) < VOLUME_MA_PERIOD + 10:
        return None

    # 确保数据按日期排序
    df = df.sort_values('日期').tail(MA_PERIOD + 10).copy()

    # 提取需要的列
    close = df['收盘'].values
    volume = df['成交量'].values
    change_pct = df['涨跌幅'].values

    if len(close) < MA_PERIOD:
        return None

    # 计算年均线（250日）
    ma_year = close[-MA_PERIOD:].mean()

    # 计算20日均量
    vol_ma20 = volume[-VOLUME_MA_PERIOD:].mean()

    # 今日数据（最后一根K线）
    today_close = close[-1]
    today_volume = volume[-1]
    today_change = change_pct[-1]

    # 计算指标
    price_ratio = today_close / ma_year if ma_year > 0 else 999
    volume_ratio = today_volume / vol_ma20 if vol_ma20 > 0 else 0

    # 5日涨跌
    if len(close) >= 6:
        change_5d = (close[-1] / close[-6] - 1) * 100
    else:
        change_5d = 0

    return {
        '距年均线%': round(price_ratio * 100, 1),
        '今日收盘': round(today_close, 2),
        '今日涨幅%': round(today_change, 2),
        '量比': round(volume_ratio, 2),
        '20日均量': round(vol_ma20, 0),
        '5日涨跌%': round(change_5d, 2),
        '年均价': round(ma_year, 2)
    }

def screen_stocks():
    """主筛查函数"""
    print("=" * 60)
    print("A股成交量底部放量股票筛查")
    print(f"筛查时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    print(f"\n筛选条件:")
    print(f"  - 底部：价格 ≤ 年均价 × {BOTTOM_THRESHOLD} (130%)")
    print(f"  - 放量：成交量 ≥ 20日均量 × {VOLUME_RATIO} (2倍)")
    print(f"  - 涨幅：> {MIN_CHANGE_PCT}%")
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
        if EXCLUDE_ST and name.startswith('ST'):
            continue

        # 获取数据
        df = get_recent_data(code)
        if df is None or len(df) < VOLUME_MA_PERIOD + 10:
            continue

        # 计算指标
        indicators = calculate_indicators(df)
        if indicators is None:
            continue

        # 应用筛选条件
        # 1. 底部判断：距年均线 <= 130%
        # 2. 放量判断：量比 >= 2
        # 3. 涨幅判断：> 3%

        if (indicators['距年均线%'] <= BOTTOM_THRESHOLD * 100 and
            indicators['量比'] >= VOLUME_RATIO and
            indicators['今日涨幅%'] > MIN_CHANGE_PCT):

            results.append({
                '股票代码': code,
                '股票名称': name,
                **indicators
            })

    # 按量比排序
    results.sort(key=lambda x: x['量比'], reverse=True)

    print(f"\n筛查完成！共发现 {len(results)} 只符合条件的股票")
    print("=" * 60)

    # 显示结果
    if results:
        df_result = pd.DataFrame(results)

        # 计算综合评分（底部深度 + 放量程度）
        df_result['底部深度分'] = (BOTTOM_THRESHOLD * 100 - df_result['距年均线%']).clip(lower=0) * 2
        df_result['放量分'] = (df_result['量比'] - VOLUME_RATIO) * 10
        df_result['综合评分'] = (df_result['底部深度分'] + df_result['放量分'] + df_result['今日涨幅%']).round(1)
        df_result = df_result.sort_values('综合评分', ascending=False)

        # 选择显示列
        display_cols = ['股票代码', '股票名称', '距年均线%', '量比', '今日涨幅%', '5日涨跌%', '综合评分']
        df_display = df_result[display_cols].head(30)

        print("\n【底部放量股票TOP30】\n")
        print(df_display.to_string(index=False))

        # 保存结果
        output_dir = Path(__file__).parent.parent / 'output'
        output_dir.mkdir(exist_ok=True)
        output_file = output_dir / f"volume_surge_{datetime.now().strftime('%Y%m%d')}.csv"
        df_result.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"\n结果已保存至: {output_file}")

    else:
        print("\n未发现符合条件的股票")
        print("\n可能原因：")
        print("  - 今日市场整体成交量较低")
        print("  - 符合条件股票数量较少")
        print("  - 建议调整筛选参数")

    print("=" * 60)
    return results

if __name__ == "__main__":
    try:
        results = screen_stocks()
    except Exception as e:
        print(f"\n执行出错: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
