#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""style_anchor_check.py — 文风画像 / 语感锚点 advisory。

从 A 主对标 chaiku 读取原文/拆文，粗略提取句长、对白、动作、物件和节尾钩子画像，
再与正文做弱对比。结果只接入 platform_score.advisory，不改变 strict 可交付性。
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
    import benchmark_sources
    import process_guard
    from utils_cjk import count_chars, split_sections
except Exception as exc:  # pragma: no cover
    benchmark_sources = None  # type: ignore
    process_guard = None  # type: ignore
    IMPORT_ERROR = exc

    def count_chars(text: str) -> int:  # type: ignore
        return len(re.findall(r"[一-鿿㐀-䶿A-Za-z0-9]", text or ""))

    def split_sections(text: str) -> List[Tuple[int, str]]:  # type: ignore
        return []
else:
    IMPORT_ERROR = None

CHAIKU_PATH_RE = re.compile(r"(?:references/)?chaiku/([^/\s`\"'<>]+_副本)/?")
LOCAL_PATH_RE = re.compile(r"local://([^/\s`\"'<>]+_副本)/?")
SENT_RE = re.compile(r"[^。！？!?\n]+[。！？!?]?")
DIALOGUE_RE = re.compile(r"[「“\"]([^」”\"]{2,})[」”\"]")
ACTION_RE = re.compile(r"拍|摔|翻|亮|递|按|签|拉黑|退群|报警|起诉|关门|转身|扔|塞|推|抓|攥|抬|低头|走|站|坐|掏|拿|拨|点开|打开|盯|看|冷笑|跪|抢|砸|撕|放|缩回|递出|甩出")
PROP_RE = re.compile(r"手机|微信|聊天记录|短信|录音|语音|截图|照片|视频|监控|转账|流水|礼簿|账本|名单|协议|合同|文件|报告|证据|门|桌|话筒|大屏")
HOOK_RE = re.compile(r"[？?！!]|忽然|突然|却|竟|手机|电话|消息|门|名单|下一页|还有|证据|脚步声|震动|弹出")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _compact(text: str, max_len: int = 90) -> str:
    s = re.sub(r"\s+", " ", text or "").strip()
    return s[:max_len] + "..." if len(s) > max_len else s


def _a_names(setting_text: str) -> List[str]:
    names: List[str] = []
    for name in CHAIKU_PATH_RE.findall(setting_text or "") + LOCAL_PATH_RE.findall(setting_text or ""):
        if name not in names:
            names.append(name)
    return names


def _local_path_for_name(setting_text: str, name: str) -> str:
    block_match = re.search(rf"local://{re.escape(name)}/?[^\n]*", setting_text or "")
    if not block_match:
        return ""
    line = block_match.group(0)
    m = re.search(r"本地路径\s*[:：]\s*`?([^`\s]+)`?", line)
    return m.group(1).strip() if m else ""


def _load_anchor(skill_root: Path, names: List[str], setting_text: str = "") -> str:
    chunks: List[str] = []
    for name in names[:2]:
        if name.startswith("本地_"):
            raw_path = _local_path_for_name(setting_text, name)
            if raw_path and benchmark_sources is not None:
                corpus = benchmark_sources.load_local_corpus(Path(raw_path).expanduser())
                if corpus:
                    chunks.append(corpus)
            continue
        if process_guard is not None:
            try:
                corpus = process_guard.load_chaiku_corpus(skill_root, name)
            except Exception:
                corpus = ""
            if corpus:
                chunks.append(corpus)
                continue
        base = skill_root / "references" / "chaiku" / name
        for rel in ("原文", "拆文报告.md", "写作手法.md", "文风.md"):
            p = base / rel
            if p.is_dir():
                for f in sorted(p.rglob("*")):
                    if f.is_file() and f.suffix.lower() in {".txt", ".md"}:
                        chunks.append(_read(f))
            elif p.is_file():
                chunks.append(_read(p))
    return "\n".join(chunks)


def _sentences(text: str) -> List[str]:
    out: List[str] = []
    for raw in SENT_RE.findall(text or ""):
        s = raw.strip()
        if s and not s.startswith("#") and count_chars(s) > 0:
            out.append(s)
    return out


