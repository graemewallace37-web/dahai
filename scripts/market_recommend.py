#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""热门短篇类型推荐 —— 结构化扫榜 + 按类型规划章数/字数 + 锁定选题。

本脚本不代替联网；联网由 agent 写入 JSON 后再排版/落盘。
**禁止**全局固定「默认 12 章 / 1.2 万」：章数与总字数按选题类型合理规划；
仅当用户显式指定 --chapters / --target-chars（或扫描 JSON 带 user_override）时覆盖。

硬约束（门禁）：
  - 单章 800–1400；全文 8000–30000
  - 章数 ≥10；上限由总字数反推（约 ceil(总字数/800)），最高 30
  - **先定总字数，再安排章数**（禁止 3 万字硬塞 15 章：15×1400≈2.1 万装不下）
用法：
  python3 market_recommend.py --fallback --out ./交付/市场扫榜推荐.md --json
  python3 market_recommend.py --from-json ./scan.json --out ./交付/市场扫榜推荐.md --json
  python3 market_recommend.py --from-json ./scan.json --select 1 --delivery ./交付 --json
  python3 market_recommend.py --fallback --select 2 --delivery ./交付 --chapters 14 --target-chars 14000 --json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

HERE = Path(__file__).resolve().parent

# 硬门禁对齐 process_guard / section_check
HARD_CHAPTERS_MIN = 10
# 3 万字 ÷ 单章下限 800 ≈ 38；取 30 为规划上限（单章均约 1000）
HARD_CHAPTERS_MAX = 30
HARD_CHARS_MIN = 8000
HARD_CHARS_MAX = 30000
SECTION_MIN = 800
SECTION_MAX = 1400
# 规划用单章均字（落在 800–1400 中段，避免顶格或贴下限）
AVG_SECTION_BY_PACING = {
    "fast": 950,    # 短平快
    "normal": 1100,
    "dense": 1200,  # 信息密、偏长章
}

# 频向 → 目标总字数（先定字数，再反推章数）
GENRE_SCALE: Dict[str, Dict[str, Any]] = {
    "婚恋背叛": {
        "target_chars": 12000,
        "chars_range": [10000, 16000],
        "pacing": "normal",
        "rationale": "证据阶梯+公开反杀，中等篇幅",
    },
    "女频余韵": {
        "target_chars": 10000,
        "chars_range": [9000, 12000],
        "pacing": "fast",
        "rationale": "退婚抽身结构紧，偏短利落",
    },
    "假千金团宠": {
        "target_chars": 11000,
        "chars_range": [10000, 14000],
        "pacing": "normal",
        "rationale": "身份亮牌+团宠打脸，体量适中",
    },
    "金手指爽文": {
        "target_chars": 9500,
        "chars_range": [8500, 12000],
        "pacing": "fast",
        "rationale": "信息差即爽，忌拖沓",
    },
    "重生复仇": {
        "target_chars": 13000,
        "chars_range": [11000, 18000],
        "pacing": "dense",
        "rationale": "前世今生对称，信息略密",
    },
    "亲密圈合谋": {
        "target_chars": 12000,
        "chars_range": [10000, 16000],
        "pacing": "normal",
        "rationale": "多层合谋需铺证据",
    },
    "男频做局": {
        "target_chars": 10000,
        "chars_range": [9000, 12000],
        "pacing": "fast",
        "rationale": "做局-拆局短平快",
    },
    "身份错位整蛊": {
        "target_chars": 9500,
        "chars_range": [8500, 12000],
        "pacing": "fast",
        "rationale": "单场景爆点，宜紧凑",
    },
    "末世脑洞": {
        "target_chars": 15000,
        "chars_range": [12000, 22000],
        "pacing": "dense",
        "rationale": "设定与资源线占篇幅",
    },
    "民俗怪谈": {
        "target_chars": 11000,
        "chars_range": [10000, 15000],
        "pacing": "normal",
        "rationale": "氛围与揭秘交替",
    },
    "悬疑": {
        "target_chars": 14000,
        "chars_range": [11000, 20000],
        "pacing": "dense",
        "rationale": "信息差与反转层需字数",
    },
}

DEFAULT_SCALE = {
    "target_chars": 11000,
    "chars_range": [9000, 15000],
    "pacing": "normal",
    "rationale": "通用番茄短篇（类型未识别时）",
}

DEFAULT_LIVE_SIGNAL_TTL_DAYS = 7
MIN_SIGNAL_TTL_DAYS = 1
MAX_SIGNAL_TTL_DAYS = 14

