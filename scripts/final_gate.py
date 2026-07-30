#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""终检一键门禁 —— 串跑过程守卫 + 八件套 + 退化/去AI/番茄味 + 交付校验。

**超高质量交付标准（--strict，重点项目默认）**：
  - overall 必须为 **PASS** 才允许交付（`deliverable=true`）
  - process_guard / delivery_check 必须 PASS（交付件 WARN 亦不合格）
  - deai / flavor / degeneration 必须 **PASS**（WARN 也算不合格）
  - check_all **硬 FAIL** 不合格；开场/标题/结尾等 **软 WARN 仅提示、不阻断**
    （标题检测扫正文易误报 LOW，避免「永远无法交付」）
  - 禁止 --strict 与 --no-soft 同时用于正式交付
  - 不达标准 → overall FAIL + exit 1；须改稿后再跑，禁止应付交付

用法：
  python3 final_gate.py --delivery ./交付目录 --skill-root <SKILL_ROOT> --json --strict
  python3 final_gate.py --delivery ./交付目录 --json          # 调试，可 WARN
  python3 final_gate.py --delivery ./交付目录 --no-soft       # 仅调试结构，禁止当交付
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# 超高质量：这些步骤在 --strict 下必须 PASS
ULTRA_QUALITY_KEYS = (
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

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = HERE.parent
PY = sys.executable
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

try:
    import delivery_naming  # noqa: E402
except Exception:  # pragma: no cover
    delivery_naming = None  # type: ignore

try:
    import profile_resolver  # noqa: E402
    from process_guard import load_writing_plan  # noqa: E402
    from utils_cjk import split_sections  # noqa: E402
except Exception:  # pragma: no cover
    profile_resolver = None  # type: ignore

    def load_writing_plan(delivery):  # type: ignore
        return {}

    def split_sections(text):  # type: ignore
        return []


def _find_skill_root(explicit: Optional[str]) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    return DEFAULT_ROOT


def _effective_char_bounds(
    min_chars: int,
    max_chars: int,
    plan: Dict[str, Any],
) -> tuple:
    """有选题目标时，将 check_all/process_guard 字数界收紧到 plan 的 85%–115%。"""
    tc = plan.get("target_chars") if plan else None
    if tc is None:
        return min_chars, max_chars, plan
    tc = int(tc)
    lo = max(min_chars, int(tc * 0.85))
    hi = min(max_chars, max(int(tc * 1.15), lo))
    # 目标贴硬界时不倒挂
    lo = max(8000, min(lo, tc))
    hi = min(30000, max(hi, tc))
    if lo > hi:
        lo, hi = min_chars, max_chars
    return lo, hi, plan


def _extract_title_from_setting(delivery: Path) -> Optional[str]:
    """从设定.md 读取书名；兼容旧测试入口，实际规则由 delivery_naming 统一维护。"""
    if delivery_naming is not None:
        return delivery_naming.extract_title_from_setting(delivery)
    return None


def _build_inline_repair_plan(result: Dict[str, Any]) -> Dict[str, Any]:
    """生成轻量改稿清单；失败时不让 repair_plan 导入问题影响 gate。"""
    try:
        import repair_plan  # type: ignore

        return repair_plan.make_repair_plan(result, Path(result.get("delivery") or "."))
    except Exception as exc:  # pragma: no cover
        return {
            "verdict": "WARN",
            "repair_items": [],
            "by_file": {},
            "priority": {"P0": 0, "P1": 0, "P2": 0},
            "rerun_commands": [],
            "summary": f"repair_plan 生成失败：{exc}",
        }


def _write_quality_report(delivery: Path, result: Dict[str, Any]) -> List[str]:
    """落盘质量终检报告，便于审计与改稿；失败时返回阻断 action。"""
    actions: List[str] = []
    try:
        delivery.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        return [f"质量终检报告目录创建失败：{exc}"]
    jp = delivery / "质量终检报告.json"
    mp = delivery / "质量终检报告.md"
    try:
        jp.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except Exception as exc:
        return [f"质量终检报告 JSON 写入失败：{exc}"]
    lines = [
        "# 质量终检报告",
        "",
        f"- 标准：{result.get('quality_standard')}",
        f"- 审核画像：**{(result.get('audit_context') or {}).get('profile_id') or 'unknown'}**",
        f"- 题材 / 平台：{(result.get('audit_context') or {}).get('genre_id') or 'unknown'} / {(result.get('audit_context') or {}).get('platform_id') or 'generic'}",
        f"- overall：**{result.get('overall')}**",
        f"- deliverable：**{result.get('deliverable')}**",
        f"- 行动条数：{result.get('action_count')}",
        "",
        "## 各步判定",
        "",
    ]
    for name, step in (result.get("steps") or {}).items():
        if not isinstance(step, dict):
            continue
        hardness = step.get('hardness')
        suffix = f"（{hardness}）" if hardness else ""
        lines.append(f"- **{name}**: {step.get('verdict')}{suffix}")
    lines += ["", "## 行动清单", ""]
    acts = result.get("actions") or []
    if not acts:
        lines.append("- （无）")
    else:
        for a in acts[:50]:
            lines.append(f"- {a}")
    repair = result.get("repair_plan") or {}
    if repair:
        lines += ["", "## 改稿顺序", ""]
        lines.append(f"- 摘要：{repair.get('summary') or '按 P0 → P1 → P2 修复。'}")
        for item in (repair.get("repair_items") or [])[:20]:
            files = " / ".join(item.get("files") or [])
            lines.append(
                f"- **{item.get('priority')}** `{files}`：{item.get('fix') or item.get('action')}"
            )
    if result.get("deliverable"):
        lines += ["", "## 结论", "", "**可交付**（超高质量达标）。", ""]
    else:
        lines += [
            "",
            "## 结论",
            "",
            "**不可交付**。须按清单改稿后重跑 `final_gate --strict`，禁止应付交差。",
            "",
        ]
    try:
        mp.write_text("\n".join(lines), encoding="utf-8")
    except Exception as exc:
        actions.append(f"质量终检报告 Markdown 写入失败：{exc}")
    return actions


def _unwrap_json_payload(data: Any) -> Dict[str, Any]:
    """统一子脚本 JSON 形态：dict 原样；list 取首条 dict；其它 → {}。"""
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                return item
        return {}
    return {}


def _expected_sections(delivery: Path, body: Path, plan: Dict[str, Any]) -> int:
    """推导 review_check 期望节数：plan > 大纲 > 正文 > 默认 9。"""
    if plan and plan.get("chapters") is not None:
        try:
            return int(plan["chapters"])
        except Exception:
            pass
    import re
    outline = delivery / "小节大纲.md"
    if outline.is_file():
        try:
            text = outline.read_text(encoding="utf-8", errors="replace")
            nums = re.findall(r"^###\s*(\d+)\.", text, re.M)
            if nums:
                return len(nums)
        except Exception:
            pass
    if body.is_file():
        try:
            sections = split_sections(body.read_text(encoding="utf-8", errors="replace"))
            if sections:
                return len(sections)
        except Exception:
            pass
    return 9


def _run_json(script: str, argv: List[str], timeout: int = 120) -> Tuple[Optional[Dict[str, Any]], str]:
    cmd = [PY, str(HERE / script)] + argv + ["--json"]
    try:
        p = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(HERE.parent),
        )
    except subprocess.TimeoutExpired:
        return None, f"{script} timeout"
    except Exception as e:
        return None, f"{script} error: {e}"
    out = (p.stdout or "").strip()
    if not out:
        return None, f"{script} empty stdout: {(p.stderr or '')[:200]}"
    raw: Any = None
    try:
        raw = json.loads(out)
    except json.JSONDecodeError:
        start = out.find("{")
        start_arr = out.find("[")
        if start_arr >= 0 and (start < 0 or start_arr < start):
            end = out.rfind("]")
            if end > start_arr:
                try:
                    raw = json.loads(out[start_arr : end + 1])
                except json.JSONDecodeError:
                    raw = None
        if raw is None and start >= 0:
            end = out.rfind("}")
            if end > start:
                try:
                    raw = json.loads(out[start : end + 1])
                except json.JSONDecodeError:
                    raw = None
        if raw is None:
            return None, f"{script} bad json: {out[:180]}"
    data = _unwrap_json_payload(raw)
    if not data and raw is not None and not isinstance(raw, (dict, list)):
        return None, f"{script} unexpected json type: {type(raw).__name__}"
    return data, ""