def _profile(text: str) -> Dict[str, Any]:
    sample = (text or "")[:120000]
    chars = max(count_chars(sample), 1)
    sentences = _sentences(sample)
    lengths = [count_chars(s) for s in sentences] or [0]
    sections = split_sections(sample)
    tail_checked = 0
    hook_tails = 0
    for _, content in sections[:-1]:
        tail = re.sub(r"\s+", "", content or "")[-100:]
        if tail:
            tail_checked += 1
            if HOOK_RE.search(tail):
                hook_tails += 1
    dialogue = len(DIALOGUE_RE.findall(sample))
    actions = len(ACTION_RE.findall(sample))
    props = len(PROP_RE.findall(sample))
    return {
        "char_count": chars,
        "sentence_count": len(sentences),
        "avg_sentence_len": round(sum(lengths) / max(len(lengths), 1), 1),
        "short_sentence_ratio": round(sum(1 for n in lengths if 1 <= n <= 16) / max(len(lengths), 1), 3),
        "dialogue_per_1k": round(dialogue * 1000 / chars, 2),
        "action_per_1k": round(actions * 1000 / chars, 2),
        "prop_per_1k": round(props * 1000 / chars, 2),
        "tail_hook_ratio": round(hook_tails / max(tail_checked, 1), 3),
        "tail_checked": tail_checked,
    }


def _too_low(body_value: float, anchor_value: float, floor: float = 0.55) -> bool:
    if anchor_value <= 0:
        return False
    return body_value < anchor_value * floor


def _too_high(body_value: float, anchor_value: float, ceil: float = 1.85) -> bool:
    if anchor_value <= 0:
        return False
    return body_value > anchor_value * ceil


def analyze(setting_text: str, body_text: str, skill_root: Path) -> Dict[str, Any]:
    actions: List[str] = []
    findings: List[Dict[str, Any]] = []
    names = _a_names(setting_text)

    def add(kind: str, message: str) -> None:
        findings.append({"type": kind, "severity": "advisory", "message": message})
        actions.append(message)

    if not names:
        add("missing-anchor", "设定.md 未检测到 A 主对标 chaiku 路径，无法建立文风画像锚点。")
        anchor_text = ""
    else:
        anchor_text = _load_anchor(skill_root, names, setting_text)
        if count_chars(anchor_text) < 500:
            add("weak-anchor-corpus", f"A 主对标语料过少或读取失败：{', '.join(names[:2])}，文风对比可信度不足。")

    body_profile = _profile(body_text or "")
    anchor_profile = _profile(anchor_text or "") if anchor_text else {}

    if body_profile["char_count"] < 500:
        add("short-body", "正文过短，无法稳定判断文风画像。")
    if anchor_profile:
        if _too_low(float(body_profile["dialogue_per_1k"]), float(anchor_profile["dialogue_per_1k"]), 0.5):
            add("dialogue-below-anchor", "正文对白密度明显低于 A 主对标：可补更生活化的对峙台词。")
        if _too_low(float(body_profile["action_per_1k"]), float(anchor_profile["action_per_1k"]), 0.5):
            add("action-below-anchor", "正文动作承载低于 A 主对标：用拍、递、按、签、转身等动作替代说明。")
        if _too_low(float(body_profile["prop_per_1k"]), float(anchor_profile["prop_per_1k"]), 0.5):
            add("prop-below-anchor", "正文物件密度低于 A 主对标：增加手机、证据、礼簿、截图等可见锚点。")
        if _too_high(float(body_profile["avg_sentence_len"]), float(anchor_profile["avg_sentence_len"]), 1.8) and body_profile["avg_sentence_len"] > 32:
            add("sentence-too-long-vs-anchor", "正文平均句长明显高于 A 主对标：拆长句，保留短句断钩。")
        if body_profile["tail_checked"] >= 3 and anchor_profile.get("tail_checked") and _too_low(float(body_profile["tail_hook_ratio"]), float(anchor_profile["tail_hook_ratio"]), 0.5):
            add("tail-hook-below-anchor", "正文节尾钩子比例低于 A 主对标：节末补新证据、消息、电话或反常动作。")

    verdict = "WARN" if findings else "PASS"
    return {
        "verdict": verdict,
        "ok": verdict == "PASS",
        "actions": actions,
        "action_count": len(actions),
        "findings": findings,
        "advisory_count": len(findings),
        "metrics": {
            "anchor_names": names,
            "body_profile": body_profile,
            "anchor_profile": anchor_profile,
        },
        "note": "advisory-only：提示文风画像 / 语感锚点，不进入 final_gate strict hard。",
    }


def check_delivery(delivery: Path, skill_root: Path) -> Dict[str, Any]:
    setting = _read(delivery / "设定.md") if (delivery / "设定.md").is_file() else ""
    body = _read(delivery / "正文.md") if (delivery / "正文.md").is_file() else ""
    result = analyze(setting, body, skill_root)
    result["delivery"] = str(delivery)
    result["skill_root"] = str(skill_root)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="文风画像 / 语感锚点 advisory 检查")
    parser.add_argument("--delivery", required=True, help="交付目录")
    parser.add_argument("--skill-root", default=str(HERE.parent), help="skill 根目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1（调试用，不进入 final_gate hard）")
    args = parser.parse_args()

    result = check_delivery(Path(args.delivery), Path(args.skill_root).expanduser().resolve())
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] style_anchor_check advisory={result.get('advisory_count')}")
        for action in result.get("actions") or []:
            print(f"  • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
