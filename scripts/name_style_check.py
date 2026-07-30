#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""name_style_check.py — 命名一致性与自用口径护栏。

项目健康检查用；防止 slug/name/manifest 漂移，以及用户可见文档回到
“客户包/分发包/对外发布”等对外交付语境。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_NAME = "super-fanqie-writer"
DISPLAY_NAME = "超级无敌番茄短篇小说写手"
FORBIDDEN_SELF_USE_PHRASES = (
    "客户包",
    "分发包",
    "对外发布",
    "分发准备",
    "阻断分发",
    "客户安装树",
    "客户包 README",
    "distribution 精简版",
)
SELF_USE_HINTS = ("本地安装验收", "自用多端同步", "完整性防漂移")
SKIP_PREFIXES = ("references/chaiku/", "tests/fixtures/")
USER_VISIBLE_SUFFIXES = {".md", ".txt", ".json"}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _frontmatter(text: str) -> Dict[str, str]:
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    if not m:
        return {}
    data: Dict[str, str] = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.startswith((" ", "\t")) or ":" not in line:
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


def check_slug_name(root: Path) -> Dict[str, Any]:
    actions: List[str] = []
    skill = root / "SKILL.md"
    meta_path = root / "_meta.json"
    manifest_path = root / "distribution" / "package-manifest.json"
    if skill.is_file():
        text = _read(skill)
        fm = _frontmatter(text)
        if fm.get("name") != PACKAGE_NAME:
            actions.append(f"SKILL.md frontmatter name 必须为 {PACKAGE_NAME}")
        if DISPLAY_NAME not in text:
            actions.append(f"SKILL.md 正文应保留中文展示名：{DISPLAY_NAME}")
    else:
        actions.append("缺少 SKILL.md")
    if meta_path.is_file():
        try:
            meta = json.loads(_read(meta_path))
        except json.JSONDecodeError as exc:
            meta = {}
            actions.append(f"_meta.json 非法 JSON：{exc}")
        if meta.get("slug") != PACKAGE_NAME:
            actions.append(f"_meta.json slug 必须为 {PACKAGE_NAME}")
        if meta.get("name") != DISPLAY_NAME:
            actions.append(f"_meta.json name 必须为 {DISPLAY_NAME}")
    else:
        actions.append("缺少 _meta.json")
    if manifest_path.is_file():
        try:
            manifest = json.loads(_read(manifest_path))
        except json.JSONDecodeError as exc:
            manifest = {}
            actions.append(f"package-manifest.json 非法 JSON：{exc}")
        if manifest.get("package_name") != PACKAGE_NAME:
            actions.append(f"manifest package_name 必须为 {PACKAGE_NAME}")
    else:
        actions.append("缺少 distribution/package-manifest.json")
    return _check("slug_name", not actions, "skill/meta/manifest 命名一致", actions)


def check_script_names(root: Path) -> Dict[str, Any]:
    actions: List[str] = []
    scripts = root / "scripts"
    for path in scripts.glob("*.py"):
        if not re.fullmatch(r"[a-z][a-z0-9_]*\.py", path.name):
            actions.append(f"脚本命名应为小写 snake_case：scripts/{path.name}")
    return _check("script_names", not actions, "scripts/*.py snake_case", actions)


def _iter_user_visible_files(root: Path):
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in USER_VISIBLE_SUFFIXES:
            continue
        rel = path.relative_to(root).as_posix()
        if any(part in {".git", "__pycache__", ".pytest_cache"} for part in path.parts):
            continue
        if any(rel.startswith(prefix) for prefix in SKIP_PREFIXES):
            continue
        yield path


def check_self_use_language(root: Path) -> Dict[str, Any]:
    actions: List[str] = []
    for path in _iter_user_visible_files(root):
        rel = path.relative_to(root).as_posix()
        text = _read(path)
        if rel == "scripts/name_style_check.py":
            continue
        for phrase in FORBIDDEN_SELF_USE_PHRASES:
            if phrase in text:
                actions.append(f"{rel} 含旧对外语境：{phrase}；改为本地安装验收/自用多端同步/完整性防漂移")
    docs_blob = "\n".join(
        _read(root / rel) for rel in ("README.md", "SKILL.md", "TESTS.md") if (root / rel).is_file()
    )
    for hint in SELF_USE_HINTS:
        if hint not in docs_blob:
            actions.append(f"README/SKILL/TESTS 应出现自用口径：{hint}")
    return _check("self_use_language", not actions, "自用口径与旧对外语境", actions[:80])


def check_names(root: Path = ROOT) -> Dict[str, Any]:
    checks = [check_slug_name(root), check_script_names(root), check_self_use_language(root)]
    failed = [c for c in checks if c["status"] != "PASS"]
    actions = [a for c in failed for a in c.get("actions", [])]
    return {
        "verdict": "PASS" if not failed else "FAIL",
        "ok": not failed,
        "root": str(root.resolve()),
        "checks": checks,
        "actions": actions,
        "action_count": len(actions),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="检查 super-fanqie-writer 命名一致与自用口径")
    parser.add_argument("--root", default=str(ROOT), help="skill 根目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1")
    args = parser.parse_args()
    result = check_names(Path(args.root).expanduser())
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] name_style_check root={result['root']}")
        for check in result["checks"]:
            print(f"  - {check['name']}: {check['status']} {check.get('detail') or ''}")
            for action in check.get("actions") or []:
                print(f"    • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
