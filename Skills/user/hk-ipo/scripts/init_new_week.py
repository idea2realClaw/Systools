#!/usr/bin/env python3
"""
初始化新周脚本
创建新周的目录结构和配置文件模板
"""

import os
import json
from pathlib import Path
from datetime import datetime
import argparse


def init_new_week(week_number, workspace_path=None):
    """初始化新周的目录结构"""
    if workspace_path:
        base_dir = Path(workspace_path) / ".workbuddy" / "skills" / "hk-ipo"
    else:
        base_dir = Path(__file__).parent.parent
    
    # 定义需要创建的目录
    dirs = {
        "data": base_dir / "prospectus-analyzer" / "data" / "weeks" / f"week{week_number}",
        "docs": base_dir / "prospectus-downloader" / "doc" / f"2026Week{week_number}",
        "reports": base_dir / "reports" / "weeks" / f"week{week_number}"
    }
    
    # 创建目录
    print("📁 创建目录结构:")
    for name, dir_path in dirs.items():
        dir_path.mkdir(parents=True, exist_ok=True)
        print(f"  ✅ {name}: {dir_path.relative_to(base_dir)}")
    
    # 创建配置文件模板
    config_template = {
        "week": f"week{week_number}",
        "week_number": week_number,
        "year": 2026,
        "stocks": [],
        "created_at": datetime.now().isoformat(),
        "status": "initialized"
    }
    
    config_file = dirs["data"] / "config.json"
    with open(config_file, "w", encoding="utf-8") as f:
        json.dump(config_template, f, indent=2, ensure_ascii=False)
    print(f"  ✅ 配置文件: {config_file.relative_to(base_dir)}")
    
    # 创建空的模板文件
    template_files = {
        "stocks.json": {"stocks": []},
        "margin.json": {"margin_data": []},
        "broker_valuations.json": {"valuations": {}},
        "lottery_prob.json": {"probabilities": {}},
        "strategies.json": {
            "single_account": {},
            "multi_account": {}
        }
    }
    
    print("  📝 创建模板文件:")
    for filename, template in template_files.items():
        file_path = dirs["data"] / filename
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(template, f, indent=2, ensure_ascii=False)
        print(f"    ✅ {filename}")
    
    # 创建 README 文件
    readme_content = f"""# Week {week_number} 港股IPO分析

## 📊 股票列表

- (待添加)

## 📈 分析数据

- 招股书下载目录: `prospectus-downloader/doc/2026Week{week_number}/`
- 数据配置目录: `prospectus-analyzer/data/weeks/week{week_number}/`
- 分析报告目录: `reports/weeks/week{week_number}/`

## 🎯 分析步骤

1. 下载招股书到 `prospectus-downloader/doc/2026Week{week_number}/`
2. 运行批量分析: `python scripts/batch_analyze.py ../prospectus-downloader/doc/2026Week{week_number} week{week_number}`
3. 生成申购策略
4. 生成HTML报告
5. 更新最新周: `python scripts/update_latest_week.py {week_number}`

## 📅 时间线

- 创建时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- 更新时间: (待更新)

---
生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
    
    readme_file = dirs["reports"] / "README.md"
    with open(readme_file, "w", encoding="utf-8") as f:
        f.write(readme_content)
    print(f"  ✅ README.md")
    
    print(f"\n🎉 Week{week_number} 初始化完成!")
    print(f"📁 数据目录: {dirs['data']}")
    print(f"📄 招股书目录: {dirs['docs']}")
    print(f"📊 报告目录: {dirs['reports']}")
    
    return True


def main():
    parser = argparse.ArgumentParser(description="初始化新周目录结构")
    parser.add_argument("week", type=int, nargs="?", help="周次数字 (例如: 13, 默认为下一周)")
    parser.add_argument("--workspace", type=str, help="工作空间路径 (可选)")
    
    args = parser.parse_args()
    
    # 如果没有指定周次，自动计算下一周
    if args.week is None:
        # 读取最新周配置
        config_file = Path(__file__).parent.parent / "reports" / "latest_week.json"
        if config_file.exists():
            with open(config_file) as f:
                config = json.load(f)
                args.week = config["week_number"] + 1
        else:
            args.week = 13  # 默认为 Week13
    
    print(f"🚀 初始化 Week{args.week}")
    print(f"⏰ 时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("-" * 50)
    
    success = init_new_week(args.week, args.workspace)
    
    if not success:
        exit(1)


if __name__ == "__main__":
    main()
