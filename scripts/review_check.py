#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多视角对抗式审查（solo 模式）—— 4 视角确定性扫描 + Findings Schema + verdict。

借鉴 oh-story story-review 的多视角审查能力，适配 super-fanqie-writer 的 solo 架构：
不 spawn agent，主线程 inline 执行确定性 grep 扫描，LLM 做深度语义审查时参考本脚本输出。

4 视角：
  - 结构：9 节骨架完整性 + 证据阶梯 + 公开反杀 + 书面清算
  - 角色：人物弧线 + 对白合理性 + 反派互咬
  - 文字：去 AI 化 + 短句节奏 + 感官细节
  - 一致性：伏笔回填 + 时间线 + 物件跨节连续

Findings Schema（severity S1-S4 / category / location / evidence / issue / fix）：
  severity: S1(破坏主线/角色/世界规则) / S2(明显影响章节效果) / S3(局部质量问题) / S4(风格微调)
  category: structure | character | prose | consistency | format

verdict 阈值：
  - PASS：S1/S2 命中 0-2 处
  - WARN：S2/S3 命中 3-5 处
  - FAIL：出现 S1 或 S3 命中 ≥6 处

退出码语义：advisory，FAIL 仍 exit 0，不阻断 CI。

用法：
  python3 review_check.py 成稿.txt
  python3 review_check.py 成稿.txt --json
  python3 review_check.py 成稿.txt --sections 9
