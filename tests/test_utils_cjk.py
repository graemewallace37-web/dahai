#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""utils_cjk.py 共享模块测试 —— 两套字数口径 + ###N. 切分 + 文件读取兜底。

口径契约（scripts/utils_cjk.py）：
  - count_chars：CJK 1字 + 连续英数串 1词，标点空白不计（与 v2.0 wordcount.py 逐字节一致）
  - count_chars_with_punct：所有非空白字符（含标点）
  - split_sections：按 ###N. 切分，marker 行不计入节文本
  - load_text：失败返回 ''
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, 'scripts')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import utils_cjk


class TestCountChars(unittest.TestCase):
    """count_chars 与 v2.0 wordcount.py 逐字节一致。"""

    def test_pure_chinese(self):
        self.assertEqual(utils_cjk.count_chars('你好世界'), 4)

    def test_english_two_words(self):
        self.assertEqual(utils_cjk.count_chars('hello world'), 2)

    def test_mixed_cn_en(self):
        # 4 CJK + 1 英文串 = 5
        self.assertEqual(utils_cjk.count_chars('你好abc世界'), 5)

    def test_punctuation_not_counted(self):
        # 标点不计：4 CJK
        self.assertEqual(utils_cjk.count_chars('你好，世界！'), 4)

    def test_whitespace_only(self):
        self.assertEqual(utils_cjk.count_chars('   \n\t  '), 0)

    def test_empty_string(self):
        self.assertEqual(utils_cjk.count_chars(''), 0)


class TestCountCharsWithPunct(unittest.TestCase):
    """count_chars_with_punct 节级口径（含标点）。"""

    def test_includes_punctuation(self):
        # 你好，世界！ = 6 非空白字符（含逗号和感叹号）
        self.assertEqual(utils_cjk.count_chars_with_punct('你好，世界！'), 6)

    def test_excludes_whitespace(self):
        # 空格/换行/制表符不计
        self.assertEqual(utils_cjk.count_chars_with_punct('a b\nc\td'), 4)

    def test_empty_string(self):
        self.assertEqual(utils_cjk.count_chars_with_punct(''), 0)

    def test_whitespace_only(self):
        self.assertEqual(utils_cjk.count_chars_with_punct('   \n\t  '), 0)

    def test_mixed_all_counted(self):
        # CJK + 标点 + 英数 + 符号，全部计 1
        # 你好abc123！？ = 10 非空白
        self.assertEqual(utils_cjk.count_chars_with_punct('你好abc123！？'), 10)


class TestSplitSections(unittest.TestCase):
    """split_sections 按 ###N. 切分。"""

    def test_basic_split(self):
        text = '###1. 标题一\n内容一\n###2. 标题二\n内容二'
        sections = utils_cjk.split_sections(text)
        self.assertEqual(len(sections), 2)
        self.assertEqual(sections[0][0], 1)
        self.assertEqual(sections[0][1].strip(), '内容一')
        self.assertEqual(sections[1][0], 2)
        self.assertEqual(sections[1][1].strip(), '内容二')

    def test_marker_line_not_in_content(self):
        # marker 行（###N. 及同行内容）不计入节文本
        text = '###1. 这是标题\n正文内容'
        sections = utils_cjk.split_sections(text)
        self.assertEqual(len(sections), 1)
        self.assertNotIn('这是标题', sections[0][1])
        self.assertIn('正文内容', sections[0][1])

    def test_no_marker_returns_empty(self):
        text = '没有节标记的普通文本\n第二行'
        self.assertEqual(utils_cjk.split_sections(text), [])

    def test_single_section(self):
        text = '###1. 唯一节\n只有一节的内容'
        sections = utils_cjk.split_sections(text)
        self.assertEqual(len(sections), 1)
        self.assertEqual(sections[0][0], 1)

    def test_non_sequential_numbers(self):
        # 节号不连续也能切分
        text = '###1. 第一节\n内容一\n###5. 第五节\n内容五'
        sections = utils_cjk.split_sections(text)
        self.assertEqual(len(sections), 2)
        self.assertEqual(sections[0][0], 1)
        self.assertEqual(sections[1][0], 5)

    def test_empty_content_after_marker(self):
        # marker 后无内容
        text = '###1. 标题\n###2. 标题二\n内容二'
        sections = utils_cjk.split_sections(text)
        self.assertEqual(len(sections), 2)
        self.assertEqual(sections[0][1].strip(), '')
        self.assertIn('内容二', sections[1][1])


class TestLoadText(unittest.TestCase):
    """load_text 文件读取兜底。"""

    def test_read_existing_file(self):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write('测试内容')
        try:
            self.assertEqual(utils_cjk.load_text(path), '测试内容')
        finally:
            os.unlink(path)

    def test_nonexistent_returns_empty(self):
        self.assertEqual(utils_cjk.load_text('/nonexistent/NoSuchFile.txt'), '')

    def test_directory_returns_empty(self):
        d = tempfile.mkdtemp()
        try:
            self.assertEqual(utils_cjk.load_text(d), '')
        finally:
            os.rmdir(d)


class TestSectionRegex(unittest.TestCase):
    """SECTION_RE 正则匹配。"""

    def test_matches_section_marker(self):
        m = utils_cjk.SECTION_RE.search('###1. 标题')
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1), '1')

    def test_matches_multiline(self):
        text = '前言\n###3. 第三节\n内容'
        matches = list(utils_cjk.SECTION_RE.finditer(text))
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].group(1), '3')

    def test_no_match_without_hash(self):
        text = '##1. 不是节标记\n普通标题'
        matches = list(utils_cjk.SECTION_RE.finditer(text))
        self.assertEqual(len(matches), 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
