#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""过程守卫 —— 拦截偷懒缩水与幻觉引用（DeepSeek 等弱执行模型专用门禁）。

检查项（默认任一失败 => verdict FAIL）：
  1. 正文 ###N. 节数 >= min_chapters（默认 10）
  2. 每节字数在 [section_min, section_max]（默认 800–1400，含标点）
  3. 全文字数在 [min_chars, max_chars]（默认 8000–30000，CJK 口径）
  4. 正文无缩水/占位/大纲腔话术
  5. 逐章至少 3 句对话引号（防纯说明文灌水）
  6. 逐章句末宜有断钩信号（？！… 或短句动作，过软则 FAIL）
  7. 设定.md 含 ## 资料库引用 + A 主对标
  8. chaiku/*_副本 与 sample_*.md 路径真实存在
  9. 过程检查点存在；原文摘录须能在引用目录的原文中检索到（防假摘录）
  10. 设定与检查点 chaiku 引用须有交集
  11. 过程检查点须含 chaiku_retrieve 检索结果；A 主对标须命中 selected_names
  12. 正文宜有证据媒介词（手机/微信/照片等，过少 FAIL）
  13. 章内机械复读 → FAIL
  14. 若有 用户选题.json / progress.json：正文章数必须 = plan 章数；
      全文 CJK 须在目标字数约 85%–115%（防 plan 大、正文少写）

用法：
  python3 process_guard.py --delivery ./交付目录/ --skill-root /path/to/skill --json
  python3 process_guard.py --delivery ./交付目录/ --strict   # FAIL 时 exit 1
  python3 process_guard.py --body 正文.md --setting 设定.md --checkpoint 过程检查点.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from utils_cjk import count_chars, count_chars_with_punct, split_sections  # noqa: E402
import benchmark_sources  # noqa: E402
try:
    import profile_resolver  # noqa: E402
except Exception:  # pragma: no cover
    profile_resolver = None  # type: ignore

CHAIKU_PATH_RE = re.compile(
    r"(?:references/)?chaiku/([^/\s`\"'<>]+_副本)"
)
LOCAL_PATH_RE = re.compile(r"local://([^/\s`\"'<>]+_副本)/?")
SAMPLE_PATH_RE = re.compile(r"(?:assets/)?(sample_[^\s`\"'<>]+\.md)")
REF_HEADER_RE = re.compile(r"^##\s*资料库引用\s*$", re.MULTILINE)
REF_A_RE = re.compile(r"^###\s*A\s*主对标\s*$", re.MULTILINE)
QUOTE_EXTRACT_RE = re.compile(r"[「\"“]([^」\"”]{8,100})[」\"”]")
DIALOGUE_RE = re.compile(r"[「\"“][^」\"”]{2,}[」\"”]")
OUTLINE_SECTION_RE = re.compile(r"^###\s*(\d+)\.", re.MULTILINE)

# 偷懒缩水话术（正文）
LAZY_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"因[为]?篇幅|篇幅有限|篇幅所限|字数有限|字数不够|字数所限"), "篇幅/字数推脱"),
    (re.compile(r"此处略|下文略|下略|从略|略去|略写|一笔带过|简单带过"), "略写缩水"),
    (re.compile(r"不[再必]?赘述|不必细说|不多赘述"), "赘述推脱"),
    (re.compile(r"按下不表|此处不表|余下不表|不表\s"), "不表缩水"),
    (re.compile(r"待写|未完待续|TODO|placeholder|占位符"), "占位未写"),
    (re.compile(r"后面章节会|后续再写|以后再补|下章再写|后文再[写补]"), "推后不写"),
    (re.compile(r"时间关系只写|只写到这里|先写到这里结束|精简版正文|精华章节"), "主动缩水"),
    (re.compile(r"作为(一个)?(AI|人工智能)|我无法继续|无法生成"), "元信息/拒绝"),
    (re.compile(r"……{2,}|\.{6,}"), "省略号灌水"),
    # 大纲腔漏进正文
    (re.compile(r"(本节|本章)(功能|目标|任务|情绪|字数)"), "大纲腔漏进正文"),
    (re.compile(r"字数目标\s*[:：]|目标字数\s*[:：]|情节点\s*[:：]|细纲\s*[:：]"), "工程字段漏进正文"),
    (re.compile(r"^[\s]*[-*•]\s*(功能|钩子|反转|爽点|字数)\s*[:：]", re.M), "列表大纲体正文"),
    # AI 作文腔（正文硬拦）
    (re.compile(r"心中涌起|心底泛起|心头一震|心中一凛|心下了然"), "AI心理套句"),
    (re.compile(r"眼中闪过一丝|嘴角勾起一抹|一丝不易察觉"), "AI表情套句"),
    (re.compile(r"空气仿佛凝固|时间仿佛静止|命运的齿轮"), "AI升华套句"),
    (re.compile(r"总而言之|综上所述|在这一刻，?他(突然)?明白"), "AI总结腔"),
]

# 章末过软（整节结尾）
SOFT_ENDING_RE = re.compile(
    r"(就这样吧|日子还长|一切都会好起来|平静地生活|幸福地生活下去|"
    r"明天又是新的一天|我们重新开始吧|终于解脱了[。！]?$|"
    r"故事到这里就结束了|本章完|未完待续)\s*$"
)

HOOK_END_RE = re.compile(r"[？\?！!]|(手机|门|消息|电话|忽然|突然|却|竟).{0,12}$")

CHECKPOINT_MARKERS = [
    "需求标签",
    "资料库引用摘录",
    "分章计划",
    "逐章完成",
]

# 证据媒介（防空口对线）
EVIDENCE_WORDS = (
    "手机", "微信", "聊天", "短信", "录音", "录像", "视频", "照片", "截图",
    "礼簿", "账本", "流水", "转账", "合同", "协议", "记录仪", "监控",
    "证据", "文件", "邮件", "弹幕", "心声", "系统",
)

MIN_DIALOGUE_PER_SECTION = 3
MIN_EVIDENCE_HITS = 3


def _read(path: Optional[Path]) -> str:
    if path is None or not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def _find_skill_root(explicit: Optional[str]) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    return HERE.parent


def extract_chaiku_names(text: str) -> Set[str]:
    return set(CHAIKU_PATH_RE.findall(text))


def extract_local_names(text: str) -> Set[str]:
    return set(LOCAL_PATH_RE.findall(text or ""))


def extract_benchmark_names(text: str) -> Dict[str, Set[str]]:
    return {"builtin": extract_chaiku_names(text or ""), "local": extract_local_names(text or "")}


def load_chaiku_corpus(skill_root: Path, name: str) -> str:
    """拼接某篇 chaiku 下原文+拆文报告，供摘录核验。"""
    p = skill_root / "references" / "chaiku" / name
    if not p.is_dir():
        return ""
    chunks: List[str] = []
    for rel in ("拆文报告.md", "写作手法.md", "文风.md", "情节节点.md"):
        f = p / rel
        if f.is_file():
            chunks.append(_read(f))
    yuan = p / "原文"
    if yuan.is_dir():
        for f in sorted(yuan.rglob("*")):
            if f.is_file() and f.suffix.lower() in {".txt", ".md"}:
                chunks.append(_read(f))
    # 也扫根下 txt
    for f in p.glob("*.txt"):
        chunks.append(_read(f))
    return "\n".join(chunks)


def normalize_for_search(s: str) -> str:
    return re.sub(r"\s+", "", s)


def check_lazy_phrases(text: str) -> List[str]:
    hits = []
    body_lines = [ln for ln in text.splitlines() if not ln.startswith("#")]
    blob = "\n".join(body_lines)
    for pat, label in LAZY_PATTERNS:
        m = pat.search(blob)
        if m:
            hits.append(f"{label}：…{m.group(0)[:24]}…")
    return hits


def check_section_quality(num: int, content: str) -> List[str]:
    """逐章质量：对话、断钩、非复读灌水。"""
    acts: List[str] = []
    dialogues = DIALOGUE_RE.findall(content)
    if len(dialogues) < MIN_DIALOGUE_PER_SECTION:
        acts.append(
            f"第 {num} 节对话不足（{len(dialogues)}<{MIN_DIALOGUE_PER_SECTION}；"
            f"禁止说明文灌水，至少 {MIN_DIALOGUE_PER_SECTION} 句对白）"
        )
    # 末 80 字断钩
    tail = content.strip()[-80:] if content.strip() else ""
    if SOFT_ENDING_RE.search(tail):
        acts.append(f"第 {num} 节章末过软（禁止平稳收尾；需悬念/反转钩）")
    elif not HOOK_END_RE.search(tail) and "…" not in tail and "..." not in tail:
        # 若末尾完全没有疑问/惊叹/突变词，偏软警告升级为 FAIL（弱模型爱软收）
        if re.search(r"[。．]\s*$", tail) and not re.search(
            r"(门|手机|消息|声|眼|手|忽然|却|可|偏偏)", tail
        ):
            acts.append(
                f"第 {num} 节章末缺少断钩信号（请以悬念句/突变动作收尾，勿平稳结束）"
            )
    # 单字或极短循环灌水：「他他他」类
    if re.search(r"(.)\1{9,}", content):
        acts.append(f"第 {num} 节存在异常重复字符灌水")
    # 段落过少（几乎一块）
    paras = [p for p in re.split(r"\n+", content.strip()) if p.strip()]
    if len(paras) < 3:
        acts.append(f"第 {num} 节段落过少（<{3}），疑似整块糊字")
    # 长片断机械复读（同句复制灌水；阈值保守，避免误杀正常排比）
    norm = normalize_for_search(content)
    if len(norm) >= 160:
        window = 32
        seen: Dict[str, int] = {}
        for i in range(0, len(norm) - window + 1, 10):
            gram = norm[i : i + window]
            seen[gram] = seen.get(gram, 0) + 1
        # 同 32 字片断出现 ≥8 次才硬拦（真人排比通常远低于此）
        bad = [g for g, c in seen.items() if c >= 8]
        if bad:
            acts.append(
                f"第 {num} 节存在高度复读片段（32字片断重复≥8次），疑似灌水"
            )
    return acts


def _iter_retrieve_json_objects(text: str) -> List[Dict[str, Any]]:
    objects: List[Dict[str, Any]] = []
    if not text:
        return objects
    for m in re.finditer(r"```(?:json)?\s*([\s\S]*?)```", text, re.I):
        blob = m.group(1).strip()
        if "selected" not in blob and "selected_names" not in blob:
            continue
        for candidate in (blob, blob[blob.find("{") : blob.rfind("}") + 1] if "{" in blob and "}" in blob else ""):
            if not candidate:
                continue
            try:
                data = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict):
                objects.append(data)
                break
    for m in re.finditer(r"\{[\s\S]*?\"selected_names\"\s*:\s*\[[\s\S]*?\][\s\S]*?\}", text):
        blob = m.group(0)
        try:
            data = json.loads(blob)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            objects.append(data)
    return objects


def extract_retrieve_items(text: str) -> Dict[str, Dict[str, Any]]:
    """从过程检查点 JSON 的 selected 列表提取条目，local 依赖这里的 abs_path。"""
    items: Dict[str, Dict[str, Any]] = {}
    for data in _iter_retrieve_json_objects(text or ""):
        for item in data.get("selected") or []:
            if isinstance(item, dict):
                n = item.get("name") or ""
                if isinstance(n, str) and n.endswith("_副本"):
                    items[n] = item
    return items


def extract_retrieve_names(text: str) -> Set[str]:
    """从过程检查点提取 chaiku_retrieve 的 selected_names（仅 JSON / 明文列表，不含 A 摘录路径）。"""
    names: Set[str] = set()
    if not text:
        return names

    for data in _iter_retrieve_json_objects(text):
        for n in data.get("selected_names") or []:
            if isinstance(n, str) and n.endswith("_副本"):
                names.add(n)
        for item in data.get("selected") or []:
            if isinstance(item, dict):
                n = item.get("name") or ""
                if isinstance(n, str) and n.endswith("_副本"):
                    names.add(n)
            elif isinstance(item, str) and item.endswith("_副本"):
                names.add(item)

    m = re.search(r"selected_names\s*[:：]\s*([^\n]+)", text)
    if m:
        for part in re.split(r"[,，、\s]+", m.group(1)):
            part = part.strip().strip("`\"'")
            if part.endswith("_副本"):
                names.add(part)
    return names


def check_evidence_density(text: str) -> List[str]:
    hits = sum(text.count(w) for w in EVIDENCE_WORDS)
    if hits < MIN_EVIDENCE_HITS:
        return [
            f"正文证据媒介词过少（命中 {hits}<{MIN_EVIDENCE_HITS}；"
            f"请写手机/微信/照片/录音/礼簿/流水等可验证物件，禁止空口对线）"
        ]
    return []


def load_writing_plan(delivery: Optional[Path]) -> Dict[str, Any]:
    """从交付目录读取选题体量计划。

    优先 用户选题.json，其次 progress.json。
    返回 {chapters, target_chars, source}；无计划返回 {}。
    """
    if delivery is None or not delivery.is_dir():
        return {}
    # 1) 用户选题.json
    sel = delivery / "用户选题.json"
    if sel.is_file():
        try:
            data = json.loads(sel.read_text(encoding="utf-8"))
            plan = data.get("plan") if isinstance(data.get("plan"), dict) else {}
            chapters = data.get("chapters") or plan.get("chapters")
            target = data.get("target_chars") or plan.get("target_chars")
            if chapters is not None:
                return {
                    "chapters": int(chapters),
                    "target_chars": int(target) if target is not None else None,
                    "source": "用户选题.json",
                    "raw_keys": sorted(data.keys())[:12],
                }
        except Exception:
            pass
    # 2) progress.json
    prog = delivery / "progress.json"
    if prog.is_file():
        try:
            data = json.loads(prog.read_text(encoding="utf-8"))
            chapters = data.get("planned_chapters")
            target = data.get("target_chars")
            mc = data.get("market_choice") if isinstance(data.get("market_choice"), dict) else {}
            if chapters is None and mc:
                chapters = mc.get("chapters") or (mc.get("plan") or {}).get("chapters")
            if target is None and mc:
                target = mc.get("target_chars") or (mc.get("plan") or {}).get("target_chars")
            if chapters is not None:
                return {
                    "chapters": int(chapters),
                    "target_chars": int(target) if target is not None else None,
                    "source": "progress.json",
                }
        except Exception:
            pass
    return {}


def check_outline_alignment(
    outline: str,
    body_section_count: int,
    plan: Dict[str, Any],
) -> Tuple[List[str], Dict[str, Any]]:
    """检查小节大纲节数与正文/plan 对齐。"""
    acts: List[str] = []
    nums = [int(n) for n in OUTLINE_SECTION_RE.findall(outline or "")]
    info: Dict[str, Any] = {"section_count": len(nums), "section_nums": nums}
    if not outline.strip():
        info["missing"] = True
        return acts, info
    if not nums:
        acts.append("小节大纲.md 未检测到 ###N. 节标记，无法核对正文体量")
        return acts, info
    expected = list(range(1, len(nums) + 1))
    if nums != expected:
        acts.append(
            f"小节大纲节号不连续或不从 1 起：实际 {nums[:24]}{'…' if len(nums) > 24 else ''}"
        )
    if body_section_count and len(nums) != body_section_count:
        acts.append(
            f"小节大纲节数 {len(nums)} ≠ 正文章数 {body_section_count}（大纲/正文必须一一对应）"
        )
    if plan and plan.get("chapters") is not None:
        pc = int(plan["chapters"])
        if len(nums) != pc:
            acts.append(
                f"小节大纲节数 {len(nums)} ≠ 选题计划 {pc} 章（来源 {plan.get('source') or 'plan'}）"
            )
    return acts, info


def check_key_props_callback(setting: str, body: str) -> List[str]:
    """关键物件应至少有一个在正文回扣；抽取失败则不误伤。"""
    m = re.search(r"^##\s*关键物件\s*$", setting or "", re.MULTILINE)
    if not m:
        return []
    rest = setting[m.end():]
    m2 = re.search(r"\n##\s+\S", rest)
    block = rest[:m2.start()] if m2 else rest
    props: List[str] = []
    for line in block.splitlines():
        s = line.strip().lstrip("-*•0123456789.、 ")
        if not s or "：" not in s:
            continue
        name = s.split("：", 1)[0].strip("`《》“”\" ")
        if 1 < len(name) <= 12 and len(re.findall(r"[一-鿿]", name)) >= 2:
            props.append(name)
    props = props[:6]
    if not props:
        return []
    hits = [p for p in props if p in body]
    if hits:
        return []
    return [f"正文未回扣设定.md ## 关键物件（候选：{'、'.join(props)}；至少让核心证据/物件进正文）"]


def check_plan_alignment(
    section_count: int,
    chars_cjk: int,
    plan: Dict[str, Any],
    hard_min_chars: int,
    hard_max_chars: int,
) -> List[str]:
    """正文必须对齐选题 plan：章数一致 + 总字数贴近目标（**CJK 口径**）。

    target_chars 与 wordcount 全篇一致；单章 800–1400 为含标点口径。
    """
    acts: List[str] = []
    if not plan:
        return acts
    pc = plan.get("chapters")
    src = plan.get("source") or "plan"
    if pc is not None:
        pc = int(pc)
        if section_count < pc:
            acts.append(
                f"正文章数 {section_count} < 选题计划 {pc} 章（来源 {src}；"
                f"禁止 plan 大、正文少写交差，须写满 {pc} 章）"
            )
        elif section_count > pc:
            acts.append(
                f"正文章数 {section_count} > 选题计划 {pc} 章（来源 {src}；"
                f"请与写作体量计划一致，勿擅自加章）"
            )
    tc = plan.get("target_chars")
    if tc is not None:
        tc = int(tc)
        lo = max(hard_min_chars, int(tc * 0.85))
        hi = min(hard_max_chars, int(tc * 1.15))
        # 若目标本身贴近硬界，放宽到硬界
        if tc <= hard_min_chars:
            lo = hard_min_chars
        if tc >= hard_max_chars:
            hi = hard_max_chars
        if chars_cjk < lo:
            acts.append(
                f"全文字数 {chars_cjk} 低于选题目标 {tc} 的约 85%（阈值 {lo}，CJK 口径；"
                f"来源 {src}）。请按 plan 写满，勿缩水"
            )
        elif chars_cjk > hi:
            acts.append(
                f"全文字数 {chars_cjk} 高于选题目标 {tc} 的约 115%（阈值 {hi}，CJK 口径；"
                f"来源 {src}）。请收敛到体量计划"
            )
    return acts


def check_body(
    text: str,
    min_chapters: int,
    section_min: int,
    section_max: int,
    min_chars: int,
    max_chars: int,
    plan: Optional[Dict[str, Any]] = None,
    audit_context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[str], Dict[str, Any]]:
    actions: List[str] = []
    audit_context = audit_context or {}
    social_strict = (audit_context.get("profile_id") == "social_evidence_miniapp")
    sections = split_sections(text)
    # 有 plan 时 min_chapters 至少为 plan 章数
    effective_min = min_chapters
    if plan and plan.get("chapters") is not None:
        effective_min = max(min_chapters, int(plan["chapters"]))
    info: Dict[str, Any] = {
        "section_count": len(sections),
        "chars_cjk": count_chars(text),
        "sections": [],
        "plan": plan or {},
        "effective_min_chapters": effective_min,
    }
    if len(sections) < effective_min and not (plan and plan.get("chapters")):
        actions.append(
            f"章数不足：检测到 {len(sections)} 节，至少 {effective_min} 节"
            f"（禁止偷懒缩章；章数应按目标总字数规划，且 ≥{min_chapters}）"
        )
    if not sections:
        actions.append("正文无 ###N. 节标记")

    # 节号必须连续 ###1. ###2. … ###N.
    nums = [int(n) for n, _ in sections]
    expected = list(range(1, len(nums) + 1))
    if nums and nums != expected:
        actions.append(
            f"节号不连续或不从 1 起：实际 {nums[:24]}{'…' if len(nums) > 24 else ''}，"
            f"须为 ###1. … ###{len(nums)}. 连续编号（禁止跳号/乱序）"
        )
    info["section_nums"] = nums

    # 章数硬上限（无 plan 时 30；有 plan 时不得超过 plan）
    hard_max_ch = int(plan["chapters"]) if plan and plan.get("chapters") is not None else 30
    if len(sections) > hard_max_ch and not (plan and plan.get("chapters")):
        if len(sections) > 30:
            actions.append(
                f"章数过多：{len(sections)} > 30（规划上限；请先定总字数再反推合理章数）"
            )

    for num, content in sections:
        c = count_chars_with_punct(content)
        st = "OK"
        if c < section_min:
            st = "SHORT"
            actions.append(f"第 {num} 节偏短 {c} 字（需 {section_min}-{section_max}，含标点口径）")
        elif c > section_max:
            st = "LONG"
            actions.append(f"第 {num} 节偏长 {c} 字（需 {section_min}-{section_max}，含标点口径）")
        for a in check_section_quality(num, content):
            if not social_strict and ("对话不足" in a or "章末缺少断钩信号" in a):
                continue
            actions.append(a)
            st = "FAIL" if st == "OK" else st
        info["sections"].append({"num": num, "count": c, "status": st})

    total = info["chars_cjk"]
    info["chars_cjk"] = total
    # 节级合计（含标点）— 仅诊断，不单独硬 FAIL
    punct_sum = sum(s["count"] for s in info["sections"])
    info["chars_punct_sum"] = punct_sum
    if sections:
        info["avg_section_punct"] = int(round(punct_sum / len(sections)))

    if total < min_chars:
        actions.append(f"全文字数偏短：{total} < {min_chars}（CJK 口径，平台计费）")
    if total > max_chars:
        actions.append(f"全文字数偏长：{total} > {max_chars}（CJK 口径，平台计费）")
    for h in check_lazy_phrases(text):
        actions.append(f"缩水/占位/大纲腔：{h}")

    if social_strict:
        for e in check_evidence_density(text):
            actions.append(e)

    # 选题 plan 对齐（章数精确 + 字数带；目标字数为 CJK）
    if plan:
        actions.extend(
            check_plan_alignment(
                len(sections), total, plan, min_chars, max_chars
            )
        )

    # 相邻章高重复（复制粘贴偷懒）
    for i in range(len(sections) - 1):
        a = normalize_for_search(sections[i][1])
        b = normalize_for_search(sections[i + 1][1])
        if len(a) > 200 and len(b) > 200:
            # 取 a 中一段 40 字看是否在 b
            chunk = a[50:90]
            if len(chunk) >= 30 and chunk in b:
                actions.append(
                    f"第 {sections[i][0]}–{sections[i+1][0]} 节疑似复制粘贴重复段"
                )
    return actions, info


def check_setting_and_paths(
    setting: str,
    skill_root: Path,
) -> Tuple[List[str], Dict[str, Any]]:
    actions: List[str] = []
    info: Dict[str, Any] = {
        "chaiku_refs": [],
        "local_refs": [],
        "benchmark_refs": [],
        "missing_chaiku": [],
        "samples": [],
        "missing_samples": [],
    }
    if not setting.strip():
        actions.append("缺少设定.md 内容")
        return actions, info
    if not REF_HEADER_RE.search(setting):
        actions.append("设定.md 缺少 ## 资料库引用")
    if not REF_A_RE.search(setting):
        actions.append("设定.md 缺少 ### A 主对标")
    names = extract_chaiku_names(setting)
    local_names = extract_local_names(setting)
    if not names and not local_names:
        actions.append("资料库引用中无任何 chaiku/…_副本 或 local://…_副本/ 路径（禁止空引用/假引用）")
    chaiku_root = skill_root / "references" / "chaiku"
    for name in sorted(names):
        p = chaiku_root / name
        info["chaiku_refs"].append(name)
        info["benchmark_refs"].append(name)
        if not p.is_dir():
            info["missing_chaiku"].append(name)
            actions.append(
                f"幻觉引用：chaiku/{name} 在 skill 内不存在"
                f"（请 ls references/chaiku 后改用真实目录名）"
            )
        else:
            if not (p / "拆文报告.md").is_file() and not (p / "原文").is_dir():
                actions.append(f"引用目录不完整：{name} 缺 拆文报告.md/原文")
    for name in sorted(local_names):
        info["local_refs"].append(name)
        info["benchmark_refs"].append(name)
    samples = SAMPLE_PATH_RE.findall(setting)
    info["samples"] = samples
    assets = skill_root / "assets"
    for s in samples:
        if not (assets / s).is_file() and not (assets / Path(s).name).is_file():
            info["missing_samples"].append(s)
            actions.append(f"幻觉样稿：assets/{s} 不存在")
    return actions, info


def _is_path_like_quote(q: str) -> bool:
    if "_副本" in q or "chaiku/" in q or "references/" in q:
        return True
    if re.search(r"\.(md|txt|json)\b", q):
        return True
    if re.match(r"^(已读|用处|路径|测|name|path|score|tags|selected)", q):
        return True
    return False


def verify_excerpts(
    text: str,
    skill_root: Path,
    chaiku_names: Set[str],
    selected_items: Optional[Dict[str, Dict[str, Any]]] = None,
    local_names: Optional[Set[str]] = None,
) -> List[str]:
    """检查点/设定中的引号摘录须在引用原文中可检索。"""
    actions: List[str] = []
    # 优先只核验「原文摘录」后的引号，避免 JSON selected_names 误伤
    focus = text
    m = re.search(r"原文摘录[^\n]*", text)
    if m:
        # 取摘录标记附近段落
        focus = text[m.start() : m.start() + 800]
        # 若还有更多「原文摘录」块，合并
        chunks = [text[mm.start() : mm.start() + 400] for mm in re.finditer(r"原文摘录", text)]
        if chunks:
            focus = "\n".join(chunks)
    quotes = QUOTE_EXTRACT_RE.findall(focus)
    if not quotes:
        quotes = QUOTE_EXTRACT_RE.findall(text)
    # 过滤太像说明/路径/JSON 字段的摘录
    real_quotes = []
    for q in quotes:
        if _is_path_like_quote(q):
            continue
        if len(re.findall(r"[\u4e00-\u9fff]", q)) < 8:
            continue
        real_quotes.append(q)
    if not real_quotes:
        actions.append("无有效中文原文摘录（≥8汉字，须从对标原文/拆文复制）")
        return actions

    local_names = local_names or set()
    all_names = set(chaiku_names) | set(local_names)
    if not all_names:
        actions.append("无法核验摘录：未绑定任何 chaiku 或 local 对标路径")
        return actions

    selected_items = selected_items or {}
    corpora: Dict[str, str] = {}
    for n in chaiku_names:
        corpora[n] = normalize_for_search(load_chaiku_corpus(skill_root, n))
    for n in local_names:
        item = selected_items.get(n) or {}
        if item.get("source_type") != "local":
            actions.append(f"本地对标 {n} 缺少 source_type=local 的 selected 记录")
            continue
        raw_path = item.get("abs_path") or item.get("path")
        if not raw_path:
            actions.append(f"本地对标 {n} 缺少 abs_path，无法核验摘录")
            continue
        p = Path(str(raw_path)).expanduser()
        if not p.exists():
            actions.append(f"本地对标 {n} 路径不存在：{p}")
            continue
        corpus = benchmark_sources.load_local_corpus(p)
        if count_chars(corpus) < 300:
            actions.append(f"本地对标 {n} 可读文本过少（<300 字），无法作为 A 主对标")
        corpora[n] = normalize_for_search(corpus)
    ok = 0
    for q in real_quotes[:8]:
        nq = normalize_for_search(q)
        if len(nq) < 8:
            continue
        hit = any(nq in corp for corp in corpora.values() if corp)
        if hit:
            ok += 1
        else:
            actions.append(
                f"假摘录/幻觉摘录：在引用对标语料中找不到「{q[:24]}…」"
            )
    if ok == 0 and real_quotes:
        actions.append("全部摘录均未命中引用原文（禁止编造金句）")
    return actions


def check_checkpoint(
    text: str,
    skill_root: Path,
    plan_chapters: Optional[int] = None,
) -> Tuple[List[str], Dict[str, Any]]:
    actions: List[str] = []
    info: Dict[str, Any] = {"markers_ok": [], "markers_missing": [], "chaiku_in_cp": [], "local_in_cp": []}
    if not text.strip():
        actions.append(
            "缺少 过程检查点.md（反偷懒强制文件，见 anti_lazy_hallucination.md）"
        )
        return actions, info
    for m in CHECKPOINT_MARKERS:
        if m in text:
            info["markers_ok"].append(m)
        else:
            info["markers_missing"].append(m)
            actions.append(f"过程检查点缺少章节/字段：{m}")
    if not re.search(r"[「\"“][^」\"”]{8,}[」\"”]", text):
        actions.append("过程检查点缺少原文摘录（≥8字引号摘录，防假读）")
    names = extract_chaiku_names(text)
    local_names = extract_local_names(text)
    selected_items = extract_retrieve_items(text)
    info["chaiku_in_cp"] = sorted(names)
    info["local_in_cp"] = sorted(local_names)
    info["selected_items"] = sorted(selected_items)
    if not names and not local_names:
        actions.append("过程检查点未写真实 chaiku/…_副本 或 local://…_副本/ 路径")
    else:
        chaiku_root = skill_root / "references" / "chaiku"
        for name in names:
            if not (chaiku_root / name).is_dir():
                actions.append(f"检查点幻觉路径：chaiku/{name} 不存在")
        for name in local_names:
            item = selected_items.get(name) or {}
            raw_path = item.get("abs_path") or item.get("path")
            if item.get("source_type") != "local" or not raw_path:
                actions.append(f"检查点本地路径缺少 selected 绑定：{name} 需 source_type=local 且含 abs_path")
            elif not Path(str(raw_path)).expanduser().exists():
                actions.append(f"检查点本地路径不存在：{raw_path}")
    if "已读" not in text and "原文摘录" not in text:
        actions.append("过程检查点未声明已读/原文摘录")
    # 摘录真伪
    actions.extend(verify_excerpts(text, skill_root, names, selected_items=selected_items, local_names=local_names))
    # 分章计划行数（有 plan 时须 ≥ plan 章数）
    need_plan = max(10, int(plan_chapters or 10))
    plan_lines = re.findall(r"^\|\s*\d+", text, re.M)
    plan_lines2 = re.findall(r"第\s*\d+\s*章", text)
    if len(plan_lines) < need_plan and len(set(plan_lines2)) < need_plan:
        actions.append(
            f"分章计划不足 {need_plan} 章（过程检查点须按目标字数/选题 plan 列满，"
            f"当前表行约 {max(len(plan_lines), len(set(plan_lines2)))}）"
        )
    # 确定性检索结果
    retrieved = extract_retrieve_names(text)
    info["retrieved_names"] = sorted(retrieved)
    if not retrieved:
        actions.append(
            "过程检查点缺少 chaiku_retrieve 检索结果"
            "（请运行 scripts/chaiku_retrieve.py --tags … --json 并粘贴完整 JSON）"
        )
    return actions, info


def check_progress_continuity(
    delivery: Optional[Path],
    body_section_count: int,
    plan: Dict[str, Any],
) -> Tuple[List[str], Dict[str, Any]]:
    """只读检查 progress.json 连续性；不存在不误伤。"""
    actions: List[str] = []
    info: Dict[str, Any] = {"exists": False}
    if delivery is None or not delivery.is_dir():
        return actions, info
    progress_path = delivery / "progress.json"
    if not progress_path.is_file():
        info["missing"] = True
        return actions, info
    try:
        from progress_cli import evaluate_final_state, load_selection
        state = json.loads(progress_path.read_text(encoding="utf-8"))
        selection = load_selection(delivery)
        final_state = evaluate_final_state(state, selection)
    except Exception as exc:
        return [f"progress.json 无法解析或评估：{exc}"], {"exists": True, "error": str(exc)}

    info = {"exists": True, "final_state": final_state}
    planned = int(final_state.get("planned_chapters") or state.get("planned_chapters") or 0)
    completed = sorted(set(int(x) for x in (state.get("completed_chapters") or []) if str(x).isdigit()))
    missing = final_state.get("missing_chapters") or []
    info.update({"planned_chapters": planned, "completed_chapters": completed, "missing_chapters": missing})

    if plan and plan.get("chapters") is not None and planned != int(plan["chapters"]):
        actions.append(
            f"progress.json planned_chapters={planned} ≠ 选题计划 {int(plan['chapters'])} 章"
        )
    if body_section_count and planned and body_section_count != planned:
        actions.append(f"progress.json 计划 {planned} 章 ≠ 正文章数 {body_section_count}")
    if missing:
        actions.append(f"progress.json 未完成章节：{missing}（存在进度文件时必须写满才能终检）")
    if not final_state.get("has_retrieve") and not final_state.get("has_selection"):
        actions.append("progress.json 未绑定 retrieve_names，且无 用户选题.json 兜底")

    meta = state.get("chapter_meta") if isinstance(state.get("chapter_meta"), dict) else {}
    bad_meta = []
    for i in range(1, planned + 1):
        item = meta.get(str(i)) or {}
        if item and item.get("status") != "done":
            bad_meta.append(i)
    if bad_meta:
        actions.append(f"progress.json chapter_meta 未标记 done：{bad_meta}")
    return actions, info


def _table_rows(block: str) -> List[List[str]]:
    rows: List[List[str]] = []
    for line in (block or "").splitlines():
        s = line.strip()
        if not s.startswith("|") or "---" in s:
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if cells:
            rows.append(cells)
    return rows


def check_foreshadowing_continuity(
    setting: str,
    outline: str,
    checkpoint: str,
    body: str,
) -> Tuple[List[str], Dict[str, Any]]:
    """保守检查结构化伏笔表：只认 open/closed 明确状态。"""
    actions: List[str] = []
    info: Dict[str, Any] = {"checked": False, "items": []}
    text = checkpoint or ""
    if "伏笔追踪表" not in text and "状态" not in text:
        return actions, info
    info["checked"] = True
    for cells in _table_rows(text):
        if len(cells) < 6 or cells[0] in ("伏笔", "---"):
            continue
        name, first, question, chapter, callback, status = cells[:6]
        status_norm = status.strip().lower()
        item = {"name": name, "chapter": chapter, "callback": callback, "status": status_norm}
        info["items"].append(item)
        if status_norm == "open":
            actions.append(f"伏笔仍为 open：{name}（终稿必须关闭或删除该伏笔）")
        elif status_norm == "closed":
            needles = [x for x in (name, callback) if x and x not in ("-", "无", "已回收")]
            if needles and not any(n in body for n in needles):
                actions.append(f"closed 伏笔正文未回扣：{name}（回收句/关键词未在正文出现）")
    return actions, info


def check_retrieve_binding(
    setting_names: Set[str],
    retrieved: Set[str],
) -> List[str]:
    """A 主对标必须命中检索结果（防固定 2–3 篇假检索）。"""
    acts: List[str] = []
    if not retrieved:
        return acts
    if not setting_names:
        acts.append("设定无对标引用，无法与检索结果绑定")
        return acts
    inter = setting_names & retrieved
    if not inter:
        acts.append(
            "设定 A 主对标未命中 chaiku_retrieve.selected_names"
            f"（设定={sorted(setting_names)[:5]}；"
            f"检索={sorted(retrieved)[:8]}…；请改引用或重跑检索）"
        )
    return acts


def run_guard(
    body: str,
    setting: str,
    checkpoint: str,
    skill_root: Path,
    require_checkpoint: bool,
    min_chapters: int,
    section_min: int,
    section_max: int,
    min_chars: int,
    max_chars: int,
    plan: Optional[Dict[str, Any]] = None,
    outline: str = "",
    delivery: Optional[Path] = None,
    audit_profile: Optional[str] = None,
    genre: Optional[str] = None,
    platform: Optional[str] = None,
) -> Dict[str, Any]:
    actions: List[str] = []
    details: Dict[str, Any] = {}
    plan = plan or {}
    audit_context = profile_resolver.resolve_audit_context(
        delivery=delivery,
        skill_root=skill_root,
        audit_profile=audit_profile,
        genre=genre,
        platform=platform,
        setting_text=setting,
        outline_text=outline,
        body_text=body,
    ) if profile_resolver is not None else {"profile_id": "social_evidence_miniapp"}
    details["audit_context"] = {
        "profile_id": audit_context.get("profile_id"),
        "genre_id": audit_context.get("genre_id"),
        "platform_id": audit_context.get("platform_id"),
    }

    a1, d1 = check_body(
        body,
        min_chapters,
        section_min,
        section_max,
        min_chars,
        max_chars,
        plan=plan or None,
        audit_context=audit_context,
    )
    actions.extend(a1)
    details["body"] = d1

    a2, d2 = check_setting_and_paths(setting, skill_root)
    actions.extend(a2)
    details["setting"] = d2

    a_outline, d_outline = check_outline_alignment(
        outline,
        int(d1.get("section_count") or 0),
        plan,
    )
    actions.extend(a_outline)
    details["outline"] = d_outline

    actions.extend(check_key_props_callback(setting, body))

    a_progress, d_progress = check_progress_continuity(
        delivery,
        int(d1.get("section_count") or 0),
        plan,
    )
    actions.extend(a_progress)
    details["progress"] = d_progress

    a_foreshadow, d_foreshadow = check_foreshadowing_continuity(
        setting,
        outline,
        checkpoint,
        body,
    )
    actions.extend(a_foreshadow)
    details["foreshadowing"] = d_foreshadow

    plan_ch = int(plan["chapters"]) if plan.get("chapters") is not None else None
    if require_checkpoint:
        a3, d3 = check_checkpoint(checkpoint, skill_root, plan_chapters=plan_ch)
        actions.extend(a3)
        details["checkpoint"] = d3
    else:
        details["checkpoint"] = {"skipped": True}

    set_names = set(d2.get("benchmark_refs") or d2.get("chaiku_refs") or [])
    cp_names = set((details.get("checkpoint") or {}).get("chaiku_in_cp") or []) | set((details.get("checkpoint") or {}).get("local_in_cp") or [])
    if set_names and cp_names and not (set_names & cp_names):
        actions.append(
            "设定.md 与 过程检查点.md 的对标引用无交集（可能前后编造不一致）"
        )

    retrieved = set((details.get("checkpoint") or {}).get("retrieved_names") or [])
    if require_checkpoint:
        actions.extend(check_retrieve_binding(set_names, retrieved))
    details["retrieve_binding"] = {
        "setting": sorted(set_names),
        "retrieved": sorted(retrieved),
        "intersection": sorted(set_names & retrieved),
    }
    details["writing_plan"] = plan

    # 设定里的摘录也核验（若有）
    if set_names and setting:
        selected_items = extract_retrieve_items(checkpoint or "")
        local_set = set(d2.get("local_refs") or [])
        builtin_set = set(d2.get("chaiku_refs") or [])
        for a in verify_excerpts(setting, skill_root, builtin_set, selected_items=selected_items, local_names=local_set):
            if a not in actions:
                # 设定可能无摘录，仅当有引号时
                if "假摘录" in a or "全部摘录" in a:
                    actions.append("设定.md " + a)

    verdict = "FAIL" if actions else "PASS"
    return {
        "verdict": verdict,
        "actions": actions,
        "details": details,
        "skill_root": str(skill_root),
        "action_count": len(actions),
        "writing_plan": plan,
    }



def main() -> None:
    ap = argparse.ArgumentParser(description="过程守卫：反偷懒缩水 + 反幻觉引用")
    ap.add_argument("--body", help="正文.md 路径")
    ap.add_argument("--setting", help="设定.md 路径")
    ap.add_argument("--checkpoint", help="过程检查点.md 路径")
    ap.add_argument("--outline", help="小节大纲.md 路径")
    ap.add_argument("--delivery", help="交付目录（自动找 正文/设定/小节大纲/过程检查点）")
    ap.add_argument("--skill-root", default=None, help="skill 根目录（含 references/chaiku）")
    ap.add_argument("--no-checkpoint", action="store_true", help="不强制过程检查点")
    ap.add_argument("--min-chapters", type=int, default=10)
    ap.add_argument("--section-min", type=int, default=800)
    ap.add_argument("--section-max", type=int, default=1400)
    ap.add_argument("--min", type=int, default=8000, dest="min_chars")
    ap.add_argument("--max", type=int, default=30000, dest="max_chars")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--audit-profile", default=None, help="审核画像：auto/generic_short/social_evidence_miniapp/...")
    ap.add_argument("--genre", default=None, help="题材/频向覆盖")
    ap.add_argument("--platform", default=None, help="平台覆盖：fanqie/miniapp/zhihu/generic")
    ap.add_argument(
        "--strict",
        action="store_true",
        help="verdict=FAIL 时 exit 1（默认 advisory exit 0）",
    )
    args = ap.parse_args()

    skill_root = _find_skill_root(args.skill_root)
    body_p = setting_p = cp_p = outline_p = None
    delivery_dir: Optional[Path] = None
    if args.delivery:
        d = Path(args.delivery)
        delivery_dir = d
        body_p = d / "正文.md"
        setting_p = d / "设定.md"
        cp_p = d / "过程检查点.md"
        outline_p = d / "小节大纲.md"
    else:
        body_p = Path(args.body) if args.body else None
        setting_p = Path(args.setting) if args.setting else None
        cp_p = Path(args.checkpoint) if args.checkpoint else None
        outline_p = Path(args.outline) if args.outline else None

    if body_p is None or not body_p.is_file():
        err = {
            "verdict": "FAIL",
            "actions": ["必须提供 --body 或 --delivery/正文.md"],
            "details": {},
        }
        print(json.dumps(err, ensure_ascii=False, indent=2) if args.json else "[FAIL] 缺少正文")
        if args.strict:
            sys.exit(1)
        sys.exit(0)

    body = _read(body_p)
    setting = _read(setting_p) if setting_p else ""
    checkpoint = _read(cp_p) if cp_p else ""
    outline = _read(outline_p) if outline_p else ""
    plan = load_writing_plan(delivery_dir)

    result = run_guard(
        body=body,
        setting=setting,
        checkpoint=checkpoint,
        skill_root=skill_root,
        require_checkpoint=not args.no_checkpoint,
        min_chapters=args.min_chapters,
        section_min=args.section_min,
        section_max=args.section_max,
        min_chars=args.min_chars,
        max_chars=args.max_chars,
        plan=plan,
        outline=outline,
        delivery=delivery_dir,
        audit_profile=args.audit_profile,
        genre=args.genre,
        platform=args.platform,
    )
    result["files"] = {
        "body": str(body_p) if body_p else None,
        "setting": str(setting_p) if setting_p else None,
        "outline": str(outline_p) if outline_p else None,
        "checkpoint": str(cp_p) if cp_p else None,
        "delivery": str(delivery_dir) if delivery_dir else None,
    }


    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] process_guard  actions={result.get('action_count', 0)}")
        print(f"  skill_root: {result['skill_root']}")
        d = result["details"].get("body", {})
        print(f"  章节数: {d.get('section_count')} | 全文CJK: {d.get('chars_cjk')}")
        if result["actions"]:
            print("  行动清单：")
            for a in result["actions"][:40]:
                print(f"  • {a}")
            if len(result["actions"]) > 40:
                print(f"  … 另有 {len(result['actions']) - 40} 条")
        else:
            print("  全部过程门禁通过。")

    if args.strict and result.get("verdict") == "FAIL":
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()

