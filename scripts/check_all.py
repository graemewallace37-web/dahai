#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""交付前统一复测 —— 八件套 + 频向，一条命令给综合判定与行动清单。

八件套：
  wordcount.py          → 字数区间（OK/SHORT/LONG）
  audit_check.py        → 过审（PASS/NEED_FIX/FAIL）
  opening_check.py      → 开场炸裂度（HIGH/MEDIUM/LOW）
  title_check.py        → 标题三要素（HIGH/MEDIUM/LOW）
  ending_check.py       → 结尾余韵（HIGH/MEDIUM/LOW）
  section_check.py      → 节级字数（OK/FAIL，越界硬失败）
  review_check.py       → 多视角审查（PASS/WARN/FAIL）  ← 第 7 件套
  deai_check.py         → 去 AI 7 Gate（PASS/WARN/FAIL） ← 第 8 件套

并自动识别「频向」，推荐该读哪些 assets/sample_*.md 对标 + 该频向标题公式与候选标题。

综合：任一硬失败（字数 SHORT/LONG、过审 FAIL、**节级 FAIL**）→ FAIL；
      仅软提醒（去AI化、开场/标题/结尾 MEDIUM/LOW、
              review WARN/FAIL、deai WARN/FAIL）→ WARN；全过 → PASS。
输出「行动清单」，直接告诉改哪里。

用法：
  python3 check_all.py 成稿.txt
  python3 check_all.py 成稿.txt --min 8000 --max 30000
  python3 check_all.py 成稿.txt --section-min 800 --section-max 1400
  python3 check_all.py 成稿.txt --strict          # 过审把AI软提示也计入
  python3 check_all.py 成稿.txt --json
  python3 check_all.py 成稿.txt --no-tone         # 跳过频向识别
  python3 check_all.py 成稿.txt --no-review       # 跳过多视角审查
  python3 check_all.py 成稿.txt --no-deai         # 跳过去AI检测