"""
import sys
import os
import re
import json
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

try:
    import profile_resolver
except Exception:  # pragma: no cover - 旧环境保持原审查口径
    profile_resolver = None

# ---------- 共享 CJK 模块 ----------
try:
    from utils_cjk import SECTION_RE, split_sections, count_chars
except Exception:  # pragma: no cover - 兜底
    SECTION_RE = re.compile(r'^###(\d+)\.', re.MULTILINE)

    def split_sections(text):
        matches = list(SECTION_RE.finditer(text))
        if not matches:
            return []
        out = []
        for i, m in enumerate(matches):
            num = int(m.group(1))
            le = text.find('\n', m.start())
            cs = le + 1 if le != -1 else len(text)
            ce = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            out.append((num, text[cs:ce]))
        return out

    def count_chars(text):
        return len(re.findall(r'[\u4e00-\u9fff\u3400-\u4dbf]', text)) + len(re.findall(r'[A-Za-z0-9]+', text))


# ---------- 结构视角 ----------
# 9 节骨架期望节数（super-fanqie-writer 默认 9 节大纲）
DEFAULT_SECTIONS = 9

PLATFORM_ALIASES = {
    'fanqie': ('番茄', '番茄短篇', 'tomato', 'fanqie'),
    'miniapp': ('小程序', '小程序短篇', 'miniapp', 'mini_app', 'duanju'),
    'zhihu': ('知乎', '盐言', 'zhihu', 'yanyan'),
    'generic': ('通用', 'generic', 'general'),
}
PLATFORM_RUBRIC = {
    'fanqie': '番茄短篇：强开头、证据阶梯、节尾翻页、公开反杀、书面清算',
    'miniapp': '小程序短篇：前三句爆点、早付费点、强卡点、连续反转、爽感清算',
    'zhihu': '知乎/盐言：生活化违和、信息差、延迟揭示、因果可信、反转回扣',
    'generic': '通用短篇：结构完整、冲突清晰、人物动机自洽、文字不过度模板化',
}


def normalize_platform(value):
    """归一平台名；未知非空平台降级 generic。"""
    raw = (value or '').strip().strip('`"“” ').lower()
    if not raw:
        return 'generic'
    for key, aliases in PLATFORM_ALIASES.items():
        for alias in aliases:
            if alias.lower() in raw:
                return key
    return 'generic'


def _extract_field_line(text, field):
    m = re.search(rf'(?m)^\s*(?:[-*•]\s*)?{re.escape(field)}\s*[:：]\s*(.+?)\s*$', text or '')
    if not m:
        return ''
    return m.group(1).strip().strip('。')


def extract_platform_from_setting(setting_text):
    """从设定.md 抽取目标平台。"""
    return _extract_field_line(setting_text or '', '目标平台')


def _payment_suggestion(outline_text):
    return _extract_field_line(outline_text or '', '付费点建议')


def _tail_has_page_turn(tail):
    return bool(re.search(r'[？\?！!]|(手机|门|消息|电话|忽然|突然|却|竟|名单|证据|转账|录音|监控|弹出|跪下|报警).{0,16}$', tail or ''))


# 证据阶梯关键词（证据媒介）
EVIDENCE_KEYWORDS = [
    '聊天记录', '礼簿', '账册', '账本', '监控', '录像', '转账记录', '短信',
    '通话记录', '快递', '收据', '发票', '照片', '截图', '病历', '报告',
]

# 公开反杀关键词
PUBLIC_REVERSAL_KEYWORDS = [
    '当众', '婚礼', '婚宴', '公开', '台上', '全场', '众人面前', '亲戚面前',
    '家长面前', '当街', '会议', '发布会',
]

# 书面清算关键词
WRITTEN_SETTLEMENT_KEYWORDS = [
    '协议', '离婚', '报警', '立案', '起诉', '传票', '解除', '合同', '退婚',
    '签字', '公证', '保全', '冻结', '赔偿', '清算',
]


def scan_structure(text, sections, expected_sections=DEFAULT_SECTIONS, audit_context=None):
    """结构视角扫描：节骨架 + 题材自适应锚点 / 证据阶梯。

    Returns:
        list: findings，每条为 dict(severity, category, location, evidence, issue, fix)。
    """
    findings = []
    thresholds = (audit_context or {}).get('thresholds') or {}
    social_strict = bool(thresholds.get('early_evidence_required') or thresholds.get('public_reversal_required'))

    # 1. 节骨架完整性
    section_count = len(sections)
    if section_count == 0:
        findings.append(dict(
            severity='S2', category='structure',
            location='全文', evidence='未检测到 ###N. 节标记',
            issue='正文缺少 9 节骨架标记，无法按节定位问题',
            fix='用 assets/outline_template.md 的 9 节骨架补 ###N. 节标记'))
    elif section_count < expected_sections:
        findings.append(dict(
            severity='S3', category='structure',
            location=f'全文（共 {section_count} 节）',
            evidence=f'检测到 {section_count} 节，期望 {expected_sections} 节',
            issue=f'节数不足，9 节骨架未完整（缺 {expected_sections - section_count} 节）',
            fix=f'补足缺失的节，或确认大纲确为 {section_count} 节（非标结构）'))
    elif section_count > expected_sections + 2:
        findings.append(dict(
            severity='S4', category='structure',
            location=f'全文（共 {section_count} 节）',
            evidence=f'检测到 {section_count} 节，超过默认 {expected_sections} 节',
            issue='节数偏多，可能结构松散或有过渡节注水',
            fix='检查是否有可合并的过场节，保持节奏紧凑'))

    # 2. 证据阶梯 / 关键锚点：世情证据流 hard；通用短篇只做锚点兑现提醒。
    if sections:
        first_third = sections[0][1] + (sections[1][1] if len(sections) > 1 else '')
    else:
        first_third = text[:len(text) // 3]
    has_evidence = any(kw in first_third for kw in EVIDENCE_KEYWORDS)
    evidence_types = sum(1 for kw in EVIDENCE_KEYWORDS if kw in text)
    has_public = any(kw in text for kw in PUBLIC_REVERSAL_KEYWORDS)
    has_settlement = any(kw in text for kw in WRITTEN_SETTLEMENT_KEYWORDS)

    if social_strict:
        if not has_evidence:
            findings.append(dict(
                severity='S2', category='structure',
                location='前 1-2 节', evidence='前 1/3 未出现证据媒介关键词',
                issue='开头未亮可见证据（聊天记录/礼簿/账册/监控），违反世情证据流「开场亮证据」',
                fix='前 1-2 节植入证据媒介，冲突靠证据推动而非情绪宣泄'))
        if evidence_types < 2:
            findings.append(dict(
                severity='S3', category='structure',
                location='全文', evidence=f'证据类型 {evidence_types} 种',
                issue='证据阶梯单薄，冲突未层层加码（应 ≥2 种证据递进）',
                fix='设计 2-3 层证据递进（如 聊天记录 → 转账记录 → 监控）'))
        if not has_public:
            findings.append(dict(
                severity='S2', category='structure',
                location='全文', evidence='未出现公开反杀场景关键词',
                issue='缺少公开反杀（当众/婚礼/公开场合），反杀不够体面致命',
                fix='把反杀高潮放到公开场合（婚礼/会议/当街），体面致命'))
        if not has_settlement:
            findings.append(dict(
                severity='S3', category='structure',
                location='结尾', evidence='未出现书面清算关键词',
                issue='结尾缺书面清算（协议/离婚/报警/起诉），余韵不足',
                fix='结尾给确定性清算动作（签字/报警/协议）+ 一个小动作余韵'))
    else:
        anchors = list(((audit_context or {}).get('lexicons') or {}).get('anchor_terms') or [])
        if not anchors:
            anchors = ['线索', '能力', '规则', '禁忌', '信物', '身份', '系统', '弹幕', '秘密', '证据']
        anchor_hits = [w for w in anchors if w and w in text]
        if not anchor_hits and count_chars(text) > 1000:
            findings.append(dict(
                severity='S4', category='structure',
                location='全文', evidence='未检测到通用关键锚点词',
                issue='关键锚点不够可见，读者可能抓不住本篇承诺',
                fix='让线索、能力、规则、关系信物、身份标记等至少一种锚点贯穿前中后段'))

    return findings


# ---------- 角色视角 ----------
# 对白标签（AI 腔高密信号）
DIALOGUE_TAGS = ['说道', '问道', '笑道', '怒道', '冷道', '叹道', '喊道', '答道', '回道', '低声道']

# 反派互咬关键词
VILLAIN_CONFLICT_KEYWORDS = ['互咬', '反咬', '推卸', '甩锅', '内斗', '狗咬狗', '拆台', '翻脸']


def scan_character(text, sections):
    """角色视角扫描：对白合理性 + 反派互咬 + 人物弧线。

    Returns:
        list: findings。
    """
    findings = []

    # 1. 对白标签密度（AI 腔信号）
    dialogue_count = text.count('"') + text.count('"') + text.count('「')
    tag_count = sum(text.count(tag) for tag in DIALOGUE_TAGS)
    if dialogue_count > 10 and tag_count > 0:
        density = tag_count / (dialogue_count / 2)  # 每对引号算 1 句对话
        if density > 0.5:
            findings.append(dict(
                severity='S3', category='character',
                location='全文', evidence=f'对话标签 {tag_count} 个 / 对话约 {dialogue_count // 2} 句，密度 {density:.0%}',
                issue='对话标签密度过高（>50%），机械感强，AI 腔信号',
                fix='用动作/上下文替代「说道/问道」，60%+ 对话无标签'))
        elif density > 0.3:
            findings.append(dict(
                severity='S4', category='character',
                location='全文', evidence=f'对话标签密度 {density:.0%}',
                issue='对话标签偏多（30-50%），建议部分用动作替代',
                fix='高频标签改用动作穿插（「她喝了口水。『然后呢？』」）'))

    # 2. 反派互咬
    has_villain_conflict = any(kw in text for kw in VILLAIN_CONFLICT_KEYWORDS)
    if not has_villain_conflict:
        findings.append(dict(
            severity='S4', category='character',
            location='全文', evidence='未出现反派互咬/内斗关键词',
            issue='反派互咬/自噬缺失，反杀层次可加强',
            fix='设计反派互相推卸/拆台，让施害者自食其果（见 casebook.md）'))

    # 3. 人物弧线：主角应有从「被动」到「主动反击」的转变
    passive_signals = ['不知道', '不明白', '愣住', '发呆', '颤抖']
    active_signals = ['翻出', '亮出', '报警', '起诉', '当众', '退婚', '签字', '清算']
    passive_count = sum(text.count(s) for s in passive_signals)
    active_count = sum(text.count(s) for s in active_signals)
    if passive_count > 0 and active_count == 0:
        findings.append(dict(
            severity='S2', category='character',
            location='全文', evidence=f'被动信号 {passive_count} 处，主动反击信号 0 处',
            issue='主角全程被动，缺少主动反击，人物弧线不完整',
            fix='后段安排主角主动反杀动作（翻账/报警/当众揭穿）'))

    return findings


# ---------- 文字视角 ----------
# AI 模板词（与 audit_check SOFT 同源 + 扩展）
AI_TEMPLATE_WORDS = [
    '心中一惊', '心中一震', '心头一紧', '鼻子一酸', '眼角湿润', '眼眶一红',
    '瞳孔骤缩', '瞳孔紧缩', '心跳漏了一拍', '呼吸一滞', '浑身一颤',
    '如坠冰窟', '如遭雷击', '大脑一片空白', '血液仿佛凝固', '眼泪夺眶而出',
    '眼泪不争气', '命运的齿轮', '时代的尘埃', '细思极恐', '不得不说',
    '眼中闪过', '嘴角勾起', '缓缓', '不禁', '微微', '仿佛', '犹如', '宛若',
]

# 破折号/省略号（正文不保留）
EM_DASH = re.compile(r'——|—|——')
ELLIPSIS = re.compile(r'……|\.\.\.')
# 否定翻转句式（最毒 AI 句式）
NEGATION_FLIP = re.compile(r'不是.{1,15}[，,]\s*(而)?是')


def scan_prose(text, sections):
    """文字视角扫描：去 AI 化 + 短句节奏 + 感官细节。

    Returns:
        list: findings。
    """
    findings = []

    # 1. AI 模板词
    ai_hits = []
    for w in AI_TEMPLATE_WORDS:
        c = text.count(w)
        if c > 0:
            ai_hits.append((w, c))
    if ai_hits:
        # 按 density 判 severity
        total = sum(c for _, c in ai_hits)
        if total >= 5:
            sev = 'S2'
        elif total >= 3:
            sev = 'S3'
        else:
            sev = 'S4'
        hits_str = '、'.join(f'{w}({c})' for w, c in ai_hits[:5])
        findings.append(dict(
            severity=sev, category='prose',
            location='全文', evidence=hits_str,
            issue=f'AI 模板词命中 {total} 处，去 AI 化不彻底',
            fix='用具体动作/物件/对话替代模板词（见 deai_methods.md）'))

    # 2. 破折号/省略号
    dash_count = len(EM_DASH.findall(text))
    ellipsis_count = len(ELLIPSIS.findall(text))
    if dash_count > 0 or ellipsis_count > 0:
        sev = 'S3' if (dash_count + ellipsis_count) >= 3 else 'S4'
        findings.append(dict(
            severity=sev, category='prose',
            location='全文', evidence=f'破折号 {dash_count} 处，省略号 {ellipsis_count} 处',
            issue='正文残留破折号/省略号，应用动作/短句/逗号替代',
            fix='破折号改逗号/句号/动作，省略号改动作停顿或换行'))

    # 3. 否定翻转句式（最毒）
    neg_hits = NEGATION_FLIP.findall(text)
    if neg_hits:
        sev = 'S2' if len(neg_hits) >= 2 else 'S3'
        findings.append(dict(
            severity=sev, category='prose',
            location='全文', evidence=f'否定翻转句式 {len(neg_hits)} 处',
            issue='「不是A，而是B」否定翻转是最毒 AI 句式',
            fix='直接写 B 或用动作/细节呈现，删否定铺垫'))

    # 4. 感官细节：检查是否有具体物件/动作（正向检查，缺失才报）
    sensory_keywords = ['手', '眼', '脸', '声音', '光', '门', '桌', '杯', '手机', '纸']
    sensory_count = sum(text.count(k) for k in sensory_keywords)
    char_count = count_chars(text)
    if char_count > 1000 and sensory_count < char_count * 0.01:
        findings.append(dict(
            severity='S4', category='prose',
            location='全文', evidence=f'感官/物件词 {sensory_count} 处 / {char_count} 字',
            issue='感官细节偏少，代入感不足',
            fix='增加具体物件/身体动作承载情绪（见 pacing_conflict.md）'))

    return findings


# ---------- 一致性视角 ----------


def scan_consistency(text, sections):
    """一致性视角扫描：伏笔回填 + 时间线 + 物件跨节连续。

    Returns:
        list: findings。
    """
    findings = []

    if len(sections) < 2:
        return findings  # 单节无法做跨节检查

    # 1. 物件跨节连续：前段出现的物件，后段应回扣
    # 提取前半段和后半段的高频名词候选
    first_half = ''.join(s[1] for s in sections[:len(sections) // 2])
    second_half = ''.join(s[1] for s in sections[len(sections) // 2:])

    # 贯穿道具候选（前段出现的具体物件）
    prop_candidates = []
    for kw in ['手机', '戒指', '礼簿', '账册', '照片', '钥匙', '日记', '信', '合同', '项链']:
        if kw in first_half:
            prop_candidates.append(kw)

    # 检查后段是否回扣
    unresolved = [kw for kw in prop_candidates if kw not in second_half]
    if len(unresolved) >= 2:
        sev = 'S3' if len(unresolved) >= 3 else 'S4'
        findings.append(dict(
            severity=sev, category='consistency',
            location='跨节', evidence=f'前段出现后段未回扣的物件：{"、".join(unresolved)}',
            issue='物件跨节断线，贯穿道具未回扣',
            fix='后段回扣前段植入的物件（贯穿道具第 2/3 次出现）'))

    # 2. 时间线一致性：检查时间标记
    time_markers_first = re.findall(r'[昨今明前]\w*[天日年]|上?\w*月|\d+年|前.*?后', first_half)
    time_markers_second = re.findall(r'[昨今明前]\w*[天日年]|上?\w*月|\d+年|前.*?后', second_half)
    # 如果前段有「昨天」后段有「今天」属正常递进；倒退才报
    if '昨天' in second_half and '今天' in first_half and '昨天' not in first_half:
        findings.append(dict(
            severity='S3', category='consistency',
            location='跨节', evidence='前段「今天」后段「昨天」，时间倒退',
            issue='时间线可能不自洽（前段已到今天，后段退回昨天）',
            fix='核对时间线，确保前后段时间递进不倒退'))

    # 3. 伏笔回填：前段疑问/悬念后段应有交代
    # 简化检查：前段「？」后段应有对应解答关键词
    questions_first = first_half.count('？') + first_half.count('?')
    if questions_first >= 3:
        # 后段是否有揭示性词
        reveal_keywords = ['原来', '其实', '真相', '发现', '才知道', '才知道', '拆穿', '揭穿']
        has_reveal = any(kw in second_half for kw in reveal_keywords)
        if not has_reveal:
            findings.append(dict(
                severity='S4', category='consistency',
                location='跨节', evidence=f'前段疑问 {questions_first} 处，后段无揭示性词',
                issue='伏笔/悬念未回填，前段提问后段无交代',
                fix='后段用「原来/其实/真相/发现」等回填前段悬念'))

    return findings


# ---------- 平台视角 ----------


def scan_platform(text, sections, platform, setting_text='', outline_text=''):
    """平台化 rubric 扫描；保持 Findings Schema，不做 LLM 审查。"""
    platform = normalize_platform(platform or extract_platform_from_setting(setting_text))
    findings = []

    try:
        import opening_check
        opening = opening_check.analyze(text)
    except Exception:
        opening = {}

    if platform in ('fanqie', 'miniapp'):
        if opening and not opening.get('strict_opening'):
            findings.append(dict(
                severity='S2', category='platform',
                location='开头前三句/前100字',
                evidence=f"rating={opening.get('rating')} strict_opening={opening.get('strict_opening')}",
                issue='开头未达短篇投放 strict_opening，前三句/前100字留人不足',
                fix='首句直接抛冲突，前100字同时给证据媒介、动作推进和悬念钩子'))
        pay = _payment_suggestion(outline_text)
        if not pay:
            findings.append(dict(
                severity='S3', category='platform',
                location='小节大纲.md/整体结构', evidence='未检测到「付费点建议」',
                issue='缺少平台化付费点设计，容易写成平铺免费文',
                fix='在整体结构写明「第 N 节末卡什么信息」，并确保正文对应断点'))
        if sections:
            weak = []
            for num, content in sections[:-1]:
                tail = content.strip()[-80:]
                if tail and not _tail_has_page_turn(tail):
                    weak.append(str(num))
            if len(weak) >= max(3, len(sections) // 3):
                findings.append(dict(
                    severity='S3', category='platform',
                    location='节尾翻页', evidence='弱节尾：' + '、'.join(weak[:8]),
                    issue='连续多节节尾缺少翻页动力，短篇投放中段易掉读',
                    fix='每节末用新证据、新人施压、电话/消息突入或反派反咬制造下一节动力'))
    elif platform == 'zhihu':
        first = sections[0][1] if sections else text[:800]
        if not any(w in first for w in ('不对劲', '奇怪', '发现', '原来', '后来', '直到', '没想到', '证据')):
            findings.append(dict(
                severity='S4', category='platform',
                location='开头', evidence='缺少知乎式生活违和/信息差信号',
                issue='知乎/盐言口径下开头的信息差和生活违和感可更强',
                fix='用一个生活细节异常切入，延迟揭示人物关系与真相'))
        if not any(w in text for w in ('原来', '其实', '真相', '才知道', '反而', '直到')):
            findings.append(dict(
                severity='S3', category='platform',
                location='中后段', evidence='缺少揭示/反转词信号',
                issue='知乎/盐言短篇缺少延迟揭示与反转回扣',
                fix='中后段安排一次信息翻面，并用前文细节回扣'))
    else:
        if not sections:
            findings.append(dict(
                severity='S4', category='platform',
                location='全文', evidence='未检测到章节',
                issue='通用平台无法判断分节节奏',
                fix='保留 ###N. 分节，方便审稿定位结构'))

    return findings


# ---------- verdict 计算 ----------

SEVERITY_ORDER = {'S1': 4, 'S2': 3, 'S3': 2, 'S4': 1}


def compute_verdict(findings):
    """根据 findings 的 severity 分布计算 verdict。

    阈值：
      - PASS：S1/S2 命中 0-2 处
      - WARN：S2/S3 命中 3-5 处
      - FAIL：出现 S1 或 S3 命中 ≥6 处

    Args:
        findings: list of finding dicts。

    Returns:
        str: 'PASS' | 'WARN' | 'FAIL'。
    """
    s1 = sum(1 for f in findings if f['severity'] == 'S1')
    s2 = sum(1 for f in findings if f['severity'] == 'S2')
    s3 = sum(1 for f in findings if f['severity'] == 'S3')

    # FAIL：出现 S1 或 S3 ≥6
    if s1 >= 1 or s3 >= 6:
        return 'FAIL'
    # WARN：S2/S3 命中 3-5 处（先于 PASS 检查，避免 5 S3 被误判 PASS）
    if 3 <= (s2 + s3) <= 5:
        return 'WARN'
    # PASS：S1/S2 命中 0-2 处且 S3 < 3
    if (s1 + s2) <= 2 and s3 < 3:
        return 'PASS'
    # 超过 5 处 S2/S3（但未达 S3≥6 的 FAIL 条件）
    return 'FAIL'


def scan(text, expected_sections=DEFAULT_SECTIONS, platform=None, setting_text='', outline_text='', audit_context=None):
    """执行 4 视角 + 可选平台视角扫描，返回 (findings, severity_counts, verdict)。

    Args:
        text: 正文文本。
        expected_sections: 期望节数。
        platform: 投稿平台；None 时按设定.md，仍无则 generic。
        setting_text: 设定.md 内容。
        outline_text: 小节大纲.md 内容。

    Returns:
        tuple: (findings_list, counts_dict, verdict_str)。
    """
    sections = split_sections(text)
    if audit_context is None and profile_resolver is not None:
        try:
            audit_context = profile_resolver.resolve_audit_context(
                setting_text=setting_text,
                outline_text=outline_text,
                body_text=text,
                platform=platform or extract_platform_from_setting(setting_text),
            )
        except Exception:
            audit_context = None
    effective_platform = (audit_context or {}).get('platform_id') or normalize_platform(platform or extract_platform_from_setting(setting_text))
    findings = []
    findings.extend(scan_structure(text, sections, expected_sections, audit_context=audit_context))
    findings.extend(scan_character(text, sections))
    findings.extend(scan_prose(text, sections))
    findings.extend(scan_consistency(text, sections))
    findings.extend(scan_platform(text, sections, effective_platform, setting_text, outline_text))

    # 按 severity 排序（S1 > S2 > S3 > S4）
    findings.sort(key=lambda f: -SEVERITY_ORDER.get(f['severity'], 0))

    counts = {s: sum(1 for f in findings if f['severity'] == s) for s in ['S1', 'S2', 'S3', 'S4']}
    verdict = compute_verdict(findings)
    return findings, counts, verdict


def main():
    ap = argparse.ArgumentParser(
        description='多视角对抗式审查（solo 模式）：4 视角扫描 + Findings Schema + verdict')
    ap.add_argument('files', nargs='+', help='正文文件')
    ap.add_argument('--sections', '--expected-sections', type=int, default=DEFAULT_SECTIONS,
                    help=f'期望节数（默认 {DEFAULT_SECTIONS}）')
    ap.add_argument('--platform', default=None, help='投稿平台：番茄/小程序/知乎/generic')
    ap.add_argument('--audit-profile', default=None, help='审核画像：auto/generic_short/social_evidence_miniapp/...')
    ap.add_argument('--genre', default=None, help='题材/频向覆盖')
    ap.add_argument('--setting', default=None, help='设定.md 路径，用于读取目标平台')
    ap.add_argument('--outline', default=None, help='小节大纲.md 路径，用于读取付费点建议')
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    args = ap.parse_args()

    setting_text = ''
    outline_text = ''
    if args.setting:
        try:
            with open(args.setting, encoding='utf-8', errors='ignore') as f:
                setting_text = f.read()
        except Exception:
            setting_text = ''
    if args.outline:
        try:
            with open(args.outline, encoding='utf-8', errors='ignore') as f:
                outline_text = f.read()
        except Exception:
            outline_text = ''
    audit_context = None
    if profile_resolver is not None:
        try:
            audit_context = profile_resolver.resolve_audit_context(
                audit_profile=args.audit_profile,
                genre=args.genre,
                platform=args.platform or extract_platform_from_setting(setting_text),
                setting_text=setting_text,
                outline_text=outline_text,
            )
        except Exception:
            audit_context = None
    effective_platform = (audit_context or {}).get('platform_id') or normalize_platform(args.platform or extract_platform_from_setting(setting_text))

    results = []
    for fp in args.files:
        try:
            with open(fp, encoding='utf-8', errors='ignore') as f:
                text = f.read()
        except Exception as e:
            results.append(dict(file=fp, verdict='ERR', error=str(e), findings=[]))
            continue

        findings, counts, verdict = scan(
            text,
            args.sections,
            platform=effective_platform,
            setting_text=setting_text,
            outline_text=outline_text,
            audit_context=audit_context,
        )
        results.append(dict(
            file=fp, verdict=verdict,
            platform=effective_platform,
            profile_id=(audit_context or {}).get('profile_id'),
            rubric=PLATFORM_RUBRIC.get(effective_platform, PLATFORM_RUBRIC['generic']),
            severity_counts=counts,
            findings=findings,
            perspectives=dict(
                structure=sum(1 for f in findings if f['category'] == 'structure'),
                character=sum(1 for f in findings if f['category'] == 'character'),
                prose=sum(1 for f in findings if f['category'] == 'prose'),
                consistency=sum(1 for f in findings if f['category'] == 'consistency'),
                platform=sum(1 for f in findings if f['category'] == 'platform'),
            ),
        ))

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return

    for r in results:
        if r['verdict'] == 'ERR':
            print(f"[ERR] {r['file']}\n  读取错误：{r['error']}")
            continue
        print(f"[{r['verdict']}] {r['file']}")
        c = r['severity_counts']
        print(f"  S1:{c['S1']} S2:{c['S2']} S3:{c['S3']} S4:{c['S4']}")
        p = r['perspectives']
        print(f"  平台:{r.get('platform')} rubric:{r.get('rubric')}")
        print(f"  结构:{p['structure']} 角色:{p['character']} 文字:{p['prose']} 一致性:{p['consistency']} 平台:{p.get('platform', 0)}")
        for f in r['findings']:
            print(f"  [{f['severity']}/{f['category']}] {f['location']} — {f['issue']}")
            print(f"    证据：{f['evidence']}")
            print(f"    修法：{f['fix']}")
        if r['verdict'] == 'PASS':
            print('  审查通过 ✅')


if __name__ == '__main__':
    main()
