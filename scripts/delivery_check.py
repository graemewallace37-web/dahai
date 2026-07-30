#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""交付校验 —— 5 件套完整性 + 字段 + 格式 + 标签命中 + 过程检查点。

5 件套：
  设定.md       → ## 基本信息 + 4 字段非空 + ## 资料库引用（A 主对标）
  小节大纲.md   → ## 整体结构 + ≥1 个 ###N.
  正文.md       → ≥1 个 ###N. + 无空行（空行 → WARN）
  标签.txt      → 恰好 8 个 + 全命中词表（不足/未命中 → WARN）
  过程检查点.md → 强制存在；关键字段 + chaiku_retrieve 结果（缺 → FAIL）

判定：
  文件缺失 / 设定必填空 / 资料库引用缺失 / 过程检查点缺失或无检索 → FAIL
  标签不足 8 或正文有空行或检查点缺摘录 → WARN
  全过 → PASS

退出码恒为 0（advisory）。

用法：
  python3 delivery_check.py ./交付目录/ --json
  python3 delivery_check.py ./交付目录/ --vocab references/标签词表.md --json
"""
import sys
import os
import re
import json
import argparse
import subprocess
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

REQUIRED_FILES = ['设定.md', '小节大纲.md', '正文.md', '标签.txt', '过程检查点.md']
SETTING_FIELDS = ['标题', '类型', '一句话梗概', '主要人物']
SECTION_RE = re.compile(r'^###\s*(\d+)\.', re.MULTILINE)
EMPTY_LINE_RE = re.compile(r'\n\s*\n')
SETTING_REQUIRED_SECTIONS = ['核心反转', '关键物件']
OUTLINE_REQUIRED_GROUPS = {
    '功能': ('功能',),
    '内容': ('内容', '主事件'),
    '情绪': ('情绪',),
    '钩子': ('钩子', '承接'),
}
LABEL_RE = re.compile(r'\*\*(.+?)\*\*')
REF_HEADER_RE = re.compile(r'^##\s*资料库引用\s*$', re.MULTILINE)
REF_A_RE = re.compile(r'^###\s*A\s*主对标\s*$', re.MULTILINE)
REF_ITEM_RE = re.compile(
    r'(?:^|\n)\s*(?:\d+[\.、]|[-*•])\s*.*(?:chaiku/|local://|sample_|副本)',
    re.IGNORECASE,
)
CHECKPOINT_MARKERS = ['需求标签', '资料库引用摘录', '分章计划', '逐章完成']
PLATFORM_ALIASES = {
    'fanqie': ('番茄', '番茄短篇', 'tomato', 'fanqie'),
    'miniapp': ('小程序', '小程序短篇', 'miniapp', 'mini_app', 'duanju'),
    'zhihu': ('知乎', '盐言', 'zhihu', 'yanyan'),
    'generic': ('通用', 'generic', 'general'),
}
INTRO_FUNCTION_RE = re.compile(r'(导语|开局|开场|爆点|首章)')
PAY_POINT_RE = re.compile(r'第\s*([0-9一二三四五六七八九十两]+)\s*节')

try:
    import opening_check
except Exception:  # pragma: no cover - 安装树缺失时降级为软提示
    opening_check = None

try:
    import delivery_naming
except Exception:  # pragma: no cover - 旧环境降级为普通 5 件套校验
    delivery_naming = None

try:
    import profile_resolver
except Exception:  # pragma: no cover - 旧环境降级为原契约
    profile_resolver = None


def _normalize_platform(value):
    """归一投稿平台；空值返回空串，未知非空平台降级 generic。"""
    raw = (value or '').strip().strip('`"“” ').lower()
    if not raw:
        return ''
    if '<' in raw and '>' in raw:
        return 'generic'
    for key, aliases in PLATFORM_ALIASES.items():
        for alias in aliases:
            if alias.lower() in raw:
                return key
    return 'generic'


def _cn_num_to_int(value):
    """解析小节号：支持阿拉伯数字与常见中文十以内/二十以内写法。"""
    s = (value or '').strip()
    if not s:
        return None
    if s.isdigit():
        return int(s)
    digits = {'零': 0, '一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5,
              '六': 6, '七': 7, '八': 8, '九': 9}
    if s == '十':
        return 10
    if s.startswith('十'):
        return 10 + digits.get(s[1:], 0)
    if '十' in s:
        left, right = s.split('十', 1)
        return digits.get(left, 0) * 10 + digits.get(right, 0)
    return digits.get(s)


def _extract_field_line(text, field):
    m = re.search(rf'(?m)^\s*(?:[-*•]\s*)?{re.escape(field)}\s*[:：]\s*(.+?)\s*$', text or '')
    if not m:
        return ''
    return m.group(1).strip().strip('。')


def _extract_platform_contract(setting_text, outline_text, body_text=''):
    """抽取目标平台、付费点建议与首节导语契约。"""
    platform_raw = _extract_field_line(setting_text, '目标平台')
    payment = _extract_field_line(outline_text, '付费点建议')
    pay_nums = []
    for m in PAY_POINT_RE.finditer(payment):
        n = _cn_num_to_int(m.group(1))
        if n is not None:
            pay_nums.append(n)

    sections = _split_outline_sections(outline_text or '') if outline_text else []
    first_title = ''
    tm = re.search(r'(?m)^###\s*1\.\s*(.+?)\s*$', outline_text or '')
    if tm:
        first_title = tm.group(1).strip()
    first_block = sections[0][1] if sections else ''
    first_func = ''
    fm = re.search(r'(?m)^\s*功能\s*[:：]\s*(.+?)\s*$', first_block)
    if fm:
        first_func = fm.group(1).strip()
    first_intro = bool(INTRO_FUNCTION_RE.search(first_title + '\n' + first_func))

    return {
        'target_platform_raw': platform_raw,
        'target_platform': _normalize_platform(platform_raw),
        'payment_suggestion': payment,
        'payment_sections': pay_nums,
        'first_section_title': first_title,
        'first_section_function': first_func,
        'first_section_has_intro': first_intro,
        'has_body': bool((body_text or '').strip()),
    }


def _check_platform_contract(contract, outline_section_count, body_text='', audit_context=None):
    """检查平台/导语/付费点交付契约。"""
    actions = []
    status = 'OK'

    def fail(msg):
        nonlocal status
        actions.append(msg)
        status = 'FAIL'

    def warn(msg):
        nonlocal status
        actions.append(msg)
        if status != 'FAIL':
            status = 'WARN'

    if not contract.get('target_platform_raw'):
        fail('设定.md 缺少「目标平台」（番茄/小程序/知乎/generic，投稿平台必须先定）')
    paywall_required = True
    strict_opening_required = True
    if audit_context:
        thresholds = audit_context.get('thresholds') or {}
        paywall_required = bool(thresholds.get('paywall_required'))
        strict_opening_required = bool(thresholds.get('strict_opening_required'))
    if not contract.get('payment_suggestion'):
        if paywall_required:
            fail('小节大纲.md 缺少「付费点建议」（当前审核画像要求写明第 N 节末卡什么信息）')
        else:
            actions.append('小节大纲.md 未写「付费点建议」；当前审核画像不强制付费点，仅作平台化提醒')
    elif not contract.get('payment_sections'):
        if paywall_required:
            fail('付费点建议未检测到「第 N 节」节号，无法校验卡点位置')
        else:
            actions.append('付费点建议未检测到「第 N 节」节号；当前审核画像不强制付费点，仅提示')

    count = int(outline_section_count or 0)
    for n in contract.get('payment_sections') or []:
        if n < 1 or (count and n > count):
            fail(f'付费点建议节号越界：第 {n} 节（大纲共 {count} 节）')
        elif count and n == count:
            if paywall_required:
                warn(f'付费点建议卡在最后一节（第 {n} 节）；短篇投放通常应更早卡付费点')
            else:
                actions.append(f'付费点建议卡在最后一节（第 {n} 节）；当前审核画像不强制付费点，仅提示')

    if not contract.get('first_section_has_intro'):
        if strict_opening_required:
            warn('小节大纲.md 第一节功能未标明导语/开局/爆点，开篇留人契约不清晰')
        else:
            actions.append('小节大纲.md 第一节功能未标明导语/开局/爆点；当前审核画像不强制，但建议写清开篇承诺')

    if body_text and body_text.strip():
        if opening_check is None:
            warn('无法导入 opening_check.py，未能复用 strict_opening 检查')
        else:
            opening = opening_check.analyze(body_text)
            contract['opening_check'] = {
                'verdict': opening.get('verdict'),
                'rating': opening.get('rating'),
                'strict_opening': bool(opening.get('strict_opening')),
                'score': opening.get('score'),
                'actions': opening.get('actions') or [],
            }
            if not opening.get('strict_opening'):
                if strict_opening_required:
                    warn('正文开头未达 strict_opening（当前审核画像要求前 100 字事件密度/前三句留人）')
                else:
                    actions.append('正文开头未达 strict_opening；当前审核画像不强制证据流开头，但仍建议增强首屏张力')

    return dict(status=status, actions=actions)


def _read_file(filepath):
    """读取文件，失败返回 None。"""
    try:
        with open(filepath, encoding='utf-8', errors='ignore') as f:
            return f.read()
    except Exception:
        return None


def _check_setting(text):
    """检查设定.md：## 基本信息 + 4 字段非空 + ## 资料库引用。"""
    actions = []
    missing_fields = []
    has_ref = False

    if '## 基本信息' not in text:
        actions.append('设定.md 缺少 ## 基本信息 段落')
        missing_fields = list(SETTING_FIELDS)
        return dict(status='FAIL', missing_fields=missing_fields,
                    has_ref=False, actions=actions)

    for field in SETTING_FIELDS:
        if re.search(rf'(?m)^\s*[-*•]?\s*{re.escape(field)}\s*[:：][ \t]*\S', text):
            continue
        if re.search(rf'##\s*{re.escape(field)}\s*\n+\s*\S', text):
            continue
        missing_fields.append(field)
        actions.append(f'设定.md 字段「{field}」缺失或为空')

    for section in SETTING_REQUIRED_SECTIONS:
        heading_re = rf'^##\s*{re.escape(section)}(?:\s*[／/]\s*[^#\n]+)?\s*$'
        m = re.search(heading_re, text, re.MULTILINE)
        if not m:
            missing_fields.append(section)
            actions.append(f'设定.md 缺少 ## {section} 段落')
            continue
        rest = text[m.end():]
        m2 = re.search(r'\n##\s+\S', rest)
        block = rest[:m2.start()] if m2 else rest
        if not re.search(r'[一-鿿A-Za-z0-9]', block):
            missing_fields.append(section)
            actions.append(f'设定.md ## {section} 段落为空')

    if not REF_HEADER_RE.search(text):
        missing_fields.append('资料库引用')
        actions.append('设定.md 缺少 ## 资料库引用 段落（写稿前必填，见 chaiku_retrieval.md）')
    elif not REF_A_RE.search(text):
        missing_fields.append('资料库引用')
        actions.append('设定.md「资料库引用」缺少 ### A 主对标')
    else:
        m = REF_HEADER_RE.search(text)
        rest = text[m.end():]
        m2 = re.search(r'\n##\s+\S', rest)
        block = rest[:m2.start()] if m2 else rest
        if not REF_ITEM_RE.search(block):
            missing_fields.append('资料库引用')
            actions.append(
                '设定.md「资料库引用」A/B/C 下无有效条目'
                '（须含 chaiku/…_副本/、local://…_副本/ 或 assets/sample_ 路径）'
            )
        else:
            has_ref = True

    status = 'FAIL' if missing_fields else 'OK'
    return dict(status=status, missing_fields=missing_fields,
                has_ref=has_ref, actions=actions)


