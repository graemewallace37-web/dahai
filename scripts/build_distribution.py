#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_distribution.py — 自动生成 manifest 并构建自用多端完整性验收包（Grok 主）

白名单驱动，Python stdlib-only。扫描磁盘生成 distribution manifest，
构建 UTF-8 ZIP + SHA-256，双次构建一致性校验 + 解压回归。
包体为完整 skill 树：六端（Grok/OpenCode/Claude/QoderWork/WorkBuddy/Codex）同构不减配。

用法：
  python3 scripts/build_distribution.py [--out <输出目录>] [--force] [--json]
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

# ─── 常量 ──────────────────────────────────────────────────────────

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
PACKAGE_NAME: str = "super-fanqie-writer"


def _read_package_version() -> str:
    """从 _meta.json 读取包版本；skill 版本 vX.Y → 包版本 X.Y。"""
    meta_path = PROJECT_ROOT / "_meta.json"
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return "0.0"
    raw = str(meta.get("version") or "").strip()
    return raw[1:] if raw.startswith("v") else raw


VERSION: str = _read_package_version()
OUTPUT_BASENAME: str = f"超级无敌番茄短篇小说写手-v{VERSION}-GrokBuild全端版"
SCHEMA_VERSION: int = 1
RUNTIME: str = "grok-build"
# 多端全量包 manifest（Grok 主）；旧名 workbuddy-manifest.json 已废弃
MANIFEST_PATH: Path = PROJECT_ROOT / "distribution" / "package-manifest.json"
LEGACY_MANIFEST_PATH: Path = PROJECT_ROOT / "distribution" / "workbuddy-manifest.json"

# 固定时间戳（可复现构建，2020-01-01 00:00:00）
FIXED_DATE_TIME: Tuple[int, int, int, int, int, int] = (2020, 1, 1, 0, 0, 0)

# 白名单：根文件（source == target）
ROOT_FILES: List[str] = [
    "SKILL.md",
    "LICENSE",
    "CHANGELOG.md",
    "_meta.json",
]

# 白名单：映射文件（source → target）
# distribution/ 下的两个文件映射为自用安装验收包根目录的对应文件
MAPPED_FILES: List[Tuple[str, str]] = [
    # 自用安装验收包默认 README = Grok 主说明
    ("distribution/README.grok.md", "README.md"),
    ("distribution/permissions-example.grok.json", "permissions-example.json"),
    ("distribution/AGENTS.snippet.md", "AGENTS.snippet.md"),
    # 六端说明随包（全量同构、不减配）
    ("distribution/README.opencode.md", "README.opencode.md"),
    ("distribution/README.claude.md", "README.claude.md"),
    ("distribution/README.codex.md", "README.codex.md"),
    ("distribution/README.qoderwork.md", "README.qoderwork.md"),
    ("distribution/README.workbuddy.md", "README.workbuddy.md"),
    ("distribution/permissions-example.qoderwork.json", "permissions-example.qoderwork.json"),
    ("distribution/permissions-example.workbuddy.json", "permissions-example.workbuddy.json"),
]

# 白名单：递归扫描的目录（自用安装验收包不含 tests/，开发源自测保留）
INCLUDE_DIRS: List[str] = ["scripts", "references", "assets"]

# 排除：目录名 / 文件名（匹配路径中任意一级）
EXCLUDE_NAMES: set = {
    "__pycache__",
    ".DS_Store",
    ".git",
    ".gitignore",
    "node_modules",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "tests",
}

# 排除：文件后缀
EXCLUDE_SUFFIXES: set = {".pyc", ".pyo"}

# 排除：特定文件（构建器、内部审计报告不进自用安装验收包）
EXCLUDE_FILES: set = {
    "scripts/build_distribution.py",
    "references/_import_report.json",
    "references/_deep_anchors.json",
    "references/_chaiku_catalog.json",
    "references/_audit_report.json",
    "references/_fix_results.json",
    "TESTS.md",
}

