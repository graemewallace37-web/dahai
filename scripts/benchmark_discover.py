#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""benchmark_discover.py — 主动主对标发现编排层。

复用 chaiku_retrieve.retrieve() 做确定性检索，并把第一名解释为 A 主对标候选、
其余解释为辅助对标角色。该脚本不进入 final_gate hard；最终真实绑定仍由
process_guard 校验过程检查点 selected_names 与设定.md A 主对标。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

try:
    import chaiku_retrieve
except Exception as exc:  # pragma: no cover
    chaiku_retrieve = None  # type: ignore
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None


ROLE_HINTS = (
    "A 主对标：优先拆结构、开头承诺、证据阶梯与爽点兑现。",
    "B 结构对标：看中段升级、节尾翻页与反派互咬。",
    "C 语气对标：看叙述密度、对话压迫和余韵收束。",
    "D 题材补充：只取可迁移机制，不照搬人物与桥段。",
)


def _find_skill_root(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    return DEFAULT_ROOT


def _split_tags(values: List[str]) -> List[str]:
    tags: List[str] = []
    for value in values:
        tags.extend([x.strip() for x in re.split(r"[,，、\s]+", value or "") if x.strip()])
    return tags


def discover(
    skill_root: Path,
    tags: List[str],
    top: int = 8,
    source: str = "builtin",
    local_source: str | None = None,
) -> Dict[str, Any]:
    """返回主/辅对标候选与写作使用提示。"""
    if IMPORT_ERROR is not None or chaiku_retrieve is None:
        return {
            "verdict": "ERR",
            "tags": tags,
            "selected_names": [],
            "primary_benchmark": None,
            "secondary_benchmarks": [],
            "benchmark_roles": [],
            "usage_hint": "chaiku_retrieve 导入失败，无法主动发现主对标。",
            "retrieve_result": {},
            "actions": [f"依赖导入失败：{IMPORT_ERROR}"],
        }

    result = chaiku_retrieve.retrieve(
        skill_root,
        tags,
        top=max(1, top),
        diversity=True,
        source=source,
        local_source=Path(local_source) if local_source else None,
    )
    selected = result.get("selected") or []
    selected_names = result.get("selected_names") or []
    primary = selected[0] if selected else None
    secondary = selected[1:]
    roles = []
    for idx, item in enumerate(selected):
        role = ROLE_HINTS[idx] if idx < len(ROLE_HINTS) else ROLE_HINTS[-1]
        roles.append({
            "name": item.get("name"),
            "title": item.get("title"),
            "genre": item.get("genre"),
            "path": item.get("path"),
            "role": role,
            "reasons": item.get("reasons") or [],
        })

    actions: List[str] = []
    if not selected_names:
        actions.append("未检索到对标候选：请换更具体标签，或检查对标来源路径/内置索引。")
    else:
        prefix = "local://" if result.get("source_mode") == "local" else "chaiku/"
        suffix = "/" if result.get("source_mode") == "local" else "/"
        actions.append(
            f"建议把 {prefix}{selected_names[0]}{suffix} 写入设定.md「### A 主对标」，并把完整 JSON 粘贴进过程检查点.md。"
        )
    if len(selected_names) >= 2:
        actions.append("B/C 对标只取结构、语气或卡点功能，禁止复制桥段。")

    return {
        "verdict": "PASS" if selected_names else "WARN",
        "tags": tags,
        "selected_names": selected_names,
        "primary_benchmark": primary,
        "secondary_benchmarks": secondary,
        "benchmark_roles": roles,
        "usage_hint": "写作前先定 A 主对标；过程检查点保留 retrieve_result，设定.md A 主对标必须来自 selected_names。",
        "source_mode": result.get("source_mode") or source,
        "retrieve_result": result,
        "actions": actions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="主动发现 chaiku A/B/C 对标候选")
    parser.add_argument("--skill-root", default=None, help="skill 根目录")
    parser.add_argument("--tags", nargs="+", required=True, help="检索标签，支持逗号/空格分隔")
    parser.add_argument("--top", type=int, default=8, help="候选数量")
    parser.add_argument("--source", choices=["builtin", "local"], default="builtin", help="对标来源")
    parser.add_argument("--local-source", default=None, help="本地拆文档文件或目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="无候选时 exit 1")
    args = parser.parse_args()

    tags = _split_tags(args.tags)
    try:
        result = discover(
            _find_skill_root(args.skill_root),
            tags,
            args.top,
            source=args.source,
            local_source=args.local_source,
        )
    except Exception as exc:
        result = {
            "verdict": "ERR",
            "tags": tags,
            "selected_names": [],
            "source_mode": args.source,
            "primary_benchmark": None,
            "secondary_benchmarks": [],
            "benchmark_roles": [],
            "usage_hint": "对标发现失败。",
            "retrieve_result": {},
            "actions": [str(exc)],
        }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] benchmark_discover tags={tags}")
        primary = result.get("primary_benchmark") or {}
        if primary:
            print(f"  A 主对标候选：{primary.get('name')} score={primary.get('score')}")
        for role in result.get("benchmark_roles") or []:
            print(f"  - {role.get('name')}: {role.get('role')}")
        for action in result.get("actions") or []:
            print(f"  • {action}")
    if args.strict and result.get("verdict") != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
