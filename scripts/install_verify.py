#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""install_verify.py — 安装后 skill 树只读验收。

用于本地安装验收、install_skill 安装后验收，也可在开发源上运行。
默认把 tests/ 视为自用安装树不应包含的内容；开发源自检可传 --allow-tests。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List

# 验收过程不写 .pyc，配合 scrub_runtime_artifacts 防 clean_package 误报
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True


def _child_env() -> Dict[str, str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env

PACKAGE_NAME = "super-fanqie-writer"
REQUIRED_RUNTIMES = (
    "grok-build",
    "opencode",
    "claude-code",
    "qoderwork",
    "workbuddy",
    "codex",
)
KEY_FILES = (
    "SKILL.md",
    "_meta.json",
    "scripts/final_gate.py",
    "scripts/chaiku_retrieve.py",
    "scripts/benchmark_discover.py",
    "scripts/profile_resolver.py",
    "references/audit_profiles.json",
    "scripts/process_guard.py",
    "scripts/delivery_check.py",
    "scripts/health_check.py",
    "scripts/prose_rhythm_check.py",
    "scripts/compression_check.py",
    "scripts/format_check.py",
    "scripts/dialogue_check.py",
    "scripts/beat_density_check.py",
    "scripts/chaiku_contract_check.py",
    "scripts/plot_node_check.py",
    "scripts/reversal_chain_check.py",
    "scripts/villain_karma_check.py",
    "scripts/style_anchor_check.py",
    "scripts/expectation_check.py",
    "scripts/platform_fit_check.py",
    "scripts/intro_blurb_check.py",
    "scripts/paywall_check.py",
    "scripts/evidence_ladder_check.py",
    "scripts/reversal_integrity_check.py",
    "scripts/emotion_curve_check.py",
    "scripts/platform_score.py",
    "scripts/repair_plan.py",
    "scripts/quality_contract.py",
    "scripts/name_style_check.py",
    "scripts/version_check.py",
    "scripts/run_all_checks.py",
    "assets/delivery_template/设定.md",
    "assets/delivery_template/小节大纲.md",
    "assets/delivery_template/正文.md",
    "assets/delivery_template/标签.txt",
    "assets/delivery_template/过程检查点.md",
)
SMOKE_SCRIPTS = (
    "scripts/final_gate.py",
    "scripts/chaiku_retrieve.py",
    "scripts/benchmark_discover.py",
    "scripts/profile_resolver.py",
    "scripts/process_guard.py",
    "scripts/delivery_check.py",
    "scripts/deai_check.py",
    "scripts/flavor_check.py",
    "scripts/degeneration_check.py",
    "scripts/prose_rhythm_check.py",
    "scripts/compression_check.py",
    "scripts/format_check.py",
    "scripts/dialogue_check.py",
    "scripts/beat_density_check.py",
    "scripts/chaiku_contract_check.py",
    "scripts/plot_node_check.py",
    "scripts/reversal_chain_check.py",
    "scripts/villain_karma_check.py",
    "scripts/style_anchor_check.py",
    "scripts/expectation_check.py",
    "scripts/platform_fit_check.py",
    "scripts/intro_blurb_check.py",
    "scripts/review_check.py",
    "scripts/opening_check.py",
    "scripts/paywall_check.py",
    "scripts/evidence_ladder_check.py",
    "scripts/reversal_integrity_check.py",
    "scripts/emotion_curve_check.py",
    "scripts/platform_score.py",
    "scripts/repair_plan.py",
    "scripts/quality_contract.py",
    "scripts/name_style_check.py",
    "scripts/version_check.py",
    "scripts/run_all_checks.py",
)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _frontmatter(text: str) -> Dict[str, str]:
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    if not m:
        return {}
    data: Dict[str, str] = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.startswith((" ", "\t")):
            continue
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        data[k.strip()] = v.strip().strip('"\'')
    return data


def _check(name: str, ok: bool, detail: str = "", actions: Iterable[str] = ()) -> Dict[str, Any]:
    return {
        "name": name,
        "status": "PASS" if ok else "FAIL",
        "detail": detail,
        "actions": list(actions),
    }


def check_structure(root: Path) -> Dict[str, Any]:
    actions: List[str] = []
    for rel in KEY_FILES:
        if not (root / rel).is_file():
            actions.append(f"缺少关键文件：{rel}")
    profile_path = root / "references" / "audit_profiles.json"
    if profile_path.is_file():
        try:
            profiles = json.loads(_read(profile_path))
        except json.JSONDecodeError as exc:
            actions.append(f"references/audit_profiles.json 非法 JSON：{exc}")
        else:
            if profiles.get("default_profile") != "generic_short":
                actions.append("audit_profiles.default_profile 必须为 generic_short")
            profile_ids = set((profiles.get("profiles") or {}).keys())
            for profile_id in ("generic_short", "social_evidence_miniapp"):
                if profile_id not in profile_ids:
                    actions.append(f"audit_profiles 缺少 {profile_id}")
    chaiku = root / "references" / "chaiku"
    if not chaiku.is_dir():
        actions.append("缺少 references/chaiku/ 资料库目录")
    else:
        entries = [p for p in chaiku.iterdir() if p.is_dir()]
        if len(entries) < 80:
            actions.append(f"references/chaiku/ 资料库数量过少：{len(entries)}（期望至少 80）")
    return _check("structure", not actions, "关键文件、模板、chaiku 资料库", actions)


def check_meta_and_skill(root: Path) -> Dict[str, Any]:
    actions: List[str] = []
    skill = root / "SKILL.md"
    meta_path = root / "_meta.json"
    meta: Dict[str, Any] = {}
    if skill.is_file():
        fm = _frontmatter(_read(skill))
        if fm.get("name") != PACKAGE_NAME:
            actions.append(f"SKILL.md frontmatter name 必须为 {PACKAGE_NAME}")
        if fm.get("user-invocable") != "true":
            actions.append("SKILL.md frontmatter user-invocable 必须为 true")
    if meta_path.is_file():
        try:
            meta = json.loads(_read(meta_path))
        except json.JSONDecodeError as exc:
            actions.append(f"_meta.json 非法 JSON：{exc}")
        if meta:
            if meta.get("slug") != PACKAGE_NAME:
                actions.append(f"_meta.json slug 必须为 {PACKAGE_NAME}")
            if meta.get("primary_runtime") != "grok-build":
                actions.append("_meta.json primary_runtime 必须为 grok-build")
            runtimes = set(meta.get("runtimes") or [])
            for runtime in REQUIRED_RUNTIMES:
                if runtime not in runtimes:
                    actions.append(f"_meta.json runtimes 缺少 {runtime}")
            if skill.is_file():
                fm = _frontmatter(_read(skill))
                if fm.get("version") and meta.get("version") and fm.get("version") != meta.get("version"):
                    actions.append(f"SKILL.md version 与 _meta.json 不一致：{fm.get('version')} != {meta.get('version')}")
    return _check("meta_and_skill", not actions, "slug/runtime/version", actions)


def check_cli_smoke(root: Path) -> Dict[str, Any]:
    actions: List[str] = []
    ok = 0
    for rel in SMOKE_SCRIPTS:
        path = root / rel
        if not path.is_file():
            actions.append(f"缺少 smoke 脚本：{rel}")
            continue
        result = subprocess.run(
            [sys.executable, "-B", rel, "--help"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=30,
            env=_child_env(),
        )
        if result.returncode != 0:
            actions.append(f"{rel} --help 失败：{result.stderr.strip() or result.stdout.strip()}")
        else:
            ok += 1
    return _check("cli_smoke", not actions, f"{ok}/{len(SMOKE_SCRIPTS)} 个脚本 --help", actions)


def check_retrieve(root: Path) -> Dict[str, Any]:
    script = root / "scripts" / "chaiku_retrieve.py"
    if not script.is_file():
        return _check("chaiku_retrieve", False, "确定性检索", ["缺少 scripts/chaiku_retrieve.py"])
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "scripts/chaiku_retrieve.py",
            "--source",
            "builtin",
            "--tags",
            "民俗,规则",
            "--top",
            "2",
            "--json",
        ],
        cwd=str(root),
        capture_output=True,
        text=True,
        timeout=60,
        env=_child_env(),
    )
    actions: List[str] = []
    if result.returncode != 0:
        actions.append(f"chaiku_retrieve smoke 失败：{result.stderr.strip() or result.stdout.strip()}")
    else:
        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            actions.append(f"chaiku_retrieve 输出非 JSON：{exc}")
        else:
            if not data.get("selected_names"):
                actions.append("chaiku_retrieve 未返回 selected_names")
    return _check("chaiku_retrieve", not actions, "--tags 民俗,规则 --top 2", actions)


