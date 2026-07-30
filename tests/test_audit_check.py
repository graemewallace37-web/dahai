#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_check.py 回归测试 —— 硬红线 FAIL / 软提醒 NEED_FIX / --strict / PASS / --extra / --json。

判定契约（scripts/audit_check.py docstring + scan()）：
  - 硬红线 HARD 命中 => FAIL
  - 软提醒 SOFT 命中 => NEED_FIX（--strict 时升为 FAIL）
  - --extra 命中重复水段 => NEED_FIX
  - 全无 => PASS
词表同步须知见 references/INDEX.md §四。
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

import audit_check


class TestScan(unittest.TestCase):
    """scan() 函数直测：硬/软/extra 三类命中。"""

    def test_hard_redline_hit(self):
        hard, soft, extra = audit_check.scan('他们做了那种事，赤裸相对。')
        self.assertTrue(len(hard) > 0, '硬红线应命中 做爱/赤裸')

    def test_violence_hardline_hit(self):
        hard, soft, extra = audit_check.scan('现场血肉模糊，肠子流出。')
        self.assertTrue(len(hard) > 0, '暴力硬红线应命中')

    def test_soft_aitemplate_hit(self):
        hard, soft, extra = audit_check.scan('我心中一惊，鼻子一酸。')
        self.assertTrue(len(soft) > 0, 'AI 模板软提醒应命中')

    def test_clean_text_no_hit(self):
        hard, soft, extra = audit_check.scan('他转身离开，没有回头。')
        self.assertEqual(hard, [])
        self.assertEqual(soft, [])
        self.assertEqual(extra, [])

    def test_daily_shangchuang_not_flagged(self):
        """「关灯上床」日常睡眠义不应误伤（SOFT 语境正则需 跟/和/与/同/被 前缀）。"""
        hard, soft, extra = audit_check.scan('他关灯上床睡觉了。')
        self.assertEqual(soft, [], '日常「上床」不应命中软提醒')

    def test_sexual_context_shangchuang_flagged(self):
        """带对象的性暗示语境（跟...上床）应命中软提醒。"""
        hard, soft, extra = audit_check.scan('他跟我上了床。')
        self.assertTrue(len(soft) > 0, '性暗示语境应命中')

    def test_pad_repeat_detected(self):
        """--extra 重复水段（同句重复 >=3 次）应命中。"""
        hard, soft, extra = audit_check.scan('今天真烦啊今天真烦啊今天真烦啊')
        self.assertTrue(len(extra) > 0, '重复水段应被 --extra 检出')

    def test_hard_takes_priority_over_soft(self):
        # 同时含硬+软，硬优先（scan 返回两类，main 判 FAIL）
        hard, soft, extra = audit_check.scan('做爱时心中一惊。')
        self.assertTrue(len(hard) > 0)
        self.assertTrue(len(soft) > 0)


class TestVerdictLogic(unittest.TestCase):
    """main() 综合 verdict：FAIL / NEED_FIX / PASS / --strict 升级。"""

    def _run(self, text, *extra_args):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'audit_check.py'),
                 path, '--json', *extra_args],
                capture_output=True, text=True, timeout=30)
            return json.loads(out.stdout)[0]
        finally:
            os.unlink(path)

    def test_hard_fail(self):
        r = self._run('他做爱了。')
        self.assertEqual(r['verdict'], 'FAIL')
        self.assertTrue(len(r['hard']) > 0)

    def test_soft_need_fix_default(self):
        r = self._run('我心中一惊。')
        self.assertEqual(r['verdict'], 'NEED_FIX')
        self.assertTrue(len(r['soft']) > 0)

    def test_soft_strict_upgrades_to_fail(self):
        r = self._run('我心中一惊。', '--strict')
        self.assertEqual(r['verdict'], 'FAIL')

    def test_clean_pass(self):
        r = self._run('他转身离开，没有回头。')
        self.assertEqual(r['verdict'], 'PASS')

    def test_extra_repeat_need_fix(self):
        r = self._run('今天真烦啊今天真烦啊今天真烦啊', '--extra')
        self.assertEqual(r['verdict'], 'NEED_FIX')
        self.assertTrue(len(r['extra']) > 0)

    def test_extra_without_flag_not_reported(self):
        # 不带 --extra 时 extra 字段为空列表（即使有重复）
        r = self._run('今天真烦啊今天真烦啊今天真烦啊')
        self.assertEqual(r['extra'], [])

    def test_strict_clean_still_pass(self):
        # --strict 对干净文本不影响
        r = self._run('他转身离开。', '--strict')
        self.assertEqual(r['verdict'], 'PASS')


