#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""字数统计 + 达标判定（点众/番茄世情短篇口径）。

平台字数口径：
  - 中文字符（CJK）按 1 字计
  - 连续英文/数字串按 1 词计
  - 标点、空白不计

适配区间由 --min/--max 控制，默认 8000-30000（v2.1 对齐 platform_rules 实测榜）。
短于下限 => SHORT，长于上限 => LONG，区间内 => OK。
--section：输出节级字数明细（###N. 切分，含标点口径 count_chars_with_punct）。
--json 输出数组，便于 check_all.py 串接。

用法：
  python3 wordcount.py 成稿.txt
  python3 wordcount.py 成稿.txt --min 8000 --max 30000
  python3 wordcount.py 成稿.txt --json
  python3 wordcount.py 成稿.txt --section --json
"""
import sys
import os
import json
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from utils_cjk import CJK, WORD, count_chars, count_chars_with_punct, split_sections


def main():
    ap = argparse.ArgumentParser(description='字数统计 + 达标判定')
    ap.add_argument('files', nargs='+', help='成稿文件')
    ap.add_argument('--min', type=int, default=8000,
                    help='目标字数下限（默认 8000）')
    ap.add_argument('--max', type=int, default=30000,
                    help='目标字数上限（默认 30000）')
    ap.add_argument('--section', action='store_true',
                    help='输出节级字数明细（###N. 切分，含标点口径）')
    ap.add_argument('--section-min', type=int, default=800,
                    help='节级字数下限（默认 800，仅 --section 时生效）')
    ap.add_argument('--section-max', type=int, default=1400,
                    help='节级字数上限（默认 1400，仅 --section 时生效）')
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    args = ap.parse_args()

    results = []
    for fp in args.files:
        try:
            with open(fp, encoding='utf-8', errors='ignore') as f:
                text = f.read()
        except Exception as e:
            results.append(dict(file=fp, status='ERR', effective=0, error=str(e)))
            continue
        n = count_chars(text)
        if n < args.min:
            status = 'SHORT'
        elif n > args.max:
            status = 'LONG'
        else:
            status = 'OK'
        result = dict(file=fp, status=status, effective=n,
                      min=args.min, max=args.max)
        if args.section:
            secs = split_sections(text)
            section_list = []
            for num, content in secs:
                sc = count_chars_with_punct(content)
                if sc < args.section_min:
                    s_status = 'SHORT'
                elif sc > args.section_max:
                    s_status = 'LONG'
                else:
                    s_status = 'OK'
                section_list.append(dict(num=num, count=sc, status=s_status))
            result['sections'] = section_list
        results.append(result)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return

    for r in results:
        if r['status'] == 'ERR':
            print(f"{r['file']}\n  读取错误：{r['error']}")
            continue
        label = {'OK': '✅ 达标', 'SHORT': '⚠️ 偏短', 'LONG': '⚠️ 偏长'}[r['status']]
        diff = (r['effective'] - r['min']) if r['status'] == 'SHORT' else (
            r['effective'] - r['max']) if r['status'] == 'LONG' else 0
        tail = f'（差 {diff:,} 字）' if diff else ''
        print(f"{label} {r['file']}")
        print(f"  平台字数 {r['effective']:,} / 区间 {r['min']:,}-{r['max']:,}  =>  {r['status']}{tail}")
        if args.section and r.get('sections'):
            for s in r['sections']:
                print(f"  第 {s['num']} 节：{s['count']} 字 => {s['status']}")


if __name__ == '__main__':
    main()
