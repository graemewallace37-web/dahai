#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""platform_fit_check.py — 平台适配画像 advisory。

按目标平台归一为 fanqie / miniapp / zhihu / generic，检查开头、体量、付费点、节尾和结局口径。
结果只接入 platform_score.advisory，不改变 strict 可交付性。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

try:
    import delivery_check
    import opening_check
    import review_check
    from utils_cjk import count_chars, split_sections
except Exception as exc:  # pragma: no cover
    delivery_check = None  # type: ignore
    opening_check = None  # type: ignore
    review_check = None  # type: ignore
    IMPORT_ERROR = exc

    def count_chars(text: str) -> int:  # type: ignore
        return len(re.findall(r"[一-鿿㐀-䶿A-Za-z0-9]", text or ""))

    def split_sections(text: str) -> List[Tuple[int, str]]:  # type: ignore
        return []
else:
    IMPORT_ERROR = None

PAYWALL_RE = re.compile(r"付费点建议\s*[:：].*第\s*([0-9一二三四五六七八九十两]+)\s*节")
TAIL_RE = re.compile(r"[？?！!]|忽然|突然|却|竟|手机|电话|消息|门|名单|证据|转账|录音|监控|下一页|还有|弹出|跪下|报警")
SETTLEMENT_RE = re.compile(r"报警|起诉|赔偿|退婚|离婚|签字|协议|判决|清算|冻结|退还|公开|当众")
ZHIHU_RE = re.compile(r"不对劲|奇怪|异常|直到|后来|原来|其实|真相|才知道|生活|细节|我发现")
FANQIE_RE = re.compile(r"当众|大屏|全场|证据|反杀|清算|礼簿|聊天记录|转账|监控|赔偿")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _field(text: str, field: str) -> str:
    if delivery_check is not None:
        try:
            return delivery_check._extract_field_line(text or "", field)
        except Exception:
            pass
    m = re.search(rf"(?m)^\s*(?:[-*•]\s*)?{re.escape(field)}\s*[:：]\s*(.+?)\s*$", text or "")
    return m.group(1).strip() if m else ""


def _normalize_platform(raw: str) -> str:
    if review_check is not None:
        try:
            return review_check.normalize_platform(raw)
        except Exception:
            pass
    r = (raw or "").lower()
    if "番茄" in r or "fanqie" in r:
        return "fanqie"
    if "小程序" in r or "mini" in r:
        return "miniapp"
    if "知乎" in r or "盐言" in r or "zhihu" in r:
        return "zhihu"
    return "generic"


def _pay_sections(outline_text: str) -> List[int]:
    if delivery_check is not None:
        try:
            contract = delivery_check._extract_platform_contract("", outline_text or "", "")
            return list(contract.get("payment_sections") or [])
        except Exception:
            pass
    nums: List[int] = []
    for m in re.finditer(r"第\s*(\d+)\s*节", outline_text or ""):
        nums.append(int(m.group(1)))
    return nums


def _weak_tail_sections(sections: List[Tuple[int, str]]) -> List[int]:
    weak: List[int] = []
    for num, content in sections[:-1]:
        tail = re.sub(r"\s+", "", content or "")[-90:]
        if tail and not TAIL_RE.search(tail):
            weak.append(num)
    return weak