def check_version(root: Path) -> Dict[str, Any]:
    script = root / "scripts" / "version_check.py"
    if not script.is_file():
        return _check("version_check", False, "版本一致性", ["缺少 scripts/version_check.py"])
    result = subprocess.run(
        [sys.executable, "-B", "scripts/version_check.py", "--root", str(root), "--json", "--strict"],
        cwd=str(root),
        capture_output=True,
        text=True,
        timeout=60,
        env=_child_env(),
    )
    actions: List[str] = []
    detail = "version_check --strict"
    if result.returncode != 0:
        try:
            data = json.loads(result.stdout)
            actions.extend(data.get("actions") or [])
            detail = f"version={data.get('version') or 'UNKNOWN'}"
        except json.JSONDecodeError:
            actions.append(f"version_check 失败：{result.stderr.strip() or result.stdout.strip()}")
    return _check("version_check", not actions, detail, actions)


def scrub_runtime_artifacts(root: Path) -> int:
    """移除验收过程中产生的运行时杂质（__pycache__ / *.pyc / .DS_Store）。

    CLI smoke / retrieve / version_check 会 import 脚本并写入 __pycache__；
    安装树应在 clean_package 前恢复干净，避免误报 FAIL。
    """
    removed = 0
    root = root.resolve()
    # 先删目录，再扫残留文件，避免 rglob 中途目录被删
    for path in sorted(root.rglob("__pycache__"), key=lambda p: len(p.parts), reverse=True):
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
            removed += 1
    for path in list(root.rglob("*.pyc")) + list(root.rglob(".DS_Store")):
        if path.is_file():
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
    return removed


