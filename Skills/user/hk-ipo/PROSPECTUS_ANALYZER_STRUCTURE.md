# 港股IPO分析工具 - 目录结构说明

## 项目结构

```
.workbuddy/skills/hk-ipo/
├── prospectus-analyzer/          # 招股书分析器（核心模块）
│   ├── scripts/                  # 脚本目录
│   │   ├── lottery_probability_analysis.py    # 中签概率分析脚本
│   │   ├── batch_analyze.py                     # 批量分析脚本
│   │   ├── analyze_prospectus_v4.py             # 招股书分析v4
│   │   └── add_back_button.py                   # 批量添加返回按钮工具
│   │
│   ├── data/                     # 数据目录
│   │   ├── subscription_strategies_pure_math.json  # 申购策略数据
│   │   ├── broker_valuations.json                  # 券商估值数据
│   │   └── lottery_probability_analysis_report.md  # 分析报告（已废弃）
│   │
│   └── reports/                  # 分析报告输出目录 ✅ 主要报告位置
│       ├── subscription_strategy.html             # 申购策略报告（带曲线图）
│       ├── lottery_probability_curves.png        # 中签概率曲线图 ✅
│       └── [其他分析报告].html
│
├── reports/                      # 历史报告目录（保留）
│   ├── [旧版报告].html
│   └── （逐步废弃，新报告统一放在 prospectus-analyzer/reports/）
│
├── prospectus-downloader/        # 招股书下载器
│   └── doc/                      # 下载的PDF文件
│       └── 2026Week12/           # 按周分类
│
└── [其他工具模块]
│
└── ../../hkipo-website/          # 网站目录 ✅
    ├── index.html                # 主页
    ├── lottery_probability_curves.png  # 中签概率曲线图
    ├── subscription_strategy.html       # 单账户申购策略报告（含曲线图）
    ├── multi_account_comparison.png    # 5账户 vs 单账户概率曲线对比 ✅（2026-03-29新增）
    ├── multi_account_strategy.html     # 5账户分散申购策略报告 ✅（2026-03-29新增）
    └── week12.html               # Week12报告
```

## 报告文件说明

### prospectus-analyzer/reports/ 目录
这是**分析报告输出目录**，存放各个股票的详细分析报告：

| 文件类型 | 说明 |
|----------|------|
| `*_analysis_*.md` | 单个股票的文本分析报告 |
| `*_valuation_*.md` | 单个股票的估值分析报告 |
| `汇总报告_*.md` | 汇总类分析报告 |

**注意**：`subscription_strategy.html` 已移至 `hkipo-website/` 目录（2026-03-29）

### reports/ 目录
这是**历史报告目录**，保留但不推荐继续使用：
- 主要存放早期生成的报告
- 新报告统一输出到 `prospectus-analyzer/reports/`

## 修改日志

### 2026-03-29 12:48 - 5账户分散申购策略分析
1. **新增功能：多账户分散策略**
   - 创建脚本：`scripts/multi_account_analysis.py`
   - 计算目标：分散到5个账户，至少一中签90%概率
   - 数学原理：单账户目标不中签率 = (1 - 0.9)^(1/num_accounts)

2. **输出文件**
   - 对比图：`hkipo-website/multi_account_comparison.png`（6只股票的概率曲线对比）
   - HTML报告：`hkipo-website/multi_account_strategy.html`（详细策略对比）
   - JSON数据：`data/multi_account_strategies.json`（计算结果）

3. **关键发现**
   - 单账户中签率从90%降低到约37%
   - 5账户至少一中签概率仍达到90%
   - 整体资金需求：6,437,586 HKD（vs 单账户6,387,636 HKD）
   - 低孖展股票节省资金明显，高孖展股票略微增加

### 2026-03-29 12:33 - 统一申购策略报告位置
1. **申购策略报告移至网站目录**
   - 将 `subscription_strategy.html` 从 `prospectus-analyzer/reports/` 移至 `hkipo-website/`
   - 曲线图嵌入到页面下方，使用同目录路径：`src="lottery_probability_curves.png"`
   - 删除 `prospectus-analyzer/reports/subscription_strategy.html`

2. **好处**
   - 所有网站报告集中管理
   - 图片和报告在同一目录，路径更简洁
   - 公网访问时无需跨目录引用

