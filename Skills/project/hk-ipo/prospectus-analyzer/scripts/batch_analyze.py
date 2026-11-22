"""
批量分析所有港股IPO招股书，并使用券商估值
"""

import sys
import json
import os
import subprocess
from datetime import datetime

# 券商估值配置
BROKER_VALUATIONS = {
    "03625_傅里葉_招股书.pdf": {"low": 45.0, "high": 55.0},
    "00664_銅師傅_招股书.pdf": {"low": 60.0, "high": 75.0},
    "01021_華沿機器人_招股书.pdf": {"low": 0.85, "high": 1.05},
    "02526_德適-Ｂ_招股书.pdf": {"low": 100.0, "high": 130.0},
    "02726_瀚天天成_招股书.pdf": {"low": 2.5, "high": 3.5},
    "06636_極視角_招股书.pdf": {"low": 0.85, "high": 1.10},
}

def analyze_all(pdf_dir):
    """批量分析所有招股书"""
    
    print("=" * 80)
    print("港股IPO招股书批量分析工具 v4.0")
    print("=" * 80)
    print(f"📅 批量分析时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80)
    print()
    
    results = []
    
    # 遍历所有PDF文件
    for filename in sorted(os.listdir(pdf_dir)):
        if not filename.endswith('.pdf'):
            continue
        
        pdf_path = os.path.join(pdf_dir, filename)
        
        # 获取券商估值
        broker_val = BROKER_VALUATIONS.get(filename)
        if not broker_val:
            print(f"⚠️  跳过（无券商估值配置）: {filename}")
            continue
        
        print(f"\n{'='*80}")
        print(f"正在分析: {filename}")
        print(f"券商估值: {broker_val['low']:.2f} - {broker_val['high']:.2f} 港元")
        print(f"{'='*80}")
        
        # 调用分析脚本
        cmd = [
            sys.executable,
            "-X", "utf8",
            "analyze_prospectus_v4.py",
            pdf_path,
            f"{broker_val['low']},{broker_val['high']}"
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=os.path.dirname(__file__),
                timeout=60
            )
            
            if result.returncode == 0:
                print(f"✅ 分析完成: {filename}")
                results.append({
                    "filename": filename,
                    "status": "success",
                    "valuation": broker_val
                })
            else:
                print(f"❌ 分析失败: {filename}")
                print(f"错误: {result.stderr}")
                results.append({
                    "filename": filename,
                    "status": "failed",
                    "error": result.stderr
                })
        except Exception as e:
            print(f"❌ 异常: {filename} - {e}")
            results.append({
                "filename": filename,
                "status": "error",
                "error": str(e)
            })
    
    # 生成汇总报告
    generate_summary_report(results)
    
    print("\n" + "=" * 80)
    print("✅ 批量分析完成！")
    print("=" * 80)
    print(f"📊 成功: {len([r for r in results if r['status'] == 'success'])}")
    print(f"❌ 失败: {len([r for r in results if r['status'] != 'success'])}")
    print("=" * 80)
    
    return results

def generate_summary_report(results):
    """生成汇总报告"""
    
    report_dir = os.path.join(os.path.dirname(__file__), "..", "reports")
    os.makedirs(report_dir, exist_ok=True)
    
    date_str = datetime.now().strftime("%Y%m%d")
    report_path = os.path.join(report_dir, f"汇总报告_情绪价值分析_{date_str}.md")
    
    report = f"""# 港股IPO招股书情绪价值分析汇总报告

**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---

## 📊 分析概览

| 股票 | 分析状态 | 券商估值范围 |
|------|----------|---------------|
"""
    
    for r in results:
        if r['status'] == 'success':
            valuation = r.get('valuation', {})
            report += f"| {r['filename'].replace('_招股书.pdf', '')} | ✅ 成功 | {valuation['low']:.2f} - {valuation['high']:.2f} 港元 |\n"
        else:
            report += f"| {r['filename'].replace('_招股书.pdf', '')} | ❌ 失败 | N/A |\n"
    
    report += f"""

## 📋 详细报告

每个股票的详细报告可以在 `reports/` 目录下找到，文件名格式为：
`<股票代码>_valuation_YYYYMMDD.md`

## 💰 情绪价值计算公式

```
情绪价值 = (发行价 / 内在估值) - 1
```

### 情绪价值解读

- **> +20%**: 🔥 情绪过热，风险较高
- **+10% ~ +20%**: 🚀 情绪高涨，热门股票
- **0 ~ +10%**: ⚖️ 情绪平稳，正常估值
- **-10% ~ 0**: 📉 情绪偏冷，可能被低估
- **< -10%**: ❄️ 情绪低迷，价值洼地

---

*报告由港股IPO招股书批量分析工具 v4.0 自动生成*
"""
    
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"✅ 汇总报告已保存: {report_path}")

def main():
    if len(sys.argv) < 2:
        print("用法: python batch_analyze.py <PDF目录>")
        sys.exit(1)
    
    pdf_dir = sys.argv[1]
    
    if not os.path.isdir(pdf_dir):
        print(f"❌ 目录不存在: {pdf_dir}")
        sys.exit(1)
    
    analyze_all(pdf_dir)

if __name__ == "__main__":
    main()
