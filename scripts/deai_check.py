#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""去 AI 7 Gate 检测（solo 模式）—— 7 类 blocking + 量化打分 + verdict。

借鉴 oh-story story-deslop 的 7 Gate 体系，适配 super-fanqie-writer 的 solo 架构：
不 spawn agent，主线程 inline 执行确定性正则扫描。

7 Gate 体系：
  A 禁用词替换 / B 句式去套路 / C 心理外化 / D 节奏打碎 / E 对话去腔调 / F 结尾去升华 / G 去解释腔

deai_check.py 对 Gate B 做 7 类 blocking 确定性检测：
  - not-is-comparison：否定翻转「不是A，(而)是B」
  - em-dash：破折号 —— / — / --
  - voice-contrast：声线反差「声音不大，却带着…」
  - negation-parade：否定排比「没有X，没有Y…」
  - reverse-not-is：反转否定「是A，不是B」
  - trailer-ending：章末预告腔（文末 600 字窗口）
  - quote-emphasis-tic：引号反复强调抽象概念

另做 6 项量化指标打分（禁用词密度/排比段数/心理词占比/对话标签密度/段落句数/重复描写密度）。

verdict 阈值（v2.6 重点项目加严）：
  - PASS：无 blocking + 禁用词 ≤3/千字 + 量化指标无重度
  - WARN：1 处 blocking 或禁用词 3–8/千字 或中度指标偏多
  - FAIL：blocking≥2 或禁用词 >8/千字 或 gate_issues≥3 或出现重度指标

与 audit_check.py 区分：audit 是过审红线（露骨/擦边），deai 是 AI 味量化。
退出码语义：advisory，FAIL 仍 exit 0，不阻断 CI。

用法：
  python3 deai_check.py 成稿.txt
  python3 deai_check.py 成稿.txt --json