def _split_outline_sections(text):
    matches = list(SECTION_RE.finditer(text))
    out = []
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        out.append((int(m.group(1)), text[start:end]))
    return out


def _check_outline(text):
    """检查小节大纲.md：## 整体结构 + ≥1 个 ###N. + 每节关键字段。"""
    actions = []
    if '## 整体结构' not in text:
        actions.append('小节大纲.md 缺少 ## 整体结构 段落')
        return dict(status='FAIL', section_count=0, actions=actions)
    sections = _split_outline_sections(text)
    if not sections:
        actions.append('小节大纲.md 未检测到 ###N. 节标记')
        return dict(status='FAIL', section_count=0, actions=actions)
    missing_by_section = {}
    for num, block in sections:
        missing = []
        for label, aliases in OUTLINE_REQUIRED_GROUPS.items():
            if not any(re.search(rf'{re.escape(alias)}\s*[:：]', block) for alias in aliases):
                missing.append(label)
        if missing:
            missing_by_section[str(num)] = missing
            actions.append(f'小节大纲.md 第 {num} 节缺少字段：{ " / ".join(missing) }')
    status = 'FAIL' if missing_by_section else 'OK'
    return dict(status=status, section_count=len(sections), missing_fields=missing_by_section, actions=actions)


def _check_body(text):
    """检查正文.md：≥1 个 ###N. + 无空行。"""
    actions = []
    sections = SECTION_RE.findall(text)
    if not sections:
        actions.append('正文.md 未检测到 ###N. 节标记')
        return dict(status='FAIL', section_count=0, has_empty_lines=False, actions=actions)
    has_empty = EMPTY_LINE_RE.search(text) is not None
    if has_empty:
        actions.append('正文.md 存在空行（相邻段落间不应有空行）')
    status = 'WARN' if has_empty else 'OK'
    return dict(status=status, section_count=len(sections),
                has_empty_lines=has_empty, actions=actions)


