#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""evidence_ladder_check.py — 证据 / 反转阶梯确定性检查。

检查早段亮证据、中段升级、后段公开反杀与书面清算；同时核对
`设定.md` 的关键物件是否在正文兑现。stdlib-only，不做语义生成。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

try:
    import profile_resolver
    from utils_cjk import split_sections
except Exception as exc:  # pragma: no cover
    split_sections = None  # type: ignore
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None

EVIDENCE_GROUPS: Dict[str, Tuple[str, ...]] = {
    'chat_record': ('聊天记录', '微信', '短信', '聊天', '通话记录'),
    'ledger': ('礼簿', '账册', '账本', '流水', '银行流水'),
    'transfer': ('转账', '收款', '付款', '汇款', '账户'),
    'image_video': ('照片', '截图', '视频', '录像', '监控'),
    'audio': ('录音', '通话录音', '语音'),
    'document': ('合同', '协议', '病历', '报告', '凭证', '票据', '收据', '文件'),
}
PUBLIC_REVERSAL_WORDS = ('当众', '公开', '婚礼', '婚宴', '台上', '全场', '众人面前', '亲戚面前', '会议', '发布会', '大屏')
WRITTEN_SETTLEMENT_WORDS = ('协议', '离婚', '报警', '立案', '起诉', '传票', '解除', '合同', '退婚', '签字', '公证', '保全', '冻结', '赔偿', '清算')
CONFLICT_WORDS = ('跑了', '出轨', '背叛', '退婚', '捉奸', '小三', '外室', '逼', '跪', '抢', '偷', '转移')
GENERIC_ANCHOR_WORDS = (
    '证据', '线索', '手机', '照片', '录音', '文件', '系统', '弹幕', '读心', '提示', '任务',
    '能力', '规则', '禁忌', '怪谈', '红绳', '香', '纸人', '信物', '身份', '名字', '档案',
    '钥匙', '戒指', '项链', '合同', '协议', '梦', '记忆', '前世'
)
TENSION_WORDS = ('不对劲', '奇怪', '危险', '秘密', '冲突', '逼', '抢', '逃', '死', '骗', '威胁', '失踪', '重生', '系统', '禁忌')
KEY_PROP_LINE_RE = re.compile(r'(?m)^\s*[-*•]\s*([^：:\n]{2,18})\s*[:：]')


def _read(path: Path) -> str:
    return path.read_text(encoding='utf-8', errors='replace')


def _contains_any(text: str, words: Iterable[str]) -> bool:
    return any(w in (text or '') for w in words)


def _section_hits(sections: List[Tuple[int, str]]) -> List[Dict[str, Any]]:
    hits: List[Dict[str, Any]] = []
    for num, text in sections:
        types = []
        words = []
        for key, group_words in EVIDENCE_GROUPS.items():
            found = [w for w in group_words if w in text]
            if found:
                types.append(key)
                words.extend(found[:3])
        hits.append({
            'section': num,
            'evidence_types': types,
            'evidence_words': sorted(set(words)),
            'has_evidence': bool(types),
            'has_conflict': _contains_any(text, CONFLICT_WORDS),
            'has_public_reversal': _contains_any(text, PUBLIC_REVERSAL_WORDS),
            'has_written_settlement': _contains_any(text, WRITTEN_SETTLEMENT_WORDS),
        })
    return hits


def _extract_key_props(setting_text: str) -> List[str]:
    m = re.search(r'^##\s*关键物件\s*$', setting_text or '', re.M)
    if not m:
        return []
    rest = setting_text[m.end():]
    m2 = re.search(r'\n##\s+\S', rest)
    block = rest[:m2.start()] if m2 else rest
    props: List[str] = []
    for lm in KEY_PROP_LINE_RE.finditer(block):
        prop = lm.group(1).strip().strip('《》"“”「」')
        if prop and prop not in props:
            props.append(prop)
    return props[:8]


