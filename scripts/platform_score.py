#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""platform_score.py — 平台可投评分卡。

汇总开头、平台契约、付费点、证据阶梯、情绪曲线、节尾翻页与 plan 贴合，
输出 100 分评分卡。评分卡不替代 hard checks；blocking 仍来自具体检查。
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
    import emotion_curve_check
    import evidence_ladder_check
    import opening_check
    import paywall_check
    import reversal_integrity_check
    import review_check
    import compression_check
    import villain_karma_check
    import style_anchor_check
    import expectation_check
    import platform_fit_check
    import intro_blurb_check
    import profile_resolver
    from process_guard import load_writing_plan
    from utils_cjk import count_chars, split_sections
except Exception as exc:  # pragma: no cover
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None

PAGE_TURN_RE = re.compile(r'[？?！!]|手机|门|消息|电话|忽然|突然|却|竟|名单|证据|转账|录音|监控|弹出|跪下|报警')


def _read(path: Path) -> str:
    return path.read_text(encoding='utf-8', errors='replace')


def _score_item(key: str, title: str, max_score: int, score: int, verdict: str, actions: Iterable[str] = (), details: Dict[str, Any] | None = None) -> Dict[str, Any]:
    score = max(0, min(max_score, int(score)))
    return {
        'key': key,
        'title': title,
        'max_score': max_score,
        'score': score,
        'verdict': verdict,
        'actions': list(actions),
        'details': details or {},
    }


def _status_score(verdict: str, max_score: int, warn_ratio: float = 0.55, fail_ratio: float = 0.0) -> int:
    v = (verdict or '').upper()
    if v == 'PASS' or v == 'OK':
        return max_score
    if v == 'WARN':
        return int(max_score * warn_ratio)
    return int(max_score * fail_ratio)


def _hardness(audit_context: Dict[str, Any], key: str) -> str:
    return str((audit_context.get('hardness') or {}).get(key) or 'soft')


def _required(audit_context: Dict[str, Any], name: str, default: bool = False) -> bool:
    return bool((audit_context.get('thresholds') or {}).get(name, default))


def _weight(audit_context: Dict[str, Any], key: str, default: int) -> int:
    weights = audit_context.get('score_weights') or {}
    return int(weights.get(key, default))


def _soft_fail_ratio(audit_context: Dict[str, Any], key: str, ratio: float = 0.7) -> float:
    return 0.0 if _hardness(audit_context, key) == 'hard' else ratio


def _only_payment_contract_fail(pc: Dict[str, Any]) -> bool:
    acts = [str(a) for a in (pc.get('actions') or [])]
    if not acts:
        return False
    return all(('付费点' in a or '最后一节' in a) for a in acts)


SCORECARD_CHECK_KEYS = {
    'opening_retention': 'opening_check',
    'platform_contract': 'delivery_check',
    'paywall_delivery': 'paywall_check',
    'evidence_ladder': 'evidence_ladder_check',
    'reversal_integrity': 'reversal_integrity_check',
    'emotion_curve': 'emotion_curve_check',
    'page_turn_rubric': 'platform_score',
    'plan_fit': 'platform_score',
}


def _item_hardness(audit_context: Dict[str, Any], item: Dict[str, Any]) -> str:
    check_key = SCORECARD_CHECK_KEYS.get(str(item.get('key') or ''), 'platform_score')
    return _hardness(audit_context, check_key)


def _tail_score(body_text: str) -> Dict[str, Any]:
    sections = split_sections(body_text or '')
    if not sections:
        return {'score': 0, 'weak_sections': [], 'checked': 0, 'verdict': 'FAIL'}
    weak: List[int] = []
    checked = 0
    for num, content in sections[:-1]:
        tail = re.sub(r'\s+', '', content or '')[-100:]
        if not tail:
            continue
        checked += 1
        if not PAGE_TURN_RE.search(tail):
            weak.append(num)
    if checked == 0:
        return {'score': 5, 'weak_sections': [], 'checked': checked, 'verdict': 'PASS'}
    ratio = len(weak) / checked
    if ratio == 0:
        score, verdict = 10, 'PASS'
    elif ratio <= 0.25:
        score, verdict = 8, 'PASS'
    elif ratio <= 0.45:
        score, verdict = 5, 'WARN'
    else:
        score, verdict = 0, 'FAIL'
    return {'score': score, 'weak_sections': weak, 'checked': checked, 'verdict': verdict}