class TestCLIOutput(unittest.TestCase):
    """CLI 输出格式与退出码。"""

    def test_plain_output_fail_label(self):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write('做爱')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'audit_check.py'), path],
                capture_output=True, text=True, timeout=30)
            self.assertIn('[FAIL]', out.stdout)
            self.assertIn('硬红线', out.stdout)
        finally:
            os.unlink(path)

    def test_plain_output_pass_clean(self):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write('他转身离开，没有回头。')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'audit_check.py'), path],
                capture_output=True, text=True, timeout=30)
            self.assertIn('[PASS]', out.stdout)
        finally:
            os.unlink(path)

    def test_exit_code_zero_even_when_fail(self):
        # 建议性脚本，FAIL 不改退出码
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write('做爱')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'audit_check.py'), path],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0)
        finally:
            os.unlink(path)


class TestErrorHandling(unittest.TestCase):
    """ERR 路径：不存在文件 / 空文件 / GBK 编码 / 错误输出格式 / 坏文件混搭。

    契约（scripts/audit_check.py main()）：
      - open() 失败 => verdict='ERR', error=str(e)
      - 空文件 => scan('') 无命中 => verdict='PASS'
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
            [sys.executable, os.path.join(SCRIPTS, 'audit_check.py'),
             path, '--json', *extra],
            capture_output=True, text=True, timeout=30)
        return json.loads(out.stdout)

    def test_nonexistent_file_returns_err(self):
        """不存在文件 => verdict='ERR', 含 error 字段。"""
        data = self._run_json('/nonexistent/NoSuchFile_audit.txt')
        self.assertEqual(data[0]['verdict'], 'ERR')
        self.assertIn('error', data[0])

    def test_empty_file_returns_pass(self):
        """空文件 => scan('') 无命中 => verdict='PASS'。"""
        path = self._write('')
        try:
            data = self._run_json(path)
            self.assertEqual(data[0]['verdict'], 'PASS')
            self.assertEqual(data[0]['hard'], [])
            self.assertEqual(data[0]['soft'], [])
        finally:
            os.unlink(path)

    def test_gbk_encoded_file_no_crash(self):
        """GBK 编码文件以 errors='ignore' 读取，不崩溃，返回有效 JSON。"""
        path = self._write_gbk('他转身离开了没有回头')  # GBK 编码
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'audit_check.py'),
                 path, '--json'],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0)
            data = json.loads(out.stdout)
            self.assertIn(data[0]['verdict'], ('PASS', 'NEED_FIX', 'FAIL'))
        finally:
            os.unlink(path)

    def test_err_plain_output_has_error_label(self):
        """不存在文件的非 --json 输出含「读取错误」。"""
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'audit_check.py'),
             '/nonexistent/NoSuchFile_audit.txt'],
            capture_output=True, text=True, timeout=30)
        self.assertIn('读取错误', out.stdout)

    def test_multiple_files_mixed_good_and_bad(self):
        """一个好文件 + 一个不存在文件 => 好文件 PASS，坏文件 ERR。"""
        good = self._write('他转身离开了。')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'audit_check.py'),
                 good, '/nonexistent/NoSuchFile_audit2.txt', '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(len(data), 2)
            self.assertEqual(data[0]['verdict'], 'PASS')
            self.assertEqual(data[1]['verdict'], 'ERR')
        finally:
            os.unlink(good)


if __name__ == '__main__':
    unittest.main(verbosity=2)
