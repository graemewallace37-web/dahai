#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""CJK 字数统计共享模块 —— 两套字数口径 + ###N. 节切分 + 文件读取兜底。

两套口径（不可混用）：
  - 全篇口径 count_chars：CJK 1 字 + 连续英数串 1 词，标点空白不计。
    与 v2.0 wordcount.py 逐字节一致（平台计费口径）。
  - 节级口径 count_chars_with_punct：所有非空白字符（含标点）。
    用于 section_check.py 节级字数校验。

###N. 切分正则：SECTION_RE = re.compile(r'^###(\d+)\.', re.MULTILINE)
  marker 行（###N. 及同行内容）不计入节文本。
"""
import re

# CJK 统一表意文字 + 扩展A区 + 日文假名（与 v2.0 wordcount.py 完全一致）
CJK = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf\u3040-\u30ff]')
# 连续英文/数字串（与 v2.0 wordcount.py 完全一致）
WORD = re.compile(r'[A-Za-z0-9]+')
# ###N. 节标记（行首，MULTILINE 模式）
SECTION_RE = re.compile(r'^###(\d+)\.', re.MULTILINE)


def count_chars(text):
    """平台字数口径：CJK 1 字 + 连续英数串 1 词，标点空白不计。

    必须与 v2.0 wordcount.py 逐字节一致。
    先 strip() 再统计，与原实现保持一致。

    Args:
        text: 待统计文本。

    Returns:
        int: 字数（CJK 字符数 + 英数串数）。
    """
    t = text.strip()
    cn = len(CJK.findall(t))
    en = len(WORD.findall(t))
    return cn + en


def count_chars_with_punct(text):
    """节级字数口径（含标点）：所有非空白字符。

    用于 section_check.py 节级字数校验，与 count_chars 不可混用。
    空格、换行、制表符不计；标点、CJK、英数、符号均计 1。

    Args:
        text: 待统计文本。

    Returns:
        int: 非空白字符数。
    """
    return sum(1 for c in text if not c.isspace())


def split_sections(text):
    """按 ###N. 切分，返回 [(节号:int, 节文本:str), ...]。

    marker 行（###N. 及同行内容）不计入节文本。
    节文本为该 marker 行之后至下一 marker 行之前的内容。
    无 marker 返回空列表。

    Args:
        text: 正文文本。

    Returns:
        list: [(节号, 节文本), ...]，节号为 int。
    """
    matches = list(SECTION_RE.finditer(text))
    if not matches:
        return []
    sections = []
    for i, m in enumerate(matches):
        num = int(m.group(1))
        # 找到 marker 所在行的行尾，marker 行（含同行标题）不计入节文本
        line_end = text.find('\n', m.start())
        if line_end == -1:
            # marker 在最后一行，无后续内容
            content = ''
        else:
            content_start = line_end + 1
            if i + 1 < len(matches):
                content_end = matches[i + 1].start()
            else:
                content_end = len(text)
            content = text[content_start:content_end]
        sections.append((num, content))
    return sections


def load_text(filepath):
    """读取文件文本，失败时返回空字符串。

    与 check_all.read_text 兜底风格一致：
    文件不存在或不可读时不抛异常，返回空串。

    Args:
        filepath: 文件路径。

    Returns:
        str: 文件文本，失败返回 ''。
    """
    try:
        with open(filepath, encoding='utf-8', errors='ignore') as f:
            return f.read()
    except Exception:
        return ''
