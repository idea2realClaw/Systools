---
name: triyoung-bookkeeping
description: TRIYOUNG (HONG KONG) LIMITED 记账流程 — 从 ZA Bank 入账 PDF 提取收款信息并录入 Triyoung2026.xlsx。当用户提到"Triyoung 记账/入账/读银行 PDF 填表/把入账录入 xlsx"时使用。记住复用受管 Python venv（不重复装库）、PDF 字段映射、Transactions 表列结构与记账约定、港币折算规则。
---

# TRIYOUNG 记账 Skill

把 ZA Bank 存款通知（PDF）里的收款信息录入 `D:\DiskD\昌榕香港文档\Finance\Triyoung2026.xlsx` 的 Transactions 表。

## 0. 环境（关键：不要每次重装库）

受管 Python：`C:\Users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe`
**复用 venv**（已建则直接用，未建才建）：`C:\Users\zhuxi\.workbuddy\binaries\python\envs\default`

```powershell
# 仅首次需要：建 venv + 装库
C:\Users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe -m venv C:\Users\zhuxi\.workbuddy\binaries\python\envs\default
C:\Users\zhuxi\.workbuddy\binaries\python\envs\default\Scripts\python.exe -m pip install pdfplumber openpyxl
```

之后所有脚本都用这个解释器运行（避免重复安装）：
`C:\Users\zhuxi\.workbuddy\binaries\python\envs\default\Scripts\python.exe script.py`

## 1. 读 ZA Bank 入账 PDF（pdfplumber）

每份 PDF 是「電子通知書」，2 页：第 0 页是交易明细，第 1 页是银行页脚。用 `pdfplumber.open(path).pages[i].extract_text()` 提取文本，解析这些字段：

| PDF 字段 | 含义 | 示例 |
|---|---|---|
| 交易類型 | 通常为「存入」(deposit) | 存入 |
| 交易編號 | 银行交易号 | 38720260527CTI067162265 |
| 交易日期 | 实际到账日 (dd/mm/yyyy) | 27/05/2026 |
| 發出日期 | 通知書生成日 | 02/09/2026 |
| 付款人姓名 | payer | MS WANG JUDY JINRONG |
| 付款金額 | 含币种前缀 | HKD 31500 / USD 39000 |
| 付款人銀行 | payer bank | HSBC / CITIBANK (HONG KONG) LIMITED |
| 收款銀行 | beneficiary bank | 387 ZA BANK LIMITED |
| 收款人戶口名稱 | beneficiary | TRIYOUNG (HONG KONG) LIMITED |
| 戶口號碼（出现 2 次） | 对应银行的账户号 | 付款人户口常为 `*****************` 掩码；另一个如 866037535033 |

> **戶口號碼归属判断（2026-09-05 师父纠正）**：通知书里「戶口號碼」字段会出现多次，**账户号码通常出现在对应银行名称的前面**——判断归属看它与银行名称字段的相对位置（如 `戶口號碼 866037535033` 位于「收款銀行 387 ZA BANK LIMITED」之前，故属 ZA 收款户）。**不能靠"掩码与否"推断归属**。TRIYOUNG 的 ZA 收款户口恒为 866037535033，可直接核对。

## 2. Transactions 表结构（当前列布局）

`A Date | B Description | C Account | D 币种 | E 原币种金额 | F 汇率(HKD/原币) | G Debit(HKD) | H Credit(HKD) | I Ledger Net(公式,全表净差) | J ZA Bank Balance(公式,仅 ZA 行变动) | K Notes | L Month(公式,由 A 派生)`

- I/J/L 是公式：**不要覆盖**。`I`=Ledger Net（全表借贷净差，恒为 0 属正常）；`J`=ZA Bank Balance（仅 ZA Bank Account 行变动余额）；`L`=Month **文本** `=IF($A{r}="","",YEAR($A{r})&"-"&TEXT(MONTH($A{r}),"00"))`，结果如 `2026-05`，供 Monthly Summary 按文本精确匹配。只填 A–H、K。币种三列（D/E/F）在 Account(C) 之后、Debit(G)/Credit(H) 之前。详见 ## 6/## 9/## 10。
- **L 列放末尾是刻意的**：Month 曾放在 J 列，删它导致 Monthly Summary 的 SUMIFS 静默错指（见 ## 9）。新增列一律**末尾追加**。
- **D 列（币种）必须是 list 下拉**（2026-09-05 起）：`type=list` + `formula1='"HKD,USD"'`，作用区 `D3:D500`，`allow_blank=True`、`showErrorMessage=True`（报错"请选择 HKD 或 USD"）。**不要再给 D 列挂 custom 校验**。E 列（原币金额）用**单条** custom 覆盖 `E3:E500`：`=IF($E3="",TRUE,$E3>=0)`。⚠️ 历史教训：D/E 曾拆成 `D13`/`D3:E12 E13`/`E14`/`D14:D500`/`E15:E500` 五条碎片 custom 规则（师父手动插行导致区域断裂），结果 D13 出现 3 处 `#REF!`、E14 行号错位 10 行 —— 后者还会静默放行、前者会弹出断链警告。**统一用「一条 D 下拉 + 一条 E 自定义 + 一条 C 下拉」三件套，绝不按行号切片**。
- 币种三列（D/E/F）在 Account(C) 之后、Debit(G)/Credit(H) 之前。详见 ## 6/## 9/## 10。
- 日期写成 `datetime.datetime(y,m,d)`（openpyxl 才能正确存为日期）。
- 追加数据：从第一个 A 列为空的行开始写（现有数据行 3 起；F/G 公式已预填到约行 40）。

