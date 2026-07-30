#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""compression_check.py — 电报体 / 过度压缩 / 去 AI 后变薄检查。

该脚本是 advisory 层：用于提醒正文是否被“去 AI”去到只剩事件清单。
本轮不进入 final_gate strict hard；platform_score 只读取其 details/advisory，不改变
平台评分 verdict，避免误伤正常短篇快节奏文本。

用法：
  python3 scripts/compression_check.py 正文.md --json
  python3 scripts/compression_check.py 正文.md --json --strict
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
    from utils_cjk import count_chars, split_sections
except Exception:  # pragma: no cover
    def count_chars(text: str) -> int:
        return len(re.findall(r"[一-鿿㐀-䶿A-Za-z0-9]", text))

    def split_sections(text: str) -> List[Tuple[int, str]]:
        return []

SENT_RE = re.compile(r"[^。！？!?\n]+[。！？!?]?")
CONNECTOR_RE = re.compile(
    r"因为|所以|可|但|却|于是|随后|接着|下一秒|等到|直到|如果|只要|否则|"
    r"反而|原来|偏偏|刚|还没|已经|终于|再|又|才|仍|于是|这时|与此同时"
)
SENSORY_RE = re.compile(r"手|眼|脸|嗓|喉|肩|背|汗|冷|热|痛|疼|烟味|香水|酒气|消毒水|灯|风|门缝|脚步|地砖|玻璃|屏幕")
ACTION_RE = re.compile(r"拍|摔|翻|亮|递|按|签|拉黑|报警|起诉|关门|换锁|转身|扔|塞|推|抓|攥|抬|走|站|坐|掏|拿|拨|点开|打开|盯|看|跪|抢|砸|撕|放|夹|缩回")
MICRO_REPEAT_RE = re.compile(r"[了着过]?一下|了下|看了看|想了想|顿了顿|笑了笑")
SUMMARY_LINE_RE = re.compile(r"^(?:然后|接着|随后)?[^。！？!?]{0,16}(?:发现|知道|意识到|决定|开始|继续|推进|展开|揭露|反击|清算)[^。！？!?]{0,28}[。！？!?]?$")


def _visible_len(text: str) -> int:
    return len(re.findall(r"[一-鿿㐀-䶿A-Za-z0-9]", text or ""))


def _compact(text: str, max_len: int = 90) -> str:
    t = re.sub(r"\s+", " ", text or "").strip()
    return t[:max_len] + "..." if len(t) > max_len else t


def _sentences(text: str) -> List[str]:
    out: List[str] = []
    for raw in SENT_RE.findall(text or ""):
        s = raw.strip()
        if not s or s.startswith("#") or _visible_len(s) == 0:
            continue
        out.append(s)
    return out


def _max_short_run(lengths: Iterable[int]) -> int:
    best = 0
    cur = 0
    for n in lengths:
        if 1 <= n <= 10:
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    return best


def _section_row(num: int, content: str) -> Dict[str, Any]:
    sents = _sentences(content)
    lengths = [_visible_len(s) for s in sents]
    short = sum(1 for n in lengths if 1 <= n <= 12)
    connectors = len(CONNECTOR_RE.findall(content or ""))
    sensory = len(SENSORY_RE.findall(content or ""))
    actions = len(ACTION_RE.findall(content or ""))
    micro = len(MICRO_REPEAT_RE.findall(content or ""))
    summary_like = sum(1 for s in sents if SUMMARY_LINE_RE.search(s))
    return {
        "section": num,
        "sentence_count": len(sents),
        "avg_sentence_len": round(sum(lengths) / max(len(sents), 1), 1),
        "short_ratio": round(short / max(len(sents), 1), 3),
        "max_short_run": _max_short_run(lengths),
        "connector_hits": connectors,
        "sensory_hits": sensory,
        "action_hits": actions,
        "micro_action_hits": micro,
        "summary_like_sentences": summary_like,
        "sample": _compact(" ".join(sents[:4])),
    }


def _finding(kind: str, severity: str, section: int | None, message: str, excerpt: str = "") -> Dict[str, Any]:
    return {
        "type": kind,
        "severity": severity,
        "section": section,
        "message": message,
        "excerpt": _compact(excerpt),
    }


