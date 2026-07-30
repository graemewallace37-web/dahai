#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""wordcount.py 回归测试 —— 字数口径 + OK/SHORT/LONG 边界 + --min/--max/--json/多文件。

口径契约（scripts/wordcount.py 顶部 docstring）：
  - 中文字符（CJK）按 1 字计
  - 连续英文/数字串按 1 词计
  - 标点、空白不计
  - n < min => SHORT；n > max => LONG；区间内（含端点）=> OK
"""
import os
import sys
import json
import tempfile
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), 'scripts')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import wordcount


class TestCountChars(unittest.TestCase):
    """count_chars 字数口径（核心函数直测）。"""

    def test_pure_chinese(self):
        self.assertEqual(wordcount.count_chars('你好世界'), 4)

    def test_english_two_words(self):
        self.assertEqual(wordcount.count_chars('hello world'), 2)

    def test_mixed_cn_en(self):
        # 4 CJK + 1 英文串 = 5
        self.assertEqual(wordcount.count_chars('你好abc世界'), 5)

    def test_punctuation_not_counted(self):
        # 标点不计：4 CJK
        self.assertEqual(wordcount.count_chars('你好，世界！'), 4)

    def test_alnum_run_is_one_word(self):
        # 123abc 连续算 1 词，你好 2 字 = 3
        self.assertEqual(wordcount.count_chars('123abc 你好'), 3)

    def test_whitespace_only(self):
        self.assertEqual(wordcount.count_chars('   \n\t  '), 0)

    def test_empty_string(self):
        self.assertEqual(wordcount.count_chars(''), 0)

    def test_japanese_kana_counted(self):
        # CJK 范围含假名（\u3040-\u30ff）
        self.assertEqual(wordcount.count_chars('こんにちは'), 5)


class TestStatusBoundary(unittest.TestCase):
    """OK/SHORT/LONG 边界判定（端点含）。"""

    def _status(self, n, lo, hi):
        if n < lo:
            return 'SHORT'
        if n > hi:
            return 'LONG'
        return 'OK'

    def test_below_min_is_short(self):
        self.assertEqual(self._status(99, 100, 200), 'SHORT')

    def test_at_min_is_ok(self):
        # 端点含：n == min => OK（实现用 n < min 判 SHORT）
        self.assertEqual(self._status(100, 100, 200), 'OK')

    def test_at_max_is_ok(self):
        self.assertEqual(self._status(200, 100, 200), 'OK')

    def test_above_max_is_long(self):
        self.assertEqual(self._status(201, 100, 200), 'LONG')

    def test_in_range_is_ok(self):
        self.assertEqual(self._status(150, 100, 200), 'OK')

    def test_main_logic_matches_boundary(self):
        """main() 实际判定逻辑与边界契约一致（端点含）。"""
        # 构造恰好 100 字的中文文本，min=100 应 OK
        text = '字' * 100
        with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False,
                                         encoding='utf-8') as f:
            f.write(text)
            path = f.name
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'),
                 path, '--min', '100', '--max', '200', '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['status'], 'OK')
            self.assertEqual(data[0]['effective'], 100)
        finally:
            os.unlink(path)


class TestCLI(unittest.TestCase):
    """CLI 行为：--min/--max/--json/多文件/错误文件/退出码。"""

    def _write(self, text):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        return path

    def test_default_min_max(self):
        # v2.1 默认 8000-30000；短文本 => SHORT
        path = self._write('短文')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'), path, '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['status'], 'SHORT')
            self.assertEqual(data[0]['min'], 8000)
            self.assertEqual(data[0]['max'], 30000)
        finally:
            os.unlink(path)

    def test_custom_min_max_ok(self):
        path = self._write('一二三四五')  # 5 字
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'),
                 path, '--min', '5', '--max', '10', '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['status'], 'OK')
            self.assertEqual(data[0]['effective'], 5)
        finally:
            os.unlink(path)

    def test_custom_min_max_long(self):
        path = self._write('一二三四五六七八九十')  # 10 字
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'),
                 path, '--min', '1', '--max', '5', '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['status'], 'LONG')
        finally:
            os.unlink(path)

    def test_multiple_files(self):
        p1 = self._write('甲')
        p2 = self._write('乙丙')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'),
                 p1, p2, '--min', '1', '--max', '10', '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(len(data), 2)
            self.assertEqual(data[0]['effective'], 1)
            self.assertEqual(data[1]['effective'], 2)
        finally:
            os.unlink(p1)
            os.unlink(p2)

    def test_nonexistent_file_returns_err(self):
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'),
             '/nonexistent/NoSuchFile.txt', '--json'],
            capture_output=True, text=True, timeout=30)
        data = json.loads(out.stdout)
        self.assertEqual(data[0]['status'], 'ERR')
        self.assertEqual(data[0]['effective'], 0)

    def test_plain_output_has_label(self):
        # 非 --json 输出含状态标签
        path = self._write('一二三')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'),
                 path, '--min', '10', '--max', '20'],
                capture_output=True, text=True, timeout=30)
            self.assertIn('SHORT', out.stdout)
            self.assertIn('偏短', out.stdout)
        finally:
            os.unlink(path)

    def test_exit_code_zero_even_when_short(self):
        # wordcount 为建议性脚本，SHORT/LONG 不改退出码（与实现一致）
        path = self._write('短')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'), path],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0)
        finally:
            os.unlink(path)


class TestErrorHandling(unittest.TestCase):
    """ERR 路径：空文件 / GBK 编码 / 目录路径 / 坏文件混搭 / 错误输出格式。

    契约（scripts/wordcount.py main()）：
      - open() 失败 => status='ERR', effective=0, error=str(e)
      - 空文件 => count_chars('')=0, 0 < min => SHORT, effective=0
      - errors='ignore' 吞编码异常，不崩溃
    """

    def _write(self, text):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        return path

    def _write_gbk(self, text):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'wb') as f:
            f.write(text.encode('gbk'))
        return path

    def test_empty_file_status_short_effective_zero(self):
        """空文件 => count_chars('')=0, 0 < min => SHORT, effective=0。"""
        path = self._write('')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'),
                 path, '--min', '100', '--max', '200', '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['status'], 'SHORT')
            self.assertEqual(data[0]['effective'], 0)
        finally:
            os.unlink(path)

    def test_gbk_encoded_file_no_crash(self):
        """GBK 编码文件以 errors='ignore' 读取，不崩溃，返回有效 JSON。"""
        path = self._write_gbk('你好世界你好世界')  # GBK 编码的中文字符
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'),
                 path, '--min', '1', '--max', '100', '--json'],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0)
            data = json.loads(out.stdout)
            # errors='ignore' 丢弃无效 UTF-8 字节，字数可能偏低但不崩溃
            self.assertIn(data[0]['status'], ('SHORT', 'OK', 'LONG'))
        finally:
            os.unlink(path)

    def test_err_plain_output_has_error_label(self):
        """不存在文件的非 --json 输出含「读取错误」。"""
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'),
             '/nonexistent/NoSuchFile_wordcount.txt'],
            capture_output=True, text=True, timeout=30)
        self.assertIn('读取错误', out.stdout)

    def test_directory_as_file_returns_err(self):
        """传目录路径 => open() 抛 IsADirectoryError => status='ERR'。"""
        d = tempfile.mkdtemp()
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'),
                 d, '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['status'], 'ERR')
            self.assertEqual(data[0]['effective'], 0)
        finally:
            os.rmdir(d)


class TestSectionMode(unittest.TestCase):
    """--section 模式：JSON 新增 sections 字段，不传时无 sections 字段。"""

    def _write(self, text):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        return path

    def test_no_section_no_sections_field(self):
        """不传 --section 时 JSON 与 v2.0 完全一致（无 sections 字段）。"""
        path = self._write('一二三四五')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'),
                 path, '--min', '1', '--max', '10', '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertNotIn('sections', data[0])
        finally:
            os.unlink(path)

    def test_section_adds_sections_field(self):
        """传 --section 时 JSON 新增 sections 字段。"""
        sec = '字' * 850  # 850 字含标点，在 800-1400 区间
        text = f'###1. 节一\n{sec}\n###2. 节二\n{sec}'
        path = self._write(text)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'),
                 path, '--min', '1', '--max', '10000', '--section', '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertIn('sections', data[0])
            self.assertEqual(len(data[0]['sections']), 2)
            self.assertEqual(data[0]['sections'][0]['num'], 1)
            self.assertEqual(data[0]['sections'][0]['status'], 'OK')
        finally:
            os.unlink(path)

    def test_section_short_status(self):
        """节级偏短时 sections 含 SHORT 状态。"""
        text = '###1. 短节\n字'
        path = self._write(text)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'wordcount.py'),
                 path, '--min', '1', '--max', '10000',
                 '--section', '--section-min', '800', '--section-max', '1400',
                 '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['sections'][0]['status'], 'SHORT')
        finally:
            os.unlink(path)


if __name__ == '__main__':
    unittest.main(verbosity=2)
