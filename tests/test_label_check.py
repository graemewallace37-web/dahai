#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""label_check.py 测试 —— 词表加载 / 标签解析 / 命中 / 未命中 / 分布 / ERR。

契约（scripts/label_check.py）：
  - load_vocab：解析 '## N. 维度名' + 表格行，返回 {维度: [(标签, 频向), ...]}
  - parse_labels：re.findall(r'\*\*(.+?)\*\*', text) 提取加粗标签
  - check_labels：全命中 => PASS；有未命中 => FAIL
"""
import os
import sys
import json
import tempfile
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, 'scripts')
REFERENCES = os.path.join(ROOT, 'references')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import label_check

PY = sys.executable
LABEL_CHECK = os.path.join(SCRIPTS, 'label_check.py')
VOCAB = os.path.join(REFERENCES, '标签词表.md')


def _make_file(text, suffix='.txt'):
    fd, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(text)
    return path


class TestLoadVocab(unittest.TestCase):
    """load_vocab 解析标签词表。"""

    def test_load_real_vocab(self):
        vocab = label_check.load_vocab(VOCAB)
        self.assertIn('主分类', vocab)
        self.assertIn('情节', vocab)
        self.assertIn('角色', vocab)
        self.assertIn('情绪', vocab)
        self.assertIn('背景', vocab)
        # 主分类应有多个标签
        self.assertTrue(len(vocab['主分类']) > 10)
        # 每个条目是 (标签, 频向) 元组
        label, freq = vocab['主分类'][0]
        self.assertTrue(isinstance(label, str))
        self.assertTrue(isinstance(freq, str))

    def test_vocab_labels_known(self):
        vocab = label_check.load_vocab(VOCAB)
        all_labels = set()
        for entries in vocab.values():
            for label, freq in entries:
                all_labels.add(label)
        # 抽查几个已知标签
        self.assertIn('婚姻家庭', all_labels)
        self.assertIn('重生', all_labels)
        self.assertIn('爽文', all_labels)
        self.assertIn('现代', all_labels)

    def test_nonexistent_returns_empty(self):
        self.assertEqual(label_check.load_vocab('/nonexistent/vocab.md'), {})


class TestParseLabels(unittest.TestCase):
    """parse_labels 解析标签.txt 加粗格式。"""

    def test_parse_bold_labels(self):
        text = '### 精选标签\n1. **婚姻家庭**（说明）\n2. **婚恋**（说明）\n'
        path = _make_file(text)
        try:
            labels = label_check.parse_labels(path)
            self.assertEqual(labels, ['婚姻家庭', '婚恋'])
        finally:
            os.unlink(path)

    def test_parse_no_bold_returns_empty(self):
        text = '普通文本无加粗'
        path = _make_file(text)
        try:
            self.assertEqual(label_check.parse_labels(path), [])
        finally:
            os.unlink(path)

    def test_nonexistent_returns_empty(self):
        self.assertEqual(label_check.parse_labels('/nonexistent/labels.txt'), [])


class TestCheckLabels(unittest.TestCase):
    """check_labels 校验逻辑。"""

    def setUp(self):
        self.vocab = label_check.load_vocab(VOCAB)

    def test_all_matched_pass(self):
        labels = ['婚姻家庭', '婚恋', '先虐后甜', '救赎', '萌宝', '奶爸', '家庭', '现代']
        r = label_check.check_labels(labels, self.vocab)
        self.assertEqual(r['verdict'], 'PASS')
        self.assertEqual(r['label_count'], 8)
        self.assertEqual(len(r['matched']), 8)
        self.assertEqual(len(r['unmatched']), 0)

    def test_unmatched_fail(self):
        labels = ['婚姻家庭', '不存在的标签', '婚恋']
        r = label_check.check_labels(labels, self.vocab)
        self.assertEqual(r['verdict'], 'FAIL')
        self.assertIn('不存在的标签', r['unmatched'])
        self.assertIn('婚姻家庭', r['matched'])

    def test_distribution(self):
        labels = ['婚姻家庭', '婚恋', '萌宝', '爽文', '现代']
        r = label_check.check_labels(labels, self.vocab)
        dist = r['distribution']
        self.assertEqual(dist['主分类'], 1)  # 婚姻家庭
        self.assertEqual(dist['情节'], 1)    # 婚恋
        self.assertEqual(dist['角色'], 1)    # 萌宝
        self.assertEqual(dist['情绪'], 1)    # 爽文
        self.assertEqual(dist['背景'], 1)    # 现代

    def test_empty_labels(self):
        r = label_check.check_labels([], self.vocab)
        self.assertEqual(r['verdict'], 'PASS')
        self.assertEqual(r['label_count'], 0)


class TestCLI(unittest.TestCase):
    """CLI 行为：--json / --vocab / ERR。"""

    def test_json_output(self):
        text = '1. **婚姻家庭**（说明）\n2. **婚恋**（说明）\n'
        path = _make_file(text)
        try:
            out = subprocess.run(
                [PY, LABEL_CHECK, path, '--vocab', VOCAB, '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data['verdict'], 'PASS')
            self.assertEqual(data['label_count'], 2)
        finally:
            os.unlink(path)

    def test_nonexistent_file(self):
        out = subprocess.run(
            [PY, LABEL_CHECK, '/nonexistent/labels.txt', '--vocab', VOCAB, '--json'],
            capture_output=True, text=True, timeout=30)
        data = json.loads(out.stdout)
        self.assertEqual(data['verdict'], 'FAIL')
        self.assertEqual(data['label_count'], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
