#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reversal_integrity_check.py — 反转信息差完整性检查。

检查核心反转是否在正文后段兑现、关键物件是否前中后铺垫/升级/回扣，
以及过程检查点伏笔表是否残留 open 状态。stdlib-only；不做语义生成。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

try:
    import evidence_ladder_check
    import profile_resolver
    from utils_cjk import split_sections
except Exception as exc:  # pragma: no cover
    evidence_ladder_check = None  # type: ignore
    profile_resolver = None  # type: ignore
    split_sections = None  # type: ignore
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None

CORE_REVERSAL_RE = re.compile(r"^##\s*核心反转\s*$", re.M)
BULLET_RE = re.compile(r"(?m)^\s*(?:[-*•]|\d+[.、])\s*(.+?)\s*$")
SEED_WORDS = ("异常", "不对", "奇怪", "反常", "没想到", "偏偏", "直到", "时间线", "名单", "记录", "证据", "眼神", "沉默")
UPGRADE_WORDS = ("升级", "第二", "又", "再", "更", "新", "完整", "恢复", "备份", "流水", "监控", "录音", "截图", "名单", "互咬")
REVEAL_WORDS = ("原来", "真相", "合谋", "主谋", "公开", "当众", "全场", "大屏", "揭穿", "拆穿", "反杀", "清算", "判决", "报警", "起诉")
CARRIER_WORDS = (
    "礼簿", "聊天记录", "微信", "短信", "录音", "语音", "截图", "照片", "视频", "监控", "转账", "流水", "账册",
    "协议", "合同", "判决书", "报警回执", "文件", "名单", "手机", "大屏", "话筒", "签字", "律师", "证据"
)
EXPLAIN_ONLY_RE = re.compile(r"原来[^。！？!?]{0,30}(?:是因为|只是|竟然是|不过是|说白了)|真相(?:就是|是)")
OPEN_STATUS_RE = re.compile(r"(?i)(?:状态|status)\s*[:：]?\s*(?:open|未闭合|未回收|未回扣|待回收|待闭合)|\bopen\b")
CLOSED_HINT_RE = re.compile(r"(?i)closed|close|已闭合|已回收|已回扣|完成|done")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _contains_any(text: str, words: Iterable[str]) -> bool:
    return any(w in (text or "") for w in words)


def _section_block(text: str, header_re: re.Pattern[str]) -> str:
    m = header_re.search(text or "")
    if not m:
        return ""
    rest = text[m.end():]
    m2 = re.search(r"\n##\s+\S", rest)
    return rest[:m2.start()] if m2 else rest


def _extract_core_reversals(setting_text: str) -> List[str]:
    block = _section_block(setting_text, CORE_REVERSAL_RE)
    rows = []
    for bm in BULLET_RE.finditer(block):
        row = re.sub(r"^[^：:]{1,12}\s*[:：]\s*", "", bm.group(1).strip())
        if len(row) >= 4:
            rows.append(row)
    if not rows and block.strip():
        rows = [s.strip() for s in re.split(r"[。！？!?\n]+", block) if len(s.strip()) >= 4]
    return rows[:6]


def _keywords(text: str) -> List[str]:
    tokens = re.findall(r"[一-鿿A-Za-z0-9]{2,8}", text or "")
    stop = {"表层反转", "深层反转", "核心反转", "不是", "而是", "一个", "他们", "她们", "男主", "女主", "发现", "最后"}
    out: List[str] = []
    for token in tokens:
        if token in stop or len(token) < 2:
            continue
        if token not in out:
            out.append(token)
    return out[:8]


def _phase_text(sections: List[Tuple[int, str]], nums: Iterable[int]) -> str:
    allowed = set(nums)
    return "\n".join(content for num, content in sections if num in allowed)


def _prop_phase_hits(props: List[str], sections: List[Tuple[int, str]], ranges: Dict[str, List[int]]) -> Dict[str, Dict[str, Any]]:
    result: Dict[str, Dict[str, Any]] = {}
    for prop in props:
        phases = []
        section_nums = []
        for phase, nums in ranges.items():
            allowed = set(nums)
            if any(prop in content and num in allowed for num, content in sections):
                phases.append(phase)
        for num, content in sections:
            if prop in content:
                section_nums.append(num)
        result[prop] = {"phases": phases, "sections": section_nums}
    return result


def _open_foreshadowing(checkpoint_text: str) -> List[str]:
    rows: List[str] = []
    for line in (checkpoint_text or "").splitlines():
        if OPEN_STATUS_RE.search(line) and not CLOSED_HINT_RE.search(line):
            rows.append(line.strip())
    return rows[:8]