def analyze(text: str) -> Dict[str, Any]:
    sections = split_sections(text or "") or [(0, text or "")]
    rows = [_section_row(num, content) for num, content in sections]
    findings: List[Dict[str, Any]] = []

    for row in rows:
        sec = int(row["section"])
        sent_count = int(row["sentence_count"])
        if sent_count >= 8 and row["max_short_run"] >= 7 and row["connector_hits"] <= 2:
            findings.append(_finding(
                "telegraph-compression",
                "advisory",
                sec,
                f"第 {sec} 节短句连续且承接词少，读感接近电报体；建议合并部分句子并补因果/动作 beat",
                row.get("sample") or "",
            ))
        if sent_count >= 8 and row["sensory_hits"] <= 2 and row["action_hits"] <= 2:
            findings.append(_finding(
                "thin-scene",
                "advisory",
                sec,
                f"第 {sec} 节场景感偏薄：感知和动作承载不足，像事件摘要",
                row.get("sample") or "",
            ))
        if row["micro_action_hits"] >= 6:
            findings.append(_finding(
                "micro-action-repeat",
                "advisory",
                sec,
                f"第 {sec} 节微动作套句偏多（了一下/了下等 {row['micro_action_hits']} 次），建议换成有目的的动作",
                row.get("sample") or "",
            ))
        if sent_count >= 8 and row["summary_like_sentences"] / max(sent_count, 1) >= 0.45:
            findings.append(_finding(
                "event-list-prose",
                "advisory",
                sec,
                f"第 {sec} 节事件清单感偏强：发现/决定/推进类句子过密",
                row.get("sample") or "",
            ))

    total_sentences = sum(int(r["sentence_count"]) for r in rows)
    total_connectors = sum(int(r["connector_hits"]) for r in rows)
    total_sensory = sum(int(r["sensory_hits"]) for r in rows)
    total_actions = sum(int(r["action_hits"]) for r in rows)
    total_micro = sum(int(r["micro_action_hits"]) for r in rows)
    avg_short_ratio = round(sum(float(r["short_ratio"]) for r in rows) / max(len(rows), 1), 3)

    if total_sentences >= 30 and avg_short_ratio >= 0.78 and total_connectors / max(total_sentences, 1) < 0.12:
        findings.append(_finding(
            "global-over-compressed",
            "advisory",
            None,
            "全文短句占比高且承接词偏少：可能为了去 AI 过度压缩，建议恢复必要叙述层次",
        ))

    advisory_count = len(findings)
    if advisory_count >= 4:
        verdict = "WARN"
    else:
        verdict = "PASS"
    actions = [f["message"] for f in findings]
    return {
        "verdict": verdict,
        "metrics": {
            "char_count": count_chars(text or ""),
            "section_count": len(rows),
            "sentence_count": total_sentences,
            "avg_short_ratio": avg_short_ratio,
            "connector_hits": total_connectors,
            "sensory_hits": total_sensory,
            "action_hits": total_actions,
            "micro_action_hits": total_micro,
        },
        "section_metrics": rows,
        "findings": findings,
        "blocking_count": 0,
        "advisory_count": advisory_count,
        "actions": actions,
        "note": "advisory-only：不进入 final_gate strict hard；用于提示去 AI 后是否变薄。",
    }


def scan(text: str) -> Dict[str, Any]:
    return analyze(text)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def main() -> None:
    parser = argparse.ArgumentParser(description="电报体 / 过度压缩 / 去 AI 后变薄检查（advisory）")
    parser.add_argument("files", nargs="+", help="正文文件")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1（调试用，不接入 final_gate hard）")
    args = parser.parse_args()

    results: List[Dict[str, Any]] = []
    for fp in args.files:
        path = Path(fp)
        try:
            result = analyze(_read(path))
            result["file"] = str(path)
        except Exception as exc:
            result = {
                "file": str(path),
                "verdict": "ERR",
                "metrics": {},
                "findings": [],
                "blocking_count": 0,
                "advisory_count": 1,
                "actions": [f"读取或检查失败：{exc}"],
                "error": str(exc),
            }
        results.append(result)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(f"[{r.get('verdict')}] {r.get('file')} advisory={r.get('advisory_count')}")
            for action in r.get("actions") or []:
                print(f"  • {action}")
    if args.strict and any((r.get("verdict") or "").upper() != "PASS" for r in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
