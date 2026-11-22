#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
任务03：凯利公式计算最优仓位
===========================
功能：
  - 读取孖展倍数数据
  - 基于历史统计（破发率、平均首日涨幅）计算凯利最优仓位
  - 考虑半凯利策略、单票上限保护、综合评分调整
  - 输出：data/kelly_result.json

凯利公式：f* = (p × b - q) / b
  p = 胜率（不破发概率）
  q = 败率 = 1 - p
  b = 盈亏比（平均盈利 / 平均亏损）

使用方法：
    python task_03_kelly_calculator.py
    python task_03_kelly_calculator.py --capital 100000  # 指定资金量（港元）
    python task_03_kelly_calculator.py --leverage 5      # 指定孖展倍数
"""

import json
import sys
import argparse
from datetime import datetime
from pathlib import Path


# ─── 配置 ─────────────────────────────────────────────────────────────────────

DATA_DIR = Path(__file__).parent / "data"
MARGIN_DATA_FILE = DATA_DIR / "margin_data.json"
IPO_LIST_FILE = DATA_DIR / "ipo_list.json"
KELLY_RESULT_FILE = DATA_DIR / "kelly_result.json"

# 默认资金参数
DEFAULT_CAPITAL = 100_000     # 本金（港元）
DEFAULT_LEVERAGE = 5          # 孖展倍数
MAX_POSITION_RATIO = 0.25     # 单票最大仓位上限（25%）
KELLY_FRACTION = 0.5          # 使用半凯利

# 单票上限（港元）
MAX_POSITION_HKD = DEFAULT_CAPITAL * MAX_POSITION_RATIO


# ─── 历史统计数据（2025-2026港股实证） ────────────────────────────────────────

HISTORICAL_STATS = {
    ">2000": {
        "tier_label": ">2000倍",
        "win_rate": 0.95,          # 胜率（不破发）
        "avg_gain": 1.20,          # 平均首日涨幅（120%）
        "avg_loss": 0.08,          # 破发平均跌幅（8%）
        "sample_size": 8,
        "recommended_leverage": 5, # 建议孖展倍数
        "examples": ["金叶国际+330%", "大行科工+168%"],
    },
    "1000-2000": {
        "tier_label": "1000-2000倍",
        "win_rate": 0.92,
        "avg_gain": 0.70,          # 70%
        "avg_loss": 0.10,
        "sample_size": 25,
        "recommended_leverage": 5,
        "examples": ["布鲁可+63%", "双登股份+48%"],
    },
    "500-1000": {
        "tier_label": "500-1000倍",
        "win_rate": 0.88,
        "avg_gain": 0.40,          # 40%
        "avg_loss": 0.12,
        "sample_size": 20,
        "recommended_leverage": 5,
        "examples": ["蜜雪冰城+43%", "银诺医药大涨"],
    },
    "100-500": {
        "tier_label": "100-500倍",
        "win_rate": 0.82,
        "avg_gain": 0.20,          # 20%
        "avg_loss": 0.12,
        "sample_size": 25,
        "recommended_leverage": 3,
        "examples": ["中等热度新股"],
    },
    "15-100": {
        "tier_label": "15-100倍",
        "win_rate": 0.70,
        "avg_gain": 0.10,          # 10%
        "avg_loss": 0.12,
        "sample_size": 20,
        "recommended_leverage": 1,
        "examples": ["铜师傅44.6倍", "中等热度"],
    },
    "<15": {
        "tier_label": "<15倍",
        "win_rate": 0.45,
        "avg_gain": 0.03,          # 3%
        "avg_loss": 0.15,
        "sample_size": 16,
        "recommended_leverage": 0,
        "examples": ["冷清新股，建议放弃"],
    },
}


# ─── 基石评级体系（v5.1新增）──────────────────────────────────────────────────

# 顶级基石机构（每家+10分）
TOP_TIER_INSTITUTIONS = [
    "淡马锡", "高瓴", "HHLR", "博裕", "软银", "愿景基金",
    "主权基金", "社保基金"
]

# 优质基石机构（每家+7-9分）
QUALITY_INSTITUTIONS = [
    # +9分
    "高盛", "摩根士丹利", "摩根大通", "大摩", "小摩",
    # +8分
    "CPE", "源峰", "景林", "红杉", "腾讯投资", "阿里", "阿里巴巴",
    # +7分
    "UBS", "瑞银", "泰康", "巴克莱", "野村", "汇丰"
]

# 普通基石机构（每家+1-6分）
COMMON_INSTITUTIONS = {
    "阳光保险": 6, "广发基金": 6, "工银理财": 6, "富国": 5,
    "正大": 5, "太平保险": 5, "太保": 5,
    "国资": 4, "地方国资": 4,
    "PE": 3, "vc": 3, "产业资本": 3,
    "家族办公室": 2,
    "其他": 1
}


def calculate_cornerstone_quality_score(ipo: dict) -> tuple:
    """
    计算基石综合评分（满分15分 = 机构质量10分 + 数量加分5分）
    
    v5.1更新：
    - 引入详细的基石机构评级体系
    - 根据基石名单计算加权平均质量分
    - 加上基石数量加分
    
    返回：(score, details)
    """
    cornerstone_ratio = ipo.get("cornerstone_ratio", 0)
    investors = ipo.get("cornerstone_investors", [])
    if isinstance(investors, str):
        investors = [investors]
    
    # 步骤1：计算基石占比分（15分制）
    if cornerstone_ratio >= 40:
        ratio_score = 15
    elif cornerstone_ratio >= 20:
        ratio_score = 10
    elif cornerstone_ratio > 0:
        ratio_score = 5
    else:
        ratio_score = 0
    
    # 步骤2：计算基石机构质量分（10分制）
    if not investors:
        quality_score = 0
        quality_detail = "无基石"
    else:
        # 识别每家基石的评级
        investor_scores = []
        for inv in investors:
            inv_str = str(inv).lower()
            score = 0
            
            # 顶级基石（+10分）
            for tier1 in TOP_TIER_INSTITUTIONS:
                if tier1.lower() in inv_str:
                    score = 10
                    break
            
            # 优质基石（+7-9分）
            if score == 0:
                for tier2 in QUALITY_INSTITUTIONS:
                    if tier2.lower() in inv_str:
                        if tier2 in ["高盛", "摩根士丹利", "摩根大通"]:
                            score = 9
                        elif tier2 in ["CPE", "源峰", "景林", "红杉", "腾讯", "阿里"]:
                            score = 8
                        elif tier2 in ["UBS", "瑞银", "泰康"]:
                            score = 7
                        break
            
            # 普通基石
            if score == 0:
                for key, val in COMMON_INSTITUTIONS.items():
                    if key.lower() in inv_str:
                        score = val
                        break
                if score == 0:
                    score = 1  # 默认1分
            
            investor_scores.append(score)
        
        # 计算平均质量分
        avg_quality = sum(investor_scores) / len(investor_scores)
        
        if avg_quality >= 8:
            quality_score = 10
            quality_detail = f"顶级基石({len(investors)}家)"
        elif avg_quality >= 6:
            quality_score = 7
            quality_detail = f"优质基石({len(investors)}家)"
        elif avg_quality >= 4:
            quality_score = 4
            quality_detail = f"一般基石({len(investors)}家)"
        else:
            quality_score = 1
            quality_detail = f"普通基石({len(investors)}家)"
    
    # 步骤3：计算基石数量加分（0-5分）
    num_investors = len(investors) if investors else 0
    if num_investors >= 20:
        count_bonus = 5
    elif num_investors >= 10:
        count_bonus = 3
    elif num_investors >= 5:
        count_bonus = 1
    else:
        count_bonus = 0
    
    # 总分
    total_score = ratio_score + quality_score + count_bonus
    
    details = {
        "ratio_score": ratio_score,
        "quality_score": quality_score,
        "quality_detail": quality_detail,
        "count_bonus": count_bonus,
        "num_investors": num_investors
    }
    
    return total_score, details


# ─── 基本面评分体系（v5.1新增）──────────────────────────────────────────────

def calculate_fundamental_score(ipo: dict) -> tuple:
    """
    计算基本面综合评分（满分25分）
    
    v5.1更新：
    - 引入财务数据评分（营收、净利润、毛利率、估值）
    - 行业赛道评分
    
    返回：(score, details)
    """
    details = {}
    
    # 1. 营收规模（0-10分）
    revenue = ipo.get("revenue", 0)  # 亿元
    if revenue >= 100:
        revenue_score = 10
    elif revenue >= 50:
        revenue_score = 9
    elif revenue >= 10:
        revenue_score = 8
    elif revenue >= 5:
        revenue_score = 5
    elif revenue >= 1:
        revenue_score = 3
    else:
        revenue_score = 2
    details["营收规模"] = revenue_score
    
    # 2. 净利润状况（0-5分）
    profit = ipo.get("profit", 0)  # 亿元
    profit_growth = ipo.get("profit_growth", 0)  # 增长率%
    if profit > 0 and profit_growth > 30:
        profit_score = 5
    elif profit > 0 and profit_growth > 10:
        profit_score = 4
    elif profit > 0:
        profit_score = 3
    elif profit < 0 and abs(profit_growth) > 10:  # 亏损但收窄
        profit_score = 2
    else:
        profit_score = 0
    details["净利润"] = profit_score
    
    # 3. 毛利率（0-5分）
    gross_margin = ipo.get("gross_margin", 0)  # %
    if gross_margin >= 80:
        margin_score = 5
    elif gross_margin >= 60:
        margin_score = 4
    elif gross_margin >= 30:
        margin_score = 3
    elif gross_margin >= 10:
        margin_score = 2
    else:
        margin_score = 1
    details["毛利率"] = margin_score
    
    # 4. 估值合理性（0-5分）- 需要结合同业数据
    pe_ratio = ipo.get("pe_ratio", 0)
    peer_pe = ipo.get("peer_pe_ratio", 30)  # 同业平均PE
    if pe_ratio > 0:
        pe_ratio_pct = (pe_ratio - peer_pe) / peer_pe
        if pe_ratio_pct < -0.5:
            valuation_score = 5
        elif pe_ratio_pct < 0:
            valuation_score = 4
        elif pe_ratio_pct < 0.5:
            valuation_score = 3
        elif pe_ratio_pct < 1.0:
            valuation_score = 1
        else:
            valuation_score = 0
    else:
        valuation_score = 3  # 无法评估时给中间分
    details["估值"] = valuation_score
    
    # 5. 行业赛道评分（0-5分）
    industry = ipo.get("industry", "").lower()
    if any(kw in industry for kw in ["ai", "人工智能", "机器人", "具身智能"]):
        industry_score = 5
    elif any(kw in industry for kw in ["新能源", "储能", "光伏", "电动汽车"]):
        industry_score = 4
    elif any(kw in industry for kw in ["半导体", "芯片", "传感器", "cis"]):
        industry_score = 4
    elif any(kw in industry for kw in ["消费", "食品", "品牌"]):
        industry_score = 4
    elif any(kw in industry for kw in ["医疗", "生物", "医药"]):
        industry_score = 3
    elif any(kw in industry for kw in ["saas", "云", "软件"]):
        industry_score = 3
    else:
        industry_score = 1
    details["赛道"] = industry_score
    
    # 计算总分
    financial_score = revenue_score + profit_score + margin_score + valuation_score
    total_score = financial_score + industry_score
    
    details["财务小计"] = financial_score
    details["总分"] = total_score
    
    return total_score, details


# ─── 综合评分体系 ──────────────────────────────────────────────────────────────

def calculate_margin_bonus(predicted_ratio: float) -> int:
    """
    根据预测截止孖展倍数计算附加分（0-20分）
    
    | 预测截止孖展 | 附加分 |
    |------------|-------|
    | ≥1000倍    | +20分 |
    | 500-999倍  | +16分 |
    | 100-499倍  | +12分 |
    | 15-99倍    | +6分  |
    | <15倍      | 0分  |
    """
    if predicted_ratio >= 1000:
        return 20
    elif predicted_ratio >= 500:
        return 16
    elif predicted_ratio >= 100:
        return 12
    elif predicted_ratio >= 15:
        return 6
    return 0


def calculate_score(ipo: dict, margin_data: dict) -> tuple:
    """
    计算综合评分（满分120分 = 基础100分 + 预期孖展附加分20分）
    
    v5.1更新维度：
      孖展热度(40分) + 基石质量(25分) + 发行条款(20分) + 基本面(15分) + 预期孖展附加分(20分)
    
    返回：(score, breakdown)
    """
    code = ipo.get("code", ipo.get("stock_code", ""))
    md = margin_data.get(code, {})
    predicted_ratio = md.get("predicted_final", md.get("current", 0))
    
    breakdown = {}
    
    # 1. 孖展热度（40分）
    if predicted_ratio >= 500:
        margin_score = 40
    elif predicted_ratio >= 100:
        margin_score = 32
    elif predicted_ratio >= 15:
        margin_score = 24
    else:
        margin_score = 8
    breakdown["孖展热度"] = margin_score
    
    # 2. 基石质量（25分，v5.1更新）
    cornerstone_score, cs_details = calculate_cornerstone_quality_score(ipo)
    breakdown["基石占比"] = cs_details["ratio_score"]
    breakdown["机构质量"] = cs_details["quality_score"]
    breakdown["基石数量"] = cs_details["count_bonus"]
    breakdown["基石详情"] = cs_details["quality_detail"]
    
    # 3. 发行条款（20分 = 绿鞋10分 + 入场费10分）
    greenshoe_score = 10 if ipo.get("has_greenshoe", False) else 0
    lot_cost = ipo.get("lot_cost", 0)
    if lot_cost < 3000:
        entry_score = 10
    elif lot_cost < 6000:
        entry_score = 7
    else:
        entry_score = 3
    breakdown["绿鞋机制"] = greenshoe_score
    breakdown["入场费"] = entry_score
    
    # 4. 基本面（15分，v5.1更新）
    fundamental_score, fm_details = calculate_fundamental_score(ipo)
    breakdown["财务小计"] = fm_details.get("财务小计", 0)
    breakdown["行业赛道"] = fm_details.get("赛道", 0)
    breakdown["基本面详情"] = fm_details
    
    # 5. 预期孖展附加分（0-20分）
    bonus_score = calculate_margin_bonus(predicted_ratio)
    breakdown["预期孖展附加分"] = bonus_score
    
    total = sum([
        breakdown["孖展热度"],
        breakdown["基石占比"],
        breakdown["机构质量"],
        breakdown["基石数量"],
        breakdown["绿鞋机制"],
        breakdown["入场费"],
        breakdown["财务小计"],
        breakdown["行业赛道"],
        breakdown["预期孖展附加分"]
    ])
    return total, breakdown


# ─── 凯利公式计算器 ───────────────────────────────────────────────────────────

class KellyCalculator:
    """凯利公式最优仓位计算器"""
    
    @staticmethod
    def get_tier_key(ratio: float) -> str:
        """根据孖展倍数获取档位key"""
        if ratio >= 2000:
            return ">2000"
        elif ratio >= 1000:
            return "1000-2000"
        elif ratio >= 500:
            return "500-1000"
        elif ratio >= 100:
            return "100-500"
        elif ratio >= 15:
            return "15-100"
        else:
            return "<15"
    
    @staticmethod
    def kelly_fraction(p: float, b: float) -> float:
        """
        计算全凯利仓位
        
        f* = (p * b - q) / b = (p * b - (1-p)) / b
        """
        q = 1 - p
        f = (p * b - q) / b
        return max(0.0, f)  # 负值时返回0（不参与）
    
    @classmethod
    def calculate(
        cls, 
        predicted_ratio: float, 
        score: int,
        capital: float = DEFAULT_CAPITAL,
        leverage: float = DEFAULT_LEVERAGE,
        kelly_fraction: float = KELLY_FRACTION,
        max_position: float = MAX_POSITION_RATIO,
    ) -> dict:
        """
        计算建议仓位和申购手数
        
        参数：
          predicted_ratio: 预测截止孖展倍数
          score: 综合评分（0-100）
          capital: 本金（港元）
          leverage: 孖展倍数
          kelly_fraction: 凯利系数（0.5=半凯利）
          max_position: 单票仓位上限（0.25=25%）
        """
        tier_key = cls.get_tier_key(predicted_ratio)
        stats = HISTORICAL_STATS[tier_key]
        
        p = stats["win_rate"]
        avg_gain = stats["avg_gain"]
        avg_loss = stats["avg_loss"]
        b = avg_gain / avg_loss  # 盈亏比
        
        # 全凯利
        full_kelly = cls.kelly_fraction(p, b)
        
        # 半凯利
        half_kelly = full_kelly * kelly_fraction
        
        # 考虑综合评分调整（满分120 = 基础100 + 附加分20）
        score_multiplier = 1.0
        if score >= 100:
            score_multiplier = 1.0
        elif score >= 85:
            score_multiplier = 0.9
        elif score >= 65:
            score_multiplier = 0.7
        elif score >= 50:
            score_multiplier = 0.5
        else:
            score_multiplier = 0.0  # 评分过低，直接放弃
        
        adjusted_kelly = half_kelly * score_multiplier
        
        # 应用单票上限保护
        final_position_ratio = min(adjusted_kelly, max_position)
        
        # 计算实际建议资金
        recommended_capital = capital * final_position_ratio
        total_funds = recommended_capital * (1 + leverage)  # 含孖展
        
        # 等级评定（满分120）
        if score >= 100:
            rating = "A+"
            stars = "⭐⭐⭐⭐⭐"
        elif score >= 85:
            rating = "A"
            stars = "⭐⭐⭐⭐"
        elif score >= 65:
            rating = "B"
            stars = "⭐⭐⭐"
        elif score >= 50:
            rating = "C"
            stars = "⭐⭐"
        else:
            rating = "D"
            stars = "⭐"
        
        # 孖展建议
        recommended_leverage = stats["recommended_leverage"]
        
        return {
            "tier_key": tier_key,
            "tier_label": stats["tier_label"],
            "win_rate": p,
            "avg_gain": avg_gain,
            "avg_loss": avg_loss,
            "odds_ratio": round(b, 2),
            "full_kelly": round(full_kelly, 4),
            "half_kelly": round(half_kelly, 4),
            "score_multiplier": score_multiplier,
            "adjusted_kelly": round(adjusted_kelly, 4),
            "final_position_ratio": round(final_position_ratio, 4),
            "recommended_capital_hkd": round(recommended_capital, 0),
            "recommended_leverage": recommended_leverage,
            "total_funds_hkd": round(total_funds, 0),
            "rating": rating,
            "stars": stars,
            "should_participate": score_multiplier > 0 and final_position_ratio > 0,
        }


# ─── 申购手数计算 ──────────────────────────────────────────────────────────────

def calculate_lots(
    ipo: dict, 
    kelly_result: dict,
    capital: float,
    leverage: float,
) -> dict:
    """
    计算建议申购手数和预期收益
    
    回拨机制：
      认购<15倍 → 维持10%
      认购15-50倍 → 回拨至30%
      认购50-100倍 → 回拨至40%
      认购>100倍 → 回拨至50%（最高回拨）
    """
    lot_cost = ipo.get("lot_cost", 0)
    if lot_cost <= 0:
        return {"error": "入场费数据缺失"}
    
    total_funds = kelly_result["total_funds_hkd"]
    recommended_lots = int(total_funds / lot_cost * 0.95)  # 留5%余量
    
    # 回拨后公开发售比例估算
    predicted_ratio = kelly_result.get("predicted_ratio", 0)
    if predicted_ratio >= 100:
        public_allocation_pct = 0.50    # 最高回拨至50%
        callback_trigger = "100倍回拨(50%)"
    elif predicted_ratio >= 50:
        public_allocation_pct = 0.40
        callback_trigger = "50倍回拨(40%)"
    elif predicted_ratio >= 15:
        public_allocation_pct = 0.30
        callback_trigger = "15倍回拨(30%)"
    else:
        public_allocation_pct = 0.10
        callback_trigger = "维持原10%"
    
    # 预期收益（中1手场景）
    price_high = ipo.get("price_high", ipo.get("price_final", 0))
    lot_size = ipo.get("lot_size", 0)
    lot_value = price_high * lot_size  # 每手市值
    
    avg_gain = kelly_result["avg_gain"]
    avg_loss = kelly_result["avg_loss"]
    win_rate = kelly_result["win_rate"]
    
    gain_per_lot = lot_value * avg_gain     # 首日盈利（每手）
    loss_per_lot = lot_value * avg_loss     # 首日亏损（每手）
    
    # 期望收益（每手）
    expected_per_lot = win_rate * gain_per_lot - (1 - win_rate) * loss_per_lot
    
    # 费用
    margin_fee = 100  # 孖展手续费约100港元
    stamp_duty = lot_value * 0.001  # 印花税0.1%
    subscription_fee = lot_value * 0.010085  # 中签费1.0085%
    
    return {
        "recommended_lots": max(0, recommended_lots),
        "total_cost_hkd": round(capital * kelly_result["final_position_ratio"], 0),
        "total_funds_with_leverage": round(total_funds, 0),
        "callback_trigger": callback_trigger,
        "expected_gain_per_lot": round(gain_per_lot, 0),
        "expected_loss_per_lot": round(loss_per_lot, 0),
        "expected_return_per_lot": round(expected_per_lot, 0),
        "cost_per_lot_win": round(subscription_fee + stamp_duty, 0),
        "margin_fee": margin_fee,
        "net_expected_per_lot": round(expected_per_lot - subscription_fee - stamp_duty - margin_fee/recommended_lots if recommended_lots > 0 else expected_per_lot, 0),
    }


# ─── 主流程 ───────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="凯利公式仓位计算")
    parser.add_argument("--capital", type=float, default=DEFAULT_CAPITAL,
                        help=f"本金港元（默认{DEFAULT_CAPITAL:,}）")
    parser.add_argument("--leverage", type=float, default=DEFAULT_LEVERAGE,
                        help=f"孖展倍数（默认{DEFAULT_LEVERAGE}倍）")
    parser.add_argument("--kelly", type=float, default=KELLY_FRACTION,
                        help=f"凯利系数（默认{KELLY_FRACTION}，0.5=半凯利）")
    args = parser.parse_args()
    
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    print("=" * 60)
    print("凯利公式最优仓位计算 - 任务03")
    print("=" * 60)
    print(f"\n资金设置：本金 {args.capital:,.0f} 港元 + {args.leverage}倍孖展")
    
    # 读取数据
    for f_path in [IPO_LIST_FILE, MARGIN_DATA_FILE]:
        if not f_path.exists():
            print(f"❌ 缺少文件：{f_path}")
            print("请先依次运行任务01和任务02")
            sys.exit(1)
    
    with open(IPO_LIST_FILE, "r", encoding="utf-8") as f:
        ipo_data = json.load(f)
    with open(MARGIN_DATA_FILE, "r", encoding="utf-8") as f:
        margin_data_raw = json.load(f)
    
    ipo_list = ipo_data["ipo_list"]
    margin_data = margin_data_raw["data"]
    
    # 计算每只股票的凯利仓位
    results = []
    
    print("\n" + "─" * 80)
    print(f"{'股票':<10} {'评级':>4} {'预测倍数':>8} {'综合分':>6} {'仓位%':>6} {'申购资金':>10} {'建议手数':>8}")
    print("─" * 80)
    
    for ipo in ipo_list:
        # 兼容两种字段名：code vs stock_code, name vs company_name
        code = ipo.get("code", ipo.get("stock_code", ""))
        name = ipo.get("name", ipo.get("company_name", ""))
        
        md = margin_data.get(code, {})
        predicted_ratio = md.get("predicted_final", md.get("current", 0))
        
        # 综合评分
        score, breakdown = calculate_score(ipo, margin_data)
        
        # 凯利计算
        kelly = KellyCalculator.calculate(
            predicted_ratio=predicted_ratio,
            score=score,
            capital=args.capital,
            leverage=args.leverage,
            kelly_fraction=args.kelly,
        )
        kelly["predicted_ratio"] = predicted_ratio
        
        # 申购手数
        lots = calculate_lots(ipo, kelly, args.capital, args.leverage)
        
        # 汇总
        result = {
            "code": code,
            "name": name,
            "predicted_ratio": predicted_ratio,
            "score": score,
            "score_breakdown": breakdown,
            "kelly": kelly,
            "lots": lots,
            "listing_date": ipo.get("listing_date", ""),
            "lot_cost": ipo.get("lot_cost", 0),
        }
        results.append(result)
        
        # 打印行
        action = "✅ 参与" if kelly["should_participate"] else "❌ 放弃"
        print(
            f"{name:<10} {kelly['rating']:>4} {predicted_ratio:>8.0f}倍 "
            f"{score:>6}分 {kelly['final_position_ratio']*100:>5.1f}% "
            f"{kelly['recommended_capital_hkd']:>8,.0f} {lots.get('recommended_lots',0):>6}手  {action}"
        )
    
    print("─" * 80)
    
    # 保存结果
    output = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "capital": args.capital,
        "leverage": args.leverage,
        "kelly_fraction": args.kelly,
        "max_position": MAX_POSITION_RATIO,
        "count": len(results),
        "results": results,
    }
    
    with open(KELLY_RESULT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 凯利计算结果已保存：{KELLY_RESULT_FILE}")
    print("\n下一步：运行 python task_04_generate_report.py")
    
    return results


if __name__ == "__main__":
    main()
