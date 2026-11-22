---
name: margin-predictor
description: 港股IPO孖展倍数预测器。根据当前实时孖展数据和剩余天数，预估截止日总孖展倍数，并据此给评分系统加20分附加分。当需要预测IPO孖展最终倍数或查看预期孖展附加分时使用此skill。
---

# 孖展倍数预测器 Skill（margin-predictor）

## 简介

根据当前实时孖展倍数和距招股截止的剩余天数，预测截止日最终孖展倍数。预测结果作为 **+20分附加分** 加入综合评分体系，帮助更准确地评估IPO热度。

---

## 核心逻辑

### 预测公式

```
预期截止孖展 = 当前孖展 × 增长系数(days_left, current_ratio)
```

### 增长系数表

| 距截止天数 | 当前倍数范围 | 增长系数 | 说明 |
|-----------|------------|---------|------|
| 0天（已截止） | 任意 | 1.0 | 直接用实际值 |
| 1天 | >100倍 | ×2.5 | 最后一天高热度股约2.5倍 |
| 1天 | >50倍 | ×3.0 | 中等热度股最后一天冲刺更大 |
| 1天 | >20倍 | ×4.0 | 冷启动股末日效应显著 |
| 1天 | >5倍 | ×3.0 | 低热度股有一定冲刺 |
| 1天 | ≤5倍 | ×2.0 | 冷清股增长有限 |
| 2天 | >50倍 | ×6.0 | 两天合计约6倍 |
| 2天 | >20倍 | ×8.0 | 两天合计约8倍 |
| 2天 | >5倍 | ×6.0 | |
| 2天 | ≤5倍 | ×3.0 | |
| 3天+ | 任意 | 2^(days) × 0.5 | 早期数据，指数衰减预估 |
| 3天+ | 任意（有历史趋势） | 基于日增长率外推 | 至少2天历史数据时用趋势法 |

### 趋势法（有历史数据时优先使用）

当有≥2天的历史孖展数据时，使用指数增长拟合：

```python
# 日增长率 = (最新倍数 / 最早倍数) ^ (1/间隔天数) - 1
growth_rate = (latest_ratio / earliest_ratio) ** (1/days_between) - 1
growth_rate = max(growth_rate, 1.5)  # 最低每天1.5倍

# 逐日预测，最后一天有"末日冲刺"效应（1.5-3倍加速）
predicted = current_ratio
for day in range(days_left):
    if day == days_left - 1:
        predicted *= max(growth_rate * 1.5, 2.0)
    else:
        predicted *= max(growth_rate, 1.5)
```

---

## 预期孖展附加分（+20分）

### 评分标准

基于预测的截止日孖展倍数，给予额外加分：

| 预测截止孖展 | 附加分 | 说明 |
|------------|-------|------|
| ≥1000倍 | +20分 | 预计爆款 |
| 500-999倍 | +16分 | 预计热门 |
| 100-499倍 | +12分 | 预计中等 |
| 15-99倍 | +6分 | 预计一般 |
| <15倍 | 0分 | 预计冷清 |

### 与现有评分体系的关系

```
最终综合评分 = 原始评分(满分100) + 预期孖展附加分(满分20)
```

- 原始评分：孖展热度40 + 基石质量25 + 发行条款20 + 基本面15 = 100分
- 附加分：预期孖展预测加分 = 0-20分
- **最终满分：120分**

### 更新后的决策阈值

| 最终得分 | 评级 | 凯利建议 | 操作建议 |
|---------|------|---------|---------|
| 100-120分 | A+ (★★★★★) | 20-25% | 5倍孖展，冲满手数 |
| 85-99分 | A (★★★★) | 15-20% | 3-5倍孖展 |
| 65-84分 | B (★★★) | 5-10% | 1-3倍孖展或仅现金 |
| 50-64分 | C (★★) | 0-5% | 仅现金申购，轻仓 |
| <50分 | D (★) | 0% | 直接放弃 |

---

## 数据格式

### 输入数据

从 `hk-ipo/data/ipo_list.json` 读取：
```json
{
  "stock_code": "01021.HK",
  "company_name": "华沿机器人",
  "margin_ratio": 4097.16,
  "listing_date": "2026-03-30"
}
```

从 `hk-ipo/data/margin_data.json` 读取历史数据：
```json
{
  "01021.HK": {
    "ipo_end": "2026-03-26",
    "history": [
      {"day": 1, "date": "2026-03-24", "ratio": 500.0},
      {"day": 2, "date": "2026-03-25", "ratio": 1500.0}
    ],
    "current": 1500.0,
    "predicted_final": 4097.0,
    "confidence": "medium",
    "trend": "当前1500倍，日增速1.73x，预测1天后达4097倍"
  }
}
```

### 输出数据

写入 `margin-predictor/data/prediction_YYYYMMDD.json`：
```json
{
  "generated_at": "2026-03-31 06:46:00",
  "predictions": [
    {
      "code": "01021.HK",
      "name": "华沿机器人",
      "current_ratio": 1500.0,
      "days_left": 1,
      "predicted_final": 3750.0,
      "confidence": "medium",
      "trend": "当前1500倍×2.5=预测3750倍（1天后）",
      "bonus_score": 20,
      "bonus_reason": "预测≥1000倍→+20分"
    }
  ]
}
```

---

## 使用方式

### 方法1：AI直接调用脚本

```bash
cd d:\DiskD\ClawData\WorkBuddy\.workbuddy\skills\margin-predictor
python -X utf8 scripts/predict_margin.py --ipo-list "../../hk-ipo/data/ipo_list.json" --margin-data "../../hk-ipo/data/margin_data.json"
```

### 方法2：AI根据实时数据手动预测

当获取到最新孖展数据后，AI直接使用上述增长系数表计算：

```
例：华沿机器人当前孖展1500倍，距截止1天
→ 增长系数：2.5（>100倍且1天）
→ 预测截止：1500 × 2.5 = 3750倍
→ 附加分：+20分（≥1000倍）
```

### 方法3：集成到 hk-ipo 完整流程

在 `task_03_kelly_calculator.py` 的 `calculate_score()` 函数中集成：

```python
# 1. 调用 MarginPredictor 获取预测
predicted, confidence, trend = MarginPredictor.predict_final(
    current_ratio, ipo_end, history
)

# 2. 计算附加分
bonus = calculate_margin_bonus(predicted)

# 3. 加入总分
total = original_score + bonus
```

---

## 重要说明

1. **预测置信度**：
   - `high`：已截止（实际数据）或有≥3天历史趋势
   - `medium`：距截止1-2天
   - `low`：距截止3天以上或数据不足

2. **何时使用预测 vs 实际值**：
   - 已截止：直接用实际值，附加分满分
   - 未截止但距截止≤1天：预测较准，可参考
   - 未截止且距截止>1天：预测仅供参考，置信度低

3. **与 margin_data.json 的关系**：
   - 本Skill复用 `task_02_fetch_margin_data.py` 中的 `MarginPredictor` 类
   - 不重复实现预测逻辑，而是封装为独立Skill方便调用

---

## 版本信息

- **版本**：v1.0
- **创建日期**：2026-03-31
- **维护者**：龙火儿