def _check_labels(filepath, vocab_path):
    """检查标签.txt：恰好 8 个 + 全命中词表。"""
    actions = []
    text = _read_file(filepath)
    if text is None:
        actions.append('标签.txt 读取失败')
        return dict(status='FAIL', label_count=0, matched=[], unmatched=[], actions=actions)

    labels = LABEL_RE.findall(text)
    label_count = len(labels)

    if label_count != 8:
        actions.append(f'标签.txt 标签数量为 {label_count}，应为 8 个')

    vocab = vocab_path or os.path.join(HERE, '..', 'references', '标签词表.md')
    cmd = [sys.executable, os.path.join(HERE, 'label_check.py'),
           filepath, '--vocab', vocab, '--json']
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        lc_data = json.loads(out.stdout) if out.stdout.strip() else {}
    except Exception as e:
        lc_data = {}
        actions.append(f'标签词表校验异常：{e}')

    matched = lc_data.get('matched', [])
    unmatched = lc_data.get('unmatched', [])
    if unmatched:
        actions.append(f'标签未命中词表：{", ".join(unmatched)}')

    if label_count != 8 or unmatched:
        status = 'WARN'
    else:
        status = 'OK'
    return dict(status=status, label_count=label_count,
                matched=matched, unmatched=unmatched, actions=actions)


