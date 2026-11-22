#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
涨停板客观评分系统 v4

修复问题：
1. 区分科创板/次新股（单独处理，不参与排名）
2. 增加开盘买入可行性评分

评分标准（100分制）：
1. 封单强度 (40分) - 封单金额/流通市值的比例
2. 换手健康度 (30分) - 换手率在合理区间
3. 市值弹性 (20分) - 流通市值在最佳区间
4. 涨幅 (10分) - 20cm vs 10cm

重要修正：
- 科创板/次新股不参与评分排名（波动太大，风险高）
- 开盘买入可行性：基于昨日收盘vs今日开盘的溢价判断
"""

from typing import List, Dict, Tuple


def score_sealed_amount(stock: Dict) -> Tuple[int, str]:
    """
    封单强度评分 (40分)
    """
    ratio = stock.get('sealed_ratio', 0)

    if ratio >= 0.15:
        return 40, "极强"
    elif ratio >= 0.10:
        return 35, "很强"
    elif ratio >= 0.05:
        return 30, "强"
    elif ratio >= 0.03:
        return 25, "较强"
    elif ratio >= 0.01:
        return 15, "一般"
    else:
        return 5, "较弱"


def score_turnover(stock: Dict) -> Tuple[int, str]:
    """
    换手健康度评分 (30分)
    
    修正：对于科创板/次新股，换手率普遍较高，需要放宽标准
    """
    turnover = stock.get('turnover', 0)
    is_chip = stock.get('is_chip', False)
    
    if is_chip:
        # 科创板/次新股：放宽换手率标准
        if 5 <= turnover <= 15:
            return 30, "最佳"
        elif 3 <= turnover < 5 or 15 < turnover <= 25:
            return 25, "良好"
        elif 1 <= turnover < 3 or 25 < turnover <= 35:
            return 15, "一般"
        else:
            return 5, "异常"
    else:
        # 主板/中小板：严格标准
        if 3 <= turnover <= 5:
            return 30, "最佳"
        elif 5 < turnover <= 8:
            return 28, "良好"
        elif (2 <= turnover < 3) or (8 < turnover <= 12):
            return 20, "一般"
        elif (1 <= turnover < 2) or (12 < turnover <= 20):
            return 10, "偏高/偏低"
        else:
            return 5, "异常"


def score_market_cap(stock: Dict) -> Tuple[int, str]:
    """
    市值弹性评分 (20分)
    """
    cap_yi = stock.get('float_cap_yi', 0)
    is_chip = stock.get('is_chip', False)
    
    if cap_yi <= 0:
        return 10, "数据缺失"
    
    if is_chip:
        # 科创板：市值通常较小，放宽标准
        if 5 <= cap_yi <= 50:
            return 20, "弹性最佳"
        elif (3 <= cap_yi < 5) or (50 < cap_yi <= 100):
            return 16, "良好"
        elif (1 <= cap_yi < 3) or (100 < cap_yi <= 200):
            return 12, "一般"
        else:
            return 8, "偏小/偏大"
    else:
        # 主板：标准市值区间
        if 15 <= cap_yi <= 30:
            return 20, "弹性最佳"
        elif (10 <= cap_yi < 15) or (30 < cap_yi <= 50):
            return 16, "良好"
        elif (5 <= cap_yi < 10) or (50 < cap_yi <= 100):
            return 12, "一般"
        elif (3 <= cap_yi < 5) or (100 < cap_yi <= 200):
            return 8, "偏小/偏大"
        else:
            return 4, "风险较高"


def score_change_pct(stock: Dict) -> Tuple[int, str]:
    """
    涨幅评分 (10分)
    """
    change_pct = abs(stock.get('change_pct', 0))
    is_chip = stock.get('is_chip', False)
    
    if is_chip:
        # 科创板/创业板：20cm涨幅太大空间太小，涨幅一律算0分
        return 0, "20cm(空间不足)"
    else:
        # 主板：10cm
        if change_pct >= 9.9:
            return 10, "10cm涨停"
        else:
            return 7, f"{change_pct:.1f}cm"


def score_open_buy(stock: Dict) -> Tuple[int, str]:
    """
    开盘买入可行性评分 (10分)
    
    基于昨日收盘vs今日开盘的溢价判断：
    - 平开/低开: 10分（最佳买入时机）
    - 高开<3%: 8分（较好）
    - 高开3-5%: 6分（可以买入）
    - 高开5-10%: 4分（谨慎）
    - 高开>10%: 2分（不建议）
    """
    open_gap = stock.get('open_gap', 0)
    
    if open_gap <= 0:
        return 10, "平开/低开"
    elif open_gap < 3:
        return 8, "小幅高开"
    elif open_gap < 5:
        return 6, "高开可买"
    elif open_gap < 10:
        return 4, "谨慎买入"
    else:
        return 2, "不建议"


def calculate_objective_score(stock: Dict) -> Dict:
    """计算股票客观评分"""
    is_chip = stock.get('is_chip', False)
    
    # 各维度评分
    sealed_score, sealed_desc = score_sealed_amount(stock)
    turnover_score, turnover_desc = score_turnover(stock)
    cap_score, cap_desc = score_market_cap(stock)
    change_score, change_desc = score_change_pct(stock)
    open_score, open_desc = score_open_buy(stock)
    
    # 总分
    if is_chip:
        # 科创板：总分较低（80分制），因为风险较高
        total_score = sealed_score + turnover_score + cap_score + change_score
    else:
        # 主板：100分制
        total_score = sealed_score + turnover_score + cap_score + change_score
    
    # 等级划分
    if is_chip:
        # 科创板等级
        if total_score >= 70:
            grade = "A"
            grade_desc = "强"
        elif total_score >= 55:
            grade = "B"
            grade_desc = "中等"
        else:
            grade = "C"
            grade_desc = "观望"
    else:
        # 主板等级
        if total_score >= 85:
            grade = "S"
            grade_desc = "极强"
        elif total_score >= 70:
            grade = "A"
            grade_desc = "强"
        elif total_score >= 55:
            grade = "B"
            grade_desc = "中等"
        elif total_score >= 40:
            grade = "C"
            grade_desc = "较弱"
        else:
            grade = "D"
            grade_desc = "观望"
    
    # 仓位建议
    position = calculate_position(stock, sealed_score, turnover_score, open_score)
    
    return {
        'code': stock.get('code', ''),
        'name': stock.get('name', ''),
        
        # 原始数据
        'change_pct': stock.get('change_pct', 0),
        'turnover': stock.get('turnover', 0),
        'sealed_amount': stock.get('sealed_amount', 0),
        'sealed_ratio': stock.get('sealed_ratio', 0),
        'float_cap_yi': stock.get('float_cap_yi', 0),
        'is_chip': is_chip,
        'open_gap': stock.get('open_gap', 0),
        'can_buy': stock.get('can_buy', True),
        
        # 评分详情
        '封单强度': sealed_score,
        '封单评价': sealed_desc,
        '换手健康度': turnover_score,
        '换手评价': turnover_desc,
        '市值弹性': cap_score,
        '市值评价': cap_desc,
        '涨幅': change_score,
        '涨幅评价': change_desc,
        '开盘买入': open_score,
        '开盘评价': open_desc,
        
        # 总分
        '总分': total_score,
        '等级': grade,
        '等级描述': grade_desc,
        
        # 仓位建议
        '仓位建议': position['仓位'],
        '仓位比例': position['比例'],
        '风险等级': position['风险'],
    }


def calculate_position(stock: Dict, sealed_score: int, turnover_score: int, open_score: int) -> Dict:
    """基于客观数据计算仓位建议"""
    sealed_ratio = stock.get('sealed_ratio', 0)
    turnover = stock.get('turnover', 0)
    float_cap_yi = stock.get('float_cap_yi', 0)
    is_chip = stock.get('is_chip', False)
    can_buy = stock.get('can_buy', True)
    
    # 风险等级
    if not can_buy:
        risk = "高风险"
        return {'仓位': "不建议", '比例': 0, '风险': risk}
    
    if is_chip:
        # 科创板风险高，仓位降低
        if turnover > 35:
            risk = "高风险"
            return {'仓位': "不建议", '比例': 0, '风险': risk}
        elif turnover > 25:
            risk = "较高风险"
        else:
            risk = "中等风险"
    else:
        # 主板
        if turnover > 25 or turnover < 1:
            risk = "高风险"
            return {'仓位': "不建议", '比例': 0, '风险': risk}
        elif turnover > 15:
            risk = "较高风险"
        elif turnover > 8:
            risk = "中等风险"
        else:
            risk = "正常"
    
    # 仓位计算（考虑开盘买入可行性）
    if not is_chip:
        # 主板
        if sealed_score >= 40 and turnover_score >= 28 and float_cap_yi > 3 and open_score >= 6:
            return {'仓位': "重仓", '比例': 0.4, '风险': risk}
        elif sealed_score >= 30 and turnover_score >= 25 and float_cap_yi > 3 and open_score >= 4:
            return {'仓位': "半仓", '比例': 0.25, '风险': risk}
        elif sealed_score >= 20 and turnover_score >= 15 and float_cap_yi > 2 and open_score >= 4:
            return {'仓位': "轻仓", '比例': 0.15, '风险': risk}
        elif sealed_score >= 10 and turnover_score >= 10:
            return {'仓位': "极轻仓", '比例': 0.05, '风险': risk}
        else:
            return {'仓位': "观望", '比例': 0, '风险': risk}
    else:
        # 科创板：仓位降低
        if sealed_score >= 35 and turnover_score >= 25 and float_cap_yi > 3 and open_score >= 6:
            return {'仓位': "轻仓", '比例': 0.15, '风险': risk}
        elif sealed_score >= 25 and turnover_score >= 20 and float_cap_yi > 2:
            return {'仓位': "极轻仓", '比例': 0.05, '风险': risk}
        else:
            return {'仓位': "观望", '比例': 0, '风险': risk}


def rank_stocks(stocks: List[Dict]) -> List[Dict]:
    """对涨停股票进行客观评分和排名"""
    # 分离主板和科创板
    chip_stocks = [s for s in stocks if s.get('is_chip')]
    normal_stocks = [s for s in stocks if not s.get('is_chip')]
    
    # 主板评分排名
    scored_normal = []
    for stock in normal_stocks:
        score = calculate_objective_score(stock)
        scored_normal.append(score)
    
    scored_normal.sort(key=lambda x: x['总分'], reverse=True)
    
    # 添加排名
    for i, s in enumerate(scored_normal, 1):
        s['排名'] = i
    
    # 科创板单独列出（不排名）
    scored_chip = []
    for stock in chip_stocks:
        score = calculate_objective_score(stock)
        score['排名'] = '-'
        scored_chip.append(score)
    
    scored_chip.sort(key=lambda x: x['总分'], reverse=True)
    
    return {
        'normal': scored_normal,
        'chip': scored_chip,
    }


def analyze_limit_up(stocks: List[Dict]) -> Dict:
    """分析涨停股票"""
    result = rank_stocks(stocks)
    
    normal = result['normal']
    chip = result['chip']
    
    # 分类统计
    s_class = [s for s in normal if s['等级'] == 'S']
    a_class = [s for s in normal if s['等级'] == 'A']
    b_class = [s for s in normal if s['等级'] == 'B']
    c_class = [s for s in normal if s['等级'] == 'C']
    d_class = [s for s in normal if s['等级'] == 'D']
    
    # 平均分
    avg_score = sum(s['总分'] for s in normal) / len(normal) if normal else 0
    
    # 统计涨停分布（包含科创板/创业板的20cm）
    all_scored = normal + chip
    change_20cm = [s for s in all_scored if s['change_pct'] >= 19.9]
    change_10cm = [s for s in all_scored if 9.9 <= s['change_pct'] < 19.9]
    
    # 开盘买入可行性
    can_buy_count = len([s for s in normal if s['can_buy']])
    
    return {
        'normal_stocks': normal,
        'chip_stocks': chip,
        'all_stocks': normal + chip,  # 兼容旧代码
        's_class': s_class,
        'a_class': a_class,
        'b_class': b_class,
        'c_class': c_class,
        'd_class': d_class,
        'avg_score': avg_score,
        'total_count': len(normal) + len(chip),  # 兼容旧代码
        'normal_count': len(normal),
        'chip_count': len(chip),
        'can_buy_count': can_buy_count,
        'change_20cm_count': len(change_20cm),
        'change_10cm_count': len(change_10cm),
    }


if __name__ == '__main__':
    # 测试数据
    test_stocks = [
        {
            'code': '002361',
            'name': '神剑股份',
            'change_pct': 10.0,
            'turnover': 33.14,
            'sealed_amount': 836000000,
            'sealed_ratio': 836000000 / (13.64 * 809122984),
            'float_cap_yi': 13.64 * 809122984 / 1e8,
            'is_chip': False,
            'open_gap': 1.0,
            'can_buy': True,
        },
        {
            'code': '301008',
            'name': '宏昌科技',
            'change_pct': 20.01,
            'turnover': 24.92,
            'sealed_amount': 229000000,
            'sealed_ratio': 229000000 / (42.29 * 27000000),
            'float_cap_yi': 42.29 * 27000000 / 1e8,
            'is_chip': True,
            'open_gap': 17.6,
            'can_buy': False,
        },
    ]

    print("="*60)
    print("涨停板客观评分测试 v4")
    print("="*60)

    result = analyze_limit_up(test_stocks)

    print("\n【主板股票】")
    for s in result['normal_stocks']:
        print(f"\n{s['name']} ({s['code']}) - {s['等级']}级 {s['总分']}分")
        print(f"  封单强度: {s['封单强度']}分 ({s['封单评价']})")
        print(f"  换手健康: {s['换手健康度']}分 ({s['换手评价']})")
        print(f"  市值弹性: {s['市值弹性']}分 ({s['市值评价']})")
        print(f"  涨幅:     {s['涨幅']}分 ({s['涨幅评价']})")
        print(f"  开盘买入: {s['开盘买入']}分 ({s['开盘评价']})")
        print(f"  仓位建议: {s['仓位建议']} ({s['仓位比例']*100:.0f}%)")
        print(f"  风险等级: {s['风险等级']}")

    print("\n【科创板股票】")
    for s in result['chip_stocks']:
        print(f"\n{s['name']} ({s['code']}) - {s['等级']}级")
        print(f"  仓位建议: {s['仓位建议']}")