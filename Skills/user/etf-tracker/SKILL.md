# ETF Tracker Skill

## 功能说明
追踪 ETF 的**份额规模变化趋势**，数据精确来源于官方（iShares / SEC EDGAR）。

支持计算方式：
- **份额（Shares Outstanding）** = 直接从 iShares 官网获取精确数据
- **总资产（Total Assets）** = 份额 × NAV per share
- **价格** = 从 Yahoo Finance (yfinance) 获取收盘价

## 使用方式

### 追踪 ETF 份额趋势（主命令）
```bash
python scripts/etf_tracker.py track --symbol TLT --days 90
python scripts/etf_tracker.py track --symbol TLT --start 2025-01-01 --end 2026-04-12
```

### 获取单日数据
```bash
python scripts/etf_tracker.py get --symbol TLT --date 2026-04-09
```

### 生成 HTML 报告
```bash
python scripts/etf_tracker.py report --symbol TLT --days 180 --output tlt_report.html
```

### 支持的 ETF
目前支持以下 iShares ETF（带 PRODUCTID）：
- **TLT** - iShares 20+ Year Treasury Bond ETF (239454)
- **IEF** - iShares 7-10 Year Treasury Bond ETF (239456)
- **SHY** - iShares 1-3 Year Treasury Bond ETF (239452)
- **LQD** - iShares iBoxx $ Investment Grade Corporate Bond ETF (239566)
- **HYG** - iShares iBoxx $ High Yield Corporate Bond ETF (239565)
- **AGG** - iShares Core U.S. Aggregate Bond ETF (239458)
- **IVV** - iShares Core S&P 500 ETF (239726)
- **EEM** - iShares MSCI Emerging Markets ETF (239637)
- **GLD** - SPDR Gold Shares (不支持，非iShares)

## 数据来源
- **份额数据**：https://www.ishares.com (iShares 官网 CSV API)
- **价格数据**：Yahoo Finance (yfinance)
- **历史份额**：通过 `asOfDate` 参数逐日查询，精确到每个交易日

## 依赖安装
```bash
pip install yfinance requests matplotlib pandas
```
