#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""番茄味 + 真人网文感启发式检测。

维度（总分 120，映射 0–100 展示时按比例）：
  1. 开场冲突密度（前段）     0–20
  2. 证据媒介词               0–20
  3. 对白占比                 0–20
  4. 断钩/惊叹密度            0–15
  5. 余韵/切割收尾            0–15
  6. 短句节奏（真人滑屏感）   0–15
  7. 动作白描（少形容词堆）   0–15
  扣分：AI 套句命中

verdict（v2.6 加严，交付质量向）：
  score≥72 PASS；55–71 WARN；<55 FAIL

用法：
  python3 flavor_check.py 正文.md --json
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

from utils_cjk import count_chars, split_sections  # noqa: E402

CONFLICT_WORDS = (
    "离婚", "出轨", "背叛", "退婚", "悔婚", "捉奸", "小三", "证据", "录音",
    "手机", "微信", "当场", "反手", "清算", "打脸", "重生", "前世", "弹幕",
    "假千金", "合谋", "绿", "跪下", "丢人", "婚礼", "礼簿", "撕", "签字",
)
EVIDENCE_WORDS = (
    "手机", "微信", "聊天", "短信", "录音", "录像", "视频", "照片", "截图",
    "礼簿", "账本", "流水", "转账", "合同", "协议", "记录仪", "监控", "证据",
    "文件", "弹幕", "心声", "门禁", "刷卡",
)
ACTION_WORDS = (
    "拍", "摔", "推", "撕", "塞", "掏", "甩", "瞪", "掐", "拽", "踹",
    "点开", "划过", "合上", "推开", "转身", "停住", "抬眼", "低头",
    "按下", "截图", "转发", "拉黑", "删除", "签字", "盖章",
)
DIALOGUE_RE = re.compile(r"[「\"“][^」\"”]{2,}[」\"”]")
HOOK_RE = re.compile(r"[？\?！!…]|忽然|突然|却|竟|门|手机|消息")
ENDING_WORDS = (
    "冷静", "抽身", "转身", "离开", "不再", "余韵", "签字", "离婚", "退婚",
    "拉黑", "删除", "撕", "掉头", "和离", "体面", "关门", "挂断",
)
AI_PENALTY_PHRASES = (
    "心中一", "一丝", "一抹", "仿佛", "犹如", "宛若", "深吸一口气",
    "眼中闪过", "嘴角勾起", "不容置疑", "命运的", "空气仿佛",
    "时间仿佛", "说不出的", "复杂的情绪", "缓缓", "不禁",
)


def _short_sentence_ratio(text: str) -> float:
    sents = [s.strip() for s in re.split(r"[。！？!?]", text) if s.strip()]
    if not sents:
        return 0.0
    short = 0
    for s in sents:
        n = len(re.findall(r"[\u4e00-\u9fff]", s))
        if 2 <= n <= 18:
            short += 1
    return short / len(sents)