## 3. 记账约定（每笔业务成对两行，Running Balance 净额归零）

| 业务 | 借(D) | 贷(E) | 科目 |
|---|---|---|---|
| 银行入账（存款通知） | ZA Bank Account | Loan from Director | **个人向公司借款，不是 Revenue** |
| 开立发票 | Accounts Receivable | Revenue | 应收 + 收入 |
| 预付费用 | (费用科目) | Accounts Payable | 费用 + 应付 |
| 银行费用/手续费（月费、转账费） | **Bank Charges** | ZA Bank Account | 银行/服务费用，新科目 `Bank Charges \| Expense` |
| 实际付款清应付（如付 ByteCloud） | Accounts Payable | ZA Bank Account | 清掉 seed 阶段确认的应付（借 AP 减负债、贷 Bank 减资产） |

> 入账单的贷方科目是 **Loan from Director（负债）**，因为师父确认两笔入账是个人借给公司的钱，不是营业收入。

## 4. 港币折算（G/H 列必须全是 HKD）

`HKD金额 = 原币种金额 × 汇率(HKD/原币)`

- 汇率 K 定义：HKD 每 1 单位原币。HKD 本身 = 1.0000；USD 用 **7.80**（HKD/USD 联系汇率官方中位数，HKMA，区间 7.75–7.85）。
- 实际银行牌价可能与 7.80 有微小差异（2026-09 市场中间价约 7.84），如用户提供具体日期牌价则替换。
- 在 D 写币种、E 写原币种金额、F 写汇率，G/H 写折算后的 HKD（G=借、H=贷）。

## 5. 录入模板（openpyxl）

```python
import openpyxl, datetime
from openpyxl.utils import get_column_letter
XLSX = r"D:\DiskD\昌榕香港文档\Finance\Triyoung2026.xlsx"
RATE = 7.80  # HKD/USD 联系汇率
wb = openpyxl.load_workbook(XLSX); ws = wb["Transactions"]
# 当前列布局: A日期 B描述 C科目 | D币种 E原币 F汇率 | G借(HKD) H贷(HKD) | I=Ledger Net J=ZA Bank Balance K备注
r = 3
while ws.cell(r,1).value is not None: r += 1   # 找首空行
def pair(start, date, payer, ccy, amount, txn, src, pbank, ben):
    hkd = round(amount*RATE,2) if ccy!="HKD" else amount
    rate = 1.0 if ccy=="HKD" else RATE
    # 行1: ZA Bank Account 借
    ws.cell(start,1).value = date
    ws.cell(start,2).value = f"Bank deposit received - {payer} - {ccy} {amount:,.2f} (Txn {txn})"
    ws.cell(start,3).value = "ZA Bank Account"
    ws.cell(start,4).value = ccy
    ws.cell(start,5).value = amount
    ws.cell(start,6).value = rate; ws.cell(start,6).number_format="0.0000"
    ws.cell(start,7).value = hkd                       # G Debit (HKD)
    ws.cell(start,11).value = f"Source: {src}; 交易日期 {date:%d/%m/%Y}; 付款人 {payer}; 付款銀行 {pbank}; 收款銀行 {ben}; 交易編號 {txn}; 幣種 {ccy}"
    # 行2: Loan from Director 贷
    ws.cell(start+1,1).value = date
    ws.cell(start+1,2).value = f"Loan from Director - personal loan to company (cash received, {ccy} {amount:,.2f})"
    ws.cell(start+1,3).value = "Loan from Director"
    ws.cell(start+1,4).value = ccy
    ws.cell(start+1,5).value = amount
    ws.cell(start+1,6).value = rate; ws.cell(start+1,6).number_format="0.0000"
    ws.cell(start+1,8).value = hkd                     # H Credit (HKD)
    ws.cell(start+1,11).value = f"个人向公司借款(Loan from Director)，非 Revenue；对应 Txn {txn} ({src})；币种 {ccy}；原币 {amount}；汇率 {rate}；港币 {hkd}"
# 例：pair(r, datetime.datetime(2026,5,27), "MS WANG JUDY JINRONG", "HKD", 31500, "38720260527CTI067162265", "2026/In_HKD.pdf", "HSBC (戶口 845111780833)", "ZA BANK LIMITED (387, 戶口 866037535033, TRIYOUNG (HONG KONG) LIMITED)")
wb.save(XLSX)
```