def _plan_fit(delivery: Path, outline_text: str, body_text: str, min_chars: int, max_chars: int) -> Dict[str, Any]:
    sections = split_sections(body_text or '')
    body_count = len(sections)
    outline_count = len(delivery_check._split_outline_sections(outline_text or ''))
    chars = count_chars(body_text or '')
    plan = load_writing_plan(delivery) or {}
    actions: List[str] = []
    ok = True
    if body_count and outline_count and body_count != outline_count:
        ok = False
        actions.append(f'正文节数 {body_count} ≠ 小节大纲节数 {outline_count}')
    if plan.get('chapters') is not None:
        try:
            planned = int(plan['chapters'])
        except Exception:
            planned = None
        if planned is not None and body_count and body_count != planned:
            ok = False
            actions.append(f'正文节数 {body_count} ≠ 选题计划 {planned} 章')
    if chars and (chars < min_chars or chars > max_chars):
        ok = False
        actions.append(f'全文字数 {chars} 不在 [{min_chars}, {max_chars}]')
    return {
        'ok': ok,
        'score': 5 if ok else 0,
        'verdict': 'PASS' if ok else 'FAIL',
        'actions': actions,
        'details': {'body_sections': body_count, 'outline_sections': outline_count, 'chars': chars, 'plan': plan},
    }


