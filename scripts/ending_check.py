#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""结尾余味检测 —— 全篇书面清算 + 文末余韵小动作。

① 书面清算（全篇扫）：离婚/报警/合同生效/赔偿/起诉/和离/休书/签字生效/结清/判决/分手/拉黑…
② 余韵小动作（默认文末 1800 字扫）：新锁/风雪/钥匙/照片/灯/烟/茶/信/背影/远去/转身/物件…

两要素全中 => HIGH；中其一 => MEDIUM；皆无 => LOW。
与字数/过审/开场/标题组成本技能「交付前五件套」。
--json：输出数组。

用法：
  python3 ending_check.py 成稿.txt
  python3 ending_check.py 成稿.txt --tail 1800
  python3 ending_check.py 成稿.txt --json
"""
import sys
import re
import json
import argparse

SETTLE = [
    '离婚', '报警', '合同生效', '赔偿', '起诉', '和离', '休书', '生效', '结清',
    '判决', '分手', '拉黑', '退婚', '退亲', '悔婚', '解约', '作废', '签字',
]
AFTERTASTE = [
    '新锁', '锁', '风雪', '雪', '风', '钥匙', '照片', '灯', '烟', '茶', '信',
    '背影', '远去', '转身', '物件', '新', '窗', '雨', '落日', '旧',
]


def rate(text, tail):
    full_hit = any(s in text for s in SETTLE)
    tail_text = text[-tail:]
    tail_hit = any(a in tail_text for a in AFTERTASTE)
    n = sum([full_hit, tail_hit])
    rating = 'HIGH' if n == 2 else ('MEDIUM' if n == 1 else 'LOW')
    return rating, dict(settle=full_hit, aftertaste=tail_hit)


def main():
    ap = argparse.ArgumentParser(description='结尾余味检测')
    ap.add_argument('files', nargs='+')
    ap.add_argument('--tail', type=int, default=1800, help='文末扫余韵字数（默认 1800）')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    results = []
    for fp in args.files:
        try:
            with open(fp, encoding='utf-8', errors='ignore') as f:
                text = f.read()
        except Exception as e:
            results.append(dict(file=fp, rating='ERR', error=str(e)))
            continue
        rating, parts = rate(text, args.tail)
        results.append(dict(file=fp, rating=rating, **parts))

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return

    for r in results:
        if r['rating'] == 'ERR':
            print(f"{r['file']}\n  读取错误：{r['error']}")
            continue
        print(f"[{r['rating']}] {r['file']}")
        print(f"  书面清算 {r['settle']} | 文末余韵 {r['aftertaste']}")
        if r['rating'] == 'LOW':
            print('  建议：加书面清算（离婚/报警/合同生效）+ 文末余韵小动作（新锁/风雪/物件）')


if __name__ == '__main__':
    main()
