#!/usr/bin/env python3
"""
CBDB Person Lookup Script
查询中国历代人物传记资料库（CBDB）中的历史人物信息

用法 Usage:
    python cbdb_lookup.py <姓名> [别名1] [别名2] ...
    python cbdb_lookup.py --id <人物ID>

输出:
    - 找到时：结构化摘要 + 可访问链接（Markdown 格式）
    - 未找到或接口不可达时：明确的失败说明 + 替代来源建议

数据授权: CC BY-NC-SA 4.0 © China Biographical Database
"""

import sys
import json
import urllib.request
import urllib.parse
import argparse

CBDB_API_BASE = "https://cbdb.fas.harvard.edu/cbdbapi/person"
CBDB_HTML_BASE = "https://cbdb.fas.harvard.edu/cbdbapi/person"
TIMEOUT_SECONDS = 10


# ---------------------------------------------------------------------------
# 网络请求
# ---------------------------------------------------------------------------

def _get_json(params: dict) -> dict | None:
    """发送 GET 请求并返回 JSON 数据；失败时返回 None 并输出原因。"""
    qs = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    url = f"{CBDB_API_BASE}?{qs}"
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body)
    except urllib.error.HTTPError as e:
        # 404 = 未找到，正常情况，静默处理
        if e.code == 404:
            return {"_http_404": True, "_url": url}
        # 其他 HTTP 错误
        return {"_http_error": e.code, "_url": url}
    except urllib.error.URLError as e:
        return {"_network_error": str(e.reason), "_url": url}
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return {"_parse_error": str(e), "_url": url}


def fetch_by_name(name: str) -> dict | None:
    """按姓名查询；JSON mode 仅返回第一个匹配结果。"""
    return _get_json({"name": name, "mode": "json"})


def fetch_by_id(person_id: int | str) -> dict | None:
    """按 CBDB 人物 ID 精确查询。"""
    return _get_json({"id": person_id, "mode": "json"})


# ---------------------------------------------------------------------------
# 数据解析
# ---------------------------------------------------------------------------

def _safe(obj, *keys, default=""):
    """安全取多层嵌套键值，找不到时返回 default。"""
    for key in keys:
        if not isinstance(obj, dict):
            return default
        obj = obj.get(key, default)
    return obj if obj != "" else default


def _list_of(obj, *keys) -> list:
    """取嵌套键值并确保返回 list；单个 dict 时包装为列表。"""
    val = _safe(obj, *keys, default=[])
    if isinstance(val, dict):
        return [val]
    if isinstance(val, list):
        return val
    return []


def parse_person(data: dict) -> dict | None:
    """从 API JSON 响应中提取关键字段，返回扁平字典。失败返回 None。"""
    # 检测错误状态
    if any(k.startswith("_") for k in data):
        return None

    # 检测 API 级错误（含 merge_hint）
    if "error" in data:
        err = data["error"]
        result = {"_error": True, "code": err.get("code"), "message": err.get("message", "")}
        hint = err.get("merge_hint")
        if hint:
            result["_merge_to"] = hint.get("merged_to_person_id")
        return result

    person = _safe(data, "Package", "PersonAuthority", "PersonInfo", "Person")
    if not person:
        return None

    basic = _safe(person, "BasicInfo", default={})
    person_id = _safe(basic, "PersonId")
    ch_name  = _safe(basic, "ChName")
    eng_name = _safe(basic, "EngName")
    dynasty  = _safe(basic, "DynastyName")
    index_year = _safe(basic, "IndexYear")  # 生年或活跃年
    death_year = _safe(basic, "DeathYear")
    gender   = _safe(basic, "Gender")

    # 别名（字、号等）
    aliases = [
        a.get("AliasName", "") for a in _list_of(person, "PersonAliases", "Alias")
        if a.get("AliasName")
    ]

    # 任官记录（前 3 条）
    postings = []
    for p in _list_of(person, "PersonPostings", "Posting")[:3]:
        office = p.get("OfficeName") or p.get("OfficeTitle", "")
        year   = p.get("EntryYear", "")
        if office:
            postings.append(f"{office}({year})" if year else office)

    # 社会关系（前 3 条）
    associations = []
    for a in _list_of(person, "PersonSocialAssociation", "Association")[:3]:
        assoc_type = a.get("AssocTypeName", "")
        assoc_name = a.get("AssocName", "")
        if assoc_type and assoc_name:
            associations.append(f"{assoc_type}：{assoc_name}")

    # 籍贯 / 活动地（第一条）
    addresses = _list_of(person, "PersonAddresses", "Address")
    hometown = ""
    if addresses:
        hometown = addresses[0].get("AddressName") or addresses[0].get("PlaceName", "")

    return {
        "id"          : person_id,
        "ch_name"     : ch_name,
        "eng_name"    : eng_name,
        "dynasty"     : dynasty,
        "index_year"  : index_year,
        "death_year"  : death_year,
        "gender"      : gender,
        "aliases"     : aliases,
        "postings"    : postings,
        "associations": associations,
        "hometown"    : hometown,
    }


# ---------------------------------------------------------------------------
# 输出格式化
# ---------------------------------------------------------------------------