# 自用安装验收包解压后的 CLI smoke；必须覆盖 strict 质量链路关键脚本。
SMOKE_SCRIPTS: List[str] = [
    "scripts/final_gate.py",
    "scripts/chaiku_retrieve.py",
    "scripts/benchmark_discover.py",
    "scripts/profile_resolver.py",
    "scripts/process_guard.py",
    "scripts/check_all.py",
    "scripts/health_check.py",
    "scripts/delivery_check.py",
    "scripts/deai_check.py",
    "scripts/degeneration_check.py",
    "scripts/flavor_check.py",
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
    "scripts/install_verify.py",
    "scripts/run_all_checks.py",
]


# ─── 白名单构建 ──────────────────────────────────────────────────


def _is_excluded(rel_path: Path) -> bool:
    """判断相对路径是否应排除出自用安装验收包。

    Args:
        rel_path: 相对于项目根目录的 Path 对象。

    Returns:
        True 表示应排除。
    """
    rel_str = str(rel_path).replace(os.sep, "/")
    if rel_str in EXCLUDE_FILES:
        return True
    for part in rel_path.parts:
        if part in EXCLUDE_NAMES:
            return True
    if rel_path.suffix in EXCLUDE_SUFFIXES:
        return True
    if rel_path.name.startswith("体检报告"):
        return True
    return False


def scan_directory(dir_path: Path) -> List[Tuple[str, str]]:
    """递归扫描目录，返回 (source, target) 对列表。

    Args:
        dir_path: 要扫描的目录（绝对路径）。

    Returns:
        (source, target) 对列表，source == target。
    """
    result: List[Tuple[str, str]] = []
    if not dir_path.exists():
        return result
    for item in sorted(dir_path.rglob("*")):
        if not item.is_file():
            continue
        rel = item.relative_to(PROJECT_ROOT)
        if _is_excluded(rel):
            continue
        rel_str = str(rel).replace(os.sep, "/")
        result.append((rel_str, rel_str))
    return result


def build_whitelist() -> List[Tuple[str, str]]:
    """构建完整白名单：根文件 + 映射文件 + 目录扫描。

    Returns:
        (source, target) 对列表，按 target 排序。

    Raises:
        FileNotFoundError: 白名单中的文件在磁盘上不存在。
        ValueError: target 出现重复。
    """
    entries: List[Tuple[str, str]] = []

    # 根文件
    for f in ROOT_FILES:
        if not (PROJECT_ROOT / f).exists():
            raise FileNotFoundError(f"白名单根文件不存在：{f}")
        entries.append((f, f))

    # 映射文件
    for source, target in MAPPED_FILES:
        if not (PROJECT_ROOT / source).exists():
            raise FileNotFoundError(f"映射源文件不存在：{source}")
        entries.append((source, target))

    # 目录扫描
    for dir_name in INCLUDE_DIRS:
        entries.extend(scan_directory(PROJECT_ROOT / dir_name))

    # 按 target 排序，确保确定性输出
    entries.sort(key=lambda x: x[1])

    # target 唯一性检查
    targets = [t for _, t in entries]
    if len(targets) != len(set(targets)):
        seen: set = set()
        dupes: set = set()
        for t in targets:
            if t in seen:
                dupes.add(t)
            seen.add(t)
        raise ValueError(f"白名单 target 重复：{dupes}")

    return entries


# ─── manifest 生成 ─────────────────────────────────────────────────


def generate_manifest() -> Dict[str, Any]:
    """从白名单生成 manifest dict。

    Returns:
        manifest 字典，schema 与 distribution/package-manifest.json 一致。
    """
    entries = build_whitelist()
    files = [{"source": s, "target": t} for s, t in entries]
    return {
        "schema_version": SCHEMA_VERSION,
        "package_name": PACKAGE_NAME,
        "runtime": RUNTIME,
        "version": VERSION,
        "output_basename": OUTPUT_BASENAME,
        "files": files,
    }


def write_manifest() -> Path:
    """生成 manifest 并写入 distribution/package-manifest.json。

    同时删除已废弃的 workbuddy-manifest.json，避免双文件漂移。

    Returns:
        manifest 文件路径。
    """
    manifest = generate_manifest()
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    if LEGACY_MANIFEST_PATH.is_file() and LEGACY_MANIFEST_PATH.resolve() != MANIFEST_PATH.resolve():
        try:
            LEGACY_MANIFEST_PATH.unlink()
        except OSError:
            pass
    return MANIFEST_PATH


