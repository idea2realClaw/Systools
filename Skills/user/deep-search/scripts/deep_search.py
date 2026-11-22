#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

"""
Deep Search - 深度搜索脚本
跨平台垂直挖掘，挖掘普通搜索中被淹没的小众信息

用法:
    python deep_search.py "查询内容"
    python deep_search.py "查询内容" --category music
    python deep_search.py "查询内容" --output report.md --depth 3
"""

import argparse
import json
import os
import re
import sys
import time
import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from urllib.parse import quote_plus, urlencode
from pathlib import Path

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("缺少依赖，请安装: pip install requests beautifulsoup4")
    sys.exit(1)

# ── 路径设置 ──────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
CONFIG_DIR = BASE_DIR.parent / "config"
CONFIG_FILE = CONFIG_DIR / "platforms.json"

# ── 全局配置 ──────────────────────────────────────────────
import random as _random
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
]

def _get_headers() -> dict:
    return {
        "User-Agent": _random.choice(USER_AGENTS),
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
    }

HEADERS = _get_headers()
TIMEOUT = 20
CACHE_DIR = Path.home() / ".workbuddy" / "deep-search-cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


# ── 工具函数 ──────────────────────────────────────────────

def get_cache_key(url: str) -> str:
    return hashlib.md5(url.encode()).hexdigest()[:16]


def get_cached(url: str) -> str | None:
    f = CACHE_DIR / f"{get_cache_key(url)}.html"
    if f.exists() and (time.time() - f.stat().st_mtime) < 3600:
        return f.read_text(encoding="utf-8", errors="ignore")
    return None


def save_cache(url: str, content: str):
    f = CACHE_DIR / f"{get_cache_key(url)}.html"
    f.write_text(content, encoding="utf-8", errors="ignore")


def http_get(url: str, retry=3) -> str | None:
    """带缓存+UA轮换的HTTP GET"""
    cached = get_cached(url)
    if cached:
        return cached
    for attempt in range(retry):
        try:
            r = requests.get(url, headers=_get_headers(), timeout=TIMEOUT,
                             allow_redirects=True,
                             cookies={"MUID": "test" if attempt else None})
            r.raise_for_status()
            content = r.text
            # 检查是否被反爬拦截（返回搜索首页或空内容）
            if len(content) < 500:
                time.sleep(2)
                continue
            save_cache(url, content)
            return content
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return None


def extract_text_from_html(html: str, selectors: list[str]) -> list[str]:
    """从HTML中用多个选择器提取文本"""
    soup = BeautifulSoup(html, "html.parser")
    results = []
    for sel in selectors:
        for el in soup.select(sel):
            text = el.get_text(strip=True)
            if text and len(text) > 10:
                results.append(text)
    return results


def _reconstruct_url_from_cite(cite_text: str, title: str) -> str:
    """从<cite>显示文本和标题重构URL（回退方案）"""
    if not cite_text:
        return ""
    # cite通常格式: www.zhihu.com/question/123456
    cite = cite_text.strip("/").replace("\n", "").split()[0]
    if not cite:
        return ""
    # 如果没有协议，加上https://
    if not cite.startswith("http"):
        cite = "https://" + cite
    return cite


def _decode_bing_redirect(href: str) -> str:
    """从Bing重定向URL中提取真实URL"""
    if "bing.com/ck/a" not in href and "bing.com/r/" not in href:
        return href
    try:
        from html import unescape
        from urllib.parse import unquote
        decoded_href = unquote(unescape(href))
        # 尝试u=参数
        for seg in decoded_href.split("&"):
            if seg.startswith("u="):
                raw = seg[2:]
                if raw and raw[0] == "a":
                    raw = raw[1:]
                if len(raw) < 10:
                    continue
                import base64 as _b64
                padded = raw + "=" * (-len(raw) % 4)
                try:
                    decoded = _b64.urlsafe_b64decode(padded).decode("utf-8", errors="ignore")
                    if decoded.startswith("http"):
                        return decoded
                except Exception:
                    pass
                # 尝试标准base64
                try:
                    decoded = _b64.b64decode(padded).decode("utf-8", errors="ignore")
                    if decoded.startswith("http"):
                        return decoded
                except Exception:
                    pass
    except Exception:
        pass
    return href