# 离线基线（非实时）
FALLBACK_CANDIDATES: List[Dict[str, Any]] = [
    {
        "type": "婚恋背叛·证据清算",
        "hot_signal": "点众/番茄世情长青，证据阶梯+公开反杀转化稳",
        "why_burst": "标题即冲突、前三屏可见证据",
        "example_hooks": ["婚礼翻礼簿", "第二个手机", "转账流水当众对质"],
        "risk": "低（不直描亲密）",
        "tags": ["婚恋", "证据", "离婚"],
        "genre": "婚恋背叛",
        "score_hint": 95,
    },
    {
        "type": "退婚体面·女频余韵",
        "hot_signal": "冷静抽身+婚约掉头，情绪余韵强",
        "why_burst": "女频分享欲高，结尾切割感强",
        "example_hooks": ["大婚当街退婚", "婚约当场撕毁"],
        "risk": "低",
        "tags": ["退婚", "余韵", "冷静"],
        "genre": "女频余韵",
        "score_hint": 90,
    },
    {
        "type": "假千金团宠·拒绝雌竞",
        "hot_signal": "身份错位+团宠护短",
        "why_burst": "人设反差大，打脸节拍清晰",
        "example_hooks": ["假千金团宠", "雌竞误判"],
        "risk": "中",
        "tags": ["假千金", "团宠", "雌竞"],
        "genre": "假千金团宠",
        "score_hint": 88,
    },
    {
        "type": "金手指·弹幕/读心反杀",
        "hot_signal": "信息差爽文",
        "why_burst": "金手指前置+取证反杀，快节奏",
        "example_hooks": ["弹幕剧透", "读心反杀"],
        "risk": "中",
        "tags": ["弹幕", "读心", "金手指"],
        "genre": "金手指爽文",
        "score_hint": 86,
    },
    {
        "type": "重生复仇·对称报应",
        "hot_signal": "前世信息差+今生切割",
        "why_burst": "开篇即重生钩，黏性强",
        "example_hooks": ["高铁重生", "对称清算"],
        "risk": "中",
        "tags": ["重生", "前世", "复仇"],
        "genre": "重生复仇",
        "score_hint": 85,
    },
    {
        "type": "亲密圈合谋·流量素材",
        "hot_signal": "闺蜜/嫂子合谋",
        "why_burst": "关系近、公开反杀传播感强",
        "example_hooks": ["涨粉日记", "换子合谋"],
        "risk": "中",
        "tags": ["合谋", "闺蜜", "嫂子"],
        "genre": "亲密圈合谋",
        "score_hint": 84,
    },
]


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _parse_day(raw: Any) -> Optional[date]:
    text = str(raw or "").strip()
    if not text:
        return None
    text = text.replace("Z", "+00:00")
    try:
        if "T" in text:
            return datetime.fromisoformat(text).date()
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _clamp_ttl_days(value: Any, default: int = DEFAULT_LIVE_SIGNAL_TTL_DAYS) -> int:
    try:
        ttl = int(value)
    except (TypeError, ValueError):
        ttl = default
    return max(MIN_SIGNAL_TTL_DAYS, min(MAX_SIGNAL_TTL_DAYS, ttl))


