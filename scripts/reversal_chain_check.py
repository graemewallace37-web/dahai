#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reversal_chain_check.py — 多层反转因果链 hard 门禁。

在 reversal_integrity_check 的“前种异常/中段升级/后段揭示”基础上，额外检查
设定里的多层反转是否有递进因果、证据承载与后段兑现。只把核心链路断裂判 FAIL。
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
    import reversal_integrity_check
    from utils_cjk import split_sections
except Exception as exc:  # pragma: no cover
    IMPORT_ERROR = exc

    def split_sections(text: str) -> List[Tuple[int, str]]:  # type: ignore
        return []
else:
    IMPORT_ERROR = None

CORE_REVERSAL_RE = re.compile(r"^##\s*核心反转\s*$", re.M)
BULLET_RE = re.compile(r"(?m)^\s*(?:[-*•]|\d+[.、])\s*(.+?)\s*$")
SEED_WORDS = ("异常", "不对", "奇怪", "反常", "没想到", "偏偏", "直到", "时间线", "名单", "记录", "证据", "眼神", "沉默", "聊天记录", "礼簿", "截图")
UPGRADE_WORDS = ("升级", "第二", "又", "再", "更", "新", "完整", "恢复", "备份", "流水", "监控", "录音", "截图", "名单", "互咬", "下一页", "曝光")
REVEAL_WORDS = ("原来", "真相", "合谋", "主谋", "公开", "当众", "全场", "大屏", "揭穿", "拆穿", "反杀", "清算", "判决", "报警", "起诉", "签字", "赔偿")
CARRIER_WORDS = (
    "礼簿", "聊天记录", "微信", "短信", "录音", "语音", "截图", "照片", "视频", "监控", "转账", "流水", "账册",
    "协议", "合同", "判决书", "报警回执", "文件", "名单", "手机", "大屏", "话筒", "签字", "律师", "证据",
)
CAUSE_WORDS = ("因为", "所以", "导致", "才", "因此", "于是", "原来", "背后", "真正", "不是", "而是", "合谋", "主谋", "为了", "反向", "锁定", "参与者")
LAYER_WORDS = ("表层", "深层", "第一", "第二", "第三", "更深", "真正", "最终", "再反转")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _compact(text: str, max_len: int = 90) -> str:
    s = re.sub(r"\s+", " ", text or "").strip()
    return s[:max_len] + "..." if len(s) > max_len else s


def _contains_any(text: str, words: Iterable[str]) -> bool:
    return any(w in (text or "") for w in words)