def search_bing(query: str, pages: int = 2) -> list[dict]:
    """
    Bing搜索，返回链接列表。
    策略：
    1. 提取<li.b_algo>中的标题+摘要，href走Bing重定向→解码真实URL
    2. 回退：用<cite>文本构建URL
    3. 回退：正则提取
    """
    results = []
    for page in range(pages):
        start = page * 10
        url = f"https://www.bing.com/search?q={quote_plus(query)}&first={start + 1}&setlang=zh-CN"
        html = http_get(url)
        if not html:
            continue

        soup = BeautifulSoup(html, "html.parser")
        items = soup.select("li.b_algo")
        if not items:
            items = soup.select("div.b_algo")

        parsed = 0
        for li in items:
            a = li.select_one("h2 a, h3 a")
            if not a:
                continue
            title = a.get_text(strip=True)
            href = a.get("href", "")

            # 解码真实URL
            real_url = _decode_bing_redirect(href)

            # 回退：从<cite>构建URL
            if not real_url.startswith("http") or "bing.com" in real_url:
                cite_els = li.select("cite")
                cite_text = cite_els[0].get_text(strip=True) if cite_els else ""
                real_url = _reconstruct_url_from_cite(cite_text, title)
                source = "Bing(cite)" if real_url.startswith("http") else "Bing"
            else:
                source = "Bing"

            # 找摘要
            snippet = ""
            for sel in ["div.b_caption p", "p", ".snippet"]:
                el = li.select_one(sel)
                if el:
                    snippet = el.get_text(strip=True)
                    break
            if len(snippet) > 200:
                snippet = snippet[:200] + "..."

            if title:
                results.append({
                    "title": title,
                    "url": real_url or href,
                    "href_raw": href,
                    "snippet": snippet,
                    "source": source
                })
                parsed += 1

        # 如果<li.b_algo>解析失败，用<cite>+标题正则回退
        if parsed == 0 and len(html) > 1000:
            seen_titles = set()
            for m in re.finditer(
                r'<cite[^>]*>([^<]+)</cite>',
                html
            ):
                cite_text = m.group(1).strip()
                if not cite_text or len(cite_text) < 5:
                    continue
                # 向前找最近的标题
                start_pos = max(0, m.start() - 2000)
                context = html[start_pos:m.start()]
                title_m = re.search(r'<h[23][^>]*>.*?<a[^>]*>([^<]+)</a>', context, re.DOTALL)
                if title_m:
                    title = title_m.group(1).strip()
                    if title and title not in seen_titles:
                        seen_titles.add(title)
                        # cite_text构建URL
                        cite_url = "https://" + cite_text.strip("/")
                        results.append({
                            "title": title,
                            "url": cite_url,
                            "snippet": "",
                            "source": "Bing(cite)"
                        })

        time.sleep(1.2)
    return results