## 6. 汇总表（已全公式化，新增交易后自动重算）

- **Annual Overview**（r2–r9 按科目、r10 总计、r12 ZA 银行余额）：**SUMIFS 公式**，引用 Transactions 的 `G`(借)/`H`(贷)/`C`(科目)。新增/修改 Transactions 行后，**打开 Excel 即自动重算，无需手填**。
- **Monthly Summary（A/B/C/D 全部公式驱动，2026-09-05 去 365 化，全标准函数，Excel/WPS 全版本通用）**：
  - 设计：**每月固定 N 行**（N = Chart of Accounts 科目数，当前 12，范围 `A2:A13`），共 **300 行（25 个月，r2–r301）**。月份用 `EDATE(MIN(Transactions!A), 月序号)` 顺序生成，科目用 `INDEX(COA, MOD(行号,N)+1)` 循环——**不用任何 365 动态数组函数**（旧 SORT/UNIQUE/FILTER 方案已废弃）。
  - **A 列 Month**（A2 首月）：`=IF(COUNT(Transactions!$A$3:$A$1000)=0,"",YEAR(MIN(Transactions!$A$3:$A$1000))&"-"&TEXT(MONTH(MIN(Transactions!$A$3:$A$1000)),"00"))`；A{r≥3}：`=IF(COUNTIF(Transactions!$L$3:$L$1000,YEAR(DATE(YEAR(MIN(...)),MONTH(MIN(...))+INT(ROWS($A$3:A{r})/{N}),1))&"-"&TEXT(MONTH(DATE(...)),"00"))=0,"",YEAR(DATE(...))&"-"&TEXT(MONTH(DATE(...)),"00"))` —— `COUNTIF` 判定该月无交易则整块留白（只显示有数据的月份）。
  - ⚠️ **禁用 `TEXT(日期,"yyyy-mm")` 与 `EDATE`（2026-09-05 Google Sheets 兼容性教训）**：`TEXT` 的日期格式码依赖电子表格 locale，Google Sheets 非英文 locale 下可能返回字面量 → A 列 COUNTIF 匹配不到 → **整表静默留白**。月份一律用 `YEAR(d)&"-"&TEXT(MONTH(d),"00")` 拼接（`"00"` 是数字格式码，locale 无关）；月份推进用 `DATE(YEAR(m),MONTH(m)+k,1)` 替代 `EDATE`。全簿只允许 COUNT/COUNTA/COUNTIF/DATE/IF/INDEX/INT/MIN/MOD/MONTH/OR/ROWS/SUM/SUMIFS/TEXT/YEAR 这类全平台通用函数。
  - **B 列 Account**：`=IF($A{r}="","",INDEX('Chart of Accounts'!$A$2:$A$13,MOD(ROWS($B$2:B{r})-1,{N})+1))` —— 在 N 个科目间循环。
  - **C/D 列**：`=IF($A{r}="","",IF(SUMIFS(Transactions!$G$3:$G$1000,Transactions!$L$3:$L$1000,$A{r},Transactions!$C$3:$C$1000,$B{r})=0,"",SUMIFS(...)))`（D 列用 `$H`；金额 0 显示空白）。
  - ⚠️ **铁律：A 列 `INT(ROWS(...)/N)` 的除数与 B 列 `MOD(ROWS(...),N)` 的除数必须是同一个 N（=科目数）**。曾把 A 写成 /13、B 用 12，月份块 13 行 vs 科目 12 行一轮 → 错位一行，每月末行重复第 1 科目、次月整体偏移。改科目数时两处必须同步。
  - ⚠️ **A 列必须存文本** `"2026-05"`（公式拼接输出），与 L 列 `YEAR($A,"-")&TEXT(MONTH($A),"00")` 同型，SUMIFS 才能匹配；不能用 datetime。
  - ⚠️ **Monthly Summary 的旧数据验证已全删**（B2 科目下拉对公式列无意义）；Transactions 的 C/D/E 三条保留。
  - **E 列 Has Transactions**（2026-09-05 加）：`=IF($A{r}="","",IF(OR($C{r}<>"",$D{r}<>""),1,0))`，r2–r301 与 A/B/C/D 同步——C 或 D 有金额 → `1`，都空 → `0`，A 留白行也留白。
  - **新增交易零手工操作**：加行 → L 列出新月份 → A 列对应块自动出现（COUNTIF 不再为 0）→ B/C/D 自动配对汇总。科目数超过 12 时需在 Chart of Accounts 续行并同步改 A/B 公式的 N 与范围。
