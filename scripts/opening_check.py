#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""开场炸裂度检测（前 N 字，默认 600）。

评分维度（命中累加）：
  +2 强冲突动作（捉/退婚/当众/当场/跑/背叛/出轨/撕/赶/翻/逼/跪/报警/离婚/砸/甩…）
  +1 证据媒介（聊天记录/照片/录音/转账/礼簿/账册/监控/截图…）
  +1 首句短（<30 字，制造急促感）
  +1 开头即对话（「」或引号，强代入）
  +1 钩子悬念（问句/未明反转）

>=4 => HIGH，2-3 => MEDIUM，<2 => LOW。

strict_opening：在 HIGH 基础上，前 100 字须有足够事件密度，前三句不得慢热。
--json：输出数组，便于 check_all.py / final_gate.py 串接。

用法：
  python3 opening_check.py 成稿.txt
  python3 opening_check.py 成稿.txt --top 800
  python3 opening_check.py 成稿.txt --json
"""
import sys
import re
import json
import argparse

CONFLICT = [
    r'捉奸', r'退婚', r'退亲', r'当众', r'当场', r'跑了', r'出轨', r'背叛',
    r'撕', r'赶出', r'翻出', r'翻礼簿', r'翻账册', r'逼', r'跪', r'报警',
    r'离婚', r'砸', r'甩', r'抢', r'偷', r'抓', r'绿', r'外室', r'小三',
    r'重生', r'重活', r'上一世', r'前世', r'做局', r'赔钱', r'整蛊', r'认错人',
]
EVIDENCE = [
    r'聊天记录', r'照片', r'录音', r'转账', r'礼簿', r'账册', r'监控',
    r'截图', r'合同', r'凭证', r'证据', r'账本', r'记录', r'视频',
]
ACTION = [
    r'翻出', r'翻开', r'拍在', r'甩出', r'亮出', r'递出', r'冲进', r'摔', r'砸',
    r'扯', r'抓', r'推开', r'签字', r'拉黑', r'退群', r'揭穿', r'拆穿', r'逼问',
    r'按下', r'打开', r'报警', r'起诉', r'清算', r'跪求', r'逃', r'跑',
]
SLOW_OPENING = [
    r'阳光', r'窗帘', r'清晨', r'早晨', r'天气', r'微风', r'远方', r'发呆',
    r'回忆', r'从小', r'那年', r'曾经', r'很久以前', r'普通', r'平静', r'安静',
    r'岁月', r'生活', r'命运', r'城市', r'街道', r'房间里很安静',
]
ABSTRACT_PSYCHOLOGY = [
    r'心中', r'内心', r'心里', r'心头', r'复杂', r'说不出', r'难以名状',
    r'感到', r'觉得', r'意识到', r'明白', r'情绪', r'思绪',
]
SHORT_SENT = re.compile(r'^.{1,29}[。！？…]')
DIALOG = re.compile(r'[「“"]')
HOOK = re.compile(r'[？?]|没想到|竟|居然|原来|偏偏|不料|谁知道|下一秒|直到')
SENTENCE_RE = re.compile(r'[^。！？!?…\n]+[。！？!?…]?')
STRUCTURAL_LINE_RE = re.compile(r'^\s*(?:#{1,6}\s*\S.*|[-*•]\s*(?:功能|内容|情绪|钩子|承接)\s*[:：].*)$')
REBIRTH_RE = re.compile(r'重生|重活|前世|上一世|上辈子|这辈子|这一世')
QUESTION_RE = re.compile(r'[？?]|凭什么|为什么|怎么会|谁知道|谁能想到')
ENVIRONMENT_RE = re.compile(
    r'阳光|窗帘|清晨|早晨|天气|微风|远方|街道|城市|房间|天空|夜色|雨声|风声|咖啡|窗外|安静|平静'
)
BACKGROUND_DELAY_RE = re.compile(
    r'回忆|从小|那年|曾经|很久以前|小时候|多年以前|往事|过去|发呆|普通|生活|岁月|命运|心中|内心|心里|复杂'
)
FACADE_STAKE_RE = re.compile(r'礼金|财产|婚礼|离婚|退婚|赔偿|报警|起诉|名单|清算|判决|协议|名声|全场|亲戚')


def _has_any(patterns, text):
    return any(re.search(p, text) for p in patterns)


def story_opening_text(text):
    """跳过开头 Markdown / ###1. 等结构标记，返回真正正文开场。"""
    lines = text.splitlines()
    out = []
    started = False
    for line in lines:
        s = line.strip()
        if not started:
            if not s:
                continue
            if STRUCTURAL_LINE_RE.match(s):
                continue
            started = True
        out.append(line)
    return "\n".join(out).lstrip()


