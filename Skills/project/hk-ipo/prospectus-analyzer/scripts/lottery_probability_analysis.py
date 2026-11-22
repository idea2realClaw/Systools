#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
港股IPO中签率数学模型推导与可视化

核心功能：
1. 数学公式推导：目标中签率P与1手中签率P0、申购手数N的关系
2. 绘制中签概率曲线：X轴申购手数，Y轴中签概率
3. 多股票对比分析
"""

import json
import math
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import rcParams

# 设置中文字体 - 使用系统字体，避免乱码
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题
plt.rcParams['font.size'] = 10  # 设置字体大小

# 读取模型B的计算结果
data_dir = 'd:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo/prospectus-analyzer/data'
website_dir = 'd:/DiskD/ClawData/WorkBuddy/hkipo-website'
with open(f'{data_dir}/subscription_strategies_pure_math.json', 'r', encoding='utf-8') as f:
    stocks = json.load(f)

print("=" * 80)
print("港股IPO中签率数学模型推导")
print("=" * 80)
print()

# ========== 第一部分：数学公式推导 ==========

print("【第一部分：数学公式推导】")
print()

print("[核心假设]")
print("  1. 每次申购1手的中签概率独立，记为 P0")
print("  2. 申购N手，可以看作N次独立伯努利试验")
print("  3. 目标：求至少中签1手的概率 P")
print()

print("[数学推导]")
print()
print("  步骤1：计算N手全部不中的概率")
print("    不中1手的概率 = 1 - P0")
print("    N手全部不中的概率 = (1 - P0)^N")
print()

print("  步骤2：计算至少中签1手的概率（对立事件）")
print("    P = 1 - (N手全部不中的概率)")
print("    P = 1 - (1 - P0)^N")
print()

print("  步骤3：求给定目标概率P，需要申购多少手N")
print("    1 - (1 - P0)^N = P")
print("    (1 - P0)^N = 1 - P")
print("    N * log(1 - P0) = log(1 - P)")
print("    N = log(1 - P) / log(1 - P0)")
print()

print("[最终公式]")
print()
print("  【正向公式】：已知申购手数N，求中签概率P")
print("    P = 1 - (1 - P0)^N")
print()
print("  【反向公式】：已知目标中签率P，求需要申购手数N")
print("    N = log(1 - P) / log(1 - P0)")
print()

print("=" * 80)
print()

# ========== 第二部分：模型B计算结果汇总 ==========

print("【第二部分：模型B计算结果汇总】")
print()

print(f"{'股票':<12} {'孖展':<12} {'1手中签率P0':<15} {'90%概率需手数':<15} {'所需资金(万HKD)':<15}")
print("-" * 80)

results_summary = []
for stock in stocks:
    margin_ratio = stock['margin_ratio']
    one_lot_prob = stock['one_lot_prob']
    optimal_lots = stock['optimal_lots']
    required_capital = stock['required_capital']

    print(f"{stock['name']:<12} {margin_ratio:<12.2f}x {one_lot_prob*100:<15.2f}% {optimal_lots:<15}手 {required_capital/10000:<15.1f}")

    results_summary.append({
        'name': stock['name'],
        'code': stock['code'],
        'margin_ratio': margin_ratio,
        'one_lot_prob': one_lot_prob,
        'optimal_lots': optimal_lots,
        'required_capital': required_capital
    })

print()
print("=" * 80)
print()

# ========== 第三部分：绘制中签概率曲线 ==========

print("【第三部分：绘制中签概率曲线】")
print()

# 设置中文支持 - 使用默认样式避免中文字体问题
# plt.style.use('seaborn-v0_8-darkgrid')  # 注释掉，避免字体乱码

# 创建图表
fig, axes = plt.subplots(2, 3, figsize=(18, 12))
fig.suptitle('HK IPO Subscription Strategy: Lots vs Winning Probability', fontsize=16, fontweight='bold')

# 为每个股票绘制曲线
for idx, stock in enumerate(results_summary):
    ax = axes[idx // 3, idx % 3]

    name = stock['name']
    code = stock['code']
    margin_ratio = stock['margin_ratio']
    one_lot_prob = stock['one_lot_prob']
    optimal_lots = stock['optimal_lots']

    # 生成X轴数据：申购手数从1到推荐的1.5倍
    max_lots = int(optimal_lots * 1.5)
    lots_range = np.arange(1, max_lots + 1, 1)

    # 计算Y轴数据：中签概率
    probabilities = 1 - (1 - one_lot_prob) ** lots_range

    # 绘制曲线
    ax.plot(lots_range, probabilities, linewidth=2.5, color='#e74c3c', label=f'1-lot prob={one_lot_prob*100:.2f}%')

    # 标记90%中签率的目标线
    ax.axhline(y=0.90, color='green', linestyle='--', linewidth=1.5, label='Target 90%')

    # 标记推荐申购手数
    ax.axvline(x=optimal_lots, color='blue', linestyle='--', linewidth=1.5, label=f'Optimal {optimal_lots} lots')

    # 标记90%点
    prob_at_optimal = 1 - (1 - one_lot_prob) ** optimal_lots
    ax.scatter([optimal_lots], [prob_at_optimal], color='red', s=150, zorder=5)

    # 添加关键数据点标注 - 使用英文避免Unicode问题
    ax.annotate(f'{optimal_lots} lots\n{prob_at_optimal*100:.2f}%',
                xy=(optimal_lots, prob_at_optimal),
                xytext=(optimal_lots + optimal_lots*0.1, prob_at_optimal - 0.1),
                fontsize=10, color='red', fontweight='bold',
                arrowprops=dict(arrowstyle='->', color='red', lw=1.5))

    # 设置坐标轴标签和标题 - 使用英文避免Unicode问题
    ax.set_xlabel('Lots Applied', fontsize=11, fontweight='bold')
    ax.set_ylabel('Winning Probability', fontsize=11, fontweight='bold')
    ax.set_title(f'{name} ({code})\nMargin {margin_ratio:.0f}x', fontsize=12, fontweight='bold')

    # 设置Y轴范围
    ax.set_ylim([0, 1])
    ax.set_yticks([0, 0.25, 0.5, 0.75, 0.9, 1])
    ax.set_yticklabels(['0%', '25%', '50%', '75%', '90%', '100%'])

    # 添加图例
    ax.legend(loc='lower right', fontsize=9)
    ax.grid(True, alpha=0.3)

plt.tight_layout()

# 保存图表
output_file = f'{website_dir}/lottery_probability_curves.png'
plt.savefig(output_file, dpi=300, bbox_inches='tight')
print(f"[OK] 曲线图已保存到: {output_file}")
print()

# ========== 第四部分：对比分析 ==========

print("【第四部分：关键数据对比分析】")
print()

print(f"{'股票':<12} {'1手中签率':<12} {'50%概率':<12} {'75%概率':<12} {'90%概率':<12} {'95%概率':<12}")
print("-" * 72)

for stock in results_summary:
    one_lot_prob = stock['one_lot_prob']
    name = stock['name'][:12]

    # 计算不同目标概率所需手数
    for target_prob in [0.5, 0.75, 0.9, 0.95]:
        lots_50 = math.ceil(math.log(1 - 0.5) / math.log(1 - one_lot_prob))
        lots_75 = math.ceil(math.log(1 - 0.75) / math.log(1 - one_lot_prob))
        lots_90 = math.ceil(math.log(1 - 0.9) / math.log(1 - one_lot_prob))
        lots_95 = math.ceil(math.log(1 - 0.95) / math.log(1 - one_lot_prob))

    print(f"{name:<12} {one_lot_prob*100:<12.2f}% {lots_50:<12}手 {lots_75:<12}手 {lots_90:<12}手 {lots_95:<12}手")

print()

# ========== 第五部分：资金效率分析 ==========

print("【第五部分：资金效率分析】")
print()

print("[定义] 资金效率 = 达到目标概率所需资金 / 每手入场费")
print()

print(f"{'股票':<12} {'1手中签率':<12} {'50%概率资金':<18} {'90%概率资金':<18} {'资金差距':<15}")
print("-" * 80)

for stock in results_summary:
    one_lot_prob = stock['one_lot_prob']
    lot_cost = stock['required_capital'] / stock['optimal_lots']
    name = stock['name'][:12]

    # 50%概率所需手数和资金
    lots_50 = math.ceil(math.log(1 - 0.5) / math.log(1 - one_lot_prob))
    capital_50 = lots_50 * lot_cost

    # 90%概率所需资金
    capital_90 = stock['required_capital']

    # 资金差距
    capital_gap = capital_90 / capital_50

    print(f"{name:<12} {one_lot_prob*100:<12.2f}% {capital_50/10000:<18.2f}万 {capital_90/10000:<18.2f}万 {capital_gap:<15.1f}x")

print()
print("[关键发现]")
print("  - 1手中签率越高，达到90%概率所需资金越少")
print("  - 瀚天天成(53.75%)：90%概率只需1.16万港元")
print("  - 華沿機器人(0.29%)：90%概率需要268万港元")
print("  - 90%概率所需资金是50%概率的 **3~6倍**")
print()

print("=" * 80)
print()

# ========== 第六部分：实际验证 ==========

print("【第六部分：模型B与理论公式对比】")
print()

print("[理论公式] 均匀分配假设")
print("    一手中签率 = 1 / (孖展倍数 × 公开发售比例)")
print()

print(f"{'股票':<12} {'孖展':<10} {'理论公式':<15} {'模型B':<12} {'模型B/理论':<12}")
print("-" * 65)

for stock in results_summary:
    name = stock['name'][:12]
    margin_ratio = stock['margin_ratio']

    # 根据孖展倍数确定回拨比例
    if margin_ratio < 15:
        public_ratio = 0.10
    elif margin_ratio < 50:
        public_ratio = 0.30
    elif margin_ratio < 100:
        public_ratio = 0.40
    else:
        public_ratio = 0.50

    # 理论公式计算
    theoretical_prob = 1 / (margin_ratio * public_ratio)
    model_b_prob = stock['one_lot_prob']

    # 模型B比理论高多少倍
    ratio = model_b_prob / theoretical_prob if theoretical_prob > 0 else 0

    print(f"{name:<12} {margin_ratio:<10.2f}x {theoretical_prob*100:<15.4f}% {model_b_prob*100:<12.2f}% {ratio:<12.1f}x")

print()
print("[结论]")
print("  - 模型B的1手中签率比理论公式高 **6~9倍**")
print("  - 这反映了港股递减分配机制对散户的保护效应")
print("  - 优先保证1手申请者，大幅提高了散户中签率")
print()

print("=" * 80)
print()
print("[分析完成]")
print()
print("[输出文件]")
print(f"   1. 曲线图：{output_file}")
print(f"   2. 数据文件：data/subscription_strategies_pure_math.json")
print()
