#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""expectation_check.py — 期待感管理 advisory。

检查每节是否制造、推进或兑现读者期待，避免连续流水账和中段无新问题。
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
    from utils_cjk import split_sections
except Exception:  # pragma: no cover
    def split_sections(text: str) -> List[Tuple[int, str]]:  # type: ignore
        return []

SETUP_RE = re.compile(r"[？?]|谁|为什么|怎么|凭什么|没想到|竟|居然|偏偏|不对|异常|奇怪|忽然|突然|直到|门|手机|电话|消息")
PROGRESS_RE = re.compile(r"第二|新|又|再|更|升级|下一页|还有|完整|备份|名单|转账|监控|录音|截图|证据|公开|逼问|反咬|互咬")
PAYOFF_RE = re.compile(r"原来|其实|真相|揭穿|拆穿|锁定|证明|公开|清算|报警|起诉|签字|赔偿|判决|退婚|离婚")
TAIL_HOOK_RE = re.compile(r"[？?！!]|忽然|突然|却|竟|手机|电话|消息|门|名单|下一页|还有|证据|监控|录音|脚步声|震动|弹出")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _compact(text: str, max_len: int = 90) -> str:
    s = re.sub(r"\s+", " ", text or "").strip()
    return s[:max_len] + "..." if len(s) > max_len else s


def _row(num: int, content: str) -> Dict[str, Any]:
    tail = re.sub(r"\s+", "", content or "")[-100:]
    setup = len(SETUP_RE.findall(content or ""))
    progress = len(PROGRESS_RE.findall(content or ""))
    payoff = len(PAYOFF_RE.findall(content or ""))
    hook = bool(TAIL_HOOK_RE.search(tail))
    score = int(setup > 0) + int(progress > 0) + int(payoff > 0) + int(hook)
    return {
        "section": num,
        "setup_hits": setup,
        "progress_hits": progress,
        "payoff_hits": payoff,
        "tail_hook": hook,
        "expectation_score": score,
        "sample_tail": _compact(tail),
    }


def _is_weak(row: Dict[str, Any]) -> bool:
    return int(row.get("expectation_score") or 0) <= 0


def _max_weak_run(rows: List[Dict[str, Any]]) -> int:
    best = 0
    cur = 0
    for row in rows:
        if _is_weak(row):
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    return best


def analyze(body_text: str, outline_text: str = "") -> Dict[str, Any]:
    sections = split_sections(body_text or "")
    if not sections and body_text.strip():
        sections = [(0, body_text)]
    rows = [_row(num, content) for num, content in sections]
    actions: List[str] = []
    findings: List[Dict[str, Any]] = []

    def add(kind: str, message: str, section: int | None = None, excerpt: str = "") -> None:
        findings.append({
            "type": kind,
            "severity": "advisory",
            "section": section,
            "message": message,
            "excerpt": _compact(excerpt),
        })
        actions.append(message)

    if not rows:
        add("missing-body", "正文为空或缺少可分析内容，无法判断期待感管理。")
    else:
        weak = [r for r in rows if _is_weak(r)]
        if rows[0]["setup_hits"] == 0 and rows[0]["progress_hits"] == 0:
            add("weak-opening-expectation", "第 1 节没有制造明确问题或反常期待：首节需让读者想知道下一步证据/真相。", rows[0]["section"], rows[0].get("sample_tail") or "")
        weak_run = _max_weak_run(rows)
        if weak_run >= 2:
            add("consecutive-weak-expectation", f"连续 {weak_run} 节期待感偏弱：每节至少制造、推进、兑现或节尾卡钩一个动作。")
        if len(weak) >= max(3, len(rows) // 3):
            add("many-weak-sections", f"期待感弱节偏多：{len(weak)}/{len(rows)} 节 expectation_score≤1。")
        if rows and int(rows[-1].get("payoff_hits") or 0) == 0:
            add("weak-final-payoff", "收尾节缺少兑现信号：后段应明确揭穿、清算、签字、赔偿或判决。", rows[-1]["section"], rows[-1].get("sample_tail") or "")
        if outline_text and "付费点建议" in outline_text and not any(r["progress_hits"] or r["tail_hook"] for r in rows[1:-1] or rows):
            add("paywall-expectation-not-supported", "大纲有付费点建议，但正文中段缺少新证据/节尾钩子支撑付费期待。")

    verdict = "WARN" if findings else "PASS"
    return {
        "verdict": verdict,
        "ok": verdict == "PASS",
        "actions": actions,
        "action_count": len(actions),
        "findings": findings,
        "advisory_count": len(findings),
        "section_metrics": rows,
        "metrics": {
            "section_count": len(rows),
            "weak_sections": [r["section"] for r in rows if _is_weak(r)],
            "max_weak_run": _max_weak_run(rows),
        },
        "note": "advisory-only：提示期待感管理，不进入 final_gate strict hard。",
    }


def check_delivery(delivery: Path) -> Dict[str, Any]:
    body = _read(delivery / "正文.md") if (delivery / "正文.md").is_file() else ""
    outline = _read(delivery / "小节大纲.md") if (delivery / "小节大纲.md").is_file() else ""
    result = analyze(body, outline)
    result["delivery"] = str(delivery)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="期待感管理 advisory 检查")
    parser.add_argument("--delivery", required=True, help="交付目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1（调试用，不进入 final_gate hard）")
    args = parser.parse_args()

    result = check_delivery(Path(args.delivery))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] expectation_check advisory={result.get('advisory_count')}")
        for action in result.get("actions") or []:
            print(f"  • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