def score_delivery(
    delivery: Path,
    skill_root: Path | None = None,
    min_chars: int = 8000,
    max_chars: int = 30000,
    audit_profile: str | None = None,
    genre: str | None = None,
    platform_override: str | None = None,
) -> Dict[str, Any]:
    if IMPORT_ERROR is not None:
        return {
            'verdict': 'ERR',
            'score': 0,
            'platform': 'generic',
            'scorecard': [],
            'blockers': [f'依赖导入失败：{IMPORT_ERROR}'],
            'actions': [f'依赖导入失败：{IMPORT_ERROR}'],
            'action_count': 1,
        }

    delivery = delivery.resolve()
    setting_text = _read(delivery / '设定.md') if (delivery / '设定.md').is_file() else ''
    outline_text = _read(delivery / '小节大纲.md') if (delivery / '小节大纲.md').is_file() else ''
    body_text = _read(delivery / '正文.md') if (delivery / '正文.md').is_file() else ''
    audit_context = profile_resolver.resolve_audit_context(
        delivery=delivery,
        skill_root=skill_root or HERE.parent,
        audit_profile=audit_profile,
        genre=genre,
        platform=platform_override,
        setting_text=setting_text,
        outline_text=outline_text,
        body_text=body_text,
    )
    contract = delivery_check._extract_platform_contract(setting_text, outline_text, body_text)
    platform = audit_context.get('platform_id') or review_check.normalize_platform(contract.get('target_platform_raw') or contract.get('target_platform'))

    opening = opening_check.analyze(body_text or '')
    delivery_result = delivery_check.check_delivery(
        delivery,
        audit_profile=str(audit_context.get('profile_id') or ''),
        genre=str(audit_context.get('genre_id') or ''),
        platform=str(audit_context.get('platform_id') or ''),
    )
    paywall = paywall_check.check_paywall(setting_text, outline_text, body_text, audit_context=audit_context)
    evidence = evidence_ladder_check.check_evidence_ladder(setting_text, outline_text, body_text, audit_context=audit_context)
    checkpoint_text = _read(delivery / '过程检查点.md') if (delivery / '过程检查点.md').is_file() else ''
    reversal = reversal_integrity_check.check_reversal_integrity(setting_text, outline_text, body_text, checkpoint_text, audit_context=audit_context)
    emotion = emotion_curve_check.check_emotion_curve(setting_text, outline_text, body_text, audit_context=audit_context)
    tail = _tail_score(body_text)
    plan_fit = _plan_fit(delivery, outline_text, body_text, min_chars, max_chars)
    compression = compression_check.analyze(body_text or '')
    villain_karma = villain_karma_check.analyze(setting_text, outline_text, body_text)
    style_anchor = style_anchor_check.analyze(setting_text, body_text, (skill_root or HERE.parent).resolve())
    expectation = expectation_check.analyze(body_text, outline_text)
    platform_fit = platform_fit_check.analyze(setting_text, outline_text, body_text)
    intro_blurb = intro_blurb_check.analyze(setting_text, body_text)

    scorecard: List[Dict[str, Any]] = []
    blockers: List[str] = []
    actions: List[str] = []

    strict_opening = bool(opening.get('strict_opening'))
    opening_rating = opening.get('rating') or 'LOW'
    opening_max = _weight(audit_context, 'opening_retention', 20)
    opening_points = opening_max if strict_opening else (int(opening_max * 0.6) if opening_rating == 'HIGH' else int(opening_max * 0.4) if opening_rating == 'MEDIUM' else 0)
    scorecard.append(_score_item(
        'opening_retention', '开头留人', opening_max, opening_points,
        'PASS' if strict_opening else opening.get('verdict') or 'FAIL',
        opening.get('actions') or [],
        {
            'rating': opening_rating,
            'strict_opening': strict_opening,
            'opening_type': opening.get('opening_type'),
            'intro_facade': opening.get('intro_facade'),
            'intro_facade_score': opening.get('intro_facade_score'),
            'zero_environment_ok': opening.get('zero_environment_ok'),
            'hardness': _hardness(audit_context, 'opening_check'),
        },
    ))
    if not strict_opening and _required(audit_context, 'strict_opening_required'):
        blockers.append('strict_opening=false')
        actions.append('开头未达 strict_opening：当前审核画像要求前三句/前100字强留人')

    pc = delivery_result.get('platform_contract') or {}
    pc_status = pc.get('status') or 'FAIL'
    if pc_status == 'FAIL' and not _required(audit_context, 'paywall_required') and _only_payment_contract_fail(pc):
        pc_effective = 'WARN'
    else:
        pc_effective = pc_status
    pc_max = _weight(audit_context, 'platform_contract', 15)
    scorecard.append(_score_item(
        'platform_contract', '平台契约', pc_max, _status_score(pc_effective, pc_max, fail_ratio=_soft_fail_ratio(audit_context, 'delivery_check', 0.65)),
        'PASS' if pc_effective == 'OK' else pc_effective,
        pc.get('actions') or [],
        {'contract': pc, 'effective_status': pc_effective},
    ))
    if pc_effective == 'FAIL' and _hardness(audit_context, 'delivery_check') == 'hard':
        blockers.append('platform_contract=FAIL')

    pay_v = paywall.get('verdict') or 'FAIL'
    pay_weights = audit_context.get('score_weights') or {}
    pay_default = 15 if _required(audit_context, 'paywall_required') else 0
    pay_max = int(pay_weights.get('paywall_delivery', pay_default))
    scorecard.append(_score_item(
        'paywall_delivery', '付费点命中', pay_max, _status_score(pay_v, pay_max, 0.45, _soft_fail_ratio(audit_context, 'paywall_check', 0.7)),
        pay_v,
        paywall.get('actions') or [],
        {'payment_sections': paywall.get('payment_sections'), 'misses': paywall.get('misses'), 'hardness': _hardness(audit_context, 'paywall_check')},
    ))
    if pay_v != 'PASS' and _required(audit_context, 'paywall_required'):
        blockers.append(f'paywall_check={pay_v}')
        actions.extend(paywall.get('actions') or [])

    ev_v = evidence.get('verdict') or 'FAIL'
    ev_max = _weight(audit_context, 'evidence_ladder', _weight(audit_context, 'anchor_payoff', 15))
    scorecard.append(_score_item(
        'evidence_ladder', '证据/反转阶梯', ev_max, _status_score(ev_v, ev_max, 0.5, _soft_fail_ratio(audit_context, 'evidence_ladder_check', 0.65)),
        ev_v,
        evidence.get('actions') or [],
        {'evidence_types': evidence.get('evidence_types'), 'ladder': evidence.get('ladder'), 'hardness': _hardness(audit_context, 'evidence_ladder_check')},
    ))
    ev_missing = evidence.get('missing_steps') or []
    if (ev_v == 'FAIL' or ('early_evidence' in ev_missing and _required(audit_context, 'early_evidence_required'))) and _hardness(audit_context, 'evidence_ladder_check') == 'hard':
        blockers.append(f'evidence_ladder={ev_v}')
        actions.extend(evidence.get('actions') or [])

    rev_v = reversal.get('verdict') or 'FAIL'
    rev_max = _weight(audit_context, 'reversal_integrity', 10)
    scorecard.append(_score_item(
        'reversal_integrity', '反转信息差闭环', rev_max, _status_score(rev_v, rev_max, 0.45, _soft_fail_ratio(audit_context, 'reversal_integrity_check', 0.65)),
        rev_v,
        reversal.get('actions') or [],
        {'missing_steps': reversal.get('missing_steps'), 'integrity': reversal.get('integrity'), 'hardness': _hardness(audit_context, 'reversal_integrity_check')},
    ))
    if rev_v != 'PASS' and _hardness(audit_context, 'reversal_integrity_check') == 'hard':
        blockers.append(f'reversal_integrity_check={rev_v}')
        actions.extend(reversal.get('actions') or [])

    em_v = emotion.get('verdict') or 'FAIL'
    em_max = _weight(audit_context, 'emotion_curve', 10)
    scorecard.append(_score_item(
        'emotion_curve', '情绪曲线', em_max, _status_score(em_v, em_max, 0.55, _soft_fail_ratio(audit_context, 'emotion_curve_check', 0.65)),
        em_v,
        emotion.get('actions') or [],
        {'missing_phases': emotion.get('missing_phases'), 'details': emotion.get('details'), 'hardness': _hardness(audit_context, 'emotion_curve_check')},
    ))

    tail_v = tail.get('verdict') or 'FAIL'
    platform_findings = review_check.scan_platform(body_text, split_sections(body_text or ''), platform, setting_text, outline_text)
    rubric_actions = [f.get('issue') for f in platform_findings if f.get('severity') in ('S2', 'S3')]
    rubric_penalty = 4 if any(f.get('severity') == 'S2' for f in platform_findings) else (2 if rubric_actions else 0)
    page_max = _weight(audit_context, 'page_turn_rubric', 10)
    tail_base = int(tail.get('score') or 0)
    tail_points = max(0, int(round((tail_base / 10) * page_max)) - rubric_penalty)
    scorecard.append(_score_item(
        'page_turn_rubric', '节尾翻页/平台 rubric', page_max, tail_points,
        'FAIL' if tail_points == 0 else ('WARN' if tail_points < int(page_max * 0.7) else 'PASS'),
        ([f'弱节尾：第 {"、".join(map(str, tail.get("weak_sections") or []))} 节'] if tail.get('weak_sections') else []) + rubric_actions,
        {'tail': tail, 'rubric': review_check.PLATFORM_RUBRIC.get(platform), 'platform_findings': platform_findings[:6]},
    ))

    plan_max = _weight(audit_context, 'plan_fit', 5)
    plan_fit_score = plan_max if plan_fit['score'] else 0
    scorecard.append(_score_item(
        'plan_fit', '体量/plan 贴合', plan_max, plan_fit_score, plan_fit['verdict'],
        plan_fit['actions'], plan_fit['details'],
    ))
    if not plan_fit['ok']:
        blockers.append('plan_fit=FAIL')
        actions.extend(plan_fit['actions'])

    score = sum(int(item['score']) for item in scorecard)
    for item in scorecard:
        for action in item.get('actions') or []:
            if action and action not in actions:
                actions.append(str(action))

    score_min = int((audit_context.get('thresholds') or {}).get('platform_score_min') or 70)
    warn_min = max(0, score_min - 10)
    hard_warn = any(
        (item.get('verdict') or '').upper() == 'WARN'
        and _item_hardness(audit_context, item) == 'hard'
        for item in scorecard
    )
    if blockers or score < warn_min:
        verdict = 'FAIL'
    elif score < score_min or hard_warn:
        verdict = 'WARN'
    else:
        verdict = 'PASS'

    return {
        'verdict': verdict,
        'ok': verdict == 'PASS',
        'score': score,
        'platform': platform,
        'rubric': review_check.PLATFORM_RUBRIC.get(platform, review_check.PLATFORM_RUBRIC['generic']),
        'scorecard': scorecard,
        'blockers': blockers,
        'actions': actions,
        'action_count': len(actions),
        'audit_context': audit_context,
        'profile_id': audit_context.get('profile_id'),
        'score_thresholds': {'pass_min': score_min, 'fail_below': warn_min},
        'advisory': {
            'compression_check': {
                'verdict': compression.get('verdict'),
                'advisory_count': compression.get('advisory_count'),
                'actions': (compression.get('actions') or [])[:8],
                'metrics': compression.get('metrics') or {},
            },
            'villain_karma_check': {
                'verdict': villain_karma.get('verdict'),
                'advisory_count': villain_karma.get('advisory_count'),
                'actions': (villain_karma.get('actions') or [])[:8],
                'metrics': villain_karma.get('metrics') or {},
            },
            'style_anchor_check': {
                'verdict': style_anchor.get('verdict'),
                'advisory_count': style_anchor.get('advisory_count'),
                'actions': (style_anchor.get('actions') or [])[:8],
                'metrics': style_anchor.get('metrics') or {},
            },
            'expectation_check': {
                'verdict': expectation.get('verdict'),
                'advisory_count': expectation.get('advisory_count'),
                'actions': (expectation.get('actions') or [])[:8],
                'metrics': expectation.get('metrics') or {},
            },
            'platform_fit_check': {
                'verdict': platform_fit.get('verdict'),
                'advisory_count': platform_fit.get('advisory_count'),
                'actions': (platform_fit.get('actions') or [])[:8],
                'metrics': platform_fit.get('metrics') or {},
            },
            'intro_blurb_check': {
                'verdict': intro_blurb.get('verdict'),
                'advisory_count': intro_blurb.get('advisory_count'),
                'actions': (intro_blurb.get('actions') or [])[:8],
                'metrics': intro_blurb.get('metrics') or {},
            },
        },
        'delivery': str(delivery),
        'skill_root': str((skill_root or HERE.parent).resolve()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description='输出平台可投 100 分评分卡')
    parser.add_argument('--delivery', required=True, help='交付目录')
    parser.add_argument('--skill-root', default=None, help='skill 根目录（保留给 final_gate 调用）')
    parser.add_argument('--min', type=int, default=8000, dest='min_chars')
    parser.add_argument('--max', type=int, default=30000, dest='max_chars')
    parser.add_argument('--json', action='store_true', help='输出 JSON')
    parser.add_argument('--strict', action='store_true', help='非 PASS 时 exit 1')
    parser.add_argument('--audit-profile', default=None, help='审核画像：auto/generic_short/social_evidence_miniapp/...')
    parser.add_argument('--genre', default=None, help='题材/频向覆盖')
    parser.add_argument('--platform', default=None, help='平台覆盖：fanqie/miniapp/zhihu/generic')
    args = parser.parse_args()

    result = score_delivery(
        Path(args.delivery),
        Path(args.skill_root) if args.skill_root else None,
        min_chars=args.min_chars,
        max_chars=args.max_chars,
        audit_profile=args.audit_profile,
        genre=args.genre,
        platform_override=args.platform,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['verdict']}] platform_score score={result.get('score')}/100 platform={result.get('platform')}")
        for item in result.get('scorecard') or []:
            print(f"  - {item['title']}: {item['score']}/{item['max_score']} {item['verdict']}")
        for action in result.get('actions') or []:
            print(f"  • {action}")
    if args.strict and result.get('verdict') != 'PASS':
        sys.exit(1)


if __name__ == '__main__':
    main()
