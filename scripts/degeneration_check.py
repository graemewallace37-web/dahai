#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""模型退化检测（solo 模式）—— 复读/截断/工程词泄漏 + 占位符/拒绝语。

借鉴 oh-story story-review/check-degeneration.js，适配 super-fanqie-writer 的 Python solo 架构：
不依赖 Node.js，纯 Python3 标准库实现。

检测 4 类退化指纹：
  - verbatim-repeat：复读/打转（长句重复 ≥3 次 / 紧邻整行重复）
  - truncated：截断（正文末尾未以句末标点结束）
  - placeholder：占位符/拒绝语（作为AI / 我无法继续 / 此处省略 / TODO / 乱码）
  - meta-leak：工程词泄漏（细纲/情节点/本章/下一章 漏进正文）

severity 分两级：
  - blocking：复读/截断/占位符拒绝语/tier1 纯工程词（正文里永不合法）
  - advisory：tier2 章节/歧义词、对话行里的工程词（只提示）

verdict：任一 blocking → FAIL；仅 advisory → WARN；无 → PASS。
退出码语义：advisory，FAIL 仍 exit 0，不阻断 CI。

用法：
  python3 degeneration_check.py 成稿.txt
  python3 degeneration_check.py 成稿.txt --json
"""
import sys
import os
import re
import json
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------- 配置 ----------

# 复读检测：长句（可见字数 ≥ REPEAT_MIN_LEN）出现 ≥ REPEAT_MIN_COUNT 次判为打转
REPEAT_MIN_LEN = 12
REPEAT_MIN_COUNT = 3
# 紧邻整行重复：可见字数 ≥ ADJACENT_MIN_LEN
ADJACENT_MIN_LEN = 8

# 占位符/拒绝语（hard = 任何行都判；soft = 只在非对话叙述行判）
PLACEHOLDER_PATTERNS = [
    (re.compile(r'作为(一个)?(AI|人工智能|大?语言模型|智能助手|聊天助手)(?=[，,。、；;：:！!？?\s）)」』"】]|我|无法|不能|没法|$)'),
     '元信息泄漏（AI 自指）', False),
    (re.compile(r'\ufffd'), '乱码（替换字符）', True),
    (re.compile(r'^(Sure|Certainly|Here\'?s|As an AI|I (?:cannot|can\'t|am unable|apologize))'),
     '元信息泄漏（英文 AI 腔）', True),
    (re.compile(r'[（(](此处|以下|这里|下文|后续)?\s*(省略|略)(去|过)?[^）)]{0,10}[）)]'),
     '占位符（括号省略）', True),
    (re.compile(r'(未完待续|TODO|占位符|placeholder)'), '占位符', True),
    (re.compile(r'我(无法|不能)(继续(写|创作|生成|下去)|生成(内容|文本|正文)?|创作|续写|完成(这个|本)?(章|篇|创作|请求))'),
     '元信息泄漏（生成拒绝语）', False),
]

# 工程词泄漏
# tier1 = 纯写作流水线术语，正文里几乎永不合法
META_TIER1_RE = re.compile(
    r'细纲|情节点|卷纲|功能标签|目标情绪|字数目标|章首钩子|章尾钩子|'
    r'Requested Mode|Effective Mode|Fallback|Findings Schema|source_mode|'
    r'structure_counts|selected_names|chaiku_retrieve'
)
# tier2 = 章节结构/歧义词，角色在故事内真实阅读/讨论时属例外
META_TIER2_RE = re.compile(
    r'第[一二三四五六七八九十百千万两0-9]+章|本章|这一章|上一章|下一章|上章|下章|前一章|后一章|'
    r'前文|后文|伏笔|读者|任务描述|Rubric|confidence')


# ---------- 辅助函数 ----------

def is_content_line(trimmed):
    """判断是否为正文行（排除标题/分隔线/front-matter）。"""
    return bool(trimmed) and not trimmed.startswith('#') and not re.match(r'^-{3,}$', trimmed)


def is_dialogue_like(trimmed):
    """判断是否含引号（对话行）。"""
    return bool(re.search(r'[""''「」『』【】]', trimmed))


def strip_quoted(text):
    """去掉成对引号内的片段（台词/引用），只留引号外叙述。"""
    result = text
    for open_q, close_q in [('「', '」'), ('『', '』'), ('"', '"'), ('"', '"'),
                            ("'", "'"), ('【', '】')]:
        pattern = re.escape(open_q) + r'[^' + re.escape(close_q) + r']*' + re.escape(close_q)
        result = re.sub(pattern, '', result)
    return result


def visible_length(text):
    """可见字数（CJK + 英数）。"""
    return len(re.findall(r'[\u4e00-\u9fff\u3400-\u4dbfA-Za-z0-9]', text))


def compact(text, max_len=80):
    """压缩文本用于摘录展示。"""
    t = re.sub(r'\s+', ' ', text).strip()
    if len(t) > max_len:
        return t[:max_len] + '...'
    return t


# ---------- 4 类检测 ----------

def find_repetition(content_lines):
    """检测复读/打转。

    Args:
        content_lines: list of (text, trimmed, line_no)。

    Returns:
        list: findings。
    """
    findings = []
    body = [(t, tr, ln) for t, tr, ln in content_lines if is_content_line(tr)]

    if len(body) < 2:
        return findings

    # (1) 紧邻整行重复
    for i in range(1, len(body)):
        if body[i][1] == body[i - 1][1] and \
                visible_length(strip_quoted(body[i][1])) >= ADJACENT_MIN_LEN:
            findings.append(dict(
                line=body[i][2], column=1, type='verbatim-repeat',
                severity='blocking',
                message='逐行复读（紧邻整行重复）：疑似模型打转，重写本段。',
                excerpt=compact(body[i][1])))

    # (2) 长句重复 ≥3 次
    counts = {}
    for _, trimmed, _ in body:
        for sentence in re.split(r'[。！？!?]', strip_quoted(trimmed)):
            s = sentence.strip()
            if visible_length(s) >= REPEAT_MIN_LEN:
                entry = counts.get(s)
                if entry is None:
                    counts[s] = {'count': 1, 'first_line': None}
                else:
                    entry['count'] += 1

    flagged = {s for s, e in counts.items() if e['count'] >= REPEAT_MIN_COUNT}
    if flagged:
        for _, trimmed, line_no in body:
            for sentence in re.split(r'[。！？!?]', strip_quoted(trimmed)):
                s = sentence.strip()
                if s in flagged:
                    findings.append(dict(
                        line=line_no, column=1, type='verbatim-repeat',
                        severity='blocking',
                        message=f'长句复读（同句出现 {counts[s]["count"]} 次）：疑似模型打转。',
                        excerpt=compact(s)))
                    flagged.discard(s)  # 每个重复句只报一次
                    if not flagged:
                        break

    return findings


def find_truncation(content_lines):
    """检测截断（正文末尾未以句末标点结束）。"""
    body = [(t, tr, ln) for t, tr, ln in content_lines if is_content_line(tr)]
    if not body:
        return []
    last_text, last_trimmed, last_line = body[-1]
    if re.search(r'[。！？!?…"\'』」）)】]$', last_trimmed):
        return []
    return [dict(
        line=last_line, column=len(last_trimmed),
        type='truncated', severity='blocking',
        message='疑似截断：正文末尾未以句末/收尾标点结束。',
        excerpt=compact(last_trimmed[-24:]))]


def find_placeholders(content_lines):
    """检测占位符/拒绝语。"""
    findings = []
    for text, trimmed, line_no in content_lines:
        if not is_content_line(trimmed):
            continue
        dialogue = is_dialogue_like(trimmed)
        for pattern, label, hard in PLACEHOLDER_PATTERNS:
            if not hard and dialogue:
                continue  # soft 在对话行可能是正常台词
            m = pattern.search(trimmed)
            if m:
                findings.append(dict(
                    line=line_no, column=m.start() + 1,
                    type='placeholder', severity='blocking',
                    message=label,
                    excerpt=compact(trimmed)))
    return findings


def find_meta_leak(content_lines):
    """检测工程词泄漏。"""
    findings = []
    for text, trimmed, line_no in content_lines:
        if not is_content_line(trimmed):
            continue
        dialogue = is_dialogue_like(trimmed)

        # tier1：纯流水线术语，任何行都判
        for m in META_TIER1_RE.finditer(trimmed):
            findings.append(dict(
                line=line_no, column=m.start() + 1,
                type='meta-leak', severity='blocking',
                message=f'工程词泄漏（tier1）：「{m.group(0)}」漏进正文',
                excerpt=compact(trimmed)))

        # tier2：章节结构/歧义词，对话行只提示
        for m in META_TIER2_RE.finditer(trimmed):
            sev = 'advisory' if dialogue else 'blocking'
            findings.append(dict(
                line=line_no, column=m.start() + 1,
                type='meta-leak', severity=sev,
                message=f'工程词泄漏（tier2）：「{m.group(0)}」{"（对话行，仅提示）" if dialogue else ""}',
                excerpt=compact(trimmed)))

    return findings


# ---------- 主函数 ----------

def scan(text):
    """对文本执行退化检测，返回 findings 列表 + verdict。

    Returns:
        dict: findings, verdict, blocking_count, advisory_count。
    """
    lines = text.split('\n')
    content_lines = []
    in_front_matter = False
    in_fence = None

    for idx, line in enumerate(lines):
        trimmed = line.strip()
        # YAML front-matter
        if idx == 0 and trimmed == '---':
            in_front_matter = True
            continue
        if in_front_matter:
            if trimmed == '---':
                in_front_matter = False
            continue
        # 代码块
        fence_match = re.match(r'^(?:`{3,}|~{3,})', trimmed)
        if in_fence:
            if fence_match and trimmed[0] == in_fence:
                in_fence = None
            continue
        if fence_match:
            in_fence = trimmed[0]
            continue
        content_lines.append((line, trimmed, idx + 1))

    findings = []
    findings.extend(find_repetition(content_lines))
    findings.extend(find_truncation(content_lines))
    findings.extend(find_placeholders(content_lines))
    findings.extend(find_meta_leak(content_lines))

    # 按行号排序
    findings.sort(key=lambda f: (f.get('line', 0), f.get('column', 0)))

    blocking = [f for f in findings if f['severity'] == 'blocking']
    advisory = [f for f in findings if f['severity'] == 'advisory']

    if blocking:
        verdict = 'FAIL'
    elif advisory:
        verdict = 'WARN'
    else:
        verdict = 'PASS'

    return dict(
        findings=findings,
        verdict=verdict,
        blocking_count=len(blocking),
        advisory_count=len(advisory),
    )


def main():
    ap = argparse.ArgumentParser(
        description='模型退化检测（solo 模式）：复读/截断/工程词泄漏/占位符')
    ap.add_argument('files', nargs='+', help='正文文件')
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    args = ap.parse_args()

    results = []
    for fp in args.files:
        try:
            with open(fp, encoding='utf-8', errors='ignore') as f:
                text = f.read()
        except Exception as e:
            results.append(dict(file=fp, verdict='ERR', error=str(e), findings=[]))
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
        print(f"[{r['verdict']}] {r['file']}")
        print(f"  blocking: {r['blocking_count']} 处 | advisory: {r['advisory_count']} 处")
        for f in r['findings']:
            print(f"  [{f['severity']}] L{f.get('line', '?')}:{f.get('column', '?')} "
                  f"{f['type']}: {f['message']} ({f['excerpt']})")
        if r['verdict'] == 'PASS':
            print('  无退化指纹 ✅')


if __name__ == '__main__':
    main()
