#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""repair_plan.py — strict FAIL 后的文件级改稿顺序。

消费 final_gate 结果或 `质量终检报告.json`，把 actions/steps 归并到
正文、大纲、设定、过程检查点、标签五件套；只给改稿清单，不自动改稿。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

P0_PATTERNS = (
    'FAIL', '不可交付', '缺少', '未检测到', 'strict_opening', '付费点', '证据',
    '节数', '字数', '过程检查点', '资料库引用', 'WARN 不得交付', '不合格',
    'prose_rhythm', '连续碎句', '长句连续', '提纲腔', '反转信息差', 'reversal_integrity',
    'format_check', 'dialogue_check', 'beat_density_check', 'chaiku_contract_check',
    'plot_node_check', 'reversal_chain_check', '格式', '对白底线', 'beat 密度',
    'A 主对标', 'selected_names', '节点密度', '反转链',
)
P1_PATTERNS = ('WARN', '情绪', '节尾', '平台', 'rubric', 'score', '评分', '弱节尾', '电报体', '过度压缩', '变薄', '反转', '伏笔', '对白', '导语')
FILE_HINTS = {
    '正文.md': ('正文', '开头', '前三句', '前100字', 'strict_opening', '付费点', '节尾', '证据', '情绪', '字数', '对话', '对白', '复读', 'AI', 'deai', 'flavor', 'degeneration', 'prose_rhythm', 'compression', 'format_check', 'dialogue_check', 'beat_density_check', 'reversal_chain_check', '格式', '节奏', '短句', '长句', '电报体', '过度压缩', '变薄', '提纲腔', 'Markdown', '空行', '引号', 'beat 密度', 'review_check', 'opening_check', 'paywall_check', 'evidence_ladder', 'reversal_integrity', '反转', '信息差', 'emotion_curve'),
    '小节大纲.md': ('小节大纲', '大纲', '付费点建议', '情绪字段', '规划节数', '功能', '钩子', '主事件', '因果', '节点', '节点密度', 'plot_node_check', '反转链', '反转'),
    '设定.md': ('设定', '目标平台', '关键物件', '核心反转', '主要人物', '标题', '一句话梗概', '资料库引用', 'A 主对标', 'chaiku_contract_check', 'reversal_chain_check'),
    '过程检查点.md': ('过程检查点', 'chaiku', 'selected_names', '原文摘录', 'A 主对标', '资料库', 'chaiku_contract_check', '伏笔追踪', '分节连续性', '检索', '伏笔表', 'open'),
    '标签.txt': ('标签', '词表'),
}
COMMANDS = [
    'python3 scripts/final_gate.py --delivery <交付目录> --skill-root <SKILL_ROOT> --json --strict',
    'python3 scripts/platform_score.py --delivery <交付目录> --skill-root <SKILL_ROOT> --json --strict',
    'python3 scripts/format_check.py --delivery <交付目录> --skill-root <SKILL_ROOT> --json --strict',
    'python3 scripts/dialogue_check.py --delivery <交付目录> --skill-root <SKILL_ROOT> --json --strict',
    'python3 scripts/beat_density_check.py --delivery <交付目录> --skill-root <SKILL_ROOT> --json --strict',
    'python3 scripts/chaiku_contract_check.py --delivery <交付目录> --skill-root <SKILL_ROOT> --json --strict',
    'python3 scripts/plot_node_check.py --delivery <交付目录> --skill-root <SKILL_ROOT> --json --strict',
    'python3 scripts/reversal_chain_check.py --delivery <交付目录> --skill-root <SKILL_ROOT> --json --strict',
    'python3 scripts/paywall_check.py --delivery <交付目录> --json --strict',
    'python3 scripts/evidence_ladder_check.py --delivery <交付目录> --json --strict',
    'python3 scripts/emotion_curve_check.py --delivery <交付目录> --json --strict',
]


def _read(path: Path) -> str:
    return path.read_text(encoding='utf-8', errors='replace')


def _dedupe(values: Iterable[str]) -> List[str]:
    out: List[str] = []
    for value in values:
        v = str(value).strip()
        if v and v not in out:
            out.append(v)
    return out


