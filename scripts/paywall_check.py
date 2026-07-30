#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""paywall_check.py — 付费点建议是否在正文节尾兑现。

检查 `小节大纲.md` 的「付费点建议：第 N 节末卡……」是否真的在
`正文.md` 对应节尾形成翻页/付费钩子。确定性扫描，stdlib-only。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List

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

PAYMENT_LINE_RE = re.compile(r'(?m)^\s*(?:[-*•]\s*)?付费点建议\s*[:：]\s*(.+?)\s*$')
PAYMENT_CLAUSE_RE = re.compile(r'第\s*([0-9一二三四五六七八九十两]+)\s*节\s*末?\s*卡[「"“]?([^，。；;\n"”」]+)')
PAGE_TURN_RE = re.compile(r'[？?！!]|手机|门外|敲门|消息|电话|忽然|突然|下一秒|偏偏|却|竟|证据|转账|录音|监控|弹出|公开|跪下|报警|礼簿|账册|截图|名单.{0,16}(公开|弹出|亮出|甩出|公布)')
STOPWORDS = {'完整', '公开', '曝光', '真相', '信息', '证据', '结果', '全部', '当场'}


def _read(path: Path) -> str:
    return path.read_text(encoding='utf-8', errors='replace')


def _verdict(statuses: Iterable[str]) -> str:
    ranks = {'PASS': 0, 'WARN': 1, 'FAIL': 2, 'ERR': 3}
    worst = 'PASS'
    for status in statuses:
        if ranks.get(status, 0) > ranks[worst]:
            worst = status
    return worst


def _extract_keywords(text: str) -> List[str]:
    raw = re.findall(r'[一-鿿A-Za-z0-9]{2,12}', text or '')
    out: List[str] = []
    for word in raw:
        if word in STOPWORDS:
            continue
        if word not in out:
            out.append(word)
    return out[:6]


def _payment_specs(outline_text: str) -> List[Dict[str, Any]]:
    if delivery_check is None:
        return []
    m = PAYMENT_LINE_RE.search(outline_text or '')
    line = m.group(1).strip().strip('。') if m else ''
    specs: List[Dict[str, Any]] = []
    for cm in PAYMENT_CLAUSE_RE.finditer(line):
        section = delivery_check._cn_num_to_int(cm.group(1))
        desc = cm.group(2).strip().strip('"“”「」')
        if section is not None:
            specs.append({'section': section, 'description': desc, 'keywords': _extract_keywords(desc)})
    if not specs:
        contract = delivery_check._extract_platform_contract('', outline_text or '')
        for section in contract.get('payment_sections') or []:
            specs.append({'section': section, 'description': line, 'keywords': _extract_keywords(line)})
    return specs


def _tail(text: str, size: int = 160) -> str:
    clean = re.sub(r'\s+', '', text or '')
    return clean[-size:]


def check_paywall(
    setting_text: str,
    outline_text: str,
    body_text: str,
    audit_context: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    if IMPORT_ERROR is not None or delivery_check is None or review_check is None or split_sections is None:
        return {
            'verdict': 'ERR',
            'platform': 'generic',
            'payment_sections': [],
            'hits': [],
            'misses': [],
            'actions': [f'依赖导入失败：{IMPORT_ERROR}'],
            'action_count': 1,
            'details': {},
        }

    contract = delivery_check._extract_platform_contract(setting_text, outline_text, body_text)
    audit_context = audit_context or profile_resolver.resolve_audit_context(
        setting_text=setting_text,
        outline_text=outline_text,
        body_text=body_text,
        platform=contract.get('target_platform_raw') or contract.get('target_platform'),
    )
    platform = audit_context.get('platform_id') or review_check.normalize_platform(contract.get('target_platform_raw') or contract.get('target_platform'))
    paywall_required = bool((audit_context.get('thresholds') or {}).get('paywall_required'))
    sections = split_sections(body_text or '')
    by_num = {num: text for num, text in sections}
    specs = _payment_specs(outline_text)
    actions: List[str] = []
    hits: List[Dict[str, Any]] = []
    misses: List[Dict[str, Any]] = []

    if not specs:
        actions.append('小节大纲.md 未检测到可解析的「付费点建议：第 N 节末卡……」')
        return {
            'verdict': 'FAIL' if paywall_required else 'WARN',
            'platform': platform,
            'profile_id': audit_context.get('profile_id'),
            'hardness': (audit_context.get('hardness') or {}).get('paywall_check', 'soft'),
            'payment_sections': [],
            'hits': hits,
            'misses': [{'reason': 'missing_payment_suggestion'}],
            'actions': actions,
            'action_count': len(actions),
            'details': {'contract': contract, 'paywall_required': paywall_required},
        }

    for spec in specs:
        n = int(spec['section'])
        if n not in by_num:
            msg = f'付费点第 {n} 节在正文中不存在'
            actions.append(msg)
            misses.append({'section': n, 'reason': 'section_missing', 'description': spec.get('description')})
            continue
        section_text = by_num[n]
        tail = _tail(section_text)
        later = _tail(section_text, 360)
        has_turn = bool(PAGE_TURN_RE.search(tail))
        keywords = spec.get('keywords') or []
        keyword_hits = [kw for kw in keywords if kw and kw in later]
        keyword_ok = bool(keyword_hits) or not keywords
        ok = has_turn and keyword_ok
        detail = {
            'section': n,
            'description': spec.get('description'),
            'tail': tail,
            'has_page_turn': has_turn,
            'keywords': keywords,
            'keyword_hits': keyword_hits,
        }
        if ok:
            hits.append(detail)
        else:
            misses.append(detail)
            if not has_turn:
                actions.append(f'第 {n} 节末未形成付费卡点：节尾缺问句/新证据/手机消息/录音/名单等翻页信号')
            if not keyword_ok:
                actions.append(f'第 {n} 节正文后半段未命中付费点关键词：{keywords}')

    if misses:
        verdict = 'FAIL' if paywall_required else 'WARN'
        if platform == 'zhihu' and all(m.get('has_page_turn') for m in misses):
            verdict = 'WARN'
    else:
        verdict = 'PASS'

    return {
        'verdict': verdict,
        'platform': platform,
        'profile_id': audit_context.get('profile_id'),
        'hardness': (audit_context.get('hardness') or {}).get('paywall_check', 'soft'),
        'payment_sections': [s['section'] for s in specs],
        'hits': hits,
        'misses': misses,
        'actions': actions,
        'action_count': len(actions),
        'details': {'contract': contract, 'section_count': len(sections)},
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
    result = check_paywall(setting, outline, body, audit_context=audit_context)
    result['delivery'] = str(delivery)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description='检查付费点建议是否在正文节尾兑现')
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
        print(f"[{result['verdict']}] paywall_check delivery={result.get('delivery')}")
        for action in result.get('actions') or []:
            print(f"  • {action}")
    if args.strict and result.get('verdict') != 'PASS' and (result.get('verdict') == 'ERR' or result.get('hardness') == 'hard'):
        sys.exit(1)


if __name__ == '__main__':
    main()