def _has_retrieve_result(text):
    """是否含 chaiku_retrieve 的 selected_names / selected JSON。"""
    if re.search(r'selected_names\s*[:：]', text):
        return True
    if re.search(r'"selected_names"\s*:', text):
        return True
    if re.search(r'"selected"\s*:\s*\[', text) and '_副本' in text:
        return True
    return False


def _check_checkpoint(text):
    """过程检查点：强制文件内容质量（存在性由外层处理）。"""
    actions = []
    markers_ok = []
    markers_missing = []
    if not text or not text.strip():
        return dict(
            status='FAIL',
            markers_ok=[],
            markers_missing=list(CHECKPOINT_MARKERS),
            has_retrieve=False,
            has_excerpt=False,
            actions=['过程检查点.md 为空'],
        )

    for m in CHECKPOINT_MARKERS:
        if m in text:
            markers_ok.append(m)
        else:
            markers_missing.append(m)
            actions.append(f'过程检查点.md 缺少字段：{m}')

    has_retrieve = _has_retrieve_result(text)
    if not has_retrieve:
        actions.append(
            '过程检查点.md 缺少 chaiku_retrieve 检索结果'
            '（须含 selected_names 或完整 JSON，见 chaiku_retrieve.py --json）'
        )

    has_excerpt = bool(re.search(r'原文摘录', text)) and bool(
        re.search(r'[「\"“][^」\"”]{8,}[」\"”]', text)
    )
    if not has_excerpt:
        actions.append('过程检查点.md 缺少有效原文摘录（≥8 字引号）')

    # 硬失败：缺关键 marker 或无检索
    hard = bool(markers_missing) or (not has_retrieve)
    # 仅缺摘录 → WARN（process_guard 会再硬拦）
    if hard:
        status = 'FAIL'
    elif not has_excerpt:
        status = 'WARN'
    else:
        status = 'OK'

    return dict(
        status=status,
        markers_ok=markers_ok,
        markers_missing=markers_missing,
        has_retrieve=has_retrieve,
        has_excerpt=has_excerpt,
        actions=actions,
    )


