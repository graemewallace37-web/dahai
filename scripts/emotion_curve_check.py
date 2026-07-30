#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""emotion_curve_check.py — 情绪曲线确定性检查。

同时检查 `小节大纲.md` 的每节「情绪：」字段和 `正文.md` 的情绪信号，
防止全篇平铺、全节重复、结尾没有释放/余韵。stdlib-only。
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
    import delivery_check
    import review_check
    import profile_resolver
    from utils_cjk import split_sections
except Exception as exc:  # pragma: no cover
    delivery_check = None  # type: ignore
    review_check = None  # type: ignore
    split_sections = None  # type: ignore
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None

EMOTION_GROUPS: Dict[str, Tuple[str, ...]] = {
    'shock': ('震惊', '错愕', '愣住', '哗然', '当场', '没想到', '居然', '竟'),
    'humiliation': ('羞辱', '嘲笑', '讥笑', '看笑话', '难堪', '不公', '委屈', '脸色'),
    'anger': ('愤怒', '怒', '冷怒', '气', '恨', '咬牙', '逼', '压迫'),
    'counterattack': ('反击', '反杀', '揭穿', '拆穿', '亮出', '翻出', '公开', '报警', '起诉'),
    'satisfaction': ('爽', '解气', '痛快', '报应', '赔偿', '跪下', '互咬', '签字'),
    'release': ('释放', '释然', '余韵', '离开', '不回头', '新生活', '换锁', '清算', '安静'),
}
PHASE_ORDER = ['shock', 'humiliation', 'anger', 'counterattack', 'satisfaction', 'release']
OUTLINE_EMOTION_RE = re.compile(r'(?m)^\s*情绪\s*[:：]\s*(.+?)\s*$')


def _read(path: Path) -> str:
    return path.read_text(encoding='utf-8', errors='replace')


def _normalize_emotion(text: str) -> List[str]:
    found: List[str] = []
    blob = text or ''
    for key, words in EMOTION_GROUPS.items():
        if any(w in blob for w in words):
            found.append(key)
    return found


def _outline_curve(outline_text: str) -> List[Dict[str, Any]]:
    if delivery_check is None:
        return []
    curve: List[Dict[str, Any]] = []
    for num, block in delivery_check._split_outline_sections(outline_text or ''):
        m = OUTLINE_EMOTION_RE.search(block)
        raw = m.group(1).strip().strip('。') if m else ''
        curve.append({'section': num, 'raw': raw, 'phases': _normalize_emotion(raw)})
    return curve


def _body_curve(body_text: str) -> List[Dict[str, Any]]:
    if split_sections is None:
        return []
    curve: List[Dict[str, Any]] = []
    for num, text in split_sections(body_text or ''):
        phases = _normalize_emotion(text)
        curve.append({'section': num, 'phases': phases, 'has_signal': bool(phases)})
    return curve


def _unique_nonempty(values: Iterable[str]) -> List[str]:
    out: List[str] = []
    for value in values:
        v = (value or '').strip()
        if v and v not in out:
            out.append(v)
    return out


