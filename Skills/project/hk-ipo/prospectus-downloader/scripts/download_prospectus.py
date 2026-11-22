"""
港股IPO招股书下载工具
从华盛证券下载IPO公司的招股说明书PDF到本地
"""

import requests
import json
import os
import time
import sys
import re
from datetime import datetime
from bs4 import BeautifulSoup
from urllib.parse import urljoin

# 设置编码
sys.stdout.reconfigure(encoding='utf-8')

# 数据源
VBKR_URL = "https://www.vbkr.com/ipo/hk/v2/ipo-hk-index"
DEFAULT_OUTPUT_DIR = "doc/HKIPO"
LOG_FILE = "logs/download_log.txt"

# 请求头
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9',
    'Connection': 'keep-alive',
}


def sanitize_filename(text):
    """清理文件名，移除非法字符"""
    # 移除或替换非法字符
    text = re.sub(r'[<>:"/\\|?*]', '', text)
    # 替换特殊字符
    text = text.replace('－', '-').replace(' ', '_')
    # 限制长度
    text = text[:50]
    return text.strip()


def log_message(message):
    """记录日志"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] {message}"
    print(log_entry)

    # 写入日志文件
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(log_entry + '\n')
    except Exception as e:
        print(f"  ⚠️ 无法写入日志: {e}")


def fetch_page(url, max_retries=3):
    """获取网页内容，支持重试"""
    for attempt in range(max_retries):
        try:
            response = requests.get(url, headers=HEADERS, timeout=15)
            response.raise_for_status()
            response.encoding = 'utf-8'
            return response.text
        except Exception as e:
            log_message(f"❌ 获取页面失败 (尝试 {attempt + 1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                time.sleep(5)
    return None


def extract_prospectus_links(html):
    """从HTML中提取招股书下载链接"""
    soup = BeautifulSoup(html, 'html.parser')
    ipo_list = []

    # 方法1：查找所有表格
    tables = soup.find_all('table')

    for table in tables:
        # 查找表头
        thead = table.find('thead')
        if not thead:
            continue

        headers = [th.get_text(strip=True) for th in thead.find_all('th')]
        log_message(f"  📋 表头列数: {len(headers)}, 内容: {headers[:5]}...")

        # 查找数据行
        tbody = table.find('tbody')
        if not tbody:
            continue

        rows = tbody.find_all('tr')
        log_message(f"  📊 数据行数: {len(rows)}")

        for row in rows:
            cols = row.find_all('td')

            # 跳过表头或空行
            if not cols or len(cols) < 2:
                continue

            # 过滤掉表头行
            first_cell_text = cols[0].get_text(strip=True)
            if first_cell_text in ['股票代码', '代码', '--']:
                continue

            try:
                code = cols[0].get_text(strip=True) if len(cols) > 0 else None
                name = cols[1].get_text(strip=True) if len(cols) > 1 else None

                if not code or not name:
                    continue

                # 查找所有链接
                pdf_url = None
                for col in cols:
                    link = col.find('a')
                    if link and link.get('href'):
                        href = link.get('href')
                        if 'pdf' in href.lower() or '招股' in href or 'prospectus' in href.lower():
                            pdf_url = href
                            # 处理相对URL
                            if not pdf_url.startswith('http'):
                                pdf_url = urljoin('https://www.vbkr.com/', pdf_url)
                            break

                if pdf_url:
                    ipo_list.append({
                        'code': code,
                        'name': name,
                        'pdf_url': pdf_url
                    })
                    log_message(f"  ✅ 找到招股书: {name} ({code})")

            except Exception as e:
                log_message(f"  ⚠️ 解析行数据失败: {e}")
                continue

    # 方法2：如果没有找到，尝试查找所有PDF链接
    if not ipo_list:
        log_message("  ⚠️ 表格中未找到招股书，尝试查找所有PDF链接...")
        all_links = soup.find_all('a', href=True)
        pdf_links = [link for link in all_links if 'pdf' in link['href'].lower()]

        log_message(f"  📊 找到 {len(pdf_links)} 个PDF链接")

        for link in pdf_links[:10]:  # 只处理前10个
            href = link['href']
            text = link.get_text(strip=True)
            if not text:
                continue

            # 尝试从链接文本提取股票代码
            code_match = re.search(r'(\d{5})\.HK', text)
            if code_match:
                code = f"{code_match.group(1)}.HK"
                name = text.replace(code, '').strip()

                if not href.startswith('http'):
                    href = urljoin('https://www.vbkr.com/', href)

                ipo_list.append({
                    'code': code,
                    'name': name[:20],  # 限制名称长度
                    'pdf_url': href
                })
                log_message(f"  ✅ 从PDF链接提取: {name} ({code})")

    return ipo_list


def download_pdf(url, filepath, max_retries=3):
    """下载PDF文件"""
    for attempt in range(max_retries):
        try:
            log_message(f"  📥 正在下载... (尝试 {attempt + 1}/{max_retries})")
            response = requests.get(url, headers=HEADERS, timeout=30, stream=True)
            response.raise_for_status()

            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0

            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)

                        # 显示进度
                        if total_size > 0:
                            progress = (downloaded / total_size) * 100
                            sys.stdout.write(f"\r  📊 进度: {progress:.1f}% ({downloaded/1024/1024:.1f} MB / {total_size/1024/1024:.1f} MB)")
                            sys.stdout.flush()

            print()  # 换行

            file_size = os.path.getsize(filepath)
            log_message(f"  ✅ 下载完成 ({file_size/1024/1024:.2f} MB)")
            return True

        except Exception as e:
            log_message(f"  ❌ 下载失败: {e}")
            if attempt < max_retries - 1:
                log_message(f"  ⏳ 5秒后重试...")
                time.sleep(5)
            else:
                # 删除部分下载的文件
                if os.path.exists(filepath):
                    try:
                        os.remove(filepath)
                    except:
                        pass
                return False


def main():
    print("=" * 70)
    print("港股IPO招股书下载工具")
    print("=" * 70)
    print(f"数据源: {VBKR_URL}")
    print()

    log_message("开始下载招股书")

    # 获取网页
    html = fetch_page(VBKR_URL)
    if not html:
        print("❌ 无法获取网页数据")
        return

    print("✅ 网页获取成功")
    print()

    # 提取招股书链接
    print("📊 正在提取招股书链接...")
    ipo_list = extract_prospectus_links(html)

    if not ipo_list:
        print("⚠️ 未找到招股书")
        return

    print(f"✅ 找到 {len(ipo_list)} 只新股的招股书")
    print()

    # 确保输出目录存在
    os.makedirs(DEFAULT_OUTPUT_DIR, exist_ok=True)

    # 显示下载列表
    print("─" * 70)
    print(f"{'股票名称':<12} {'代码':<12} {'招股书状态'}")
    print("─" * 70)

    success_count = 0
    fail_count = 0
    skipped_count = 0

    for ipo in ipo_list:
        # 生成文件名
        sanitized_name = sanitize_filename(ipo['name'])
        code_clean = ipo['code'].replace('.HK', '').replace('.', '_')
        filename = f"{code_clean}_{sanitized_name}_招股书.pdf"
        filepath = os.path.join(DEFAULT_OUTPUT_DIR, filename)

        # 检查文件是否已存在
        if os.path.exists(filepath):
            print(f"{ipo['name']:<12} {ipo['code']:<12} ⏭️  已存在 ({os.path.getsize(filepath)/1024/1024:.2f} MB)")
            skipped_count += 1
            continue

        # 下载PDF
        print(f"{ipo['name']:<12} {ipo['code']:<12} ", end='')

        success = download_pdf(ipo['pdf_url'], filepath)

        if success:
            success_count += 1
        else:
            fail_count += 1

        # 避免请求过快
        time.sleep(2)

    print("─" * 70)
    print()
    print(f"📊 下载统计:")
    print(f"  ✅ 成功: {success_count}")
    print(f"  ⏭️  跳过: {skipped_count}")
    print(f"  ❌ 失败: {fail_count}")
    print()
    print(f"💾 招股书已保存到: {DEFAULT_OUTPUT_DIR}")
    print()
    log_message(f"下载完成: 成功{success_count}, 跳过{skipped_count}, 失败{fail_count}")
    print("🎉 全部完成！")


if __name__ == "__main__":
    main()