def _verdict_rank(v: str) -> int:
    v = (v or "").upper()
    if v in ("FAIL", "SHORT", "LONG", "ERR"):
        return 2
    if v in ("WARN", "NEED_FIX", "MEDIUM", "LOW"):
        return 1
    return 0


def _fallback_audit_context() -> Dict[str, Any]:
    hardness = {key: "hard" for key in ULTRA_QUALITY_KEYS}
    return {
        "profile_id": "legacy_strict",
        "profile_label": "legacy strict",
        "genre_id": "legacy",
        "platform_id": "generic",
        "confidence": 0,
        "source": "fallback",
        "hard_keys": list(ULTRA_QUALITY_KEYS),
        "soft_keys": [],
        "advisory_keys": [],
        "skip_keys": [],
        "hardness": hardness,
        "thresholds": {},
        "lexicons": {},
        "score_weights": {},
    }


def _resolve_audit_context(
    delivery: Path,
    skill_root: Path,
    audit_profile: Optional[str] = None,
    genre: Optional[str] = None,
    platform: Optional[str] = None,
) -> Dict[str, Any]:
    if profile_resolver is None:
        return _fallback_audit_context()
    try:
        return profile_resolver.resolve_audit_context(
            delivery=delivery,
            skill_root=skill_root,
            audit_profile=audit_profile,
            genre=genre,
            platform=platform,
        )
    except Exception as exc:
        ctx = _fallback_audit_context()
        ctx["error"] = str(exc)
        return ctx


