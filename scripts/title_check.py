#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""标题炸裂度检测 —— 三要素：施害者 + 极端行为 + 我反手动作。

取文件首行作标题；或直接传标题字符串（带引号）。

三要素：
  施害者 PERP：妻/夫/老婆/老公/未婚妻/未婚夫/男友/女友/闺蜜/兄弟/合伙人/
              上司/领导/婆婆/丈母娘/母亲/父亲/儿子/女儿/青梅/小三/外室/情夫/
              姐夫/嫂子/房东/邻居/室友/渣男/渣女/贱人/白眼狼/新娘/新郎/新妇…
  极端行为 EXTREME：跑/出轨/背叛/偷/撕/赶/翻/逼/跪/退婚/离婚/砸/甩/抢/
                  整蛊/认错/做局/赔钱/睡了/怀了…
  我反手 REVERSE：翻/逼/撕/赶/退/甩/报警/离婚/公开/揭穿/反杀/收拾/算账/怼/砸/起诉…

三要素全中 => HIGH；中 2 => MEDIUM；<2 => LOW。
与字数/过审/开场/结尾组成本技能「交付前五件套」。
--json：输出数组。

用法：
  python3 title_check.py "婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来"
  python3 title_check.py 成稿.txt
  python3 title_check.py 成稿.txt --json
  python3 title_check.py "老公最近怪怪的"   # 不够炸时自动给候选替换标题
"""
import sys
import re
import json
import argparse

try:
    import delivery_naming
except Exception:  # pragma: no cover - 单文件使用时保留旧提取逻辑
    delivery_naming = None

PERP = [
    '妻', '夫', '老公', '老婆', '未婚妻', '未婚夫', '男友', '女友', '闺蜜', '兄弟',
    '合伙人', '上司', '领导', '婆婆', '丈母娘', '母亲', '父亲', '儿子', '女儿',
    '青梅', '小三', '外室', '情夫', '姐夫', '嫂子', '房东', '邻居', '室友',
    '渣男', '渣女', '贱人', '白眼狼', '新娘', '新郎', '新妇',
    '摊主', '商家', '店主', '老板娘', '掌柜', '商贩', '骗子',
]
EXTREME = [
    '跑了', '出轨', '背叛', '偷', '撕', '赶', '翻', '逼', '跪', '退婚', '退亲',
    '离婚', '砸', '甩', '抢', '整蛊', '认错', '做局', '赔钱', '睡了', '怀了',
    '流产', '跳楼', '疯', '死', '跑', '绿',
]
REVERSE = [
    '翻', '逼', '撕', '赶', '退', '甩', '报警', '离婚', '公开', '揭穿', '反杀',
    '收拾', '算账', '怼', '砸', '起诉', '拉黑', '吐出来', '掉头',
]


def extract_title(arg):
    """提取标题：优先「标题：」字段 / # 标题；跳过 ###N.；否则首条短叙事行。"""
    import os
    if not ('/' in arg or arg.endswith(('.txt', '.md')) or os.path.exists(arg)):
        return arg
    try:
        with open(arg, encoding='utf-8', errors='ignore') as f:
            text = f.read()
    except Exception:
        return arg
    # 1) 设定/正文中的机器可读标题字段
    if delivery_naming is not None:
        title = delivery_naming.extract_title_from_text(text)
        if title:
            return title
    m = re.search(r'(?:^|\n)\s*[-*]?\s*标题\s*[:：]\s*(\S[^\n]{2,80})', text)
    if m:
        return m.group(1).strip().strip('《》""「」')
    # 2) # 一级/二级标题
    for line in text.splitlines():
        s = line.strip()
        if re.match(r'^#{1,2}\s+\S', s) and not s.startswith('###'):
            return re.sub(r'^#+\s*', '', s).strip()
    # 3) 跳过 ### 节标后的首条「像标题」短行（≤40 汉字）
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith('#'):
            continue
        cn = len(re.findall(r'[\u4e00-\u9fff]', s))
        if cn < 6 or cn > 40:
            continue
        if any(k in s for k in ('我', '婚', '出轨', '退', '反', '翻', '逼', '杀', '绿', '渣')):
            return s
    # 4) 任意首条非 # 行
    for line in text.splitlines():
        s = line.strip()
        if s and not s.startswith('#'):
            return s
    return arg


# 退婚/退亲/悔婚/和离/休书 天然隐含「伴侣即施害者」，计入施害者要素
IMPLICIT_PERP = ['退婚', '退亲', '悔婚', '和离', '休书', '退掉', '掉头']


def rate(title):
    has_p = any(p in title for p in PERP) or any(k in title for k in IMPLICIT_PERP)
    has_e = any(e in title for e in EXTREME)
    has_r = any(r in title for r in REVERSE)
    n = sum([has_p, has_e, has_r])
    rating = 'HIGH' if n == 3 else ('MEDIUM' if n == 2 else 'LOW')
    return rating, dict(perp=has_p, extreme=has_e, reverse=has_r)


# 高频炸裂词池（不依赖频向，仅按要素缺口补全）
_EXTREME_POOL = ['出轨', '背叛', '转移财产', '养外室', '把家底掏空', '睡了兄弟', '算计我']
_REVERSE_POOL = ['当众翻出证据反手清算', '反手撕碎这段关系', '公开逼他们把吃进去的吐出来',
                 '报警抓', '起诉让他身败名裂', '拉黑赶出']


def suggest_titles(title, parts):
    """标题不够炸（非三要素全中）时，给 2-3 个补全候选。

    策略：保留标题里已识别的施害者实体，缺失要素从高频炸裂词池取，
    套用「施害者 + 极端行为 + 我反手」强结构拼装；再加一个通用强标题兜底。
    三要素全中（HIGH）返回空列表，不误给建议。
    """
    if parts.get('perp') and parts.get('extreme') and parts.get('reverse'):
        return []
    # 提取施害者实体（取最长命中，优先 IMPLICIT_PERP 隐含伴侣）
    perp = ''
    for p in sorted(PERP + IMPLICIT_PERP, key=len, reverse=True):
        if p in title:
            perp = p
            break
    if not perp:
        perp = '他'

    cands = []
    has_e = parts.get('extreme')
    has_r = parts.get('reverse')
    if not has_e and not has_r:
        cands.append(f'{perp}背着我做尽亏心事，我当众翻出证据反手清算')
    elif not has_e:
        cands.append(f'{perp}出轨背叛，我当众翻出聊天记录甩他脸上')
    elif not has_r:
        cands.append(f'{perp}出轨背叛，我反手撕碎这段关系')
    # 通用强标题兜底（复用已验证的炸裂范式）
    cands.append(f'提前回家那晚，我撞见{perp}的烂事，反手让他身败名裂')

    seen = set()
    out = []
    for c in cands:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out[:3]


def main():
    ap = argparse.ArgumentParser(description='标题炸裂度检测')
    ap.add_argument('title', help='标题字符串，或成稿 .txt 文件（取首行）')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    title = extract_title(args.title)
    rating, parts = rate(title)
    suggestions = suggest_titles(title, parts)

    if args.json:
        print(json.dumps([dict(title=title, rating=rating, **parts,
                               suggestions=suggestions)],
                         ensure_ascii=False, indent=2))
        return

    print(f"[{rating}] {title}")
    print(f"  施害者 {parts['perp']} | 极端行为 {parts['extreme']} | 我反手 {parts['reverse']}")
    if suggestions:
        print("  候选替换标题：")
        for i, s in enumerate(suggestions, 1):
            print(f"    {i}. 《{s}》")


if __name__ == '__main__':
    main()
