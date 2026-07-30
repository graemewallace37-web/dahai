#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""profile_resolver.py — 题材 / 平台 / 审核画像解析。"""
from __future__ import annotations

import argparse
import json
import re
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = HERE.parent
PROFILE_FILE = DEFAULT_ROOT / "references" / "audit_profiles.json"

PROFILE_ALIASES = {
    "auto": "auto",
    "自动": "auto",
    "generic": "generic_short",
    "generic_short": "generic_short",
    "通用": "generic_short",
    "通用短篇": "generic_short",
    "全能": "generic_short",
    "全能短篇": "generic_short",
    "social": "social_evidence_miniapp",
    "social_evidence": "social_evidence_miniapp",
    "social_evidence_miniapp": "social_evidence_miniapp",
    "世情": "social_evidence_miniapp",
    "世情证据流": "social_evidence_miniapp",
    "婚恋背叛": "social_evidence_miniapp",
    "婚恋证据流": "social_evidence_miniapp",
    "小程序证据流": "social_evidence_miniapp",
    "重生": "rebirth_revenge",
    "重生复仇": "rebirth_revenge",
    "金手指": "goldfinger_short",
    "系统": "goldfinger_short",
    "弹幕": "goldfinger_short",
    "读心": "goldfinger_short",
    "悬疑": "suspense_folk",
    "民俗": "suspense_folk",
    "怪谈": "suspense_folk",
    "双男主": "danmei_relation",
    "纯爱": "danmei_relation",
    "身份错位": "identity_misplacement",
    "真假千金": "identity_misplacement",
    "认错人": "identity_misplacement",
}

PLATFORM_ALIASES = {
    "": "generic",
    "auto": "generic",
    "自动": "generic",
    "generic": "generic",
    "通用": "generic",
    "多平台": "multi_platform",
    "multi": "multi_platform",
    "multi_platform": "multi_platform",
    "番茄": "fanqie",
    "番茄短篇": "fanqie",
    "fanqie": "fanqie",
    "点众": "miniapp",
    "小程序": "miniapp",
    "小程序短篇": "miniapp",
    "miniapp": "miniapp",
    "知乎": "zhihu",
    "盐言": "zhihu",
    "zhihu": "zhihu",
}

GENRE_KEYWORDS = {
    "social_evidence": ("婚恋", "婚姻", "背叛", "出轨", "小三", "外室", "离婚", "退婚", "世情", "打脸", "证据", "礼簿", "转账", "聊天记录", "清算"),
    "rebirth_revenge": ("重生", "前世", "上一世", "重活", "改命", "复仇"),
    "goldfinger_short": ("系统", "弹幕", "读心", "金手指", "能力", "提示", "任务"),
    "suspense_folk": ("悬疑", "民俗", "怪谈", "禁忌", "规则", "诡", "纸人", "村规"),
    "danmei_relation": ("双男主", "纯爱", "耽美", "好兄弟", "老婆自己养"),
    "identity_misplacement": ("身份", "错位", "真假千金", "认错人", "替身", "女扮男装", "男子身", "女子身"),
}

GENRE_TO_PROFILE = {
    "social_evidence": "social_evidence_miniapp",
    "rebirth_revenge": "rebirth_revenge",
    "goldfinger_short": "goldfinger_short",
    "suspense_folk": "suspense_folk",
    "danmei_relation": "danmei_relation",
    "identity_misplacement": "identity_misplacement",
    "generic_short": "generic_short",
}


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def _dedupe(items: Iterable[str]) -> List[str]:
    out: List[str] = []
    for item in items:
        s = str(item or "").strip()
        if s and s not in out:
            out.append(s)
    return out


def _as_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    if isinstance(value, tuple):
        return [str(x).strip() for x in value if str(x).strip()]
    return [str(value).strip()] if str(value).strip() else []


def _merge_list(a: Iterable[str], b: Iterable[str]) -> List[str]:
    return _dedupe(list(a) + list(b))


def normalize_platform(raw: Any) -> str:
    text = str(raw or "").strip()
    if not text:
        return "generic"
    if "<" in text and ">" in text:
        return "generic"
    if text in PLATFORM_ALIASES:
        return PLATFORM_ALIASES[text]
    low = text.lower().replace("-", "_")
    if low in PLATFORM_ALIASES:
        return PLATFORM_ALIASES[low]
    if "小程序" in text or "点众" in text:
        return "miniapp"
    if "番茄" in text:
        return "fanqie"
    if "知乎" in text or "盐言" in text:
        return "zhihu"
    if "多平台" in text:
        return "multi_platform"
    return "generic"


