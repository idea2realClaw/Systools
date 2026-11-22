# 港股打新数据组织优化方案

## 📊 当前问题

1. **招股书下载**：已按周组织 (`prospectus-downloader/doc/2026Week12/`)
2. **分析报告**：按周生成 (`reports/港股打新分析报告_Week12_*.html`)
3. **网站展示**：硬编码为 `week12.html`，每周需要手动更新

## 🎯 优化目标

1. **数据存储**：统一按 `WeekN` 格式组织
2. **网站展示**：自动使用最新一周的数据
3. **脚本生成**：自动命名和管理周次

## 📁 推荐目录结构

### 1. 招股书下载目录（保持不变）
```
prospectus-downloader/doc/
├── 2026Week12/
│   ├── 03625_傅里葉_招股书.pdf
│   ├── 03616_極視角_招股书.pdf
│   └── ...
├── 2026Week13/
└── ...
```

### 2. 数据配置目录（新增）
```
prospectus-analyzer/data/
├── weeks/                    # 按周存储配置
│   ├── week12/               # Week12 数据
│   │   ├── stocks.json       # 股票列表（代码、名称、发行价等）
│   │   ├── margin.json       # 孖展数据
│   │   ├── broker_valuations.json  # 券商估值
│   │   └── lottery_prob.json       # 中签概率数据
│   └── week13/
│       └── ...
└── latest_week.json          # 符号链接或配置，指向最新周次
```

### 3. 分析报告目录（重组）
```
reports/
├── weeks/                    # 按周存储报告
│   ├── week12/
│   │   ├── financial_valuation.html    # 财务估值分析
│   │   ├── subscription_strategy.html # 单账户申购策略
│   │   ├── multi_account_strategy.html # 5账户申购策略
│   │   ├── emotion_analysis.html       # 情绪价值分析
│   │   └── summary.html                # 周汇总报告
│   └── week13/
│       └── ...
└── latest/                   # 最新周报告（复制或符号链接）
    ├── financial_valuation.html
    ├── subscription_strategy.html
    ├── multi_account_strategy.html
    └── summary.html
```

### 4. 网站目录（简化）
```
hkipo-website/
├── index.html                # 主页
├── financial_valuation.html  # 财务估值分析（从 latest/ 复制）
├── subscription_strategy.html  # 单账户申购策略（从 latest/ 复制）
├── multi_account_strategy.html  # 5账户申购策略（从 latest/ 复制）
└── assets/
    ├── css/
    ├── js/
    └── images/
```

## 🔧 实现方案

### 方案1：符号链接（Linux/macOS推荐）
```bash
# 创建符号链接
cd reports/
ln -s weeks/week12 latest

# 更新到新周
rm latest
ln -s weeks/week13 latest
```

### 方案2：配置文件（Windows推荐）
```json
// reports/latest_week.json
{
  "week": "week13",
  "week_number": 13,
  "date": "2026-03-29"
}
```

### 方案3：脚本自动复制（跨平台）
```python
# scripts/update_latest_week.py
import shutil
import json
from pathlib import Path

def update_latest_week(week_number):
    """将指定周的报告复制到 latest 目录"""
    week_dir = Path(f"reports/weeks/week{week_number}")
    latest_dir = Path("reports/latest")
    
    # 清空 latest 目录
    if latest_dir.exists():
        shutil.rmtree(latest_dir)
    
    # 复制报告
    shutil.copytree(week_dir, latest_dir)
    
    # 更新配置
    with open("reports/latest_week.json", "w") as f:
        json.dump({
            "week": f"week{week_number}",
            "week_number": week_number,
            "date": "2026-03-29"
        }, f, indent=2)
    
    # 复制到网站目录
    website_dir = Path("hkipo-website")
    for file in latest_dir.glob("*.html"):
        shutil.copy(file, website_dir / file.name)
    
    print(f"✅ 已更新到 Week{week_number}")

if __name__ == "__main__":
    update_latest_week(13)
```

## 📋 工作流程

### 新周次操作流程

1. **创建新周目录结构**
   ```bash
   cd prospectus-analyzer/data/weeks
   mkdir week13
   cd ../../../prospectus-downloader/doc
   mkdir 2026Week13
   cd ../../../reports/weeks
   mkdir week13
   ```

2. **下载招股书**
   ```bash
   cd prospectus-downloader
   # 下载招股书到 doc/2026Week13/
   ```

3. **分析招股书**
   ```bash
   cd prospectus-analyzer
   python scripts/batch_analyze.py ../prospectus-downloader/doc/2026Week13 week13
   ```

4. **生成申购策略**
   ```bash
   python scripts/generate_strategies.py week13
   ```

5. **生成HTML报告**
   ```bash
   python scripts/generate_reports.py week13
   ```

6. **更新最新周**
   ```bash
   python scripts/update_latest_week.py 13
   ```

7. **发布到网站**
   ```bash
   # update_latest_week.py 会自动复制到 hkipo-website/
   cd hkipo-website
   python -m http.server 8000
   ```

## 🤖 自动化脚本

