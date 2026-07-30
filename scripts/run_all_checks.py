#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_all_checks.py — 一键自用验收入口。

串联项目级健康、版本、安装树、测试和可选交付目录终检；用于本地安装验收、
自用多端同步前自检与完整性防漂移。它不替代正式成稿的 final_gate --strict。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

# 验收子进程默认不写 .pyc，减少 clean_tree 误报
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True


def _scrub_runtime(root: Path) -> None:
    """清理 py_compile / import 产生的运行时杂质，避免 health clean_tree 误杀。"""
    try:
        import install_verify  # type: ignore

        install_verify.scrub_runtime_artifacts(root)
    except Exception:
        # 兜底：不依赖 install_verify 时仍尽量清掉常见缓存
        import shutil

        for path in sorted(root.rglob("__pycache__"), key=lambda p: len(p.parts), reverse=True):
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
        for path in list(root.rglob("*.pyc")) + list(root.rglob(".DS_Store")):
            if path.is_file():
                try:
                    path.unlink()
                except OSError:
                    pass


def _tail(text: str, limit: int = 1600) -> str:
    text = text or ""
    return text[-limit:] if len(text) > limit else text


def _json_payload(stdout: str) -> Any:
    out = (stdout or "").strip()
    if not out:
        return None
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        start_obj = out.find("{")
        start_arr = out.find("[")
        if start_arr >= 0 and (start_obj < 0 or start_arr < start_obj):
            end = out.rfind("]")
            if end > start_arr:
                try:
                    return json.loads(out[start_arr : end + 1])
                except json.JSONDecodeError:
                    return None
        if start_obj >= 0:
            end = out.rfind("}")
            if end > start_obj:
                try:
                    return json.loads(out[start_obj : end + 1])
                except json.JSONDecodeError:
                    return None
    return None


def _collect_actions(data: Any) -> List[str]:
    actions: List[str] = []
    if not isinstance(data, dict):
        return actions
    for action in data.get("actions") or []:
        if action and str(action) not in actions:
            actions.append(str(action))
    for check in data.get("failed") or []:
        if not isinstance(check, dict):
            continue
        name = check.get("name") or "check"
        for action in check.get("actions") or []:
            msg = f"{name}: {action}"
            if msg not in actions:
                actions.append(msg)
    for check in data.get("checks") or []:
        if not isinstance(check, dict) or check.get("status") == "PASS":
            continue
        name = check.get("name") or "check"
        for action in check.get("actions") or []:
            msg = f"{name}: {action}"
            if msg not in actions:
                actions.append(msg)
    return actions


def _data_ok(data: Any) -> Optional[bool]:
    if not isinstance(data, dict):
        return None
    if "ok" in data:
        return bool(data.get("ok"))
    verdict = str(data.get("verdict") or data.get("overall") or data.get("status") or "").upper()
    if verdict:
        return verdict in ("PASS", "OK", "INFO")
    return None


def _run_step(
    name: str,
    cmd: List[str],
    cwd: Path,
    timeout: int = 120,
    parse_json: bool = False,
) -> Dict[str, Any]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
    except subprocess.TimeoutExpired as exc:
        return {
            "name": name,
            "status": "FAIL",
            "command": cmd,
            "returncode": None,
            "detail": f"timeout>{timeout}s",
            "actions": [f"{name} 超时：{exc}"],
            "stdout_tail": _tail(exc.stdout or ""),
            "stderr_tail": _tail(exc.stderr or ""),
        }
    except Exception as exc:  # pragma: no cover
        return {
            "name": name,
            "status": "FAIL",
            "command": cmd,
            "returncode": None,
            "detail": str(exc),
            "actions": [f"{name} 执行失败：{exc}"],
        }

    data = _json_payload(proc.stdout) if parse_json else None
    json_ok = _data_ok(data)
    ok = proc.returncode == 0 if json_ok is None else (proc.returncode == 0 and json_ok)
    actions = _collect_actions(data)
    if not ok and not actions:
        reason = (proc.stderr or proc.stdout or "命令返回非 0").strip()
        actions.append(f"{name} 失败：{_tail(reason, 600)}")
    detail = ""
    if isinstance(data, dict):
        detail = str(data.get("summary") or data.get("detail") or data.get("verdict") or data.get("overall") or data.get("status") or "")
    return {
        "name": name,
        "status": "PASS" if ok else "FAIL",
        "command": cmd,
        "returncode": proc.returncode,
        "detail": detail,
        "actions": actions,
        "json": data if isinstance(data, dict) else None,
        "stdout_tail": _tail(proc.stdout),
        "stderr_tail": _tail(proc.stderr),
    }