def search_baidu(query: str, pages: int = 2) -> list[dict]:
    """百度搜索，支持多种结果解析模式"""
    results = []
    for page in range(pages):
        pn = page * 10
        url = f"https://www.baidu.com/s?wd={quote_plus(query)}&pn={pn}&rn=10"
        html = http_get(url)
        if not html:
            continue
        soup = BeautifulSoup(html, "html.parser")

        # 尝试多种百度结果容器选择器
        selectors = [
            ("div.result", "h3 a", "div.c-abstract, div span"),
            ("div.result-op", "h3 a", "div.c-abstract, p"),
            (".c-container", ".t a, h3 a", ".c-abstract, .content-right_8Zs40"),
            ("[id*='result']", "h3 a, .t a", ""),
        ]
        found = False
        for container_sel, title_sel, snippet_sel in selectors:
            items = soup.select(container_sel)
            if not items:
                continue
            for div in items:
                a = div.select_one(title_sel)
                if not a:
                    continue
                title = a.get_text(strip=True)
                href = a.get("href", "")
                # 百度链接需要从搜索结果中解析真实URL
                if "baidu.com" in href:
                    real_url = div.select_one("a[href*='www.baidu.com/link?url'], a[data-url]")
                    if real_url:
                        href = real_url.get("href", href)
                snippet_parts = []
                if snippet_sel:
                    for sel in snippet_sel.split(", "):
                        for el in div.select(sel):
                            t = el.get_text(strip=True)
                            if t:
                                snippet_parts.append(t)
                snippet = " | ".join(snippet_parts[:2])
                if len(snippet) > 150:
                    snippet = snippet[:150] + "..."
                if href and title:
                    results.append({"title": title, "url": href,
                                   "snippet": snippet, "source": "Baidu"})
                    found = True
            if found:
                break

        # 百度反爬强，从整个HTML用正则提取
        if not found:
            for match in re.finditer(
                r'<h3[^>]*class="[^"]*t[^"]*"[^>]*>.*?<a[^>]+href="(https?://[^"]+)"[^>]*>([^<]{5,200})</a>',
                html, re.DOTALL
            ):
                results.append({
                    "title": match.group(2).strip(),
                    "url": match.group(1),
                    "snippet": "", "source": "Baidu(regex)"
                })
        time.sleep(1.5)
    return results


def auto_detect_category(query: str) -> list[str]:
    """根据查询内容自动判断类别"""
    query_lower = query.lower()

    # 学术论文关键词
    academic_kw = ["论文", "paper", "研究", "博士", "硕士", "journal", "citation",
                   "arxiv", "doi", "学术", "发表", "导师", "毕业", "课题"]
    # 音乐关键词
    music_kw = ["歌词", "歌名", "歌手", "作曲", "编曲", "专辑", "专辑", "试听",
                "song", "music", "这首", "那首", "播放", "作曲", "原唱"]
    # 公司人物关键词
    company_kw = ["公司", "ceo", "cto", "融资", "估值", "上市", "管理层", "创始人",
                  "founder", "funding", "投资", "并购", "conference", "财报"]
    # 技术关键词
    tech_kw = ["github", "code", "api", "bug", "python", "javascript", "开源",
               "runtime", "framework", "library", "stack overflow"]
    # 影视关键词
    movie_kw = ["电影", "影评", "导演", "演员", "豆瓣", "IMDb", "片长", "预告",
                "movie", "series", "tvb", "综艺", "电视剧"]

    scores = {}
    for kw in academic_kw:
        scores.setdefault("学术论文", 0)
        if kw in query_lower:
            scores["学术论文"] += 1
    for kw in music_kw:
        scores.setdefault("音乐", 0)
        if kw in query_lower:
            scores["音乐"] += 1
    for kw in company_kw:
        scores.setdefault("公司人物", 0)
        if kw in query_lower:
            scores["公司人物"] += 1
    for kw in tech_kw:
        scores.setdefault("技术", 0)
        if kw in query_lower:
            scores["技术"] += 1
    for kw in movie_kw:
        scores.setdefault("影视", 0)
        if kw in query_lower:
            scores["影视"] += 1

    if not scores or max(scores.values()) == 0:
        return ["通用"]

    top_score = max(scores.values())
    top_cats = [k for k, v in scores.items() if v == top_score]
    return top_cats if len(top_cats) <= 2 else ["通用"]