"""
import sys
import os
import re
import json
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------- 共享 CJK 模块 ----------
try:
    from utils_cjk import count_chars
except Exception:  # pragma: no cover - 兜底
    def count_chars(text):
        return len(re.findall(r'[\u4e00-\u9fff\u3400-\u4dbf]', text)) + \
               len(re.findall(r'[A-Za-z0-9]+', text))


# ======================================================================
# Gate B：7 类 blocking 确定性检测
# ======================================================================

# 1. 否定翻转句式「不是A，（而）是B」
RE_NOT_IS_COMPARISON = re.compile(
    r'(?:不是|并非|不(?:只|仅)是)[^。！？!?\n，,；;]{1,18}[，,；;]\s*'
    r'(?:(?:而|更|却|只|反而|恰恰)?是)[^。！？!?\n]{1,24}'
)

# 2. 破折号
RE_EM_DASH = re.compile(r'——|—|--+')

# 3. 声线反差腔「声音(并)?不[大高响亮]…[却但偏]」
RE_VOICE_CONTRAST = re.compile(
    r'(?:声音|语气|嗓音|声线|音量)(?:并)?(?:不|没(?:有)?)[^。！？!?\n，,]{0,12}'
    r'(?:大|高|响|重|急|冷|凶|亮|起伏)[^。！？!?\n]{0,18}(?:却|但|偏|反而)'
)

# 4. 否定排比「没有X，没有Y…」/ 「没X，没Y…只是Z」
RE_NEGATION_PARADE_1 = re.compile(r'(?:(?:没有|没)[^。！？!?\n，,；;]{1,14}[，,；;]\s*){2,}')
RE_NEGATION_PARADE_2 = re.compile(
    r'没(?:有)?[^。！？!?\n，,；;]{1,14}[，,；;]\s*'
    r'没(?:有)?[^。！？!?\n，,；;]{1,18}[，,。.;；]'
    r'[^。！？!?\n，,；;]{0,10}(?:只(?:是|会|有)|剩下|留下)')

# 5. 反转否定「是A，不是B」（反序对比腔）
REVERSE_NOT_IS_PREV_EXCLUDE = frozenset([
    '还', '只', '可', '但', '于', '倒', '像', '若', '要', '正', '便',
    '总', '老', '更', '最', '算', '怕', '凡', '或', '即', '自', '竟',
    '原', '本', '仍', '许', '净', '光', '单', '尽', '不', '就', '也',
    '是', '可是', '但是', '不过', '于是', '倒是', '像是', '若是',
    '要是', '正是', '便是', '总是', '老是', '更是', '最是', '算是',
])

RE_REVERSE_NOT_IS = re.compile(
    r'(?<![还只可但于倒像若要正便总老更最算怕凡或即自竟原本仍许净光单尽不就是])'
    r'是([^。！？!?\n，,；;]{1,16})[，,；;]\s*(?:而|却|并)?不是([^。！？!?\n]{1,24})'
)

# 6. 章末预告腔（文末 600 字窗口）
RE_TRAILER_ENDING = re.compile(
    r'没人知道|谁也不知道|谁也没想到|殊不知|'
    r'(?:这|一切)?才刚刚开(?:始|头)|'
    r'(?:真正的)?(?:风暴|报应|清算|噩梦|战争|好戏)(?:才)?(?:刚刚)?(?:开始|来临|降临)|'
    r'正(?:朝着|向着)[^。！？!?\n]{0,24}(?:压|涌|袭|逼|扑)(?:了?过去|了?过来|来)|'
    r'(?<!正式)拉开(?:序幕|帷幕)|'
    r'即将(?:开始|来临|降临)'
)
TRAILER_ENDING_WINDOW = 600

# 7. 引号强调抽象概念：「真相」「答案」「审判」反复点题式强调
QUOTE_EMPHASIS_RE = re.compile(r'[「『“"]([^「」『』“”"\n]{2,12})[」』”"]')
QUOTE_EMPHASIS_ABSTRACT = re.compile(
    r'真相|答案|审判|代价|命运|报应|救赎|深渊|光|黑暗|牢笼|枷锁|体面|自由|尊严|清算|终局|新生|归途'
)


def _strip_quoted(text):
    """去掉成对引号内的片段（台词/系统词），只留引号外叙述。"""
    return (text
            .replace('「', '\u0001').replace('」', '\u0002')
            .replace('『', '\u0003').replace('』', '\u0004')
            .replace('"', '\u0005').replace('"', '\u0006')
            .replace('"', '\u0007').replace('"', '\u0008')
            .replace("'", '\u0009').replace("'", '\u000a'))

# 用简单方式去除引号内容
_QUOTE_PAIRS = [
    ('「', '」'), ('『', '』'), ('"', '"'), ('"', '"'),
    ("'", "'"), ('【', '】'),
]


def strip_quoted(text):
    """去掉成对引号内的片段（台词/引用），只留引号外叙述。"""
    result = text
    for open_q, close_q in _QUOTE_PAIRS:
        pattern = re.escape(open_q) + r'[^' + re.escape(close_q) + r']*' + re.escape(close_q)
        result = re.sub(pattern, '', result)
    return result


def _is_markdown_separator_dash(text, start, end):
    """Markdown 表格分隔线 / 水平线里的连字符不按破折号 AI 腔处理。"""
    line_start = text.rfind('\n', 0, start) + 1
    line_end = text.find('\n', end)
    if line_end == -1:
        line_end = len(text)
    line = text[line_start:line_end].strip()
    if not line:
        return False
    if re.fullmatch(r'\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)+\|?', line):
        return True
    if re.fullmatch(r'-{3,}', line):
        return True
    return False


def _is_numeric_range_dash(text, start, end):
    """编号/字数范围里的破折号不属于叙事腔调。"""
    left = text[max(0, start - 6):start]
    right = text[end:min(len(text), end + 6)]
    return bool(
        re.search(r'(?:N?\d+|约\d+|第\d+)\s*$', left)
        and re.search(r'^\s*(?:N?\d+|约?\d+)', right)
    )


def find_blocking(text):
    """执行 7 类 blocking 检测，返回 findings 列表。

    Returns:
        list: 每条为 dict(type, severity, excerpt, message)。
    """
    findings = []
    # 用引号外叙述做检测（台词内不算）
    bare = strip_quoted(text)

    # 1. not-is-comparison
    for m in RE_NOT_IS_COMPARISON.finditer(bare):
        findings.append(dict(
            type='not-is-comparison', severity='blocking',
            excerpt=m.group(0)[:60],
            message='否定翻转句式「不是A，(而)是B」是最毒 AI 句式；直接写后项，删否定铺垫。'))

    # 2. em-dash
    for m in RE_EM_DASH.finditer(text):
        if _is_markdown_separator_dash(text, m.start(), m.end()):
            continue
        if _is_numeric_range_dash(text, m.start(), m.end()):
            continue
        ctx_start = max(0, m.start() - 8)
        ctx_end = min(len(text), m.end() + 8)
        findings.append(dict(
            type='em-dash', severity='blocking',
            excerpt=text[ctx_start:ctx_end].replace('\n', ' '),
            message='破折号按功能改写：打断→动作beat/短句，拖长→动作停顿，插入说明→逗号/冒号。'))

    # 3. voice-contrast
    for m in RE_VOICE_CONTRAST.finditer(bare):
        findings.append(dict(
            type='voice-contrast', severity='blocking',
            excerpt=m.group(0)[:60],
            message='声线反差腔：「声音不大/不高…却/但…」是 AI 高频反差模板；删音量铺垫，直接写声音效果。'))

    # 4. negation-parade
    for m in RE_NEGATION_PARADE_1.finditer(bare):
        findings.append(dict(
            type='negation-parade', severity='blocking',
            excerpt=m.group(0)[:60],
            message='否定排比：「没有X，没有Y…」是 AI 高频排比模板；删否定清单，直接写实际有什么。'))
    for m in RE_NEGATION_PARADE_2.finditer(bare):
        findings.append(dict(
            type='negation-parade', severity='blocking',
            excerpt=m.group(0)[:60],
            message='否定排比+收束：「没X，没Y…只是Z」；删否定铺垫，直接写后项。'))

    # 5. reverse-not-is（反序对比「是A，不是B」）
    for m in RE_REVERSE_NOT_IS.finditer(bare):
        # 排除前字（还是/只是/可是…）
        start = m.start()
        if start > 0:
            prev_chars = bare[max(0, start - 3):start]
            skip = False
            for excl in REVERSE_NOT_IS_PREV_EXCLUDE:
                if prev_chars.endswith(excl):
                    skip = True
                    break
            if skip:
                continue
        # 排除「是不是」问句
        if start > 0 and bare[start - 1] == '是':
            continue
        findings.append(dict(
            type='reverse-not-is', severity='blocking',
            excerpt=m.group(0)[:60],
            message='反序对比腔：「是A，不是B」与否定翻转同族；删后置否定，直接写 A 的表现。'))

    # 6. trailer-ending（文末 600 字窗口）
    tail = text[-TRAILER_ENDING_WINDOW:] if len(text) > TRAILER_ENDING_WINDOW else text
    bare_tail = strip_quoted(tail)
    for m in RE_TRAILER_ENDING.finditer(bare_tail):
        findings.append(dict(
            type='trailer-ending', severity='blocking',
            excerpt=m.group(0)[:60],
            message='预告式总结收尾：「没人知道/才刚刚开始/正朝着…压了过去」是 AI 章尾预告腔；结尾停在具体动作/画面/台词。'))

    # 7. quote-emphasis-tic：引号反复强调抽象概念（台词之外的作者点题腔）
    quote_hits = []
    for m in QUOTE_EMPHASIS_RE.finditer(text):
        phrase = m.group(1).strip()
        if not QUOTE_EMPHASIS_ABSTRACT.search(phrase):
            continue
        sentence = _sentence_around(text, m.start(), m.end())
        # 保护真实台词：同句里出现说/问/喊等对话动作时不算作者强调 tic
        if re.search(r'说|问|喊|骂|笑|冷笑|低声|开口|回答|反问', sentence):
            continue
        quote_hits.append((phrase, sentence or m.group(0)))
    if len(quote_hits) >= 2:
        excerpt = '；'.join(f'「{p}」' for p, _ in quote_hits[:4])
        findings.append(dict(
            type='quote-emphasis-tic', severity='blocking',
            excerpt=excerpt[:60],
            message='抽象词反复加引号强调，是去 AI 后常见点题腔；把「真相/审判/清算」落到具体证据、动作或台词上。'))

    return findings


# ======================================================================
# Gate A：禁用词检测 + 量化指标
# ======================================================================

# 一级禁用词（Gate A）
BANNED_WORDS_LEVEL1 = [
    # 情态类
    '仿佛', '犹如', '宛若', '如同', '一丝', '一抹', '些许', '几分',
    '隐约', '毫无征兆', '几不可闻', '微不可察',
    # 动作类
    '深吸一口气', '缓缓', '不禁', '微微', '轻轻', '淡淡',
    # 表情类
    '眼中闪过', '嘴角勾起', '眉头微皱', '眉眼低垂', '瞳孔微缩', '瞳孔收缩',
    '瞳孔一缩', '指节泛白', '眼神锐利', '目光锐利',
    # 心理类
    '心中一动', '心头一震', '心下了然', '心中暗道', '心底泛起', '不由得', '心中一凛',
    # 身体反应/情绪套句类
    '心中一惊', '心头一紧', '心猛地一沉', '心口一窒', '胸口一闷', '嗓子一紧',
    '喉头一哽', '呼吸一滞', '呼吸一窒', '手指一颤', '手心冒汗', '后背发凉',
    '头皮发麻', '胃里翻涌', '鼻子一酸', '眼眶一热', '眼眶泛红',
    '泪水在眼眶打转', '心像被揪住', '心像被刀剜', '心脏漏跳一拍',
    '血液瞬间凝固', '大脑一片空白', '浑身像被抽空', '眼神一暗', '眼神一沉',
    '目光一凝', '目光一厉', '眸色一深', '眸光一闪', '耳根泛红', '嘴唇微颤',
    # 判断类
    '不容置疑', '不容置喙', '不易察觉', '显而易见', '毫无疑问', '不可否认', '前所未有',
    # 形容类
    '闪烁着光芒', '深邃', '凛冽',
    # 过渡类
    '不由自主', '情不自禁', '自然而然', '话锋一转',
    # 抽象命运 / 升华腔
    '命运的齿轮', '时代的尘埃', '细思极恐', '不得不说',
    # 作文腔 / 总结腔（真人网文少用）
    '总而言之', '综上所述', '换句话说', '与此同时', '在这一刻',
    '一种说不出的', '难以名状', '复杂的情绪',
    '空气仿佛凝固', '时间仿佛静止',
]

# 心理描写直陈词（Gate C 量化用）
PSYCHOLOGY_DIRECT = [
    '感到', '觉得', '心中', '内心', '心里', '心头', '心底',
    '不禁想', '暗想', '心想', '意识到', '明白', '知道',
]

# 对话标签（Gate E 量化用）
DIALOGUE_TAGS = ['说道', '问道', '笑道', '怒道', '冷道', '叹道', '喊道', '答道', '回道', '低声道']


SHORT_STORY_PROTECT_WORDS = {
    '鼻子一酸', '眼眶一热', '眼眶泛红', '喉头一哽', '手指一颤',
    '后背发凉', '头皮发麻', '胃里翻涌', '心口一窒', '嗓子一紧',
}

PROTECTION_OBJECTS = (
    '手机', '微信', '聊天记录', '照片', '录音', '转账', '礼簿', '账册',
    '合同', '协议', '判决书', '孕检单', '钥匙', '戒指', '门锁', '证据',
)
PROTECTION_ACTIONS = (
    '拍在', '摔在', '翻出', '亮出', '递给', '按下', '签字', '拉黑',
    '退群', '报警', '起诉', '关门', '换锁', '转身', '扔进', '塞回',
)
JUDGMENT_PATTERNS = (
    r'我(?:不要|不爱|不等|不疼|不欠|不救|不回头)',
    r'我(?:终于)?(?:心死|清醒|放手|抽身)',
    r'(?:他|她)来求我|跪求|火葬场|迟来的道歉',
)


def _sentence_around(text, start, end):
    """取命中词所在短句，供短篇情绪卖点保护判断。"""
    left = max(text.rfind('。', 0, start), text.rfind('！', 0, start),
               text.rfind('？', 0, start), text.rfind('\n', 0, start))
    right_candidates = [p for p in (
        text.find('。', end), text.find('！', end), text.find('？', end), text.find('\n', end)
    ) if p != -1]
    right = min(right_candidates) if right_candidates else min(len(text), end + 80)
    return text[left + 1:right + 1].strip()


def _is_short_story_protected(word, sentence):
    """短篇保护：保留有具体动作/物件承载的直白情绪卖点。"""
    has_object = any(o in sentence for o in PROTECTION_OBJECTS)
    has_action = any(a in sentence for a in PROTECTION_ACTIONS)
    has_first_person = '我' in sentence
    has_judgment = any(re.search(p, sentence) for p in JUDGMENT_PATTERNS)
    if word in SHORT_STORY_PROTECT_WORDS and has_first_person and (has_object or has_action):
        return True
    if has_judgment and (has_object or has_action):
        return True
    return False


def count_banned_words_with_protection(text):
    """统计一级禁用词，保护短篇必要情绪卖点。

    Returns:
        tuple: (total_count, hits_list, protected_hits)。
    """
    whitelist = load_whitelist()
    hits = []
    protected_hits = []
    total = 0
    for w in BANNED_WORDS_LEVEL1:
        if w in whitelist:
            continue
        count = 0
        protected = 0
        for m in re.finditer(re.escape(w), text):
            sentence = _sentence_around(text, m.start(), m.end())
            if _is_short_story_protected(w, sentence):
                protected += 1
                if len(protected_hits) < 20:
                    protected_hits.append(dict(word=w, excerpt=sentence[:80]))
                continue
            count += 1
        if count > 0:
            hits.append((w, count))
            total += count
    return total, hits, protected_hits


def count_banned_words(text):
    """统计一级禁用词命中次数（兼容旧调用，返回 total/hits）。"""
    total, hits, _ = count_banned_words_with_protection(text)
    return total, hits


def load_whitelist():
    """加载 .deslop-whitelist 白名单文件。

    Returns:
        set: 白名单词汇集合。
    """
    whitelist_path = os.path.join(HERE, '..', '.deslop-whitelist')
    words = set()
    try:
        with open(whitelist_path, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    words.add(line)
    except Exception:
        pass
    return words


def compute_metrics(text):
    """计算 6 项量化指标。

    Returns:
        dict: 各指标值 + 各指标等级（轻度/中度/重度）。
    """
    char_count = count_chars(text)
    if char_count == 0:
        char_count = 1
    kilo = char_count / 1000.0

    # 1. 禁用词密度
    banned_total, banned_hits, protected_hits = count_banned_words_with_protection(text)
    banned_density = banned_total / kilo if kilo > 0 else 0
    # v2.6 加严：>8/千字即重度（原 >15）
    if banned_density <= 3:
        banned_level = '轻度'
    elif banned_density <= 8:
        banned_level = '中度'
    else:
        banned_level = '重度'

    # 2. 连续排比段数
    paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
    parallel_count = count_consecutive_parallel(paragraphs)
    if parallel_count <= 2:
        parallel_level = '轻度'
    elif parallel_count <= 4:
        parallel_level = '中度'
    else:
        parallel_level = '重度'

    # 3. 心理词占比
    psych_count = sum(text.count(w) for w in PSYCHOLOGY_DIRECT)
    para_count = max(len(paragraphs), 1)
    psych_ratio = psych_count / para_count
    if psych_ratio <= 0.10:
        psych_level = '轻度'
    elif psych_ratio <= 0.25:
        psych_level = '中度'
    else:
        psych_level = '重度'

    # 4. 对话标签密度
    dialogue_count = text.count('"') + text.count('"') + text.count('「')
    tag_count = sum(text.count(tag) for tag in DIALOGUE_TAGS)
    dialogue_sentences = max(dialogue_count // 2, 1)
    tag_density = tag_count / dialogue_sentences if dialogue_sentences > 0 else 0
    if tag_density <= 0.30:
        tag_level = '轻度'
    elif tag_density <= 0.50:
        tag_level = '中度'
    else:
        tag_level = '重度'

    # 5. 平均段落句数
    total_sentences = len(re.findall(r'[。！？!?]', text))
    avg_sentences = total_sentences / para_count if para_count > 0 else 0
    if avg_sentences <= 3:
        sent_level = '轻度'
    elif avg_sentences <= 5:
        sent_level = '中度'
    else:
        sent_level = '重度'

    # 6. 重复描写密度
    repeat_count = count_repetition(text)
    repeat_density = repeat_count / kilo if kilo > 0 else 0
    if repeat_density <= 1:
        repeat_level = '轻度'
    elif repeat_density <= 3:
        repeat_level = '中度'
    else:
        repeat_level = '重度'

    return dict(
        banned_density=round(banned_density, 1),
        banned_level=banned_level,
        banned_hits=banned_hits[:10],
        protected_hits=protected_hits[:10],
        short_story_protections=len(protected_hits),
        parallel_count=parallel_count,
        parallel_level=parallel_level,
        psych_ratio=round(psych_ratio * 100, 1),
        psych_level=psych_level,
        tag_density=round(tag_density * 100, 1),
        tag_level=tag_level,
        avg_sentences=round(avg_sentences, 1),
        sent_level=sent_level,
        repeat_density=round(repeat_density, 1),
        repeat_level=repeat_level,
        char_count=char_count,
    )


def count_consecutive_parallel(paragraphs):
    """统计连续相同句式结构的段落数（简化：检测连续段落首句相似）。"""
    if len(paragraphs) < 2:
        return 0
    max_run = 0
    current_run = 1
    for i in range(1, len(paragraphs)):
        # 简化：比较段落首 10 字的相似度
        prev_start = paragraphs[i - 1][:10]
        curr_start = paragraphs[i][:10]
        # 如果两段都以相同词开头，算排比
        if prev_start[:4] == curr_start[:4] and len(prev_start) >= 4:
            current_run += 1
            max_run = max(max_run, current_run)
        else:
            current_run = 1
    return max_run


def count_repetition(text):
    """统计重复描写处数（同一长句出现 ≥3 次）。"""
    bare = strip_quoted(text)
    sentences = re.split(r'[。！？!?]', bare)
    counts = {}
    for s in sentences:
        s = s.strip()
        # 可见字数 ≥12 才算长句
        visible = len(re.findall(r'[\u4e00-\u9fff\u3400-\u4dbfA-Za-z0-9]', s))
        if visible >= 12:
            counts[s] = counts.get(s, 0) + 1
    return sum(1 for c in counts.values() if c >= 3)


# ======================================================================
# verdict 计算
# ======================================================================

LEVEL_ORDER = {'轻度': 0, '中度': 1, '重度': 2}


def compute_verdict(blocking_findings, metrics):
    """根据 blocking findings + 量化指标计算 verdict（v2.6 加严）。

    Args:
        blocking_findings: 6 类 blocking 检测结果列表。
        metrics: compute_metrics() 返回的指标 dict。

    Returns:
        tuple: (verdict_str, level_str, gate_issues_count)。
    """
    blocking_count = len(blocking_findings)
    has_blocking = blocking_count > 0
    banned_density = float(metrics.get('banned_density') or 0)

    levels = [
        metrics['banned_level'],
        metrics['parallel_level'],
        metrics['psych_level'],
        metrics['tag_level'],
        metrics['sent_level'],
        metrics['repeat_level'],
    ]
    max_level = max(levels, key=lambda x: LEVEL_ORDER.get(x, 0))
    heavy_count = sum(1 for l in levels if l == '重度')
    medium_count = sum(1 for l in levels if l == '中度')

    gate_issues = 0
    if has_blocking:
        gate_issues += 1
    for l in levels:
        if l != '轻度':
            gate_issues += 1

    # FAIL（交付不可接受的 AI 味）
    # - blocking 套路句 ≥2
    # - 禁用词密度 >8/千字
    # - 任一项重度 或 gate_issues ≥3
    # - 1 处 blocking 且禁用词已中度
    if (
        blocking_count >= 2
        or banned_density > 8
        or max_level == '重度'
        or heavy_count >= 1
        or gate_issues >= 3
        or (has_blocking and banned_density > 3)
    ):
        return 'FAIL', '重度', gate_issues

    # WARN：仍有可修 AI 痕迹
    if has_blocking or medium_count >= 2 or banned_density > 3:
        return 'WARN', '中度', gate_issues

    return 'PASS', '轻度', gate_issues


# ======================================================================
# 主函数
# ======================================================================

def scan(text):
    """对文本执行 7 Gate 检测，返回完整结果 dict。

    Returns:
        dict: verdict, level, blocking_findings, metrics, gate_issues。
    """
    blocking = find_blocking(text)
    metrics = compute_metrics(text)
    verdict, level, gate_issues = compute_verdict(blocking, metrics)
    return dict(
        verdict=verdict,
        level=level,
        blocking_findings=blocking,
        blocking_count=len(blocking),
        metrics=metrics,
        protected_hits=metrics.get('protected_hits') or [],
        short_story_protections=metrics.get('short_story_protections') or 0,
        gate_issues=gate_issues,
    )


def main():
    ap = argparse.ArgumentParser(
        description='去 AI 7 Gate 检测（solo 模式）：7 类 blocking + 量化打分 + verdict')
    ap.add_argument('files', nargs='+', help='正文文件')
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    args = ap.parse_args()

    results = []
    for fp in args.files:
        try:
            with open(fp, encoding='utf-8', errors='ignore') as f:
                text = f.read()
        except Exception as e:
            results.append(dict(file=fp, verdict='ERR', error=str(e)))
            continue

        result = scan(text)
        result['file'] = fp
        results.append(result)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return

    for r in results:
        if r['verdict'] == 'ERR':
            print(f"[ERR] {r['file']}\n  读取错误：{r['error']}")
            continue
        print(f"[{r['verdict']}] {r['file']}  ({r['level']})")
        print(f"  blocking: {r['blocking_count']} 处")
        m = r['metrics']
        print(f"  禁用词密度: {m['banned_density']}/千字 ({m['banned_level']})")
        print(f"  排比段数: {m['parallel_count']} ({m['parallel_level']})")
        print(f"  心理词占比: {m['psych_ratio']}% ({m['psych_level']})")
        print(f"  对话标签密度: {m['tag_density']}% ({m['tag_level']})")
        print(f"  平均段落句数: {m['avg_sentences']} ({m['sent_level']})")
        print(f"  重复描写密度: {m['repeat_density']}/千字 ({m['repeat_level']})")
        if m['banned_hits']:
            hits_str = '、'.join(f'{w}({c})' for w, c in m['banned_hits'][:5])
            print(f"  禁用词命中: {hits_str}")
        for f in r['blocking_findings']:
            print(f"  [{f['type']}] {f['excerpt']}")
            print(f"    {f['message']}")
        if r['verdict'] == 'PASS':
            print('  去 AI 化通过 ✅')


if __name__ == '__main__':
    main()