def _compile_cmd(root: Path) -> List[str]:
    scripts = sorted((root / "scripts").glob("*.py"))
    return [PY, "-m", "py_compile"] + [str(p.relative_to(root)) for p in scripts]


def run_all_checks(
    root: Path = DEFAULT_ROOT,
    delivery: Optional[Path] = None,
    strict: bool = False,
    skip_tests: bool = False,
    skip_install: bool = False,
) -> Dict[str, Any]:
    root = root.expanduser().resolve()
    checks: List[Dict[str, Any]] = []

    checks.append(_run_step("py_compile", _compile_cmd(root), root, timeout=180))
    # py_compile 必然写入 __pycache__；后续 clean_tree / install 前必须 scrub
    _scrub_runtime(root)
    checks.append(_run_step(
        "quality_contract",
        [PY, "scripts/quality_contract.py", "--root", str(root), "--json", "--strict"],
        root,
        timeout=120,
        parse_json=True,
    ))
    _scrub_runtime(root)
    checks.append(_run_step(
        "health_check",
        [PY, "scripts/health_check.py", "--json", "--strict"],
        root,
        timeout=180,
        parse_json=True,
    ))
    checks.append(_run_step(
        "version_check",
        [PY, "scripts/version_check.py", "--root", str(root), "--json", "--strict"],
        root,
        timeout=120,
        parse_json=True,
    ))
    if not skip_install:
        checks.append(_run_step(
            "install_verify",
            [PY, "scripts/install_verify.py", "--skill-root", str(root), "--allow-tests", "--json", "--strict"],
            root,
            timeout=180,
            parse_json=True,
        ))
        _scrub_runtime(root)
    if not skip_tests:
        checks.append(_run_step(
            "unittest",
            [PY, "-B", "-m", "unittest", "discover", "-s", "tests"],
            root,
            timeout=600,
        ))
        _scrub_runtime(root)
    if delivery is not None:
        checks.append(_run_step(
            "final_gate",
            [PY, "scripts/final_gate.py", "--delivery", str(delivery.expanduser().resolve()), "--skill-root", str(root), "--json", "--strict"],
            root,
            timeout=240,
            parse_json=True,
        ))
        _scrub_runtime(root)

    # 收尾再 scrub，避免验收后污染开发源
    _scrub_runtime(root)

    final_delivery = None
    for check in checks:
        if check.get("name") == "final_gate":
            data = check.get("json") or {}
            if isinstance(data, dict) and data.get("deliverable") and check.get("status") == "PASS":
                final_delivery = data.get("delivery")

    failed = [check for check in checks if check.get("status") != "PASS"]
    actions: List[str] = []
    for check in failed:
        for action in check.get("actions") or []:
            if action not in actions:
                actions.append(action)
    verdict = "PASS" if not failed else "FAIL"
    return {
        "verdict": verdict,
        "ok": not failed,
        "strict": bool(strict),
        "root": str(root),
        "input_delivery": str(delivery.expanduser().resolve()) if delivery else None,
        "delivery": final_delivery or (str(delivery.expanduser().resolve()) if delivery else None),
        "final_delivery": final_delivery,
        "checks": checks,
        "failed": failed,
        "actions": actions,
        "action_count": len(actions),
        "summary": {
            "total": len(checks),
            "failed": len(failed),
            "skipped": {
                "tests": bool(skip_tests),
                "install": bool(skip_install),
            },
        },
        "note": "run_all_checks 是自用总验收入口，不替代正式成稿的 final_gate --strict。",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="一键自用验收：项目健康、版本、安装树、测试与可选交付终检")
    parser.add_argument("--root", default=str(DEFAULT_ROOT), help="skill 根目录，默认当前脚本所在项目")
    parser.add_argument("--delivery", default=None, help="可选交付目录；传入后追加 final_gate --strict")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="非 PASS 时 exit 1")
    parser.add_argument("--skip-tests", action="store_true", help="跳过 unittest discover")
    parser.add_argument("--skip-install", action="store_true", help="跳过 install_verify")
    args = parser.parse_args()

    result = run_all_checks(
        root=Path(args.root),
        delivery=Path(args.delivery) if args.delivery else None,
        strict=args.strict,
        skip_tests=args.skip_tests,
        skip_install=args.skip_install,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] run_all_checks root={result['root']}")
        for check in result.get("checks") or []:
            print(f"  - {check['name']}: {check['status']} {check.get('detail') or ''}")
            for action in check.get("actions") or []:
                print(f"    • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
