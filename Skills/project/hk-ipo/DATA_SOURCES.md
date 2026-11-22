# 港股打新 - 数据来源说明

## ⚠️ 重要原则：数据准确性第一

### 命令式规则

1. **宁可NA，不可猜测** - 找不到真实数据时必须标注为"NA"，严禁用模拟/估算数据
2. **数据来源必须标注** - 每条数据必须记录来源网站/券商
3. **交叉验证** - 重要数据（如孖展倍数、定价）需至少2个来源交叉验证

---

## 📊 实时孖展数据来源

| 来源 | URL | 覆盖范围 | 可靠性 | 访问方式 |
|------|-----|---------|--------|---------|
| **华盛证券** | https://www.vbkr.com/ipo/hk/v2/ipo-hk-index | 全部港股IPO | ⭐⭐⭐⭐⭐ | 网站公开数据 |
| 富途牛牛 | https://www.futunn.com/quote/hk/ipo | 全部港股IPO | ⭐⭐⭐⭐ | 需登录App |
| 阿斯达克 | https://www.aastocks.com/sc/ipo/IPOList.aspx | 全部港股IPO | ⭐⭐⭐⭐ | 网站公开数据 |
| 经济通 | https://www.etnet.com.hk/www/tc/stocks/ipo-calendar.php | IPO时间表 | ⭐⭐⭐ | 部分数据 |

### 推荐数据获取流程

```python
# 优先级排序：
# 1. 华盛证券 - 数据最全，实时性好
# 2. 阿斯达克 - 数据准确，专业性强
# 3. 富途牛牛 - 辅助验证

# 步骤：
1. 访问华盛证券新股页面
2. 提取"预计孖展倍数"列
3. 如遇到"-"或空值，标注为"NA"
4. 交叉验证阿斯达克数据
```

---

## 🔍 新股基本信息来源

| 数据项 | 来源 | URL |
|--------|------|-----|
| 招股价范围 | 华盛证券 / 阿斯达克 | 同上 |
| 每手股数 | 华盛证券 / 阿斯达克 | 同上 |
| 入场费 | 华盛证券 / 阿斯达克 | 同上 |
| 招股日期 | 经济通 / 港交所披露易 | https://www.hkexnews.hk/ |
| 上市日期 | 经济通 / 华盛证券 | 同上 |
| 绿鞋机制 | 招股说明书 | 港交所披露易 |
| 基石投资者 | 招股说明书 / 新股资讯 | 招股书第七章 |
| 行业分类 | 华盛证券 / 阿斯达克 | 同上 |
| 盈利状况 | 招股说明书 | 港交所披露易 |

---

## 📋 AI每周数据填充模板

### task_01_fetch_ipo_list.py 数据录入规范

```python
# 必须填写的字段（数据缺失填 None）：
{
    "name": "公司名称",
    "code": "XXXXX.HK",
    "price_low": XX.XX,           # 招股价下限（NA填None）
    "price_high": XX.XX,          # 招股价上限（NA填None）
    "price_final": XX.XX,         # 最终定价（NA填None）
    "lot_size": XXX,              # 每手股数（NA填None）
    "lot_cost": XXXX.XX,          # 入场费（NA填None）
    "ipo_start": "YYYY-MM-DD",    # 招股开始日（NA填None）
    "ipo_end": "YYYY-MM-DD",      # 招股截止日（NA填None）
    "listing_date": "YYYY-MM-DD", # 上市日（NA填None）
    "has_greenshoe": True/False,  # 绿鞋（NA填None）
    "cornerstone_ratio": XX.X,    # 基石占比（NA填None）
    "industry": "行业分类",       # 行业（NA填None）
    "is_profitable": True/False,  # 盈利（NA填None）
    "source": "华盛证券",         # **必须填写数据来源**
}
```

### task_02_fetch_margin_data.py 数据录入规范

```python
# 孖展数据录入模板：
"XXXXX.HK": {
    "ipo_end": "YYYY-MM-DD",
    "history": [
        (day_num, ratio, "YYYY-MM-DD"),  # day=1开始，ratio为实际孖展倍数
    ],
    "is_final": True/False,
    "data_source": "华盛证券",  # **必须填写数据来源**
},

# 规则：
# 1. ratio必须是真实数据，找不到填0.0并标注"NA"
# 2. 如果某日数据缺失，跳过该日
# 3. 截止日后将 is_final 改为 True
```

---

## 🚨 错误示例与正确做法

### ❌ 错误做法（严禁）

```python
# 错误1：用估算数据
"ratio": 89.3,  # 这是估算的！

# 错误2：没有标注数据来源
"ratio": 46.14,  # 来源？

# 错误3：伪造数据
"ratio": 825.0,  # 猜测的！
```

### ✅ 正确做法

```python
# 正确1：用真实数据
"ratio": 1739.52,  # 华盛证券 2026-03-28 实时数据

# 正确2：标注数据来源
"ratio": 46.14,
"data_source": "华盛证券 https://www.vbkr.com/ipo/hk/v2/ipo-hk-index",

# 正确3：数据缺失标注NA
"ratio": 0.0,
"data_source": "NA - 华盛证券页面显示为空",
"note": "待上市后获取最终数据"
```

---

## 🔗 数据获取脚本（自动化方向）

### 目标：自动抓取华盛证券孖展数据

```python
# 伪代码示例（未来实现）：
def fetch_margin_from_vbkr():
    url = "https://www.vbkr.com/ipo/hk/v2/ipo-hk-index"
    html = requests.get(url).text
    soup = BeautifulSoup(html, 'html.parser')
    
    for row in soup.select('.ipo-row'):
        code = row.select('.stock-code')[0].text.strip()
        name = row.select('.stock-name')[0].text.strip()
        margin = row.select('.margin-ratio')[0].text.strip()
        
        # 转换："-7.08.73倍" → 708.73
        ratio = parse_margin_ratio(margin)
        
        if ratio is None:
            return {"code": code, "margin": "NA", "source": "vbkr-empty"}
        
        return {"code": code, "margin": ratio, "source": "华盛证券"}
```

---

## 📝 每周数据检查清单

AI执行分析前必须完成：

- [ ] 访问华盛证券新股页面，获取孖展数据
- [ ] 访问阿斯达克，交叉验证关键数据
- [ ] 更新 task_01 的新股基本信息
- [ ] 更新 task_02 的孖展历史数据
- [ ] 检查是否有"NA"项，决定是否标注风险
- [ ] 运行 task_03~task_05 生成报告
- [ ] 在报告的"数据来源"章节说明数据来源

---

## 📞 数据来源网站备份

如果主数据源失效，使用备用：

1. **华盛证券**（主）：https://www.vbkr.com/ipo/hk/v2/ipo-hk-index
2. **阿斯达克**（备1）：https://www.aastocks.com/sc/ipo/IPOList.aspx
3. **港交所披露易**（权威）：https://www.hkexnews.hk/
4. **经济通**（时间表）：https://www.etnet.com.hk/www/tc/stocks/ipo-calendar.php

---

**版本**：v1.0
**更新日期**：2026-03-28
**维护者**：龙火儿
