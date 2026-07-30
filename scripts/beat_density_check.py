#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""beat_density_check.py — 爽点/虐点/情绪 beat 密度 hard 门禁。

确定性检查每节是否至少有“动作、冲突、证据/信息升级、情绪、节尾钩子”中的
足够场面 beat，防止正文变成低密度流水账。最大爽点位置等只进入 details。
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

CONFLICT_RE = re.compile(r"跑了|逃婚|出轨|背叛|退婚|捉奸|小三|外室|逼|跪|抢|偷|转移|污蔑|冤枉|合谋|反咬|狡辩|甩锅|威胁")
ACTION_RE = re.compile(r"拍|摔|翻|亮|递|按|签|拉黑|退群|报警|起诉|关门|转身|扔|塞|推|抓|攥|抬|低头|走|站|坐|掏|拿|拨|点开|打开|盯|看|冷笑|跪|抢|砸|撕|放|缩回")
EVIDENCE_RE = re.compile(r"聊天记录|微信|短信|录音|语音|截图|照片|视频|监控|转账|流水|礼簿|账本|名单|协议|合同|回执|证据|文件|报告|凭证")
UPGRADE_RE = re.compile(r"第二|新|又|再|更|升级|完整|备份|下一页|还有|忽然|突然|却|竟|原来|真相|公开|揭穿|拆穿|反杀|清算")
EMOTION_RE = re.compile(r"羞辱|愤怒|冷怒|压迫|爽|解气|释放|余韵|震惊|痛快|绝望|释然|发白|哗然|沉默")
HOOK_RE = re.compile(r"[？?！!]|手机|门|消息|电话|忽然|突然|却|竟|名单|证据|转账|录音|监控|下一页|还有|脚步声|震动|弹出")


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
    sections = split_sections(text)
    findings: List[Dict[str, Any]] = []
    details: List[Dict[str, Any]] = []
    if not sections:
        _add(findings, "missing-sections", "正文.md 未检测到 ###N. 节标，无法检查 beat 密度")
        sections = [(0, text)] if text.strip() else []

    rows: List[Dict[str, Any]] = []
    for num, content in sections:
        tail = re.sub(r"\s+", "", content or "")[-120:]
        chars = count_chars_with_punct(content or "")
        flags = {
            "has_conflict": bool(CONFLICT_RE.search(content or "")),
            "has_action": bool(ACTION_RE.search(content or "")),
            "has_evidence": bool(EVIDENCE_RE.search(content or "")),
            "has_upgrade": bool(UPGRADE_RE.search(content or "")),
            "has_emotion": bool(EMOTION_RE.search(content or "")),
            "has_tail_hook": bool(HOOK_RE.search(tail)),
        }
        score = sum(1 for v in flags.values() if v)
        row = {
            "section": num,
            "chars_with_punct": chars,
            "beat_score": score,
            **flags,
            "tail": _compact(tail),
        }
        rows.append(row)
        if chars >= 500 and score <= 1:
            _add(findings, "thin-beat-section", f"第 {num} 节 beat 密度过低：动作/冲突/证据/升级/情绪/钩子命中 {score}/6", num, content[:140])
        elif chars >= 650 and score <= 2:
            details.append({
                "type": "weak-beat-section",
                "section": num,
                "message": f"第 {num} 节 beat 偏弱，建议补新证据或对峙动作",
                "beat_score": score,
            })

    if rows:
        early_nums = set(_phase_ranges(len(rows)).get("early") or [])
        early_blob = "\n".join(content for num, content in sections if num in early_nums)
        if not CONFLICT_RE.search(early_blob[:800]) and not EVIDENCE_RE.search(early_blob[:800]):
            _add(findings, "weak-opening-beat", "前 800 字缺少表层冲突或证据物件，开头 beat 起点不足")
        best = cur = 0
        for row in rows:
            if int(row.get("beat_score") or 0) <= 2:
                cur += 1
                best = max(best, cur)
            else:
                cur = 0
        if best >= 2:
            _add(findings, "consecutive-weak-beats", f"连续 {best} 节缺少新冲突/新信息/情绪变化，短篇中段会塌")

    high = max((int(r.get("beat_score") or 0) for r in rows), default=0)
    peak_sections = [r["section"] for r in rows if int(r.get("beat_score") or 0) == high]
    actions = [f["message"] for f in findings]
    return {
        "verdict": "FAIL" if findings else "PASS",
        "actions": actions,
        "action_count": len(actions),
        "findings": findings,
        "details": details[:20],
        "metrics": {
            "section_count": len(rows),
            "avg_beat_score": round(sum(int(r.get("beat_score") or 0) for r in rows) / max(len(rows), 1), 2),
            "peak_score": high,
            "peak_sections": peak_sections,
            "weak_sections": [r["section"] for r in rows if int(r.get("beat_score") or 0) <= 2],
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
    parser = argparse.ArgumentParser(description="爽点/虐点/情绪 beat 密度 hard 门禁")
    parser.add_argument("--delivery", required=True, help="交付目录")
    parser.add_argument("--skill-root", default=None, help="兼容参数；本脚本不读取 skill-root")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1")
    args = parser.parse_args()

    result = check_delivery(Path(args.delivery))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] beat_density_check delivery={result.get('delivery')}")
        for action in result.get("actions") or []:
            print(f"  • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
