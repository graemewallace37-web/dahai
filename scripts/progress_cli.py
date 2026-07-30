#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""轻量写作进度状态机 —— 防跳步、可续写。

状态文件：交付目录/progress.json

命令：
  init --delivery DIR [--chapters N] [--tags t1,t2] [--target-chars N]
       # chapters/tags 默认可从 用户选题.json 自动读取（禁止无脑固定 12）
  set-phase / claim-chapter / complete-chapter / set-retrieve
  status / final-state

用法：
  python3 progress_cli.py init --delivery ./交付
  python3 progress_cli.py init --delivery ./交付 --chapters 14 --tags 婚恋,证据 --target-chars 14000
  python3 progress_cli.py claim-chapter --delivery ./交付 --chapter 1
  python3 progress_cli.py complete-chapter --delivery ./交付 --chapter 1 --chars 920
  python3 progress_cli.py status --delivery ./交付 --json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

PHASES = ("init", "market", "retrieve", "outline", "writing", "gate", "done")
HARD_CHAPTERS_MIN = 10
HARD_CHAPTERS_MAX = 30


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _path(delivery: Path) -> Path:
    return delivery / "progress.json"


def load_state(delivery: Path) -> Dict[str, Any]:
    p = _path(delivery)
    if not p.is_file():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"error": "progress.json 损坏", "raw": True}


def save_state(delivery: Path, state: Dict[str, Any]) -> None:
    delivery.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = _now()
    _path(delivery).write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def load_selection(delivery: Path) -> Dict[str, Any]:
    """从 用户选题.json 读取章数/标签/目标字数。"""
    p = delivery / "用户选题.json"
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}
    plan = data.get("plan") if isinstance(data.get("plan"), dict) else {}
    chapters = data.get("chapters") or plan.get("chapters")
    target = data.get("target_chars") or plan.get("target_chars")
    tags = data.get("tags") or plan.get("tags") or []
    return {
        "chapters": int(chapters) if chapters is not None else None,
        "target_chars": int(target) if target is not None else None,
        "tags": list(tags) if isinstance(tags, list) else [],
        "type": data.get("type") or "",
    }


def cmd_init(
    delivery: Path,
    chapters: Optional[int],
    tags: List[str],
    target_chars: Optional[int],
) -> Dict[str, Any]:
    sel = load_selection(delivery)
    # 优先级：CLI 显式 > 用户选题.json > 最低 10 章（禁止默认 12）
    if chapters is None:
        chapters = sel.get("chapters")
    if chapters is None:
        chapters = HARD_CHAPTERS_MIN
    chapters = max(HARD_CHAPTERS_MIN, min(HARD_CHAPTERS_MAX, int(chapters)))

    if not tags:
        tags = list(sel.get("tags") or [])
    if target_chars is None:
        target_chars = sel.get("target_chars")

    state = {
        "version": 1,
        "phase": "init",
        "planned_chapters": chapters,
        "target_chars": target_chars,
        "tags": tags,
        "retrieve_names": [],
        "current_chapter": 0,
        "completed_chapters": [],
        "chapter_meta": {},
        "selection_type": sel.get("type") or "",
        "created_at": _now(),
        "init_source": "用户选题.json" if sel.get("chapters") and chapters == sel.get("chapters") else "cli_or_default",
    }
    save_state(delivery, state)
    return state


def cmd_set_phase(delivery: Path, phase: str) -> Dict[str, Any]:
    if phase not in PHASES:
        raise SystemExit(f"非法 phase: {phase}，可选 {PHASES}")
    state = load_state(delivery)
    if not state or state.get("raw"):
        raise SystemExit("请先 progress_cli init")
    state["phase"] = phase
    save_state(delivery, state)
    return state


def cmd_set_retrieve(delivery: Path, names: List[str]) -> Dict[str, Any]:
    state = load_state(delivery)
    if not state or state.get("raw"):
        raise SystemExit("请先 progress_cli init")
    clean = [n if n.endswith("_副本") else f"{n}_副本" for n in names if n.strip()]
    state["retrieve_names"] = clean
    state["phase"] = "retrieve" if state.get("phase") == "init" else state.get("phase")
    save_state(delivery, state)
    return state


