#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
margin-predictor: 港股IPO孖展倍数预测器

功能：
  - 读取当前IPO列表和孖展数据
  - 根据当前孖展倍数和剩余天数预测截止日孖展
  - 计算预期孖展附加分（+20分）
  - 输出预测结果JSON

使用方式：
  python -X utf8 scripts/predict_margin.py
  python -X utf8 scripts/predict_margin.py --ipo-list path/to/ipo_list.json --margin-data path/to/margin_data.json
"""

import json
import argparse
import os
from datetime import datetime, date

# ─── 路径配置 ──────────────────────────────────────────────────────────────

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(SCRIPT_DIR)
HK_IPO_ROOT = os.path.normpath(os.path.join(SKILL_ROOT, "..", "hk-ipo"))
DATA_DIR = os.path.join(SKILL_ROOT, "data")

DEFAULT_IPO_LIST = os.path.join(HK_IPO_ROOT, "data", "ipo_list.json")
DEFAULT_MARGIN_DATA = os.path.join(HK_IPO_ROOT, "data", "margin_data.json")


# ─── 增长系数表 ────────────────────────────────────────────────────────────

# 基于历史统计的"截止前增长系数"
# key: (距截止天数, 当前倍数范围下限) -> value: 预测截止倍数系数
GROWTH_FACTORS = {
    (0, 0): 1.0,       # 已截止，直接用实际值
    (1, 100): 2.5,     # 截止前1天，>100倍
    (1, 50): 3.0,      # 截止前1天，>50倍
    (1, 20): 4.0,      # 截止前1天，>20倍
    (1, 5): 3.0,       # 截止前1天，>5倍
    (1, 0): 2.0,       # 截止前1天，≤5倍
    (2, 50): 6.0,      # 截止前2天，>50倍
    (2, 20): 8.0,      # 截止前2天，>20倍
    (2, 5): 6.0,       # 截止前2天，>5倍
    (2, 0): 3.0,       # 截止前2天，≤5倍
}


# ─── 附加分计算 ────────────────────────────────────────────────────────────

BONUS_SCORE_TABLE = [
    (1000, 20, "预测≥1000倍→+20分（预计爆款）"),
    (500, 16, "预测500-999倍→+16分（预计热门）"),
    (100, 12, "预测100-499倍→+12分（预计中等）"),
    (15, 6, "预测15-99倍→+6分（预计一般）"),
    (0, 0, "预测<15倍→0分（预计冷清）"),
]


def calculate_bonus_score(predicted_ratio: float) -> tuple:
    """
    根据预测截止孖展倍数计算附加分
    
    返回: (bonus_score, bonus_reason)
    """
    for threshold, score, reason in BONUS_SCORE_TABLE:
        if predicted_ratio >= threshold:
            return score, reason
    return 0, "预测<15倍→0分（预计冷清）"


# ─── 剩余天数计算 ─────────────────────────────────────────────────────────

def days_to_close(ipo_end: str) -> int:
    """计算距截止剩余天数"""
    today = date.today()
    try:
        end_date = datetime.strptime(ipo_end, "%Y-%m-%d").date()
        delta = (end_date - today).days
        return max(0, delta)
    except (ValueError, TypeError):
        return 0


# ─── 预测算法 ──────────────────────────────────────────────────────────────

def predict_by_factor(current: float, days_left: int) -> tuple:
    """基于规律系数的快速预测"""
    if days_left == 0:
        return current, "high", f"已截止（实际数据）"
    
    # 查表获取系数
    factor = None
    for (dl, threshold), f in GROWTH_FACTORS.items():
        if dl == days_left and current >= threshold:
            factor = f
            break
    
    if factor is None:
        # 3天以上，指数衰减
        factor = max(2.0 ** days_left * 0.5, 2.0)
    
    predicted = current * factor
    confidence = "high" if days_left == 0 else ("medium" if days_left <= 2 else "low")
    trend = f"当前{current:.0f}倍×系数{factor:.1f}=预测截止{predicted:.0f}倍（{days_left}天后）"
    
    return round(predicted, 0), confidence, trend


def predict_by_trend(current: float, days_left: int, history: list) -> tuple:
    """基于历史趋势曲线预测（指数拟合）"""
    if len(history) < 2:
        return predict_by_factor(current, days_left)
    
    if days_left <= 0:
        return current, "high", f"已截止（实际数据）"
    
    # 提取历史倍数
    ratios = []
    for h in history:
        if isinstance(h, tuple):
            ratios.append(h[1])
        elif isinstance(h, dict):
            ratios.append(h.get("ratio", 0))
    
    if len(ratios) < 2:
        return predict_by_factor(current, days_left)
    
    # 计算日增长率
    try:
        growth_rate = (ratios[-1] / ratios[0]) ** (1.0 / max(len(ratios) - 1, 1)) - 1
        growth_rate = max(growth_rate, 1.5)  # 最低每天1.5倍
    except (ZeroDivisionError, ValueError):
        growth_rate = 2.0
    
    # 逐日预测
    predicted = current
    for day in range(days_left):
        if day == days_left - 1:
            # 最后一天：末日冲刺
            predicted *= max(growth_rate * 1.5, 2.0)
        else:
            predicted *= max(growth_rate, 1.5)
    
    # 置信度
    if len(ratios) >= 3:
        confidence = "medium"
    else:
        confidence = "low"
    
    trend = f"当前{current:.0f}倍，日增速{growth_rate:.1f}x，预测{days_left}天后达{predicted:.0f}倍"
    return round(predicted, 0), confidence, trend


def predict_margin(current: float, ipo_end: str, history: list = None) -> dict:
    """
    预测截止日孖展倍数（主入口）
    
    参数:
        current: 当前孖展倍数
        ipo_end: 招股截止日期 (YYYY-MM-DD)
        history: 历史孖展数据列表
    
    返回: {
        "predicted_final": float,
        "confidence": str,
        "trend": str,
        "days_left": int,
        "bonus_score": int,
        "bonus_reason": str
    }
    """
    days_left = days_to_close(ipo_end)
    
    # 选择预测方法
    if history and len(history) >= 2:
        predicted, confidence, trend = predict_by_trend(current, days_left, history)
    else:
        predicted, confidence, trend = predict_by_factor(current, days_left)
    
    # 计算附加分
    bonus, bonus_reason = calculate_bonus_score(predicted)
    
    return {
        "predicted_final": predicted,
        "confidence": confidence,
        "trend": trend,
        "days_left": days_left,
        "bonus_score": bonus,
        "bonus_reason": bonus_reason,
    }


# ─── 主流程 ────────────────────────────────────────────────────────────────

def load_json(filepath: str) -> dict:
    """安全加载JSON文件"""
    if not os.path.exists(filepath):
        print(f"⚠️ 文件不存在: {filepath}")
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def run_prediction(ipo_list_path: str, margin_data_path: str) -> list:
    """执行预测主流程"""
    
    # 加载数据
    ipo_data = load_json(ipo_list_path)
    margin_data_raw = load_json(margin_data_path)
    
    if not ipo_data:
        print("❌ 无法加载IPO列表数据")
        return []
    
    # 获取margin_data中的data字段
    margin_data = margin_data_raw.get("data", margin_data_raw)
    
    ipo_list = ipo_data.get("ipo_list", [])
    results = []
    
    print(f"\n{'═' * 80}")
    print(f"{'股票名称':<12} {'代码':<12} {'当前孖展':>8} {'剩余天':>6} {'预测截止':>8} {'置信':>6} {'附加分':>6}")
    print(f"{'─' * 80}")
    
    for ipo in ipo_list:
        code = ipo.get("stock_code", "")
        name = ipo.get("company_name", "")
        current_ratio = ipo.get("margin_ratio", 0)
        listing_date = ipo.get("listing_date", "")
        
        # 获取截止日期（通常比上市日期早2-3天，从margin_data获取更准）
        md = margin_data.get(code, {})
        ipo_end = md.get("ipo_end", listing_date)
        
        # 如果没有明确的ipo_end，用listing_date往前推2天
        if not ipo_end and listing_date:
            try:
                ld = datetime.strptime(listing_date, "%Y-%m-%d")
                ipo_end = (ld - __import__("datetime").timedelta(days=2)).strftime("%Y-%m-%d")
            except ValueError:
                ipo_end = listing_date
        
        # 获取历史数据
        history = md.get("history", [])
        
        # 如果margin_data中有更好的current值，优先使用
        if md.get("current", 0) > 0:
            current_ratio = md["current"]
        
        # 执行预测
        pred = predict_margin(current_ratio, ipo_end, history)
        
        result = {
            "code": code,
            "name": name,
            "current_ratio": current_ratio,
            "days_left": pred["days_left"],
            "predicted_final": pred["predicted_final"],
            "confidence": pred["confidence"],
            "trend": pred["trend"],
            "bonus_score": pred["bonus_score"],
            "bonus_reason": pred["bonus_reason"],
        }
        results.append(result)
        
        # 打印
        print(
            f"{name:<12} {code:<12} {current_ratio:>8.0f}倍 "
            f"{pred['days_left']:>6}天 {pred['predicted_final']:>8.0f}倍 "
            f"{pred['confidence']:>6} +{pred['bonus_score']:>4}分"
        )
    
    print(f"{'═' * 80}")
    
    # 汇总
    total_bonus = sum(r["bonus_score"] for r in results)
    avg_predicted = sum(r["predicted_final"] for r in results) / max(len(results), 1)
    print(f"\n📊 汇总：共{len(results)}只，平均预测孖展{avg_predicted:.0f}倍，平均附加分{total_bonus/max(len(results),1):.1f}分")
    
    return results


def save_results(results: list, output_dir: str = None):
    """保存预测结果"""
    if output_dir is None:
        output_dir = DATA_DIR
    
    os.makedirs(output_dir, exist_ok=True)
    
    today_str = datetime.now().strftime("%Y%m%d")
    output_path = os.path.join(output_dir, f"prediction_{today_str}.json")
    
    output = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(results),
        "predictions": results,
    }
    
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    
    print(f"\n✅ 预测结果已保存: {output_path}")
    return output_path


def main():
    parser = argparse.ArgumentParser(description="港股IPO孖展倍数预测器")
    parser.add_argument("--ipo-list", default=DEFAULT_IPO_LIST, help="IPO列表JSON路径")
    parser.add_argument("--margin-data", default=DEFAULT_MARGIN_DATA, help="孖展数据JSON路径")
    parser.add_argument("--output", default=None, help="输出目录")
    parser.add_argument("--no-save", action="store_true", help="不保存结果文件")
    
    args = parser.parse_args()
    
    print("🔮 港股IPO孖展倍数预测器 v1.0")
    print(f"📅 当前时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"📂 IPO数据: {args.ipo_list}")
    print(f"📂 孖展数据: {args.margin_data}")
    
    results = run_prediction(args.ipo_list, args.margin_data)
    
    if results and not args.no_save:
        save_results(results, args.output)


if __name__ == "__main__":
    main()