def analyze(text: str) -> Dict[str, Any]:
    actions: List[str] = []
    scores: Dict[str, int] = {}

    head = text[:800]
    conflict_hits = sum(head.count(w) for w in CONFLICT_WORDS)
    scores["opening"] = min(20, conflict_hits * 4)
    if scores["opening"] < 10:
        actions.append("开场冲突偏弱：前 800 字内应尽早丢冲突/证据/反手（真人网文不铺垫）")

    evidence_hits = sum(text.count(w) for w in EVIDENCE_WORDS)
    scores["evidence"] = min(20, evidence_hits * 2)
    if scores["evidence"] < 10:
        actions.append("证据媒介不足：补手机/微信/照片/录音/礼簿/流水等可验证物件")

    dialogues = DIALOGUE_RE.findall(text)
    total = max(count_chars(text), 1)
    dlen = sum(len(re.findall(r"[\u4e00-\u9fff]", d)) for d in dialogues)
    ratio = dlen / total * 100
    if ratio >= 18:
        scores["dialogue"] = 20
    elif ratio >= 12:
        scores["dialogue"] = 15
    elif ratio >= 8:
        scores["dialogue"] = 10
    else:
        scores["dialogue"] = 4
        actions.append(f"对白占比偏低（约 {ratio:.1f}%）：真人网文靠交锋推进，宜 ≥12%")

    hooks = len(HOOK_RE.findall(text))
    sections = split_sections(text)
    sec_n = max(len(sections), 1)
    hook_per = hooks / sec_n
    if hook_per >= 2.5:
        scores["hooks"] = 15
    elif hook_per >= 1.2:
        scores["hooks"] = 11
    elif hook_per >= 0.7:
        scores["hooks"] = 7
    else:
        scores["hooks"] = 3
        actions.append("断钩信号偏少：章末用物件/消息/突变收，勿平稳结束")

    tail = text[-1000:] if len(text) > 1000 else text
    end_hits = sum(tail.count(w) for w in ENDING_WORDS)
    scores["ending"] = min(15, end_hits * 3)
    if scores["ending"] < 6:
        actions.append("收尾余韵/切割弱：终章宜冷静抽身、签字、拉黑等动作收束")

    # 短句节奏
    ssr = _short_sentence_ratio(text)
    if ssr >= 0.45:
        scores["short_sent"] = 15
    elif ssr >= 0.30:
        scores["short_sent"] = 11
    elif ssr >= 0.18:
        scores["short_sent"] = 7
    else:
        scores["short_sent"] = 3
        actions.append(f"短句占比偏低（{ssr:.0%}）：多拆短句，像滑手机在读，忌长段作文")

    # 动作白描
    act_hits = sum(text.count(w) for w in ACTION_WORDS)
    act_per_k = act_hits / max(total / 1000.0, 0.001)
    if act_per_k >= 8:
        scores["action"] = 15
    elif act_per_k >= 4:
        scores["action"] = 11
    elif act_per_k >= 2:
        scores["action"] = 7
    else:
        scores["action"] = 3
        actions.append("动作白描偏少：用拍/撕/塞/点开/签字等动作带情绪，少堆形容词")

    raw = sum(scores.values())  # max 120
    # AI 套句扣分
    ai_hits = []
    for ph in AI_PENALTY_PHRASES:
        c = text.count(ph)
        if c:
            ai_hits.append((ph, c))
    ai_total = sum(c for _, c in ai_hits)
    penalty = min(30, ai_total * 2)
    if ai_total >= 3:
        actions.append(
            f"AI 套句偏多（{ai_total} 处）："
            + "、".join(f"{w}×{c}" for w, c in ai_hits[:6])
            + "；请改成具体动作/对话"
        )

    total_score = max(0, int(round(raw * 100 / 120 - penalty * 100 / 120)))
    # 映射后阈值
    if total_score >= 72 and ai_total < 5:
        verdict = "PASS"
    elif total_score >= 55:
        verdict = "WARN"
        if total_score < 72:
            actions.append(f"番茄/真人网文感综合分 {total_score}<72，交付前建议改到 PASS")
    else:
        verdict = "FAIL"
        actions.append(
            f"质量分 {total_score}<55：开场冲突/证据/对白/短句/动作不足，"
            f"禁止以大纲腔或 AI 套句交差；对标 chaiku 原文开篇"
        )

    return {
        "verdict": verdict,
        "score": total_score,
        "raw_score": raw,
        "penalty": penalty,
        "subscores": scores,
        "metrics": {
            "conflict_hits_head": conflict_hits,
            "evidence_hits": evidence_hits,
            "dialogue_count": len(dialogues),
            "dialogue_ratio_pct": round(ratio, 2),
            "hooks": hooks,
            "sections": len(sections),
            "ending_hits": end_hits,
            "short_sentence_ratio": round(ssr, 3),
            "action_per_kilo": round(act_per_k, 2),
            "ai_phrase_hits": ai_total,
        },
        "actions": actions,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="番茄味+真人网文感检测")
    ap.add_argument("files", nargs="+", help="正文文件")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    results = []
    for fp in args.files:
        p = Path(fp)
        if not p.is_file():
            results.append({"file": fp, "verdict": "FAIL", "error": "文件不存在", "actions": ["文件不存在"]})
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        r = analyze(text)
        r["file"] = str(p)
        results.append(r)

    if args.json:
        print(json.dumps(results if len(results) > 1 else results[0], ensure_ascii=False, indent=2))
        return

    for r in results:
        print(f"[{r.get('verdict')}] {r.get('file')}  score={r.get('score')}")
        for a in (r.get("actions") or [])[:10]:
            print(f"  • {a}")


if __name__ == "__main__":
    main()
