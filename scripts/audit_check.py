#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""过审自检（晋江/点众最严口径，全程暗示、无露骨）。

两级判定：
  - 硬红线 HARD：露骨性行为/极端暴力直描 -> 任一命中 => FAIL
  - 软提醒 SOFT：AI 模板词（心中一惊/鼻子一酸…）、擦边过头 -> 命中 => NEED_FIX
    （--strict 时软提醒也计入，直接 FAIL）

--extra：额外深检（凑字水段落、重复句式、同一钩子反复用）。
--json：输出数组，便于 check_all.py 串接。

用法：
  python3 audit_check.py 成稿.txt
  python3 audit_check.py 成稿.txt --strict
  python3 audit_check.py 成稿.txt --extra --json
"""
import sys
import re
import json
import argparse

# 硬红线：露骨性行为 / 极端暴力直描（命中即 FAIL）
# 注意：「上床」单独出现（如"关灯上床"）是日常睡眠义，不算；
# 只有带对象的性暗示语境（跟/和/与/被 + 上床/睡了）才计入，见 SOFT 语境正则。
HARD = [
    r'做爱', r'赤裸', r'脱光', r'下体', r'私处', r'阴茎', r'阴道',
    r'性器官', r'性交', r'强奸', r'轮奸', r'奸淫', r'春药',
    r'剖腹', r'剜心', r'凌迟', r'碎尸', r'爆头', r'血肉模糊', r'肠子流出',
]

# 软提醒：AI 模板词 / 擦边过头（命中 => NEED_FIX；--strict => FAIL）
SOFT = [
    r'心中一惊', r'心中一震', r'心头一紧', r'鼻子一酸', r'眼角湿润',
    r'眼眶一红', r'瞳孔骤缩', r'瞳孔紧缩', r'心跳漏了一拍', r'呼吸一滞',
    r'浑身一颤', r'如坠冰窟', r'如遭雷击', r'大脑一片空白', r'血液仿佛凝固',
    r'眼泪夺眶而出', r'眼泪不争气', r'他的声音温柔', r'她的心里泛起',
    r'一股暖流', r'命运的齿轮', r'时代的尘埃', r'细思极恐', r'细思极恐的是',
    r'不得不说', r'不得不佩服', r'不得不承认',
    # 带对象的性暗示语境（避免误伤"关灯上床"等日常用法）
    r'(跟|和|与|同|被).{0,8}(上床|上了床|睡了|发生关系)',
]

# --extra 深检：凑字水段落（同一短句重复 >=3 次）、单一钩子反复用
PAD_REPEAT = re.compile(r'(.{4,20}?)(?:\s*\n?\s*)\1{2,}')


def scan(text):
    hard_hits = []
    for p in HARD:
        m = re.findall(p, text)
        if m:
            hard_hits.append((p, len(m)))
    soft_hits = []
    for p in SOFT:
        m = re.findall(p, text)
        if m:
            soft_hits.append((p, len(m)))
    extra_hits = []
    if re.findall(PAD_REPEAT, text):
        extra_hits.append(('重复水段落', len(re.findall(PAD_REPEAT, text))))
    return hard_hits, soft_hits, extra_hits


def main():
    ap = argparse.ArgumentParser(description='过审自检')
    ap.add_argument('files', nargs='+')
    ap.add_argument('--strict', action='store_true', help='软提醒也计入失败')
    ap.add_argument('--extra', action='store_true', help='额外深检（凑字/重复）')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    results = []
    for fp in args.files:
        try:
            with open(fp, encoding='utf-8', errors='ignore') as f:
                text = f.read()
        except Exception as e:
            results.append(dict(file=fp, verdict='ERR', error=str(e)))
            continue
        hard_hits, soft_hits, extra_hits = scan(text)

        if hard_hits:
            verdict = 'FAIL'
        elif soft_hits and args.strict:
            verdict = 'FAIL'
        elif soft_hits or (args.extra and extra_hits):
            verdict = 'NEED_FIX'
        else:
            verdict = 'PASS'

        results.append(dict(
            file=fp, verdict=verdict,
            hard=[h[0] for h in hard_hits],
            soft=[s[0] for s in soft_hits],
            extra=[e[0] for e in extra_hits] if args.extra else [],
        ))

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return

    for r in results:
        if r['verdict'] == 'ERR':
            print(f"{r['file']}\n  读取错误：{r['error']}")
            continue
        print(f"[{r['verdict']}] {r['file']}")
        if r['hard']:
            print(f"  硬红线（必须改）：{', '.join(r['hard'])}")
        if r['soft']:
            print(f"  软提醒（去AI化）：{', '.join(r['soft'])}")
        if args.extra and r['extra']:
            print(f"  深检：{', '.join(r['extra'])}")
        if r['verdict'] == 'PASS':
            print('  过审干净 ✅')


if __name__ == '__main__':
    main()