def cmd_claim(delivery: Path, chapter: int) -> Dict[str, Any]:
    state = load_state(delivery)
    if not state or state.get("raw"):
        raise SystemExit("请先 progress_cli init")
    # 若选题更新了章数，优先同步
    sel = load_selection(delivery)
    if sel.get("chapters"):
        state["planned_chapters"] = int(sel["chapters"])
    if sel.get("target_chars") is not None:
        state["target_chars"] = int(sel["target_chars"])
    planned = int(state.get("planned_chapters") or HARD_CHAPTERS_MIN)
    if chapter < 1 or chapter > planned:
        raise SystemExit(f"章号越界：{chapter}（计划 {planned}，见 用户选题.json / progress.json）")
    state["current_chapter"] = chapter
    state["phase"] = "writing"
    state.setdefault("chapter_meta", {})
    state["chapter_meta"][str(chapter)] = {
        **(state["chapter_meta"].get(str(chapter)) or {}),
        "status": "in_progress",
        "claimed_at": _now(),
    }
    save_state(delivery, state)
    return state


def cmd_complete(delivery: Path, chapter: int, chars: Optional[int]) -> Dict[str, Any]:
    state = load_state(delivery)
    if not state or state.get("raw"):
        raise SystemExit("请先 progress_cli init")
    planned = int(state.get("planned_chapters") or HARD_CHAPTERS_MIN)
    if chapter < 1 or chapter > planned:
        raise SystemExit(f"章号越界：{chapter}（计划 {planned}）")
    if chars is not None and (chars < 800 or chars > 1400):
        raise SystemExit(f"单章字数 {chars} 超出 800–1400（含标点口径建议）")
    completed = list(state.get("completed_chapters") or [])
    if chapter not in completed:
        completed.append(chapter)
    completed = sorted(set(completed))
    state["completed_chapters"] = completed
    state.setdefault("chapter_meta", {})
    state["chapter_meta"][str(chapter)] = {
        **(state["chapter_meta"].get(str(chapter)) or {}),
        "status": "done",
        "chars": chars,
        "completed_at": _now(),
    }
    if len(completed) >= planned:
        state["phase"] = "gate"
        state["current_chapter"] = 0
    else:
        state["phase"] = "writing"
        nxt = chapter + 1
        while nxt in completed and nxt <= planned:
            nxt += 1
        state["current_chapter"] = nxt if nxt <= planned else 0
    save_state(delivery, state)
    return state


def cmd_status(delivery: Path) -> Dict[str, Any]:
    state = load_state(delivery)
    if not state:
        return {"exists": False, "hint": "progress_cli init --delivery ...（可先 market_recommend --select）"}
    # 与选题同步提示
    sel = load_selection(delivery)
    planned = int(state.get("planned_chapters") or 0)
    done = state.get("completed_chapters") or []
    state_out = dict(state)
    state_out["exists"] = True
    state_out["progress"] = f"{len(done)}/{planned}"
    state_out["next_chapter"] = state.get("current_chapter")
    if sel.get("chapters") and int(sel["chapters"]) != planned:
        state_out["warn"] = (
            f"用户选题 chapters={sel['chapters']} 与 progress planned_chapters={planned} 不一致，"
            f"请 re-init 或 claim 时会自动同步选题章数"
        )
    return state_out


