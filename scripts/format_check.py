#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""format_check.py — 正文格式 hard 门禁。

只卡确定性格式事故：节标缺失/不连续、空行、Markdown 工程痕迹、缩进块、
正文混入代码围栏或大纲元信息。轻微排版建议放入 details，不把审美偏好当 hard。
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
    from utils_cjk import count_chars_with_punct, split_sections
except Exception as exc:  # pragma: no cover
    IMPORT_ERROR = exc

    def count_chars_with_punct(text: str) -> int:  # type: ignore
        return sum(1 for c in text if not c.isspace())

    def split_sections(text: str) -> List[Tuple[int, str]]:  # type: ignore
        return []
else:
    IMPORT_ERROR = None

SECTION_MARK_RE = re.compile(r"(?m)^###\s*(\d+)\.")
EMPTY_LINE_RE = re.compile(r"\n[ \t　]*\n")
LEADING_INDENT_RE = re.compile(r"(?m)^(?!###)([ \t　]{2,})\S")
MARKDOWN_RE = re.compile(r"```|^\s*[-*_]{3,}\s*$|\*\*[^*]+\*\*|^\s*\|.+\|\s*$", re.M)
BULLET_RE = re.compile(r"(?m)^\s*(?:[-*•]|\d+[.、])\s*(?:功能|内容|情绪|钩子|反转|爽点|字数|人物|伏笔)\s*[:：]")
META_RE = re.compile(r"本节|本章|上一章|下一章|细纲|情节点|剧情推进|读者|作者的话|未完待续|TODO|placeholder", re.I)
QUOTE_LINE_RE = re.compile(r"^[「“\"].+[」”\"](?:[。！？!?])?$")
INLINE_DIALOGUE_RE = re.compile(r"[「“\"][^」”\"]{2,}[」”\"]")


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


def _section_numbers(text: str) -> List[int]:
    return [int(m.group(1)) for m in SECTION_MARK_RE.finditer(text or "")]


def _line_section_map(text: str) -> Dict[int, int]:
    current = 0
    mapping: Dict[int, int] = {}
    for idx, line in enumerate((text or "").splitlines(), 1):
        m = SECTION_MARK_RE.match(line)
        if m:
            current = int(m.group(1))
        mapping[idx] = current
    return mapping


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
    nums = _section_numbers(text)
    sections = split_sections(text)

    if not text.strip():
        _add(findings, "empty-body", "正文.md 为空，无法进行格式门禁")
    if not nums:
        _add(findings, "missing-section-mark", "正文.md 未检测到连续 ###N. 节标")
    else:
        expected = list(range(1, len(nums) + 1))
        if nums != expected:
            _add(findings, "bad-section-sequence", f"正文节号必须从 1 连续递增；实际 {nums[:30]}")

    if EMPTY_LINE_RE.search(text):
        _add(findings, "empty-line", "正文.md 存在空行；正式正文应单行连续排版，不留无意义空行")

    line_to_sec = _line_section_map(text)
    for m in LEADING_INDENT_RE.finditer(text):
        line_no = text.count("\n", 0, m.start()) + 1
        _add(findings, "leading-indent", f"正文第 {line_no} 行存在缩进块，疑似复制格式未清理", line_to_sec.get(line_no), m.group(0))
        break

    for m in MARKDOWN_RE.finditer(text):
        line_no = text.count("\n", 0, m.start()) + 1
        _add(findings, "markdown-leak", f"正文第 {line_no} 行混入 Markdown/代码/表格格式", line_to_sec.get(line_no), m.group(0))
        break

    for m in BULLET_RE.finditer(text):
        line_no = text.count("\n", 0, m.start()) + 1
        _add(findings, "outline-field-leak", f"正文第 {line_no} 行混入大纲字段，像把小节表直接粘进正文", line_to_sec.get(line_no), m.group(0))
        break

    for idx, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("###"):
            continue
        if META_RE.search(s):
            _add(findings, "meta-word-leak", f"正文第 {idx} 行出现工程/读者元信息：{_compact(s)}", line_to_sec.get(idx), s)
            break
        if len(s) > 180 and INLINE_DIALOGUE_RE.search(s) and not QUOTE_LINE_RE.match(s):
            details.append({
                "type": "inline-dialogue-long-line",
                "section": line_to_sec.get(idx),
                "message": f"第 {idx} 行对白嵌在长叙述里，建议拆成独立对话行",
                "excerpt": _compact(s),
            })

    section_rows = []
    for num, content in sections:
        lines = [ln for ln in content.splitlines() if ln.strip()]
        section_rows.append({
            "section": num,
            "line_count": len(lines),
            "chars_with_punct": count_chars_with_punct(content),
            "dialogue_lines": sum(1 for ln in lines if QUOTE_LINE_RE.match(ln.strip())),
        })

    actions = [f["message"] for f in findings]
    return {
        "verdict": "FAIL" if findings else "PASS",
        "actions": actions,
        "action_count": len(actions),
        "findings": findings,
        "details": details[:20],
        "metrics": {
            "section_count": len(sections),
            "section_numbers": nums,
            "char_count_with_punct": count_chars_with_punct(text),
            "detail_count": len(details),
        },
        "section_metrics": section_rows,
    }


def check_delivery(delivery: Path) -> Dict[str, Any]:
    body = delivery / "正文.md"
    text = body.read_text(encoding="utf-8", errors="replace") if body.is_file() else ""
    result = analyze(text)
    result["delivery"] = str(delivery)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="正文格式 hard 门禁：节标/空行/Markdown/工程痕迹")
    parser.add_argument("--delivery", required=True, help="交付目录")
    parser.add_argument("--skill-root", default=None, help="兼容参数；本脚本不读取 skill-root")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1")
    args = parser.parse_args()

    result = check_delivery(Path(args.delivery))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] format_check delivery={result.get('delivery')}")
        for action in result.get("actions") or []:
            print(f"  • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