"""
import sys
import os
import json
import argparse
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------- 频向识别 ----------
TONE_KEYWORDS = {
    '婚恋背叛': ['老婆', '丈夫', '老公', '出轨', '情人', '第三者', '小三', '外室',
                '暧昧', '背叛', '捉奸', '绿', '亲吻', '吻', '离婚', '婚姻', '睡了',
                '新娘', '婚礼', '妻子'],
    '重生复仇': ['重生', '重活', '上一世', '前世', '重生归来', '再活一世', '回到那',
                '重来', '重生后', '回到那年', '重活一世'],
    '男频做局': ['摊主', '市场', '做局', '赔钱', '商家', '套路', '敲诈', '讹',
                '假货', '坑人'],
    '女频余韵': ['退婚', '退亲', '红妆', '婚约', '悔婚', '和离', '休书', '悔亲',
                '退掉', '掉头'],
    '亲密圈合谋': ['流量素材', '观察日记', '梦游', '拍成', '发上网', '涨粉', '合谋',
                  '当素材'],
    '身份错位整蛊': ['脸盲', '整蛊', '认错', '认错人', '身份错位', '婚礼整蛊'],
    '金手指爽文': ['弹幕', '读心', '金手指', '系统', '预知', '反杀', '靠弹幕', '靠读心',
                  '弹幕说', '剧透', '神豪'],
    '假千金团宠': ['假千金', '真千金', '团宠', '舅舅', '认亲', '雌竞', '养女', '千金',
                  '豪门', '团宠只想', '大佬舅舅'],
    '双男主': ['双男主', '纯爱', '暗恋', '强取豪夺', '宿命', '救赎', '小弟', '反水',
               '白眼狼', '黑道', '视角反转', '双视角', '死对头', '兄弟', '占有'],
}

TONE_SAMPLE = {
    '婚恋背叛': ['sample_婚礼翻礼簿.md', 'sample_退婚翻账册.md',
              'sample_婚礼退婚冷静抽身.md'],
    '重生复仇': ['sample_高铁重生撕绿茶.md'],
    '男频做局': ['sample_一车烂菜做局反杀.md'],
    '女频余韵': ['sample_大婚当街退婚.md'],
    '亲密圈合谋': ['sample_亲密圈合谋流量背叛.md'],
    '身份错位整蛊': ['sample_身份错位婚礼整蛊.md'],
    '金手指爽文': ['sample_弹幕反杀绿茶.md'],
    '假千金团宠': ['sample_假千金团宠反杀.md'],
    '双男主': ['sample_双男主白眼狼反水.md'],
}

# 强信号词：命中加权 10 倍，避免交叉题材词（如"新娘/婚礼"）抢频向判定
TONE_STRONG = {
    '婚恋背叛': [],
    '重生复仇': ['重生', '重活', '上一世', '前世', '重生归来', '重生后'],
    '男频做局': ['做局', '套路', '敲诈', '坑人', '假货'],
    '女频余韵': ['退婚', '和离', '悔婚', '退亲'],
    '亲密圈合谋': ['流量素材', '观察日记', '当素材', '涨粉日记', '苦难美学'],
    '身份错位整蛊': ['脸盲', '整蛊', '身份错位', '婚礼整蛊', '认错人'],
    '金手指爽文': ['弹幕', '读心', '金手指', '靠弹幕', '靠读心', '神豪'],
    '假千金团宠': ['假千金', '真千金', '团宠', '雌竞', '大佬舅舅'],
    '双男主': ['双男主', '纯爱', '强取豪夺', '小弟反水', '白眼狼', '双视角', '视角反转'],
}

TONE_TITLE_TEMPLATES = {
    '婚恋背叛': [
        '公式：[发现背叛的钩子] + [我当众反手动作]',
        '范例：《提前回家那晚，我老婆在兄弟床上》《婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来》',
    ],
    '重生复仇': [
        '公式：[重生节点] + [我撕碎某局/反杀]',
        '范例：《高铁上重生后，我撕了绿茶闺蜜和渣男的抢岗局》',
    ],
    '男频做局': [
        '公式：[被做局吃亏] + [我把施害者当众赶出/反杀]',
        '范例：《一车烂菜逼我赔钱，我把做局摊主当众赶出市场》',
    ],
    '女频余韵': [
        '公式：[退婚/退亲时刻] + [红妆掉头/当街退婚的体面反杀]',
        '范例：《大婚当天我当街退婚，一百二十抬红妆在陆公馆门前掉头了》',
    ],
    '亲密圈合谋': [
        '公式：[亲密圈把我的痛当流量素材] + [我反手公开/清算]',
        '范例：《我抑郁的那些年，被闺蜜拍成涨粉日记发到了网上》',
    ],
    '身份错位整蛊': [
        '公式：[脸盲/认错人整蛊] + [婚礼当场反转打脸]',
        '范例：《我脸盲，婚礼上把新郎认成了伴郎，全场炸了》',
    ],
    '金手指爽文': [
        '公式：[弹幕/读心预警骗局] + [我靠金手指反杀]',
        '范例：《弹幕说未婚夫和继妹要毁我上岸路！我靠弹幕成功反杀》《贵妃拿死婴换我皇儿，我靠读心让她诛九族！》',
    ],
    '假千金团宠': [
        '公式：[真假千金身份错位] + [被大佬舅舅团宠/护姐打脸]',
        '范例：《别说我嫉妒假千金！被八个大佬舅舅团宠只想跟美人贴贴》《说我要和假千金雌竞？我可是护姐狂人！》',
    ],
    '双男主': [
        '公式：[关系错位/身份压制] + [暗恋或背叛反转]',
        '范例：《白月光与白眼狼》《死对头暗恋我》',
    ],
    '其他/未识别': ['暂无可对标样稿，按「强标题+强开头+证据阶梯+公开反杀+书面清算」通用骨架写。'],
}


def detect_tone(text):
    cnt = {t: 0 for t in TONE_KEYWORDS}
    for t, kws in TONE_KEYWORDS.items():
        for k in kws:
            cnt[t] += text.count(k)
    for t, kws in TONE_STRONG.items():
        for k in kws:
            cnt[t] += 10 * text.count(k)
    best = max(cnt, key=cnt.get)
    if cnt[best] == 0:
        return '其他/未识别', cnt
    return best, cnt


def recommend_samples(tone):
    return [os.path.join(HERE, '..', 'assets', s) for s in TONE_SAMPLE.get(tone, [])]


def run_script(name, extra_args):
    """运行同级脚本并解析其 --json 输出，返回 (results_list, error_str)。"""
    cmd = [sys.executable, os.path.join(HERE, name)] + extra_args + ['--json']
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if out.returncode != 0 and not out.stdout.strip():
            return None, (out.stderr.strip() or f'{name} 退出码 {out.returncode}')
        data = json.loads(out.stdout)
        return data, None
    except Exception as e:
        return None, str(e)


def read_text(fp):
    """读取文件文本，失败时返回空字符串。

    与 wordcount/audit_check/opening/ending 等子脚本的 ERR 兜底风格一致：
    文件不存在或不可读时不抛异常，返回空串，由调用方按 '其他/未识别' 兜底。
    子脚本各自跑同一文件时会独立报 ERR，行动清单已含子脚本异常提示。
    """
    try:
        with open(fp, encoding='utf-8', errors='ignore') as f:
            return f.read()
    except Exception:
        return ''


def main():
    ap = argparse.ArgumentParser(description='交付前统一复测（六件套 + 频向）')
    ap.add_argument('files', nargs='+')
    ap.add_argument('--min', type=int, default=8000,
                    help='字数下限（默认 8000）')
    ap.add_argument('--max', type=int, default=30000,
                    help='字数上限（默认 30000）')
    ap.add_argument('--section-min', type=int, default=800,
                    help='节级字数下限（默认 800）')
    ap.add_argument('--section-max', type=int, default=1400,
                    help='节级字数上限（默认 1400）')
    ap.add_argument('--top', type=int, default=600, help='开场扫描前 N 字')
    ap.add_argument('--strict', action='store_true', help='过审把AI软提示也计入')
    ap.add_argument('--no-tone', action='store_true', help='跳过频向识别')
    ap.add_argument('--no-review', action='store_true', help='跳过多视角审查（第7件套）')
    ap.add_argument('--no-deai', action='store_true', help='跳过去AI检测（第8件套）')
    ap.add_argument('--title', default=None,
                    help='显式标题（优先于从正文取首行；建议传设定.md 中的标题）')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    report = []
    actions = []
    overall_pass = True
    overall_warn = False

    for fp in args.files:
        wc, e1 = run_script('wordcount.py', [fp, '--min', str(args.min), '--max', str(args.max)])
        au, e2 = run_script('audit_check.py', [fp] + (['--strict'] if args.strict else []))
        op, e3 = run_script('opening_check.py', [fp, '--top', str(args.top)])
        title_arg = args.title if args.title else fp
        ti, e4 = run_script('title_check.py', [title_arg])
        en, e5 = run_script('ending_check.py', [fp])
        sc, e6 = run_script('section_check.py', [fp, '--min', str(args.section_min), '--max', str(args.section_max)])
        rv, e7 = (None, 'skipped') if args.no_review else run_script('review_check.py', [fp])
        de, e8 = (None, 'skipped') if args.no_deai else run_script('deai_check.py', [fp])

        wc_status = wc[0]['status'] if wc else 'ERR'
        au_verdict = au[0]['verdict'] if au else 'ERR'
        op_rating = op[0]['rating'] if op else 'ERR'
        ti_rating = ti[0]['rating'] if (ti and len(ti) and 'rating' in ti[0]) else 'ERR'
        ti_sugg = (ti[0].get('suggestions') or []) if (ti and len(ti) and isinstance(ti[0], dict)) else []
        en_rating = en[0]['rating'] if en else 'ERR'
        section_status = sc[0]['verdict'] if (sc and len(sc) and 'verdict' in sc[0]) else 'ERR'
        rv_verdict = rv[0]['verdict'] if (rv and len(rv) and 'verdict' in rv[0]) else 'SKIP'
        de_verdict = de[0]['verdict'] if (de and len(de) and 'verdict' in de[0]) else 'SKIP'

        hard = (wc_status != 'OK') or (au_verdict == 'FAIL') or (section_status == 'FAIL')
        soft = (au_verdict == 'NEED_FIX') or (op_rating in ('MEDIUM', 'LOW')) or \
               (ti_rating in ('MEDIUM', 'LOW')) or (en_rating in ('MEDIUM', 'LOW')) or \
               (rv_verdict in ('WARN', 'FAIL')) or (de_verdict in ('WARN', 'FAIL'))
        verdict = 'FAIL' if hard else ('WARN' if soft else 'PASS')
        if verdict == 'FAIL':
            overall_pass = False
        if verdict == 'WARN':
            overall_warn = True

        tone, _ = ('其他/未识别', {}) if args.no_tone else detect_tone(read_text(fp))
        samples = [] if args.no_tone else recommend_samples(tone)

        if wc_status == 'SHORT' and wc:
            actions.append(f'[{fp}] 字数偏短：增补 {args.min - wc[0]["effective"]:,} 字')
        elif wc_status == 'LONG' and wc:
            actions.append(f'[{fp}] 字数偏长：删减 {wc[0]["effective"] - args.max:,} 字')
        if au_verdict == 'FAIL':
            actions.append(f'[{fp}] 过审不通过：改写红线硬词')
        elif au_verdict == 'NEED_FIX':
            actions.append(f'[{fp}] 过审建议改：去AI化/擦边项')
        if op_rating in ('LOW', 'MEDIUM'):
            actions.append(f'[{fp}] 开场不够炸：重写前 3 句（丢冲突+证据）')
        if ti_rating in ('LOW', 'MEDIUM'):
            actions.append(f'[{fp}] 标题不够炸：补「施害者+极端行为+我反手」三要素')
            if ti_sugg:
                actions.append(f'[{fp}] 标题可改为：' + ' / '.join(f'《{s}》' for s in ti_sugg))
        if en_rating in ('LOW', 'MEDIUM'):
            actions.append(f'[{fp}] 结尾缺余味：加书面清算+文末余韵小动作')
        if section_status == 'FAIL' and sc and len(sc):
            for a in sc[0].get('actions', []):
                actions.append(f'[{fp}] 节级FAIL：{a}')
        if not args.no_tone and samples:
            actions.append(f'[{fp}] 频向「{tone}」建议对标：' +
                           '、'.join(os.path.basename(s) for s in samples))
        if rv_verdict in ('WARN', 'FAIL') and rv and len(rv):
            rv_counts = rv[0].get('severity_counts', {})
            actions.append(f'[{fp}] 多视角审查 {rv_verdict}：'
                           f'S1:{rv_counts.get("S1",0)} S2:{rv_counts.get("S2",0)} '
                           f'S3:{rv_counts.get("S3",0)} S4:{rv_counts.get("S4",0)}')
        if de_verdict in ('WARN', 'FAIL') and de and len(de):
            de_blocking = de[0].get('blocking_count', 0)
            de_level = de[0].get('level', '')
            actions.append(f'[{fp}] 去AI检测 {de_verdict}（{de_level}）：'
                           f'blocking {de_blocking} 处，详见 deai_check.py')
        errs = [e for e in (e1, e2, e3, e4, e5, e6, e7, e8) if e and e != 'skipped']
        if errs:
            actions.append(f'[{fp}] 子脚本异常：' + ' | '.join(errs))

        report.append(dict(
            file=os.path.basename(fp), wordcount=wc_status, audit=au_verdict,
            opening=op_rating, title=ti_rating, ending=en_rating,
            section=section_status, review=rv_verdict, deai=de_verdict,
            tone=tone,
            recommend_samples=[os.path.basename(s) for s in samples],
            title_templates=TONE_TITLE_TEMPLATES.get(tone, []),
            verdict=verdict,
        ))

    if args.json:
        print(json.dumps(dict(
            files=report,
            overall='FAIL' if not overall_pass else ('WARN' if overall_warn else 'PASS'),
            actions=actions,
        ), ensure_ascii=False, indent=2))
        return

    print('=' * 62)
    print('交付前统一复测（super-fanqie-writer · 八件套 + 频向）')
    print('-' * 62)
    for r in report:
        print(f'{r["file"]}')
        print(f'  字数 {r["wordcount"]} | 过审 {r["audit"]} | 开场 {r["opening"]} | '
              f'标题 {r["title"]} | 结尾 {r["ending"]} | 节级 {r["section"]} | '
              f'审查 {r["review"]} | 去AI {r["deai"]}  =>  {r["verdict"]}')
        if not args.no_tone:
            print(f'  频向：{r["tone"]}')
            if r['recommend_samples']:
                print(f'  对标样稿：{", ".join(r["recommend_samples"])}')
        print()
    print('-' * 62)
    print('综合判定：' + ('FAIL ❌' if not overall_pass else
                         ('WARN ⚠️' if overall_warn else 'PASS ✅')))
    if actions:
        print('行动清单：')
        for a in actions:
            print('  • ' + a)


if __name__ == '__main__':
    main()
