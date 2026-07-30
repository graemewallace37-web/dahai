#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""prose_rhythm_check.py — 正文章法节奏底线检查。

吸收 oh-story 0.7.1 的“短句是工具，不是默认底色”规则，专查会直接影响
成稿质感的极端问题：连续碎句、电报式叙述、长段不换气、动作/对白/承接失衡。
阈值故意保守：只把明显像提纲或模型压缩事故的文本判 FAIL，避免误杀小程序短篇
正常的滑屏短句和强节奏钩子。

用法：
  python3 scripts/prose_rhythm_check.py 正文.md --json --strict
  python3 scripts/prose_rhythm_check.py 正文1.md 正文2.md --json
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
    from utils_cjk import count_chars, count_chars_with_punct, split_sections
except Exception:  # pragma: no cover
    def count_chars(text: str) -> int:
        return len(re.findall(r"[一-鿿㐀-䶿A-Za-z0-9]", text))

    def count_chars_with_punct(text: str) -> int:
        return sum(1 for c in text if not c.isspace())

    def split_sections(text: str) -> List[Tuple[int, str]]:
        return []

SENT_RE = re.compile(r"[^。！？!?\n]+[。！？!?]?")
QUOTE_RE = re.compile(r"[「」『』\"'“”]")
ACTION_RE = re.compile(
    r"拍|摔|翻|亮|递|按|签|拉黑|退群|报警|起诉|关门|换锁|转身|扔|塞|"
    r"推|抓|攥|抬|低头|走|站|坐|掏|拿|拨|点开|打开|盯|看|笑|冷笑|"
    r"跪|抢|砸|撕|贴|放|夹|推开|收回|缩回"
)
CONNECTOR_RE = re.compile(
    r"因为|所以|可|但|却|于是|随后|接着|下一秒|与此同时|等到|直到|如果|"
    r"只要|否则|反而|原来|偏偏|刚|还没|已经|终于|再|又|才|仍|仍然"
)
HOOK_RE = re.compile(r"[？?！!]|忽然|突然|却|竟|手机|电话|消息|门铃|脚步|名单|证据|录音|监控|弹出|下一页|还有")
SUMMARY_RE = re.compile(r"推进|展开|铺垫|反转|高潮|收束|揭示|矛盾升级|情绪递进|读者|本节|这一节|剧情")


def _visible_len(text: str) -> int:
    return len(re.findall(r"[一-鿿㐀-䶿A-Za-z0-9]", text or ""))


def _compact(text: str, max_len: int = 90) -> str:
    t = re.sub(r"\s+", " ", text or "").strip()
    return t[:max_len] + "..." if len(t) > max_len else t


def _sentences(text: str) -> List[str]:
    out: List[str] = []
    for raw in SENT_RE.findall(text or ""):
        s = raw.strip()
        if not s:
            continue
        if s.startswith("#"):
            continue
        if re.fullmatch(r"[-—_*\s]+", s):
            continue
        if _visible_len(s) == 0:
            continue
        out.append(s)
    return out


