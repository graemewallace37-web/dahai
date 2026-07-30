#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""chaiku_contract_check.py — 资料库引用与 chaiku 项目完整性契约。

strict hard 用途：确认 A 主对标不是假引用，必须来自 chaiku_retrieve 的 selected_names，
且本地 chaiku 项目结构完整、原文摘录能在 A 主对标语料里命中。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Set

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

try:
    import benchmark_sources
    import process_guard
except Exception as exc:  # pragma: no cover
    benchmark_sources = None  # type: ignore
    process_guard = None  # type: ignore
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None

CHAIKU_PATH_RE = re.compile(r"(?:references/)?chaiku/([^/\s`\"'<>]+_副本)/?")
LOCAL_PATH_RE = re.compile(r"local://([^/\s`\"'<>]+_副本)/?")
REF_HEADER_RE = re.compile(r"^##\s*资料库引用\s*$", re.M)
REF_A_RE = re.compile(r"^###\s*A\s*主对标\s*$", re.M)
QUOTE_EXTRACT_RE = re.compile(r"[「\"“]([^」\"”]{8,120})[」\"”]")
REQUIRED_META_COUNTS = {
    "beats": 3,
    "hooks": 2,
    "setup_clues": 1,
    "reusable_structures": 1,
}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _compact(text: str, max_len: int = 90) -> str:
    s = re.sub(r"\s+", " ", text or "").strip()
    return s[:max_len] + "..." if len(s) > max_len else s


def _add(findings: List[Dict[str, Any]], kind: str, message: str, name: str = "") -> None:
    findings.append({
        "type": kind,
        "severity": "blocking",
        "name": name,
        "message": message,
    })


def _block_after(text: str, start_re: re.Pattern[str], next_re: re.Pattern[str]) -> str:
    m = start_re.search(text or "")
    if not m:
        return ""
    rest = text[m.end():]
    m2 = next_re.search(rest)
    return rest[:m2.start()] if m2 else rest


def _a_benchmark_names(setting_text: str) -> List[str]:
    ref_block = _block_after(setting_text, REF_HEADER_RE, re.compile(r"\n##\s+\S"))
    if not ref_block:
        return []
    a_block = _block_after(ref_block, REF_A_RE, re.compile(r"\n###\s+\S"))
    names = CHAIKU_PATH_RE.findall(a_block or "") + LOCAL_PATH_RE.findall(a_block or "")
    out: List[str] = []
    for name in names:
        if name not in out:
            out.append(name)
    return out


def _selected_names(checkpoint_text: str) -> Set[str]:
    if process_guard is not None:
        try:
            return set(process_guard.extract_retrieve_names(checkpoint_text or ""))
        except Exception:
            pass
    names: Set[str] = set()
    for m in re.finditer(r"selected_names\s*[:：]\s*([^\n]+)", checkpoint_text or ""):
        for part in re.split(r"[,，、\s]+", m.group(1)):
            part = part.strip().strip("`'\"")
            if part.endswith("_副本"):
                names.add(part)
    for m in re.finditer(r"\"selected_names\"\s*:\s*\[([^\]]+)\]", checkpoint_text or ""):
        for q in re.findall(r"\"([^\"]+_副本)\"", m.group(1)):
            names.add(q)
    return names


def _selected_items(checkpoint_text: str) -> Dict[str, Dict[str, Any]]:
    if process_guard is not None:
        try:
            return dict(process_guard.extract_retrieve_items(checkpoint_text or ""))
        except Exception:
            pass
    return {}


def _load_corpus(skill_root: Path, name: str) -> str:
    if process_guard is not None:
        try:
            return process_guard.load_chaiku_corpus(skill_root, name)
        except Exception:
            pass
    base = skill_root / "references" / "chaiku" / name
    chunks: List[str] = []
    for rel in ("拆文报告.md", "写作手法.md", "文风.md", "情节节点.md"):
        p = base / rel
        if p.is_file():
            chunks.append(_read(p))
    yuan = base / "原文"
    if yuan.is_dir():
        for p in sorted(yuan.rglob("*")):
            if p.is_file() and p.suffix.lower() in {".txt", ".md"}:
                chunks.append(_read(p))
    return "\n".join(chunks)


