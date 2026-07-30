#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""quality_contract.py — strict 质量链与 5 件套契约锁。

项目健康检查用；不参与成稿 final_gate hard。用于防止 strict key、
5 件套、质量报告文件和 WARN 不可交付规则在维护中漂移。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List

ROOT = Path(__file__).resolve().parent.parent

LEGACY_STRICT_HARD_KEYS = (
    "process_guard",
    "delivery_check",
    "deai_check",
    "flavor_check",
    "degeneration_check",
    "prose_rhythm_check",
    "format_check",
    "dialogue_check",
    "beat_density_check",
    "chaiku_contract_check",
    "plot_node_check",
    "reversal_chain_check",
    "review_check",
    "opening_check",
    "paywall_check",
    "evidence_ladder_check",
    "reversal_integrity_check",
    "emotion_curve_check",
    "platform_score",
)
STRICT_HARD_KEYS = LEGACY_STRICT_HARD_KEYS
SOCIAL_ONLY_HARD_KEYS = (
    "opening_check",
    "paywall_check",
    "evidence_ladder_check",
    "reversal_integrity_check",
    "emotion_curve_check",
)
REQUIRED_DELIVERY_FILES = ("设定.md", "小节大纲.md", "正文.md", "标签.txt", "过程检查点.md")
QUALITY_REPORT_FILES = ("质量终检报告.json", "质量终检报告.md")
WARN_STRICT_RULE = "strict_warn_not_deliverable"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _check(name: str, ok: bool, detail: str = "", actions: Iterable[str] = ()) -> Dict[str, Any]:
    return {
        "name": name,
        "status": "PASS" if ok else "FAIL",
        "detail": detail,
        "actions": list(actions),
    }