def _load_plan_chapters(directory):
    """读取选题计划章数（复用 process_guard.load_writing_plan）。"""
    try:
        from process_guard import load_writing_plan
        plan = load_writing_plan(Path(directory))
    except Exception:
        plan = {}
    if plan and plan.get('chapters') is not None:
        return int(plan['chapters']), plan.get('source') or 'plan'
    return None, None


def check_delivery(directory, vocab_path=None, audit_profile=None, genre=None, platform=None, require_named_dir=False):
    """校验交付目录 5 件套完整性 + 选题 plan 章数对齐。"""
    actions = []
    files = {}
    verdict = 'PASS'
    body_sections = None
    outline_sections = None
    texts = {}

    for fname in REQUIRED_FILES:
        fpath = os.path.join(directory, fname)
        text = _read_file(fpath)

        if text is None:
            files[fname] = dict(status='FAIL', error='文件缺失')
            actions.append(f'{fname} 文件缺失')
            verdict = 'FAIL'
            continue
        texts[fname] = text

        if fname == '设定.md':
            r = _check_setting(text)
        elif fname == '小节大纲.md':
            r = _check_outline(text)
            outline_sections = r.get('section_count')
        elif fname == '正文.md':
            r = _check_body(text)
            body_sections = r.get('section_count')
        elif fname == '标签.txt':
            r = _check_labels(fpath, vocab_path)
        elif fname == '过程检查点.md':
            r = _check_checkpoint(text)
        else:
            r = dict(status='OK', actions=[])

        files[fname] = {k: v for k, v in r.items() if k != 'actions'}
        for a in r.get('actions', []):
            actions.append(a)

        if r['status'] == 'FAIL':
            verdict = 'FAIL'
        elif r['status'] == 'WARN' and verdict != 'FAIL':
            verdict = 'WARN'

    if body_sections is not None and outline_sections is not None and body_sections != outline_sections:
        actions.append(
            f'正文节数 {body_sections} ≠ 小节大纲节数 {outline_sections}（须大纲/正文一一对应）'
        )
        files['正文.md'] = dict(files.get('正文.md') or {}, status='FAIL', outline_mismatch=True)
        files['小节大纲.md'] = dict(files.get('小节大纲.md') or {}, status='FAIL', body_mismatch=True)
        verdict = 'FAIL'

    if '设定.md' in texts and '小节大纲.md' in texts:
        platform_contract = _extract_platform_contract(
            texts.get('设定.md', ''),
            texts.get('小节大纲.md', ''),
            texts.get('正文.md', ''),
        )
        audit_context = None
        if profile_resolver is not None:
            try:
                audit_context = profile_resolver.resolve_audit_context(
                    delivery=directory,
                    audit_profile=audit_profile,
                    genre=genre,
                    platform=platform or platform_contract.get('target_platform_raw') or platform_contract.get('target_platform'),
                    setting_text=texts.get('设定.md', ''),
                    outline_text=texts.get('小节大纲.md', ''),
                    body_text=texts.get('正文.md', ''),
                )
                platform_contract['audit_profile'] = audit_context.get('profile_id')
            except Exception:
                audit_context = None
        pc_result = _check_platform_contract(
            platform_contract,
            outline_sections,
            texts.get('正文.md', ''),
            audit_context=audit_context,
        )
        platform_contract['status'] = pc_result['status']
        platform_contract['actions'] = pc_result.get('actions') or []
        for a in pc_result.get('actions') or []:
            actions.append(a)
        if pc_result['status'] == 'FAIL':
            verdict = 'FAIL'
        elif pc_result['status'] == 'WARN' and verdict != 'FAIL':
            verdict = 'WARN'
    else:
        platform_contract = {'status': 'FAIL', 'actions': ['缺少设定.md 或小节大纲.md，无法校验平台交付契约']}

    naming = {'status': 'UNAVAILABLE', 'actions': []}
    if delivery_naming is not None:
        naming = delivery_naming.build_delivery_naming_status(Path(directory))
        if require_named_dir and not naming.get('matches'):
            verdict = 'FAIL'
            actions.append('交付目录名必须等于 设定.md 标题生成的书名目录名')
            for a in (naming.get('actions') or [])[:4]:
                actions.append(a)
    elif require_named_dir:
        verdict = 'FAIL'
        actions.append('delivery_naming 模块不可用，无法校验交付目录名是否等于小说名')

    # 选题 plan 章数 vs 大纲/正文
    plan_ch, plan_src = _load_plan_chapters(directory)
    plan_info = {'chapters': plan_ch, 'source': plan_src}
    if plan_ch is not None:
        if body_sections is not None and body_sections != plan_ch:
            actions.append(
                f'正文节数 {body_sections} ≠ 选题计划 {plan_ch} 章（{plan_src}；'
                f'须写满 plan，禁止少写/擅自加章）'
            )
            files['正文.md'] = dict(files.get('正文.md') or {}, status='FAIL', plan_mismatch=True)
            verdict = 'FAIL'
        if outline_sections is not None and outline_sections < plan_ch:
            actions.append(
                f'小节大纲节数 {outline_sections} < 选题计划 {plan_ch} 章（{plan_src}）'
            )
            files['小节大纲.md'] = dict(
                files.get('小节大纲.md') or {}, status='FAIL', plan_mismatch=True
            )
            verdict = 'FAIL'

    return dict(
        directory=directory,
        verdict=verdict,
        files=files,
        actions=actions,
        writing_plan=plan_info,
        platform_contract=platform_contract,
        naming=naming,
    )


def main():
    ap = argparse.ArgumentParser(description='交付校验（5 件套：含过程检查点）')
    ap.add_argument('directory', help='交付目录路径')
    ap.add_argument('--vocab', default=None,
                    help='标签词表路径（默认 references/标签词表.md）')
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    ap.add_argument('--audit-profile', default=None, help='审核画像：auto/generic_short/social_evidence_miniapp/...')
    ap.add_argument('--genre', default=None, help='题材/频向覆盖')
    ap.add_argument('--platform', default=None, help='平台覆盖：fanqie/miniapp/zhihu/generic')
    ap.add_argument('--require-named-dir', action='store_true', help='要求当前目录名等于 设定.md 标题生成的书名目录名')
    args = ap.parse_args()

    result = check_delivery(
        args.directory,
        args.vocab,
        args.audit_profile,
        args.genre,
        args.platform,
        require_named_dir=args.require_named_dir,
    )

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    print(f"[{result['verdict']}] {result['directory']}")
    for fname, info in result['files'].items():
        status = info.get('status', 'UNKNOWN')
        print(f"  {fname}: {status}")
    if result['actions']:
        print('行动清单：')
        for a in result['actions']:
            print(f'  • {a}')


if __name__ == '__main__':
    main()