# ─── ZIP 构建 ──────────────────────────────────────────────────────


def sha256_file(file_path: Path) -> str:
    """计算文件的 SHA-256 哈希值。

    Args:
        file_path: 文件路径。

    Returns:
        十六进制哈希字符串。
    """
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_zip(zip_path: Path, entries: List[Tuple[str, str]]) -> str:
    """构建 UTF-8 ZIP 文件。

    使用固定时间戳确保可复现构建。所有文件以 PACKAGE_NAME/ 为顶层目录。

    Args:
        zip_path: 输出 ZIP 路径。
        entries: (source, target) 对列表。

    Returns:
        ZIP 文件的 SHA-256 哈希值。
    """
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for source, target in entries:
            source_path = PROJECT_ROOT / source
            arcname = f"{PACKAGE_NAME}/{target}"
            zinfo = zipfile.ZipInfo(arcname, date_time=FIXED_DATE_TIME)
            zinfo.compress_type = zipfile.ZIP_DEFLATED
            with open(source_path, "rb") as f:
                data = f.read()
            zf.writestr(zinfo, data)
    return sha256_file(zip_path)


def verify_archive(zip_path: Path, entries: List[Tuple[str, str]]) -> None:
    """验证 ZIP 内容与白名单一致。

    Args:
        zip_path: ZIP 文件路径。
        entries: (source, target) 对列表。

    Raises:
        ValueError: ZIP 内容与白名单不一致。
    """
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()

    # 过滤目录条目（以 / 结尾）
    files_in_zip = sorted(n for n in names if not n.endswith("/"))
    expected = sorted(f"{PACKAGE_NAME}/{target}" for _, target in entries)

    if files_in_zip != expected:
        missing = set(expected) - set(files_in_zip)
        extra = set(files_in_zip) - set(expected)
        raise ValueError(
            f"ZIP 内容与白名单不一致；"
            f"缺失：{missing or '无'}；额外：{extra or '无'}"
        )

    # 检查所有文件都在 PACKAGE_NAME/ 下
    for name in files_in_zip:
        if not name.startswith(f"{PACKAGE_NAME}/"):
            raise ValueError(f"ZIP 顶层目录错误：{name}")


# ─── 解压回归 ─────────────────────────────────────────────────────