def _finding(kind: str, severity: str, issue: str, fix: str, location: str = "") -> Dict[str, Any]:
    return {
        "category": kind,
        "severity": severity,
        "location": location,
        "issue": issue,
        "fix": fix,
    }


def check_reversal_integrity(
    setting_text: str,
    outline_text: str,
    body_text: str,
    checkpoint_text: str = "",
    audit_context: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    if IMPORT_ERROR is not None or evidence_ladder_check is None or split_sections is None:
        return {
            "verdict": "ERR",
            "findings": [],
            "missing_steps": ["import_error"],
            "section_signals": [],
            "actions": [f"依赖导入失败：{IMPORT_ERROR}"],
            "action_count": 1,
        }

    audit_context = audit_context or (
        profile_resolver.resolve_audit_context(
            setting_text=setting_text,
            outline_text=outline_text,
            body_text=body_text,
        ) if profile_resolver is not None else {}
    )
    thresholds = audit_context.get("thresholds") or {}
    social_strict = bool(thresholds.get("public_reversal_required") or thresholds.get("written_settlement_required"))
    sections = split_sections(body_text or "")
    hits = evidence_ladder_check._section_hits(sections)
    ranges = evidence_ladder_check._phase_ranges(len(sections))
    props = evidence_ladder_check._extract_key_props(setting_text)
    reversals = _extract_core_reversals(setting_text)
    early_text = _phase_text(sections, ranges.get("early") or [])
    middle_text = _phase_text(sections, ranges.get("middle") or [])
    late_text = _phase_text(sections, ranges.get("late") or [])
    whole_text = body_text or ""

    missing: List[str] = []
    findings: List[Dict[str, Any]] = []

    if not sections:
        missing.append("body_sections")
        findings.append(_finding("body_sections", "S1", "正文未检测到 ###N. 节标记，无法检查反转。", "补齐正文分节。", "正文.md"))

    if not reversals:
        missing.append("core_reversal_setting")
        findings.append(_finding("core_reversal_setting", "S1", "设定.md 缺少可解析的 ## 核心反转。", "补表层/深层反转，后文按该反转兑现。", "设定.md"))

    anchor_terms = tuple((audit_context.get("lexicons") or {}).get("anchor_terms") or ())
    generic_carriers = tuple(dict.fromkeys(CARRIER_WORDS + anchor_terms + ("线索", "规则", "禁忌", "信物", "身份", "秘密", "选择", "承诺")))
    generic_reveal_words = tuple(dict.fromkeys(REVEAL_WORDS + ("兑现", "回扣", "确认", "看清", "选", "答案", "规则", "禁忌", "身份", "秘密")))

    early_seed = _contains_any(early_text[:1200], SEED_WORDS + anchor_terms) or any(h.get("has_evidence") for h in hits[:2])
    middle_upgrade = _contains_any(middle_text, UPGRADE_WORDS + anchor_terms) or any(h.get("has_evidence") for h in hits if h["section"] in set(ranges.get("middle") or []))
    late_reveal = _contains_any(late_text, REVEAL_WORDS if social_strict else generic_reveal_words) or any(
        h.get("has_public_reversal") or h.get("has_written_settlement") for h in hits[-2:]
    )
    carrier_late = _contains_any(late_text, CARRIER_WORDS if social_strict else generic_carriers) or any(h.get("has_evidence") for h in hits[-2:])

    if not early_seed:
        missing.append("early_seed")
        findings.append(_finding(
            "early_seed",
            "S1" if social_strict else "S3",
            "前段缺少异常/误导/证据信息差种子，后段反转会显得突兀。",
            "前 1-2 节放一个可见异常、关键锚点或证据物件。",
            "正文.md",
        ))
    if len(sections) >= 4 and not middle_upgrade:
        missing.append("middle_upgrade")
        findings.append(_finding(
            "middle_upgrade",
            "S2" if social_strict else "S3",
            "中段缺少矛盾升级或关键锚点升级，信息差没有加码。",
            "中段新增第二层线索/证据/规则/选择压力，让主线承诺继续升级。",
            "正文.md/小节大纲.md",
        ))
    if not late_reveal:
        missing.append("late_reveal")
        findings.append(_finding(
            "late_reveal",
            "S1" if social_strict else "S3",
            "后段缺少揭示/兑现/回扣信号，核心承诺未落地。",
            "最后三分之一必须让关键线索、规则、身份、能力或证据完成揭示与兑现。",
            "正文.md",
        ))
    if not carrier_late:
        missing.append("reversal_carrier")
        findings.append(_finding(
            "reversal_carrier",
            "S1" if social_strict else "S3",
            "后段兑现缺少证据、动作、台词或物件承载，像作者解释。",
            "用线索、规则、信物、身份标记、能力结果、聊天记录/录音/流水/协议等承载真相。",
            "正文.md",
        ))

    if reversals and not (late_reveal and carrier_late):
        missing.append("core_reversal_late_callback")
        findings.append(_finding(
            "core_reversal_late_callback",
            "S2" if social_strict else "S3",
            "核心反转后段揭示或承载偏弱。",
            "把核心反转的证据、线索、规则、身份标记或关键台词移到后段完成揭示。",
            "正文.md",
        ))

    prop_hits = _prop_phase_hits(props, sections, ranges)
    for prop, info in prop_hits.items():
        phases = info.get("phases") or []
        if not phases:
            missing.append("key_prop_missing")
            findings.append(_finding("key_prop_missing", "S1", f"关键物件未进入正文：{prop}", "让关键物件至少在前段出现、后段回扣。", "设定.md/正文.md"))

    open_rows = _open_foreshadowing(checkpoint_text)
    if open_rows:
        missing.append("foreshadowing_open")
        findings.append(_finding(
            "foreshadowing_open",
            "S1",
            f"过程检查点伏笔表仍有 open/未回收状态：{open_rows[0][:60]}",
            "把伏笔状态改为已回扣，并在正文对应节完成回收。",
            "过程检查点.md",
        ))

    explain_only = bool(EXPLAIN_ONLY_RE.search(late_text)) and not carrier_late
    if explain_only:
        missing.append("explain_only_reversal")
        findings.append(_finding("explain_only_reversal", "S1", "反转疑似只靠‘原来/真相就是’解释，没有证据动作承载。", "删解释腔，改为证据展示、当面对质或书面清算。", "正文.md"))

    blocking_steps = {"body_sections", "core_reversal_setting", "foreshadowing_open", "explain_only_reversal"}
    if social_strict:
        blocking_steps.update({
            "early_seed",
            "late_reveal",
            "reversal_carrier",
            "core_reversal_body_callback",
            "key_prop_missing",
        })
    if any(step in blocking_steps for step in missing):
        verdict = "FAIL"
    elif missing:
        verdict = "WARN"
    else:
        verdict = "PASS"

    actions = [f["fix"] for f in findings]
    return {
        "verdict": verdict,
        "profile_id": audit_context.get("profile_id"),
        "hardness": (audit_context.get("hardness") or {}).get("reversal_integrity_check", "advisory"),
        "findings": findings,
        "missing_steps": missing,
        "actions": actions,
        "action_count": len(actions),
        "core_reversals": reversals,
        "key_props": props,
        "key_prop_phase_hits": prop_hits,
        "section_signals": hits,
        "integrity": {
            "early_seed": early_seed,
            "middle_upgrade": middle_upgrade,
            "late_reveal": late_reveal,
            "reversal_carrier": carrier_late,
            "phase_ranges": ranges,
            "open_foreshadowing_rows": open_rows,
        },
    }


def check_delivery(
    delivery: Path,
    audit_profile: str | None = None,
    genre: str | None = None,
    platform: str | None = None,
) -> Dict[str, Any]:
    setting = _read(delivery / "设定.md") if (delivery / "设定.md").is_file() else ""
    outline = _read(delivery / "小节大纲.md") if (delivery / "小节大纲.md").is_file() else ""
    body = _read(delivery / "正文.md") if (delivery / "正文.md").is_file() else ""
    checkpoint = _read(delivery / "过程检查点.md") if (delivery / "过程检查点.md").is_file() else ""
    audit_context = profile_resolver.resolve_audit_context(
        delivery=delivery,
        audit_profile=audit_profile,
        genre=genre,
        platform=platform,
        setting_text=setting,
        outline_text=outline,
        body_text=body,
    ) if profile_resolver is not None else None
    result = check_reversal_integrity(setting, outline, body, checkpoint, audit_context=audit_context)
    result["delivery"] = str(delivery)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="检查反转信息差是否前种、中升、后揭并闭合伏笔")
    parser.add_argument("--delivery", required=True, help="交付目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1")
    parser.add_argument("--audit-profile", default=None, help="审核画像：auto/generic_short/social_evidence_miniapp/...")
    parser.add_argument("--genre", default=None, help="题材/频向覆盖")
    parser.add_argument("--platform", default=None, help="平台覆盖：fanqie/miniapp/zhihu/generic")
    args = parser.parse_args()

    result = check_delivery(Path(args.delivery), args.audit_profile, args.genre, args.platform)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] reversal_integrity_check delivery={result.get('delivery')}")
        for action in result.get("actions") or []:
            print(f"  • {action}")
    if args.strict and result.get("verdict") != "PASS" and (result.get("verdict") == "ERR" or result.get("hardness") == "hard"):
        sys.exit(1)


if __name__ == "__main__":
    main()
