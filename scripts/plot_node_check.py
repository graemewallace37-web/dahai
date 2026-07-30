#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""plot_node_check.py — 小节大纲 / 正文节点密度 hard 门禁。

确保大纲节数、正文节数、机器可读字段不漂移；节级生产表增强项只给 details，
不破坏既有 5 件套兼容。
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
    import delivery_check
    from process_guard import load_writing_plan
    from utils_cjk import count_chars_with_punct, split_sections
except Exception as exc:  # pragma: no cover
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None

BASE_FIELDS = {
    "功能": ("功能",),
    "内容": ("内容", "主事件"),
    "情绪": ("情绪",),
    "钩子": ("钩子", "承接"),
}
PRODUCTION_FIELDS = {
    "子事件": ("子事件", "节点", "beat", "Beat"),
    "人物/关系变化": ("人物", "关系变化", "立场变化"),
    "因果/逻辑链": ("因果", "逻辑链", "所以", "因此"),
    "读者新获知": ("读者新获知", "新获知", "信息差", "新信息"),
}
EVENT_WORD_RE = re.compile(r"转账|截图|聊天记录|礼簿|名单|监控|协议|报警|签字|公开|揭穿|拆穿|反杀|清算|合谋|反咬|跪|抢|摔|递|亮|翻")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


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


def _has_any_field(block: str, aliases: Iterable[str]) -> bool:
    return any(re.search(rf"(?m)^\s*{re.escape(alias)}\s*[:：]", block or "") for alias in aliases)


def _outline_nums(outline_text: str) -> List[int]:
    return [num for num, _ in delivery_check._split_outline_sections(outline_text or "")]


def check_nodes(delivery: Path, outline_text: str, body_text: str) -> Dict[str, Any]:
    if IMPORT_ERROR is not None:
        return {
            "verdict": "ERR",
            "actions": [f"依赖导入失败：{IMPORT_ERROR}"],
            "action_count": 1,
            "findings": [],
        }

    findings: List[Dict[str, Any]] = []
    details: List[Dict[str, Any]] = []
    outline_sections = delivery_check._split_outline_sections(outline_text or "")
    body_sections = split_sections(body_text or "")
    outline_nums = [num for num, _ in outline_sections]
    body_nums = [num for num, _ in body_sections]

    if not outline_sections:
        _add(findings, "missing-outline-sections", "小节大纲.md 未检测到 ###N. 节标")
    if not body_sections:
        _add(findings, "missing-body-sections", "正文.md 未检测到 ###N. 节标")

    if outline_nums:
        expected = list(range(1, len(outline_nums) + 1))
        if outline_nums != expected:
            _add(findings, "bad-outline-sequence", f"小节大纲节号必须从 1 连续递增；实际 {outline_nums[:30]}")
    if body_nums:
        expected = list(range(1, len(body_nums) + 1))
        if body_nums != expected:
            _add(findings, "bad-body-sequence", f"正文节号必须从 1 连续递增；实际 {body_nums[:30]}")
    if outline_sections and body_sections and len(outline_sections) != len(body_sections):
        _add(findings, "outline-body-count-mismatch", f"小节大纲节数 {len(outline_sections)} ≠ 正文节数 {len(body_sections)}")

    plan = load_writing_plan(delivery) or {}
    if plan.get("chapters") is not None:
        try:
            planned = int(plan["chapters"])
        except Exception:
            planned = None
        if planned is not None:
            if outline_sections and len(outline_sections) != planned:
                _add(findings, "outline-plan-mismatch", f"小节大纲节数 {len(outline_sections)} ≠ 选题计划 {planned} 章")
            if body_sections and len(body_sections) != planned:
                _add(findings, "body-plan-mismatch", f"正文节数 {len(body_sections)} ≠ 选题计划 {planned} 章")

    missing_base: Dict[str, List[str]] = {}
    weak_production: Dict[str, List[str]] = {}
    for num, block in outline_sections:
        miss = [label for label, aliases in BASE_FIELDS.items() if not _has_any_field(block, aliases)]
        if miss:
            missing_base[str(num)] = miss
            _add(findings, "outline-base-fields-missing", f"小节大纲.md 第 {num} 节缺少机器可读字段：{' / '.join(miss)}", num, block[:140])
        soft = [label for label, aliases in PRODUCTION_FIELDS.items() if not any(alias in block for alias in aliases)]
        if soft:
            weak_production[str(num)] = soft
            details.append({
                "type": "production-fields-missing",
                "section": num,
                "message": f"第 {num} 节可补节级生产表字段：{' / '.join(soft)}",
            })

    weak_density: List[int] = []
    for num, content in body_sections:
        chars = count_chars_with_punct(content or "")
        event_hits = len(EVENT_WORD_RE.findall(content or ""))
        if chars >= 700 and event_hits < 2:
            weak_density.append(num)
            details.append({
                "type": "body-node-density-risk",
                "section": num,
                "message": f"第 {num} 节事件/证据节点偏少（{event_hits}<2），建议补子事件或新信息",
            })
    best = cur = 0
    weak_set = set(weak_density)
    for num, _ in body_sections:
        if num in weak_set:
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    if best >= 3:
        _add(findings, "body-node-density-collapse", f"连续 {best} 节正文事件/证据节点过稀，疑似流水账扩写")

    actions = [f["message"] for f in findings]
    return {
        "verdict": "FAIL" if findings else "PASS",
        "actions": actions,
        "action_count": len(actions),
        "findings": findings,
        "details": details[:30],
        "metrics": {
            "outline_sections": len(outline_sections),
            "body_sections": len(body_sections),
            "outline_nums": outline_nums,
            "body_nums": body_nums,
            "missing_base_fields": missing_base,
            "weak_production_fields": weak_production,
            "weak_density_sections": weak_density,
            "detail_count": len(details),
            "plan": plan,
        },
    }


def check_delivery(delivery: Path) -> Dict[str, Any]:
    outline = _read(delivery / "小节大纲.md") if (delivery / "小节大纲.md").is_file() else ""
    body = _read(delivery / "正文.md") if (delivery / "正文.md").is_file() else ""
    result = check_nodes(delivery, outline, body)
    result["delivery"] = str(delivery)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="小节大纲/正文节点密度 hard 门禁")
    parser.add_argument("--delivery", required=True, help="交付目录")
    parser.add_argument("--skill-root", default=None, help="兼容参数；本脚本不读取 skill-root")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1")
    args = parser.parse_args()

    result = check_delivery(Path(args.delivery))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] plot_node_check delivery={result.get('delivery')}")
        for action in result.get("actions") or []:
            print(f"  • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
