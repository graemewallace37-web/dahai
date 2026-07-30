#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""install_skill.py — 将 super-fanqie-writer 安装到指定运行时 skills 目录

主目标：Grok Build（默认 --target grok）。
全量同构、不减配：Grok / OpenCode / Claude / QoderWork / WorkBuddy / Codex
拿到同一完整 skill 树（scripts/ + references/chaiku/ + assets/）。

不覆盖已存在目标（除非 --force）。stdlib-only。

用法：
  python3 scripts/install_skill.py                  # 默认 grok
  python3 scripts/install_skill.py --target grok
  python3 scripts/install_skill.py --target all
  python3 scripts/install_skill.py --target opencode --force
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List

PACKAGE_NAME = "super-fanqie-writer"
SRC = Path(__file__).resolve().parent.parent

# 主目标在前；target -> 用户级安装目录
TARGETS: Dict[str, Path] = {
    "grok": Path.home() / ".grok" / "skills" / PACKAGE_NAME,
    "opencode": Path.home() / ".config" / "opencode" / "skills" / PACKAGE_NAME,
    "claude": Path.home() / ".claude" / "skills" / PACKAGE_NAME,
    "qoderwork": Path.home() / ".qoderwork" / "skills" / PACKAGE_NAME,
    "workbuddy": Path.home() / ".workbuddy" / "skills" / PACKAGE_NAME,
    "codex": Path.home() / ".codex" / "skills" / PACKAGE_NAME,
    "agents": Path.home() / ".agents" / "skills" / PACKAGE_NAME,
}

# 别名 → 规范 target（文档/习惯写法）
ALIASES: Dict[str, str] = {
    "grok-build": "grok",
    "grokbuild": "grok",
    "claude-code": "claude",
    "claudecode": "claude",
    "open-code": "opencode",
}

# OpenCode 备选用户路径（仅当主路径父目录不可写时）
OPENCODE_FALLBACKS = [
    Path.home() / ".opencode" / "skills" / PACKAGE_NAME,
]

# QoderWork VM/容器
QODERWORK_FALLBACKS = [
    Path("/root") / ".qoderwork" / "skills" / PACKAGE_NAME,
]

# 六端全能力清单（all 必含；agents 为通用旁路）
PRIMARY_RUNTIMES = (
    "grok",
    "opencode",
    "claude",
    "qoderwork",
    "workbuddy",
    "codex",
)

TARGET_HELP = (
    "grok|opencode|claude|qoderwork|workbuddy|codex|agents|all"
    "（默认 grok；别名 grok-build / claude-code 可用）"
)


def normalize_target(name: str) -> str:
    key = (name or "").strip().lower()
    return ALIASES.get(key, key)


def os_access_writable(path: Path) -> bool:
    try:
        return path.exists() and path.is_dir() and bool(os.access(str(path), os.W_OK))
    except OSError:
        return False


def resolve_targets(name: str) -> List[Path]:
    name = normalize_target(name)
    if name == "all":
        # 六端用户级 + agents；QoderWork VM 路径仅当可写
        paths: List[Path] = []
        for key in list(PRIMARY_RUNTIMES) + ["agents"]:
            if key in TARGETS:
                paths.append(TARGETS[key])
        for p in QODERWORK_FALLBACKS:
            parent = p.parent
            if parent.exists() and os_access_writable(parent) and p not in paths:
                paths.append(p)
        return paths

    if name == "opencode":
        primary = TARGETS["opencode"]
        try:
            primary.parent.mkdir(parents=True, exist_ok=True)
            return [primary]
        except OSError:
            for fb in OPENCODE_FALLBACKS:
                try:
                    fb.parent.mkdir(parents=True, exist_ok=True)
                    return [fb]
                except OSError:
                    continue
            return [primary]

    if name == "qoderwork":
        primary = TARGETS["qoderwork"]
        try:
            primary.parent.mkdir(parents=True, exist_ok=True)
            return [primary]
        except OSError:
            for fb in QODERWORK_FALLBACKS:
                try:
                    fb.parent.mkdir(parents=True, exist_ok=True)
                    return [fb]
                except OSError:
                    continue
            return [primary]

    if name not in TARGETS:
        raise SystemExit(
            f"未知 target: {name}。可选: {', '.join(list(TARGETS) + ['all'])}；"
            f"别名: {', '.join(ALIASES)}"
        )
    return [TARGETS[name]]


def copy_skill(dst: Path, force: bool, include_tests: bool = False) -> str:
    if not SRC.joinpath("SKILL.md").is_file():
        return f"FAIL 源无效: {SRC}"
    if dst.exists():
        if not force:
            return f"SKIP 已存在（加 --force 覆盖）: {dst}"
        if dst.resolve() == SRC.resolve():
            return f"SKIP 目标即源: {dst}"
        shutil.rmtree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    ignored = [
        "__pycache__",
        "*.pyc",
        ".DS_Store",
        ".git",
        "_import_report.json",
        "_audit_report.json",
        "_fix_results.json",
        "_deep_anchors.json",
        "_chaiku_catalog.json",
    ]
    if not include_tests:
        ignored.extend(["tests", "TESTS.md"])
    ignore = shutil.ignore_patterns(*ignored)
    shutil.copytree(SRC, dst, ignore=ignore)
    # 全量：scripts/references/assets 与开发源同构；客户安装默认不带 tests。
    return f"OK  {dst}"


def _verify_installed(root: Path, target: str) -> Dict[str, Any]:
    if str(SRC / "scripts") not in sys.path:
        sys.path.insert(0, str(SRC / "scripts"))
    import install_verify  # type: ignore

    return install_verify.verify_install(root, allow_tests=False, target=target)


def main() -> None:
    ap = argparse.ArgumentParser(
        description="安装 super-fanqie-writer（默认 Grok Build；全端全量不减配）"
    )
    ap.add_argument(
        "--target",
        default="grok",
        help=TARGET_HELP,
    )
    ap.add_argument("--force", action="store_true", help="覆盖已存在目录")
    ap.add_argument("--include-tests", action="store_true", help="开发者模式：安装时保留 tests/ 与 TESTS.md")
    ap.add_argument("--no-verify", action="store_true", help="跳过安装后验收（仅调试使用）")
    ap.add_argument("--json", action="store_true", help="JSON 输出")
    args = ap.parse_args()

    target = normalize_target(args.target)
    results = []
    for dst in resolve_targets(target):
        msg = copy_skill(dst, args.force, include_tests=args.include_tests)
        item: Dict[str, Any] = {"path": str(dst), "message": msg, "target": target}
        if msg.startswith("OK") and not args.no_verify:
            verify = _verify_installed(dst, target)
            item["verify"] = verify
            if verify.get("ok"):
                print(f"VERIFY OK  {dst}")
            else:
                print(f"VERIFY FAIL {dst}")
                for action in verify.get("actions") or []:
                    print(f"  • {action}")
        results.append(item)
        print(msg)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))

    has_verify_fail = any(
        r.get("verify") and not r["verify"].get("ok")
        for r in results
    )
    if has_verify_fail:
        sys.exit(1)

    if not any(r["message"].startswith("OK") for r in results) and target != "all":
        if not any(
            r["message"].startswith("OK") or r["message"].startswith("SKIP")
            for r in results
        ):
            sys.exit(1)


if __name__ == "__main__":
    main()