def _phase_ranges(count: int) -> Dict[str, List[int]]:
    nums = list(range(1, count + 1))
    if count <= 2:
        return {"early": nums[:1], "middle": nums[1:2], "late": nums[-1:]}
    early_end = max(1, min(2, count // 3 or 1))
    late_start = max(early_end + 1, int(count * 0.66) + 1)
    return {
        "early": nums[:early_end],
        "middle": nums[early_end:late_start - 1] or nums[early_end:early_end + 1],
        "late": nums[late_start - 1:] or nums[-1:],
    }


def _core_reversals(setting_text: str) -> List[str]:
    if IMPORT_ERROR is None:
        try:
            values = reversal_integrity_check._extract_core_reversals(setting_text or "")
            if values:
                return values
        except Exception:
            pass
    m = CORE_REVERSAL_RE.search(setting_text or "")
    if not m:
        return []
    rest = setting_text[m.end():]
    m2 = re.search(r"\n##\s+\S", rest)
    block = rest[:m2.start()] if m2 else rest
    out: List[str] = []
    for bm in BULLET_RE.finditer(block):
        item = bm.group(1).strip()
        if item and item not in out:
            out.append(item)
    return out[:8]


def _keyword_tokens(reversal: str) -> List[str]:
    text = re.sub(r"^\s*(?:表层|深层|第一层|第二层|第三层|最终)?反转\s*[:：]", "", reversal or "")
    tokens: List[str] = []
    for token in re.findall(r"[一-鿿]{2,8}", text):
        if token in {"不是", "而是", "原来", "真正", "因为", "所以", "他们", "所有", "临时", "能够"}:
            continue
        if len(token) >= 2 and token not in tokens:
            tokens.append(token)
    return tokens[:8]


def _section_signal_rows(sections: List[Tuple[int, str]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for num, content in sections:
        rows.append({
            "section": num,
            "has_seed": _contains_any(content, SEED_WORDS),
            "has_upgrade": _contains_any(content, UPGRADE_WORDS),
            "has_reveal": _contains_any(content, REVEAL_WORDS),
            "has_carrier": _contains_any(content, CARRIER_WORDS),
            "has_cause": _contains_any(content, CAUSE_WORDS),
            "has_layer": _contains_any(content, LAYER_WORDS),
        })
    return rows


def _phase_has(rows: List[Dict[str, Any]], ranges: Dict[str, List[int]], phase: str, field: str) -> bool:
    allowed = set(ranges.get(phase) or [])
    return any(row.get(field) and row.get("section") in allowed for row in rows)


def check_reversal_chain(setting_text: str, outline_text: str, body_text: str, checkpoint_text: str = "") -> Dict[str, Any]:
    if IMPORT_ERROR is not None:
        return {
            "verdict": "ERR",
            "actions": [f"依赖导入失败：{IMPORT_ERROR}"],
            "action_count": 1,
            "findings": [],
        }

    findings: List[Dict[str, Any]] = []
    details: List[Dict[str, Any]] = []
    reversals = _core_reversals(setting_text or "")
    sections = split_sections(body_text or "")
    rows = _section_signal_rows(sections)
    ranges = _phase_ranges(len(sections))
    outline_blob = outline_text or ""
    all_blob = "\n".join([outline_text or "", body_text or "", checkpoint_text or ""])

    def add(kind: str, message: str, reversal: str = "") -> None:
        findings.append({
            "type": kind,
            "severity": "blocking",
            "reversal": _compact(reversal),
            "message": message,
        })

    if not reversals:
        add("missing-core-reversal", "设定.md 缺少可解析的 ## 核心反转 条目")
    if not sections:
        add("missing-body-sections", "正文.md 未检测到 ###N. 节标，无法检查反转链")

    early_seed = _phase_has(rows, ranges, "early", "has_seed") or _contains_any((body_text or "")[:900], SEED_WORDS)
    middle_upgrade = _phase_has(rows, ranges, "middle", "has_upgrade") or _phase_has(rows, ranges, "middle", "has_carrier")
    late_reveal = _phase_has(rows, ranges, "late", "has_reveal") or any(row.get("has_reveal") for row in rows[-2:])
    late_carrier = _phase_has(rows, ranges, "late", "has_carrier") or any(row.get("has_carrier") for row in rows[-2:])
    cause_bridge = _contains_any(all_blob, CAUSE_WORDS)
    layer_bridge = len(reversals) <= 1 or _contains_any("\n".join(reversals) + "\n" + outline_blob, LAYER_WORDS + CAUSE_WORDS)

    if not early_seed:
        add("missing-early-seed", "前段缺少反转种子/异常/证据物件，后段揭示会像空降")
    if len(sections) >= 4 and not middle_upgrade:
        add("missing-middle-upgrade", "中段缺少反转升级或新增证据，信息差没有层层加码")
    if not late_reveal:
        add("missing-late-reveal", "后段缺少公开揭示/拆穿/清算反转动作")
    if not late_carrier:
        add("missing-reversal-carrier", "核心反转后段缺少证据承载物（聊天记录/礼簿/截图/监控/协议等）")
    if reversals and not cause_bridge:
        add("missing-cause-bridge", "反转链缺少因果连接词或动机桥，容易变成并列爆点")
    if len(reversals) >= 2 and not layer_bridge:
        add("missing-layer-bridge", "多层反转缺少表层→深层的递进标识或因果关系")

    chain_items: List[Dict[str, Any]] = []
    for reversal in reversals:
        tokens = _keyword_tokens(reversal)
        hit_sections = []
        for num, content in sections:
            if any(token in content for token in tokens):
                hit_sections.append(num)
        outline_hit = any(token in outline_blob for token in tokens)
        chain_items.append({
            "reversal": reversal,
            "tokens": tokens,
            "outline_hit": outline_hit,
            "body_hit_sections": hit_sections,
        })
        if tokens and not hit_sections and not outline_hit:
            details.append({
                "type": "reversal-keywords-not-literal",
                "message": f"设定反转关键词未在大纲/正文直接命中，可人工确认是否改写表达：{_compact(reversal)}",
            })

    if len(reversals) >= 2:
        hit_order = [item["body_hit_sections"][0] for item in chain_items if item.get("body_hit_sections")]
        if len(hit_order) >= 2 and hit_order != sorted(hit_order):
            details.append({
                "type": "reversal-order-risk",
                "message": "多层反转正文命中顺序疑似前后倒置，建议人工检查递进顺序",
                "hit_order": hit_order,
            })

    actions = [f["message"] for f in findings]
    return {
        "verdict": "FAIL" if findings else "PASS",
        "actions": actions,
        "action_count": len(actions),
        "findings": findings,
        "details": details[:20],
        "metrics": {
            "reversal_count": len(reversals),
            "phase_ranges": ranges,
            "early_seed": early_seed,
            "middle_upgrade": middle_upgrade,
            "late_reveal": late_reveal,
            "late_carrier": late_carrier,
            "cause_bridge": cause_bridge,
            "layer_bridge": layer_bridge,
            "chain_items": chain_items,
            "section_signals": rows,
            "detail_count": len(details),
        },
    }


def check_delivery(delivery: Path) -> Dict[str, Any]:
    setting = _read(delivery / "设定.md") if (delivery / "设定.md").is_file() else ""
    outline = _read(delivery / "小节大纲.md") if (delivery / "小节大纲.md").is_file() else ""
    body = _read(delivery / "正文.md") if (delivery / "正文.md").is_file() else ""
    checkpoint = _read(delivery / "过程检查点.md") if (delivery / "过程检查点.md").is_file() else ""
    result = check_reversal_chain(setting, outline, body, checkpoint)
    result["delivery"] = str(delivery)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="多层反转因果链 hard 门禁")
    parser.add_argument("--delivery", required=True, help="交付目录")
    parser.add_argument("--skill-root", default=None, help="兼容参数；本脚本不读取 skill-root")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1")
    args = parser.parse_args()

    result = check_delivery(Path(args.delivery))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] reversal_chain_check delivery={result.get('delivery')}")
        for action in result.get("actions") or []:
            print(f"  • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
