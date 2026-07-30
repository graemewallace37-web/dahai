#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""intro_blurb_check.py — 导语 / 简介 / 投稿门面 advisory。

从设定标题、一句话梗概、目标平台和正文首屏判断门面是否足够清楚、有钩子、有物件。
结果只接入 platform_score.advisory，不改变 strict 可交付性。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

try:
    import delivery_check
    import opening_check
except Exception as exc:  # pragma: no cover
    delivery_check = None  # type: ignore
    opening_check = None  # type: ignore
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None

CONFLICT_RE = re.compile(r"逃婚|出轨|背叛|退婚|离婚|捉奸|小三|外室|合谋|做局|转移|污蔑|冤枉|抢|偷|骗|逼")
PROP_RE = re.compile(r"礼簿|聊天记录|微信|短信|录音|截图|照片|视频|监控|转账|流水|名单|协议|合同|报告|证据|手机|大屏|判决书|报警回执")
STAKE_RE = re.compile(r"婚礼|礼金|财产|名声|亲戚|全场|报警|起诉|赔偿|离婚|退婚|判决|签字|公开|清算")
HOOK_RE = re.compile(r"[？?]|没想到|竟|居然|原来|直到|谁知道|可|却|偏偏|下一秒|还有|下一页")
ROLE_RE = re.compile(r"我|丈夫|妻子|婆婆|新娘|前夫|小三|外室|妹妹|姐姐|继母|男主|女主|主角")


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


def _story_opening(text: str) -> str:
    if opening_check is not None:
        try:
            return opening_check.story_opening_text(text or "")
        except Exception:
            pass
    return re.sub(r"(?m)^###\s*\d+\..*$", "", text or "").strip()


def _compact(text: str, max_len: int = 120) -> str:
    s = re.sub(r"\s+", " ", text or "").strip()
    return s[:max_len] + "..." if len(s) > max_len else s


def analyze(setting_text: str, body_text: str) -> Dict[str, Any]:
    title = _field(setting_text, "标题")
    logline = _field(setting_text, "一句话梗概")
    platform = _field(setting_text, "目标平台")
    head = _story_opening(body_text)[:260]
    facade_text = "\n".join([title, logline, head])

    signals: List[str] = []
    actions: List[str] = []
    findings: List[Dict[str, Any]] = []
    score = 0

    def add(kind: str, message: str, excerpt: str = "") -> None:
        findings.append({"type": kind, "severity": "advisory", "message": message, "excerpt": _compact(excerpt)})
        actions.append(message)

    if title:
        score += 1
        signals.append("标题")
        if len(title) > 34:
            add("long-title", "标题偏长：短篇门面建议短、狠、像真实故事，避免信息堆满。", title)
    else:
        add("missing-title", "设定.md 缺少机器可读「标题：」，投稿门面不完整。")
    if logline:
        score += 1
        signals.append("一句话梗概")
    else:
        add("missing-logline", "设定.md 缺少「一句话梗概：」，需要一句话讲清冲突和反转承诺。")
    if CONFLICT_RE.search(facade_text):
        score += 2
        signals.append("冲突")
    else:
        add("missing-conflict", "导语门面缺少明确冲突：标题/梗概/首屏至少点出背叛、逃婚、退婚、做局等。", facade_text)
    if PROP_RE.search(facade_text):
        score += 2
        signals.append("证据物件")
    else:
        add("missing-prop", "导语门面缺少可拍出来的证据物件：补礼簿、聊天记录、录音、截图、转账或监控。", facade_text)
    if STAKE_RE.search(facade_text):
        score += 1
        signals.append("利益后果")
    else:
        add("missing-stake", "导语 stakes 偏虚：补婚礼、礼金、财产、名声、报警/起诉等具体损失或后果。", facade_text)
    if HOOK_RE.search(facade_text):
        score += 1
        signals.append("钩子")
    else:
        add("missing-hook", "导语缺少反常钩子：补没想到、直到、谁知道、下一页等信息差承诺。", facade_text)
    if ROLE_RE.search(facade_text):
        score += 1
        signals.append("人物关系")
    else:
        add("missing-role-relation", "导语人物关系不清：至少交代我与施害者的婚恋/家庭关系。", facade_text)
    if not platform:
        add("missing-platform", "设定.md 缺少目标平台，导语门面无法按番茄/小程序/知乎口径校准。")

    if score >= 8:
        facade = "STRONG"
    elif score >= 5:
        facade = "OK"
    else:
        facade = "WEAK"
    verdict = "PASS" if not findings or facade == "STRONG" else "WARN"
    return {
        "verdict": verdict,
        "ok": verdict == "PASS",
        "facade": facade,
        "score": score,
        "signals": signals,
        "actions": actions,
        "action_count": len(actions),
        "findings": findings,
        "advisory_count": len(findings),
        "metrics": {
            "title": title,
            "title_len": len(title),
            "has_logline": bool(logline),
            "platform": platform,
            "head": _compact(head),
        },
        "note": "advisory-only：提示导语/简介/投稿门面，不进入 final_gate strict hard。",
    }


def check_delivery(delivery: Path) -> Dict[str, Any]:
    setting = _read(delivery / "设定.md") if (delivery / "设定.md").is_file() else ""
    body = _read(delivery / "正文.md") if (delivery / "正文.md").is_file() else ""
    result = analyze(setting, body)
    result["delivery"] = str(delivery)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="导语 / 简介 / 投稿门面 advisory 检查")
    parser.add_argument("--delivery", required=True, help="交付目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1（调试用，不进入 final_gate hard）")
    args = parser.parse_args()

    result = check_delivery(Path(args.delivery))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] intro_blurb_check facade={result.get('facade')}")
        for action in result.get("actions") or []:
            print(f"  • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