def _dialogue_count(text: str) -> int:
    return max(text.count("「"), text.count("“"), text.count('"') // 2)


def _max_run(lengths: Iterable[int], predicate) -> int:
    best = 0
    cur = 0
    for n in lengths:
        if predicate(n):
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    return best


def _section_metrics(num: int, content: str) -> Dict[str, Any]:
    sents = _sentences(content)
    lengths = [_visible_len(s) for s in sents]
    total = len(sents)
    very_short = sum(1 for n in lengths if 1 <= n <= 8)
    short = sum(1 for n in lengths if 1 <= n <= 14)
    long = sum(1 for n in lengths if n >= 55)
    very_long = sum(1 for n in lengths if n >= 75)
    max_short_run = _max_run(lengths, lambda n: 1 <= n <= 10)
    max_long_run = _max_run(lengths, lambda n: n >= 55)
    dialogue = _dialogue_count(content)
    action_hits = len(ACTION_RE.findall(content or ""))
    connector_hits = len(CONNECTOR_RE.findall(content or ""))
    hook_tail = bool(HOOK_RE.search(re.sub(r"\s+", "", content or "")[-120:]))
    chars = count_chars_with_punct(content or "")
    return {
        "section": num,
        "chars_with_punct": chars,
        "sentence_count": total,
        "avg_sentence_len": round(sum(lengths) / max(total, 1), 1),
        "short_ratio": round(short / max(total, 1), 3),
        "very_short_ratio": round(very_short / max(total, 1), 3),
        "long_ratio": round(long / max(total, 1), 3),
        "very_long_count": very_long,
        "max_short_run": max_short_run,
        "max_long_run": max_long_run,
        "dialogue_count": dialogue,
        "action_hits": action_hits,
        "connector_hits": connector_hits,
        "hook_tail": hook_tail,
        "sample": _compact(" ".join(sents[:3])),
    }


def _add_finding(findings: List[Dict[str, Any]], kind: str, severity: str, message: str, section: int | None = None, excerpt: str = "") -> None:
    findings.append({
        "type": kind,
        "severity": severity,
        "section": section,
        "message": message,
        "excerpt": _compact(excerpt),
    })


def analyze(text: str) -> Dict[str, Any]:
    sections = split_sections(text or "")
    if not sections:
        sections = [(0, text or "")]

    section_rows = [_section_metrics(num, content) for num, content in sections]
    findings: List[Dict[str, Any]] = []

    total_chars = count_chars(text or "")
    total_sentences = sum(int(row["sentence_count"]) for row in section_rows)
    total_short = sum(int(round(row["short_ratio"] * max(int(row["sentence_count"]), 1))) for row in section_rows)
    total_very_short = sum(int(round(row["very_short_ratio"] * max(int(row["sentence_count"]), 1))) for row in section_rows)
    total_dialogue = sum(int(row["dialogue_count"]) for row in section_rows)
    total_actions = sum(int(row["action_hits"]) for row in section_rows)
    total_connectors = sum(int(row["connector_hits"]) for row in section_rows)
    weak_tail_sections = [row["section"] for row in section_rows[:-1] if not row.get("hook_tail")]

    for row in section_rows:
        sec = int(row["section"])
        sent_count = int(row["sentence_count"])
        if sent_count >= 12 and row["max_short_run"] >= 9 and row["very_short_ratio"] >= 0.55:
            _add_finding(
                findings,
                "telegraph-short-run",
                "blocking",
                f"第 {sec} 节连续碎句过密：最长连续短句 {row['max_short_run']}，极短句占比 {row['very_short_ratio']}",
                sec,
                row.get("sample") or "",
            )
        elif sent_count >= 10 and row["max_short_run"] >= 7 and row["very_short_ratio"] >= 0.42:
            _add_finding(
                findings,
                "short-run-risk",
                "advisory",
                f"第 {sec} 节短句偏密：建议把部分短句合并为带动作/因果的长句",
                sec,
                row.get("sample") or "",
            )

        if row["max_long_run"] >= 3 or row["very_long_count"] >= 4:
            _add_finding(
                findings,
                "long-breath-run",
                "blocking",
                f"第 {sec} 节长句连续堆叠：长句连跑 {row['max_long_run']}，75字以上长句 {row['very_long_count']} 个",
                sec,
                row.get("sample") or "",
            )

        if sent_count >= 8 and row["action_hits"] <= 1 and row["dialogue_count"] == 0 and row["connector_hits"] <= 1:
            _add_finding(
                findings,
                "outline-like-section",
                "blocking",
                f"第 {sec} 节像剧情摘要：动作、对白、因果承接都不足",
                sec,
                row.get("sample") or "",
            )
        elif sent_count >= 8 and row["action_hits"] <= 2 and row["dialogue_count"] == 0:
            _add_finding(
                findings,
                "thin-section-risk",
                "advisory",
                f"第 {sec} 节动作/对白偏少，建议补物件动作或一句对峙台词",
                sec,
                row.get("sample") or "",
            )

    if total_sentences >= 40:
        global_short_ratio = total_short / max(total_sentences, 1)
        global_very_short_ratio = total_very_short / max(total_sentences, 1)
        if global_short_ratio >= 0.82 and global_very_short_ratio >= 0.50:
            _add_finding(
                findings,
                "global-telegraph-rhythm",
                "blocking",
                "全文短句成为默认底色：读感接近电报体，需恢复叙述长短句基线",
                None,
                "",
            )
    else:
        global_short_ratio = total_short / max(total_sentences, 1)
        global_very_short_ratio = total_very_short / max(total_sentences, 1)

    if total_sentences >= 20 and total_actions / max(len(section_rows), 1) < 2 and total_dialogue <= 1:
        _add_finding(
            findings,
            "global-low-scene-density",
            "blocking",
            "全文场景密度不足：动作 beat 和对峙台词过少，容易像大纲扩写",
            None,
            "",
        )

    summary_hits = len(SUMMARY_RE.findall(text or ""))
    if summary_hits >= 8 and total_actions < summary_hits:
        _add_finding(
            findings,
            "summary-word-leak",
            "blocking",
            "正文中出现过多大纲/总结词，像把小节功能直接写进正文",
            None,
            "",
        )

    if len(section_rows) >= 4 and len(weak_tail_sections) / max(len(section_rows) - 1, 1) > 0.7:
        _add_finding(
            findings,
            "weak-page-turn-tails",
            "advisory",
            "多数节尾缺少翻页信号；建议节尾停在新证据、消息、问句或动作断点",
            None,
            "",
        )

    blocking = [f for f in findings if f.get("severity") == "blocking"]
    advisory = [f for f in findings if f.get("severity") != "blocking"]
    if blocking:
        verdict = "FAIL"
    elif len(advisory) >= 3:
        verdict = "WARN"
    else:
        verdict = "PASS"

    actions = [f.get("message") for f in findings if f.get("message")]
    return {
        "verdict": verdict,
        "metrics": {
            "char_count": total_chars,
            "section_count": len(section_rows),
            "sentence_count": total_sentences,
            "short_sentence_ratio": round(global_short_ratio, 3),
            "very_short_sentence_ratio": round(global_very_short_ratio, 3),
            "dialogue_count": total_dialogue,
            "action_hits": total_actions,
            "connector_hits": total_connectors,
            "weak_tail_sections": weak_tail_sections,
            "summary_word_hits": summary_hits,
        },
        "section_metrics": section_rows,
        "findings": findings,
        "blocking_count": len(blocking),
        "advisory_count": len(advisory),
        "actions": actions,
    }


def scan(text: str) -> Dict[str, Any]:
    return analyze(text)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def main() -> None:
    parser = argparse.ArgumentParser(description="正文章法节奏底线检查：连续碎句/长句不换气/提纲腔")
    parser.add_argument("files", nargs="+", help="正文文件")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1")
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
                "blocking_count": 1,
                "advisory_count": 0,
                "actions": [f"读取或检查失败：{exc}"],
                "error": str(exc),
            }
        results.append(result)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(f"[{r.get('verdict')}] {r.get('file')}  blocking={r.get('blocking_count')} advisory={r.get('advisory_count')}")
            for action in r.get("actions") or []:
                print(f"  • {action}")
    if args.strict and any((r.get("verdict") or "").upper() != "PASS" for r in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