def normalize_profile_id(raw: Any, profiles: Optional[Dict[str, Any]] = None) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    if text in PROFILE_ALIASES:
        return PROFILE_ALIASES[text]
    low = text.lower().replace("-", "_").replace(" ", "_")
    if low in PROFILE_ALIASES:
        return PROFILE_ALIASES[low]
    if profiles and text in profiles:
        return text
    if profiles and low in profiles:
        return low
    if "世情" in text or "婚恋" in text or "证据流" in text:
        return "social_evidence_miniapp"
    if "重生" in text:
        return "rebirth_revenge"
    if "系统" in text or "弹幕" in text or "金手指" in text:
        return "goldfinger_short"
    if "民俗" in text or "悬疑" in text or "怪谈" in text:
        return "suspense_folk"
    if "双男主" in text or "纯爱" in text:
        return "danmei_relation"
    if "身份" in text or "真假" in text or "认错" in text:
        return "identity_misplacement"
    return low


def _extract_field(text: str, names: Iterable[str]) -> str:
    if not text:
        return ""
    joined = "|".join(re.escape(n) for n in names)
    patterns = [
        rf"(?:^|\n)\s*[-*]?\s*(?:{joined})\s*[:：]\s*([^\n]+)",
        rf"(?:^|\n)##\s*(?:{joined})\s*\n+\s*([^\n#]+)",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            value = re.sub(r"[`*《》\[\]]", "", m.group(1)).strip()
            value = re.split(r"\s+[—-]\s+|[；;]", value)[0].strip()
            if "<" in value and ">" in value:
                continue
            if value and value not in ("<当次题材/频向>", "<番茄/小程序/知乎/generic/用户指定>", "auto 或 <profile_id>"):
                return value
    return ""


def _extract_tags(label_text: str) -> List[str]:
    tags: List[str] = []
    for m in re.findall(r"\*\*([^*]{1,30})\*\*", label_text or ""):
        tags.append(m.strip())
    for line in (label_text or "").splitlines():
        s = line.strip(" -\t#0123456789.、")
        s = re.sub(r"[（(].*$", "", s).strip()
        if 1 <= len(s) <= 12 and not s.startswith("标签"):
            tags.append(s)
    return _dedupe(tags)


def _load_json(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(_read(path))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _merge_profile(base: Dict[str, Any], child: Dict[str, Any]) -> Dict[str, Any]:
    merged = deepcopy(base)
    for key, value in child.items():
        if key == "extends":
            continue
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            sub = deepcopy(merged[key])
            sub.update(deepcopy(value))
            merged[key] = sub
        elif isinstance(value, list) and key in ("hard_keys", "soft_keys", "advisory_keys", "skip_keys"):
            merged[key] = _dedupe(value)
        else:
            merged[key] = deepcopy(value)
    return merged


def load_profiles(skill_root: Path | str | None = None) -> Dict[str, Any]:
    root = Path(skill_root).expanduser().resolve() if skill_root else DEFAULT_ROOT
    path = root / "references" / "audit_profiles.json"
    data = json.loads(_read(path))
    profiles = data.get("profiles") or {}
    resolved: Dict[str, Any] = {}

    def resolve_one(pid: str) -> Dict[str, Any]:
        if pid in resolved:
            return resolved[pid]
        raw = deepcopy(profiles.get(pid) or {})
        parent = raw.get("extends")
        if parent:
            base = resolve_one(str(parent))
            raw = _merge_profile(base, raw)
        raw.setdefault("id", pid)
        raw.setdefault("genre_id", pid)
        for key in ("hard_keys", "soft_keys", "advisory_keys", "skip_keys"):
            raw[key] = _dedupe(raw.get(key) or [])
        raw.setdefault("thresholds", {})
        raw.setdefault("lexicons", {})
        raw.setdefault("score_weights", {})
        resolved[pid] = raw
        return raw

    for pid in profiles:
        resolve_one(pid)
    data["profiles"] = resolved
    data["path"] = str(path)
    return data


def _detect_genre_from_blob(blob: str) -> Tuple[str, float, Dict[str, int]]:
    scores: Dict[str, int] = {}
    text = blob or ""
    for genre, words in GENRE_KEYWORDS.items():
        score = 0
        for word in words:
            if word and word in text:
                score += 1
        scores[genre] = score
    best = max(scores, key=lambda k: scores[k]) if scores else "generic_short"
    score = scores.get(best, 0)
    if score <= 0:
        return "generic_short", 0.2, scores
    if best == "social_evidence" and score < 2:
        return "generic_short", 0.35, scores
    confidence = 0.92 if score >= 3 else 0.72
    return best, confidence, scores


def detect_genre(text: str = "", tags: Optional[Iterable[str]] = None, platform: str = "generic") -> Dict[str, Any]:
    tag_text = " ".join(_as_list(tags))
    blob = " ".join([tag_text, text or ""])
    genre_id, confidence, scores = _detect_genre_from_blob(blob)
    platform_id = normalize_platform(platform)
    # 婚恋 / 世情证据流只有在信号足够或目标平台为小程序/番茄时才升级，避免未识别时误回落世情。
    if genre_id == "social_evidence" and scores.get("social_evidence", 0) == 1 and platform_id not in ("miniapp", "fanqie"):
        genre_id = "generic_short"
        confidence = 0.35
    return {
        "genre_id": genre_id,
        "profile_id": GENRE_TO_PROFILE.get(genre_id, "generic_short"),
        "confidence": confidence,
        "scores": scores,
    }


def collect_delivery_context(delivery: Path | str | None) -> Dict[str, Any]:
    if not delivery:
        return {}
    d = Path(delivery).expanduser().resolve()
    setting_text = _read(d / "设定.md") if (d / "设定.md").is_file() else ""
    outline_text = _read(d / "小节大纲.md") if (d / "小节大纲.md").is_file() else ""
    body_text = _read(d / "正文.md") if (d / "正文.md").is_file() else ""
    label_text = _read(d / "标签.txt") if (d / "标签.txt").is_file() else ""
    plan = _load_json(d / "用户选题.json")
    progress = _load_json(d / "progress.json")
    return {
        "delivery": str(d),
        "setting_text": setting_text,
        "outline_text": outline_text,
        "body_text": body_text,
        "label_text": label_text,
        "plan": plan,
        "progress": progress,
        "setting_profile": _extract_field(setting_text, ("审核画像", "audit_profile", "Audit Profile")),
        "setting_genre": _extract_field(setting_text, ("类型", "题材", "频向", "genre")),
        "setting_platform": _extract_field(setting_text, ("目标平台", "平台", "platform")),
        "tags": _extract_tags(label_text),
    }


def _first_text(*items: Any) -> str:
    for item in items:
        if item is None:
            continue
        s = str(item).strip()
        if s:
            return s
    return ""


def _hardness_maps(profile: Dict[str, Any]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for hardness in ("hard", "soft", "advisory", "skip"):
        for key in profile.get(f"{hardness}_keys") or []:
            out[key] = hardness
    return out


def hardness_for_check(check_key: str, audit_context: Dict[str, Any]) -> str:
    mapping = audit_context.get("hardness") or {}
    return str(mapping.get(check_key) or "soft")


def resolve_audit_context(
    delivery: Path | str | None = None,
    skill_root: Path | str | None = None,
    audit_profile: str | None = None,
    genre: str | None = None,
    platform: str | None = None,
    setting_text: str = "",
    outline_text: str = "",
    body_text: str = "",
    tags: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    data = load_profiles(skill_root)
    profiles = data.get("profiles") or {}
    default_profile = data.get("default_profile") or "generic_short"
    ctx = collect_delivery_context(delivery)

    merged_setting = _first_text(setting_text, ctx.get("setting_text"))
    merged_outline = _first_text(outline_text, ctx.get("outline_text"))
    merged_body = _first_text(body_text, ctx.get("body_text"))
    merged_tags = _dedupe(list(_as_list(tags)) + list(ctx.get("tags") or []))
    plan = ctx.get("plan") or {}
    progress = ctx.get("progress") or {}
    setting_profile = _extract_field(merged_setting, ("审核画像", "audit_profile", "Audit Profile"))
    setting_genre = _extract_field(merged_setting, ("类型", "题材", "频向", "genre"))
    setting_platform = _extract_field(merged_setting, ("目标平台", "平台", "platform"))

    raw_platform = _first_text(
        platform,
        setting_platform,
        ctx.get("setting_platform"),
        plan.get("platform") or plan.get("target_platform"),
        progress.get("platform") or progress.get("target_platform"),
    )
    platform_id = normalize_platform(raw_platform)

    explicit_profile_raw = _first_text(
        audit_profile,
        setting_profile,
        ctx.get("setting_profile"),
        plan.get("audit_profile"),
        progress.get("audit_profile"),
    )
    normalized_explicit = normalize_profile_id(explicit_profile_raw, profiles)

    explicit_genre_raw = _first_text(
        genre,
        setting_genre,
        ctx.get("setting_genre"),
        plan.get("genre") or plan.get("genre_id") or plan.get("type"),
        progress.get("genre") or progress.get("genre_id") or progress.get("type"),
    )
    genre_probe = " ".join([explicit_genre_raw, " ".join(merged_tags), merged_setting[:2000], merged_outline[:1200], merged_body[:1200]])
    detected = detect_genre(genre_probe, merged_tags, platform_id)

    source = "default"
    confidence = float(detected.get("confidence") or 0.2)
    genre_id = str(detected.get("genre_id") or "generic_short")
    profile_id = str(detected.get("profile_id") or default_profile)

    if normalized_explicit and normalized_explicit != "auto":
        profile_id = normalized_explicit if normalized_explicit in profiles else default_profile
        source = "explicit_profile"
        confidence = 1.0
        genre_id = str((profiles.get(profile_id) or {}).get("genre_id") or profile_id)
    elif explicit_genre_raw:
        normalized_genre_profile = normalize_profile_id(explicit_genre_raw, profiles)
        if normalized_genre_profile in profiles and normalized_genre_profile != "auto":
            profile_id = normalized_genre_profile
            genre_id = str((profiles.get(profile_id) or {}).get("genre_id") or profile_id)
            source = "explicit_genre"
            confidence = max(confidence, 0.85)
        elif genre_id != "generic_short":
            source = "detected_from_genre"
    elif genre_id != "generic_short":
        source = "detected"

    if profile_id == "social_evidence_miniapp" and platform_id not in ("miniapp", "fanqie") and source != "explicit_profile":
        strong_social_intent = bool(re.search(r"世情|证据流|小程序|点众|公开反杀|清算", explicit_genre_raw or ""))
        if source != "explicit_genre" or not strong_social_intent:
            # 没有明确画像，且平台不是小程序/番茄时，不把单个婚恋或证据词误判成世情 hard gate。
            profile_id = default_profile
            genre_id = "generic_short"
            confidence = min(confidence, 0.45)
            source = "default"

    if profile_id not in profiles:
        profile_id = default_profile
        genre_id = "generic_short"
        confidence = min(confidence, 0.4)
        source = "default"

    profile = deepcopy(profiles[profile_id])
    hardness = _hardness_maps(profile)
    known_checks = data.get("known_checks") or []
    for key in known_checks:
        hardness.setdefault(key, "soft")

    return {
        "profile_id": profile_id,
        "profile_label": profile.get("label") or profile_id,
        "genre_id": genre_id,
        "platform_id": platform_id,
        "confidence": round(confidence, 3),
        "source": source,
        "explicit_profile": explicit_profile_raw,
        "explicit_genre": explicit_genre_raw,
        "raw_platform": raw_platform,
        "hard_keys": profile.get("hard_keys") or [],
        "soft_keys": profile.get("soft_keys") or [],
        "advisory_keys": profile.get("advisory_keys") or [],
        "skip_keys": profile.get("skip_keys") or [],
        "hardness": hardness,
        "thresholds": profile.get("thresholds") or {},
        "lexicons": profile.get("lexicons") or {},
        "score_weights": profile.get("score_weights") or {},
        "known_checks": known_checks,
        "tags": merged_tags,
        "detection": detected,
        "profile": {
            "id": profile_id,
            "label": profile.get("label"),
            "description": profile.get("description"),
        },
        "profile_config_path": data.get("path"),
    }


def add_profile_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--audit-profile", default=None, help="审核画像：auto/generic_short/social_evidence_miniapp/...")
    parser.add_argument("--genre", default=None, help="题材/频向覆盖，如 重生复仇、民俗、双男主")
    parser.add_argument("--platform", default=None, help="平台覆盖，如 fanqie/miniapp/zhihu/generic")


def profile_cli_args(audit_context: Dict[str, Any]) -> List[str]:
    args: List[str] = []
    if audit_context.get("profile_id"):
        args.extend(["--audit-profile", str(audit_context["profile_id"])])
    if audit_context.get("genre_id"):
        args.extend(["--genre", str(audit_context["genre_id"])])
    if audit_context.get("platform_id"):
        args.extend(["--platform", str(audit_context["platform_id"])])
    return args


def main() -> None:
    parser = argparse.ArgumentParser(description="解析题材 / 平台 / 审核画像 audit_context")
    parser.add_argument("--delivery", default=None, help="交付目录，可读取设定/标签/选题")
    parser.add_argument("--skill-root", default=str(DEFAULT_ROOT), help="skill 根目录")
    parser.add_argument("--tags", default="", help="逗号分隔标签")
    add_profile_args(parser)
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    tags = [x.strip() for x in re.split(r"[,，]", args.tags or "") if x.strip()]
    result = resolve_audit_context(
        delivery=args.delivery,
        skill_root=args.skill_root,
        audit_profile=args.audit_profile,
        genre=args.genre,
        platform=args.platform,
        tags=tags,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(
            f"profile={result['profile_id']} genre={result['genre_id']} "
            f"platform={result['platform_id']} confidence={result['confidence']} source={result['source']}"
        )
        print("hard:", ", ".join(result.get("hard_keys") or []))


if __name__ == "__main__":
    main()