def _priority(action: str, step: str = '') -> str:
    blob = f'{step} {action}'
    if any(p in blob for p in P0_PATTERNS):
        return 'P0'
    if any(p in blob for p in P1_PATTERNS):
        return 'P1'
    return 'P2'


def _files_for(action: str, step: str = '') -> List[str]:
    blob = f'{step} {action}'
    files: List[str] = []
    for file, hints in FILE_HINTS.items():
        if file in blob or any(h in blob for h in hints):
            files.append(file)
    if not files:
        files.append('正文.md')
    if '付费点建议' in blob and '小节大纲.md' not in files:
        files.append('小节大纲.md')
    if '付费点' in blob and '正文.md' not in files:
        files.append('正文.md')
    if '关键物件' in blob and '设定.md' not in files:
        files.append('设定.md')
    return files


def _fix_hint(action: str, step: str = '') -> str:
    blob = f'{step} {action}'
    if 'format_check' in blob or 'Markdown' in blob or '空行' in blob or '格式' in blob:
        return '清理正文格式：保留连续 ###N. 节标，删除空行、Markdown、表格/代码围栏、缩进块和工程字段。'
    if 'dialogue_check' in blob or '对白' in blob or '引号' in blob:
        return '补对白底线：每节加入真实对峙台词，修正不闭合引号，并用动作/物件穿插避免说明文。'
    if 'beat_density_check' in blob or 'beat 密度' in blob or '节点过低' in blob:
        return '补场面 beat：每节至少推进冲突、动作、证据/信息升级、情绪变化和节尾钩子中的多项。'
    if 'chaiku_contract_check' in blob or 'A 主对标' in blob or 'selected_names' in blob:
        return '修正资料库契约：设定 A 主对标必须来自 chaiku_retrieve selected_names，过程检查点补真实 JSON 与可命中原文摘录。'
    if 'plot_node_check' in blob or '节点密度' in blob or '机器可读字段' in blob:
        return '修正小节大纲与正文节点：节数一一对应，每节补功能/内容/情绪/钩子，并让正文有足够事件节点。'
    if 'reversal_chain_check' in blob or '反转链' in blob:
        return '补反转链：设定写清核心反转，大纲/正文形成前段种子、中段升级、后段证据承载揭示与因果递进。'
    if 'strict_opening' in blob or '开头' in blob or '前三句' in blob:
        return '重写正文前三句：首句直接给冲突，前 100 字同时放证据媒介、动作推进和悬念钩子。'
    if '付费点' in blob or 'paywall' in blob:
        return '对齐小节大纲「付费点建议」与正文对应节尾：节尾补新证据/消息/名单/问句，且命中核心关键词。'
    if 'reversal_integrity' in blob or '反转信息差' in blob or '反转' in blob or '伏笔' in blob:
        return '补反转信息差闭环：前段种异常/物件，中段升级证据，后段用证据、动作或台词公开揭示并回扣伏笔。'
    if '证据' in blob or 'evidence' in blob:
        return '补早中晚证据阶梯：前 1-2 节亮证据，中段升级第二类证据，后段用证据公开反杀并书面清算。'
    if '情绪' in blob:
        return '重排情绪曲线：开局冲击/羞辱，中段冷怒/反击，后段爽感/释放/余韵，避免每节同一词。'
    if 'prose_rhythm' in blob or '连续碎句' in blob or '短句' in blob or '长句' in blob or '节奏' in blob:
        return '重修正文节奏：把连续碎句合并成带动作/因果的叙述句，长句拆出换气点，节尾保留具体断钩。'
    if 'compression' in blob or '电报体' in blob or '过度压缩' in blob or '变薄' in blob:
        return '恢复正文厚度：补物件动作、身体反应、因果承接和对峙台词，避免只剩事件清单。'
    if '节数' in blob or '章数' in blob:
        return '让设定计划、大纲节数、正文 ###N. 节数一致；禁止少写或擅自加章。'
    if '过程检查点' in blob or 'chaiku' in blob or '原文摘录' in blob:
        return '补齐过程检查点：chaiku_retrieve JSON、A 主对标、真实原文摘录、分节连续性和伏笔追踪。'
    if '标签' in blob:
        return '按标签词表改为恰好 8 个有效标签。'
    if 'AI' in blob or 'deai' in blob or '套句' in blob:
        return '删 AI 套句，用具体动作、物件和对话替代抽象心理/升华句。'
    return '按该 action 定位对应段落改稿，改完后重跑 final_gate --strict。'