def check_clean_package(root: Path, allow_tests: bool) -> Dict[str, Any]:
    actions: List[str] = []
    for path in root.rglob("*"):
        rel = path.relative_to(root).as_posix()
        if path.is_dir() and path.name == "__pycache__":
            actions.append(f"不应包含 __pycache__：{rel}")
        if path.is_file():
            if path.name == ".DS_Store" or path.suffix == ".pyc":
                actions.append(f"不应包含杂质文件：{rel}")
    if not allow_tests:
        if (root / "tests").exists():
            actions.append("自用安装树不应包含 tests/")
        if (root / "TESTS.md").exists():
            actions.append("自用安装树不应包含 TESTS.md")
    return _check("clean_package", not actions, "tests/ 与杂质文件", actions)


def verify_install(root: Path, allow_tests: bool = False, target: str = "all") -> Dict[str, Any]:
    root = root.resolve()
    checks = [
        check_structure(root),
        check_meta_and_skill(root),
        check_cli_smoke(root),
        check_retrieve(root),
        check_version(root),
    ]
    # smoke/retrieve/version 可能写入 __pycache__；clean 前先 scrub
    scrub_runtime_artifacts(root)
    checks.append(check_clean_package(root, allow_tests=allow_tests))
    failed = [c for c in checks if c["status"] != "PASS"]
    actions = [a for c in failed for a in (c.get("actions") or [])]
    return {
        "verdict": "PASS" if not failed else "FAIL",
        "ok": not failed,
        "root": str(root),
        "target": target,
        "checks": checks,
        "actions": actions,
        "action_count": len(actions),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="验收 super-fanqie-writer 安装后的 skill 树")
    parser.add_argument("--skill-root", default=str(Path(__file__).resolve().parent.parent), help="安装后的 skill 根目录")
    parser.add_argument("--target", default="all", help="目标运行时标签，仅用于报告：grok|opencode|claude|qoderwork|workbuddy|codex|all")
    parser.add_argument("--allow-tests", action="store_true", help="允许开发源包含 tests/ 与 TESTS.md")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="失败时 exit 1")
    args = parser.parse_args()

    result = verify_install(Path(args.skill_root), allow_tests=args.allow_tests, target=args.target)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] install_verify root={result['root']}")
        for check in result["checks"]:
            print(f"  - {check['name']}: {check['status']}  {check.get('detail') or ''}")
            for action in check.get("actions") or []:
                print(f"    • {action}")
    if args.strict and not result["ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