- ⚠️ **工作簿内容全部用英文**（师父 2026-09-05 明确要求）：表头、公式输出的文本（如 IF 的返回值）、数据验证提示语一律英文；布尔/有无类标记用数字 `1/0`，不用中文「有/无」。注释、备注列（K Notes）也用英文。
- Annual Overview 科目名须与 Transactions 的 `C` 列 Account 完全一致（现 8 个：Software Subscriptions / Bank Charges / Accounts Payable / Accounts Receivable / Revenue / ZA Bank Account / Loan from Director / Exchange Gain/Loss；新增科目时同时加到 Annual Overview 与 Chart of Accounts）。
- **Chart of Accounts** 已含 `Loan from Director | Liability`、`Exchange Gain/Loss | Other Income/Expense`、`Bank Charges | Expense`；新增其他科目时在此表续行，并同步加到 Annual Overview 的科目清单。

## 7. 关键路径

- 工作簿：`D:\DiskD\昌榕香港文档\Finance\Triyoung2026.xlsx`
- 入账 PDF：`D:\DiskD\昌榕香港文档\2026\In_HKD.pdf`、`In_USD.pdf`（命名规律 `In_<币种>.pdf`）
- 出账 PDF：`D:\DiskD\昌榕香港文档\2026\Out_*.pdf`（命名规律 `Out_<用途>.pdf`，如 `Out_Account Fee.pdf`、`Out_Payment to ByteCloud.pdf`、`Out_Transaction Fee ByteCloud.pdf`）。ZA Bank「電子通知書」结构：第 0 页含交易類型/交易編號/交易日期/付款人姓名/付款金額/付款人銀行/收款銀行/收款人戶口名稱，第 1 页为银行页脚。出账的「付款人」即 TRIYOUNG 自身，「收款人」为外部收款方（如 BYTECOMPUTE INC）。
- 服务方：TRIYOUNG (HONG KONG) LIMITED，收款行 ZA BANK LIMITED (387)，户口 866037535033

## 8. 汇率差平账（标准汇兑损益，方案 B）

当实际结汇牌价 / 期末重估汇率 ≠ 记账汇率 7.80 时，差额计入「汇兑损益」科目，借贷仍配对、Running Balance 归零。

- 差额 HKD = 原币金额 × (实际汇率 − 7.80)。例：USD 39,000 × (7.84 − 7.80) = **HKD 1,560**（7.84 为 2026-09 市场中间价，HKMA 区间 7.75–7.85，WebSearch 已核对；实际银行水单牌价优先，用户提供即替换）。
- Chart of Accounts 加：`Exchange Gain/Loss | Other Income/Expense`。
- 补两对调整行（共 4 行），币种 D=HKD、原币 E=差额、汇率 F=1.0000、G/H=港币差额：
  1. 借 `ZA Bank Account`（实际结汇多收） / 贷 `Exchange Gain/Loss`（已实现汇兑收益）
  2. 借 `Exchange Gain/Loss`（重估损失） / 贷 `Loan from Director`（负债港币等值上调）
- HKD 那笔（汇率 1.0000）无差额，不调。校验：所有 G 借 − H 贷 累计 = 0。

```python
RATE_BOOK, RATE_ACTUAL, USD_AMT = 7.80, 7.84, 39000
diff = round(USD_AMT*(RATE_ACTUAL-RATE_BOOK), 2)   # 1560
# 追加 4 行到首空行 r：D=币种(HKD), E=原币(diff), F=1.0, G/H=港币差额(diff)
# Account 依次为: ZA Bank Account / Exchange Gain/Loss / Exchange Gain/Loss / Loan from Director
```

## 9. 改动列结构后的连锁修正（重要坑）

Transactions 表的列顺序一旦变动，**所有引用它的公式必须同步改列字母**，否则静默算错（Excel 不报错，只是结果变 0/空白）：

- `Ledger Net`(I 列，全表借贷净差) 公式引用 `G/H`（借/贷），从第 3 行累加：`=IF(COUNTA(G{r},H{r})=0,"",SUM($G$3:G{r})-SUM($H$3:H{r}))`。
- `ZA Bank Balance`(J 列，仅 ZA 行变动的余额) 用 **SUMIFS 累计到当前行**，不引用上一行 J（排序/插行都不会错）：
  `=IF($A{r}="","",SUMIFS($G$3:$G{r},$C$3:$C{r},"ZA Bank Account")-SUMIFS($H$3:$H{r},$C$3:$C{r},"ZA Bank Account"))`