def _phase_ranges(count: int) -> Dict[str, List[int]]:
    nums = list(range(1, count + 1))
    if count <= 2:
        return {'early': nums[:1], 'middle': nums[1:2], 'late': nums[-1:]}
    early_end = max(1, min(2, count // 3 or 1))
    late_start = max(early_end + 1, int(count * 0.66) + 1)
    return {
        'early': nums[:early_end],
        'middle': nums[early_end:late_start - 1] or nums[early_end:early_end + 1],
        'late': nums[late_start - 1:] or nums[-1:],
    }


def check_evidence_ladder(
    setting_text: str,
    outline_text: str,
    body_text: str,
    audit_context: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    if IMPORT_ERROR is not None or split_sections is None:
        return {
            'verdict': 'ERR',
            'evidence_types': [],
            'section_hits': [],
            'ladder': {},
            'missing_steps': ['import_error'],
            'actions': [f'依赖导入失败：{IMPORT_ERROR}'],
            'action_count': 1,
        }

    audit_context = audit_context or profile_resolver.resolve_audit_context(
        setting_text=setting_text,
        outline_text=outline_text,
        body_text=body_text,
    )
    thresholds = audit_context.get('thresholds') or {}
    social_strict = bool(thresholds.get('early_evidence_required') or thresholds.get('public_reversal_required'))
    sections = split_sections(body_text or '')
    hits = _section_hits(sections)
    all_types = sorted({t for h in hits for t in h['evidence_types']})
    ranges = _phase_ranges(len(sections))

    def _phase_has(phase: str, field: str) -> bool:
        allowed = set(ranges.get(phase) or [])
        return any(h.get(field) and h['section'] in allowed for h in hits)

    early_evidence = _phase_has('early', 'has_evidence')
    middle_evidence = _phase_has('middle', 'has_evidence')
    late_evidence = _phase_has('late', 'has_evidence') or any(h.get('has_evidence') for h in hits[-2:])
    public_reversal = _phase_has('late', 'has_public_reversal') or any(h.get('has_public_reversal') for h in hits[-2:])
    written_settlement = _phase_has('late', 'has_written_settlement') or any(h.get('has_written_settlement') for h in hits[-2:])
    conflict_surface = any(h.get('has_conflict') for h in hits[:2]) or _contains_any(body_text[:800], CONFLICT_WORDS)

    props = _extract_key_props(setting_text)
    prop_hits = [p for p in props if p and p in (body_text or '')]
    missing_steps: List[str] = []
    actions: List[str] = []

    if not sections:
        missing_steps.append('body_sections')
        actions.append('正文.md 未检测到 ###N. 节标记，无法检查证据阶梯')
    if not conflict_surface:
        missing_steps.append('surface_conflict')
        actions.append('前 1-2 节缺少表层冲突信号，证据阶梯缺少起点')
    if not early_evidence:
        missing_steps.append('early_evidence')
        actions.append('前 1-2 节未出现可见证据（聊天记录/礼簿/转账/监控/截图等）')
    core_types = [t for t in all_types if t != 'document']
    if len(core_types) < 2:
        missing_steps.append('evidence_types')
        actions.append(f'全文核心证据类型不足（{len(core_types)}<2），需要至少两类证据递进')
    if len(sections) >= 4 and not middle_evidence:
        missing_steps.append('middle_upgrade')
        actions.append('中段未检测到新增或升级证据，冲突没有层层加码')
    if not late_evidence:
        missing_steps.append('late_callback')
        actions.append('后段未检测到证据回扣，结尾清算缺少证据支撑')
    if not public_reversal:
        missing_steps.append('public_reversal')
        actions.append('全文缺少公开反杀场景（当众/婚礼/会议/全场/大屏等）')
    if not written_settlement:
        missing_steps.append('written_settlement')
        actions.append('后段缺少书面清算动作（协议/签字/报警/起诉/赔偿/清算等）')
    if props and not prop_hits:
        missing_steps.append('key_props_callback')
        actions.append(f'设定.md 关键物件未在正文回扣：{props}')

    if not social_strict:
        anchor_words = tuple((audit_context.get('lexicons') or {}).get('anchor_terms') or GENERIC_ANCHOR_WORDS)
        anchor_hits = sorted({w for w in anchor_words if w and w in (body_text or '')})
        early_anchor = any(w in ''.join(text for _, text in sections[:2]) for w in anchor_words) if sections else False
        tension_ok = any(w in (body_text or '')[:1000] for w in TENSION_WORDS) or bool(anchor_hits)
        generic_missing: List[str] = []
        generic_actions: List[str] = []
        if not sections:
            generic_missing.append('body_sections')
            generic_actions.append('正文.md 未检测到 ###N. 节标记，无法检查关键锚点兑现')
        if not tension_ok:
            generic_missing.append('early_tension_or_anchor')
            generic_actions.append('前段缺少题材张力或关键锚点（线索/能力/规则/关系信物/身份标记等）')
        if props and not prop_hits:
            generic_missing.append('key_props_callback')
            generic_actions.append(f'设定.md 关键物件未在正文回扣：{props}')
        elif len(anchor_hits) == 0:
            generic_missing.append('anchor_terms')
            generic_actions.append('全文缺少可识别关键锚点：请让线索、能力、规则、关系信物或身份标记进入正文')
        verdict = 'FAIL' if 'body_sections' in generic_missing else ('WARN' if generic_missing else 'PASS')
        return {
            'verdict': verdict,
            'profile_id': audit_context.get('profile_id'),
            'hardness': (audit_context.get('hardness') or {}).get('evidence_ladder_check', 'advisory'),
            'evidence_types': all_types,
            'anchor_hits': anchor_hits,
            'section_hits': hits,
            'ladder': {
                'anchor_mode': 'generic_anchor_payoff',
                'early_anchor': early_anchor,
                'tension_ok': tension_ok,
                'key_props': props,
                'key_prop_hits': prop_hits,
                'phase_ranges': ranges,
            },
            'missing_steps': generic_missing,
            'actions': generic_actions,
            'action_count': len(generic_actions),
        }

    blocking = {'body_sections', 'early_evidence', 'evidence_types', 'public_reversal'}
    if any(step in blocking for step in missing_steps):
        verdict = 'FAIL'
    elif missing_steps:
        verdict = 'WARN'
    else:
        verdict = 'PASS'

    return {
        'verdict': verdict,
        'profile_id': audit_context.get('profile_id'),
        'hardness': (audit_context.get('hardness') or {}).get('evidence_ladder_check', 'hard'),
        'evidence_types': all_types,
        'section_hits': hits,
        'ladder': {
            'surface_conflict': conflict_surface,
            'early_evidence': early_evidence,
            'middle_upgrade': middle_evidence,
            'late_callback': late_evidence,
            'public_reversal': public_reversal,
            'written_settlement': written_settlement,
            'key_props': props,
            'key_prop_hits': prop_hits,
            'phase_ranges': ranges,
        },
        'missing_steps': missing_steps,
        'actions': actions,
        'action_count': len(actions),
    }


def check_delivery(
    delivery: Path,
    audit_profile: str | None = None,
    genre: str | None = None,
    platform: str | None = None,
) -> Dict[str, Any]:
    setting = _read(delivery / '设定.md') if (delivery / '设定.md').is_file() else ''
    outline = _read(delivery / '小节大纲.md') if (delivery / '小节大纲.md').is_file() else ''
    body = _read(delivery / '正文.md') if (delivery / '正文.md').is_file() else ''
    audit_context = profile_resolver.resolve_audit_context(
        delivery=delivery,
        audit_profile=audit_profile,
        genre=genre,
        platform=platform,
        setting_text=setting,
        outline_text=outline,
        body_text=body,
    )
    result = check_evidence_ladder(setting, outline, body, audit_context=audit_context)
    result['delivery'] = str(delivery)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description='检查证据/反转阶梯是否早中晚递进兑现')
    parser.add_argument('--delivery', required=True, help='交付目录')
    parser.add_argument('--json', action='store_true', help='输出 JSON')
    parser.add_argument('--strict', action='store_true', help='非 PASS 时 exit 1')
    parser.add_argument('--audit-profile', default=None, help='审核画像')
    parser.add_argument('--genre', default=None, help='题材/频向覆盖')
    parser.add_argument('--platform', default=None, help='平台覆盖')
    args = parser.parse_args()

    result = check_delivery(Path(args.delivery), args.audit_profile, args.genre, args.platform)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] evidence_ladder_check delivery={result.get('delivery')}")
        for action in result.get('actions') or []:
            print(f"  • {action}")
    if args.strict and result.get('verdict') != 'PASS' and (result.get('verdict') == 'ERR' or result.get('hardness') == 'hard'):
        sys.exit(1)


if __name__ == '__main__':
    main()