### 2026-03-29 12:27 - 优化图片输出位置
1. **曲线图生成到网站目录**
   - 修改 `lottery_probability_analysis.py` 脚本
   - 图片输出路径：`d:/DiskD/ClawData/WorkBuddy/hkipo-website/lottery_probability_curves.png`
   - 所有HTML报告统一使用网站目录的图片

2. **HTML图片路径更新**
   - `subscription_strategy.html` 图片路径：`../../hkipo-website/lottery_probability_curves.png`
   - 从 `prospectus-analyzer/reports/` 返回两级到 `hk-ipo/`，再进入 `hkipo-website/`

3. **好处**
   - 图片集中管理，方便网站部署
   - 避免多个副本不一致
   - 公网访问时图片路径统一

### 2026-03-29 12:18 - 目录结构优化
1. **合并重复文件**
   - 删除了 `reports/subscription_strategy.html`（新版本）
   - 保留了 `prospectus-analyzer/reports/subscription_strategy.html`（旧版本）
   - 合并时保留新版本的返回按钮样式

2. **统一图片位置**
   - 将 `lottery_probability_curves.png` 从 `reports/` 移动到 `prospectus-analyzer/reports/`
   - HTML文件现在使用同目录的图片：`src="lottery_probability_curves.png"`

3. **优化目录结构**
   - 明确 `prospectus-analyzer/reports/` 为主要报告输出目录
   - 废弃 `reports/` 目录，仅保留历史文件

4. **修复中文乱码**
   - 修改 `lottery_probability_analysis.py` 脚本
   - 注释掉 `plt.style.use('seaborn-v0_8-darkgrid')` 避免字体乱码
   - 所有图表标签改为英文避免Unicode问题

## 使用指南

### 生成申购策略报告
```bash
# 1. 运行单账户中签概率分析
cd prospectus-analyzer/scripts
python lottery_probability_analysis.py

# 2. 运行5账户分散申购分析
python multi_account_analysis.py

# 3. 输出文件位置
# - 单账户曲线图：hkipo-website/lottery_probability_curves.png
# - 单账户报告：hkipo-website/subscription_strategy.html
# - 5账户对比图：hkipo-website/multi_account_comparison.png ✅（2026-03-29新增）
# - 5账户报告：hkipo-website/multi_account_strategy.html ✅（2026-03-29新增）

# 4. 查看报告
# 在IDE中打开HTML文件，或启动本地服务器访问
```
```bash
# 1. 运行中签概率分析脚本
cd prospectus-analyzer/scripts
python lottery_probability_analysis.py

# 2. 输出文件位置
# - 图片：prospectus-analyzer/reports/lottery_probability_curves.png
# - 报告：prospectus-analyzer/reports/subscription_strategy.html（已存在）

# 3. 查看报告
# 在IDE中打开：prospectus-analyzer/reports/subscription_strategy.html
```

### 报告链接结构
- HTML报告中的图片链接到：`../../hkipo-website/lottery_probability_curves.png`
- HTML报告中的返回按钮链接到：`../../hkipo-website/index.html`
- 从 `prospectus-analyzer/reports/` 返回两级到 `hk-ipo/`，再进入 `hkipo-website/`

## 技术要点

### matplotlib中文字体配置
```python
# lottery_probability_analysis.py
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False
# 避免：plt.style.use('seaborn-v0_8-darkgrid')  # 可能导致中文乱码
```

### 图表标签英文化
- X轴：`Lots Applied`（申购手数）
- Y轴：`Winning Probability`（中签概率）
- 标注：`Optimal X lots`（推荐X手）
- 目标线：`Target 90%`（目标90%）

## 维护建议

1. **报告输出统一路径**
   - 所有新生成的报告统一输出到 `prospectus-analyzer/reports/`
   - 避免在根目录 `reports/` 创建新报告

2. **图片文件管理**
   - 曲线图统一生成到 `hkipo-website/` 目录
   - HTML报告使用相对路径引用：`../../hkipo-website/lottery_probability_curves.png`
   - 避免多个副本，方便网站部署

3. **脚本修改**
   - 修改脚本输出路径时，同步更新此文档
   - 生成报告的脚本应在 `prospectus-analyzer/scripts/` 目录

4. **返回按钮**
   - 所有报告HTML文件都应包含返回主页按钮
   - 批量添加按钮工具：`scripts/add_back_button.py`