- ⚠️ **改 I/J 公式必须连模板行一起改**：Transactions 预填了 **r3–r500 共 498 行模板公式**（空白行也有公式，供新增交易自动带出）。2026-09 把 Month 列换成 ZA Bank Balance 时只改了有数据的 18 行，**480 行模板行仍是旧 Month 公式** `=IF(A{r}="","",TEXT(A{r},"yyyy-mm"))`——师父一旦在 r21 新增交易，J 列就会冒出 `2026-07` 文本而不是余额。改公式一律用 `for r in range(3, 501)` 全量重写。
- `Monthly Summary` 的 SUMIFS 引用 `Transactions!$G$3:$G$1000`(借)、`$H$3:$H$1000`(贷)、`$C$3:$C$1000`(科目)、`$L$3:$L$1000`(月份文本)，月份用 **`$A{r}` 文本精确匹配**（`$A` 列是文本 `"2026-05"`，与 `L` 列 `YEAR&"-"&TEXT(MONTH,"00")` 结果同型）。完整式：`=IF(OR($A{r}="",$B{r}=""),"",SUMIFS(Transactions!$G$3:$G$1000,Transactions!$L$3:$L$1000,$A{r},Transactions!$C$3:$C$1000,$B{r}))`
- 教训（**删列/加列都会静默破坏汇总表，改完必须复算校验**）：2026-09 曾把 I/J/K 三列移到 C/D 之间 → Monthly Summary 公式错位、2026 数据全算成 0；之后把 `ZA Bank Balance` 从 L 移到 J 并**删除原 J 列的 `Month`** → 28 条 SUMIFS 错指新 J 列、再静默归零（曾改写成按日期范围匹配）；2026-09-05 师父要求月份回到独立列 → 加 **`L` 列 Month**（末尾追加，零位移），Monthly Summary 全表重写为按 `L` 列文本匹配。**结论：Month 列要么放末尾（L），要么完全不要；绝不能放中间。**
- 通用规则：改列后，全局检查 `Transactions!` 的每处列引用，按新布局逐处校正（Annual Overview 的 SUMIFS 引用 `G/H/C` 也要一并核对）。

## 10. 按日期排序 Transactions 表

定期（如每月结完账）把 Transactions 按 `A` 列（Date）升序排列，保持业务时间线清晰。**`Ledger Net`(I 列) 依赖行顺序**（从第 3 行滚动累加），排序后必须重写 I 公式，否则相对引用错位算错。**`ZA Bank Balance`(J 列) 是 SUMIFS 累计式、不引用上一行**，排序后自动正确、无需重写（但行范围 `$G$3:$G{r}` 随行号变化，若按整块搬移仍建议统一重写一次）。

步骤：
1. 收集 `row3` 起、A 列非空的所有数据行，逐 cell 拷 `value + font + fill + border + alignment + number_format`（**不要整体 copy 行对象**；openpyxl 的 `copy()` 仅样式有 DeprecationWarning，不影响结果）。
2. 按 A 列 `datetime` 升序排序（非日期值排末尾：`datetime.max`）。
3. 写回 `row3+`：`A–H`、`K` 直接拷值+样式；**`I`(Ledger Net)、`J`(ZA Bank Balance)、`L`(Month) 必须重写公式**（行号变了，I/J 是"累计到第 r 行"的相对范围，L 引用同行 `$A{r}`），并保留原样式。
4. Ledger Net(I)：`=IF(COUNTA(G{r},H{r})=0,"",SUM($G$3:G{r})-SUM($H$3:H{r}))` —— 起点固定 `$G$3`，终点当前行 `{r}`。
5. ZA Bank Balance(J)：`=IF($A{r}="","",SUMIFS($G$3:$G{r},$C$3:$C{r},"ZA Bank Account")-SUMIFS($H$3:$H{r},$C$3:$C{r},"ZA Bank Account"))`。
5b. Month(L)：`=IF($A{r}="","",YEAR($A{r})&"-"&TEXT(MONTH($A{r}),"00"))`。
6. 校验：日期严格升序；全表 `ΣG − ΣH = 0`；`I3` 引用 `$G$3`、最后行引用 `SUM($G$3:G{last})`；**L 列末行月份应为 `""`，有数据的行月份与 A 列日期一致**。
7. **Annual Overview / Monthly Summary 是 SUMIFS 全列引用，不依赖行顺序，排序后无需改动。**

