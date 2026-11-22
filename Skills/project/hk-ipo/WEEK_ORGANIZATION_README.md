# 港股打新 - 按周组织数据使用指南

## 📚 目录

- [快速开始](#快速开始)
- [工作流程](#工作流程)
- [脚本说明](#脚本说明)
- [常见问题](#常见问题)

## 🚀 快速开始

### 1. 初始化新周

#### Windows
```powershell
cd .workbuddy\skills\hk-ipo\scripts
python init_new_week.py 13
# 或使用批处理
week_workflow.bat init 13
```

#### Linux/Mac
```bash
cd .workbuddy/skills/hk-ipo/scripts
python3 init_new_week.py 13
# 或使用脚本
./week_workflow.sh init 13
```

### 2. 查看当前周次

```bash
# 显示当前周次
python get_current_week.py

# 查看详细信息
python get_current_week.py --info

# 列出所有周次
python get_current_week.py --list
```

### 3. 下载招股书

将招股书下载到 `prospectus-downloader/doc/2026Week13/` 目录。

### 4. 批量分析

```bash
cd prospectus-analyzer
python scripts/batch_analyze.py ../prospectus-downloader/doc/2026Week13 week13
```

### 5. 生成申购策略

```bash
python scripts/generate_strategies.py week13
```

### 6. 生成HTML报告

```bash
python scripts/generate_reports.py week13
```

### 7. 更新最新周

```bash
cd ../scripts
python update_latest_week.py 13
```

这会自动：
- 将 Week13 的报告复制到 `reports/latest/`
- 更新 `reports/latest_week.json`
- 复制到 `hkipo-website/` 目录

### 8. 启动网站

```bash
cd ../../hkipo-website
python -m http.server 8000
```

访问 http://localhost:8000

## 📋 工作流程

### 完整工作流程图

```
1. 初始化新周
   └─> init_new_week.py 13

2. 下载招股书（手动或自动）
   └─> prospectus-downloader/doc/2026Week13/*.pdf

3. 批量分析招股书
   └─> batch_analyze.py 2026Week13 week13
       └─> data/weeks/week13/*.json

4. 生成申购策略
   └─> generate_strategies.py week13
       └─> data/weeks/week13/strategies.json

5. 生成HTML报告
   └─> generate_reports.py week13
       └─> reports/weeks/week13/*.html

6. 更新最新周
   └─> update_latest_week.py 13
       ├─> reports/latest/*.html
       ├─> reports/latest_week.json
       └─> hkipo-website/*.html

7. 启动网站
   └─> python -m http.server 8000
       └─> http://localhost:8000
```

## 🛠️ 脚本说明

### init_new_week.py

初始化新周的目录结构。

**用法：**
```bash
python init_new_week.py [周次]
```

**参数：**
- `周次`：周次数字（例如：13），如果不指定则自动使用下一周

**功能：**
- 创建目录结构
- 生成配置文件模板
- 创建 README 文件

**输出目录：**
- `prospectus-analyzer/data/weeks/week13/`
- `prospectus-downloader/doc/2026Week13/`
- `reports/weeks/week13/`

### get_current_week.py

获取当前周次信息。

**用法：**
```bash
# 显示当前周次
python get_current_week.py

# 显示详细信息
python get_current_week.py --info

# 列出所有周次
python get_current_week.py --list
```

**返回信息：**
- 周次数字
- 数据目录路径
- 招股书目录路径
- 报告目录路径

### update_latest_week.py

更新最新周的报告。

**用法：**
```bash
python update_latest_week.py <周次>
```

**参数：**
- `周次`：周次数字（例如：13）

**功能：**
- 复制指定周的报告到 `latest/` 目录
- 更新 `latest_week.json` 配置文件
- 复制报告到网站目录

### week_workflow.bat / week_workflow.sh

工作流包装脚本，提供统一的命令接口。

**用法（Windows）：**
```powershell
week_workflow.bat init 13
week_workflow.bat current
week_workflow.bat list
week_workflow.bat update 13
week_workflow.bat info
```

**用法（Linux/Mac）：**
```bash
./week_workflow.sh init 13
./week_workflow.sh current
./week_workflow.sh list
./week_workflow.sh update 13
./week_workflow.sh info
```

## 📁 目录结构详解

### 按周组织后的目录结构

```
hk-ipo/
├── prospectus-analyzer/
│   └── data/
│       └── weeks/
│           ├── week12/
│           │   ├── config.json           # 周次配置
│           │   ├── stocks.json           # 股票列表
│           │   ├── margin.json           # 孖展数据
│           │   ├── broker_valuations.json # 券商估值
│           │   └── strategies.json       # 申购策略
│           └── week13/
│               └── ...
├── prospectus-downloader/
│   └── doc/
│       ├── 2026Week12/
│       │   └── *.pdf                    # 招股书PDF
│       └── 2026Week13/
│           └── ...
└── reports/
    ├── weeks/
    │   ├── week12/
    │   │   ├── financial_valuation.html
    │   │   ├── subscription_strategy.html
    │   │   ├── multi_account_strategy.html
    │   │   └── README.md
    │   └── week13/
    └── latest/
        ├── latest_week.json             # 当前周配置
        ├── financial_valuation.html
        ├── subscription_strategy.html
        └── multi_account_strategy.html
```

### 网站目录结构

```
hkipo-website/
├── index.html                          # 主页
├── latest_week.json                    # 当前周配置
├── current_week.js                     # 周次动态加载脚本
├── financial_valuation.html            # 财务估值分析（从 latest/ 复制）
├── subscription_strategy.html          # 单账户申购策略（从 latest/ 复制）
├── multi_account_strategy.html        # 5账户申购策略（从 latest/ 复制）
└── ...
```

## 💡 最佳实践

### 1. 命次命名规范

- 周次目录：`week13`（小写）
- 年份+周次：`2026Week13`（招股书目录）
- 统一使用两位数：`week13` 而不是 `week13`

### 2. 配置文件管理

- 每个周次都有独立的 `config.json`
- `latest_week.json` 记录当前最新周次
- 所有脚本优先读取 `latest_week.json`

### 3. 报告更新流程

1. 先生成周次报告到 `reports/weeks/week13/`
2. 测试报告内容是否正确
3. 使用 `update_latest_week.py 13` 更新最新周
4. 检查网站是否正常显示

### 4. 数据备份

- 保留所有历史周次数据
- 可快速回滚到任意周次
- 建议定期备份整个 `reports/weeks/` 目录

## 🔧 网站动态更新

### current_week.js 说明

网站使用 `current_week.js` 动态加载当前周次信息：

```javascript
// 页面加载完成后自动更新
window.addEventListener('DOMContentLoaded', () => {
    HKIPOWeekInfo.updateWeekDisplay();
});
```

### index.html 集成

在 `index.html` 中添加：

```html
<head>
    <!-- 加载周次脚本 -->
    <script src="current_week.js"></script>
</head>

<body>
    <!-- 显示当前周次 -->
    <div class="current-week-badge">
        <span class="week-label">当前分析</span>
        <span class="current-week-display">加载中...</span>
    </div>
</body>
```

### 自动显示当前周次

页面会自动：
1. 读取 `latest_week.json`
2. 更新所有 `.current-week-display` 元素
3. 显示当前周次信息

## ❓ 常见问题

### Q1: 如何切换回以前的周次？

```bash
# 切换到 Week12
python update_latest_week.py 12
```

### Q2: 如何删除某个周次的数据？

```bash
# 删除 Week13 数据（谨慎操作）
rm -rf reports/weeks/week13
rm -rf data/weeks/week13
rm -rf doc/2026Week13
```

### Q3: 如何重置到空状态？

```bash
# 清空 latest 目录
rm -rf reports/latest/*
rm reports/latest_week.json

# 重新初始化
python init_new_week.py 13
```

### Q4: 网站显示周次不正确？

检查以下内容：
1. `hkipo-website/latest_week.json` 是否存在
2. `reports/latest_week.json` 是否已更新
3. 浏览器缓存是否清除

### Q5: 如何自定义周次命名？

修改 `init_new_week.py` 中的周次生成逻辑：
```python
# 自定义周次命名
week_name = f"custom_week_{week_number}"
```

## 📊 示例：从 Week12 迁移到 Week13

### 步骤1：初始化 Week13
```bash
cd .workbuddy/skills/hk-ipo/scripts
python init_new_week.py 13
```

### 步骤2：下载招股书
```bash
cd ../prospectus-downloader/doc/2026Week13
# 手动下载或使用自动下载脚本
```

### 步骤3：批量分析
```bash
cd ../../prospectus-analyzer
python scripts/batch_analyze.py ../prospectus-downloader/doc/2026Week13 week13
```

### 步骤4：生成报告
```bash
python scripts/generate_reports.py week13
```

### 步骤5：更新最新周
```bash
cd ../scripts
python update_latest_week.py 13
```

### 步骤6：验证网站
```bash
cd ../../hkipo-website
python -m http.server 8000
```

访问 http://localhost:8000，确认显示为 Week13。

## 🎯 下一步

1. 测试新周次流程
2. 根据需要调整脚本
3. 自动化下载招股书
4. 集成定时任务自动更新

---

**文档版本**：v1.0
**最后更新**：2026-03-29
**维护者**：WorkBuddy AI