def scrape_vertical_platform(platform: dict, query: str) -> dict:
    """抓取单个垂直平台"""
    pid = platform["id"]
    name = platform["name"]
    url_template = platform["url"]
    rate_limit = platform.get("rate_limit_ms", 500)

    results = {
        "platform": name,
        "id": pid,
        "url": url_template,
        "items": [],
        "errors": [],
        "niche_findings": [],
        "raw_snippets": [],
    }

    try:
        url = url_template.replace("{QUERY}", quote_plus(query))
        for var in ["{START}", "{PAGE}"]:
            if var in url:
                pages = platform.get("search_depth", 1)
                all_html = ""
                for p in range(pages):
                    page_url = url.replace(var, str(p * 10 if "START" in var else p * 10))
                    html = http_get(page_url)
                    if html:
                        all_html += html
                    time.sleep(rate_limit / 1000)
                html = all_html
        else:
            html = http_get(url)

        if not html:
            results["errors"].append(f"无法获取页面")
            return results

        soup = BeautifulSoup(html, "html.parser")
        results["raw_snippets"] = _extract_by_platform(soup, pid, query)

        # 识别小众信息
        niche_keywords = [
            "独家", "内部", "据称", "知情人士", "小众", "冷门", "罕见",
            "争议", "丑闻", "离职", "裁员", "高管", "变动", "预警",
            "风险", "亏损", "破发", "套现", "减持", "受限",
            "rare", "obscure", "hidden", "leaked", "rumor",
            "controvers", "scandal", "departure", "layoff",
        ]
        for item in results["raw_snippets"]:
            text = str(item).lower()
            for kw in niche_keywords:
                if kw.lower() in text:
                    results["niche_findings"].append(item)
                    break

    except Exception as e:
        results["errors"].append(str(e))

    time.sleep(rate_limit / 1000)
    return results


def _extract_by_platform(soup: BeautifulSoup, pid: str, query: str) -> list[str]:
    """根据平台ID选择最佳提取策略"""
    snippets = []

    # 通用提取策略
    generic_selectors = [
        "h1", "h2", "h3", "h4",
        "a[href]", ".result-title", ".title", ".name",
        ".snippet", ".description", ".abstract", ".summary",
        ".content", ".text", ".description",
        "article", ".post", ".item",
    ]

    platform_selectors = {
        "bing": ["li.b_algo h2 a", "li.b_algo div.b_caption p"],
        "baidu": ["div.result h3 a", "div.result p"],
        "bing_news": ["div.news-title a", "div.news-item"],
        "cnki": [".result-list .article", ".article-item", ".title a", ".abstract"],
        "baidu_xueshu": ["dl.item .dtanji a", "dl.item .dd", ".result"],
        "google_scholar": ["#gs_res_ccl_mid .gs_r", ".gs_ri", "h3.gs_rt a"],
        "arxiv": [".arxiv-results .arxiv-result", ".abstract"],
        "semantic_scholar": [".paper", ".search-result"],
        "douban_music": [".item", ".subject", ".title", ".rating_n"],
        "music_163": [".srch", ".item", ".ztag", ".cnt"],
        "qqmusic": [".song", ".item"],
        "spotify": ["[data-testid]"],
        "apple_music": [".grid-item", ".search-results__entity"],
        "douban_movie": [".item", ".title", ".rating_n", ".subject"],
        "imdb": [".findResult", ".result_text", ".lister-item"],
        "maoyan": [".movie-list .movie", ".film-info"],
        "github": [".repo-list-item", ".Box-row", ".flex-items-center"],
        "stackoverflow": [".question-summary", ".s-post-summary", ".answer"],
        "xueqiu": [".stock-item", ".search-item", ".content"],
        "zhihu": [".List-item", ".SearchResult-MainText", ".content"],
        "weibo": [".card-feed", ".content", ".txt"],
        "tianyancha": [".company-item", ".name", ".base-info"],
        "glassdoor": [".employer-card", ".job-listing"],
    }

    selectors = platform_selectors.get(pid, generic_selectors)
    seen = set()
    for sel in selectors:
        for el in soup.select(sel):
            text = el.get_text(separator=" ", strip=True)
            if text and text not in seen and len(text) > 15:
                seen.add(text)
                snippets.append(text)

    return list(snippets)[:50]


