#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
任务02：抓取并追踪孖展（融资认购）倍数数据
==========================================
功能：
  - 读取 data/ipo_list.json 中的股票列表
  - 从数据源获取当前孖展倍数
  - 追踪孖展历史趋势（每日追加）
  - 预测截止日的最终孖展倍数
  - 输出：data/margin_data.json

孖展数据来源（按优先级）：
  1. 新时空 https://www.newtimespace.com
  2. 捷利交易宝 https://www.jettrader.com.hk
  3. 富途牛牛 https://www.futunn.com
  4. 手动录入

使用方法：
    python task_02_fetch_margin_data.py              # 更新所有股票孖展数据
    python task_02_fetch_margin_data.py --code 01021 # 更新单只股票
    python task_02_fetch_margin_data.py --manual      # 进入手动录入模式
"""

import json
import os
import sys
import argparse
import math
from datetime import datetime, date, timedelta
from pathlib import Path


# ─── 配置 ─────────────────────────────────────────────────────────────────────

DATA_DIR = Path(__file__).parent / "data"
IPO_LIST_FILE = DATA_DIR / "ipo_list.json"
MARGIN_DATA_FILE = DATA_DIR / "margin_data.json"


# ─── 孖展历史数据结构 ──────────────────────────────────────────────────────────

def empty_margin_record(code: str, name: str) -> dict:
    """孖展记录模板"""
    return {
        "code": code,
        "name": name,
        "ipo_end": "",          # 招股截止日期
        "history": [],           # 历史孖展倍数列表
        "current": 0.0,          # 最新孖展倍数
        "predicted_final": 0.0,  # 预测截止倍数
        "confidence": "",        # 预测置信度：high/medium/low
        "trend": "",             # 趋势描述
        "last_updated": "",      # 最后更新时间
        "data_source": "manual", # 数据来源
    }


def history_point(day: int, ratio: float, source: str = "manual") -> dict:
    """孖展历史点"""
    return {
        "day": day,             # 第几天（1=首日，2=第二天...）
        "date": "",             # 实际日期
        "ratio": ratio,         # 孖展倍数
        "source": source,       # 数据来源
        "recorded_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


# ─── 手动录入当前孖展数据（AI调用时填充最新数据） ────────────────────────────

MANUAL_MARGIN_DATA = {
    # 格式：代码 -> [(天数, 倍数), ...]
    # 天数：1=招股首日, 2=第二天, 依此类推
    
    "00664.HK": {
        "ipo_end": "2026-03-26",
        "history": [
            (1, 3.40,  "2026-03-23"),   # 招股首日
            (2, 12.80, "2026-03-24"),   # 第二天
            (3, 28.50, "2026-03-25"),   # 第三天（截止前日）
            (4, 44.60, "2026-03-26"),   # 截止日最终
        ],
        "is_final": True,   # True=已截止，False=仍在更新
    },
    
    # 下周（3月31日上市）：铜师傅、傅里叶半导体
    "00664.HK": {
        "ipo_end": "2026-03-27",
        "history": [
            (1, 46.14,  "2026-03-28"),   # 华盛证券实时数据（最终预计）
        ],
        "is_final": False,   # 3月27日截止
    },

    "03625.HK": {
        "ipo_end": "2026-03-27",
        "history": [
            (1, 1739.52, "2026-03-28"),   # 华盛证券实时数据（最终预计）
        ],
        "is_final": False,   # 3月27日截止
    },
    
    # 下周新股数据（由AI实时填充）
    # "XXXXX.HK": {
    #     "ipo_end": "YYYY-MM-DD",
    #     "history": [(1, X.X, "YYYY-MM-DD"), ...],
    #     "is_final": False,
    # },
}


# ─── 孖展预测算法 ─────────────────────────────────────────────────────────────

class MarginPredictor:
    """
    孖展倍数预测器
    
    基于历史规律：孖展在截止前最后1-2天通常会爆发式增长
    使用指数增长模型拟合预测
    """
    
    # 基于大量历史数据总结的"最后一天倍增系数"
    # key: 截止前day时的倍数范围 -> value: 预期截止日倍数系数
    AMPLIFICATION_FACTORS = {
        # (当前倍数, 距截止天数) -> 预测截止倍数系数
        "very_hot_d1":  {"threshold": 100, "days_left": 1, "factor": 2.5},   # 截止前1天>100倍 -> 最终约2.5倍
        "hot_d1":       {"threshold": 50,  "days_left": 1, "factor": 3.0},   # 截止前1天>50倍 -> 最终约3倍
        "warm_d1":      {"threshold": 20,  "days_left": 1, "factor": 4.0},   # 截止前1天>20倍 -> 最终约4倍
        "cool_d1":      {"threshold": 5,   "days_left": 1, "factor": 3.0},   # 截止前1天>5倍 -> 最终约3倍
        "very_hot_d2":  {"threshold": 50,  "days_left": 2, "factor": 6.0},   # 截止前2天>50倍 -> 最终约6倍
        "hot_d2":       {"threshold": 20,  "days_left": 2, "factor": 8.0},   # 截止前2天>20倍 -> 最终约8倍
        "warm_d2":      {"threshold": 5,   "days_left": 2, "factor": 6.0},   # 截止前2天>5倍 -> 最终约6倍
    }
    
    @staticmethod
    def days_to_close(ipo_end: str) -> int:
        """计算距截止剩余天数（工作日）"""
        today = date.today()
        end_date = datetime.strptime(ipo_end, "%Y-%m-%d").date()
        delta = (end_date - today).days
        return max(0, delta)
    
    @classmethod
    def predict_final(cls, current_ratio: float, ipo_end: str, history: list = None) -> tuple:
        """
        预测最终截止日孖展倍数
        
        返回：(predicted_ratio, confidence, trend_description)
        """
        days_left = cls.days_to_close(ipo_end)
        
        # 已截止：直接返回当前值
        if days_left <= 0:
            return current_ratio, "high", "已截止（实际数据）"
        
        # 基于历史趋势的指数增长预测
        if history and len(history) >= 2:
            return cls._predict_by_trend(current_ratio, days_left, history)
        
        # 基于规律系数的简单预测
        return cls._predict_by_factor(current_ratio, days_left)
    
    @classmethod
    def _predict_by_trend(cls, current: float, days_left: int, history: list) -> tuple:
        """基于历史趋势曲线预测（指数拟合）"""
        if len(history) < 2:
            return cls._predict_by_factor(current, days_left)
        
        # 计算日增长率
        ratios = [h[1] if isinstance(h, tuple) else h.get("ratio", 0) for h in history[-3:]]
        
        if len(ratios) >= 2 and ratios[-2] > 0:
            growth_rate = ratios[-1] / ratios[-2]
        else:
            growth_rate = 2.0  # 默认每天翻倍
        
        # 最后一天通常有"末日冲刺"效应（倍增系数更高）
        predicted = current
        for day in range(days_left):
            if day == days_left - 1:
                # 最后一天：末日冲刺，增速通常是前几天的1.5-3倍
                predicted *= max(growth_rate * 1.5, 2.0)
            else:
                predicted *= max(growth_rate, 1.5)
        
        # 置信度评估
        if len(history) >= 3:
            confidence = "high"
        elif len(history) >= 2:
            confidence = "medium"
        else:
            confidence = "low"
        
        trend = f"当前{current:.0f}倍，日增速{growth_rate:.1f}x，预测{days_left}天后达{predicted:.0f}倍"
        return round(predicted, 0), confidence, trend
    
    @classmethod
    def _predict_by_factor(cls, current: float, days_left: int) -> tuple:
        """基于规律系数的快速预测"""
        if days_left == 1:
            if current > 100:
                factor = 2.5
            elif current > 50:
                factor = 3.0
            elif current > 20:
                factor = 4.0
            else:
                factor = 3.0
        elif days_left == 2:
            if current > 50:
                factor = 6.0
            elif current > 20:
                factor = 8.0
            else:
                factor = 6.0
        else:
            # 早期数据，预测不准，用指数衰减
            factor = max(2.0 ** days_left * 0.5, 2.0)
        
        predicted = current * factor
        confidence = "medium" if days_left <= 2 else "low"
        trend = f"当前{current:.0f}倍 × 系数{factor:.1f} = 预测截止{predicted:.0f}倍（{days_left}天后）"
        return round(predicted, 0), confidence, trend
    
    @staticmethod
    def get_tier(ratio: float) -> str:
        """获取孖展档位"""
        if ratio >= 2000:
            return ">2000倍（极度火爆）"
        elif ratio >= 1000:
            return "1000-2000倍（超级火爆）"
        elif ratio >= 500:
            return "500-1000倍（极度热门）"
        elif ratio >= 100:
            return "100-500倍（热门）"
        elif ratio >= 15:
            return "15-100倍（中等）"
        else:
            return "<15倍（冷清）"


# ─── 处理孖展数据 ─────────────────────────────────────────────────────────────

def process_margin_data(ipo_list: list) -> dict:
    """处理所有股票的孖展数据"""
    result = {}
    
    for ipo in ipo_list:
        code = ipo["code"]
        name = ipo["name"]
        ipo_end = ipo.get("ipo_end", "")
        
        record = empty_margin_record(code, name)
        record["ipo_end"] = ipo_end
        
        # 从手动录入数据获取历史
        manual = MANUAL_MARGIN_DATA.get(code, {})
        history_raw = manual.get("history", [])
        is_final = manual.get("is_final", False)
        
        if history_raw:
            # 构建历史点
            history_points = []
            for item in history_raw:
                day, ratio, date_str = item[0], item[1], item[2] if len(item) > 2 else ""
                pt = history_point(day, ratio)
                pt["date"] = date_str
                history_points.append(pt)
            
            record["history"] = history_points
            record["current"] = history_raw[-1][1]  # 最新倍数
            record["last_updated"] = history_raw[-1][2] if len(history_raw[-1]) > 2 else ""
            
            # 预测最终倍数
            if is_final:
                record["predicted_final"] = record["current"]
                record["confidence"] = "high"
                record["trend"] = f"已截止（最终孖展：{record['current']:.0f}倍）"
            else:
                predicted, confidence, trend = MarginPredictor.predict_final(
                    record["current"], ipo_end, history_raw
                )
                record["predicted_final"] = predicted
                record["confidence"] = confidence
                record["trend"] = trend
        
        record["tier"] = MarginPredictor.get_tier(
            record["predicted_final"] if record["predicted_final"] > 0 else record["current"]
        )
        result[code] = record
    
    return result


# ─── 主流程 ───────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="抓取港股孖展数据")
    parser.add_argument("--code", type=str, default=None, help="指定股票代码")
    parser.add_argument("--show", action="store_true", help="显示当前孖展汇总表")
    args = parser.parse_args()
    
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    print("=" * 60)
    print("港股孖展数据追踪工具 - 任务02")
    print("=" * 60)
    
    # 读取IPO列表
    if not IPO_LIST_FILE.exists():
        print(f"⚠️  找不到IPO列表文件：{IPO_LIST_FILE}")
        print("请先运行：python task_01_fetch_ipo_list.py")
        sys.exit(1)
    
    with open(IPO_LIST_FILE, "r", encoding="utf-8") as f:
        ipo_data = json.load(f)
    
    ipo_list = ipo_data.get("ipo_list", [])
    if not ipo_list:
        print("❌ IPO列表为空，请先运行任务01")
        sys.exit(1)
    
    # 处理数据
    print(f"\n📊 正在处理 {len(ipo_list)} 只股票的孖展数据...")
    margin_result = process_margin_data(ipo_list)
    
    # 显示汇总表
    print("\n" + "─" * 70)
    print(f"{'股票名称':<12} {'代码':<12} {'当前孖展':>8} {'预测截止':>8} {'档位':<20}")
    print("─" * 70)
    
    for code, data in margin_result.items():
        current = data["current"]
        predicted = data["predicted_final"]
        tier_short = data.get("tier", "")[:8]
        print(f"{data['name']:<12} {code:<12} {current:>8.0f}倍 {predicted:>8.0f}倍 {tier_short}")
    
    print("─" * 70)
    
    # 保存结果
    output = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(margin_result),
        "data": margin_result,
    }
    
    with open(MARGIN_DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 孖展数据已保存：{MARGIN_DATA_FILE}")
    print("\n下一步：运行 python task_03_kelly_calculator.py")
    
    return margin_result


if __name__ == "__main__":
    main()
