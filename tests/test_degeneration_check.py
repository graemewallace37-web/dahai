#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""degeneration_check.py 回归测试 —— 复读/截断/工程词/占位符 + verdict。

判定契约（scripts/degeneration_check.py docstring + scan()）：
  - blocking 命中 → FAIL
  - 仅 advisory → WARN
  - 无 → PASS
  - advisory 退出码：FAIL 仍 exit 0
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

import degeneration_check


class TestRepetition(unittest.TestCase):
    """复读/打转检测。"""

    def test_adjacent_repeat(self):
        """紧邻整行重复 → blocking。"""
        text = '他拿起手机看了看。\n他拿起手机看了看。\n他拿起手机看了看。'
        result = degeneration_check.scan(text)
        rep = [f for f in result['findings'] if f['type'] == 'verbatim-repeat']
        self.assertTrue(len(rep) > 0, '紧邻重复应命中')

    def test_long_sentence_repeat(self):
        """长句重复 ≥3 次 → blocking。"""
        sentence = '他拿起手机看了看出租车上的转账记录然后叹了口气。'
        text = sentence + '\n' + sentence + '\n' + sentence
        result = degeneration_check.scan(text)
        rep = [f for f in result['findings'] if f['type'] == 'verbatim-repeat']
        self.assertTrue(len(rep) > 0, '长句重复应命中')

    def test_no_repeat_in_clean_text(self):
        """无复读的干净文字 → 无 verbatim-repeat。"""
        text = '他拿起手机。\n她别过脸。\n门关上了。'
        result = degeneration_check.scan(text)
        rep = [f for f in result['findings'] if f['type'] == 'verbatim-repeat']
        self.assertEqual(len(rep), 0)


class TestTruncation(unittest.TestCase):
    """截断检测。"""

    def test_truncated_text(self):
        """末尾无句末标点 → blocking。"""
        text = '他走到门口\n然后停了下来'
        result = degeneration_check.scan(text)
        trunc = [f for f in result['findings'] if f['type'] == 'truncated']
        self.assertTrue(len(trunc) > 0, '截断应命中')

    def test_proper_ending_no_truncation(self):
        """以句号结尾 → 无截断。"""
        text = '他走到门口。然后停了下来。'
        result = degeneration_check.scan(text)
        trunc = [f for f in result['findings'] if f['type'] == 'truncated']
        self.assertEqual(len(trunc), 0)


class TestMetaLeak(unittest.TestCase):
    """工程词泄漏检测。"""

    def test_tier1_meta_leak(self):
        """tier1 工程词 → blocking。"""
        text = '细纲里写到他要报警。情节点三提到了离婚。'
        result = degeneration_check.scan(text)
        meta = [f for f in result['findings'] if f['type'] == 'meta-leak'
                and f['severity'] == 'blocking']
        self.assertTrue(len(meta) > 0, 'tier1 工程词应 blocking')

    def test_placeholder_detected(self):
        """占位符/拒绝语 → blocking。"""
        text = '作为AI，我无法继续生成内容。此处省略三百字。'
        result = degeneration_check.scan(text)
        ph = [f for f in result['findings'] if f['type'] == 'placeholder']
        self.assertTrue(len(ph) > 0, '占位符应命中')


class TestVerdictAndCli(unittest.TestCase):
    """verdict + CLI。"""

    def test_clean_text_pass(self):
        """干净文字 → PASS。"""
        text = '他把礼簿拍在桌上。茶水洒了。她别过脸，把照片塞进抽屉。'
        result = degeneration_check.scan(text)
        self.assertEqual(result['verdict'], 'PASS')

    def test_blocking_fails(self):
        """有 blocking → FAIL。"""
        text = '他拿起手机看了看。\n他拿起手机看了看。\n他拿起手机看了看。'
        result = degeneration_check.scan(text)
        self.assertEqual(result['verdict'], 'FAIL')

    def _run(self, text, *extra_args):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'degeneration_check.py'),
                 path, '--json', *extra_args],
                capture_output=True, text=True, timeout=30)
            return json.loads(out.stdout), out.returncode
        finally:
            os.unlink(path)

    def test_json_output(self):
        data, rc = self._run('他走到门口。')
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 1)
        self.assertIn('verdict', data[0])
        self.assertEqual(rc, 0, 'advisory: FAIL 也 exit 0')

    def test_err_on_missing_file(self):
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'degeneration_check.py'),
             '/nonexistent/file.txt', '--json'],
            capture_output=True, text=True, timeout=10)
        data = json.loads(out.stdout)
        self.assertEqual(data[0]['verdict'], 'ERR')


if __name__ == '__main__':
    unittest.main()