def extract_and_verify(
    zip_path: Path, entries: List[Tuple[str, str]]
) -> Dict[str, Any]:
    """解压 ZIP 并执行回归测试。

    回归步骤：
    1. 检查解压后顶层目录为 PACKAGE_NAME
    2. 检查文件树与白名单一致（自用安装验收包不含 tests/）
    3. 关键脚本 CLI smoke（final_gate / chaiku_retrieve / process_guard / check_all）
    4. 确定性检索 smoke（--tags 民俗,规则 --top 2）
    5. grep 确认无本机绝对路径残留

    Args:
        zip_path: ZIP 文件路径。
        entries: (source, target) 对列表。

    Returns:
        回归结果字典。

    Raises:
        ValueError: 任一回归步骤失败。
    """
    extract_dir = Path(tempfile.mkdtemp(prefix="novel-writer-verify-"))
    try:
        # 解压
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)

        package_dir = extract_dir / PACKAGE_NAME

        # 检查顶层目录
        top_level = sorted(p.name for p in extract_dir.iterdir())
        if top_level != [PACKAGE_NAME]:
            raise ValueError(f"解压后顶层目录错误：{top_level}")

        # 检查文件树
        actual_files: List[str] = []
        for item in sorted(package_dir.rglob("*")):
            if item.is_file():
                rel = item.relative_to(package_dir)
                actual_files.append(str(rel).replace(os.sep, "/"))
        expected_files = sorted(target for _, target in entries)

        if actual_files != expected_files:
            missing = set(expected_files) - set(actual_files)
            extra = set(actual_files) - set(expected_files)
            raise ValueError(
                f"解压后文件树与白名单不一致；"
                f"缺失：{missing or '无'}；额外：{extra or '无'}"
            )

        # 自用安装验收包不得含 tests/
        if any(f.startswith("tests/") for f in actual_files):
            raise ValueError("自用安装验收包不应包含 tests/")

        # CLI smoke（入口脚本）
        smoke_ok = 0
        for rel in SMOKE_SCRIPTS:
            cli_result = subprocess.run(
                [sys.executable, rel, "--help"],
                cwd=str(package_dir),
                capture_output=True,
                text=True,
                timeout=30,
            )
            if cli_result.returncode != 0:
                raise ValueError(
                    f"CLI smoke 失败 ({rel})：\n{cli_result.stderr}"
                )
            smoke_ok += 1

        # Profile smoke：必须实际加载 references/audit_profiles.json。
        profile_result = subprocess.run(
            [
                sys.executable,
                "scripts/profile_resolver.py",
                "--genre",
                "民俗",
                "--platform",
                "generic",
                "--json",
            ],
            cwd=str(package_dir),
            capture_output=True,
            text=True,
            timeout=30,
        )
        if profile_result.returncode != 0:
            raise ValueError(
                f"profile_resolver smoke 失败：\n{profile_result.stderr}\n{profile_result.stdout}"
            )
        try:
            profile_data = json.loads(profile_result.stdout)
        except json.JSONDecodeError as e:
            raise ValueError(f"profile_resolver 输出非 JSON：{e}") from e
        if profile_data.get("profile_id") != "suspense_folk":
            raise ValueError(f"profile_resolver 未加载题材画像：{profile_data}")
        if not (package_dir / "references" / "audit_profiles.json").is_file():
            raise ValueError("解压包缺少 references/audit_profiles.json")
        smoke_ok += 1

        # 检索 smoke：须返回 selected_names
        retrieve = subprocess.run(
            [
                sys.executable,
                "scripts/chaiku_retrieve.py",
                "--source",
                "builtin",
                "--tags",
                "民俗,规则",
                "--top",
                "2",
                "--json",
            ],
            cwd=str(package_dir),
            capture_output=True,
            text=True,
            timeout=60,
        )
        if retrieve.returncode != 0:
            raise ValueError(
                f"chaiku_retrieve smoke 失败：\n{retrieve.stderr}\n{retrieve.stdout}"
            )
        try:
            data = json.loads(retrieve.stdout)
        except json.JSONDecodeError as e:
            raise ValueError(f"chaiku_retrieve 输出非 JSON：{e}") from e
        if not data.get("selected_names"):
            raise ValueError("chaiku_retrieve 未返回 selected_names")
        smoke_ok += 1

        # 安装后验收与版本一致性验收
        for verify_cmd, label in (
            ([sys.executable, "scripts/version_check.py", "--root", str(package_dir), "--json", "--strict"], "version_check"),
            ([sys.executable, "scripts/install_verify.py", "--skill-root", str(package_dir), "--json", "--strict"], "install_verify"),
        ):
            verify_result = subprocess.run(
                verify_cmd,
                cwd=str(package_dir),
                capture_output=True,
                text=True,
                timeout=90,
            )
            if verify_result.returncode != 0:
                raise ValueError(
                    f"{label} 解压验收失败：\n{verify_result.stderr}\n{verify_result.stdout}"
                )
            smoke_ok += 1

        # 本机路径残留检查
        path_leaks: List[str] = []
        leak_needles = [
            str(Path.home()),
            str(PROJECT_ROOT),
            str(PROJECT_ROOT.parent),
            str(extract_dir),
        ]
        for item in package_dir.rglob("*"):
            if not item.is_file():
                continue
            try:
                content = item.read_text(encoding="utf-8")
                if any(needle and needle in content for needle in leak_needles):
                    path_leaks.append(
                        str(item.relative_to(package_dir))
                    )
            except (UnicodeDecodeError, OSError):
                continue

        if path_leaks:
            raise ValueError(
                f"解压包存在本机路径残留：{path_leaks}"
            )

        return {
            "tests_passed": smoke_ok,
            "cli_ok": True,
            "path_leaks": False,
            "package_has_tests": False,
        }
    finally:
        shutil.rmtree(extract_dir, ignore_errors=True)


