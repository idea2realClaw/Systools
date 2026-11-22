#!/usr/bin/env python3
"""
港股打新 - 快速启动新周分析
一键初始化新周、下载招股书、分析、生成报告、更新网站
"""

import os
import sys
import json
import subprocess
from pathlib import Path
from datetime import datetime


class WeekWorkflow:
    def __init__(self, workspace_path=None):
        if workspace_path:
            self.base_dir = Path(workspace_path) / ".workbuddy" / "skills" / "hk-ipo"
        else:
            self.base_dir = Path(__file__).parent.parent
        
        self.week_number = None
        self.week_name = None
    
    def print_section(self, title):
        """打印区块标题"""
        print(f"\n{'='*60}")
        print(f"📋 {title}")
        print('='*60)
    
    def print_success(self, message):
        """打印成功信息"""
        print(f"✅ {message}")
    
    def print_info(self, message):
        """打印提示信息"""
        print(f"ℹ️  {message}")
    
    def print_warning(self, message):
        """打印警告信息"""
        print(f"⚠️  {message}")
    
    def print_error(self, message):
        """打印错误信息"""
        print(f"❌ {message}")
    
    def get_current_week(self):
        """获取当前周次"""
        config_file = self.base_dir / "reports" / "latest_week.json"
        if config_file.exists():
            with open(config_file, encoding="utf-8") as f:
                config = json.load(f)
                return config["week_number"]
        return 12  # 默认 Week12
    
    def init_week(self, week_number):
        """初始化新周"""
        self.print_section(f"初始化 Week{week_number}")
        
        script_path = self.base_dir / "scripts" / "init_new_week.py"
        result = subprocess.run(
            [sys.executable, str(script_path), str(week_number)],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            self.print_success(f"Week{week_number} 初始化完成")
            self.week_number = week_number
            self.week_name = f"week{week_number}"
            return True
        else:
            self.print_error(f"初始化失败: {result.stderr}")
            return False
    
    def download_prospectuses(self, stocks):
        """下载招股书"""
        self.print_section("下载招股书")
        
        download_dir = self.base_dir / "prospectus-downloader" / "doc" / f"2026Week{self.week_number}"
        self.print_info(f"目标目录: {download_dir}")
        
        if not stocks:
            self.print_warning("未提供股票列表，跳过自动下载")
            self.print_info("请手动将招股书PDF文件下载到以下目录:")
            self.print_info(f"  {download_dir}")
            return True
        
        self.print_info(f"准备下载 {len(stocks)} 只股票的招股书...")
        
        # 这里可以集成自动下载逻辑
        # 目前先提示手动下载
        for stock in stocks:
            self.print_info(f"  - {stock['name']} ({stock['code']})")
        
        self.print_warning("请手动下载招股书到指定目录")
        return True
    
    def analyze_prospectuses(self):
        """分析招股书"""
        self.print_section("分析招股书")
        
        script_path = self.base_dir / "prospectus-analyzer" / "scripts" / "batch_analyze.py"
        doc_dir = self.base_dir / "prospectus-downloader" / "doc" / f"2026Week{self.week_number}"
        
        if not doc_dir.exists():
            self.print_warning(f"招股书目录不存在: {doc_dir}")
            self.print_info("请先下载招股书")
            return False
        
        self.print_info(f"开始分析招股书...")
        self.print_info(f"  目录: {doc_dir}")
        
        result = subprocess.run(
            [sys.executable, str(script_path), str(doc_dir), self.week_name],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            self.print_success("招股书分析完成")
            return True
        else:
            self.print_error(f"分析失败: {result.stderr}")
            return False
    
    def generate_strategies(self):
        """生成申购策略"""
        self.print_section("生成申购策略")
        
        script_path = self.base_dir / "prospectus-analyzer" / "scripts" / "generate_strategies.py"
        
        if not script_path.exists():
            self.print_warning("策略生成脚本不存在，跳过")
            return True
        
        self.print_info("生成申购策略...")
        
        result = subprocess.run(
            [sys.executable, str(script_path), self.week_name],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            self.print_success("申购策略生成完成")
            return True
        else:
            self.print_warning(f"策略生成失败（可忽略）: {result.stderr}")
            return True  # 策略生成失败不阻塞流程
    
    def generate_reports(self):
        """生成HTML报告"""
        self.print_section("生成HTML报告")
        
        report_dir = self.base_dir / "prospectus-analyzer" / "scripts" / "generate_reports.py"
        
        if not report_dir.exists():
            self.print_warning("报告生成脚本不存在，跳过")
            return True
        
        self.print_info("生成HTML报告...")
        
        result = subprocess.run(
            [sys.executable, str(report_dir), self.week_name],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            self.print_success("HTML报告生成完成")
            return True
        else:
            self.print_warning(f"报告生成失败（可忽略）: {result.stderr}")
            return True  # 报告生成失败不阻塞流程
    
    def update_latest_week(self):
        """更新最新周"""
        self.print_section("更新最新周")
        
        script_path = self.base_dir / "scripts" / "update_latest_week.py"
        
        result = subprocess.run(
            [sys.executable, str(script_path), str(self.week_number)],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            self.print_success(f"已更新到 Week{self.week_number}")
            return True
        else:
            self.print_error(f"更新失败: {result.stderr}")
            return False
    
    def start_website(self):
        """启动网站"""
        self.print_section("启动网站")
        
        website_dir = self.base_dir.parent.parent / "hkipo-website"
        
        if not website_dir.exists():
            self.print_error(f"网站目录不存在: {website_dir}")
            return False
        
        self.print_success(f"网站目录: {website_dir}")
        self.print_info("启动命令:")
        self.print_info(f"  cd {website_dir}")
        self.print_info(f"  python -m http.server 8000")
        self.print_info(f"\n访问地址: http://localhost:8000")
        
        return True
    
    def run_full_workflow(self, week_number=None, stocks=None):
        """运行完整工作流"""
        self.print_section("港股打新 - 新周分析工作流")
        self.print_info(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # 确定周次
        if week_number is None:
            week_number = self.get_current_week() + 1
        
        # 步骤1：初始化
        if not self.init_week(week_number):
            return False
        
        # 步骤2：下载招股书
        if not self.download_prospectuses(stocks):
            self.print_warning("下载招股书步骤失败，继续其他步骤")
        
        # 步骤3：分析招股书
        if not self.analyze_prospectuses():
            return False
        
        # 步骤4：生成策略
        self.generate_strategies()
        
        # 步骤5：生成报告
        self.generate_reports()
        
        # 步骤6：更新最新周
        if not self.update_latest_week():
            return False
        
        # 步骤7：启动网站
        self.start_website()
        
        # 完成
        self.print_section("完成")
        self.print_success(f"✨ Week{self.week_number} 分析流程完成!")
        self.print_info(f"结束时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        self.print_info(f"\n下一步:")
        self.print_info(f"  1. 手动下载招股书到: prospectus-downloader/doc/2026Week{self.week_number}/")
        self.print_info(f"  2. 运行分析: python scripts/batch_analyze.py doc/2026Week{self.week_number} {self.week_name}")
        self.print_info(f"  3. 启动网站: cd hkipo-website && python -m http.server 8000")
        
        return True


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="港股打新 - 快速启动新周分析")
    parser.add_argument("--week", "-w", type=int, help="周次数字 (默认为下一周)")
    parser.add_argument("--workspace", type=str, help="工作空间路径 (可选)")
    
    args = parser.parse_args()
    
    workflow = WeekWorkflow(args.workspace)
    workflow.run_full_workflow(args.week)


if __name__ == "__main__":
    main()