```python
import openpyxl, datetime
XLSX = r"D:\DiskD\昌榕香港文档\Finance\Triyoung2026.xlsx"
wb = openpyxl.load_workbook(XLSX); ws = wb["Transactions"]
rows = []
for r in range(3, ws.max_row+1):
    if ws.cell(r,1).value is None: break
    rows.append({c: {'value': ws.cell(r,c).value,
                     'font': ws.cell(r,c).font.copy(), 'fill': ws.cell(r,c).fill.copy(),
                     'border': ws.cell(r,c).border.copy(), 'alignment': ws.cell(r,c).alignment.copy(),
                     'number_format': ws.cell(r,c).number_format} for c in range(1,13)})
rows.sort(key=lambda x: x[1]['value'] if isinstance(x[1]['value'], datetime.datetime) else datetime.datetime.max)
for i, row in enumerate(rows):
    r = 3 + i
    for c in range(1,13):
        if c in (9,10,12): continue
        s = row.get(c)
        t = ws.cell(r,c)
        if s:
            t.value = s['value']; t.font=s['font']; t.fill=s['fill']; t.border=s['border']
            t.alignment=s['alignment']; t.number_format=s['number_format']
    isrc = row.get(9,{}); tI = ws.cell(r,9)
    tI.value = f'=IF(COUNTA(G{r},H{r})=0,"",SUM($G$3:G{r})-SUM($H$3:H{r}))'
    if isrc: tI.font=isrc['font']; tI.fill=isrc['fill']; tI.border=isrc['border']; tI.alignment=isrc['alignment']; tI.number_format=isrc['number_format']
    jsrc = row.get(10,{}); tJ = ws.cell(r,10)
    tJ.value = (f'=IF($A{r}="","",SUMIFS($G$3:$G{r},$C$3:$C{r},"ZA Bank Account")'
                f'-SUMIFS($H$3:$H{r},$C$3:$C{r},"ZA Bank Account"))')
    if jsrc: tJ.font=jsrc['font']; tJ.fill=jsrc['fill']; tJ.border=jsrc['border']; tJ.alignment=jsrc['alignment']; tJ.number_format=jsrc['number_format']
    lsrc = row.get(12,{}); tL = ws.cell(r,12)
    tL.value = f'=IF($A{r}="","",YEAR($A{r})&"-"&TEXT(MONTH($A{r}),"00"))'
    if lsrc: tL.font=lsrc['font']; tL.fill=lsrc['fill']; tL.border=lsrc['border']; tL.alignment=lsrc['alignment']; tL.number_format=lsrc['number_format']
wb.save(XLSX)
```

> 排序后 Monthly Summary 无需任何操作：SUMIFS 全列引用不依赖行顺序，A/B 公式按月份/科目名匹配（不依赖行号），排序后自动正确。

## 11. 出账（Out_*.pdf）录入约定与模板

出账 PDF 与入账结构相同，但方向反过来：**借费用/应付、贷 ZA Bank Account**（资产减少）。每笔同样成对两行保持净额归零。

- **银行费用/手续费**（月费、转账手续费）→ 借 `Bank Charges` / 贷 `ZA Bank Account`，币种、原币、汇率照常填（HKD 用 1.0000，USD 用 7.80）。
- **实际付款清应付**（如付 ByteCloud USD 33,000，对应 seed 行已确认 `借 Software Subscriptions / 贷 Accounts Payable`）→ 借 `Accounts Payable` / 贷 `ZA Bank Account`，港币 = 原币 × 7.80。这样把 seed 阶段的应付冲掉。
- 若 Chart of Accounts 还没有 `Bank Charges | Expense`，先加（见 ## 6）。
- 录入后 **Monthly Summary 无需重跑**：A/B 列由 365 函数自动抽出新月份/新科目，C/D 自动汇总（见 ## 6）。仅当某月科目数超过 8 个时才需扩行。

```python
# 出账一对：借 acct_dr / 贷 ZA Bank Account
def out_pair(start, date, desc_dr, acct_dr, desc_cr, acct_cr, ccy, orig, note_dr, note_cr):
    hkd = round(orig*RATE,2) if ccy!="HKD" else orig
    rate = 1.0 if ccy=="HKD" else RATE
    # 借行
    ws.cell(start,1).value = date
    ws.cell(start,2).value = desc_dr
    ws.cell(start,3).value = acct_dr
    ws.cell(start,4).value = ccy
    ws.cell(start,5).value = orig
    ws.cell(start,6).value = rate; ws.cell(start,6).number_format="0.0000"
    ws.cell(start,7).value = hkd              # G 借(HKD)
    ws.cell(start,11).value = note_dr
    # 贷行
    ws.cell(start+1,1).value = date
    ws.cell(start+1,2).value = desc_cr
    ws.cell(start+1,3).value = acct_cr        # ZA Bank Account
    ws.cell(start+1,4).value = ccy
    ws.cell(start+1,5).value = orig
    ws.cell(start+1,6).value = rate; ws.cell(start+1,6).number_format="0.0000"
    ws.cell(start+1,8).value = hkd            # H 贷(HKD)
    ws.cell(start+1,11).value = note_cr
# 例：账户月费 HKD 1500
# out_pair(r, datetime.datetime(2026,5,27), "Bank Charges - ZA Bank monthly service fee (HKD 1,500)", "Bank Charges",
#          "ZA Bank Account - ZA Bank deducted (HKD 1,500)", "ZA Bank Account", "HKD", 1500, note1, note2)
```

## 12. Annual Overview = **SUMIFS 公式表**（透视表已彻底移除，2026-09-05）