def deep_search(query: str, categories: list[str] | None = None,
                depth: int = 2, max_pages: int = 3,
                output_file: str | None = None) -> str:
    """主搜索流程"""
    start_time = time.time()

    print(f"\n{'='*60}")
    print(f"  🔍 深度搜索: {query}")
    print(f"{'='*60}")

    # 加载平台配置
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, encoding="utf-8") as f:
            config = json.load(f)
    else:
        config = {"categories": {}}

    # 自动判断类别
    if not categories:
        categories = auto_detect_category(query)
        print(f"  📂 自动识别类别: {' + '.join(categories)}")

    # 第一层：搜索引擎
    print(f"\n  📡 第一层：搜索引擎纵深搜索...")
    bing_results = search_bing(query, pages=min(max_pages, 3))
    baidu_results = search_baidu(query, pages=min(max_pages, 2))
    all_bing_urls = [r["url"] for r in bing_results[:15]]
    all_baidu_urls = [r["url"] for r in baidu_results[:10]]

    # 从搜索结果中提取额外URL（深度发现）
    deep_urls = []
    for r in bing_results + baidu_results:
        url = r["url"]
        snippet = r.get("snippet", "")
        # 提取更多URL
        hrefs = re.findall(r'https?://[^\s<>"\']+', snippet)
        deep_urls.extend(hrefs[:3])
    deep_urls = list(set(deep_urls + all_bing_urls + all_baidu_urls))[:30]

    print(f"  ✅ Bing: {len(bing_results)} 条结果, 深度URL: {len(deep_urls)} 个")

    # 汇总搜索结果
    search_summary = _summarize_search_results(bing_results + baidu_results, query)

    # 第二层：垂直平台
    print(f"\n  🎯 第二层：垂直平台穿透搜索...")
    all_platform_results = {}

    for cat in categories:
        if cat not in config.get("categories", {}):
            continue
        platforms = config["categories"][cat].get("platforms", [])
        print(f"  📂 [{cat}] → {len(platforms)} 个平台")

        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {
                executor.submit(scrape_vertical_platform, p, query): p["name"]
                for p in platforms
            }
            for future in as_completed(futures):
                name = futures[future]
                try:
                    result = future.result()
                    all_platform_results[name] = result
                    niche_count = len(result.get("niche_findings", []))
                    item_count = len(result.get("raw_snippets", []))
                    print(f"    ✅ {name}: {item_count} 条, ⚡ 小众 {niche_count} 条")
                except Exception as e:
                    print(f"    ❌ {name}: {e}")

    # 第三层：深度URL抓取
    print(f"\n  🕸️ 第三层：深度URL内容提取...")
    deep_content = []
    for url in deep_urls[:10]:
        try:
            html = http_get(url)
            if html:
                soup = BeautifulSoup(html, "html.parser")
                # 提取正文文本
                for tag in soup.select("article, main, .content, .article-body, .post-content"):
                    text = tag.get_text(separator="\n", strip=True)
                    if len(text) > 100:
                        deep_content.append({
                            "url": url,
                            "text": text[:500],
                            "title": soup.title.string if soup.title else url
                        })
                        break
                time.sleep(0.5)
        except Exception:
            pass
    print(f"  ✅ 深度内容: {len(deep_content)} 页")

    # 第三.5层：Playwright真实浏览器搜索（JS渲染平台）
    browser_results = []
    if depth >= 2:
        print(f"\n  🌐 第三.5层：Playwright浏览器深度搜索...")
        browser_results = run_deep_browser_search(query, categories)
        for br in browser_results:
            if br.get("texts"):
                print(f"    ✅ {br['platform']}: {len(br['texts'])} 条文本 "
                      f"{'[截图]' if br.get('screenshot') else ''}")
            elif br.get("error"):
                print(f"    ⚠️  {br['platform']}: {br['error']}")

    # 生成报告
    report = _generate_report(query, categories, search_summary,
                               all_platform_results, deep_content,
                               browser_results, time.time() - start_time)

    if output_file:
        Path(output_file).write_text(report, encoding="utf-8")
        print(f"\n  💾 报告已保存: {output_file}")

    print(report)
    return report


