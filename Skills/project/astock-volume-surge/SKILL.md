---
name: astock-volume-surge
description: 筛查A股市场中成交量底部放量的股票。当用户提及"底部放量"、"量价齐升"、"放量突破"、"筛选成交量放大"、"查找放量股票"等时使用此Skill。用于发现股价处于相对低位但成交量明显放大、可能有资金关注的股票机会。
---

# A股成交量底部放量筛查

## 概述

本Skill使用AKShare获取A股实时行情数据，筛查价格处于相对底部且成交量明显放大的股票，辅助判断潜在的投资机会。

## 核心筛选逻辑

### 底部判断标准
- **价格位置**：当前价不超过过去250个交易日（一年）平均价格的130%
- 即：`当前价 <= 年均价 × 1.3`

### 放量判断标准
- **成交量放大**：今日成交量超过20日均量的**2倍**
- 即：`今日成交量 >= 20日均量 × 2`

### 附加条件
- **涨幅要求**：今日涨幅 > 3%
- **排除ST股**：自动过滤股票名称以"ST"开头的股票
- **市值限制**：不限

## 使用方法

### 1. 检查环境依赖

首次使用时，确保已安装必要库：

```bash
pip install akshare pandas
```

### 2. 执行筛查脚本

```bash
python d:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/astock-volume-surge/scripts/screen_volume_surge.py
```

### 3. 解读结果

脚本输出包含以下关键指标：

| 指标 | 说明 |
|------|------|
| `距年均线%` | 当前价相对于年均价的比例，≤130%为底部区域 |
| `量比` | 今日成交量/20日均量，≥2为放量 |
| `5日涨跌` | 近5日价格变化趋势 |
| `综合评分` | 根据底部深度和放量程度计算的参考评分 |

### 4. 注意事项

- **市场环境**：底部放量需结合市场整体趋势判断
- **流动性风险**：小市值股票可能流动性较差
- **基本面验证**：技术信号需结合基本面综合判断
- **风险控制**：设置止损位，避免追高

## 输出文件

筛查完成后，脚本自动生成：
- `d:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/astock-volume-surge/output/volume_surge_yyyymmdd.csv` - 符合条件股票列表
- 控制台同时打印格式化表格便于快速浏览

## 脚本使用

脚本支持参数调整，可修改 `scripts/screen_volume_surge.py` 中的常量：

```python
# 可调整参数
BOTTOM_THRESHOLD = 1.3      # 底部阈值（年均价倍数）
VOLUME_RATIO = 2.0         # 放量倍数要求
MIN_CHANGE_PCT = 3.0       # 最小涨幅要求
MA_PERIOD = 250            # 年均线周期（交易日）
VOLUME_MA_PERIOD = 20      # 成交量均线周期
EXCLUDE_ST = True          # 是否排除ST股
```

## 方法论文档

详细的底部放量分析方法论见：`references/methodology.md`