# ─── 构建主流程 ───────────────────────────────────────────────────


def build(out_dir: Path, force: bool = False) -> Dict[str, Any]:
    """构建自用多端完整性验收包（Grok 主）。

    流程：
    1. 生成并写入 manifest（更新 distribution/package-manifest.json）
    2. 构建白名单
    3. 双次构建 ZIP，校验哈希一致
    4. 验证 ZIP 内容
    5. 解压回归（unittest + CLI + 路径残留）
    6. 写出 ZIP + SHA-256 到输出目录

    Args:
        out_dir: 输出目录。
        force: 是否强制覆盖已有输出文件。

    Returns:
        构建结果字典。

    Raises:
        FileExistsError: 输出文件已存在且 force=False。
        ValueError: 构建或回归检查失败。
        FileNotFoundError: 白名单文件缺失。
    """
    # 1. 生成并写入 manifest
    write_manifest()

    # 2. 构建白名单
    entries = build_whitelist()

    # 3. 准备输出路径
    zip_name = f"{OUTPUT_BASENAME}.zip"
    sha_name = f"{zip_name}.sha256"
    zip_path = out_dir / zip_name
    sha_path = out_dir / sha_name

    out_dir.mkdir(parents=True, exist_ok=True)

    # 拒绝覆盖
    for target in [zip_path, sha_path]:
        if target.exists():
            if not force:
                raise FileExistsError(
                    f"输出已存在，拒绝覆盖（使用 --force 强制）：{target}"
                )
            target.unlink()

    # 4. 双次构建一致性
    tmp_dir = Path(tempfile.mkdtemp(prefix="novel-writer-build-"))
    try:
        first_zip = tmp_dir / "first.zip"
        second_zip = tmp_dir / "second.zip"

        first_hash = build_zip(first_zip, entries)
        second_hash = build_zip(second_zip, entries)

        if first_hash != second_hash:
            raise ValueError("双次构建 SHA-256 不一致")

        # 5. 验证 ZIP 内容
        verify_archive(first_zip, entries)

        # 6. 解压回归
        checks = extract_and_verify(first_zip, entries)

        # 7. 发布
        shutil.copy2(first_zip, zip_path)
        sha_content = f"{first_hash}  {zip_name}\n"
        sha_path.write_text(sha_content, encoding="utf-8")

        return {
            "ok": True,
            "version": VERSION,
            "zip": str(zip_path),
            "sha256_file": str(sha_path),
            "sha256": first_hash,
            "package_files": len(entries),
            "reproducible_build": True,
            "checks": checks,
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ─── CLI ──────────────────────────────────────────────────────────


def main() -> None:
    """CLI 入口。"""
    parser = argparse.ArgumentParser(
        description="自动生成 manifest 并构建 Grok Build 自用多端完整性验收包",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "白名单驱动，自动扫描磁盘生成 manifest，构建 UTF-8 ZIP + SHA-256，"
            "双次构建一致性校验 + 解压回归。\n"
            "默认输出到项目根目录，已有输出文件时拒绝覆盖（需 --force）。"
        ),
    )
    parser.add_argument(
        "--out",
        type=str,
        default=str(PROJECT_ROOT),
        help="输出目录（默认：项目根目录）",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="强制覆盖已有输出文件",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="以 JSON 格式输出构建结果",
    )
    args = parser.parse_args()

    out_dir = Path(args.out).resolve()

    try:
        result = build(out_dir, force=args.force)
        if args.json_output:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            print(f"构建成功：{result['zip']}")
            print(f"  版本：{result['version']}")
            print(f"  文件数：{result['package_files']}")
            print(f"  SHA-256：{result['sha256']}")
            print(f"  可复现：{result['reproducible_build']}")
            checks = result["checks"]
            print(f"  回归测试：{checks['tests_passed']} 项 PASS")
            print(f"  CLI smoke：{'OK' if checks['cli_ok'] else 'FAIL'}")
            print(f"  路径残留：{'无' if not checks['path_leaks'] else '有'}")
    except Exception as e:
        print(f"构建失败：{e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

