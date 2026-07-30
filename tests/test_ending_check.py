#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ending_check.py 回归测试 —— 书面清算 + 文末余韵 HIGH/MEDIUM/LOW + --tail/--json。

判定契约（scripts/ending_check.py rate()）：
  ① 书面清算 SETTLE（全篇扫）：离婚/报警/合同生效/赔偿/起诉/和离/休书/签字/判决/分手/拉黑/退婚…
  ② 余韵小动作 AFTERTASTE（默认文末 1800 字扫）：新锁/风雪/钥匙/照片/灯/烟/茶/信/背影/远去/转身…
  两要素全中 => HIGH；中其一 => MEDIUM；皆无 => LOW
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

import ending_check


class TestRate(unittest.TestCase):
    """rate() 函数直测。"""

    def test_high_settle_and_aftertaste(self):
        full = '他们最终离婚了。' + '正文' * 1000 + '她换了一把新锁，转身走进风雪里。'
        rating, parts = ending_check.rate(full, 1800)
        self.assertEqual(rating, 'HIGH')
        self.assertTrue(parts['settle'])
        self.assertTrue(parts['aftertaste'])

    def test_medium_settle_only(self):
        # 清算在篇中，余韵词在文末 tail 范围外
        full = '他们离婚了。' + '正文内容很多' * 500 + '一切结束了没有余韵词出现。'
        rating, parts = ending_check.rate(full, 100)
        self.assertEqual(rating, 'MEDIUM')
        self.assertTrue(parts['settle'])
        self.assertFalse(parts['aftertaste'])

    def test_medium_aftertaste_only(self):
        # 无清算词，文末有余韵
        full = '日常内容很多' * 500 + '她转身看向窗外的落日。'
        rating, parts = ending_check.rate(full, 1800)
        self.assertEqual(rating, 'MEDIUM')
        self.assertFalse(parts['settle'])
        self.assertTrue(parts['aftertaste'])

    def test_low_neither(self):
        full = '今天去公园玩了一整天，很开心。'
        rating, parts = ending_check.rate(full, 1800)
        self.assertEqual(rating, 'LOW')
        self.assertFalse(parts['settle'])
        self.assertFalse(parts['aftertaste'])

    def test_settle_scanned_full_text(self):
        # 清算词出现在篇首也应命中（全篇扫）
        full = '报警后他受到了法律制裁。' + '后续' * 1000
        rating, parts = ending_check.rate(full, 100)
        self.assertTrue(parts['settle'])

    def test_aftertaste_only_in_tail(self):
        # 余韵词在 tail 范围外不命中
        head = '她看着风雪发呆。'  # 余韵词在开头
        body = '正文' * 1000
        full = head + body + '一切结束了。'  # 文末无余韵词
        rating, parts = ending_check.rate(full, 50)
        self.assertFalse(parts['aftertaste'], 'tail 范围外的余韵词不应命中')


class TestTailParam(unittest.TestCase):
    """--tail 控制文末扫描字数。"""

    def test_tail_includes_aftertaste(self):
        # 余韵词靠近文末，tail 足够大时命中
        full = '清算' * 0 + '正文' * 1000 + '她转身走进风雪。'
        rating, parts = ending_check.rate(full, 1800)
        self.assertTrue(parts['aftertaste'])

    def test_small_tail_excludes_distant_aftertaste(self):
        # 余韵词距文末较远，小 tail 不命中
        full = '正文' * 1000 + '她转身走进风雪。' + '结尾' * 200
        rating, parts = ending_check.rate(full, 50)
        self.assertFalse(parts['aftertaste'])


