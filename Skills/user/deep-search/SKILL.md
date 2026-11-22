# Deep Search 深度搜索 Skill

## 概述

**深度搜索**是一个跨平台垂直挖掘技能，通过搜索引擎（Google/Bing）层层深入，结合各领域的专业平台，挖掘普通搜索中被淹没的小众信息、高价值细节。

**核心理念**：别人搜到第一页就停了，你要钻进每个垂直平台挖到底。

## 触发词

深度搜索、深度挖掘、小众信息、垂直搜索、深度扒、深入查一查、帮我找这个、查一下这个、挖一下、扒一扒、查论文、找歌、找音乐、查公司背景、查管理层、查这个人、查这个公司

## 适用场景

| 类别 | 示例查询 |
|------|---------|
| 公司/人物 | "高通公司" / "某CEO背景" / "某公司融资历史" |
| 股票/投资 | "某股票" / "某公司财报" / "某行业动态" |
| 学术论文 | "某论文" / "某作者" / "某研究领域" |
| 音乐 | "某首歌" / "某段歌词找歌" / "某歌手" |
| 影视 | "某电影评价" / "某导演" |
| 技术/代码 | "某开源项目" / "某Bug" |

## 搜索架构（三层深度）

### 第一层：搜索引擎纵深
- Bing 首页 + 搜索结果（第1-3页）
- Google 搜索（第1-3页）
- 挖掘：搜索结果第2页之后的内容、评论区、Wiki引用来源

### 第二层：垂直平台穿透
根据查询类别，自动选择对应专业平台（见 config/platforms.json）：

**公司/人物类** → LinkedIn、Crunchbase、Glassdoor、天眼查、巨潮资讯、雪球
**学术论文类** → CNKI知网、百度学术、Google Scholar、Semantic Scholar、arXiv、PubMed
**音乐类** → 豆瓣音乐、网易云音乐、QQ音乐、Spotify、Apple Music、SoundCloud
**技术类** → GitHub、Stack Overflow、Hugging Face、arXiv
**新闻/事件类** → Bing News、Google News、微博热搜、知乎

### 第三层：深度内容提取
- 进入每个平台后，自动读取搜索结果列表和详情页
- 提取：冷门评论、隐藏细节、小众评价、非主流观点
- 交叉验证：同一信息在多个平台的表现是否一致

## 使用方式

### 快速启动（自动识别类别）
```
python scripts/deep_search.py "查询内容"
```

### 指定类别搜索
```
python scripts/deep_search.py "查询内容" --category music
python scripts/deep_search.py "查询内容" --category academic
python scripts/deep_search.py "查询内容" --category company
python scripts/deep_search.py "查询内容" --category tech
```

### 输出选项
```
python scripts/deep_search.py "查询内容" --output report.md
python scripts/deep_search.py "查询内容" --max-pages 10  # 最大搜索页数
python scripts/deep_search.py "查询内容" --depth 3       # 搜索深度（1-3）
```

### 交互式多轮搜索（高级）
```
python scripts/deep_search.py --interactive
```
进入交互模式，可逐步深入某个平台或方向。

## 平台矩阵（config/platforms.json）

```json
{
  "通用": ["bing", "google", "bing_news"],
  "公司人物": ["linkedin", "crunchbase", "tianyancha", "xueqiu", "eastmoney"],
  "学术论文": ["cnki", "baidu_xueshu", "google_scholar", "semantic_scholar", "arxiv", "pubmed"],
  "音乐": ["douban_music", "music_163", "qqmusic", "spotify", "apple_music", "soundcloud"],
  "影视": ["douban_movie", "maoyan", "imdb", "letterboxd"],
  "技术": ["github", "stackoverflow", "huggingface"],
  "新闻": ["weibo", "zhihu", "toutiao"]
}
```

## 输出格式

深度搜索报告包含：
1. **概览**：查询主题、基本信息
2. **搜索引擎层发现**：主要来源、共识观点
3. **垂直平台层挖掘**：
   - 各平台发现（按重要性排序）
   - 小众信息特别标注 ⚡
   - 被忽视的细节特别标注 👁️
4. **交叉验证**：不同平台的一致性分析
5. **高价值结论**：提炼出3-5条最有价值的发现

## 技术依赖

- Python 3.8+
- playwright-cli（浏览器自动化）
- requests（HTTP请求）
- BeautifulSoup4（HTML解析）
- 支持 Windows/macOS/Linux

## 踩坑经验

### 搜索引擎 HTTP 请求踩坑

- **Bing 返回 HTML 但无搜索结果**：`Accept-Encoding: gzip, deflate, br` 中若 brotli 未装会导致解压失败，结果为空。修复：先 `pip install brotli`。
- **Bing 结果 href 是重定向 URL**：Bing 搜索结果的 `href` 是 `https://www.bing.com/ck/a?...&u=<base64>` 格式，需要先 HTML+URL 解码再 base64 解码得到真实 URL。但 Bing 的 base64 可能经过额外编码，`u=` 值的第一个字符是标记前缀，不是 base64 数据，需去掉后再解码。
- **百度/Google/LinkedIn 搜索返回空内容**：这些平台需要 JavaScript 渲染，HTTP 请求只能拿到外壳页面。必须通过 Playwright 真实浏览器来获取内容。
- **HTTP 搜索结果被缓存**：同一 URL 短时间内会命中缓存（1小时）。调试时加 `--no-cache` 强制刷新。

### Playwright 相关

- **playwright-cli snapshot 默认输出到文件**：需指定 `--filename=xxx.yaml`，然后读取文件才看到结果。
- **Playwright 适合的平台**：LinkedIn、雪球、知乎、网易云音乐、Spotify（均需 JS 渲染或登录状态）。

### 垂直平台

- **东方财富**：可直接 HTTP 抓取，但选择器需用 `.c-container` 系列而非 `div.result`。
- **Crunchbase/Glassdoor**：强反爬，优先用 Playwright。
- **CNKI 知网**：反爬严格，同 IP 短时间多次请求会被封，建议加 `rate_limit_ms: 3000`。
- **豆瓣/网易云音乐**：内容在 JS 中，HTTP 只能拿到框架，需 Playwright。

- 音乐平台多数需要登录才能完整访问，未登录状态优先读取公开搜索结果
- CNKI知网有反爬限制，单IP短时间多次请求会封禁，建议加延迟
- LinkedIn公开搜索有限，建议用Bing的site:linkedin.com搜索替代
- arXiv和Semantic Scholar API友好，优先用API而非网页抓取