def _hardness_for(audit_context: Dict[str, Any], key: str) -> str:
    mapping = audit_context.get("hardness") or {}
    return str(mapping.get(key) or ("hard" if key in audit_context.get("hard_keys", []) else "soft"))


def _profile_cli_args(audit_context: Dict[str, Any]) -> List[str]:
    args: List[str] = []
    if audit_context.get("profile_id"):
        args.extend(["--audit-profile", str(audit_context.get("profile_id"))])
    if audit_context.get("genre_id"):
        args.extend(["--genre", str(audit_context.get("genre_id"))])
    if audit_context.get("platform_id"):
        args.extend(["--platform", str(audit_context.get("platform_id"))])
    return args


def _nonhard_warn_counts(strict: bool, audit_context: Dict[str, Any], key: str) -> bool:
    """strict 下 soft/advisory 只提示，不把 overall 拉成 WARN。"""
    return (not strict) or _hardness_for(audit_context, key) == "hard"


def _mark_step_hardness(steps: Dict[str, Any], key: str, audit_context: Dict[str, Any]) -> None:
    step = steps.get(key)
    if isinstance(step, dict):
        step["hardness"] = _hardness_for(audit_context, key)


def _rewrite_path_refs(value: Any, old: Path, new: Path) -> Any:
    """目录定稿后，把已收集提示里的旧临时路径替换为最终书名目录。"""
    old_s = str(old)
    new_s = str(new)
    if isinstance(value, str):
        return value.replace(old_s, new_s)
    if isinstance(value, list):
        return [_rewrite_path_refs(item, old, new) for item in value]
    if isinstance(value, dict):
        return {k: _rewrite_path_refs(v, old, new) for k, v in value.items()}
    return value


def _strict_step_failed(step: Dict[str, Any], key: str, audit_context: Dict[str, Any]) -> bool:
    if _hardness_for(audit_context, key) != "hard":
        return False
    return (step.get("verdict") or "").upper() != "PASS"


