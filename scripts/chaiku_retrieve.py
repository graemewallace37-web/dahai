#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""确定性资料库检索 —— 按标签从 99 篇 chaiku 打分排序，输出可粘贴进过程检查点的 JSON。

用法：
  python3 chaiku_retrieve.py --tags 婚恋,证据,退婚 --top 8 --json
  python3 chaiku_retrieve.py --tags 重生 假千金 --top 5
  python3 chaiku_retrieve.py --tags 弹幕 --skill-root /path/to/skill --json

设计：
  - 不依赖 LLM；索引 + _meta.json + 篇名/题材命中打分
  - 输出 selected_names 供 process_guard 绑定 A 主对标
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import benchmark_sources  # noqa: E402

# 标签 → 同义扩展（仅 exact key 全量展开；禁止「词在别人列表里」连带整池）
TAG_EXPAND: Dict[str, List[str]] = {
    "婚恋": ["婚恋背叛", "离婚", "出轨", "背叛", "婚姻", "妻子", "丈夫", "婚礼"],
    "婚恋背叛": ["婚恋背叛", "离婚", "出轨", "背叛", "小三", "捉奸", "证据"],
    "证据": ["证据", "手机", "微信", "录音", "照片", "礼簿", "流水", "记录仪"],
    "退婚": ["退婚", "悔婚", "退亲", "和离", "冷静", "抽身", "体面"],
    "重生": ["重生", "重生复仇", "前世", "重活", "上一世"],
    "重生复仇": ["重生", "重生复仇", "前世", "对称", "报应"],
    "假千金": ["假千金", "真千金", "团宠", "雌竞", "假千金团宠"],
    "团宠": ["团宠", "假千金", "舅舅", "护短", "假千金团宠"],
    "弹幕": ["弹幕", "读心", "金手指", "心声", "金手指爽文"],
    "读心": ["读心", "弹幕", "心声", "金手指"],
    "金手指": ["金手指", "弹幕", "读心", "系统", "金手指爽文"],
    "合谋": ["合谋", "亲密圈合谋", "闺蜜", "嫂子", "室友", "素材"],
    "亲密圈": ["亲密圈合谋", "合谋", "闺蜜", "嫂子"],
    "做局": ["做局", "男频做局", "敲诈", "坑人", "反杀"],
    "男频": ["男频做局", "做局", "反杀"],
    "余韵": ["女频余韵", "余韵", "冷静", "抽身", "体面"],
    "女频余韵": ["女频余韵", "退婚", "余韵", "体面", "冷静", "霸总", "追妻", "火葬场", "失忆"],
    "霸总": ["霸总", "追妻", "火葬场", "失忆", "离婚", "女频余韵"],
    "追妻": ["追妻", "火葬场", "霸总", "离婚", "余韵", "女频余韵"],
    "火葬场": ["火葬场", "追妻", "霸总", "后悔", "女频余韵"],
    "双女主": ["双女主", "女子身", "替嫁", "身份", "身份反转", "身份错位整蛊"],
    "悬疑": ["悬疑", "谜", "案件"],
    "末世": ["末世", "脑洞", "丧尸"],
    "民俗": ["民俗怪谈", "怪谈", "狐狸"],
    "双男主": ["双男主", "纯爱", "暗恋", "强取豪夺", "宿命", "救赎", "白眼狼", "黑道", "视角反转", "双视角"],
    "纯爱": ["双男主", "纯爱", "暗恋", "宿命", "救赎"],
    "视角反转": ["视角反转", "双视角", "双男主", "信息差", "动机反转"],
}

# 标签偏好频向（强加权，避免「退婚」被泛婚恋淹没）
TAG_PREFERRED_GENRE: Dict[str, List[str]] = {
    "退婚": ["女频余韵"],
    "余韵": ["女频余韵"],
    "女频余韵": ["女频余韵"],
    "霸总": ["女频余韵"],
    "追妻": ["女频余韵"],
    "火葬场": ["女频余韵"],
    "双女主": ["身份错位整蛊"],
    "重生": ["重生复仇"],
    "重生复仇": ["重生复仇"],
    "假千金": ["假千金团宠"],
    "团宠": ["假千金团宠"],
    "弹幕": ["金手指爽文"],
    "读心": ["金手指爽文"],
    "金手指": ["金手指爽文"],
    "合谋": ["亲密圈合谋"],
    "亲密圈": ["亲密圈合谋"],
    "做局": ["男频做局"],
    "男频": ["男频做局"],
    "婚恋": ["婚恋背叛"],
    "婚恋背叛": ["婚恋背叛"],
    "证据": ["婚恋背叛"],
    "末世": ["末世脑洞"],
    "民俗": ["民俗怪谈"],
    "悬疑": ["悬疑"],
    "双男主": ["双男主"],
    "纯爱": ["双男主"],
    "视角反转": ["双男主"],
}