def first_sentences(text, limit=3):
    clean = story_opening_text(text)
    sentences = []
    for m in SENTENCE_RE.finditer(clean):
        s = m.group(0).strip()
        if s:
            sentences.append(s)
        if len(sentences) >= limit:
            break
    if not sentences and clean.strip():
        sentences.append(clean.strip().split('\n')[0])
    return sentences


def event_density_100(text):
    """前 100 字事件密度：冲突、证据、动作、对话、钩子至少形成 3 个信号。"""
    head = story_opening_text(text)[:100]
    signals = []
    if _has_any(CONFLICT, head):
        signals.append('强冲突')
    if _has_any(EVIDENCE, head):
        signals.append('证据媒介')
    action_hits = sorted({p for p in ACTION if re.search(p, head)})
    if action_hits:
        signals.append('动作推进')
    if DIALOG.search(head):
        signals.append('开口对话')
    if HOOK.search(head):
        signals.append('钩子悬念')
    score = len(signals)
    ok = score >= 3 and ('强冲突' in signals or '证据媒介' in signals)
    return {
        'ok': ok,
        'score': score,
        'signals': signals,
        'action_hits': action_hits[:6],
        'head': head,
    }


def first_three_sentences_check(text):
    sentences = first_sentences(text, 3)
    joined = ''.join(sentences)
    action_signals = _has_any(CONFLICT, joined) or _has_any(EVIDENCE, joined) or _has_any(ACTION, joined) or DIALOG.search(joined) or HOOK.search(joined)
    slow_hits = []
    for p in SLOW_OPENING + ABSTRACT_PSYCHOLOGY:
        if re.search(p, joined):
            slow_hits.append(p)
    slow = (not action_signals) or (len(slow_hits) >= 2 and not _has_any(CONFLICT + EVIDENCE, joined))
    return {
        'ok': not slow,
        'slow': slow,
        'sentences': sentences,
        'slow_hits': slow_hits[:8],
        'has_action_signal': bool(action_signals),
    }


def rate(text, top):
    head = story_opening_text(text)[:top]
    score = 0
    hit = []
    if any(re.search(p, head) for p in CONFLICT):
        score += 2
        hit.append('强冲突')
    if any(re.search(p, head) for p in EVIDENCE):
        score += 1
        hit.append('证据媒介')
    first = head.split('\n')[0].strip()
    if SHORT_SENT.match(first):
        score += 1
        hit.append('首句短')
    if DIALOG.search(first):
        score += 1
        hit.append('开口对话')
    if HOOK.search(head):
        score += 1
        hit.append('钩子悬念')
    if score >= 4:
        rating = 'HIGH'
    elif score >= 2:
        rating = 'MEDIUM'
    else:
        rating = 'LOW'
    return rating, score, hit


