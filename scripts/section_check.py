#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""节级字数检测 —— 按 ###N. 切分，逐节校验字数区间（含标点口径）。

节级字数口径：count_chars_with_punct（所有非空白字符，含标点）。
与全篇口径 count_chars（CJK 1字 + 英数串 1词，标点不计）不同，不可混用。

判定：
  全部在区间 [min, max] => OK
  任一越界 => FAIL（硬门禁，接入 check_all 升综合 FAIL）
  无 ###N. 标记 => FAIL + 行动清单提示

退出码恒为 0（CLI advisory；综合门禁由 check_all 的 verdict 体现）。

用法：
  python3 section_check.py 成稿.txt
  python3 section_check.py 成稿.txt --min 800 --max 1400
  python3 section_check.py 成稿.txt --json
"""
import sys
import os
import json
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from utils_cjk import count_chars_with_punct, split_sections


def check_sections(text, min_words=800, max_words=1400):
    """检测节级字数区间。

    Args:
        text: 正文文本。
        min_words: 节级字数下限（含端点，默认 800）。
        max_words: 节级字数上限（含端点，默认 1400）。

    Returns:
        dict: {verdict, section_count, sections, actions}
            - verdict: 'OK'（全部在区间）或 'FAIL'（任一越界或无标记）
            - section_count: 检测到的节数
            - sections: [{num, count, status}, ...]
            - actions: [str, ...] 行动清单
    """
    sections_raw = split_sections(text)
    if not sections_raw:
        return dict(
            verdict='FAIL',
            section_count=0,
            sections=[],
            actions=['未检测到 ###N. 节标记'],
        )
    sections = []
    actions = []
    verdict = 'OK'
    for num, content in sections_raw:
        count = count_chars_with_punct(content)
        if count < min_words:
            status = 'SHORT'
            verdict = 'FAIL'
            actions.append(f'第 {num} 节偏短：增补 {min_words - count} 字')
        elif count > max_words:
            status = 'LONG'
            verdict = 'FAIL'
            actions.append(f'第 {num} 节偏长：删减 {count - max_words} 字')
        else:
            status = 'OK'
        sections.append(dict(num=num, count=count, status=status))
    return dict(
        verdict=verdict,
        section_count=len(sections),
        sections=sections,
        actions=actions,
    )


def main():
    ap = argparse.ArgumentParser(description='节级字数检测（###N. 切分，含标点口径）')
    ap.add_argument('files', nargs='+', help='成稿文件')
    ap.add_argument('--min', type=int, default=800,
                    help='节级字数下限（默认 800）')
    ap.add_argument('--max', type=int, default=1400,
                    help='节级字数上限（默认 1400）')
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    args = ap.parse_args()

    results = []
    for fp in args.files:
        try:
            with open(fp, encoding='utf-8', errors='ignore') as f:
                text = f.read()
        except Exception as e:
            results.append(dict(file=fp, verdict='ERR', section_count=0,
                                sections=[], actions=[f'文件读取失败：{e}']))
            continue
        r = check_sections(text, args.min, args.max)
        r['file'] = fp
        results.append(r)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return

    for r in results:
        if r['verdict'] == 'ERR':
            print(f"{r['file']}\n  读取错误")
            continue
        print(f"[{r['verdict']}] {r['file']}（{r['section_count']} 节）")
        for s in r['sections']:
            print(f"  第 {s['num']} 节：{s['count']} 字 => {s['status']}")
        if r['actions']:
            for a in r['actions']:
                print(f"  • {a}")


if __name__ == '__main__':
    main()