GENRE_KEYWORDS: Dict[str, List[str]] = {
    "婚恋背叛": ["婚恋", "离婚", "出轨", "背叛", "婚礼", "妻子", "丈夫", "小三", "证据"],
    "重生复仇": ["重生", "前世", "重活", "上一世", "报应"],
    "金手指爽文": ["弹幕", "读心", "金手指", "心声", "系统"],
    "假千金团宠": ["假千金", "真千金", "团宠", "雌竞", "舅舅"],
    "亲密圈合谋": ["合谋", "闺蜜", "嫂子", "室友", "素材", "流量"],
    "女频余韵": ["退婚", "余韵", "悔婚", "和离", "体面", "霸总", "追妻", "火葬场", "失忆"],
    "男频做局": ["做局", "敲诈", "坑人", "市场", "反杀"],
    "身份错位整蛊": ["整蛊", "脸盲", "认错", "身份", "双女主", "女子身", "替嫁", "身份反转"],
    "末世脑洞": ["末世", "丧尸", "脑洞"],
    "民俗怪谈": ["民俗", "怪谈", "狐狸", "鬼"],
    "悬疑": ["悬疑", "谜", "案件"],
    "双男主": ["双男主", "纯爱", "暗恋", "强取豪夺", "宿命", "救赎", "白眼狼", "黑道", "视角反转", "双视角"],
}

INDEX_ENTRY_RE = re.compile(
    r"-\s+\*\*(.+?)\*\*.*?"
    r"题材标注：\s*([^\n]+).*?"
    r"深读：`(?:references/)?chaiku/([^/`]+)/`",
    re.DOTALL,
)
ROUTE_HEADING_RE = re.compile(r"^##\s+(.+?)（\d+\s*篇）\s*$", re.MULTILINE)
ROUTE_ROW_RE = re.compile(r"^\|\s*([^|]+?)\s*\|", re.MULTILINE)


def _find_skill_root(explicit: Optional[str]) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    return DEFAULT_ROOT


def expand_tags(tags: List[str]) -> Set[str]:
    """精确 key 全量扩展；若标签只是别表中的词，仅挂上该 key 名，不吞并整池。"""
    out: Set[str] = set()
    for t in tags:
        t = t.strip()
        if not t:
            continue
        out.add(t)
        if t in TAG_EXPAND:
            out.update(TAG_EXPAND[t])
        else:
            # 反向：出现在某 expand 列表 → 只加 key，不加该 key 全部同义词
            for k, vals in TAG_EXPAND.items():
                if t in vals:
                    out.add(k)
        for g in TAG_PREFERRED_GENRE.get(t, []):
            out.add(g)
    return {x for x in out if x}


def parse_index(skill_root: Path) -> List[Dict[str, str]]:
    path = skill_root / "references" / "chaiku_index.md"
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    entries: List[Dict[str, str]] = []
    for m in INDEX_ENTRY_RE.finditer(text):
        title, genre, dirname = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
        entries.append(
            {
                "title": title,
                "genre": genre,
                "name": dirname if dirname.endswith("_副本") else f"{dirname}_副本",
                "source": "index",
            }
        )
    return entries


def parse_route_table(skill_root: Path) -> Dict[str, str]:
    """篇名（无_副本）→ 频向。"""
    path = skill_root / "references" / "chaiku_频向路由表.md"
    if not path.is_file():
        return {}
    text = path.read_text(encoding="utf-8", errors="replace")
    mapping: Dict[str, str] = {}
    current_genre = ""
    for line in text.splitlines():
        hm = ROUTE_HEADING_RE.match(line)
        if hm:
            current_genre = hm.group(1).strip()
            continue
        if not current_genre or not line.startswith("|"):
            continue
        if "篇目" in line or line.startswith("|---"):
            continue
        rm = ROUTE_ROW_RE.match(line)
        if rm:
            title = rm.group(1).strip()
            if title and title != "篇目":
                mapping[title] = current_genre
    return mapping


