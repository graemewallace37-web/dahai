#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""health_check.py — 重点项目一致性体检。

检查 skill 入口、版本/slug、交付 5 件套、文档漂移、manifest、分发清洁度。
默认输出人类可读报告；--json 输出结构化结果；--strict 下只要有 FAIL 就 exit 1。
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
REQUIRED_DELIVERY_FILES = ["设定.md", "小节大纲.md", "正文.md", "标签.txt", "过程检查点.md"]
FORBIDDEN_DOC_PHRASES = ("4" + " 件套", "4" + "件套")
STRICT_GATE_KEYS = [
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
]
BASE_REQUIRED_SCRIPTS = [
    "final_gate.py",
    "chaiku_retrieve.py",
    "benchmark_discover.py",
    "profile_resolver.py",
    "process_guard.py",
    "delivery_check.py",
    "deai_check.py",
    "degeneration_check.py",
    "flavor_check.py",
    "prose_rhythm_check.py",
    "compression_check.py",
    "format_check.py",
    "dialogue_check.py",
    "beat_density_check.py",
    "chaiku_contract_check.py",
    "plot_node_check.py",
    "reversal_chain_check.py",
    "villain_karma_check.py",
    "style_anchor_check.py",
    "expectation_check.py",
    "platform_fit_check.py",
    "intro_blurb_check.py",
    "review_check.py",
    "opening_check.py",
    "paywall_check.py",
    "evidence_ladder_check.py",
    "reversal_integrity_check.py",
    "emotion_curve_check.py",
    "platform_score.py",
    "repair_plan.py",
    "quality_contract.py",
    "name_style_check.py",
    "health_check.py",
    "version_check.py",
    "install_verify.py",
    "run_all_checks.py",
]
FORBIDDEN_EXTERNAL_IMPORTS = {
    "requests",
    "numpy",
    "pandas",
    "sklearn",
    "yaml",
    "bs4",
    "lxml",
    "httpx",
}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _status(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def _check(name: str, ok: bool, detail: str = "", actions: Iterable[str] = ()) -> Dict[str, Any]:
    return {
        "name": name,
        "status": _status(ok),
        "detail": detail,
        "actions": list(actions),
    }


def _frontmatter(text: str) -> Dict[str, str]:
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    if not m:
        return {}
    data: Dict[str, str] = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.startswith(" ") or line.startswith("\t"):
            continue
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        data[k.strip()] = v.strip().strip('"\'')
    return data


def _current_version() -> Tuple[str, str]:
    path = ROOT / "_meta.json"
    try:
        meta = json.loads(_read(path))
    except Exception:
        return "", ""
    skill_version = str(meta.get("version") or "")
    package_version = skill_version[1:] if skill_version.startswith("v") else skill_version
    return skill_version, package_version


def check_skill_frontmatter() -> Dict[str, Any]:
    path = ROOT / "SKILL.md"
    if not path.is_file():
        return _check("skill_frontmatter", False, "缺少 SKILL.md")
    version, _ = _current_version()
    fm = _frontmatter(_read(path))
    actions: List[str] = []
    if fm.get("name") != "super-fanqie-writer":
        actions.append("SKILL.md frontmatter name 必须为 super-fanqie-writer")
    if fm.get("user-invocable") != "true":
        actions.append("SKILL.md frontmatter user-invocable 必须为 true")
    if version and fm.get("version") != version:
        actions.append(f"SKILL.md frontmatter version 必须为 {version}")
    return _check("skill_frontmatter", not actions, "入口 frontmatter", actions)


def check_meta() -> Dict[str, Any]:
    path = ROOT / "_meta.json"
    if not path.is_file():
        return _check("meta", False, "缺少 _meta.json")
    try:
        meta = json.loads(_read(path))
    except json.JSONDecodeError as exc:
        return _check("meta", False, f"_meta.json 非法 JSON：{exc}")
    actions: List[str] = []
    if meta.get("slug") != "super-fanqie-writer":
        actions.append("_meta.json slug 必须为 super-fanqie-writer")
    version = str(meta.get("version") or "")
    if not re.fullmatch(r"v\d+(?:\.\d+){1,2}", version):
        actions.append("_meta.json version 必须形如 v2.9 / v2.10")
    if meta.get("primary_runtime") != "grok-build":
        actions.append("_meta.json primary_runtime 必须为 grok-build")
    runtimes = set(meta.get("runtimes") or [])
    for runtime in ("grok-build", "opencode", "claude-code", "qoderwork", "workbuddy", "codex"):
        if runtime not in runtimes:
            actions.append(f"_meta.json runtimes 缺少 {runtime}")
    return _check("meta", not actions, "元信息与多端运行时", actions)


def _import_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法加载 {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def check_delivery_template() -> Dict[str, Any]:
    template_dir = ROOT / "assets" / "delivery_template"
    if not template_dir.is_dir():
        return _check("delivery_template", False, "缺少 assets/delivery_template")
    files = sorted(p.name for p in template_dir.iterdir() if p.is_file())
    actions: List[str] = []
    if sorted(REQUIRED_DELIVERY_FILES) != files:
        actions.append(f"delivery_template 文件应为 {REQUIRED_DELIVERY_FILES}，实际 {files}")
    try:
        if str(SCRIPTS) not in sys.path:
            sys.path.insert(0, str(SCRIPTS))
        delivery_check = _import_module(SCRIPTS / "delivery_check.py", "health_delivery_check")
        required = list(getattr(delivery_check, "REQUIRED_FILES", []))
        if required != REQUIRED_DELIVERY_FILES:
            actions.append(f"delivery_check.REQUIRED_FILES 应为 {REQUIRED_DELIVERY_FILES}，实际 {required}")
    except Exception as exc:
        actions.append(f"无法加载 delivery_check.py：{exc}")
    setting = template_dir / "设定.md"
    outline = template_dir / "小节大纲.md"
    checkpoint = template_dir / "过程检查点.md"
    if setting.is_file():
        text = _read(setting)
        for marker in ("## 核心反转", "## 关键物件"):
            if marker not in text:
                actions.append(f"delivery_template/设定.md 缺少 {marker}")
        if not re.search(r"(?m)^\s*[-*•]?\s*目标平台\s*[:：]\s*\S", text):
            actions.append("delivery_template/设定.md 缺少机器可读的 目标平台 字段")
    profile_path = ROOT / "references" / "audit_profiles.json"
    if not profile_path.is_file():
        actions.append("缺少 references/audit_profiles.json")
    else:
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
    if outline.is_file():
        text = _read(outline)
        if not re.search(r"(?m)^\s*[-*•]?\s*付费点建议\s*[:：]\s*第\s*\d+\s*节", text):
            actions.append("delivery_template/小节大纲.md 缺少机器可读的 付费点建议 字段")
        blocks = re.split(r"^###\s*\d+\.", text, flags=re.MULTILINE)[1:]
        if not blocks:
            actions.append("delivery_template/小节大纲.md 缺少 ###N. 节")
        else:
            first_head = re.search(r"(?m)^###\s*1\.\s*(.+?)\s*$", text)
            first_func = re.search(r"(?m)^\s*功能\s*[:：]\s*(.+?)\s*$", blocks[0])
            first_intro_text = (first_head.group(1) if first_head else "") + "\n" + (first_func.group(1) if first_func else "")
            if not re.search(r"导语|开局|开场|爆点|首章", first_intro_text):
                actions.append("delivery_template/小节大纲.md 第一节未标明导语/开局/爆点")
        for idx, block in enumerate(blocks, 1):
            for label, aliases in {
                "功能": ("功能",),
                "内容": ("内容", "主事件"),
                "情绪": ("情绪",),
                "钩子": ("钩子", "承接"),
            }.items():
                if not any(re.search(rf"{re.escape(alias)}\s*[:：]", block) for alias in aliases):
                    actions.append(f"delivery_template/小节大纲.md 第 {idx} 节缺少 {label}")
    if checkpoint.is_file():
        text = _read(checkpoint)
        for marker in ("分节连续性记录", "伏笔追踪表"):
            if marker not in text:
                actions.append(f"delivery_template/过程检查点.md 缺少 {marker}")
    return _check("delivery_template", not actions, "5 件套与短篇大纲契约一致", actions)


def _iter_text_files() -> Iterable[Path]:
    suffixes = {".md", ".txt", ".py", ".json"}
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in {".git", "__pycache__", ".pytest_cache"} for part in path.parts):
            continue
        if path.suffix.lower() in suffixes:
            yield path


def check_docs_drift() -> Dict[str, Any]:
    actions: List[str] = []
    for path in _iter_text_files():
        rel = path.relative_to(ROOT).as_posix()
        text = _read(path)
        for phrase in FORBIDDEN_DOC_PHRASES:
            if phrase in text:
                actions.append(f"{rel} 仍包含旧交付标准表述：{phrase}")
        if rel == "SKILL.md" and "新开对话。---" in text:
            actions.append("SKILL.md 存在分隔线缺换行：新开对话。---")
    readme = ROOT / "README.md"
    if readme.is_file():
        text = _read(readme)
        m = re.search(r"权威文件：([^。]+)。", text)
        if m:
            refs = re.findall(r"`([^`]+)`", m.group(1))
            for ref in refs:
                if not (ROOT / ref).is_file():
                    actions.append(f"README 权威文件路径不存在：{ref}")
        else:
            actions.append("README 缺少“权威文件”路径列表")
    else:
        actions.append("缺少 README.md")
    skill = ROOT / "SKILL.md"
    if skill.is_file():
        text = _read(skill)
        if "禁止原样执行尖括号占位符" not in text:
            actions.append("SKILL.md 未明确 <SKILL_ROOT> / {SKILL_DIR} 替换规则")

    default_position_files = [
        "README.md",
        "SKILL.md",
        "_meta.json",
        "assets/delivery_template/设定.md",
        "assets/delivery_template/小节大纲.md",
        "assets/delivery_template/正文.md",
        "assets/delivery_template/过程检查点.md",
        "assets/delivery_template/标签.txt",
        "assets/outline_template.md",
        "assets/character_template.md",
        "distribution/README.grok.md",
        "distribution/README.workbuddy.md",
        "distribution/AGENTS.snippet.md",
    ]
    forbidden_default_patterns = {
        "点众 / 番茄风格世情": "分发入口不得默认定位为世情短篇",
        "点众 / 番茄世情": "分发入口不得默认定位为世情短篇",
        "世情短篇 skill": "入口不得默认定位为世情短篇 skill",
        "世情短篇写作引擎": "入口不得默认定位为世情短篇写作引擎",
        "目标平台：小程序短篇": "默认模板不得固定小程序短篇",
        "婚姻背叛 / 证据流反杀 / 世情打脸": "默认模板不得固定婚恋世情骨架",
        "每章 ≥3 句对白、断钩、证据媒介": "反偷懒默认规则不得固定证据媒介",
        "前 100 字冲突+证据物件": "开头默认规则不得固定证据物件",
    }
    for rel in default_position_files:
        path = ROOT / rel
        if not path.is_file():
            continue
        text = _read(path)
        for phrase, reason in forbidden_default_patterns.items():
            if phrase in text:
                actions.append(f"{rel} 仍有默认世情化表述：{phrase}（{reason}）")
    for rel in (
        "distribution/README.grok.md",
        "distribution/README.workbuddy.md",
        "distribution/README.opencode.md",
        "distribution/README.codex.md",
        "distribution/README.claude.md",
        "distribution/README.qoderwork.md",
        "distribution/AGENTS.snippet.md",
        "references/runtime-compat.md",
        "references/chaiku_retrieval.md",
    ):
        path = ROOT / rel
        if path.is_file() and re.search(r"--tags\s+婚恋(?:,证据)?", _read(path)):
            actions.append(f"{rel} 示例命令仍固定 --tags 婚恋，请改为 <当次标签> 或通用标签")
    return _check("docs_drift", not actions, "文档一致性与路径引用", actions)


def check_final_gate_contract() -> Dict[str, Any]:
    actions: List[str] = []
    try:
        final_gate = _import_module(SCRIPTS / "final_gate.py", "health_final_gate")
        keys = list(getattr(final_gate, "ULTRA_QUALITY_KEYS", ()))
        for key in STRICT_GATE_KEYS:
            if key not in keys:
                actions.append(f"final_gate.ULTRA_QUALITY_KEYS 缺少 {key}")
    except Exception as exc:
        actions.append(f"无法加载 final_gate.py：{exc}")
    text = _read(SCRIPTS / "final_gate.py") if (SCRIPTS / "final_gate.py").is_file() else ""
    for script in (
        "prose_rhythm_check.py",
        "format_check.py",
        "dialogue_check.py",
        "beat_density_check.py",
        "chaiku_contract_check.py",
        "plot_node_check.py",
        "reversal_chain_check.py",
        "review_check.py",
        "opening_check.py",
        "paywall_check.py",
        "evidence_ladder_check.py",
        "reversal_integrity_check.py",
        "emotion_curve_check.py",
        "platform_score.py",
        "repair_plan",
    ):
        if script not in text:
            actions.append(f"final_gate.py 未接入 {script}")
    platform_text = _read(SCRIPTS / "platform_score.py") if (SCRIPTS / "platform_score.py").is_file() else ""
    for script in (
        "villain_karma_check",
        "style_anchor_check",
        "expectation_check",
        "platform_fit_check",
        "intro_blurb_check",
    ):
        if script not in platform_text:
            actions.append(f"platform_score.py advisory 未接入 {script}")
    run_all_text = _read(SCRIPTS / "run_all_checks.py") if (SCRIPTS / "run_all_checks.py").is_file() else ""
    for token in ("quality_contract.py", "health_check.py", "version_check.py", "install_verify.py", "unittest", "final_gate.py"):
        if token not in run_all_text:
            actions.append(f"run_all_checks.py 未串联自用验收项：{token}")
    try:
        quality_contract = _import_module(SCRIPTS / "quality_contract.py", "health_quality_contract")
        contract_keys = list(getattr(quality_contract, "STRICT_HARD_KEYS", ()))
        if contract_keys != keys:
            actions.append("quality_contract.STRICT_HARD_KEYS 与 final_gate.ULTRA_QUALITY_KEYS 不一致")
    except Exception as exc:
        actions.append(f"无法加载 quality_contract.py：{exc}")
    review_text = _read(SCRIPTS / "review_check.py") if (SCRIPTS / "review_check.py").is_file() else ""
    for token in ("--platform", "--setting", "--outline"):
        if token not in review_text:
            actions.append(f"review_check.py 缺少 CLI 参数 {token}")
    progress_text = _read(SCRIPTS / "progress_cli.py") if (SCRIPTS / "progress_cli.py").is_file() else ""
    if "def evaluate_final_state" not in progress_text:
        actions.append("progress_cli.py 缺少 evaluate_final_state 纯函数")
    return _check("final_gate_contract", not actions, "strict 质量链路完整性", actions)


def check_manifest() -> Dict[str, Any]:
    manifest_path = ROOT / "distribution" / "package-manifest.json"
    if not manifest_path.is_file():
        return _check("manifest", False, "缺少 distribution/package-manifest.json")
    actions: List[str] = []
    try:
        data = json.loads(_read(manifest_path))
    except json.JSONDecodeError as exc:
        return _check("manifest", False, f"manifest 非法 JSON：{exc}")
    files = data.get("files") or []
    if not files:
        actions.append("manifest.files 为空")
    if data.get("package_name") != "super-fanqie-writer":
        actions.append("manifest package_name 不一致")
    if data.get("runtime") != "grok-build":
        actions.append("manifest runtime 应为 grok-build")
    _, package_version = _current_version()
    if package_version and data.get("version") != package_version:
        actions.append(f"manifest version 应为 {package_version}")
    sources = []
    targets = []
    for item in files:
        if not isinstance(item, dict):
            actions.append("manifest.files 每项必须是 dict")
            continue
        src = item.get("source")
        target = item.get("target")
        if not src or not target:
            actions.append(f"manifest 条目缺 source/target：{item}")
            continue
        sources.append(src)
        targets.append(target)
        if not (ROOT / src).is_file():
            actions.append(f"manifest 源文件不存在：{src}")
        if target.startswith("tests/") or target == "TESTS.md":
            actions.append(f"自用多端完整性验收包不应包含测试文件：{target}")
        if ".DS_Store" in target or "__pycache__" in target:
            actions.append(f"manifest 不应包含杂质文件：{target}")
    if len(targets) != len(set(targets)):
        actions.append("manifest target 存在重复")
    required_targets = ["references/audit_profiles.json"] + [f"scripts/{key}.py" for key in (
        "health_check", "delivery_check", "deai_check", "degeneration_check",
        "flavor_check", "prose_rhythm_check", "compression_check",
        "format_check", "dialogue_check", "beat_density_check", "chaiku_contract_check",
        "plot_node_check", "reversal_chain_check", "villain_karma_check", "style_anchor_check",
        "expectation_check", "platform_fit_check", "intro_blurb_check",
        "review_check", "opening_check", "final_gate", "process_guard", "benchmark_discover",
        "profile_resolver", "paywall_check", "evidence_ladder_check", "reversal_integrity_check", "emotion_curve_check",
        "platform_score", "repair_plan", "quality_contract", "name_style_check",
        "version_check", "install_verify", "run_all_checks",
    )]
    for target in required_targets:
        if target not in targets:
            actions.append(f"manifest 未包含 {target}；请重新生成 package-manifest.json")
    try:
        build_distribution = _import_module(SCRIPTS / "build_distribution.py", "health_build_distribution")
        generated = build_distribution.generate_manifest()
        generated_files = generated.get("files") or []
        if generated_files != files:
            actions.append("package-manifest.json 与 build_distribution.generate_manifest() 不一致；请重新生成")
    except Exception as exc:
        actions.append(f"无法加载 build_distribution.py 验证 manifest：{exc}")
    return _check("manifest", not actions, f"manifest 文件数 {len(files)}", actions)


def check_clean_tree() -> Dict[str, Any]:
    dirty: List[str] = []
    for path in ROOT.rglob("*"):
        if path.name == ".DS_Store" or path.name == "__pycache__" or path.suffix == ".pyc":
            dirty.append(path.relative_to(ROOT).as_posix())
    return _check("clean_tree", not dirty, "分发杂质扫描", [f"删除杂质文件：{p}" for p in dirty])


def check_required_scripts() -> Dict[str, Any]:
    actions = [f"缺少必须脚本：scripts/{name}" for name in BASE_REQUIRED_SCRIPTS if not (SCRIPTS / name).is_file()]
    return _check("required_scripts", not actions, "关键脚本存在性", actions)


def check_stdlib_only() -> Dict[str, Any]:
    actions: List[str] = []
    local_modules = {p.stem for p in SCRIPTS.glob("*.py")}
    stdlib = set(getattr(sys, "stdlib_module_names", set()))
    for path in sorted(SCRIPTS.glob("*.py")):
        try:
            tree = ast.parse(_read(path), filename=str(path))
        except SyntaxError as exc:
            actions.append(f"{path.name} 语法错误，无法扫描 import：{exc}")
            continue
        for node in ast.walk(tree):
            module = ""
            if isinstance(node, ast.Import):
                for alias in node.names:
                    module = (alias.name or "").split(".", 1)[0]
                    if module in FORBIDDEN_EXTERNAL_IMPORTS:
                        actions.append(f"{path.name} 引入外部依赖：{module}")
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    continue
                module = (node.module or "").split(".", 1)[0]
                if module in FORBIDDEN_EXTERNAL_IMPORTS:
                    actions.append(f"{path.name} 引入外部依赖：{module}")
                elif module and module not in stdlib and module not in local_modules and module not in {"typing_extensions"}:
                    # 这里只标记明显非本地/非 stdlib 的模块；不阻断未知内置变体。
                    spec = importlib.util.find_spec(module)
                    origin = str(getattr(spec, "origin", "") or "") if spec else ""
                    if "site-packages" in origin or "dist-packages" in origin:
                        actions.append(f"{path.name} 引入 site-packages 依赖：{module}")
    return _check("stdlib_only", not actions, "scripts import 扫描", actions)


def check_version_consistency() -> Dict[str, Any]:
    try:
        if str(SCRIPTS) not in sys.path:
            sys.path.insert(0, str(SCRIPTS))
        version_check = _import_module(SCRIPTS / "version_check.py", "health_version_check")
        result = version_check.check_version(ROOT)
    except Exception as exc:
        return _check("version_consistency", False, "version_check.py", [f"无法运行 version_check：{exc}"])
    return _check(
        "version_consistency",
        bool(result.get("ok")),
        f"version={result.get('version') or 'UNKNOWN'}",
        result.get("actions") or [],
    )


def check_quality_contract() -> Dict[str, Any]:
    try:
        quality_contract = _import_module(SCRIPTS / "quality_contract.py", "health_quality_contract_run")
        result = quality_contract.check_contract(ROOT)
    except Exception as exc:
        return _check("quality_contract", False, "quality_contract.py", [f"无法运行 quality_contract：{exc}"])
    return _check(
        "quality_contract",
        bool(result.get("ok")),
        f"strict_keys={len(result.get('strict_hard_keys') or [])}",
        result.get("actions") or [],
    )


def check_name_style() -> Dict[str, Any]:
    try:
        name_style_check = _import_module(SCRIPTS / "name_style_check.py", "health_name_style_check")
        result = name_style_check.check_names(ROOT)
    except Exception as exc:
        return _check("name_style", False, "name_style_check.py", [f"无法运行 name_style_check：{exc}"])
    return _check(
        "name_style",
        bool(result.get("ok")),
        f"actions={result.get('action_count', 0)}",
        result.get("actions") or [],
    )


def check_install_contract() -> Dict[str, Any]:
    path = SCRIPTS / "install_skill.py"
    if not path.is_file():
        return _check("install_contract", False, "缺少 install_skill.py")
    text = _read(path)
    actions: List[str] = []
    if 'PACKAGE_NAME = "super-fanqie-writer"' not in text:
        actions.append("install_skill.PACKAGE_NAME 不一致")
    for token in ('"grok"', '"opencode"', '"claude"', '"qoderwork"', '"workbuddy"', '"codex"'):
        if token not in text:
            actions.append(f"install_skill target 缺少 {token}")
    if '"claude-code": "claude"' not in text:
        actions.append("install_skill 缺少 claude-code 别名")
    if '".DS_Store"' not in text:
        actions.append("install_skill copy ignore 未排除 .DS_Store")
    for token in ("--no-verify", "--include-tests", "install_verify"):
        if token not in text:
            actions.append(f"install_skill 缺少安装后验收契约：{token}")
    return _check("install_contract", not actions, "安装目标与复制排除规则", actions)


def run_checks() -> Dict[str, Any]:
    checks = [
        check_skill_frontmatter(),
        check_meta(),
        check_install_contract(),
        check_required_scripts(),
        check_delivery_template(),
        check_final_gate_contract(),
        check_quality_contract(),
        check_name_style(),
        check_docs_drift(),
        check_manifest(),
        check_stdlib_only(),
        check_version_consistency(),
        check_clean_tree(),
    ]
    failed = [c for c in checks if c["status"] != "PASS"]
    return {
        "ok": not failed,
        "root": str(ROOT),
        "checks": checks,
        "failed": failed,
        "summary": {"total": len(checks), "failed": len(failed)},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="super-fanqie-writer 重点项目一致性体检")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="失败时 exit 1")
    args = parser.parse_args()

    result = run_checks()
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        flag = "PASS" if result["ok"] else "FAIL"
        print(f"[{flag}] health_check root={result['root']}")
        for check in result["checks"]:
            print(f"  - {check['name']}: {check['status']}  {check.get('detail') or ''}")
            for action in check.get("actions") or []:
                print(f"    • {action}")
    if args.strict and not result["ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