def _norm(text: str) -> str:
    if process_guard is not None:
        try:
            return process_guard.normalize_for_search(text or "")
        except Exception:
            pass
    return re.sub(r"\s+", "", text or "")


def _is_local_name(name: str, selected_items: Dict[str, Dict[str, Any]]) -> bool:
    item = selected_items.get(name) or {}
    return bool(item.get("source_type") == "local" or name.startswith("本地_"))


def _check_local_project(name: str, item: Dict[str, Any], findings: List[Dict[str, Any]]) -> Dict[str, Any]:
    raw_path = item.get("abs_path") or item.get("path")
    info: Dict[str, Any] = {"name": name, "source_type": "local", "path": str(raw_path or ""), "exists": False, "text_chars": 0}
    if item.get("source_type") != "local":
        _add(findings, "missing-local-source-type", f"本地 A 主对标 {name} 缺少 source_type=local", name)
    if not raw_path:
        _add(findings, "missing-local-path", f"本地 A 主对标 {name} 缺少 abs_path", name)
        return info
    p = Path(str(raw_path)).expanduser()
    info["path"] = str(p)
    info["exists"] = p.exists()
    if not p.exists():
        _add(findings, "missing-local-source", f"本地 A 主对标路径不存在：{p}", name)
        return info
    corpus = benchmark_sources.load_local_corpus(p) if benchmark_sources is not None else ""
    info["text_chars"] = len(re.findall(r"[一-鿿A-Za-z0-9]", corpus or ""))
    if info["text_chars"] < 300:
        _add(findings, "weak-local-corpus", f"本地 A 主对标 {name} 可读文本过少（<300 字）", name)
    return info


def _check_project(skill_root: Path, name: str, findings: List[Dict[str, Any]]) -> Dict[str, Any]:
    base = skill_root / "references" / "chaiku" / name
    info: Dict[str, Any] = {"name": name, "path": str(base), "exists": base.is_dir(), "missing_files": []}
    if not base.is_dir():
        _add(findings, "missing-chaiku-project", f"A 主对标不存在：references/chaiku/{name}/", name)
        return info

    required = ["_meta.json", "拆文报告.md", "情节节点.md"]
    for rel in required:
        if not (base / rel).is_file():
            info["missing_files"].append(rel)
    if not ((base / "写作手法.md").is_file() or (base / "文风.md").is_file()):
        info["missing_files"].append("写作手法.md 或 文风.md")
    yuan = base / "原文"
    has_yuan = yuan.is_dir() and any(p.is_file() and p.suffix.lower() in {".txt", ".md"} for p in yuan.rglob("*"))
    if not has_yuan:
        info["missing_files"].append("原文/*.txt 或 原文/*.md")
    for rel in info["missing_files"]:
        _add(findings, "incomplete-chaiku-project", f"A 主对标 {name} 缺少 {rel}", name)

    meta_path = base / "_meta.json"
    counts: Dict[str, Any] = {}
    if meta_path.is_file():
        try:
            meta = json.loads(_read(meta_path))
            counts = meta.get("structure_counts") if isinstance(meta.get("structure_counts"), dict) else {}
        except json.JSONDecodeError as exc:
            _add(findings, "bad-chaiku-meta", f"A 主对标 {name} _meta.json 非法 JSON：{exc}", name)
        for field, minimum in REQUIRED_META_COUNTS.items():
            value = counts.get(field)
            try:
                iv = int(value)
            except Exception:
                iv = -1
            if iv < minimum:
                _add(findings, "weak-chaiku-structure-counts", f"A 主对标 {name} structure_counts.{field}={value}，低于保守下限 {minimum}", name)
    info["structure_counts"] = counts
    return info


