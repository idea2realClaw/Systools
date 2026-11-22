#!/usr/bin/env python3
"""
获取当前周次
从配置文件读取或自动计算
"""

import json
from pathlib import Path
from datetime import datetime
import argparse


def get_current_week(workspace_path=None):
    """获取当前周次"""
    if workspace_path:
        base_dir = Path(workspace_path) / ".workbuddy" / "skills" / "hk-ipo"
    else:
        base_dir = Path(__file__).parent.parent
    
    # 方式1：读取配置文件（优先）
    config_file = base_dir / "reports" / "latest_week.json"
    if config_file.exists():
        with open(config_file, encoding="utf-8") as f:
            config = json.load(f)
            return config["week_number"]
    
    # 方式2：检查 latest 目录
    latest_dir = base_dir / "reports" / "latest"
    if latest_dir.exists():
        # 从 latest 目录推断周次
        weeks_dir = base_dir / "reports" / "weeks"
        if weeks_dir.exists():
            week_dirs = [d for d in weeks_dir.iterdir() if d.is_dir() and d.name.startswith("week")]
            if week_dirs:
                # 提取周次数字并排序
                week_numbers = []
                for d in week_dirs:
                    try:
                        num = int(d.name.replace("week", ""))
                        week_numbers.append(num)
                    except ValueError:
                        pass
                
                if week_numbers:
                    return max(week_numbers)
    
    # 方式3：自动计算（基于ISO周）
    today = datetime.now()
    iso_week = today.isocalendar()[1]
    return iso_week


def get_week_info(workspace_path=None):
    """获取当前周次的完整信息"""
    if workspace_path:
        base_dir = Path(workspace_path) / ".workbuddy" / "skills" / "hk-ipo"
    else:
        base_dir = Path(__file__).parent.parent
    
    week_number = get_current_week(workspace_path)
    
    info = {
        "week_number": week_number,
        "week_name": f"week{week_number}",
        "data_dir": base_dir / "prospectus-analyzer" / "data" / "weeks" / f"week{week_number}",
        "docs_dir": base_dir / "prospectus-downloader" / "doc" / f"2026Week{week_number}",
        "reports_dir": base_dir / "reports" / "weeks" / f"week{week_number}",
        "latest_dir": base_dir / "reports" / "latest",
        "exists": True
    }
    
    # 检查目录是否存在
    for key in ["data_dir", "docs_dir", "reports_dir"]:
        if not info[key].exists():
            info["exists"] = False
            break
    
    return info


def list_all_weeks(workspace_path=None):
    """列出所有周次"""
    if workspace_path:
        base_dir = Path(workspace_path) / ".workbuddy" / "skills" / "hk-ipo"
    else:
        base_dir = Path(__file__).parent.parent
    
    weeks_dir = base_dir / "reports" / "weeks"
    
    if not weeks_dir.exists():
        return []
    
    weeks = []
    for d in sorted(weeks_dir.iterdir()):
        if d.is_dir() and d.name.startswith("week"):
            try:
                num = int(d.name.replace("week", ""))
                weeks.append({
                    "week_number": num,
                    "week_name": d.name,
                    "path": str(d)
                })
            except ValueError:
                pass
    
    return weeks


def main():
    parser = argparse.ArgumentParser(description="获取当前周次信息")
    parser.add_argument("--workspace", type=str, help="工作空间路径 (可选)")
    parser.add_argument("--list", "-l", action="store_true", help="列出所有周次")
    parser.add_argument("--info", "-i", action="store_true", help="显示详细信息")
    
    args = parser.parse_args()
    
    if args.list:
        weeks = list_all_weeks(args.workspace)
        print(f"📊 所有周次 (共 {len(weeks)} 周):")
        for week in weeks:
            print(f"  • Week {week['week_number']:2d} - {week['path']}")
        
        if weeks:
            latest = weeks[-1]
            print(f"\n✅ 最新周次: Week {latest['week_number']}")
        return
    
    if args.info:
        info = get_week_info(args.workspace)
        print(f"📊 当前周次信息:")
        print(f"  周次: Week {info['week_number']}")
        print(f"  名称: {info['week_name']}")
        print(f"  数据目录: {info['data_dir']}")
        print(f"  招股书目录: {info['docs_dir']}")
        print(f"  报告目录: {info['reports_dir']}")
        print(f"  最新目录: {info['latest_dir']}")
        print(f"  目录存在: {'✅' if info['exists'] else '❌'}")
        return
    
    # 默认：只显示周次
    week = get_current_week(args.workspace)
    print(f"week{week}")


if __name__ == "__main__":
    main()
