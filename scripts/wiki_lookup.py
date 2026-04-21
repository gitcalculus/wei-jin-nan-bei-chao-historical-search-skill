#!/usr/bin/env python3
"""
Wikipedia Fallback Lookup Script
当研究对象基础信息不足时，通过 Wikipedia（中文优先，英文备用）搜索并输出结构化摘要。

用法 Usage:
    python wiki_lookup.py <搜索关键词> [关键词2] ...
    python wiki_lookup.py 泰始律
    python wiki_lookup.py 谢安 "东晋"        # 多关键词组合搜索

触发条件:
    - 正史/学术来源中对该研究对象的记载少于 3 条独立事实。
    - CBDB 等专业数据库未返回有效结果。
    - 用户明确要求"先找基础信息"。

输出: Markdown 格式摘要，含标题、简介段落（≤300字）、条目链接，并标注 C 级来源。
"""

import sys
import json
import urllib.request
import urllib.parse
import argparse
import textwrap

TIMEOUT = 10

# Wikipedia API 端点
ZH_API = "https://zh.wikipedia.org/w/api.php"
EN_API = "https://en.wikipedia.org/w/api.php"

# 简介最大字符数（中文）
MAX_INTRO_CHARS = 300


# ---------------------------------------------------------------------------
# 网络请求
# ---------------------------------------------------------------------------

def _get_json(api: str, params: dict) -> dict | None:
    qs = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    url = f"{api}?{qs}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "HistoricalSearchSkill/1.0"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as e:
        return {"_network_error": str(e.reason)}
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return {"_parse_error": str(e)}


# ---------------------------------------------------------------------------
# 搜索：通过 opensearch 找候选标题
# ---------------------------------------------------------------------------

def search_titles(query: str, api: str, limit: int = 5) -> list[str]:
    """返回候选条目标题列表（opensearch 格式）。"""
    params = {
        "action": "opensearch",
        "search": query,
        "limit": limit,
        "format": "json",
        "redirects": "resolve",
    }
    data = _get_json(api, params)
    if not data:
        return []
    # 错误响应是 dict（含 _network_error 等 key）
    if isinstance(data, dict):
        return []
    # opensearch 成功响应是 list: [query, [titles], [descriptions], [urls]]
    if isinstance(data, list) and len(data) >= 2:
        return data[1] or []
    return []


# ---------------------------------------------------------------------------
# 获取简介：通过 extracts 取纯文本摘要
# ---------------------------------------------------------------------------

def fetch_intro(title: str, api: str) -> dict | None:
    """获取条目简介段落（纯文本，无 HTML）。返回 {title, extract, url} 或 None。"""
    params = {
        "action": "query",
        "prop": "extracts|info",
        "exintro": True,
        "explaintext": True,
        "inprop": "url",
        "titles": title,
        "format": "json",
        "redirects": 1,
    }
    data = _get_json(api, params)
    if not data or any(k.startswith("_") for k in data):
        return None

    pages = data.get("query", {}).get("pages", {})
    for page_id, page in pages.items():
        if page_id == "-1":
            return None
        extract = page.get("extract", "").strip()
        url = page.get("fullurl", "")
        if not url:
            encoded = urllib.parse.quote(page.get("title", title))
            host = "zh.wikipedia.org" if api == ZH_API else "en.wikipedia.org"
            url = f"https://{host}/wiki/{encoded}"
        return {
            "title": page.get("title", title),
            "extract": extract,
            "url": url,
        }
    return None


# ---------------------------------------------------------------------------
# 主查询逻辑
# ---------------------------------------------------------------------------

def lookup(keywords: list[str]) -> str:
    """
    查询顺序（专名优先，避免组合词命中错误条目）：
    1. 中文 Wikipedia，先用第一个关键词（通常是专名/人名）单独查询。
    2. 中文 Wikipedia，用所有关键词拼接组合查询。
    3. 中文 Wikipedia，其余关键词逐一查询。
    4. 英文 Wikipedia，重复上述顺序。
    5. 全部失败时返回明确失败说明。
    """
    combined_query = " ".join(keywords)
    first_kw = keywords[0]
    rest_kws = keywords[1:]

    attempts = []
    for api in (ZH_API, EN_API):
        attempts.append((api, first_kw))
        if len(keywords) > 1:
            attempts.append((api, combined_query))
        for kw in rest_kws:
            attempts.append((api, kw))
    # 去重，保持顺序
    seen = set()
    deduped = []
    for api, q in attempts:
        key = (api, q)
        if key not in seen:
            seen.add(key)
            deduped.append(key)

    last_network_error = None

    for api, query in deduped:
        titles = search_titles(query, api)
        if not titles:
            continue

        for title in titles[:3]:
            result = fetch_intro(title, api)
            if result and result.get("extract"):
                return _format_summary(result, keywords)
            if result is None:
                # 可能是网络问题
                last_network_error = f'获取条目"{title}"内容失败'

    reason = last_network_error or "在中文及英文 Wikipedia 中均未找到相关条目"
    return _format_not_found(keywords, reason)


# ---------------------------------------------------------------------------
# 格式化输出
# ---------------------------------------------------------------------------

def _truncate(text: str, max_chars: int) -> str:
    """截断文本到 max_chars 字符，在句子边界处断开。"""
    if len(text) <= max_chars:
        return text
    truncated = text[:max_chars]
    # 尝试在最后一个句号/换行处断开
    for sep in ("。", "\n", ".", " "):
        idx = truncated.rfind(sep)
        if idx > max_chars // 2:
            return truncated[: idx + 1] + "……"
    return truncated + "……"


def _format_summary(result: dict, keywords: list[str]) -> str:
    title   = result["title"]
    extract = _truncate(result["extract"], MAX_INTRO_CHARS)
    url     = result["url"]
    lang    = "中文" if "zh.wikipedia" in url else "英文"
    kw_str  = "、".join(keywords)

    lines = [
        f"### Wikipedia 摘要：{title}",
        f"> 搜索关键词：`{kw_str}` | 来源：{lang} Wikipedia（**C 级**，仅作基础信息参考，结论须以 A/B 级史料核验）",
        "",
        extract,
        "",
        f"- **条目链接**：{url}",
        "",
        "> **后续建议**：以上为维基百科摘要，请进一步检索《晋书》《三国志》《魏书》等正史或相关学术文献核验关键事实。",
    ]
    return "\n".join(lines)


def _format_not_found(keywords: list[str], reason: str) -> str:
    kw_str = "、".join(keywords)
    lines = [
        f"**Wikipedia 未检索到有效结果**：搜索关键词 `{kw_str}`",
        f"  原因：{reason}",
        "",
        "替代建议：",
        "  1. 调整关键词（尝试繁体字、异体写法或相关事件名称）",
        "  2. 直接检索 https://zh.wikipedia.org 或 https://en.wikipedia.org",
        "  3. 回退到正史（《晋书》《三国志》等）和 CBDB 数据库",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI 入口
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Wikipedia 历史研究辅助查询（基础信息不足时使用）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            示例:
              python wiki_lookup.py 泰始律
              python wiki_lookup.py 谢安 东晋
              python wiki_lookup.py "五服制罪"
        """),
    )
    parser.add_argument(
        "keywords",
        nargs="+",
        help="搜索关键词，可提供多个（自动组合及分别尝试）",
    )
    args = parser.parse_args()
    print(lookup(args.keywords))


if __name__ == "__main__":
    main()