### get_current_week.py
```python
from datetime import datetime
import json
from pathlib import Path

def get_current_week():
    """获取当前周次"""
    # 方式1：读取配置文件
    config_path = Path("reports/latest_week.json")
    if config_path.exists():
        with open(config_path) as f:
            config = json.load(f)
            return config["week_number"]
    
    # 方式2：自动计算（基于ISO周）
    today = datetime.now()
    iso_week = today.isocalendar()[1]
    return iso_week

if __name__ == "__main__":
    week = get_current_week()
    print(f"week{week}")
```

### 初始化新周脚本
```python
# scripts/init_new_week.py
import os
import json
from pathlib import Path

def init_new_week(week_number):
    """初始化新周的目录结构"""
    base_dir = Path(__file__).parent.parent
    
    # 创建目录
    dirs = [
        f"prospectus-analyzer/data/weeks/week{week_number}",
        f"prospectus-downloader/doc/2026Week{week_number}",
        f"reports/weeks/week{week_number}"
    ]
    
    for d in dirs:
        Path(base_dir / d).mkdir(parents=True, exist_ok=True)
        print(f"✅ 创建目录: {d}")
    
    # 创建配置文件模板
    config_template = {
        "week": f"week{week_number}",
        "week_number": week_number,
        "stocks": [],
        "created_at": datetime.now().isoformat()
    }
    
    config_file = base_dir / f"prospectus-analyzer/data/weeks/week{week_number}/config.json"
    with open(config_file, "w") as f:
        json.dump(config_template, f, indent=2)
    
    print(f"✅ 创建配置文件: {config_file}")

if __name__ == "__main__":
    import sys
    week = int(sys.argv[1]) if len(sys.argv) > 1 else None
    if not week:
        week = get_current_week()
    init_new_week(week)
```

## 🎨 网站展示优化

### index.html 显示周次
```html
<div class="current-week-badge">
    <span class="week-label">当前分析</span>
    <span class="week-number" id="currentWeek">Week 13</span>
</div>

<script>
// 自动获取当前周次
fetch('/api/current_week')
    .then(r => r.json())
    .then(data => {
        document.getElementById('currentWeek').textContent = `Week ${data.week_number}`;
    });
</script>
```

### 简单的API端点（Python Flask）
```python
# web/api.py
from flask import Flask, jsonify
import json
from pathlib import Path

app = Flask(__name__)

@app.route('/api/current_week')
def current_week():
    config_path = Path("reports/latest_week.json")
    with open(config_path) as f:
        return jsonify(json.load(f))

if __name__ == '__main__':
    app.run(port=5001)
```

## 📊 数据流转图

```
1. 下载招股书
   └─> prospectus-downloader/doc/2026Week13/*.pdf

2. 分析招股书
   └─> prospectus-analyzer/data/weeks/week13/stocks.json
       ├─> broker_valuations.json
       └─> lottery_prob.json

3. 生成申购策略
   └─> prospectus-analyzer/data/weeks/week13/strategies.json
       ├─> single_account.json
       └─> multi_account.json

4. 生成HTML报告
   └─> reports/weeks/week13/*.html
       ├─> financial_valuation.html
       ├─> subscription_strategy.html
       └─> multi_account_strategy.html

5. 更新最新周
   └─> reports/latest/*.html (符号链接或复制)
       └─> reports/latest_week.json

6. 发布到网站
   └─> hkipo-website/*.html (从 latest/ 复制)
```

## ✅ 实施步骤

### 阶段1：重构目录结构（立即执行）
1. 创建 `reports/weeks/` 目录
2. 将现有 Week12 报告移动到 `reports/weeks/week12/`
3. 创建 `reports/latest/` 并复制 Week12 报告

### 阶段2：创建自动化脚本
1. 编写 `update_latest_week.py`
2. 编写 `init_new_week.py`
3. 编写 `get_current_week.py`

### 阶段3：修改现有脚本
1. 修改批量分析脚本，支持周次参数
2. 修改报告生成脚本，输出到指定周目录
3. 修改主页，动态显示当前周次

### 阶段4：测试与验证
1. 用 Week12 数据测试新流程
2. 创建 Week13 测试目录
3. 验证自动更新机制

## 🚀 使用示例

```bash
# 初始化新周
cd .workbuddy/skills/hk-ipo
python scripts/init_new_week.py 13

# 下载招股书（手动或自动）
cd prospectus-downloader
# 下载到 doc/2026Week13/

# 批量分析
cd ../prospectus-analyzer
python scripts/batch_analyze.py ../prospectus-downloader/doc/2026Week13 week13

# 生成报告
python scripts/generate_reports.py week13

# 更新最新周
python scripts/update_latest_week.py 13

# 启动网站
cd ../../hkipo-website
python -m http.server 8000
```

## 📝 注意事项

1. **符号链接**：Windows 需要管理员权限，建议使用配置文件方案
2. **文件命名**：统一使用 `weekN` 格式，而不是 `WeekN`
3. **日期格式**：使用 `2026WeekN` 格式，包含年份
4. **备份**：更新前先备份 `latest/` 目录
5. **回滚**：保留历史周数据，可快速回滚
