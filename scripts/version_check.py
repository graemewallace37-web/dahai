#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""version_check.py — 版本 / manifest / 文档口径一致性检查。

以 _meta.json 的 version 为单一 skill 版本源。脚本既能在开发源运行，
也能在自用安装树内运行：开发源会额外检查 build_distribution.py 与
 distribution/package-manifest.json；安装树缺这些开发文件时自动跳过。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

PACKAGE_NAME = "super-fanqie-writer"
RUNTIME = "grok-build"
REQUIRED_RUNTIMES = (
    "grok-build",
    "opencode",
    "claude-code",
    "qoderwork",
    "workbuddy",
    "codex",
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


def _load_meta(root: Path) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    path = root / "_meta.json"
    if not path.is_file():
        return None, ["缺少 _meta.json，无法确定单一版本源"]
    try:
        data = json.loads(_read(path))
    except json.JSONDecodeError as exc:
        return None, [f"_meta.json 非法 JSON：{exc}"]
    return data, []


def _package_version(skill_version: str) -> str:
    return skill_version[1:] if skill_version.startswith("v") else skill_version


def _find_first_heading_version(text: str) -> str:
    m = re.search(r"(?m)^#\s+.*?(v\d+(?:\.\d+){1,2})", text)
    return m.group(1) if m else ""


def _first_changelog_version(text: str) -> str:
    m = re.search(r"(?m)^##\s+(v\d+(?:\.\d+){1,2})\b", text)
    return m.group(1) if m else ""


def _contains_version(text: str, version: str) -> bool:
    return version in text


def _check_meta(meta: Optional[Dict[str, Any]], meta_errors: List[str]) -> Dict[str, Any]:
    if meta is None:
        return _check("meta_version_source", False, "_meta.json", meta_errors)
    actions: List[str] = []
    if meta.get("slug") != PACKAGE_NAME:
        actions.append(f"_meta.json slug 必须为 {PACKAGE_NAME}")
    version = str(meta.get("version") or "")
    if not re.fullmatch(r"v\d+(?:\.\d+){1,2}", version):
        actions.append("_meta.json version 必须形如 v2.9 / v2.10")
    if meta.get("primary_runtime") != RUNTIME:
        actions.append(f"_meta.json primary_runtime 必须为 {RUNTIME}")
    runtimes = set(meta.get("runtimes") or [])
    for runtime in REQUIRED_RUNTIMES:
        if runtime not in runtimes:
            actions.append(f"_meta.json runtimes 缺少 {runtime}")
    return _check("meta_version_source", not actions, f"version={version or 'UNKNOWN'}", actions)


def _check_skill(root: Path, version: str) -> Dict[str, Any]:
    path = root / "SKILL.md"
    if not path.is_file():
        return _check("skill_version", False, "SKILL.md", ["缺少 SKILL.md"])
    text = _read(path)
    fm = _frontmatter(text)
    actions: List[str] = []
    if fm.get("name") != PACKAGE_NAME:
        actions.append(f"SKILL.md frontmatter name 必须为 {PACKAGE_NAME}")
    if fm.get("version") != version:
        actions.append(f"SKILL.md frontmatter version 应为 {version}，实际 {fm.get('version') or '缺失'}")
    heading_version = _find_first_heading_version(text)
    if heading_version and heading_version != version:
        actions.append(f"SKILL.md H1 版本应为 {version}，实际 {heading_version}")
    elif not heading_version:
        actions.append("SKILL.md H1 未标明版本")
    return _check("skill_version", not actions, "SKILL.md frontmatter/H1", actions)


def _check_doc_versions(root: Path, version: str) -> Dict[str, Any]:
    actions: List[str] = []
    docs = [
        (root / "README.md", "README.md", "heading"),
        (root / "TESTS.md", "TESTS.md", "heading_optional"),
        (root / "CHANGELOG.md", "CHANGELOG.md", "changelog"),
    ]
    for path, label, mode in docs:
        if not path.is_file():
            if label == "TESTS.md":
                continue
            actions.append(f"缺少 {label}")
            continue
        text = _read(path)
        if mode.startswith("heading"):
            heading_version = _find_first_heading_version(text)
            if heading_version and heading_version != version:
                actions.append(f"{label} H1 版本应为 {version}，实际 {heading_version}")
            elif not heading_version and not _contains_version(text, version):
                actions.append(f"{label} 未出现当前版本 {version}")
        elif mode == "changelog":
            latest = _first_changelog_version(text)
            if latest != version:
                actions.append(f"CHANGELOG.md 最新版本段应为 {version}，实际 {latest or '缺失'}")
    return _check("doc_versions", not actions, "README/TESTS/CHANGELOG", actions)


def _check_build_distribution(root: Path, version: str, package_version: str) -> Dict[str, Any]:
    path = root / "scripts" / "build_distribution.py"
    if not path.is_file():
        return _check("build_distribution_version", True, "安装树无 build_distribution.py，跳过")
    text = _read(path)
    actions: List[str] = []
    hardcoded_version = (
        re.search(r"VERSION\s*:\s*str\s*=\s*['\"]\d", text)
        or re.search(r"VERSION\s*=\s*['\"]\d", text)
    )
    dynamic_version = (
        "def _read_package_version" in text
        and "_meta.json" in text
        and "VERSION: str = _read_package_version()" in text
    )
    if hardcoded_version:
        actions.append("build_distribution.py 仍硬编码 VERSION；建议从 _meta.json 派生")
    if not dynamic_version and f"v{package_version}" not in text and version not in text:
        actions.append("build_distribution.py 未体现当前包版本或动态版本派生")
    return _check("build_distribution_version", not actions, "build_distribution.py", actions)


def _check_manifest(root: Path, version: str, package_version: str) -> Dict[str, Any]:
    manifest = root / "distribution" / "package-manifest.json"
    if not manifest.is_file():
        return _check("manifest_version", True, "安装树无 distribution/package-manifest.json，跳过")
    actions: List[str] = []
    try:
        data = json.loads(_read(manifest))
    except json.JSONDecodeError as exc:
        return _check("manifest_version", False, "distribution/package-manifest.json", [f"manifest 非法 JSON：{exc}"])
    if data.get("package_name") != PACKAGE_NAME:
        actions.append(f"manifest package_name 应为 {PACKAGE_NAME}")
    if data.get("runtime") != RUNTIME:
        actions.append(f"manifest runtime 应为 {RUNTIME}")
    if data.get("version") != package_version:
        actions.append(f"manifest version 应为 {package_version}，实际 {data.get('version')}")
    output = str(data.get("output_basename") or "")
    if version not in output:
        actions.append(f"manifest output_basename 应包含 {version}")
    files = data.get("files") or []
    if not files:
        actions.append("manifest.files 为空")
    for item in files:
        target = str(item.get("target") if isinstance(item, dict) else "")
        if target.startswith("tests/") or target == "TESTS.md":
            actions.append(f"manifest 不应包含测试文件：{target}")
    return _check("manifest_version", not actions, "distribution/package-manifest.json", actions)


def _iter_version_docs(root: Path) -> Iterable[Path]:
    candidates = [root / "permissions-example.json"]
    for dirname in ("distribution",):
        base = root / dirname
        if base.is_dir():
            candidates.extend(sorted(base.glob("README*.md")))
            candidates.extend(sorted(base.glob("permissions-example*.json")))
    for pattern in ("README*.md", "permissions-example*.json"):
        candidates.extend(sorted(root.glob(pattern)))
    seen = set()
    for path in candidates:
        if path.is_file() and path not in seen:
            seen.add(path)
            yield path


def _check_runtime_docs(root: Path, version: str) -> Dict[str, Any]:
    actions: List[str] = []
    checked = 0
    for path in _iter_version_docs(root):
        rel = path.relative_to(root).as_posix()
        text = _read(path)
        checked += 1
        if path.suffix == ".md":
            heading_version = _find_first_heading_version(text)
            if heading_version and heading_version != version:
                actions.append(f"{rel} H1 版本应为 {version}，实际 {heading_version}")
            elif not heading_version and version not in text:
                actions.append(f"{rel} 未出现当前版本 {version}")
        elif path.suffix == ".json":
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                data = {}
            declared = data.get("//version") if isinstance(data, dict) else None
            if declared and declared != version:
                actions.append(f"{rel} //version 应为 {version}，实际 {declared}")
            elif not declared and version not in text:
                actions.append(f"{rel} 未出现当前版本 {version}")
    return _check("runtime_doc_versions", not actions, f"检查 {checked} 个 runtime 文档/权限示例", actions)


def _check_stale_version_phrases(root: Path, version: str) -> Dict[str, Any]:
    actions: List[str] = []
    suffixes = {".md", ".txt", ".json"}
    allow_dirs = {"references", "distribution"}
    root_names = {"README.md", "SKILL.md", "TESTS.md", "_meta.json", "permissions-example.json"}
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in suffixes:
            continue
        rel = path.relative_to(root).as_posix()
        if any(part in {".git", "__pycache__", ".pytest_cache", "tests", "chaiku"} for part in path.parts):
            continue
        if path.name.startswith("体检报告") or rel == "CHANGELOG.md" or rel == "distribution/package-manifest.json":
            continue
        if path.parent.name not in allow_dirs and path.name not in root_names:
            continue
        text = _read(path)
        for m in re.finditer(r"当前\s*(?:skill\s*)?(?:版本(?:号)?\s*)?(v\d+(?:\.\d+){1,2})", text, re.I):
            found = m.group(1)
            if found != version:
                actions.append(f"{rel} 含过期当前版本表述：{m.group(0)}")
        for m in re.finditer(r"skill 的版本号（当前\s*(v\d+(?:\.\d+){1,2})）", text):
            found = m.group(1)
            if found != version:
                actions.append(f"{rel} 含过期 skill 当前版本：{found}")
    return _check("stale_version_phrases", not actions, "扫描普通文档中的“当前 vX”漂移", actions)


def check_version(root: Path) -> Dict[str, Any]:
    root = root.resolve()
    meta, meta_errors = _load_meta(root)
    current_version = str((meta or {}).get("version") or "")
    package_version = _package_version(current_version) if current_version else ""

    checks: List[Dict[str, Any]] = [_check_meta(meta, meta_errors)]
    if current_version:
        checks.extend([
            _check_skill(root, current_version),
            _check_doc_versions(root, current_version),
            _check_build_distribution(root, current_version, package_version),
            _check_manifest(root, current_version, package_version),
            _check_runtime_docs(root, current_version),
            _check_stale_version_phrases(root, current_version),
        ])

    failed = [c for c in checks if c["status"] != "PASS"]
    actions = [a for c in failed for a in (c.get("actions") or [])]
    return {
        "verdict": "PASS" if not failed else "FAIL",
        "ok": not failed,
        "root": str(root),
        "version": current_version,
        "package_version": package_version,
        "checks": checks,
        "actions": actions,
        "action_count": len(actions),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="检查 super-fanqie-writer 版本 / manifest / 文档口径一致性")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent), help="skill 根目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="失败时 exit 1")
    args = parser.parse_args()

    result = check_version(Path(args.root))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        flag = result["verdict"]
        print(f"[{flag}] version_check root={result['root']} version={result.get('version') or 'UNKNOWN'}")
        for check in result["checks"]:
            print(f"  - {check['name']}: {check['status']}  {check.get('detail') or ''}")
            for action in check.get("actions") or []:
                print(f"    • {action}")
    if args.strict and not result["ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