def build_html_link(person_id: str) -> str:
    return f"{CBDB_HTML_BASE}?id={person_id}"


def build_json_link(person_id: str) -> str:
    return f"{CBDB_API_BASE}?id={person_id}&mode=json"


def format_markdown_summary(parsed: dict) -> str:
    """将解析后的人物数据格式化为 Markdown 摘要，包含可访问链接。"""
    pid = parsed["id"]
    lines = [
        f"### {parsed['ch_name']}（{parsed['eng_name']}）",
        f"- **CBDB ID**: {pid}",
        f"- **朝代**: {parsed['dynasty']}",
    ]

    years = []
    if parsed["index_year"]:
        years.append(f"生/活跃年：{parsed['index_year']}")
    if parsed["death_year"]:
        years.append(f"卒年：{parsed['death_year']}")
    if years:
        lines.append(f"- **年代**: {' | '.join(years)}")

    if parsed["aliases"]:
        lines.append(f"- **别名/字号**: {', '.join(parsed['aliases'])}")
    if parsed["hometown"]:
        lines.append(f"- **籍贯/活动地**: {parsed['hometown']}")
    if parsed["postings"]:
        lines.append(f"- **任官记录（节选）**: {' → '.join(parsed['postings'])}")
    if parsed["associations"]:
        lines.append(f"- **社会关系（节选）**: {' | '.join(parsed['associations'])}")

    lines += [
        f"- **查看链接**: [HTML]({build_html_link(pid)}) | [JSON]({build_json_link(pid)})",
        "> 数据来源：China Biographical Database，CC BY-NC-SA 4.0",
    ]
    return "\n".join(lines)


def format_not_found(names: list[str], reason: str = "") -> str:
    joined = "、".join(names)
    msg = [
        f"**CBDB 未检索到有效结果**：查询姓名 `{joined}`",
    ]
    if reason:
        msg.append(f"  原因：{reason}")
    msg += [
        "替代来源建议：",
        "  1. 正史本纪/列传（《三国志》《晋书》《宋书》《魏书》等）",
        "  2. 《资治通鉴》相关卷目",
        "  3. 高质量学术数据库（CNKI、JSTOR、哈佛 Hollis）",
        f"  4. CBDB 完整检索入口：https://input.cbdb.fas.harvard.edu/",
    ]
    return "\n".join(msg)


# ---------------------------------------------------------------------------
# 主查询逻辑
# ---------------------------------------------------------------------------

def lookup(names: list[str], force_id: int | None = None) -> str:
    """
    按名字列表轮询查询，找到第一个有效结果即返回 Markdown 摘要。
    force_id 优先直接按 ID 查询（适合已知 CBDB ID 时）。
    """
    # --- 强制 ID 查询 ---
    if force_id is not None:
        data = fetch_by_id(force_id)
        if data is None:
            return format_not_found([str(force_id)], "接口返回空响应")
        parsed = parse_person(data)
        if parsed and not parsed.get("_error"):
            return format_markdown_summary(parsed)
        err_msg = parsed.get("message", "") if parsed else ""
        return format_not_found([str(force_id)], err_msg or "ID 未找到")

    # --- 网络连通性预检（第一次请求失败即提前退出）---
    tried = []
    network_error = None

    for name in names:
        tried.append(name)
        data = fetch_by_name(name)

        # 网络/解析错误
        if data is None:
            network_error = "接口返回空响应"
            continue
        if "_network_error" in data:
            network_error = f"网络不可达：{data['_network_error']}"
            # 网络层失败，所有别名也会失败，直接退出
            break
        if "_parse_error" in data:
            network_error = f"响应解析失败：{data['_parse_error']}"
            continue
        if "_http_error" in data:
            network_error = f"HTTP {data['_http_error']}"
            continue
        if data.get("_http_404"):
            # 该名字不在库中，尝试下一个别名
            continue

        parsed = parse_person(data)

        # API 级错误：检查 merge_hint，自动跟随合并
        if parsed and parsed.get("_error"):
            merge_to = parsed.get("_merge_to")
            if merge_to:
                merged_data = fetch_by_id(merge_to)
                if merged_data:
                    merged_parsed = parse_person(merged_data)
                    if merged_parsed and not merged_parsed.get("_error"):
                        return format_markdown_summary(merged_parsed)
            continue

        if parsed:
            return format_markdown_summary(parsed)

    # 所有别名均失败
    reason = network_error or "所有提供的姓名/别名均未在数据库中检索到"
    return format_not_found(names, reason)


# ---------------------------------------------------------------------------
# CLI 入口
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="查询 CBDB 历史人物数据库并输出 Markdown 摘要"
    )
    parser.add_argument(
        "names",
        nargs="*",
        help="人物姓名及别名（可提供多个，按顺序轮询）",
    )
    parser.add_argument(
        "--id",
        dest="person_id",
        type=int,
        default=None,
        help="直接按 CBDB 人物 ID 查询（优先级高于姓名）",
    )
    args = parser.parse_args()

    if not args.names and args.person_id is None:
        parser.print_help()
        sys.exit(1)

    result = lookup(names=args.names or [], force_id=args.person_id)
    print(result)


if __name__ == "__main__":
    main()
