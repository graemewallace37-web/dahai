#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""标签校验 —— 解析标签.txt，比对标签词表，输出命中/未命中/分布。

标签.txt 格式（参考样本）：
  1. **标签名**（说明文字）
  2. **标签名**（说明文字）
  ...

解析：re.findall(r'\*\*(.+?)\*\*', text) 提取加粗标签名。

词表格式（references/标签词表.md）：
  ## N. 维度名（X 词）
  | # | 标签 | 频向提示 |
  |---|------|---------|
  | 1 | 标签名 | 频向 |

判定：
  全部标签在词表中 => PASS
  有标签不在词表中 => FAIL

退出码恒为 0（advisory）。

用法：
  python3 label_check.py 标签.txt --vocab references/标签词表.md --json
"""
import sys
import os
import re
import json
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))


def load_vocab(filepath):
    """解析标签词表 markdown 文件。

    解析 '## N. 维度名（X 词）' 头 + '| # | 标签 | 频向 |' 表格行。
    取 split('|') 第 2 列（索引 2）为标签名，第 3 列为频向。

    Args:
        filepath: 词表文件路径。

    Returns:
        dict: {维度名: [(标签, 频向), ...], ...}
    """
    try:
        with open(filepath, encoding='utf-8', errors='ignore') as f:
            text = f.read()
    except Exception:
        return {}
    vocab = {}
    current_dim = None
    for line in text.split('\n'):
        # 匹配 ## N. 维度名（X 词）
        m = re.match(r'^##\s*\d+\.\s*(.+?)（\d+\s*词）', line)
        if m:
            current_dim = m.group(1).strip()
            vocab[current_dim] = []
            continue
        # 匹配表格行 | # | 标签 | 频向 |
        if current_dim and line.startswith('|'):
            parts = [p.strip() for p in line.split('|')]
            # 跳过表头和分隔行
            if len(parts) < 4 or parts[1] in ('#', '') or parts[1].startswith('-'):
                continue
            label = parts[2]
            freq = parts[3] if len(parts) > 3 else ''
            if label:
                vocab[current_dim].append((label, freq))
    return vocab


def parse_labels(filepath):
    """从标签.txt 解析加粗标签名。

    格式：N. **标签名**（说明）
    解析：re.findall(r'\\*\\*(.+?)\\*\\*', text)

    Args:
        filepath: 标签文件路径。

    Returns:
        list: 标签名列表。文件不存在返回空列表。
    """
    try:
        with open(filepath, encoding='utf-8', errors='ignore') as f:
            text = f.read()
    except Exception:
        return []
    return re.findall(r'\*\*(.+?)\*\*', text)


def check_labels(labels, vocab):
    """校验标签是否全部在词表中。

    Args:
        labels: 标签名列表。
        vocab: load_vocab 返回的词表字典。

    Returns:
        dict: {verdict, label_count, matched, unmatched, distribution}
    """
    # 构建扁平标签集合 + 维度映射
    all_labels = set()
    label_to_dim = {}
    for dim, entries in vocab.items():
        for label, freq in entries:
            all_labels.add(label)
            label_to_dim[label] = dim

    matched = []
    unmatched = []
    distribution = {dim: 0 for dim in vocab}

    for label in labels:
        if label in all_labels:
            matched.append(label)
            dim = label_to_dim.get(label)
            if dim and dim in distribution:
                distribution[dim] += 1
        else:
            unmatched.append(label)

    verdict = 'PASS' if not unmatched else 'FAIL'
    return dict(
        verdict=verdict,
        label_count=len(labels),
        matched=matched,
        unmatched=unmatched,
        distribution=distribution,
    )


def main():
    ap = argparse.ArgumentParser(description='标签校验（比对词表）')
    ap.add_argument('file', help='标签文件（.txt）')
    ap.add_argument('--vocab', default=os.path.join(HERE, '..', 'references', '标签词表.md'),
                    help='标签词表路径（默认 references/标签词表.md）')
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    args = ap.parse_args()

    vocab = load_vocab(args.vocab)
    labels = parse_labels(args.file)

    if not labels:
        result = dict(
            file=args.file, verdict='FAIL', label_count=0,
            matched=[], unmatched=[], distribution={dim: 0 for dim in vocab},
            error='未解析到标签（文件不存在或无加粗标签）',
        )
    else:
        result = check_labels(labels, vocab)
        result['file'] = args.file

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    print(f"[{result['verdict']}] {result['file']}（{result['label_count']} 个标签）")
    if result['matched']:
        print(f"  命中：{', '.join(result['matched'])}")
    if result['unmatched']:
        print(f"  未命中：{', '.join(result['unmatched'])}")
    dist = result.get('distribution', {})
    if dist:
        print(f"  分布：{', '.join(f'{k}={v}' for k, v in dist.items())}")


if __name__ == '__main__':
    main()