def analyze(setting_text: str, outline_text: str, body_text: str) -> Dict[str, Any]:
    platform_raw = _field(setting_text, "目标平台")
    platform = _normalize_platform(platform_raw)
    sections = split_sections(body_text or "")
    chars = count_chars(body_text or "")
    opening = opening_check.analyze(body_text or "") if opening_check is not None else {}
    pay_sections = _pay_sections(outline_text or "")
    weak_tails = _weak_tail_sections(sections)
    late = "\n".join(content for _, content in sections[-2:]) if sections else (body_text or "")[-1200:]
    first = sections[0][1] if sections else (body_text or "")[:900]

    actions: List[str] = []
    findings: List[Dict[str, Any]] = []

    def add(kind: str, message: str) -> None:
        findings.append({"type": kind, "severity": "advisory", "message": message})
        actions.append(message)

    if not platform_raw:
        add("missing-platform", "设定.md 缺少目标平台：无法按番茄/小程序/知乎/generic 做投放口径适配。")
    if chars and (chars < 8000 or chars > 30000):
        add("length-out-of-short-range", f"全文字数 {chars} 不在 8000–30000 短篇区间，需按平台体量重排。")

    if platform in ("fanqie", "miniapp"):
        if not opening.get("strict_opening"):
            add("opening-not-platform-fast", "番茄/小程序口径要求前三句爆点 + 前100字事件密度，当前 strict_opening 不稳。")
        if not pay_sections:
            add("missing-paywall-plan", "番茄/小程序口径缺少付费点建议：小节大纲需写明第 N 节末卡什么信息。")
        elif sections:
            first_pay = min(pay_sections)
            if first_pay > max(2, len(sections) // 3 + 1):
                add("paywall-too-late", f"首个付费点在第 {first_pay} 节，短篇投放可能偏晚；建议前 1/3 内出现强卡点。")
        if len(weak_tails) >= max(2, len(sections) // 3):
            add("weak-page-turn-density", f"节尾翻页偏弱：{len(weak_tails)} 节缺新证据/消息/反常钩子。")
        if not SETTLEMENT_RE.search(late):
            add("missing-hard-settlement", "结局缺少确定清算动作：番茄/小程序建议给报警、起诉、赔偿、签字或公开清算。")
        if platform == "fanqie" and not FANQIE_RE.search(body_text or ""):
            add("weak-fanqie-signals", "番茄口径爽感信号偏少：补当众公开、证据反杀、清算赔偿等强反馈。")
    elif platform == "zhihu":
        if not ZHIHU_RE.search(first):
            add("weak-zhihu-abnormality", "知乎/盐言口径开头缺生活违和或信息差：建议用一个不对劲细节延迟揭示。")
        if not re.search(r"原来|其实|真相|才知道|直到", body_text or ""):
            add("weak-zhihu-reveal", "知乎/盐言口径缺延迟揭示和回扣词信号，中后段需要一次信息翻面。")
        if opening.get("opening_type") == "slow_background_open" and not opening.get("strict_opening"):
            add("slow-zhihu-opening", "知乎也不能纯背景慢热：生活化违和应在前三句出现，不先铺天气/回忆。")
    else:
        if not sections:
            add("generic-no-sections", "通用短篇仍建议保留 ###N. 分节，便于节奏和门禁定位。")
        if not SETTLEMENT_RE.search(late):
            add("generic-weak-ending", "通用口径结尾仍需确定性行动闭环，避免只写情绪释然。")

    verdict = "WARN" if findings else "PASS"
    return {
        "verdict": verdict,
        "ok": verdict == "PASS",
        "platform": platform,
        "platform_raw": platform_raw,
        "actions": actions,
        "action_count": len(actions),
        "findings": findings,
        "advisory_count": len(findings),
        "metrics": {
            "char_count": chars,
            "section_count": len(sections),
            "payment_sections": pay_sections,
            "weak_tail_sections": weak_tails,
            "opening_type": opening.get("opening_type"),
            "strict_opening": opening.get("strict_opening"),
        },
        "note": "advisory-only：提示平台适配画像，不进入 final_gate strict hard。",
    }


def check_delivery(delivery: Path) -> Dict[str, Any]:
    setting = _read(delivery / "设定.md") if (delivery / "设定.md").is_file() else ""
    outline = _read(delivery / "小节大纲.md") if (delivery / "小节大纲.md").is_file() else ""
    body = _read(delivery / "正文.md") if (delivery / "正文.md").is_file() else ""
    result = analyze(setting, outline, body)
    result["delivery"] = str(delivery)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="平台适配画像 advisory 检查")
    parser.add_argument("--delivery", required=True, help="交付目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1（调试用，不进入 final_gate hard）")
    args = parser.parse_args()

    result = check_delivery(Path(args.delivery))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] platform_fit_check platform={result.get('platform')}")
        for action in result.get("actions") or []:
            print(f"  • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
