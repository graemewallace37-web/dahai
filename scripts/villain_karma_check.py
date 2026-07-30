#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""villain_karma_check.py — 反派作恶—报应闭环 advisory。

该脚本只做质量提示：检查施害动作是否可见、报应是否有代价、清算是否对应作恶。
结果接入 platform_score.advisory，不改变 final_gate strict 可交付性。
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
    from utils_cjk import split_sections
except Exception:  # pragma: no cover
    def split_sections(text: str) -> List[Tuple[int, str]]:  # type: ignore
        return []

HARM_RE = re.compile(r"逃婚|出轨|背叛|合谋|转移|偷|抢|骗|污蔑|冤枉|逼|威胁|狡辩|反咬|甩锅|拿了钱|收了钱|外室|小三|做局")
KARMA_RE = re.compile(r"报警|起诉|赔偿|退婚|离婚|签字|协议|判决|坐牢|拘留|清算|公开|当众|大屏|全场|冻结|退还|吐出来|道歉|跪")
MIRROR_RE = re.compile(r"退还|赔偿|吐出来|清算|签字|协议|流水|礼金|名单|转账|证据|报警回执|判决书")
ESCALATION_RE = re.compile(r"又|再|第二|更|升级|反咬|互相|互咬|甩锅|翻脸|拆台|下一页|还有|完整")
VILLAIN_WORD_RE = re.compile(r"反派|施害者|婆婆|小三|外室|伴娘|继母|妹妹|前夫|丈夫|新娘|苏曼|顾琛|他们|她们")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _compact(text: str, max_len: int = 90) -> str:
    s = re.sub(r"\s+", " ", text or "").strip()
    return s[:max_len] + "..." if len(s) > max_len else s


def _phase_text(sections: List[Tuple[int, str]], start_ratio: float, end_ratio: float) -> str:
    if not sections:
        return ""
    n = len(sections)
    start = max(0, int(n * start_ratio))
    end = max(start + 1, int(n * end_ratio))
    return "\n".join(content for _, content in sections[start:end])


def analyze(setting_text: str, outline_text: str, body_text: str) -> Dict[str, Any]:
    text = "\n".join([setting_text or "", outline_text or "", body_text or ""])
    sections = split_sections(body_text or "")
    first = _phase_text(sections, 0.0, 0.4) or (body_text or "")[:1200]
    middle = _phase_text(sections, 0.3, 0.75)
    late = _phase_text(sections, 0.65, 1.0) or (body_text or "")[-1600:]

    harm_hits = sorted(set(HARM_RE.findall(text)))
    early_harm = sorted(set(HARM_RE.findall(first)))
    escalation_hits = sorted(set(ESCALATION_RE.findall(middle + "\n" + late)))
    karma_hits = sorted(set(KARMA_RE.findall(late)))
    mirror_hits = sorted(set(MIRROR_RE.findall(late)))
    villain_hits = sorted(set(VILLAIN_WORD_RE.findall(text)))

    actions: List[str] = []
    findings: List[Dict[str, Any]] = []

    def add(kind: str, message: str, excerpt: str = "") -> None:
        findings.append({
            "type": kind,
            "severity": "advisory",
            "message": message,
            "excerpt": _compact(excerpt),
        })
        actions.append(message)

    if not harm_hits:
        add("missing-visible-harm", "反派作恶不够可见：正文/设定需写出逃婚、背叛、转移财产、污蔑或合谋等具体伤害。", first)
    elif len(early_harm) == 0:
        add("late-harm", "反派作恶信号出现偏晚：前段应先让读者看见具体伤害，报应才有爽感。", first)
    if harm_hits and len(escalation_hits) < 2:
        add("weak-harm-escalation", "反派作恶缺少升级或互咬：中段可加入甩锅、反咬、第二份证据或更高代价。", middle)
    if not karma_hits:
        add("missing-karma", "反派报应不够落地：后段需有报警、起诉、赔偿、签字、公开清算等确定代价。", late)
    if karma_hits and len(mirror_hits) < 2:
        add("weak-mirrored-karma", "报应与作恶对应不够强：谁拿钱就退钱/赔偿，谁合谋就被证据公开锁死。", late)
    if villain_hits and not re.search(r"互咬|反咬|甩锅|翻脸|拆台", middle + "\n" + late):
        add("missing-villain-self-devour", "反派自食其果层次可加强：让施害者互相甩锅或反咬，清算更痛快。", late)

    verdict = "WARN" if findings else "PASS"
    return {
        "verdict": verdict,
        "ok": verdict == "PASS",
        "actions": actions,
        "action_count": len(actions),
        "findings": findings,
        "advisory_count": len(findings),
        "metrics": {
            "section_count": len(sections),
            "harm_hits": harm_hits,
            "early_harm_hits": early_harm,
            "escalation_hits": escalation_hits,
            "karma_hits": karma_hits,
            "mirror_hits": mirror_hits,
            "villain_hits": villain_hits,
        },
        "note": "advisory-only：提示反派作恶—报应闭环，不进入 final_gate strict hard。",
    }


def check_delivery(delivery: Path) -> Dict[str, Any]:
    setting = _read(delivery / "设定.md") if (delivery / "设定.md").is_file() else ""
    outline = _read(delivery / "小节大纲.md") if (delivery / "小节大纲.md").is_file() else ""
    body = _read(delivery / "正文.md") if (delivery / "正文.md").is_file() else ""
    result = analyze(setting, outline, body)
    result["delivery"] = str(delivery)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="反派作恶—报应闭环 advisory 检查")
    parser.add_argument("--delivery", required=True, help="交付目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1（调试用，不进入 final_gate hard）")
    args = parser.parse_args()

    result = check_delivery(Path(args.delivery))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] villain_karma_check advisory={result.get('advisory_count')}")
        for action in result.get("actions") or []:
            print(f"  • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