def check_contract(setting_text: str, checkpoint_text: str, skill_root: Path) -> Dict[str, Any]:
    if IMPORT_ERROR is not None:
        return {
            "verdict": "ERR",
            "actions": [f"依赖导入失败：{IMPORT_ERROR}"],
            "action_count": 1,
            "findings": [],
        }

    findings: List[Dict[str, Any]] = []
    a_names = _a_benchmark_names(setting_text)
    selected = _selected_names(checkpoint_text)
    selected_items = _selected_items(checkpoint_text)
    if not selected:
        _add(findings, "missing-selected-names", "过程检查点.md 缺少可解析的 chaiku_retrieve selected_names")
    if not a_names:
        _add(findings, "missing-a-benchmark", "设定.md ## 资料库引用 缺少 A 主对标路径")

    for name in a_names:
        if selected and name not in selected:
            _add(findings, "a-not-in-selected", f"A 主对标 {name} 未出现在 chaiku_retrieve selected_names 中", name)

    projects = []
    for name in a_names[:3]:
        if _is_local_name(name, selected_items):
            projects.append(_check_local_project(name, selected_items.get(name) or {}, findings))
        else:
            projects.append(_check_project(skill_root, name, findings))
    excerpts = [m.group(1).strip() for m in QUOTE_EXTRACT_RE.finditer(checkpoint_text or "")]
    excerpt_hits: List[Dict[str, Any]] = []
    if not excerpts:
        _add(findings, "missing-excerpt", "过程检查点.md 缺少带引号的原文摘录（≥8 字）")
    elif a_names:
        hit_any = False
        for name in a_names[:3]:
            if _is_local_name(name, selected_items):
                item = selected_items.get(name) or {}
                raw_path = item.get("abs_path") or item.get("path")
                corpus = benchmark_sources.load_local_corpus(Path(str(raw_path)).expanduser()) if raw_path and benchmark_sources is not None else ""
                corpus_n = _norm(corpus)
            else:
                corpus_n = _norm(_load_corpus(skill_root, name))
            for excerpt in excerpts[:12]:
                ok = bool(excerpt and _norm(excerpt) in corpus_n)
                if ok:
                    hit_any = True
                    excerpt_hits.append({"name": name, "excerpt": _compact(excerpt), "hit": True})
                    break
        if not hit_any:
            _add(findings, "excerpt-not-found", "过程检查点.md 的原文摘录未能在 A 主对标原文/拆文中命中")

    actions = [f["message"] for f in findings]
    return {
        "verdict": "FAIL" if findings else "PASS",
        "actions": actions,
        "action_count": len(actions),
        "findings": findings,
        "metrics": {
            "a_benchmarks": a_names,
            "selected_names": sorted(selected),
            "selected_item_names": sorted(selected_items),
            "excerpt_count": len(excerpts),
            "excerpt_hits": excerpt_hits,
        },
        "projects": projects,
    }


def check_delivery(delivery: Path, skill_root: Path) -> Dict[str, Any]:
    setting = _read(delivery / "设定.md") if (delivery / "设定.md").is_file() else ""
    checkpoint = _read(delivery / "过程检查点.md") if (delivery / "过程检查点.md").is_file() else ""
    result = check_contract(setting, checkpoint, skill_root)
    result["delivery"] = str(delivery)
    result["skill_root"] = str(skill_root)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="资料库引用与 chaiku 项目完整性 hard 门禁")
    parser.add_argument("--delivery", required=True, help="交付目录")
    parser.add_argument("--skill-root", default=str(HERE.parent), help="skill 根目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1")
    args = parser.parse_args()

    result = check_delivery(Path(args.delivery), Path(args.skill_root).expanduser().resolve())
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] chaiku_contract_check delivery={result.get('delivery')}")
        for action in result.get("actions") or []:
            print(f"  • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