def _market_signal_fields(candidate: Dict[str, Any], scan_meta: Dict[str, Any]) -> Dict[str, Any]:
    """补齐市场信号有效期字段；离线基线明确标为非实时。"""
    mode = str(scan_meta.get("mode") or "live_scan")
    source_type = str(
        candidate.get("source_type")
        or scan_meta.get("source_type")
        or ("offline_fallback" if mode == "offline_fallback" else "live_scan")
    )
    scan_date = str(candidate.get("scan_date") or scan_meta.get("scan_date") or _now()[:10])
    market_signal = str(
        candidate.get("market_signal")
        or candidate.get("hot_signal")
        or candidate.get("signal")
        or ""
    )
    confidence = str(
        candidate.get("confidence")
        or scan_meta.get("confidence")
        or ("LOW" if source_type == "offline_fallback" else "HIGH" if source_type == "live_scan" else "MEDIUM")
    ).upper()
    saturation_risk = str(candidate.get("saturation_risk") or candidate.get("risk") or "中")

    if source_type == "offline_fallback" or mode == "offline_fallback":
        offline_signal = market_signal or "离线频向基线"
        if "非实时" not in offline_signal:
            offline_signal = f"{offline_signal}（离线基线，非实时市场信号）"
        return {
            "market_signal": offline_signal,
            "signal_ttl_days": 0,
            "valid_until": None,
            "is_stale": True,
            "stale_reason": "离线基线不是实时热榜；有联网能力时应重新扫榜后再锁定选题。",
            "source_type": "offline_fallback",
            "confidence": "LOW",
            "saturation_risk": saturation_risk,
            "next_rescan": "联网后立即复扫",
        }

    ttl_source = candidate.get("signal_ttl_days")
    if ttl_source is None:
        ttl_source = scan_meta.get("signal_ttl_days")
    ttl = _clamp_ttl_days(ttl_source)
    base_day = _parse_day(scan_date) or _today()
    valid_day = base_day + timedelta(days=ttl)
    is_stale = _today() > valid_day
    return {
        "market_signal": market_signal,
        "signal_ttl_days": ttl,
        "valid_until": valid_day.isoformat(),
        "is_stale": is_stale,
        "stale_reason": (
            f"市场信号已超过 {ttl} 天有效期；需复扫后再锁定。" if is_stale else ""
        ),
        "source_type": source_type,
        "confidence": confidence,
        "saturation_risk": saturation_risk,
        "next_rescan": "立即复扫" if is_stale else valid_day.isoformat(),
    }


def clamp_chapters(n: int) -> int:
    return max(HARD_CHAPTERS_MIN, min(HARD_CHAPTERS_MAX, int(n)))


def clamp_chars(n: int) -> int:
    return max(HARD_CHARS_MIN, min(HARD_CHARS_MAX, int(n)))


def chapters_from_target_chars(
    target_chars: int,
    avg_section: int = 1100,
) -> Dict[str, Any]:
    """先定总字数，再反推章数，保证近似满足：
    chapters * SECTION_MIN <= target <= chapters * SECTION_MAX
    （否则自动校正章数或下调不可达的总字数）
    """
    T = clamp_chars(target_chars)
    avg = max(SECTION_MIN, min(SECTION_MAX, int(avg_section)))
    notes: List[str] = []

    # 1) 按均字初算
    ch = int(round(T / avg))
    ch = max(HARD_CHAPTERS_MIN, ch)

    # 2) 装不下：总字数 > 章数×单章上限 → 加章
    #    15×1400=21000 < 30000 → 必须加到 ceil(T/1400)
    need = int(math.ceil(T / SECTION_MAX))
    if ch < need:
        notes.append(f"总字数 {T} 超过 {ch}×{SECTION_MAX}，章数升至 {need}")
        ch = need
    ch = min(ch, HARD_CHAPTERS_MAX)

    # 3) 若已顶章节上限仍装不下 → 下调目标字数
    max_fit = ch * SECTION_MAX
    if T > max_fit:
        notes.append(
            f"章数上限 {ch} 最多约 {max_fit} 字（×{SECTION_MAX}），"
            f"目标由 {T} 下调至 {max_fit}"
        )
        T = max_fit

    # 4) 章数过多导致必然低于单章下限 → 减章
    while ch > HARD_CHAPTERS_MIN and ch * SECTION_MIN > T:
        ch -= 1
        notes.append(f"避免单章均<{SECTION_MIN}，章数调至 {ch}")

    # 5) 减章后总字数又可能超上限 → 再微调 T
    if T > ch * SECTION_MAX:
        T = ch * SECTION_MAX
    if T < ch * SECTION_MIN:
        # 抬目标到下限可行区
        T = clamp_chars(ch * SECTION_MIN)

    avg_out = int(round(T / max(ch, 1)))
    return {
        "chapters": ch,
        "target_chars": T,
        "avg_section_chars": avg_out,
        "notes": notes,
        "feasible": (ch * SECTION_MIN) <= T <= (ch * SECTION_MAX),
    }


def detect_genre_key(genre: str, type_name: str, tags: List[str]) -> str:
    blob = f"{genre} {type_name} {' '.join(tags)}"
    order = [
        ("金手指", "金手指爽文"),
        ("弹幕", "金手指爽文"),
        ("读心", "金手指爽文"),
        ("假千金", "假千金团宠"),
        ("团宠", "假千金团宠"),
        ("重生", "重生复仇"),
        ("合谋", "亲密圈合谋"),
        ("做局", "男频做局"),
        ("退婚", "女频余韵"),
        ("余韵", "女频余韵"),
        ("末世", "末世脑洞"),
        ("民俗", "民俗怪谈"),
        ("怪谈", "民俗怪谈"),
        ("悬疑", "悬疑"),
        ("整蛊", "身份错位整蛊"),
        ("婚恋", "婚恋背叛"),
        ("出轨", "婚恋背叛"),
        ("离婚", "婚恋背叛"),
    ]
    for key, g in order:
        if key in blob:
            return g
    if genre in GENRE_SCALE:
        return genre
    return ""


