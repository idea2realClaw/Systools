#!/usr/bin/env python3
"""
更新最新周脚本
将指定周的报告复制到 latest 目录和网站目录
"""

import shutil
import json
from pathlib import Path
from datetime import datetime
import argparse


def update_latest_week(week_number, workspace_path=None):
    """将指定周的报告复制到 latest 目录"""
    if workspace_path:
        base_dir = Path(workspace_path) / ".workbuddy" / "skills" / "hk-ipo"
    else:
        base_dir = Path(__file__).parent.parent
    
    reports_dir = base_dir / "reports"
    week_dir = reports_dir / "weeks" / f"week{week_number}"
    latest_dir = reports_dir / "latest"
    website_dir = base_dir.parent.parent / "hkipo-website"
    
    # 检查周目录是否存在
    if not week_dir.exists():
        print(f"❌ 错误：周目录不存在: {week_dir}")
        return False
    
    # 清空 latest 目录
    if latest_dir.exists():
        shutil.rmtree(latest_dir)
    latest_dir.mkdir(exist_ok=True)
    print(f"✅ 清空 latest 目录")
    
    # 复制报告文件
    report_files = []
    for pattern in ["*.html", "*.png"]:
        report_files.extend(week_dir.glob(pattern))
    
    for file in report_files:
        shutil.copy2(file, latest_dir / file.name)
        print(f"✅ 复制报告: {file.name}")
    
    # 更新配置文件
    config = {
        "week": f"week{week_number}",
        "week_number": week_number,
        "date": datetime.now().strftime("%Y-%m-%d"),
        "updated_at": datetime.now().isoformat()
    }
    
    config_file = reports_dir / "latest_week.json"
    with open(config_file, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    print(f"✅ 更新配置文件: latest_week.json")
    
    # 复制到网站目录
    website_html_files = [
        "financial_valuation.html",
        "subscription_strategy.html", 
        "multi_account_strategy.html",
        "summary.html"
    ]
    
    for html_file in website_html_files:
        src = latest_dir / html_file
        if src.exists():
            dst = website_dir / html_file
            shutil.copy2(src, dst)
            print(f"✅ 复制到网站: {html_file}")
    
    print(f"\n🎉 成功更新到 Week{week_number}")
    print(f"📊 最新报告目录: {latest_dir}")
    print(f"🌐 网站目录: {website_dir}")
    
    return True


def main():
    parser = argparse.ArgumentParser(description="更新最新周报告")
    parser.add_argument("week", type=int, help="周次数字 (例如: 13)")
    parser.add_argument("--workspace", type=str, help="工作空间路径 (可选)")
    
    args = parser.parse_args()
    
    print(f"📦 开始更新到 Week{args.week}")
    print(f"⏰ 时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("-" * 50)
    
    success = update_latest_week(args.week, args.workspace)
    
    if not success:
        exit(1)


if __name__ == "__main__":
    main()