def classify_opening_type(text):
    """分类真实正文开头类型；返回 type/confidence/reasons。"""
    clean = story_opening_text(text)
    head = clean[:180]
    first = (first_sentences(clean, 1) or [''])[0]
    reasons = []
    scores = {
        'dialogue_open': 0,
        'evidence_open': 0,
        'conflict_action_open': 0,
        'rebirth_open': 0,
        'question_hook_open': 0,
        'slow_background_open': 0,
    }
    if DIALOG.search(first[:40]):
        scores['dialogue_open'] += 3
        reasons.append('首句以对话/引号开场')
    if _has_any(EVIDENCE, head):
        scores['evidence_open'] += 3
        reasons.append('前 180 字出现证据媒介')
    if _has_any(CONFLICT, head) or _has_any(ACTION, head):
        scores['conflict_action_open'] += 2
        reasons.append('前 180 字出现冲突或动作推进')
    if REBIRTH_RE.search(head):
        scores['rebirth_open'] += 4
        reasons.append('前 180 字出现重生/前世信号')
    if QUESTION_RE.search(first) or HOOK.search(first):
        scores['question_hook_open'] += 2
        reasons.append('首句带疑问或反常钩子')
    slow_hits = [p for p in SLOW_OPENING + ABSTRACT_PSYCHOLOGY if re.search(p, head)]
    if slow_hits and not (_has_any(CONFLICT + EVIDENCE + ACTION, head) or DIALOG.search(head)):
        scores['slow_background_open'] += 3
        reasons.append('开头偏天气/环境/回忆/抽象心理铺垫')
    if not any(scores.values()):
        scores['slow_background_open'] = 1
        reasons.append('未检测到明确冲突、证据、对话或钩子')
    opening_type, best = max(scores.items(), key=lambda kv: (kv[1], -list(scores).index(kv[0])))
    confidence = 'HIGH' if best >= 3 else ('MEDIUM' if best == 2 else 'LOW')
    return {
        'opening_type': opening_type,
        'confidence': confidence,
        'reasons': reasons[:5],
        'scores': scores,
    }


def zero_environment_check(text):
    """开头零环境：前三句不得先铺天气/房间/回忆，除非同句已承载冲突或证据。"""
    sentences = first_sentences(text, 3)
    joined = ''.join(sentences)
    first = sentences[0] if sentences else ''
    env_hits = sorted(set(ENVIRONMENT_RE.findall(joined)))
    delay_hits = sorted(set(BACKGROUND_DELAY_RE.findall(joined)))
    first_env_hits = sorted(set(ENVIRONMENT_RE.findall(first)))
    first_delay_hits = sorted(set(BACKGROUND_DELAY_RE.findall(first)))
    has_payload = bool(
        _has_any(CONFLICT, joined)
        or _has_any(EVIDENCE, joined)
        or _has_any(ACTION, joined)
        or DIALOG.search(joined)
        or HOOK.search(joined)
    )
    first_has_payload = bool(
        _has_any(CONFLICT, first)
        or _has_any(EVIDENCE, first)
        or _has_any(ACTION, first)
        or DIALOG.search(first)
        or HOOK.search(first)
    )
    first_starts_as_background = bool(first_env_hits or first_delay_hits) and not first_has_payload
    ok = not ((env_hits or delay_hits) and (not has_payload or first_starts_as_background))
    return {
        'ok': ok,
        'environment_hits': env_hits[:8],
        'background_delay_hits': delay_hits[:8],
        'sentences': sentences,
        'has_payload': has_payload,
    }