def _phase_presence(curve: List[Dict[str, Any]], keys: Iterable[str], span: str) -> bool:
    if not curve:
        return False
    n = len(curve)
    if span == 'early':
        rows = curve[:max(1, min(2, n // 3 or 1))]
    elif span == 'late':
        rows = curve[max(0, n - 1):]
    else:
        start = max(1, min(2, n // 3 or 1))
        end = max(start + 1, int(n * 0.75))
        rows = curve[start:end]
    keyset = set(keys)
    return any(keyset.intersection(row.get('phases') or []) for row in rows)


def check_emotion_curve(
    setting_text: str,
    outline_text: str,
    body_text: str,
    audit_context: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    if IMPORT_ERROR is not None or delivery_check is None or review_check is None or split_sections is None:
        return {
            'verdict': 'ERR',
            'platform': 'generic',
            'outline_curve': [],
            'body_curve': [],
            'flat_sections': [],
            'missing_phases': ['import_error'],
            'actions': [f'依赖导入失败：{IMPORT_ERROR}'],
            'action_count': 1,
        }

    contract = delivery_check._extract_platform_contract(setting_text, outline_text, body_text)
    audit_context = audit_context or profile_resolver.resolve_audit_context(
        setting_text=setting_text,
        outline_text=outline_text,
        body_text=body_text,
        platform=contract.get('target_platform_raw') or contract.get('target_platform'),
    )
    platform = audit_context.get('platform_id') or review_check.normalize_platform(contract.get('target_platform_raw') or contract.get('target_platform'))
    social_strict = (audit_context.get('thresholds') or {}).get('emotion_curve') == 'humiliation_counterattack_release'
    outline = _outline_curve(outline_text)
    body = _body_curve(body_text)
    actions: List[str] = []
    missing: List[str] = []
    flat_sections: List[int] = []

    if not outline:
        missing.append('outline_sections')
        actions.append('小节大纲.md 未检测到 ###N. 节标记，无法检查情绪曲线')
    outline_raws = [row.get('raw') or '' for row in outline]
    if outline and any(not raw for raw in outline_raws):
        bad = [str(row['section']) for row in outline if not row.get('raw')]
        missing.append('outline_emotion_fields')
        actions.append(f'小节大纲.md 部分小节缺少「情绪：」字段：第 {"、".join(bad)} 节')
    unique_raw = _unique_nonempty(outline_raws)
    if outline and len(unique_raw) <= 1:
        missing.append('outline_flat')
        actions.append('小节大纲.md 情绪字段几乎全重复，缺少开局/中段/后段转向')

    for row in body:
        if not row.get('has_signal'):
            flat_sections.append(int(row['section']))
    if body and len(flat_sections) >= max(2, len(body) // 3 + 1):
        missing.append('body_flat_sections')
        actions.append(f'正文多节缺少可识别情绪推进信号：第 {"、".join(map(str, flat_sections[:8]))} 节')

    early_ok = _phase_presence(outline, ('shock', 'humiliation', 'anger'), 'early') or _phase_presence(body, ('shock', 'humiliation', 'anger'), 'early')
    middle_ok = _phase_presence(outline, ('anger', 'counterattack'), 'middle') or _phase_presence(body, ('anger', 'counterattack'), 'middle')
    late_ok = _phase_presence(outline, ('satisfaction', 'release'), 'late') or _phase_presence(body, ('satisfaction', 'release'), 'late')

    if not early_ok:
        missing.append('early_impact')
        actions.append('前段缺少冲击/羞辱/愤怒情绪信号，开局情绪抓力不足')
    if not middle_ok:
        missing.append('middle_turn')
        actions.append('中段缺少冷怒/反击情绪转向，压迫到反击的曲线不清')
    if not late_ok:
        missing.append('late_release')
        actions.append('后段缺少爽感释放/余韵信号，结尾情绪落点不足')

    outline_phase_seq = [phase for row in outline for phase in (row.get('phases') or [])]
    body_phase_seq = [phase for row in body for phase in (row.get('phases') or [])]
    all_phase_count = len(set(outline_phase_seq + body_phase_seq))
    if all_phase_count < 3:
        missing.append('phase_variety')
        actions.append(f'情绪类型过少（{all_phase_count}<3），建议形成「冲击/羞辱 → 冷怒/反击 → 爽感/余韵」三段')

    blocking = {'outline_sections', 'outline_flat', 'early_impact', 'middle_turn', 'late_release', 'phase_variety'}
    if social_strict and any(m in blocking for m in missing):
        verdict = 'FAIL'
    elif missing:
        verdict = 'WARN'
    else:
        verdict = 'PASS'

    return {
        'verdict': verdict,
        'platform': platform,
        'profile_id': audit_context.get('profile_id'),
        'hardness': (audit_context.get('hardness') or {}).get('emotion_curve_check', 'advisory'),
        'outline_curve': outline,
        'body_curve': body,
        'flat_sections': flat_sections,
        'missing_phases': missing,
        'actions': actions,
        'action_count': len(actions),
        'details': {
            'outline_unique_emotions': unique_raw,
            'phase_count': all_phase_count,
            'early_ok': early_ok,
            'middle_ok': middle_ok,
            'late_ok': late_ok,
        },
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
    result = check_emotion_curve(setting, outline, body, audit_context=audit_context)
    result['delivery'] = str(delivery)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description='检查大纲与正文情绪曲线是否递进')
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
        print(f"[{result['verdict']}] emotion_curve_check delivery={result.get('delivery')}")
        for action in result.get('actions') or []:
            print(f"  • {action}")
    if args.strict and result.get('verdict') != 'PASS' and (result.get('verdict') == 'ERR' or result.get('hardness') == 'hard'):
        sys.exit(1)


if __name__ == '__main__':
    main()