def evaluate_final_state(state: Dict[str, Any], selection: Dict[str, Any]) -> Dict[str, Any]:
    """纯计算 final-state；不修改 progress.json、不写磁盘。"""
    st = dict(state or {})
    sel = dict(selection or {})
    if sel.get("chapters"):
        planned = int(sel["chapters"])
    else:
        planned = int(st.get("planned_chapters") or HARD_CHAPTERS_MIN)
    done = set(st.get("completed_chapters") or [])
    missing = [i for i in range(1, planned + 1) if i not in done]
    has_retrieve = bool(st.get("retrieve_names"))
    has_selection = bool(sel.get("chapters") or sel.get("type") or sel.get("tags"))
    ok = (not missing) and (has_retrieve or has_selection)
    return {
        "ready_for_gate": ok,
        "missing_chapters": missing,
        "retrieve_names": st.get("retrieve_names") or [],
        "has_retrieve": has_retrieve,
        "has_selection": has_selection,
        "phase": "done" if ok else st.get("phase"),
        "progress": f"{len(done)}/{planned}",
        "planned_chapters": planned,
        "target_chars": st.get("target_chars") or sel.get("target_chars"),
    }


def cmd_final(delivery: Path) -> Dict[str, Any]:
    state = load_state(delivery)
    if not state or state.get("raw"):
        raise SystemExit("请先 progress_cli init")
    sel = load_selection(delivery)
    result = evaluate_final_state(state, sel)
    if result.get("ready_for_gate"):
        state["planned_chapters"] = result["planned_chapters"]
        state["target_chars"] = result.get("target_chars")
        state["phase"] = "done"
        save_state(delivery, state)
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description="写作进度状态机 progress_cli")
    # 公共 --json：始终输出 JSON；挂到各子命令避免 agent 传参报 unrecognized
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "--json",
        action="store_true",
        help="输出 JSON（默认即 JSON；兼容 agent 统一传参）",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser(
        "init", parents=[parent], help="初始化；章数默认同步 用户选题.json"
    )
    p_init.add_argument("--delivery", required=True)
    p_init.add_argument("--chapters", type=int, default=None, help="省略则读选题 plan，再否则 10")
    p_init.add_argument("--tags", default="", help="逗号分隔；省略则读选题")
    p_init.add_argument("--target-chars", type=int, default=None, help="目标总字数（CJK）")

    p_phase = sub.add_parser("set-phase", parents=[parent])
    p_phase.add_argument("--delivery", required=True)
    p_phase.add_argument("--phase", required=True, choices=PHASES)

    p_ret = sub.add_parser("set-retrieve", parents=[parent])
    p_ret.add_argument("--delivery", required=True)
    p_ret.add_argument("--names", required=True, help="逗号分隔 *_副本")

    p_claim = sub.add_parser("claim-chapter", parents=[parent])
    p_claim.add_argument("--delivery", required=True)
    p_claim.add_argument("--chapter", type=int, required=True)

    p_done = sub.add_parser("complete-chapter", parents=[parent])
    p_done.add_argument("--delivery", required=True)
    p_done.add_argument("--chapter", type=int, required=True)
    p_done.add_argument("--chars", type=int, default=None)

    p_st = sub.add_parser("status", parents=[parent])
    p_st.add_argument("--delivery", required=True)

    p_fin = sub.add_parser("final-state", parents=[parent])
    p_fin.add_argument("--delivery", required=True)

    args = ap.parse_args()
    delivery = Path(args.delivery).expanduser()

    if args.cmd == "init":
        tags = [t.strip() for t in args.tags.replace("，", ",").split(",") if t.strip()]
        result = cmd_init(delivery, args.chapters, tags, args.target_chars)
    elif args.cmd == "set-phase":
        result = cmd_set_phase(delivery, args.phase)
    elif args.cmd == "set-retrieve":
        names = [t.strip() for t in args.names.replace("，", ",").split(",") if t.strip()]
        result = cmd_set_retrieve(delivery, names)
    elif args.cmd == "claim-chapter":
        result = cmd_claim(delivery, args.chapter)
    elif args.cmd == "complete-chapter":
        result = cmd_complete(delivery, args.chapter, args.chars)
    elif args.cmd == "status":
        result = cmd_status(delivery)
    elif args.cmd == "final-state":
        result = cmd_final(delivery)
    else:
        raise SystemExit("unknown cmd")

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