def run_final_gate(
    delivery: Path,
    skill_root: Path,
    no_soft: bool = False,
    strict: bool = False,
    min_chars: int = 8000,
    max_chars: int = 30000,
    audit_profile: Optional[str] = None,
    genre: Optional[str] = None,
    platform: Optional[str] = None,
) -> Dict[str, Any]:
    delivery = delivery.resolve()
    original_delivery = delivery
    body = delivery / "正文.md"
    actions: List[str] = []
    steps: Dict[str, Any] = {}
    hard_fail = False
    soft_warn = False

    plan = load_writing_plan(delivery) or {}
    eff_min, eff_max, plan = _effective_char_bounds(min_chars, max_chars, plan)
    audit_context = _resolve_audit_context(
        delivery,
        skill_root,
        audit_profile=audit_profile,
        genre=genre,
        platform=platform,
    )
    profile_hard_keys = list(audit_context.get("hard_keys") or [])
    steps["audit_context"] = {
        "verdict": "INFO",
        "profile_id": audit_context.get("profile_id"),
        "profile_label": audit_context.get("profile_label"),
        "genre_id": audit_context.get("genre_id"),
        "platform_id": audit_context.get("platform_id"),
        "confidence": audit_context.get("confidence"),
        "source": audit_context.get("source"),
    }
    steps["writing_plan"] = {
        "verdict": "INFO",
        "plan": plan,
        "effective_min": eff_min,
        "effective_max": eff_max,
    }

    # 1. process_guard
    if not body.is_file():
        hard_fail = True
        actions.append("交付目录缺少 正文.md")
        steps["process_guard"] = {"verdict": "FAIL", "error": "no body"}
    else:
        pg_args = [
            "--delivery",
            str(delivery),
            "--skill-root",
            str(skill_root),
            "--min",
            str(eff_min),
            "--max",
            str(eff_max),
        ] + _profile_cli_args(audit_context)
        if strict:
            pg_args.append("--strict")
        pg, err = _run_json("process_guard.py", pg_args)
        if err or not pg:
            hard_fail = True
            actions.append(f"process_guard 无法执行：{err or 'unknown'}")
            steps["process_guard"] = {"verdict": "FAIL", "error": err}
        else:
            steps["process_guard"] = {
                "verdict": pg.get("verdict"),
                "action_count": pg.get("action_count"),
                "actions": (pg.get("actions") or [])[:12],
                "writing_plan": pg.get("writing_plan"),
            }
            _mark_step_hardness(steps, "process_guard", audit_context)
            if (pg.get("verdict") or "").upper() == "FAIL":
                if _hardness_for(audit_context, "process_guard") == "hard":
                    hard_fail = True
                else:
                    soft_warn = True
                for a in (pg.get("actions") or [])[:8]:
                    actions.append(f"[process_guard] {a}")

    # 2. check_all（正文）— 字数界与 plan 对齐；标题取自设定.md
    if body.is_file():
        ca_args = [
            str(body),
            "--min",
            str(eff_min),
            "--max",
            str(eff_max),
            "--section-min",
            "800",
            "--section-max",
            "1400",
            "--no-review",  # 审查启发式噪声大；去AI/番茄味由独立步骤硬卡
            "--no-deai",
        ]
        book_title = _extract_title_from_setting(delivery)
        if book_title:
            ca_args.extend(["--title", book_title])
            steps["writing_plan"]["book_title"] = book_title
        ca, err = _run_json("check_all.py", ca_args, timeout=180)
        if err or not ca:
            hard_fail = True
            actions.append(f"check_all 无法执行：{err or 'unknown'}")
            steps["check_all"] = {"verdict": "FAIL", "error": err}
        else:
            overall = ca.get("overall") or "FAIL"
            steps["check_all"] = {
                "verdict": overall,
                "files": ca.get("files"),
                "actions": (ca.get("actions") or [])[:12],
            }
            rank = _verdict_rank(overall)
            if rank >= 2:
                hard_fail = True
                for a in (ca.get("actions") or [])[:8]:
                    actions.append(f"[check_all] {a}")
            elif rank == 1:
                # 开场/标题/结尾启发式常 WARN（标题扫正文易误报）
                # 超高质量阻断以 deai/flavor/process 为准，此处仅提示
                for a in (ca.get("actions") or [])[:6]:
                    tip = f"[check_all 软提醒] {a}"
                    if tip not in actions:
                        actions.append(tip)
                if not strict:
                    soft_warn = True

    # 3–5. degeneration + deai + flavor（可跳过）
    if body.is_file() and not no_soft:
        for script, key in (
            ("degeneration_check.py", "degeneration_check"),
            ("deai_check.py", "deai_check"),
            ("flavor_check.py", "flavor_check"),
            ("prose_rhythm_check.py", "prose_rhythm_check"),
        ):
            data, err = _run_json(script, [str(body)], timeout=90)
            if err or not data:
                soft_warn = True
                actions.append(f"{key} 无法执行：{err or 'unknown'}")
                steps[key] = {"verdict": "WARN", "error": err}
                continue
            v = data.get("verdict") or data.get("status") or "PASS"
            steps[key] = {
                "verdict": v,
                "score": data.get("score"),
                "blocking_count": data.get("blocking_count"),
                "actions": (data.get("actions") or data.get("findings") or [])[:6]
                if isinstance(data.get("actions") or data.get("findings"), list)
                else [],
            }
            _mark_step_hardness(steps, key, audit_context)
            rank = _verdict_rank(str(v))
            hardness = _hardness_for(audit_context, key)
            if rank >= 2:
                if strict and hardness == "hard":
                    hard_fail = True
                    actions.append(f"[{key}] {v}（{audit_context.get('profile_id')}：hard 质量检 FAIL=不合格）")
                else:
                    if _nonhard_warn_counts(strict, audit_context, key):
                        soft_warn = True
                    actions.append(f"[{key}] {v}（{hardness}）")
            elif rank == 1:
                if strict and hardness == "hard":
                    hard_fail = True
                    actions.append(
                        f"[{key}] {v}（{audit_context.get('profile_id')}：hard WARN 不得交付，须改到 PASS）"
                    )
                else:
                    if _nonhard_warn_counts(strict, audit_context, key):
                        soft_warn = True

        expected_sections = _expected_sections(delivery, body, plan)
        review, err = _run_json(
            "review_check.py",
            [
                str(body),
                "--expected-sections",
                str(expected_sections),
                "--setting",
                str(delivery / "设定.md"),
                "--outline",
                str(delivery / "小节大纲.md"),
            ] + _profile_cli_args(audit_context),
            timeout=90,
        )
        if err or not review:
            soft_warn = True
            actions.append(f"review_check 无法执行：{err or 'unknown'}")
            steps["review_check"] = {"verdict": "WARN", "error": err}
        else:
            counts = review.get("severity_counts") or {}
            v = review.get("verdict") or "PASS"
            steps["review_check"] = {
                "verdict": v,
                "expected_sections": expected_sections,
                "platform": review.get("platform"),
                "rubric": review.get("rubric"),
                "severity_counts": counts,
                "actions": (review.get("findings") or [])[:6],
            }
            _mark_step_hardness(steps, "review_check", audit_context)
            s1 = int(counts.get("S1") or 0)
            s2 = int(counts.get("S2") or 0)
            review_bad = str(v).upper() != "PASS" or s1 > 0 or s2 > 2
            if strict and _hardness_for(audit_context, "review_check") == "hard" and review_bad:
                hard_fail = True
                actions.append(
                    f"[review_check] {v}（S1={s1}, S2={s2}；{audit_context.get('profile_id')} hard 审查必须 PASS 且无 S1/过量 S2）"
                )
            elif _verdict_rank(str(v)) >= 1:
                if _nonhard_warn_counts(strict, audit_context, "review_check"):
                    soft_warn = True
                actions.append(f"[review_check] {v}（{_hardness_for(audit_context, 'review_check')}）")

        opening, err = _run_json("opening_check.py", [str(body)], timeout=60)
        if err or not opening:
            soft_warn = True
            actions.append(f"opening_check 无法执行：{err or 'unknown'}")
            steps["opening_check"] = {"verdict": "WARN", "error": err}
        else:
            v = opening.get("verdict") or opening.get("rating") or "PASS"
            strict_opening = bool(opening.get("strict_opening"))
            steps["opening_check"] = {
                "verdict": v,
                "rating": opening.get("rating"),
                "score": opening.get("score"),
                "strict_opening": strict_opening,
                "opening_type": opening.get("opening_type"),
                "opening_type_confidence": opening.get("opening_type_confidence"),
                "intro_facade": opening.get("intro_facade"),
                "intro_facade_score": opening.get("intro_facade_score"),
                "zero_environment_ok": opening.get("zero_environment_ok"),
                "environment_hits": opening.get("environment_hits"),
                "background_delay_hits": opening.get("background_delay_hits"),
                "actions": (opening.get("actions") or [])[:6],
            }
            _mark_step_hardness(steps, "opening_check", audit_context)
            if strict and _hardness_for(audit_context, "opening_check") == "hard" and not strict_opening:
                hard_fail = True
                actions.append("[opening_check] 开头未达 strict_opening（当前画像 hard：前100字密度/前三句/零环境留人不足）")
            elif _verdict_rank(str(v)) >= 1:
                if _nonhard_warn_counts(strict, audit_context, "opening_check"):
                    soft_warn = True

    elif body.is_file() and no_soft and strict:
        hard_fail = True
        actions.append(
            "禁止 --strict 与 --no-soft 同时用于正式交付"
            "（跳过 deai/flavor/degeneration = 应付交付 = 不合格）"
        )

    # 6. delivery_check
    dc, err = _run_json("delivery_check.py", [str(delivery)] + _profile_cli_args(audit_context), timeout=60)
    if err or not dc:
        hard_fail = True
        actions.append(f"delivery_check 无法执行：{err or 'unknown'}")
        steps["delivery_check"] = {"verdict": "FAIL", "error": err}
    else:
        v = dc.get("verdict") or dc.get("status") or "FAIL"
        steps["delivery_check"] = {
            "verdict": v,
            "actions": (dc.get("actions") or [])[:10],
        }
        _mark_step_hardness(steps, "delivery_check", audit_context)
        dc_hardness = _hardness_for(audit_context, "delivery_check")
        if _verdict_rank(str(v)) >= 2:
            if dc_hardness == "hard":
                hard_fail = True
            else:
                if _nonhard_warn_counts(strict, audit_context, "delivery_check"):
                    soft_warn = True
            for a in (dc.get("actions") or [])[:6]:
                actions.append(f"[delivery] {a}")
        elif _verdict_rank(str(v)) == 1:
            if strict and dc_hardness == "hard":
                hard_fail = True
                actions.append(
                    f"[delivery] {v}（{audit_context.get('profile_id')}：交付件 WARN 视为不合格；当前画像 hard，须改到 PASS）"
                )
            else:
                if _nonhard_warn_counts(strict, audit_context, "delivery_check"):
                    soft_warn = True

    # 7–16. 内容质量链：新增 hard 门禁 + 付费点、证据阶梯、情绪曲线、平台评分卡
    hard_delivery_args = ["--delivery", str(delivery), "--skill-root", str(skill_root)]
    profile_args = []
    if audit_context.get("profile_id"):
        profile_args.extend(["--audit-profile", str(audit_context.get("profile_id"))])
    if audit_context.get("genre_id"):
        profile_args.extend(["--genre", str(audit_context.get("genre_id"))])
    if audit_context.get("platform_id"):
        profile_args.extend(["--platform", str(audit_context.get("platform_id"))])
    quality_scripts = (
        ("format_check.py", "format_check", hard_delivery_args, 60),
        ("dialogue_check.py", "dialogue_check", hard_delivery_args, 60),
        ("beat_density_check.py", "beat_density_check", hard_delivery_args, 60),
        ("chaiku_contract_check.py", "chaiku_contract_check", hard_delivery_args, 60),
        ("plot_node_check.py", "plot_node_check", hard_delivery_args, 60),
        ("reversal_chain_check.py", "reversal_chain_check", hard_delivery_args, 60),
        ("paywall_check.py", "paywall_check", ["--delivery", str(delivery)] + profile_args, 60),
        ("evidence_ladder_check.py", "evidence_ladder_check", ["--delivery", str(delivery)] + profile_args, 60),
        ("reversal_integrity_check.py", "reversal_integrity_check", ["--delivery", str(delivery)] + profile_args, 60),
        ("emotion_curve_check.py", "emotion_curve_check", ["--delivery", str(delivery)] + profile_args, 60),
        (
            "platform_score.py",
            "platform_score",
            [
                "--delivery",
                str(delivery),
                "--skill-root",
                str(skill_root),
                "--min",
                str(eff_min),
                "--max",
                str(eff_max),
            ] + profile_args,
            90,
        ),
    )
    for script, key, argv, timeout in quality_scripts:
        data, err = _run_json(script, argv, timeout=timeout)
        if err or not data:
            hardness = _hardness_for(audit_context, key)
            steps[key] = {"verdict": "FAIL" if strict and hardness == "hard" else "WARN", "error": err, "hardness": hardness}
            if strict and hardness == "hard":
                hard_fail = True
                actions.append(f"[{key}] 无法执行：{err or 'unknown'}")
            else:
                if _nonhard_warn_counts(strict, audit_context, key):
                    soft_warn = True
                actions.append(f"[{key}] 无法执行：{err or 'unknown'}（{hardness}）")
            continue
        v = data.get("verdict") or data.get("status") or "FAIL"
        step = {
            "verdict": v,
            "actions": (data.get("actions") or [])[:8],
        }
        for extra_key in (
            "platform",
            "payment_sections",
            "misses",
            "missing_steps",
            "missing_phases",
            "score",
            "scorecard",
            "blockers",
            "metrics",
            "details",
            "findings",
            "blocking_count",
            "advisory_count",
            "projects",
        ):
            if extra_key in data:
                step[extra_key] = data.get(extra_key)
        step["hardness"] = _hardness_for(audit_context, key)
        steps[key] = step
        if strict and step["hardness"] == "hard" and str(v).upper() != "PASS":
            hard_fail = True
            actions.append(f"[{key}] {v}（{audit_context.get('profile_id')}：hard 检查必须 PASS 才可交付）")
            for a in (data.get("actions") or [])[:4]:
                actions.append(f"[{key}] {a}")
        elif _verdict_rank(str(v)) >= 1:
            if _nonhard_warn_counts(strict, audit_context, key):
                soft_warn = True
            actions.append(f"[{key}] {v}（{step['hardness']}）")

    # 超高质量：当前 audit_profile 的 hard 步骤必须 PASS（不含 check_all 软提醒）
    if strict and not no_soft:
        for key in profile_hard_keys:
            step = steps.get(key) or {}
            sv = (step.get("verdict") or "").upper()
            if key not in steps or not sv:
                hard_fail = True
                actions.append(
                    f"[{key}] 未执行或无结果（{audit_context.get('profile_id')}：hard 质量检缺失=不合格）"
                )
            elif sv != "PASS":
                hard_fail = True
                if not any(f"[{key}]" in a or key in a for a in actions):
                    actions.append(
                        f"[{key}] {sv} ≠ PASS（{audit_context.get('profile_id')}：hard 检查必须 PASS 才可交付）"
                    )

    if hard_fail:
        overall = "FAIL"
    elif soft_warn:
        overall = "WARN"
    else:
        overall = "PASS"

    # strict 下仅 overall=PASS 可交付（soft_warn 在 strict 路径不应残留为可交）
    deliverable = (overall == "PASS") and (not strict or not hard_fail)
    if strict:
        deliverable = overall == "PASS"

    # 17. 正式交付目录命名：只在 strict 且内容已可交付时，将临时目录定稿为书名目录。
    if delivery_naming is None:
        naming_result = {
            "verdict": "FAIL" if strict and deliverable else "WARN",
            "status": "UNAVAILABLE",
            "actions": ["delivery_naming 模块不可用，无法校验正式交付目录是否按小说名命名。"],
        }
    elif strict and deliverable:
        naming_result = delivery_naming.finalize_delivery_dir_name(delivery, apply=True)
    else:
        naming_result = delivery_naming.finalize_delivery_dir_name(delivery, apply=False)
        if strict:
            naming_result["status"] = "SKIP"
            naming_result["skip_reason"] = "内容质量未达可交付标准，暂不重命名目录。"
        else:
            naming_result["status"] = "INFO"
            naming_result["skip_reason"] = "非 strict 调试模式不移动交付目录。"
    steps["delivery_naming"] = naming_result

    if strict and deliverable:
        if (naming_result.get("verdict") or "").upper() == "PASS":
            final_path = naming_result.get("to") or naming_result.get("expected_path")
            if final_path:
                delivery = Path(final_path).resolve()
                if delivery != original_delivery:
                    actions = _rewrite_path_refs(actions, original_delivery, delivery)
                    steps = _rewrite_path_refs(steps, original_delivery, delivery)
                    naming_result = steps.get("delivery_naming") or naming_result
        else:
            overall = "FAIL"
            deliverable = False
            for a in (naming_result.get("actions") or [])[:8]:
                actions.append(f"[delivery_naming] {a}")

    if not deliverable:
        actions.append(
            "【不可交付】未达超高质量标准。请按行动清单修改后重跑 final_gate --strict，"
            "直至 overall=PASS / deliverable=true。禁止降低标准交差。"
        )

    demoted_checks = [
        key for key in ULTRA_QUALITY_KEYS
        if key not in profile_hard_keys and _hardness_for(audit_context, key) in ("soft", "advisory")
    ]
    skipped_checks = [key for key in audit_context.get("skip_keys") or []]
    result = {
        "overall": overall,
        "deliverable": deliverable,
        "quality_standard": "ultra" if strict else "normal",
        "delivery": str(delivery),
        "skill_root": str(skill_root),
        "audit_context": audit_context,
        "profile_hard_keys": profile_hard_keys,
        "demoted_checks": demoted_checks,
        "skipped_checks": skipped_checks,
        "steps": steps,
        "delivery_naming": naming_result,
        "actions": actions,
        "action_count": len(actions),
        "no_soft": no_soft,
        "strict": strict,
        "writing_plan": plan,
        "effective_char_bounds": {"min": eff_min, "max": eff_max},
    }
    result["quality_report"] = str(delivery / "质量终检报告.json")
    result["repair_plan"] = _build_inline_repair_plan(result)
    # 始终落盘终检报告（API / CLI 一致，便于审计）；正式交付时报告缺失即不可交付。
    report_actions = _write_quality_report(delivery, result)
    if report_actions:
        result["overall"] = "FAIL"
        result["deliverable"] = False
        result["actions"].extend(report_actions)
        result["action_count"] = len(result["actions"])
        result["steps"]["quality_report"] = {
            "verdict": "FAIL",
            "actions": report_actions,
        }
        result["repair_plan"] = _build_inline_repair_plan(result)
        # 尽力重写一次失败报告；若仍失败，至少 stdout JSON 会暴露不可交付原因。
        _write_quality_report(delivery, result)
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description="终检一键门禁 final_gate")
    ap.add_argument("--delivery", required=True, help="交付目录")
    ap.add_argument("--skill-root", default=None)
    ap.add_argument("--min", type=int, default=8000, dest="min_chars")
    ap.add_argument("--max", type=int, default=30000, dest="max_chars")
    ap.add_argument("--json", action="store_true")
    ap.add_argument(
        "--strict",
        action="store_true",
        help="超高质量交付：仅 overall=PASS 可交；WARN/FAIL 均不合格，exit 1",
    )
    ap.add_argument(
        "--no-soft",
        action="store_true",
        help="跳过 deai/degeneration/flavor（仅结构调试；与 --strict 同用=不合格）",
    )
    ap.add_argument("--audit-profile", default=None, help="审核画像：auto/generic_short/social_evidence_miniapp/...")
    ap.add_argument("--genre", default=None, help="题材/频向覆盖")
    ap.add_argument("--platform", default=None, help="平台覆盖：fanqie/miniapp/zhihu/generic")
    args = ap.parse_args()

    skill_root = _find_skill_root(args.skill_root)
    delivery = Path(args.delivery).expanduser()
    result = run_final_gate(
        delivery=delivery,
        skill_root=skill_root,
        no_soft=args.no_soft,
        strict=args.strict,
        min_chars=args.min_chars,
        max_chars=args.max_chars,
        audit_profile=args.audit_profile,
        genre=args.genre,
        platform=args.platform,
    )

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        flag = "可交付" if result.get("deliverable") else "不可交付"
        print(
            f"[{result['overall']}] final_gate  {flag}  "
            f"standard={result.get('quality_standard')}  actions={result['action_count']}"
        )
        for name, step in (result.get("steps") or {}).items():
            print(f"  - {name}: {step.get('verdict')}")
        if result["actions"]:
            print("  行动清单：")
            for a in result["actions"][:40]:
                print(f"  • {a}")
        report_json = result.get("quality_report") or ""
        report_md = str(Path(report_json).with_suffix(".md")) if report_json else ""
        print(f"  报告：{report_md or result.get('delivery')}")
        if not result.get("deliverable"):
            print("  → 请修改后重跑，直至 deliverable=true / overall=PASS")

    # strict 或不可交付时，FAIL 退出 1
    if args.strict and not result.get("deliverable"):
        sys.exit(1)
    if args.strict and result["overall"] == "FAIL":
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