def _summarize_search_results(results: list[dict], query: str) -> dict:
    """汇总搜索结果"""
    if not results:
        return {"total": 0, "top_sources": [], "key_findings": []}

    # 提取出现频率最高的域名
    from collections import Counter
    domains = [r["url"].split("/")[2] for r in results if "/" in r["url"]]
    top_domains = Counter(domains).most_common(8)

    # 提取关键发现
    key_findings = []
    for r in results[:20]:
        snippet = r.get("snippet", "")
        if len(snippet) > 30:
            key_findings.append(f"[{r['source']}] {r['title']}: {snippet[:150]}")

    return {
        "total": len(results),
        "top_domains": top_domains,
        "key_findings": key_findings[:15],
    }


def _generate_report(query: str, categories: list[str],
                     search_summary: dict,
                     platform_results: dict,
                     deep_content: list[dict],
                     browser_results: list[dict] | None = None,
                     elapsed: float = 0.0) -> str:
    """生成Markdown报告"""
    lines = []
    lines.append(f"# 🔍 深度搜索报告")
    lines.append(f"")
    lines.append(f"**查询**: {query}")
    lines.append(f"**类别**: {' + '.join(categories)}")
    lines.append(f"**时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"**耗时**: {elapsed:.1f}秒")
    lines.append(f"")
    lines.append(f"---")
    lines.append(f"")

    # 搜索引擎发现
    lines.append(f"## 📡 第一层：搜索引擎发现")
    lines.append(f"")
    lines.append(f"共发现 **{search_summary.get('total', 0)}** 条相关内容")
    if search_summary.get("top_domains"):
        lines.append(f"")
        lines.append(f"**高频来源**:")
        for domain, count in search_summary["top_domains"]:
            lines.append(f"- {domain} ({count}次)")
    lines.append(f"")
    if search_summary.get("key_findings"):
        lines.append(f"**关键发现**:")
        for f in search_summary["key_findings"][:10]:
            lines.append(f"- {f}")
    lines.append(f"")

    # 垂直平台发现
    lines.append(f"## 🎯 第二层：垂直平台挖掘")
    lines.append(f"")

    for name, result in platform_results.items():
        items = result.get("raw_snippets", [])
        niche = result.get("niche_findings", [])
        errors = result.get("errors", [])

        if not items and not niche:
            if errors:
                lines.append(f"### {name}  ❌ {errors[0]}")
            continue

        lines.append(f"### {name}  ({len(items)}条)")
        if niche:
            lines.append(f"")
            lines.append(f"⚡ **小众信息** ({len(niche)}条):")
            for n in niche[:5]:
                lines.append(f"- {n[:200]}")
        if items:
            lines.append(f"")
            lines.append(f"**内容摘要**:")
            for item in items[:8]:
                lines.append(f"- {item[:200]}")
        lines.append(f"")

    # 深度内容
    if deep_content:
        lines.append(f"## 🕸️ 第三层：深度内容页")
        lines.append(f"")
        for page in deep_content[:5]:
            lines.append(f"### [{page['title']}]({page['url']})")
            lines.append(f"")
            lines.append(f"```")
            lines.append(f"{page['text'][:400]}")
            lines.append(f"```")
            lines.append(f"")

    # Playwright浏览器层
    if browser_results:
        lines.append(f"## 🌐 Playwright浏览器深度层")
        lines.append(f"")
        for br in browser_results:
            if br.get("error"):
                lines.append(f"### {br['platform']}  ⚠️ {br['error']}")
                continue
            lines.append(f"### {br['platform']}  ({len(br.get('texts', []))}条)")
            if br.get("screenshot"):
                lines.append(f"![{br['platform']}](file://{br['screenshot']})")
            for txt in br.get("texts", [])[:10]:
                if len(txt) > 10:
                    lines.append(f"- {txt[:200]}")
            lines.append(f"")

    # 高价值结论
    lines.append(f"## 💎 高价值结论")
    lines.append(f"")
    all_niche = []
    for name, result in platform_results.items():
        all_niche.extend(result.get("niche_findings", []))
    if all_niche:
        lines.append(f"**小众信息汇总** (共{len(all_niche)}条):")
        for i, n in enumerate(all_niche[:10], 1):
            lines.append(f"{i}. {n[:300]}")
    else:
        lines.append(f"_本次搜索未发现明显的小众信息，建议进一步人工深入特定平台。_")
    lines.append(f"")
    lines.append(f"---")
    lines.append(f"*由 Deep Search 自动生成 | {datetime.now().strftime('%Y-%m-%d %H:%M')}]*")

    return "\n".join(lines)


# ── Playwright CLI 辅助 ────────────────────────────────────

def playwright_search(query: str, platform_url: str, session: str = "deepsearch") -> dict:
    """
    使用playwright-cli在真实浏览器中打开平台并提取内容。
    返回 {"html": ..., "text": ..., "snapshot": ..., "error": ...}
    适合JS渲染的网站：LinkedIn, 雪球, 知乎, 网易云音乐等。
    """
    import shutil, subprocess, tempfile

    # 1. 找playwright-cli路径
    pcli = shutil.which("playwright-cli")
    if not pcli:
        try:
            npm_bin = subprocess.check_output(
                ["npm", "bin", "-g"], text=True, timeout=10
            ).strip()
            pcli = os.path.join(npm_bin, "playwright-cli")
        except Exception:
            return {"error": "playwright-cli not found. 请先: npm install -g @playwright/cli"}

    if not os.path.exists(pcli):
        return {"error": f"playwright-cli not found at: {pcli}"}

    url = platform_url.replace("{QUERY}", quote_plus(query))
    snap_file = tempfile.NamedTemporaryFile(suffix=".yaml", delete=False, mode="w")
    snap_path = snap_file.name
    snap_file.close()

    try:
        # 2. 打开页面（等待JS加载）
        subprocess.run(
            [pcli, "-s", session, "open", url],
            capture_output=True, text=True, timeout=30
        )
        # 3. 等内容加载
        time.sleep(3)
        # 4. 截图保存
        screenshot_path = snap_path.replace(".yaml", ".png")
        subprocess.run(
            [pcli, "-s", session, "screenshot", "--filename", screenshot_path],
            capture_output=True, text=True, timeout=20
        )
        # 5. 提取快照
        subprocess.run(
            [pcli, "-s", session, "snapshot", "--filename", snap_path],
            capture_output=True, text=True, timeout=20
        )
        # 6. 关闭浏览器
        subprocess.run(
            [pcli, "-s", session, "close"],
            capture_output=True, text=True, timeout=10
        )

        # 读取结果
        snap_content = ""
        try:
            snap_content = Path(snap_path).read_text(encoding="utf-8", errors="ignore")
        except Exception:
            pass

        screenshot_exists = os.path.exists(screenshot_path)

        return {
            "url": url,
            "snapshot": snap_content,
            "screenshot": screenshot_path if screenshot_exists else None,
            "error": None,
        }
    except subprocess.TimeoutExpired:
        return {"error": "Browser timeout", "url": url}
    except Exception as e:
        return {"error": str(e), "url": url}
    finally:
        # 清理临时文件
        for f in [snap_path, snap_path.replace(".yaml", ".png")]:
            try:
                if os.path.exists(f):
                    os.remove(f)
            except Exception:
                pass


def run_deep_browser_search(query: str, categories: list[str]) -> list[dict]:
    """
    对关键平台启动真实浏览器搜索，返回结构化结果。
    这是"深度"的终极手段——真实JS渲染+截图。
    """
    # 需要Playwright的关键平台（JS渲染/反爬严格）
    playwright_platforms = {
        "linkedin": "https://www.google.com/search?q=site:linkedin.com+{QUERY}",
        "xueqiu": "https://xueqiu.com/search?q={QUERY}",
        "music_163": "https://music.163.com/#/search/m/?s={QUERY}&type=1",
        "douban_music": "https://music.douban.com/subject_search?search_text={QUERY}",
        "zhihu": "https://www.zhihu.com/search?type=content&q={QUERY}",
        "douban_movie": "https://movie.douban.com/subject_search?search_text={QUERY}",
        "weibo": "https://s.weibo.com/weibo?q={QUERY}",
        "spotify": "https://open.spotify.com/search/{QUERY}",
    }

    relevant = []
    for cat in categories:
        cat_map = {
            "公司人物": ["linkedin", "xueqiu"],
            "音乐": ["music_163", "douban_music", "spotify"],
            "影视": ["douban_movie"],
            "新闻": ["zhihu", "weibo"],
        }
        relevant.extend(cat_map.get(cat, []))

    results = []
    for pid in set(relevant):
        if pid in playwright_platforms:
            url = playwright_platforms[pid]
            result = playwright_search(query, url, session=f"ds_{pid}")
            if result.get("snapshot") or result.get("screenshot"):
                # 从快照提取文本
                soup = BeautifulSoup(result["snapshot"], "html.parser")
                texts = [t.get_text(strip=True) for t in soup.find_all(["a", "p", "span"])
                         if t.get_text(strip=True)]
                results.append({
                    "platform": pid,
                    "url": result["url"],
                    "texts": texts,
                    "screenshot": result.get("screenshot"),
                    "error": result.get("error"),
                })
            elif result.get("error"):
                results.append({"platform": pid, "error": result["error"]})
    return results


# ── 命令行入口 ────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Deep Search 深度搜索")
    parser.add_argument("query", nargs="?", help="搜索关键词")
    parser.add_argument("--category", "-c", nargs="+",
                        help="指定类别: 通用/公司人物/学术论文/音乐/影视/技术/新闻")
    parser.add_argument("--output", "-o", help="输出文件路径")
    parser.add_argument("--depth", "-d", type=int, default=2,
                        help="搜索深度 (1-3, 默认2)")
    parser.add_argument("--max-pages", "-m", type=int, default=3,
                        help="每个引擎最大页数 (默认3)")
    parser.add_argument("--interactive", action="store_true",
                        help="交互模式")
    parser.add_argument("--no-cache", action="store_true",
                        help="禁用缓存，强制重新获取")

    args = parser.parse_args()

    if args.no_cache:
        import shutil
        shutil.rmtree(CACHE_DIR, ignore_errors=True)
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        print("缓存已清空")

    if args.interactive:
        print("🔄 交互模式（暂不支持，输入 quit 退出）")
        while True:
            try:
                q = input("\n请输入搜索内容: ").strip()
                if q in ("quit", "exit", "q"):
                    break
                if q:
                    deep_search(q, depth=args.depth, max_pages=args.max_pages)
            except (EOFError, KeyboardInterrupt):
                break
        return

    if not args.query:
        parser.print_help()
        print("\n示例:")
        print("  python deep_search.py '高通公司 管理层 动态'")
        print("  python deep_search.py '歌词找歌 只记得这一句' --category music")
        print("  python deep_search.py '某教授 论文 AI' --category academic")
        sys.exit(0)

    deep_search(
        query=args.query,
        categories=args.category,
        depth=min(max(args.depth, 1), 3),
        max_pages=min(max(args.max_pages, 1), 5),
        output_file=args.output,
    )


if __name__ == "__main__":
    main()
