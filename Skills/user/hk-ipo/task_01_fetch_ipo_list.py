#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
任务01：抓取下周港股IPO新股列表
===================================
功能：从多个数据源抓取未来一周内正在招股或即将招股的港股新股信息
输出：data/ipo_list.json

使用方法：
    python task_01_fetch_ipo_list.py
    python task_01_fetch_ipo_list.py --week 2026-04-01  # 指定某一周
"""

import json
import os
import sys
import argparse
from datetime import datetime, timedelta
from pathlib import Path


# ─── 配置 ─────────────────────────────────────────────────────────────────────

DATA_DIR = Path(__file__).parent / "data"
OUTPUT_FILE = DATA_DIR / "ipo_list.json"

# 数据源优先级（按可靠性排序）
DATA_SOURCES = [
    "newtimespace",   # 新时空（最权威孖展数据）
    "futunn",         # 富途牛牛
    "aipo",           # AiPO
    "manual",         # 手动输入
]


# ─── 数据结构 ──────────────────────────────────────────────────────────────────

def empty_ipo_record() -> dict:
    """IPO记录模板"""
    return {
        "name": "",                      # 公司名称
        "code": "",                      # 股票代码（如 01021.HK）
        "price_low": 0.0,               # 发行价下限（港元）
        "price_high": 0.0,              # 发行价上限（港元）
        "price_final": 0.0,             # 最终发行价（招股结束后填写）
        "lot_size": 0,                   # 每手股数
        "lot_cost": 0.0,                # 每手入场费（含手续费，港元）
        "ipo_start": "",                # 招股开始日期（YYYY-MM-DD）
        "ipo_end": "",                  # 招股截止日期（YYYY-MM-DD）
        "listing_date": "",             # 上市日期（YYYY-MM-DD）
        "has_greenshoe": False,         # 是否有绿鞋机制
        "cornerstone_ratio": 0.0,       # 基石投资者占比（%）
        "cornerstone_investors": [],    # 基石投资者名单
        "industry": "",                 # 行业分类
        "is_profitable": True,          # 是否盈利
        "total_raise_hkd": 0.0,        # 总募资额（百万港元）
        "source": "manual",            # 数据来源
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


# ─── 手动录入（AI调用此文件时填充） ───────────────────────────────────────────

def get_manual_ipo_data(target_week: str = None) -> list:
    """
    手动录入的IPO数据
    当AI通过网络搜索获取最新信息后，填入此处
    
    参数：
        target_week: 目标周的任意一天（YYYY-MM-DD），默认当前周
    """
    # 当前已知的下周（2026年3月31日-4月4日）数据
    # ─── 在此处添加最新IPO数据 ────────────────────────────────────────────
    
    ipo_data = [
        # 示例：铜师傅（已截止招股，3月31日挂牌，可用于回测验证）
        {
            **empty_ipo_record(),
            "name": "铜师傅",
            "code": "00664.HK",
            "price_low": 60.00,
            "price_high": 68.00,
            "price_final": 68.00,     # 最终发行价
            "lot_size": 100,
            "lot_cost": 6868.0,
            "ipo_start": "2026-03-23",
            "ipo_end": "2026-03-26",
            "listing_date": "2026-03-31",
            "has_greenshoe": True,
            "cornerstone_ratio": 5.96,
            "cornerstone_investors": ["建投国际"],
            "industry": "文化消费/铜工艺品",
            "is_profitable": True,
            "total_raise_hkd": 503.0,
            "source": "manual",
        },
        # ── 下周新股（2026年3月30日-4月4日）────────────────────────────
        # 注意：3月30日为5只股票挂牌日（上周已截止招股）
        # 真正下周在招股的新股：傅里叶（已截止）+ 4月初待公布

        # 傅里叶半导体（03625.HK）- AI音频芯片第一股（3月31日上市）
        {
            **empty_ipo_record(),
            "name": "傅里叶",
            "code": "03625.HK",
            "price_low": 40.00,
            "price_high": 50.00,
            "price_final": None,          # 待确认最终定价
            "lot_size": 100,
            "lot_cost": 5050.43,         # 华盛证券数据
            "ipo_start": "2026-03-23",
            "ipo_end": "2026-03-27",      # 3月27日截止
            "listing_date": "2026-03-31",
            "has_greenshoe": False,      # 无绿鞋
            "cornerstone_ratio": 0.0,   # 无基石投资者（!!！高风险信号）
            "cornerstone_investors": [],
            "industry": "半导体/AI芯片",
            "is_profitable": True,       # 已盈利（Fabless模式）
            "total_raise_hkd": 600.0,   # 最多集资约6亿港元
            "source": "manual",
        },

        # 铜师傅（00664.HK）- 新中式家居（3月31日上市）
        {
            **empty_ipo_record(),
            "name": "铜师傅",
            "code": "00664.HK",
            "price_low": 60.00,
            "price_high": 68.00,
            "price_final": None,          # 待确认最终定价
            "lot_size": 100,
            "lot_cost": 6868.57,         # 华盛证券数据
            "ipo_start": "2026-03-24",
            "ipo_end": "2026-03-27",      # 3月27日截止
            "listing_date": "2026-03-31",
            "has_greenshoe": True,       # 有绿鞋
            "cornerstone_ratio": 25.0,   # 有基石（估算）
            "cornerstone_investors": [],
            "industry": "家居/新中式",
            "is_profitable": True,       # 已盈利
            "total_raise_hkd": 800.0,   # 集资约8亿港元
            "source": "manual",
        },
    ]
    
    return ipo_data


# ─── 数据验证 ──────────────────────────────────────────────────────────────────

def validate_ipo_record(record: dict) -> tuple[bool, list]:
    """
    验证IPO记录的完整性和合理性
    
    返回：(is_valid, errors)
    """
    errors = []
    
    if not record.get("name"):
        errors.append("缺少公司名称")
    if not record.get("code"):
        errors.append("缺少股票代码")
    if record.get("price_high", 0) <= 0:
        errors.append("发行价无效")
    if record.get("lot_size", 0) <= 0:
        errors.append("每手股数无效")
    if not record.get("listing_date"):
        errors.append("缺少上市日期")
    
    # 自动计算入场费（如未填写）
    if record.get("lot_cost", 0) == 0 and record.get("lot_size", 0) > 0 and record.get("price_high", 0) > 0:
        record["lot_cost"] = round(record["lot_size"] * record["price_high"] * 1.0027, 2)  # 含0.27%手续费
    
    return len(errors) == 0, errors


def get_week_range(target_date: str = None) -> tuple[str, str]:
    """获取目标日期所在周的周一和周日"""
    if target_date:
        dt = datetime.strptime(target_date, "%Y-%m-%d")
    else:
        dt = datetime.now()
    
    # 下周一
    days_to_monday = (7 - dt.weekday()) % 7 or 7
    next_monday = dt + timedelta(days=days_to_monday)
    next_sunday = next_monday + timedelta(days=6)
    
    return next_monday.strftime("%Y-%m-%d"), next_sunday.strftime("%Y-%m-%d")


def filter_by_week(ipo_list: list, week_start: str, week_end: str) -> list:
    """筛选目标周内的IPO（招股或上市）"""
    result = []
    for ipo in ipo_list:
        listing = ipo.get("listing_date", "")
        ipo_end = ipo.get("ipo_end", "")
        ipo_start = ipo.get("ipo_start", "")
        
        # 只要上市日期、招股截止、招股开始任意一个在目标周内，就纳入
        if any([
            week_start <= listing <= week_end,
            week_start <= ipo_end <= week_end,
            week_start <= ipo_start <= week_end,
        ]):
            result.append(ipo)
    
    return result


# ─── 主流程 ───────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="抓取港股IPO新股列表")
    parser.add_argument("--week", type=str, default=None, 
                        help="目标周（YYYY-MM-DD），默认下周")
    parser.add_argument("--all", action="store_true", 
                        help="获取所有数据（不过滤周次）")
    parser.add_argument("--output", type=str, default=None,
                        help="输出文件路径")
    args = parser.parse_args()
    
    # 确保数据目录存在
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    print("=" * 60)
    print("港股IPO新股列表抓取工具 - 任务01")
    print("=" * 60)
    
    # 获取目标周范围
    if not args.all:
        week_start, week_end = get_week_range(args.week)
        print(f"\n目标周范围：{week_start} ~ {week_end}")
    
    # 获取IPO数据（当前版本使用手动录入）
    print("\n📡 获取IPO数据...")
    all_ipos = get_manual_ipo_data(args.week)
    
    # 过滤目标周
    if not args.all:
        ipo_list = filter_by_week(all_ipos, week_start, week_end)
        print(f"   发现 {len(ipo_list)} 只目标周新股（共 {len(all_ipos)} 只）")
    else:
        ipo_list = all_ipos
        print(f"   共 {len(ipo_list)} 只新股")
    
    # 验证数据
    print("\n✅ 验证数据...")
    valid_list = []
    for ipo in ipo_list:
        is_valid, errors = validate_ipo_record(ipo)
        if is_valid:
            valid_list.append(ipo)
            print(f"   ✓ {ipo['name']} ({ipo['code']}) - 上市：{ipo['listing_date']}")
        else:
            print(f"   ✗ {ipo.get('name', '未知')} - 错误：{', '.join(errors)}")
    
    # 构建输出数据
    output_data = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "target_week": f"{week_start} ~ {week_end}" if not args.all else "ALL",
        "count": len(valid_list),
        "ipo_list": valid_list,
    }
    
    # 保存JSON
    output_file = Path(args.output) if args.output else OUTPUT_FILE
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 已保存 {len(valid_list)} 条记录到：{output_file}")
    print("\n下一步：运行 python task_02_fetch_margin_data.py")
    
    return valid_list


if __name__ == "__main__":
    main()
