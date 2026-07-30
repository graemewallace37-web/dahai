#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dialogue_check.py — 对白底线 hard 门禁。

只拦截“没有场面对白”或引号破损这类确定性问题；声线高级感、角色口癖
等审美判断留给 advisory / 人工改稿，不进入 hard。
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
    from utils_cjk import count_chars_with_punct, split_sections
except Exception as exc:  # pragma: no cover
    IMPORT_ERROR = exc

    def count_chars_with_punct(text: str) -> int:  # type: ignore
        return sum(1 for c in text if not c.isspace())

    def split_sections(text: str) -> List[Tuple[int, str]]:  # type: ignore
        return []
else:
    IMPORT_ERROR = None

DIALOGUE_RE = re.compile(r"[「“\"]([^」”\"]{2,})[」”\"]")
ACTION_RE = re.compile(r"拍|摔|翻|亮|递|按|签|拉黑|退群|报警|起诉|关门|转身|扔|塞|推|抓|攥|抬|低头|走|站|坐|掏|拿|拨|点开|打开|盯|看|冷笑|跪|抢|砸|撕|放|缩回")
QUESTION_ANSWER_RE = re.compile(r"[？?].{0,18}[。！？!?]\s*[「“\"]")


def _compact(text: str, max_len: int = 90) -> str:
    s = re.sub(r"\s+", " ", text or "").strip()
    return s[:max_len] + "..." if len(s) > max_len else s


def _add(findings: List[Dict[str, Any]], kind: str, message: str, section: int | None = None, excerpt: str = "") -> None:
    findings.append({
        "type": kind,
        "severity": "blocking",
        "section": section,
        "message": message,
        "excerpt": _compact(excerpt),
    })


def _quote_balance(text: str) -> List[str]:
    actions: List[str] = []
    pairs = [("「", "」"), ("“", "”")]
    for left, right in pairs:
        if text.count(left) != text.count(right):
            actions.append(f"正文引号不闭合：{left}/{right} 数量不一致（{text.count(left)} != {text.count(right)}）")
    if text.count('"') % 2 == 1:
        actions.append('正文英文双引号数量为奇数，疑似对白引号破损')
    return actions


def _max_run(values: List[bool]) -> int:
    best = cur = 0
    for value in values:
        if value:
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    return best


def analyze(body_text: str) -> Dict[str, Any]:
    if IMPORT_ERROR is not None:
        return {
            "verdict": "ERR",
            "actions": [f"依赖导入失败：{IMPORT_ERROR}"],
            "action_count": 1,
            "findings": [],
            "metrics": {},
        }

    text = body_text or ""
    findings: List[Dict[str, Any]] = []
    details: List[Dict[str, Any]] = []
    sections = split_sections(text)
    if not sections:
        _add(findings, "missing-sections", "正文.md 未检测到 ###N. 节标，无法检查对白分布")
        sections = [(0, text)] if text.strip() else []

    for msg in _quote_balance(text):
        _add(findings, "broken-quote", msg)

    rows: List[Dict[str, Any]] = []
    zero_dialogue: List[int] = []
    low_dialogue: List[int] = []
    for num, content in sections:
        dialogues = DIALOGUE_RE.findall(content or "")
        d_count = len(dialogues)
        chars = count_chars_with_punct(content or "")
        action_hits = len(ACTION_RE.findall(content or ""))
        rows.append({
            "section": num,
            "chars_with_punct": chars,
            "dialogue_count": d_count,
            "action_hits": action_hits,
            "dialogue_ratio_per_1000": round(d_count * 1000 / max(chars, 1), 2),
            "sample_dialogues": [_compact(d) for d in dialogues[:3]],
        })
        if chars >= 400 and d_count == 0:
            zero_dialogue.append(num)
        elif chars >= 600 and d_count < 2:
            low_dialogue.append(num)
        if d_count >= 12 and action_hits <= 2:
            details.append({
                "type": "dialogue-heavy-risk",
                "section": num,
                "message": f"第 {num} 节对白偏密但动作 beat 偏少，建议插入动作/物件",
            })
        if len(QUESTION_ANSWER_RE.findall(content or "")) >= 6:
            details.append({
                "type": "interrogation-tone-risk",
                "section": num,
                "message": f"第 {num} 节连续问答偏密，注意别写成审讯记录",
            })

    if zero_dialogue:
        run = _max_run([row["section"] in zero_dialogue for row in rows])
        if run >= 1:
            _add(findings, "zero-dialogue-section", f"以下正文节缺少对白：第 {'、'.join(map(str, zero_dialogue[:12]))} 节；短篇场面必须有对峙声")
    if len(sections) >= 4 and len(low_dialogue) / max(len(sections), 1) > 0.45:
        _add(findings, "global-low-dialogue", "对白密度长期偏低，正文容易变成说明文复述")

    total_dialogue = sum(int(row["dialogue_count"]) for row in rows)
    avg_dialogue = round(total_dialogue / max(len(rows), 1), 2)
    actions = [f["message"] for f in findings]
    return {
        "verdict": "FAIL" if findings else "PASS",
        "actions": actions,
        "action_count": len(actions),
        "findings": findings,
        "details": details[:20],
        "metrics": {
            "section_count": len(rows),
            "dialogue_count": total_dialogue,
            "avg_dialogue_per_section": avg_dialogue,
            "zero_dialogue_sections": zero_dialogue,
            "low_dialogue_sections": low_dialogue,
            "detail_count": len(details),
        },
        "section_metrics": rows,
    }


def check_delivery(delivery: Path) -> Dict[str, Any]:
    body = delivery / "正文.md"
    text = body.read_text(encoding="utf-8", errors="replace") if body.is_file() else ""
    result = analyze(text)
    result["delivery"] = str(delivery)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="对白底线 hard 门禁：缺对白/引号破损/说明文倾向")
    parser.add_argument("--delivery", required=True, help="交付目录")
    parser.add_argument("--skill-root", default=None, help="兼容参数；本脚本不读取 skill-root")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1")
    args = parser.parse_args()

    result = check_delivery(Path(args.delivery))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] dialogue_check delivery={result.get('delivery')}")
        for action in result.get("actions") or []:
            print(f"  • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
