#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""section_check.py 测试 —— ###N. 切分 + 含标点计数 + 边界 + 越界 FAIL + ERR + 多文件。

契约（scripts/section_check.py）：
  - 节级字数口径：count_chars_with_punct（所有非空白字符，含标点）
  - 全部在区间 [min, max] => OK；任一越界或无标记 => FAIL
  - 退出码恒为 0（CLI advisory；综合门禁由 check_all 体现）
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
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import section_check
import utils_cjk

PY = sys.executable
SECTION_CHECK = os.path.join(SCRIPTS, 'section_check.py')


def _make_file(text):
    fd, path = tempfile.mkstemp(suffix='.txt')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(text)
    return path


def _run_json(args):
    out = subprocess.run([PY, SECTION_CHECK, *args, '--json'],
                         capture_output=True, text=True, timeout=30)
    return json.loads(out.stdout)


class TestCheckSections(unittest.TestCase):
    """check_sections 核心函数直测。"""

    def test_all_sections_ok(self):
        # 每节 850 字（含标点），区间 800-1400 => OK
        sec = '字' * 850
        text = f'###1. 节一\n{sec}\n###2. 节二\n{sec}'
        r = section_check.check_sections(text, 800, 1400)
        self.assertEqual(r['verdict'], 'OK')
        self.assertEqual(r['section_count'], 2)
        self.assertEqual(len(r['sections']), 2)
        self.assertEqual(r['actions'], [])

    def test_short_section_fail(self):
        sec_short = '字' * 100  # 100 < 800
        sec_ok = '字' * 850
        text = f'###1. 短节\n{sec_short}\n###2. 正常节\n{sec_ok}'
        r = section_check.check_sections(text, 800, 1400)
        self.assertEqual(r['verdict'], 'FAIL')
        self.assertEqual(r['sections'][0]['status'], 'SHORT')
        self.assertEqual(r['sections'][1]['status'], 'OK')
        self.assertTrue(any('偏短' in a for a in r['actions']))

    def test_long_section_fail(self):
        sec_long = '字' * 2000  # 2000 > 1400
        text = f'###1. 长节\n{sec_long}'
        r = section_check.check_sections(text, 800, 1400)
        self.assertEqual(r['verdict'], 'FAIL')
        self.assertEqual(r['sections'][0]['status'], 'LONG')
        self.assertTrue(any('偏长' in a for a in r['actions']))

    def test_no_marker_fail(self):
        text = '没有节标记的文本'
        r = section_check.check_sections(text, 800, 1400)
        self.assertEqual(r['verdict'], 'FAIL')
        self.assertEqual(r['section_count'], 0)
        self.assertIn('未检测到 ###N. 节标记', r['actions'])

    def test_boundary_at_min_is_ok(self):
        # 恰好 800 字 => OK（端点含）
        sec = '字' * 800
        text = f'###1. 节\n{sec}'
        r = section_check.check_sections(text, 800, 1400)
        self.assertEqual(r['verdict'], 'OK')
        self.assertEqual(r['sections'][0]['status'], 'OK')

    def test_boundary_at_max_is_ok(self):
        # 恰好 1400 字 => OK（端点含）
        sec = '字' * 1400
        text = f'###1. 节\n{sec}'
        r = section_check.check_sections(text, 800, 1400)
        self.assertEqual(r['verdict'], 'OK')
        self.assertEqual(r['sections'][0]['status'], 'OK')

    def test_punct_counted(self):
        # 含标点字符也被计入
        # 800 个非空白字符（含标点）=> OK
        sec = '字。' * 400  # 800 非空白
        text = f'###1. 节\n{sec}'
        r = section_check.check_sections(text, 800, 1400)
        self.assertEqual(r['sections'][0]['count'], 800)
        self.assertEqual(r['sections'][0]['status'], 'OK')

    def test_over_limit_is_fail(self):
        """节级越界 verdict = FAIL（硬门禁）。"""
        sec_short = '字' * 10
        text = f'###1. 短\n{sec_short}'
        r = section_check.check_sections(text, 800, 1400)
        self.assertEqual(r['verdict'], 'FAIL')
        self.assertNotEqual(r['verdict'], 'WARN')
        self.assertNotEqual(r['verdict'], 'OK')


class TestCLI(unittest.TestCase):
    """CLI 行为：--json/--min/--max/多文件/ERR/退出码。"""

    def test_json_output_structure(self):
        sec = '字' * 850
        path = _make_file(f'###1. 节\n{sec}')
        try:
            data = _run_json([path])
            self.assertEqual(len(data), 1)
            r = data[0]
            self.assertIn('verdict', r)
            self.assertIn('section_count', r)
            self.assertIn('sections', r)
            self.assertIn('actions', r)
            self.assertIn('file', r)
        finally:
            os.unlink(path)

    def test_custom_min_max(self):
        sec = '字' * 50
        path = _make_file(f'###1. 节\n{sec}')
        try:
            data = _run_json([path, '--min', '10', '--max', '100'])
            self.assertEqual(data[0]['verdict'], 'OK')
            self.assertEqual(data[0]['sections'][0]['status'], 'OK')
        finally:
            os.unlink(path)

    def test_multiple_files(self):
        sec = '字' * 850
        p1 = _make_file(f'###1. 节\n{sec}')
        p2 = _make_file(f'###1. 节\n{sec}')
        try:
            data = _run_json([p1, p2])
            self.assertEqual(len(data), 2)
        finally:
            os.unlink(p1)
            os.unlink(p2)

    def test_nonexistent_file_err(self):
        data = _run_json(['/nonexistent/NoSuchFile_section.txt'])
        self.assertEqual(data[0]['verdict'], 'ERR')

    def test_exit_code_zero(self):
        """退出码恒为 0（CLI advisory）。"""
        path = _make_file('###1. 短\n字')
        try:
            out = subprocess.run([PY, SECTION_CHECK, path],
                                 capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0)
        finally:
            os.unlink(path)

    def test_plain_output_has_section_info(self):
        sec = '字' * 850
        path = _make_file(f'###1. 节一\n{sec}')
        try:
            out = subprocess.run([PY, SECTION_CHECK, path],
                                 capture_output=True, text=True, timeout=30)
            self.assertIn('OK', out.stdout)
            self.assertIn('节', out.stdout)
        finally:
            os.unlink(path)


if __name__ == '__main__':
    unittest.main(verbosity=2)