def intro_facade_check(text):
    """导语门面：首屏是否一句话交代冲突对象、证据动作、利益/关系 stakes。"""
    head = story_opening_text(text)[:220]
    first3 = ''.join(first_sentences(text, 3))
    signals = []
    actions = []
    score = 0
    if _has_any(CONFLICT, first3):
        score += 2
        signals.append('冲突对象')
    else:
        actions.append('导语缺少明确冲突对象：首句或前三句直接点出背叛/逃婚/退婚/做局等。')
    if _has_any(EVIDENCE, first3) or _has_any(ACTION, first3):
        score += 2
        signals.append('证据动作')
    else:
        actions.append('导语缺少可见动作或证据媒介：补礼簿、聊天记录、录音、截图、转账等可拍出来的东西。')
    if FACADE_STAKE_RE.search(head):
        score += 1
        signals.append('利益关系')
    else:
        actions.append('导语 stakes 偏虚：补礼金、财产、名声、婚礼现场、报警/起诉等具体损失或后果。')
    if HOOK.search(first3) or QUESTION_RE.search(first3):
        score += 1
        signals.append('反常钩子')
    if DIALOG.search(first3):
        score += 1
        signals.append('即时在场')
    if score >= 5:
        facade = 'STRONG'
    elif score >= 3:
        facade = 'OK'
    else:
        facade = 'WEAK'
    return {
        'facade': facade,
        'score': score,
        'signals': signals,
        'actions': actions,
        'head': head,
    }


def analyze(text, top=600):
    rating, score, hit = rate(text, top)
    density = event_density_100(text)
    first3 = first_three_sentences_check(text)
    opening_type = classify_opening_type(text)
    zero_env = zero_environment_check(text)
    facade = intro_facade_check(text)
    actions = []
    if rating != 'HIGH':
        actions.append('开场评级未达 HIGH：前 3 句需直接丢冲突、证据或对话')
    if not density['ok']:
        actions.append(
            f"前 100 字事件密度不足（信号 {density['score']}<3，且须含强冲突/证据之一）"
        )
    if not first3['ok']:
        actions.append('前三句慢热：避免天气/环境/背景/抽象心理铺垫，首句直接进入事件')
    if not zero_env['ok']:
        actions.append(
            '开头未达零环境：前三句先出现环境/回忆/抽象心理，需把天气、房间、往事后置到冲突之后'
        )
    actions.extend(facade.get('actions') or [])
    strict_opening = rating == 'HIGH' and density['ok'] and first3['ok'] and zero_env['ok']
    verdict = 'PASS' if strict_opening else ('WARN' if rating in ('HIGH', 'MEDIUM') else 'FAIL')
    return {
        'rating': rating,
        'verdict': verdict,
        'score': score,
        'hits': hit,
        'event_density_100': density,
        'first_three_sentences': first3,
        'opening_type': opening_type['opening_type'],
        'opening_type_confidence': opening_type['confidence'],
        'opening_type_reasons': opening_type['reasons'],
        'strict_opening': strict_opening,
        'intro_facade': facade['facade'],
        'intro_facade_score': facade['score'],
        'intro_facade_signals': facade['signals'],
        'intro_facade_actions': facade['actions'],
        'zero_environment_ok': zero_env['ok'],
        'environment_hits': zero_env['environment_hits'],
        'background_delay_hits': zero_env['background_delay_hits'],
        'actions': actions,
    }


def main():
    ap = argparse.ArgumentParser(description='开场炸裂度检测')
    ap.add_argument('files', nargs='+')
    ap.add_argument('--top', type=int, default=600, help='扫描前 N 字（默认 600）')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    results = []
    for fp in args.files:
        try:
            with open(fp, encoding='utf-8', errors='ignore') as f:
                text = f.read()
        except Exception as e:
            results.append(dict(file=fp, rating='ERR', verdict='ERR', error=str(e)))
            continue
        result = analyze(text, args.top)
        result['file'] = fp
        results.append(result)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return

    for r in results:
        if r['rating'] == 'ERR':
            print(f"{r['file']}\n  读取错误：{r['error']}")
            continue
        flag = 'strict PASS' if r.get('strict_opening') else 'strict WARN'
        print(f"[{r['rating']}] {r['file']}（得分 {r['score']}，{flag}）")
        if r['hits']:
            print(f"  命中：{', '.join(r['hits'])}")
        for action in r.get('actions') or []:
            print(f"  建议：{action}")
        if r['rating'] == 'LOW' and not r.get('actions'):
            print('  建议：重写前 3 句，丢冲突+证据，首句压短')


if __name__ == '__main__':
    main()
