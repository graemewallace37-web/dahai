#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""标签推荐 —— 基于正文文本 + 频向，5 维各推荐 5 个候选标签。

推荐算法（启发式）：
  score = DIM_WEIGHTS[dim] * (1 + freq_match_bonus + text_hit_bonus)

  - DIM_WEIGHTS：维度基础流量权重（主分类 1.0 > 情节 0.8 > 角色 0.7 > 情绪 0.6 > 背景 0.5）
  - freq_match_bonus：标签频向与正文频向匹配 → +0.5
  - text_hit_bonus：标签名出现在正文中 → +1.0

  每个维度按 score 降序取前 5 个候选，共 25 个。

退出码恒为 0（advisory）。

用法：
  python3 label_recommend.py 成稿.txt --vocab references/标签词表.md --json
  python3 label_recommend.py 成稿.txt --vocab references/标签词表.md --tone 婚恋背叛 --json
"""
import sys
import os
import re
import json
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from label_check import load_vocab

# 维度基础流量权重（主分类 > 情节 > 角色 > 情绪 > 背景）
DIM_WEIGHTS = {
    '主分类': 1.0,
    '情节': 0.8,
    '角色': 0.7,
    '情绪': 0.6,
    '背景': 0.5,
}

# 频向关键词（与 check_all.TONE_KEYWORDS 对齐，简化版）
TONE_KEYWORDS = {
    '婚恋背叛': ['老婆', '丈夫', '老公', '出轨', '情人', '小三', '背叛', '离婚',
                '婚姻', '新娘', '婚礼', '妻子', '睡了'],
    '重生复仇': ['重生', '重活', '上一世', '前世', '重来', '重生后'],
    '男频做局': ['做局', '套路', '敲诈', '坑人', '假货', '赔钱', '摊主'],
    '女频余韵': ['退婚', '退亲', '红妆', '婚约', '悔婚', '和离', '休书'],
    '亲密圈合谋': ['流量素材', '观察日记', '拍成', '发上网', '涨粉', '合谋'],
    '身份错位': ['脸盲', '整蛊', '认错', '身份错位', '婚礼整蛊'],
}


def detect_tone(text):
    """简单频向识别（与 check_all.detect_tone 逻辑一致）。

    Args:
        text: 正文文本。

    Returns:
        str: 频向名称，无法识别返回 '其他/未识别'。
    """
    cnt = {t: 0 for t in TONE_KEYWORDS}
    for t, kws in TONE_KEYWORDS.items():
        for k in kws:
            cnt[t] += text.count(k)
    best = max(cnt, key=cnt.get)
    if cnt[best] == 0:
        return '其他/未识别'
    return best


def recommend_labels(text, vocab, tone=''):
    """推荐标签：5 维各 5 候选共 25 个。

    Args:
        text: 正文文本。
        vocab: load_vocab 返回的词表字典。
        tone: 频向（空则自动检测）。

    Returns:
        dict: {candidates: {维度: [{label, score, freq}, ...]}, tone, note}
    """
    if not tone:
        tone = detect_tone(text)

    candidates = {}
    for dim, entries in vocab.items():
        weight = DIM_WEIGHTS.get(dim, 0.5)
        scored = []
        for label, freq in entries:
            # 频向匹配加分
            freq_bonus = 0.5 if (freq and freq == tone) else 0.0
            # 文本命中加分
            text_bonus = 1.0 if label in text else 0.0
            # 综合评分
            score = weight * (1 + freq_bonus + text_bonus)
            scored.append(dict(label=label, score=round(score, 3), freq=freq))
        # 按 score 降序，取前 5
        scored.sort(key=lambda x: x['score'], reverse=True)
        candidates[dim] = scored[:5]

    note = f'基于维度流量权重 × (1+频向匹配加分+文本命中加分) 排序，频向={tone}'
    return dict(candidates=candidates, tone=tone, note=note)


def main():
    ap = argparse.ArgumentParser(description='标签推荐（5 维各 5 候选）')
    ap.add_argument('file', help='正文文件')
    ap.add_argument('--vocab', default=os.path.join(HERE, '..', 'references', '标签词表.md'),
                    help='标签词表路径（默认 references/标签词表.md）')
    ap.add_argument('--tone', default='', help='手动指定频向（默认自动检测）')
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    args = ap.parse_args()

    try:
        with open(args.file, encoding='utf-8', errors='ignore') as f:
            text = f.read()
    except Exception as e:
        if args.json:
            print(json.dumps(dict(file=args.file, error=str(e)), ensure_ascii=False, indent=2))
        else:
            print(f'{args.file}\n  读取错误：{e}')
        return

    vocab = load_vocab(args.vocab)
    result = recommend_labels(text, vocab, args.tone)
    result['file'] = args.file

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    print(f'频向：{result["tone"]}')
    print(result['note'])
    print()
    for dim, cands in result['candidates'].items():
        print(f'## {dim}')
        for c in cands:
            freq_str = f' [{c["freq"]}]' if c['freq'] else ''
            print(f'  {c["label"]}{freq_str}（score={c["score"]}）')
        print()


if __name__ == '__main__':
    main()