def scan_meta(skill_root: Path) -> List[Dict[str, str]]:
    root = skill_root / "references" / "chaiku"
    if not root.is_dir():
        return []
    out: List[Dict[str, str]] = []
    for d in sorted(root.iterdir()):
        if not d.is_dir() or not d.name.endswith("_副本"):
            continue
        genre = ""
        title = d.name.replace("_副本", "")
        meta = d / "_meta.json"
        if meta.is_file():
            try:
                data = json.loads(meta.read_text(encoding="utf-8"))
                genre = str(data.get("genre_detected") or "")
                title = str(data.get("title") or title)
            except Exception:
                pass
        out.append({"title": title, "genre": genre, "name": d.name, "source": "meta"})
    return out


def merge_catalog(skill_root: Path) -> List[Dict[str, str]]:
    by_name: Dict[str, Dict[str, str]] = {}
    for e in parse_index(skill_root):
        by_name[e["name"]] = e
    route = parse_route_table(skill_root)
    for e in scan_meta(skill_root):
        if e["name"] in by_name:
            cur = by_name[e["name"]]
            if not cur.get("genre") and e.get("genre"):
                cur["genre"] = e["genre"]
            if e.get("title"):
                cur["title"] = e["title"]
        else:
            by_name[e["name"]] = e
    # 路由表补 genre
    for name, item in by_name.items():
        bare = name.replace("_副本", "")
        if not item.get("genre") and bare in route:
            item["genre"] = route[bare]
        elif bare in route and route[bare] not in (item.get("genre") or ""):
            # 保留 meta/index genre，路由仅作补充词
            item["route_genre"] = route[bare]
    # 仅保留真实目录
    chaiku = skill_root / "references" / "chaiku"
    return [v for k, v in sorted(by_name.items()) if (chaiku / k).is_dir()]


def score_entry(entry: Dict[str, str], tags: Set[str], expanded: Set[str]) -> Tuple[int, List[str]]:
    score = 0
    reasons: List[str] = []
    title = entry.get("title") or ""
    genre = entry.get("genre") or ""
    name = entry.get("name") or ""
    route_g = entry.get("route_genre") or ""

    for t in tags:
        if t and t in title:
            score += 12
            reasons.append(f"标题命中:{t}")
        if t and t in genre:
            score += 10
            reasons.append(f"题材命中:{t}")
        if t and t in name:
            score += 10
            reasons.append(f"目录命中:{t}")

    # 扩展词弱加权（避免泛化淹没精确标签）
    for t in expanded:
        if len(t) < 2 or t in tags:
            continue
        if t in title:
            score += 2
        if t in genre or t == genre:
            score += 2
        if t in name:
            score += 1

    # 偏好频向强加权
    preferred: Set[str] = set()
    for t in tags:
        preferred.update(TAG_PREFERRED_GENRE.get(t, []))
    if preferred:
        if genre in preferred or route_g in preferred:
            score += 18
            reasons.append(f"偏好频向:{genre or route_g}")
        else:
            # 非偏好频向轻微降权（仍可因标题命中排前）
            score -= 3

    # 频向词表加权
    for g, kws in GENRE_KEYWORDS.items():
        if g == genre or g == route_g:
            hit = sum(1 for k in kws if k in expanded or k in tags)
            if hit:
                score += 3 + hit
                reasons.append(f"频向匹配:{g}")
            break

    # 用户标签直接等于频向名
    for t in tags:
        if t == genre or t == route_g:
            score += 14
            reasons.append(f"频向精确:{t}")

    return score, reasons


def _title_tokens(item: Dict[str, Any]) -> Set[str]:
    text = f"{item.get('title') or ''} {item.get('name') or ''}"
    tokens = set(re.findall(r"[一-鿿A-Za-z0-9]{2,6}", text))
    return {t for t in tokens if t not in {"副本", "一个", "我们", "他们", "之后"}}