def _import_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法加载 {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_profile_config(root: Path = ROOT) -> Dict[str, Any]:
    try:
        return json.loads(_read(root / "references" / "audit_profiles.json"))
    except Exception:
        return {}


def check_final_gate_keys(root: Path = ROOT) -> Dict[str, Any]:
    actions: List[str] = []
    actual = ()
    try:
        final_gate = _import_module(root / "scripts" / "final_gate.py", "contract_final_gate")
        actual = tuple(getattr(final_gate, "ULTRA_QUALITY_KEYS", ()))
    except Exception as exc:
        actions.append(f"无法加载 final_gate.ULTRA_QUALITY_KEYS：{exc}")
    if actual != LEGACY_STRICT_HARD_KEYS:
        actions.append(f"final_gate.ULTRA_QUALITY_KEYS 应保留旧链路全集供兼容/世情画像复用：期望 {LEGACY_STRICT_HARD_KEYS}，实际 {actual}")
    return _check("final_gate_keys", not actions, f"known quality keys={len(actual)}", actions)


def check_audit_profiles(root: Path = ROOT) -> Dict[str, Any]:
    actions: List[str] = []
    config = _load_profile_config(root)
    profiles = config.get("profiles") or {}
    known = set(config.get("known_checks") or LEGACY_STRICT_HARD_KEYS)
    if not profiles:
        actions.append("references/audit_profiles.json 缺少 profiles")
        return _check("audit_profiles", False, "profile 配置", actions)
    for required in ("generic_short", "social_evidence_miniapp"):
        if required not in profiles:
            actions.append(f"audit_profiles 缺少必需画像：{required}")
    for pid, profile in profiles.items():
        for group in ("hard_keys", "soft_keys", "advisory_keys", "skip_keys"):
            for key in profile.get(group) or []:
                if key not in known:
                    actions.append(f"{pid}.{group} 含未知 check key：{key}")
    generic_hard = set((profiles.get("generic_short") or {}).get("hard_keys") or [])
    for key in ("paywall_check", "evidence_ladder_check", "reversal_integrity_check", "emotion_curve_check"):
        if key in generic_hard:
            actions.append(f"generic_short 不得把世情证据流专属检查设为 hard：{key}")
    social_hard = set((profiles.get("social_evidence_miniapp") or {}).get("hard_keys") or [])
    for key in LEGACY_STRICT_HARD_KEYS:
        if key not in social_hard:
            actions.append(f"social_evidence_miniapp 必须保留旧高标准 hard 链路：缺 {key}")
    return _check("audit_profiles", not actions, f"profiles={len(profiles)}", actions)


def check_delivery_files(root: Path = ROOT) -> Dict[str, Any]:
    actions: List[str] = []
    template = root / "assets" / "delivery_template"
    actual = tuple(sorted(p.name for p in template.iterdir() if p.is_file())) if template.is_dir() else ()
    expected_sorted = tuple(sorted(REQUIRED_DELIVERY_FILES))
    if actual != expected_sorted:
        actions.append(f"delivery_template 必须且只能包含 5 件套：{list(REQUIRED_DELIVERY_FILES)}；实际 {list(actual)}")
    try:
        delivery_check = _import_module(root / "scripts" / "delivery_check.py", "contract_delivery_check")
        required = tuple(getattr(delivery_check, "REQUIRED_FILES", ()))
        if required != REQUIRED_DELIVERY_FILES:
            actions.append(f"delivery_check.REQUIRED_FILES 漂移：{required}")
    except Exception as exc:
        actions.append(f"无法加载 delivery_check.REQUIRED_FILES：{exc}")
    return _check("delivery_files", not actions, "5 件套必需文件", actions)


def check_warn_and_reports(root: Path = ROOT) -> Dict[str, Any]:
    actions: List[str] = []
    final_gate_path = root / "scripts" / "final_gate.py"
    text = _read(final_gate_path) if final_gate_path.is_file() else ""
    if 'deliverable = overall == "PASS"' not in text and 'deliverable = (overall == "PASS")' not in text:
        actions.append("final_gate 未锁定 strict 仅 overall=PASS 才 deliverable")
    for phrase in ("WARN 不得交付", "交付件 WARN 视为不合格", "必须 PASS 才可交付"):
        if phrase not in text:
            actions.append(f"final_gate 缺少 WARN strict 不可交付提示：{phrase}")
    for report in QUALITY_REPORT_FILES:
        if report not in text:
            actions.append(f"final_gate 未写入既有质量报告：{report}")
    return _check("warn_and_reports", not actions, "WARN strict 不可交付 + 既有报告", actions)


def check_docs_list_keys(root: Path = ROOT) -> Dict[str, Any]:
    actions: List[str] = []
    docs = []
    for rel in ("README.md", "SKILL.md", "TESTS.md"):
        path = root / rel
        if path.is_file():
            docs.append((rel, _read(path)))
    for key in STRICT_HARD_KEYS:
        missing = [rel for rel, text in docs if key not in text]
        if missing:
            actions.append(f"strict key {key} 未在文档列出：{', '.join(missing)}")
    for rel, text in docs:
        if "5 件套" not in text and "五件套" not in text:
            actions.append(f"{rel} 未明确 5 件套契约")
    return _check("docs_list_keys", not actions, "README/SKILL/TESTS strict 链路", actions)


def check_contract(root: Path = ROOT) -> Dict[str, Any]:
    checks = [
        check_final_gate_keys(root),
        check_audit_profiles(root),
        check_delivery_files(root),
        check_warn_and_reports(root),
        check_docs_list_keys(root),
    ]
    failed = [c for c in checks if c["status"] != "PASS"]
    actions = [a for c in failed for a in c.get("actions", [])]
    return {
        "verdict": "PASS" if not failed else "FAIL",
        "ok": not failed,
        "root": str(root.resolve()),
        "strict_hard_keys": list(STRICT_HARD_KEYS),
        "legacy_strict_hard_keys": list(LEGACY_STRICT_HARD_KEYS),
        "audit_profiles": _load_profile_config(root).get("profiles", {}),
        "required_delivery_files": list(REQUIRED_DELIVERY_FILES),
        "quality_report_files": list(QUALITY_REPORT_FILES),
        "warn_strict_rule": WARN_STRICT_RULE,
        "checks": checks,
        "actions": actions,
        "action_count": len(actions),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="校验 strict 质量链与 5 件套契约是否漂移")
    parser.add_argument("--root", default=str(ROOT), help="skill 根目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1")
    args = parser.parse_args()
    result = check_contract(Path(args.root).expanduser())
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] quality_contract root={result['root']}")
        for check in result["checks"]:
            print(f"  - {check['name']}: {check['status']} {check.get('detail') or ''}")
            for action in check.get("actions") or []:
                print(f"    • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
