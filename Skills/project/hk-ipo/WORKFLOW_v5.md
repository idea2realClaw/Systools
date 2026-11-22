# 港股打新Skill - 完整工作流程（v6.0）

> **更新日期**：2026-04-14  
> **版本**：v6.0  
> **核心原则**：数据准确性第一，所有数据必须从标准数据源读取，严禁手动输入
> **v6.0更新**：
> - 回归100分满分体系
> - 详细列出每个评分维度的打分标准
> - 基石质量25分（顶级机构+8分/家）
> - 基本面财务20分（营收/净利/估值/赛道）
> - 详见 `SCORING_GUIDE_v6.0.md`

---

## 📋 目录

1. [核心原则](#核心原则)
2. [数据获取流程](#数据获取流程)
3. [分析工作流程](#分析工作流程)
4. [报告生成流程](#报告生成流程)
5. [数据准确性验证](#数据准确性验证)
6. [常见问题排查](#常见问题排查)

---

## 核心原则

### ⚠️ 三大铁律

1. **数据源统一**：所有数据必须从 `data/ipo_list.json` 读取，禁止手动输入
2. **实时数据优先**：孖展倍数等实时数据必须从华盛网站获取最新值
3. **交叉验证**：关键数据必须至少2个来源交叉验证

### 📊 数据来源优先级

| 优先级 | 数据源 | URL | 用途 |
|-------|-------|-----|------|
| **P0（主数据源）** | 华盛证券 | https://www.vbkr.com/ipo/hk/v2/ipo-hk-index | 所有IPO数据（股票代码、孖展倍数等） |
| **P1（辅助验证）** | 阿斯达克 | https://www.aastocks.com/sc/ipo/IPOList.aspx | 交叉验证关键数据 |
| **P2（备选）** | 富途牛牛 | https://www.futunn.com/quote/hk/ipo | 当主数据源失效时使用 |

---

## 数据获取流程

### 步骤1：从华盛网站获取最新IPO数据

**触发时机**：每周一开始或用户要求更新时

**操作步骤**：

```bash
# 方式1：使用 web_fetch 工具（推荐）
web_fetch(url="https://www.vbkr.com/ipo/hk/v2/ipo-hk-index", fetchInfo="获取所有当前IPO列表，包括股票代码、公司名称、发行价、孖展倍数、招股日期等信息")

# 方式2：手动访问网站后提供数据
# 访问：https://www.vbkr.com/ipo/hk/v2/ipo-hk-index
# 复制所有IPO数据
```

**数据格式（JSON）**：
```json
{
  "fetch_time": "2026-03-30 06:00:00",
  "source": "VBKR (https://www.vbkr.com/ipo/hk/v2/ipo-hk-index)",
  "count": 6,
  "ipo_list": [
    {
      "stock_code": "02526.HK",
      "company_name": "德适－B",
      "issuance_price": "95.60-112.50",
      "lot_size": 50,
      "lot_cost": 5681.73,
      "margin_ratio": 708.73,
      "status": "待上市",
      "announce_date": "2026-03-26",
      "listing_date": "2026-03-30"
    }
    // ... 更多股票
  ]
}
```

### 步骤2：保存数据文件

```bash
# 保存带日期的备份文件
路径：{hk-ipo-skill-root}/data/vbkr_ipo_yyyymmdd.json
例如：d:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo/data/vbkr_ipo_20260330.json

# 复制到标准数据源（重要！）
路径：{hk-ipo-skill-root}/data/ipo_list.json
例如：d:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo/data/ipo_list.json
```

**必须同时保存两个文件**：
1. `vbkr_ipo_20260330.json` - 带日期的备份（用于历史追溯）
2. `ipo_list.json` - 标准数据源（所有分析脚本的唯一数据来源）

### 步骤3：数据准确性检查

**检查清单**：
- [ ] 股票代码格式正确（5位数字.HK）
- [ ] 孖展倍数非0（特殊情况除外）
- [ ] 招股日期和上市日期合理
- [ ] 发行价范围合理
- [ ] 每手入场费计算正确

**验证方法**：
```python
# 使用 task_01_fetch_ipo_list.py 验证
python task_01_fetch_ipo_list.py --validate

# 或手动对比华盛网站数据
```

---

## 分析工作流程

### 步骤4：运行孖展预测（v5.1新增）

**前置条件**：
- `data/ipo_list.json` 已更新
- 已获取最新孖展倍数数据

**执行命令**：
```bash
# 运行孖展预测（独立调用）
cd d:\DiskD\ClawData\WorkBuddy\.workbuddy\skills\margin-predictor
python -X utf8 scripts/predict_margin.py

# 或直接集成在 task_05 中自动执行
```

**输出**：
- `margin-predictor/data/prediction_YYYYMMDD.json` - 预测结果

**附加分标准**：

| 预测截止孖展 | 附加分 | 说明 |
|------------|-------|------|
| ≥1000倍 | +20分 | 预计爆款 |
| 500-999倍 | +16分 | 预计热门 |
| 100-499倍 | +12分 | 预计中等 |
| 15-99倍 | +6分 | 预计一般 |
| <15倍 | 0分 | 预计冷清 |

### 步骤5：运行完整分析

**前置条件**：
- `data/ipo_list.json` 已更新且数据正确
- `data/vbkr_ipo_yyyymmdd.json` 已保存
- （可选）孖展预测已完成

**执行命令**：

```bash
# 进入 hk-ipo skill 目录
cd d:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo

# 方式1：一键运行（推荐）
python task_05_weekly_analysis.py --capital 100000 --leverage 5

# 方式2：分步执行（便于调试）
python task_01_fetch_ipo_list.py          # 从 ipo_list.json 读取数据
python task_02_fetch_margin_data.py       # 追踪孖展倍数（如有历史数据）
python task_03_kelly_calculator.py --capital 100000 --leverage 5  # 凯利公式计算（含预期孖展附加分）
python task_04_generate_report.py --open  # 生成HTML+MD报告
```

> **v5.1说明**：`task_03_kelly_calculator.py` 已内置预期孖展附加分计算，无需额外操作。评分满分从100分升级为120分（基础100 + 附加分20）。

**参数说明**：
- `--capital`：总本金（港元），默认100000
- `--leverage`：孖展倍数，默认5

**输出文件**：
- `data/ipo_list.json` - 新股列表（任务01输出，但从现有文件读取）
- `data/margin_data.json` - 孖展数据（任务02输出）
- `data/kelly_result.json` - 凯利计算结果（任务03输出，含预期孖展附加分）
- `reports/weekly_report_YYYYMMDD.html` - 可视化HTML报告
- `reports/weekly_report_YYYYMMDD.md` - Markdown文本报告

### 步骤6：生成HTML报告

**自动生成**（推荐）：
```bash
# task_05 会自动调用 task_04
python task_05_weekly_analysis.py --capital 100000 --leverage 5
```

**单独生成**（需要时）：
```bash
python task_04_generate_report.py --open
```

**报告内容**：
- 📊 本周汇总（新股数量、平均评分、推荐申购）
- 🎯 推荐申购建议（每只股票的详细分析）
- 📝 评分标准说明（v5.1：满分120分 = 基础100 + 预期孖展附加分20）
- 💰 凯利公式计算结果
- ⚠️ 风险提示

**数据来源原则**（重要）：
```
✅ 正确做法：从 ipo_list.json 读取所有数据
❌ 错误做法：手动输入股票代码、孖展倍数等
```

**孖展人气分级标准**（固定标准，必须严格遵守）：

| 级别 | CSS类名 | 孖展倍数 | Emoji | 颜色 | 含义 |
|-----|---------|---------|-------|------|------|
| 爆款 | `.popularity-hot` | **≥ 1000x** | 🔥 | 红色 | 市场极度亢奋 |
| 热门 | `.popularity-warm` | **500x ~ 999x** | 🚀 | 橙黄色 | 热度很高 |
| 一般 | `.popularity-medium` | **100x ~ 499x** | 📈 | 蓝色 | 有一定人气 |
| 冷清 | `.popularity-low` | **< 100x** | 😐 | 灰色 | 人气较低 |

推荐理由中的人气描述词：
- 🔥 爆款（≥1000x）→ "人气爆棚"
- 🚀 热门（500~999x）→ "人气高涨"  
- 📈 一般（100~499x）→ "人气一般"
- 😐 冷清（<100x）→ "人气冷清"

### 步骤7：将报告复制到网站目录

```bash
# 源文件：reports/weekly_report_YYYYMMDD.html
# 目标目录：d:/DiskD/ClawData/WorkBuddy/hkipo-website/

# 根据周次命名
例如：week13.html（Week 13）

# 复制命令
copy reports\weekly_report_20260330.html d:\DiskD\ClawData\WorkBuddy\hkipo-website\week13.html
```

---

## 数据准确性验证

### 验证清单（必须执行）

#### 1. 股票代码验证
```bash
# 对比华盛网站数据和 HTML 报告
华盛网站显示：02526.HK
HTML报告显示：02526.HK

# 检查所有股票的代码是否一致
```

#### 2. 孖展倍数验证
```bash
# 对比华盛网站数据和 HTML 报告
华盛网站显示：708.73倍
HTML报告显示：708.73x

# 检查所有股票的孖展倍数是否一致
```

#### 3. 基本信息验证
```bash
# 检查以下信息是否一致：
- 发行价范围
- 每手股数
- 入场费
- 招股日期
- 上市日期
- 绿鞋机制
- 基石占比
```

#### 4. 推荐理由验证
```bash
# 检查推荐理由中的数据是否与主数据一致
推荐理由中提到："孖展708.73x人气爆棚"
主数据中显示："margin_ratio": 708.73

# 两者必须一致
```

### 自动验证脚本（可选）

```python
# 创建验证脚本 validate_data.py
import json

# 读取标准数据源
with open('data/ipo_list.json', 'r', encoding='utf-8') as f:
    ipo_list = json.load(f)

# 读取HTML报告
with open('hkipo-website/week13.html', 'r', encoding='utf-8') as f:
    html_content = f.read()

# 验证逻辑
errors = []
for stock in ipo_list['ipo_list']:
    code = stock['stock_code']
    margin = stock['margin_ratio']
    
    # 检查HTML中是否包含正确的股票代码
    if code not in html_content:
        errors.append(f"股票代码 {code} 未在HTML中找到")
    
    # 检查HTML中是否包含正确的孖展倍数
    if f"{margin}x" not in html_content and f"{margin}" not in html_content:
        errors.append(f"孖展倍数 {margin} 未在HTML中找到")

# 输出错误
if errors:
    print("发现以下错误：")
    for error in errors:
        print(f"  ❌ {error}")
else:
    print("✅ 所有数据验证通过")
```

---

## 常见问题排查

### 问题1：股票代码错误

**症状**：HTML报告中显示的股票代码与华盛网站不一致

**原因**：手动输入错误或数据源不是最新的

**解决方案**：
```bash
# 1. 重新从华盛网站获取数据
web_fetch(url="https://www.vbkr.com/ipo/hk/v2/ipo-hk-index", fetchInfo="...")

# 2. 保存到 ipo_list.json

# 3. 重新生成报告
python task_04_generate_report.py

# 4. 验证
# 对比华盛网站数据和 HTML 报告中的股票代码
```

### 问题2：孖展倍数错误

**症状**：HTML报告中显示的孖展倍数与华盛网站不一致

**原因**：
- 数据源过时
- 手动输入错误
- 使用了估算数据

**解决方案**：
```bash
# 1. 确认 ipo_list.json 是最新的
# 检查文件修改时间
ls -l data/ipo_list.json

# 2. 重新获取数据
web_fetch(url="https://www.vbkr.com/ipo/hk/v2/ipo-hk-index", fetchInfo="...")

# 3. 重新生成报告
python task_04_generate_report.py

# 4. 验证所有孖展倍数
```

### 问题3：HTML报告生成失败

**症状**：运行 task_04 时报错

**原因**：
- ipo_list.json 格式错误
- JSON 文件损坏
- 缺少必要字段

**解决方案**：
```bash
# 1. 检查 JSON 格式
python -m json.tool data/ipo_list.json

# 2. 如果格式错误，检查：
# - 括号是否匹配
# - 字符串是否用引号包裹
# - 是否有多余的逗号

# 3. 重新从华盛网站获取数据
```

### 问题4：推荐理由中的数据错误

**症状**：推荐理由中提到的孖展倍数与主数据不一致

**原因**：推荐理由部分手动输入，未从 ipo_list.json 读取

**解决方案**：
```bash
# 1. 修改 task_04_generate_report.py
# 确保推荐理由部分也从 ipo_list.json 读取数据

# 2. 重新生成报告
python task_04_generate_report.py

# 3. 验证
# 检查推荐理由中的孖展倍数是否与主数据一致
```

---

## 总结

### 标准流程（无脑执行）

```bash
# 步骤1：获取数据
web_fetch(url="https://www.vbkr.com/ipo/hk/v2/ipo-hk-index", fetchInfo="...")

# 步骤2：保存数据
# 保存到 data/vbkr_ipo_20260330.json
# 复制到 data/ipo_list.json

# 步骤3：运行孖展预测（v5.1新增，可选但推荐）
cd d:\DiskD\ClawData\WorkBuddy\.workbuddy\skills\margin-predictor
python -X utf8 scripts/predict_margin.py

# 步骤4：运行分析（已内置预期孖展附加分）
cd d:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo
python task_05_weekly_analysis.py --capital 100000 --leverage 5

# 步骤5：复制到网站
copy reports\weekly_report_20260330.html hkipo-website\week13.html

# 步骤6：验证
# 对比华盛网站数据和 HTML 报告
# 确认股票代码和孖展倍数正确
```

### 关键检查点（必须执行）

| 检查点 | 内容 | 方法 |
|-------|------|------|
| **数据源** | ipo_list.json 是否最新 | 检查文件修改时间 |
| **股票代码** | HTML中的代码与华盛网站一致 | 逐个对比 |
| **孖展倍数** | HTML中的倍数与华盛网站一致 | 逐个对比 |
| **基本信息** | 发行价、入场费等正确 | 对比华盛网站 |
| **推荐理由** | 推荐理由中的数据与主数据一致 | 逐个对比 |

### 错误预防措施

1. **禁止手动输入**：所有数据必须从 ipo_list.json 读取
2. **数据源单一**：只使用华盛网站作为主数据源
3. **交叉验证**：关键数据必须至少2个来源验证
4. **版本控制**：保留带日期的备份文件
5. **自动验证**：生成报告后自动验证数据一致性

---

**文档版本**：v5.1  
**最后更新**：2026-03-31  
**维护者**：龙火儿  
**审核人**：师父（朱晓冬）
**v5.1更新**：新增预期孖展附加分（+20分），评分满分从100→120