def diversify_scored(scored: List[Dict[str, Any]], raw_tags: List[str], top: int) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """确定性多样性重排：第一名不动，后续降低同频向/同题名簇重复。"""
    limit = max(1, top)
    if not scored:
        return [], {
            "enabled": True,
            "primary_name": "",
            "secondary_names": [],
            "genres": [],
            "limits": {"top": limit, "same_genre_soft_limit": 0},
            "reasons": ["无命中，无法多样化"],
        }
    if limit <= 1 or len(scored) <= 1:
        selected = scored[:limit]
        return selected, {
            "enabled": True,
            "primary_name": selected[0]["name"] if selected else "",
            "secondary_names": [],
            "genres": [selected[0].get("genre") or ""] if selected else [],
            "limits": {"top": limit, "same_genre_soft_limit": 1},
            "reasons": ["命中数量过窄，保留原精准排序"],
        }

    distinct_genres = sorted({x.get("genre") or "未标注" for x in scored})
    soft_limit = 2 if top <= 5 else max(2, top // 3)
    selected: List[Dict[str, Any]] = [scored[0]]
    remaining = scored[1:]
    reasons = [f"第一名保留最高精准分：{scored[0]['name']}"]
    used_tokens = set(_title_tokens(scored[0]))

    while remaining and len(selected) < limit:
        genre_counts: Dict[str, int] = {}
        for item in selected:
            genre = item.get("genre") or "未标注"
            genre_counts[genre] = genre_counts.get(genre, 0) + 1

        def adjusted(row: Tuple[int, Dict[str, Any]]) -> Tuple[int, int, int, str]:
            idx, item = row
            genre = item.get("genre") or "未标注"
            penalty = 0
            if len(distinct_genres) >= 3 and genre_counts.get(genre, 0) >= soft_limit:
                penalty += 12 + genre_counts.get(genre, 0) * 3
            elif len(distinct_genres) >= 2 and genre_counts.get(genre, 0) >= soft_limit + 1:
                penalty += 6
            overlap = len(used_tokens.intersection(_title_tokens(item)))
            penalty += min(10, overlap * 2)
            # 分数相同/接近时优先新频向，其次保持原排序。
            novelty = 1 if genre_counts.get(genre, 0) == 0 else 0
            return (int(item["score"]) - penalty, novelty, -idx, item["name"])

        ranked = sorted(enumerate(remaining), key=adjusted, reverse=True)
        pick_idx, pick = ranked[0]
        selected.append(pick)
        used_tokens.update(_title_tokens(pick))
        remaining.pop(pick_idx)

    genres = [x.get("genre") or "未标注" for x in selected]
    if len(set(genres)) > 1:
        reasons.append("第 2 名起按频向/题名簇做确定性多样性重排")
    else:
        reasons.append("候选频向较窄，未强行混入低相关结果")
    return selected, {
        "enabled": True,
        "primary_name": selected[0]["name"],
        "secondary_names": [x["name"] for x in selected[1:]],
        "genres": genres,
        "limits": {"top": limit, "same_genre_soft_limit": soft_limit, "distinct_genres": len(distinct_genres)},
        "reasons": reasons,
        "raw_tags": raw_tags,
    }


def _score_local_entry(entry: Dict[str, Any], tags: Set[str], expanded: Set[str]) -> Tuple[int, List[str]]:
    score, reasons = score_entry(entry, tags, expanded)
    text = entry.get("_search_text") or ""
    for t in tags:
        if t and t in text:
            score += 6
            reasons.append(f"正文命中:{t}")
    for t in expanded:
        if len(t) >= 2 and t not in tags and t in text:
            score += 1
    if entry.get("source_type") == "local":
        score += 18
        reasons.insert(0, "用户显式指定本地对标源")
    if int(entry.get("text_chars") or 0) < 300:
        score -= 5
        reasons.append("本地文本偏短")
    return score, reasons


def _rank_selected(scored: List[Dict[str, Any]], raw_tags: List[str], top: int, diversity: bool) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    scored.sort(key=lambda x: (-int(x["score"]), x["name"]))
    if diversity:
        return diversify_scored(scored, raw_tags, top)
    selected = scored[: max(1, top)]
    return selected, {
        "enabled": False,
        "primary_name": selected[0]["name"] if selected else "",
        "secondary_names": [x["name"] for x in selected[1:]],
        "genres": [x.get("genre") or "未标注" for x in selected],
        "limits": {"top": max(1, top)},
        "reasons": ["--no-diversity：保留原始分数排序"],
        "raw_tags": raw_tags,
    }


def retrieve(
    skill_root: Path,
    tags: List[str],
    top: int = 8,
    diversity: bool = True,
    source: str = "builtin",
    local_source: Optional[Path] = None,
) -> Dict[str, Any]:
    source_mode = source or "builtin"
    raw_tags = [t.strip() for t in tags if t and t.strip()]
    expanded = expand_tags(raw_tags)
    builtin_catalog = merge_catalog(skill_root)
    scored: List[Dict[str, Any]] = []

    if source_mode == "local":
        if local_source is None:
            raise ValueError("--source local 需要提供 --local-source")
        catalog = benchmark_sources.build_local_catalog(Path(local_source))
        for e in catalog:
            sc, reasons = _score_local_entry(e, set(raw_tags), expanded)
            if sc <= 0:
                sc = 1
            scored.append(
                {
                    "name": e["name"],
                    "title": e.get("title") or e["name"].replace("_副本", ""),
                    "genre": e.get("genre") or "",
                    "source_type": "local",
                    "format": e.get("format") or "local",
                    "path": e.get("path") or e.get("abs_path") or "",
                    "abs_path": e.get("abs_path") or e.get("path") or "",
                    "score": sc,
                    "reasons": reasons[:6],
                }
            )
        catalog_size = len(catalog)
    elif source_mode == "builtin":
        catalog = builtin_catalog
        for e in catalog:
            sc, reasons = score_entry(e, set(raw_tags), expanded)
            if sc <= 0:
                continue
            scored.append(
                {
                    "name": e["name"],
                    "title": e.get("title") or e["name"].replace("_副本", ""),
                    "genre": e.get("genre") or e.get("route_genre") or "",
                    "source_type": "builtin",
                    "path": f"references/chaiku/{e['name']}/",
                    "score": sc,
                    "reasons": reasons[:5],
                }
            )
        catalog_size = len(catalog)
    else:
        raise ValueError(f"未知对标来源：{source_mode}")

    selected, diversity_info = _rank_selected(scored, raw_tags, top, diversity)
    result = {
        "source_mode": source_mode,
        "tags": raw_tags,
        "expanded_tags": sorted(expanded),
        "catalog_size": catalog_size,
        "hit_count": len(scored),
        "top": top,
        "selected": selected,
        "selected_names": [x["name"] for x in selected],
        "diversity": diversity_info,
        "skill_root": str(skill_root),
        "source_policy": {
            "local_requires_user_opt_in": True,
            "mixed_with_builtin": False,
        },
    }
    if source_mode == "local":
        result["local_source"] = str(Path(local_source).expanduser().resolve()) if local_source else ""
        result["local_catalog_size"] = catalog_size
        result["builtin_catalog_size"] = len(builtin_catalog)
    else:
        result["builtin_catalog_size"] = catalog_size
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description="确定性 chaiku 资料库检索")
    ap.add_argument(
        "--tags",
        nargs="+",
        required=True,
        help="检索标签（空格或逗号分隔均可）",
    )
    ap.add_argument("--top", type=int, default=8, help="返回前 N 条（默认 8）")
    ap.add_argument("--skill-root", default=None)
    ap.add_argument("--source", choices=["builtin", "local"], default="builtin", help="对标来源：默认内置 99 篇；local 需显式提供 --local-source")
    ap.add_argument("--local-source", default=None, help="用户显式提供的本地拆文档文件或目录")
    ap.add_argument("--no-diversity", action="store_true", help="关闭多样性重排，保留原始分数排序")
    ap.add_argument("--json", action="store_true")
    ap.add_argument(
        "--strict",
        action="store_true",
        help="无命中时 exit 1",
    )
    args = ap.parse_args()

    # 支持 "a,b,c" 或 多参数
    tags: List[str] = []
    for t in args.tags:
        tags.extend([x.strip() for x in re.split(r"[,，、]", t) if x.strip()])

    skill_root = _find_skill_root(args.skill_root)
    try:
        result = retrieve(
            skill_root,
            tags,
            top=args.top,
            diversity=not args.no_diversity,
            source=args.source,
            local_source=Path(args.local_source) if args.local_source else None,
        )
    except Exception as exc:
        if args.json:
            print(json.dumps({"source_mode": args.source, "verdict": "ERR", "selected_names": [], "actions": [str(exc)]}, ensure_ascii=False, indent=2))
        else:
            print(f"[chaiku_retrieve] ERR {exc}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[chaiku_retrieve] source={result['source_mode']} tags={result['tags']} hits={result['hit_count']} top={args.top}")
        for i, item in enumerate(result["selected"], 1):
            print(
                f"  {i}. {item['name']}  score={item['score']}  "
                f"genre={item['genre']}  path={item['path']}"
            )
        print("selected_names:", ", ".join(result["selected_names"]))
        print("（将上方 --json 完整输出粘贴进 过程检查点.md「检索证据」）")

    if args.strict and not result["selected_names"]:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