师父明确要求「表格简单、清晰」，已把 2026-09-05 手动建的透视表**全部拆除**，换回公式表。当前结构（与 Monthly Summary 完全一致，无隐藏部件、无缓存、打开即可见）：

| 行 | A | B | C |
|---|---|---|---|
| r1 | Account | Total Debit | Total Credit |
| r2–r9 | 8 个科目（按类型分组） | SUMIFS 借方 | SUMIFS 贷方 |
| r10 | 总计 | `=SUM(B2:B9)` | `=SUM(C2:C9)` |
| r12 | ZA Bank 余额 (Debit − Credit) | `=B2-C2` | — |

- 科目顺序按类型分组，便于阅读：`ZA Bank Account / Accounts Receivable`（资产）→ `Accounts Payable / Loan from Director`（负债）→ `Revenue`（收入）→ `Software Subscriptions / Bank Charges`（费用）→ `Exchange Gain/Loss`（其他）。
- 公式（`{r}` 为行号）：`=SUMIFS(Transactions!$G$3:$G$1000,Transactions!$C$3:$C$1000,$A{r})`，贷方把 `$G$3:$G$1000` 换成 `$H$3:$H$1000`。
- 样式：表头蓝底白字粗体、数字格式 `#,##0.00`、总计行粗体+上框线、A 列宽 30 / B、C 宽 16、**冻结首行**。
- r12 单独点明 ZA 银行余额，不用再加透视表或滚余额列。
- **数值基线**：借贷各 **972,220.62**（差额 0.00），ZA 余额 **78,259.38**。

### ⛔ 铁律：openpyxl 会破坏 PivotTable
只要文件里还有透视表，**openpyxl 的 `wb.save()` 就会丢失/损坏 PivotTable 定义**（静默，无报错）。两种应对：
- **要保留透视表** → 用 **zipfile 直接读写 XML 部件**，不过 openpyxl；改完用 `ET.fromstring` 逐部件校验。
- **要拆掉透视表** → 见下方「拆除清单」，拆干净后 openpyxl 才安全。
- 无论哪种，动刀前先 `shutil.copyfile` 备份为 `Triyoung2026_backup_<时间戳>.xlsx`。

### 透视表拆除清单（可复用，本次已执行）
只删 `pivotTable1.xml` 会让 Excel 报「文件损坏」——**必须同时清掉 6 个部件 + 3 处引用**：

删部件：`xl/pivotTables/pivotTable1.xml`、`xl/pivotTables/_rels/pivotTable1.xml.rels`、`xl/pivotCache/pivotCacheDefinition1.xml`、`xl/pivotCache/pivotCacheRecords1.xml`、`xl/pivotCache/_rels/pivotCacheDefinition1.xml.rels`、`xl/worksheets/_rels/sheet4.xml.rels`（若该 rels 只有透视表这一条关系，整删）。

清引用：
1. `xl/workbook.xml` 删 `<pivotCaches>…</pivotCaches>`。
2. `xl/_rels/workbook.xml.rels` 删指向 pivotCacheDefinition 的 `<Relationship>`（本例 `rId6`）。
3. `[Content_Types].xml` 删 3 个 pivot 的 `<Override>`（正则 `<Override PartName="/xl/pivot[^>]*>`）。

本次效果：文件 63,952 → 53,287 → **49,172** 字节（44 KB 的 `pivotCacheRecords1.xml` 占大头）；校验 21 个部件、XML 非法数 **0**。

### 历史教训（透视表已移除，以下存档备查——若以后再建透视表会原样复现）

### 坑 1：源范围含 480 行空白模板行 → 透视表冒出「空白」科目
Transactions 预填 r3–r500 模板公式（见 ## 9），这些行 Account 列为空 → 透视表缓存生成 `''` 分组（cacheField Account 的 `x=8`），**排在最前面显示成空行**。
修法：在 `pivotTable1.xml` 里把该 item 隐藏 —— `<item x="8"/>` → `<item x="8" h="1"/>`，并把 `rowItems` 中对应的 `<i><x v="0"/></i>`（无 v 即 0）删掉、count 减 1。

### 坑 2：透视表与原地公式表重叠互相覆盖
透视表 `ref` 只分到 `A1:C4`，而 rowItems 有 10 项 → **只渲染出 1 个科目就被截断**；且它把原有 SUMIFS 公式表的 r2–r4（ZA Bank Account / Accounts Receivable / Revenue）**覆盖掉了**，导致 `总计 =SUM(B2:B9)` 把透视表残留值也算进去 → 借贷合计变成 775,360.62 / 853,620（**差 78,259.38**，正是 ZA Bank Account 净额）。
修法：`ref` 放大到能容纳全部 rowItems（现 `A1:C13`），并删除被挤到 r5–r11 的 SUMIFS 残留行，让透视表独占该表。
**正常值应为借贷各 972,220.62、差额 0.00**（8 科目：ZA Bank Account 337,260/259,000.62、Loan from Director 0/337,260、Bank Charges 1,600.62/0、Software Subscriptions 257,400/0、Accounts Payable 257,400/257,400、Exchange Gain/Loss 1,560/1,560、Accounts Receivable 117,000/0、Revenue 0/117,000）。