def _extract_actions(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for action in result.get('actions') or []:
        rows.append({'step': 'final_gate', 'action': str(action)})
    steps = result.get('steps') or {}
    if isinstance(steps, dict):
        for step, data in steps.items():
            if not isinstance(data, dict):
                continue
            for action in data.get('actions') or []:
                if isinstance(action, dict):
                    text = action.get('issue') or action.get('fix') or json.dumps(action, ensure_ascii=False)
                else:
                    text = str(action)
                rows.append({'step': str(step), 'action': text})
            for blocker in data.get('blockers') or []:
                rows.append({'step': str(step), 'action': str(blocker)})
    platform = steps.get('platform_score') if isinstance(steps, dict) else None
    if isinstance(platform, dict):
        for blocker in platform.get('blockers') or []:
            rows.append({'step': 'platform_score', 'action': str(blocker)})
    return rows


def make_repair_plan(result: Dict[str, Any], delivery: Optional[Path] = None) -> Dict[str, Any]:
    rows = _extract_actions(result)
    if result.get('deliverable') or result.get('overall') == 'PASS':
        return {
            'verdict': 'PASS',
            'repair_items': [],
            'by_file': {},
            'priority': {'P0': 0, 'P1': 0, 'P2': 0},
            'rerun_commands': COMMANDS,
            'summary': '当前报告可交付，无需生成硬改稿项。',
        }

    items: List[Dict[str, Any]] = []
    seen = set()
    for row in rows:
        action = row.get('action') or ''
        step = row.get('step') or ''
        if not action:
            continue
        key = (step, action)
        if key in seen:
            continue
        seen.add(key)
        pri = _priority(action, step)
        files = _files_for(action, step)
        items.append({
            'priority': pri,
            'step': step,
            'files': files,
            'action': action,
            'fix': _fix_hint(action, step),
        })

    order = {'P0': 0, 'P1': 1, 'P2': 2}
    items.sort(key=lambda item: (order.get(item['priority'], 9), item['files'][0], item['step']))
    by_file: Dict[str, List[Dict[str, Any]]] = {}
    for item in items:
        for file in item['files']:
            by_file.setdefault(file, []).append(item)
    priority = {p: sum(1 for item in items if item['priority'] == p) for p in ('P0', 'P1', 'P2')}
    return {
        'verdict': 'NEED_REPAIR' if items else 'PASS',
        'delivery': str(delivery) if delivery else result.get('delivery'),
        'repair_items': items,
        'by_file': by_file,
        'priority': priority,
        'rerun_commands': COMMANDS,
        'summary': f"P0 {priority['P0']} 项，P1 {priority['P1']} 项，P2 {priority['P2']} 项；先修 P0，再重跑 strict。",
    }


def load_final_gate_result(delivery: Optional[Path] = None, report: Optional[Path] = None) -> Dict[str, Any]:
    path = report
    if path is None and delivery is not None:
        path = delivery / '质量终检报告.json'
    if path is None or not path.is_file():
        return {'overall': 'FAIL', 'actions': ['缺少质量终检报告.json，请先运行 final_gate --json --strict']}
    return json.loads(_read(path))


def main() -> None:
    parser = argparse.ArgumentParser(description='根据 final_gate 报告生成文件级改稿顺序')
    parser.add_argument('--delivery', default=None, help='交付目录；默认读取其中质量终检报告.json')
    parser.add_argument('--report', default=None, help='显式指定质量终检报告.json')
    parser.add_argument('--json', action='store_true', help='输出 JSON')
    args = parser.parse_args()

    delivery = Path(args.delivery).resolve() if args.delivery else None
    report = Path(args.report).resolve() if args.report else None
    result = load_final_gate_result(delivery, report)
    plan = make_repair_plan(result, delivery)
    if args.json:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
    else:
        print(f"[{plan['verdict']}] repair_plan {plan.get('summary')}")
        for item in plan.get('repair_items') or []:
            print(f"  - {item['priority']} {'/'.join(item['files'])}: {item['fix']}")
    sys.exit(0)


if __name__ == '__main__':
    main()