def infer_scale(
    genre: str,
    type_name: str,
    tags: List[str],
    explicit: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """先定目标总字数，再反推章数。explicit 可含 target_chars / chapters / pacing。"""
    gkey = detect_genre_key(genre, type_name, tags)
    base = dict(GENRE_SCALE.get(gkey) or DEFAULT_SCALE)
    pacing = str(base.get("pacing") or "normal")
    target = clamp_chars(int(base["target_chars"]))
    rationale = str(base.get("rationale") or "")
    source = "genre_scale"
    chars_range = list(base.get("chars_range") or [9000, 15000])

    if explicit:
        if explicit.get("target_chars") is not None:
            target = clamp_chars(int(explicit["target_chars"]))
            source = "scan_json"
        if explicit.get("pacing"):
            pacing = str(explicit["pacing"])
        if explicit.get("chars_range"):
            chars_range = list(explicit["chars_range"])[:2]
        if explicit.get("rationale"):
            rationale = str(explicit["rationale"])

    avg = AVG_SECTION_BY_PACING.get(pacing, 1100)
    derived = chapters_from_target_chars(target, avg_section=avg)

    # 扫描 JSON 若只给了 chapters、没给字数：用章数×均字估目标，再可行性校正
    if explicit and explicit.get("chapters") is not None and explicit.get("target_chars") is None:
        ch_only = clamp_chapters(int(explicit["chapters"]))
        target = clamp_chars(ch_only * avg)
        derived = chapters_from_target_chars(target, avg_section=avg)
        # 尊重用户/扫榜给的章数，若可行则采用
        if ch_only * SECTION_MIN <= target <= ch_only * SECTION_MAX:
            derived["chapters"] = ch_only
            derived["avg_section_chars"] = int(round(target / ch_only))
        source = "scan_json"
        rationale += f"；扫榜指定约 {ch_only} 章"

    if derived.get("notes"):
        rationale = rationale + "；" + "；".join(derived["notes"])

    plan = {
        "genre_key": gkey or "通用",
        "chapters": derived["chapters"],
        "target_chars": derived["target_chars"],
        "target_chars_metric": "CJK",  # 与 wordcount/process_guard 全篇一致
        "avg_section_chars": derived["avg_section_chars"],
        "section_metric": "with_punct",  # 单章 800–1400 含标点
        "chars_range": chars_range,
        "chapters_range": [
            max(HARD_CHAPTERS_MIN, derived["chapters"] - 2),
            min(HARD_CHAPTERS_MAX, derived["chapters"] + 2),
        ],
        "pacing": pacing,
        "rationale": rationale,
        "section_min": SECTION_MIN,
        "section_max": SECTION_MAX,
        "hard_chars_min": HARD_CHARS_MIN,
        "hard_chars_max": HARD_CHARS_MAX,
        "hard_chapters_min": HARD_CHAPTERS_MIN,
        "hard_chapters_max": HARD_CHAPTERS_MAX,
        "source": source,
        "feasible": derived.get("feasible", True),
        "policy": "target_chars_first_then_chapters",
        "note": "先定总字数(CJK)再反推章数；单章门禁用含标点口径 800–1400",
    }
    return plan


def apply_user_override(
    plan: Dict[str, Any],
    chapters: Optional[int],
    target_chars: Optional[int],
) -> Dict[str, Any]:
    """用户显式指定时覆盖。优先总字数→反推章数；只指定章数则按均字估总字数。"""
    out = dict(plan)
    avg = AVG_SECTION_BY_PACING.get(str(out.get("pacing") or "normal"), 1100)
    overridden: List[str] = []

    if target_chars is not None and chapters is not None:
        # 两者都指定：以字数为准校正章数可行性，章数尽量贴近用户值
        T = clamp_chars(target_chars)
        ch = clamp_chapters(chapters)
        if T > ch * SECTION_MAX:
            ch2 = int(math.ceil(T / SECTION_MAX))
            ch2 = min(HARD_CHAPTERS_MAX, max(ch2, HARD_CHAPTERS_MIN))
            out["rationale"] = (out.get("rationale") or "") + (
                f"；用户要 {T} 字，{chapters} 章装不下（上限 {chapters}×{SECTION_MAX}="
                f"{chapters * SECTION_MAX}），章数改为 {ch2}"
            )
            ch = ch2
        if T < ch * SECTION_MIN:
            T = clamp_chars(ch * SECTION_MIN)
            out["rationale"] = (out.get("rationale") or "") + "；总字数上调以达单章下限"
        derived = {
            "chapters": ch,
            "target_chars": min(T, ch * SECTION_MAX),
            "avg_section_chars": int(round(min(T, ch * SECTION_MAX) / ch)),
        }
        overridden = ["chapters", "target_chars"]
    elif target_chars is not None:
        derived = chapters_from_target_chars(clamp_chars(target_chars), avg_section=avg)
        overridden = ["target_chars"]
        out["rationale"] = (out.get("rationale") or "") + "；用户指定总字数，章数反推"
    elif chapters is not None:
        ch = clamp_chapters(chapters)
        T = clamp_chars(ch * avg)
        derived = chapters_from_target_chars(T, avg_section=avg)
        # 尽量保留用户章数
        if ch * SECTION_MIN <= derived["target_chars"] <= ch * SECTION_MAX:
            derived["chapters"] = ch
            derived["avg_section_chars"] = int(round(derived["target_chars"] / ch))
        overridden = ["chapters"]
        out["rationale"] = (out.get("rationale") or "") + "；用户指定章数，总字数按均字估算"
    else:
        return out

    if derived.get("notes"):
        out["rationale"] = (out.get("rationale") or "") + "；" + "；".join(derived["notes"])
    out["chapters"] = derived["chapters"]
    out["target_chars"] = derived["target_chars"]
    out["avg_section_chars"] = derived["avg_section_chars"]
    out["source"] = "user_override"
    out["user_override_fields"] = overridden
    out["feasible"] = (
        out["chapters"] * SECTION_MIN
        <= out["target_chars"]
        <= out["chapters"] * SECTION_MAX
    )
    return out


def load_scan(path: Optional[Path], fallback: bool) -> Dict[str, Any]:
    if path and path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise SystemExit("--from-json 须为 JSON 对象")
        cands = data.get("candidates") or data.get("items") or []
        if not cands:
            raise SystemExit("scan JSON 缺少 candidates")
        data.setdefault("mode", "live_scan")
        data.setdefault("window", "近7天")
        data.setdefault("scan_date", _now()[:10])
        data["candidates"] = [_normalize_cand(c, i, data) for i, c in enumerate(cands, 1)]
        return data
    if fallback:
        data = {
            "mode": "offline_fallback",
            "window": "离线基线（非实时）",
            "scan_date": _now()[:10],
            "sources": ["skill 内置频向基线", "platform_rules / dianzhong 历史对标"],
            "note": "未联网或联网失败时的兜底，禁止对用户伪称「本周实时热榜」",
        }
        data["candidates"] = [_normalize_cand(c, i, data) for i, c in enumerate(FALLBACK_CANDIDATES, 1)]
        return data
    raise SystemExit("请提供 --from-json 或 --fallback")


def _normalize_cand(c: Any, idx: int, scan_meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if not isinstance(c, dict):
        c = {"type": str(c)}
    tags = list(c.get("tags") or [])
    genre = str(c.get("genre") or c.get("type") or "")
    type_name = str(c.get("type") or c.get("name") or f"类型{idx}")
    if not tags:
        for key in ("婚恋", "退婚", "重生", "假千金", "弹幕", "合谋", "做局", "证据"):
            if key in type_name or key in genre:
                tags.append(key)
        if not tags:
            tags = ["婚恋", "证据"]
    explicit = {}
    for k in ("chapters", "target_chars", "chapters_range", "chars_range", "rationale"):
        if c.get(k) is not None:
            explicit[k] = c[k]
    # 也接受 plan 子对象
    if isinstance(c.get("plan"), dict):
        for k, v in c["plan"].items():
            if k not in explicit and v is not None:
                explicit[k] = v
    plan = infer_scale(genre, type_name, tags, explicit or None)
    out = {
        "id": int(c.get("id") or idx),
        "type": type_name,
        "hot_signal": str(c.get("hot_signal") or c.get("signal") or ""),
        "why_burst": str(c.get("why_burst") or c.get("why") or ""),
        "example_hooks": list(c.get("example_hooks") or c.get("hooks") or []),
        "risk": str(c.get("risk") or "中"),
        "tags": tags,
        "genre": genre,
        "score_hint": int(c.get("score_hint") or c.get("score") or max(50, 100 - idx * 3)),
        "sources": list(c.get("sources") or []),
        "plan": plan,
        "chapters": plan["chapters"],
        "target_chars": plan["target_chars"],
    }
    out.update(_market_signal_fields(c, scan_meta or {}))
    return out


def rank_candidates(data: Dict[str, Any], top: int = 5) -> List[Dict[str, Any]]:
    cands = list(data.get("candidates") or [])
    cands.sort(key=lambda x: (-int(x.get("score_hint") or 0), x.get("id") or 0))
    ranked = cands[: max(1, top)]
    for i, c in enumerate(ranked, 1):
        c["rank"] = i
    return ranked


def render_markdown(data: Dict[str, Any], ranked: List[Dict[str, Any]]) -> str:
    mode = data.get("mode") or "live_scan"
    lines = [
        "# 市场扫榜推荐（近一周热门短篇类型）",
        "",
        f"- 扫描窗口：{data.get('window', '近7天')}",
        f"- 模式：{'离线基线' if mode == 'offline_fallback' else '联网扫榜'}",
        f"- 日期：{data.get('scan_date') or _now()[:10]}",
        f"- 来源：{', '.join(data.get('sources') or []) or '见各项 sources'}",
        "- 市场信号有效期：联网扫榜默认 7 天；缓存/手工输入可设 1–14 天；离线基线需有网复扫。",
        f"- 体量说明：**先定总字数，再反推章数**（单章 800–1400；"
        f"{HARD_CHARS_MIN}–{HARD_CHARS_MAX} 字；章数 {HARD_CHAPTERS_MIN}–{HARD_CHAPTERS_MAX}）。"
        f"例：3 万字至少约 {math.ceil(30000/SECTION_MAX)} 章，**不能**塞进 15 章。",
        "",
    ]
    if mode == "offline_fallback":
        lines += [
            "> ⚠️ **离线基线**：不可伪称「本周实时热榜」。有网请扫榜后 `--from-json`。",
            "",
        ]
    lines += [
        "## 最值得写的类型（请回复序号选择）",
        "",
        "| 序号 | 类型 | 建议章数 | 建议总字数 | 信号状态 | 爆点理由 | 标签 |",
        "|---|---|---|---|---|---|---|",
    ]
    for c in ranked:
        plan = c.get("plan") or {}
        why = (c.get("why_burst") or c.get("hot_signal") or "—").replace("|", "/")[:36]
        signal_status = "需复扫" if c.get("is_stale") else f"至 {c.get('valid_until')}"
        if c.get("source_type") == "offline_fallback":
            signal_status = "离线基线/需复扫"
        lines.append(
            f"| **{c['rank']}** | {c['type']} | **{plan.get('chapters', c.get('chapters'))}** | "
            f"**{plan.get('target_chars', c.get('target_chars'))}** | {signal_status} | {why} | "
            f"{','.join(c.get('tags') or [])} |"
        )
    lines += ["", "## 详情", ""]
    for c in ranked:
        plan = c.get("plan") or {}
        lines.append(f"### {c['rank']}. {c['type']}")
        lines.append(f"- 热度信号：{c.get('hot_signal') or '—'}")
        lines.append(
            f"- 市场信号：{c.get('market_signal') or '—'}；来源={c.get('source_type')}；"
            f"可信度={c.get('confidence')}；饱和风险={c.get('saturation_risk')}"
        )
        if c.get("source_type") == "offline_fallback" or c.get("is_stale"):
            lines.append(f"- 复扫提示：{c.get('stale_reason') or '建议重新扫榜'}（next_rescan={c.get('next_rescan')}）")
        else:
            lines.append(f"- 有效期：至 {c.get('valid_until')}；建议最晚 {c.get('next_rescan')} 前复扫。")
        lines.append(f"- 为什么值得写：{c.get('why_burst') or '—'}")
        hooks = c.get("example_hooks") or []
        if hooks:
            lines.append(f"- 钩子示例：{'；'.join(str(h) for h in hooks[:5])}")
        lines.append(f"- 风险：{c.get('risk')}")
        lines.append(f"- 频向：{c.get('genre')}（规划键：{plan.get('genre_key')}）")
        lines.append(
            f"- **写作体量**：{plan.get('chapters')} 章 · 目标约 {plan.get('target_chars')} 字"
            f"（建议区间章 {plan.get('chapters_range')} / 字 {plan.get('chars_range')}；"
            f"单章均约 {plan.get('avg_section_chars')}）"
        )
        lines.append(f"- 体量理由：{plan.get('rationale') or '—'}")
        lines.append(f"- 检索标签：`{','.join(c.get('tags') or [])}`")
        lines.append("")
    lines += [
        "## 请你选择",
        "",
        "请直接回复：**选 1** / **选 2** / …",
        "如需指定体量可写：**选 2，写 14 章约 1.4 万字**（仅当用户主动说才覆盖类型默认体量）。",
        "选定后 skill **按该类型体量一次性写完全文并交付**，过程中不再追问。",
        "",
    ]
    return "\n".join(lines)


def lock_selection(
    delivery: Path,
    data: Dict[str, Any],
    ranked: List[Dict[str, Any]],
    select: int,
    chapters: Optional[int] = None,
    target_chars: Optional[int] = None,
) -> Dict[str, Any]:
    if select < 1 or select > len(ranked):
        raise SystemExit(f"--select 须在 1..{len(ranked)}")
    choice = dict(ranked[select - 1])
    plan = apply_user_override(
        dict(choice.get("plan") or infer_scale(
            str(choice.get("genre") or ""),
            str(choice.get("type") or ""),
            list(choice.get("tags") or []),
        )),
        chapters=chapters,
        target_chars=target_chars,
    )
    choice["plan"] = plan
    choice["chapters"] = plan["chapters"]
    choice["target_chars"] = plan["target_chars"]

    delivery.mkdir(parents=True, exist_ok=True)
    payload = {
        "selected_at": _now(),
        "rank": select,
        "choice": choice,
        "scan_mode": data.get("mode"),
        "window": data.get("window"),
        "tags": choice.get("tags") or [],
        "genre": choice.get("genre") or "",
        "type": choice.get("type") or "",
        "plan": plan,
        "chapters": plan["chapters"],
        "target_chars": plan["target_chars"],
        "market_signal": choice.get("market_signal"),
        "signal_ttl_days": choice.get("signal_ttl_days"),
        "valid_until": choice.get("valid_until"),
        "is_stale": choice.get("is_stale"),
        "stale_reason": choice.get("stale_reason"),
        "source_type": choice.get("source_type"),
        "confidence": choice.get("confidence"),
        "saturation_risk": choice.get("saturation_risk"),
        "next_rescan": choice.get("next_rescan"),
        "section_min": SECTION_MIN,
        "section_max": SECTION_MAX,
    }
    (delivery / "用户选题.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    # 写作计划摘要
    plan_md = "\n".join([
        "# 本篇写作体量计划",
        "",
        f"- 选题：{payload['type']}",
        f"- 章数：**{plan['chapters']}**（硬限 {HARD_CHAPTERS_MIN}–{HARD_CHAPTERS_MAX}）",
        f"- 目标总字数：**{plan['target_chars']}（CJK 口径）**（硬限 {HARD_CHARS_MIN}–{HARD_CHARS_MAX}）",
        f"- 单章：{SECTION_MIN}–{SECTION_MAX}（**含标点**；均约 {plan.get('avg_section_chars')}）",
        f"- 规划来源：{plan.get('source')}",
        f"- 理由：{plan.get('rationale')}",
        f"- 市场信号：{payload.get('market_signal') or '—'}",
        f"- 信号有效期：{payload.get('valid_until') or '离线基线需复扫'}（source={payload.get('source_type')}，confidence={payload.get('confidence')}，saturation_risk={payload.get('saturation_risk')}）",
        "",
        "规则：**总字数(CJK)优先 → 章数 = 总字数 ÷ 单章均字（含标点 800–1400）**。",
        f"校验：{plan['chapters']}×{SECTION_MIN}={plan['chapters']*SECTION_MIN} ≤ "
        f"{plan['target_chars']} ≤ {plan['chapters']}×{SECTION_MAX}="
        f"{plan['chapters']*SECTION_MAX}（规划近似；终检 CJK 须达目标约 85%–115%）。",
        "",
    ])
    (delivery / "写作体量计划.md").write_text(plan_md, encoding="utf-8")

    prog_path = delivery / "progress.json"
    if prog_path.is_file():
        try:
            prog = json.loads(prog_path.read_text(encoding="utf-8"))
        except Exception:
            prog = {}
    else:
        prog = {
            "version": 1,
            "phase": "market",
            "completed_chapters": [],
            "chapter_meta": {},
            "created_at": _now(),
        }
    prog["phase"] = "retrieve"
    prog["tags"] = payload["tags"]
    prog["planned_chapters"] = plan["chapters"]
    prog["target_chars"] = plan["target_chars"]
    prog["market_signal"] = {
        "market_signal": payload.get("market_signal"),
        "signal_ttl_days": payload.get("signal_ttl_days"),
        "valid_until": payload.get("valid_until"),
        "is_stale": payload.get("is_stale"),
        "stale_reason": payload.get("stale_reason"),
        "source_type": payload.get("source_type"),
        "confidence": payload.get("confidence"),
        "saturation_risk": payload.get("saturation_risk"),
        "next_rescan": payload.get("next_rescan"),
    }
    prog["market_choice"] = payload
    prog["updated_at"] = _now()
    prog_path.write_text(json.dumps(prog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    ap = argparse.ArgumentParser(description="热门短篇类型推荐 / 按类型规划体量 / 锁定选题")
    ap.add_argument("--from-json", type=str, default=None)
    ap.add_argument("--fallback", action="store_true")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--out", type=str, default=None)
    ap.add_argument(
        "--delivery",
        type=str,
        default=None,
        help="写作阶段临时交付目录；正式 final_gate --strict 通过后会按 设定.md 标题定稿为书名目录",
    )
    ap.add_argument("--select", type=int, default=None)
    ap.add_argument("--chapters", type=int, default=None, help="用户显式指定章数时覆盖类型默认")
    ap.add_argument("--target-chars", type=int, default=None, help="用户显式指定总字数时覆盖")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    scan_path = Path(args.from_json).expanduser() if args.from_json else None
    data = load_scan(scan_path, fallback=args.fallback)
    ranked = rank_candidates(data, top=args.top)
    md = render_markdown(data, ranked)

    delivery_arg = Path(args.delivery).expanduser() if args.delivery else None
    out_path = Path(args.out).expanduser() if args.out else None
    if out_path is None and delivery_arg:
        out_path = delivery_arg / "市场扫榜推荐.md"
    elif out_path is not None and delivery_arg and args.select is not None:
        out_resolved = out_path.resolve()
        delivery_resolved = delivery_arg.resolve()
        try:
            out_resolved.relative_to(delivery_resolved)
        except ValueError:
            out_path = delivery_arg / "市场扫榜推荐.md"
    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(md, encoding="utf-8")

    result: Dict[str, Any] = {
        "mode": data.get("mode"),
        "window": data.get("window"),
        "scan_date": data.get("scan_date"),
        "ranked": ranked,
        "out": str(out_path) if out_path else None,
        "scale_policy": "per_type_not_fixed_12",
        "hard_limits": {
            "chapters": [HARD_CHAPTERS_MIN, HARD_CHAPTERS_MAX],
            "chars": [HARD_CHARS_MIN, HARD_CHARS_MAX],
            "section": [SECTION_MIN, SECTION_MAX],
        },
        "market_signal_policy": {
            "live_default_ttl_days": DEFAULT_LIVE_SIGNAL_TTL_DAYS,
            "ttl_range_days": [MIN_SIGNAL_TTL_DAYS, MAX_SIGNAL_TTL_DAYS],
            "offline_fallback_realtime": False,
        },
    }

    if args.select is not None:
        delivery = delivery_arg if delivery_arg else (
            out_path.parent if out_path else Path(".")
        )
        locked = lock_selection(
            delivery, data, ranked, args.select,
            chapters=args.chapters,
            target_chars=args.target_chars,
        )
        result["locked"] = locked
        result["next"] = {
            "tags": locked["tags"],
            "chapters": locked["chapters"],
            "target_chars": locked["target_chars"],
            "auto_pipeline": True,
            "hint": (
                f"已锁定：{locked['chapters']} 章 · 约 {locked['target_chars']} 字；"
                "禁止再问；按此体量写满 → final_gate --strict；"
                "最终交付目录名由 设定.md 的「标题」定稿为书名目录"
            ),
        }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(md)
        if args.select is not None:
            print("\n[已锁定选题]", json.dumps(result.get("locked"), ensure_ascii=False))


if __name__ == "__main__":
    main()