### 坑 3：`'Transactions'!A2:H500` 不是公式，是透视表源 + 自动筛选名
- `_xlnm._FilterDatabase = 'Transactions'!$A$2:$K$500` —— Excel **自动筛选**区域（隐藏定义名），从表头行 A2 起是规范要求。
- 透视表缓存 `ref="A2:H500"` —— 8 列时期（A~H）的旧写法，恰与 A2 表头行一致，属正常。
两者都与「总计」无关。师父在 WPS 名称管理器里看到的是前者。

### 已知遗留（未改，等师父定夺）
- ~~`Lists!B1` 损坏公式~~ **已于 2026-09-05 连同整个 Lists 表删除**（`del wb["Lists"]`，openpyxl 会同时清掉 workbook.xml 的 `<sheet>` 与 rels，实测无残留）。
  - **Lists 的原始目的**：WPS 建透视表时自动生成的辅助表，A1=`'Months'`，B1 想用 `SORT(UNIQUE(FILTER(...)))` **动态生成"月份唯一值列表"**，供透视表切片器/下拉按月份筛选。
  - **判定为可删的三条依据**：(1) 公式本身是坏的——`_DUMMYFUNCTION` 是 WPS 导出占位符（新函数兼容包装失败），且引用 **G 列 Debit** 而非 A 列 Date，逻辑自相矛盾；(2) **全工作簿引用 Lists 的公式数 = 0**，真正的科目下拉走 `'Chart of Accounts'!$A$2:$A1000`；(3) 它的目的（月份列表）已由新的 **`L` 列 Month** 直接实现，功能被覆盖。
  - 经验：判断"某个表该不该删"，先查**原始目的 → 目的是否仍存在 → 是否已被别处实现 → 有无引用**，四条都指向冗余才删。
- 透视表源范围仍是 `A2:H500`：好处是新增交易自动纳入，代价是 480 行空白行进缓存（已用坑 1 的办法隐藏）。若以后嫌刷新慢，可在 WPS 里改数据源为 `A2:H<末行>`。

## 13. P&L 与 Balance Sheet 报表 sheet（2026-09-05 新增）

- 工作簿新增两个公式 sheet（顺序：Transactions, Monthly Summary, Annual Overview, **P&L**, **Balance Sheet**, Chart of Accounts, Information）。
- **P&L（A1:B22）**：B4 Revenue=贷−借；B6:B11 六个费用科目=借−贷（科目名写在本表 A 列，公式引用 `$A{r}`）；**B6 额外减 `$B$22`**（未摊销预付）；B12=SUM(B6:B11)；B13 Net=B4−B12；B14 参考利得税（两级制 IF 公式）；B17:B22 摊销参数区（B17 总额 257400 / B18 月数 6 / B19 起始 2026-06-01（服务期 Jun 1 - Nov 30, 2026，师父 2026-09-05 确认按发票 Notes 页口径） / B20 已消耗月数=MAX(0,MIN(...)) / B21 已摊销 ROUND / B22 未摊销余额）。
- **Balance Sheet（A1:B18）**：资产行=借−贷、负债行=贷−借（引用 $A{r} 科目名）；B7 Prepaid Expense=`'P&L'!$B$22`；B16 Retained Earnings=`'P&L'!$B$13`；B15 Share Capital 静态 0（实缴时改）；B18 勾稽校验 = Assets−Liab−Equity 必须为 0。
- **摊销原理**：ByteCompute 257,400 一次性进了 Software Subscriptions 费用，报表层虚拟调整——P&L 只认已消耗部分（257,400/7×已过月数），差额放 BS 资产 Prepaid Expense。 Transactions 不动。随最新交易月自动推进（elapsed 封顶 7）。
- ⚠️ **Prepaid Expense 故意不进 Chart of Accounts**：COA 加科目会连带改 Monthly Summary 的 N=12 除数与范围（见 ##6 铁律），不值得；Prepaid 是报表层科目，BS 直接引用 P&L 参数格。
- 2026-09-05 基准值（6 个月口径）：已摊销 128,700.00（3 个月×42,900）、Prepaid 128,700.00、Net Profit **-13,300.62**（亏损）、参考税 0、Check 0.00。⚠️ 摊销参数必须按 Invoice 原件，不得估算：该发票首页写 Jul 1 - Dec 31 而 Notes 页写 Jun 1 - Nov（自相矛盾），以师父拍板的 Jun 1 - Nov 30 为准。