class TestCLI(unittest.TestCase):
    """CLI：--tail/--json/多文件/退出码。"""

    def _write(self, text):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        return path

    def test_json_high(self):
        full = '他们离婚了。' + '正文' * 1000 + '她换了一把新锁，走进风雪。'
        path = self._write(full)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'ending_check.py'),
                 path, '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['rating'], 'HIGH')
            self.assertTrue(data[0]['settle'])
            self.assertTrue(data[0]['aftertaste'])
        finally:
            os.unlink(path)

    def test_json_low(self):
        path = self._write('今天去公园玩了一整天。')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'ending_check.py'),
                 path, '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['rating'], 'LOW')
        finally:
            os.unlink(path)

    def test_tail_flag(self):
        full = '他们离婚了。' + '正文' * 1000 + '她转身走进风雪。'
        path = self._write(full)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'ending_check.py'),
                 path, '--tail', '1800', '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['rating'], 'HIGH')
        finally:
            os.unlink(path)

    def test_plain_output_high(self):
        full = '他们离婚了。' + '正文' * 1000 + '她换了一把新锁，走进风雪。'
        path = self._write(full)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'ending_check.py'), path],
                capture_output=True, text=True, timeout=30)
            self.assertIn('[HIGH]', out.stdout)
            self.assertIn('书面清算', out.stdout)
            self.assertIn('文末余韵', out.stdout)
        finally:
            os.unlink(path)

    def test_low_plain_has_advice(self):
        path = self._write('今天去公园玩了一整天。')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'ending_check.py'), path],
                capture_output=True, text=True, timeout=30)
            self.assertIn('建议', out.stdout)
        finally:
            os.unlink(path)

    def test_exit_code_zero(self):
        path = self._write('普通结尾。')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'ending_check.py'), path],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0)
        finally:
            os.unlink(path)


class TestErrorHandling(unittest.TestCase):
    """ERR 路径：不存在文件 / 空文件 / GBK 编码 / 错误输出格式 / 目录路径。

    契约（scripts/ending_check.py main()）：
      - open() 失败 => rating='ERR', error=str(e)
      - 空文件 => rate('', tail) 无命中 => rating='LOW'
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

    def _run_json(self, path, *extra):
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'ending_check.py'),
             path, '--json', *extra],
            capture_output=True, text=True, timeout=30)
        return json.loads(out.stdout)

    def test_nonexistent_file_returns_err(self):
        """不存在文件 => rating='ERR', 含 error 字段。"""
        data = self._run_json('/nonexistent/NoSuchFile_ending.txt')
        self.assertEqual(data[0]['rating'], 'ERR')
        self.assertIn('error', data[0])

    def test_empty_file_returns_low(self):
        """空文件 => rate('', tail) 无命中 => rating='LOW'。"""
        path = self._write('')
        try:
            data = self._run_json(path)
            self.assertEqual(data[0]['rating'], 'LOW')
            self.assertFalse(data[0]['settle'])
            self.assertFalse(data[0]['aftertaste'])
        finally:
            os.unlink(path)

    def test_gbk_encoded_file_no_crash(self):
        """GBK 编码文件以 errors='ignore' 读取，不崩溃，返回有效 JSON。"""
        path = self._write_gbk('他们离婚了她换了一把新锁走进风雪')  # GBK 编码
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'ending_check.py'),
                 path, '--json'],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0)
            data = json.loads(out.stdout)
            self.assertIn(data[0]['rating'], ('HIGH', 'MEDIUM', 'LOW'))
        finally:
            os.unlink(path)

    def test_err_plain_output_has_error_label(self):
        """不存在文件的非 --json 输出含「读取错误」。"""
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'ending_check.py'),
             '/nonexistent/NoSuchFile_ending.txt'],
            capture_output=True, text=True, timeout=30)
        self.assertIn('读取错误', out.stdout)

    def test_directory_as_file_returns_err(self):
        """传目录路径 => open() 抛 IsADirectoryError => rating='ERR'。"""
        d = tempfile.mkdtemp()
        try:
            data = self._run_json(d)
            self.assertEqual(data[0]['rating'], 'ERR')
            self.assertIn('error', data[0])
        finally:
            os.rmdir(d)


if __name__ == '__main__':
    unittest.main(verbosity=2)
