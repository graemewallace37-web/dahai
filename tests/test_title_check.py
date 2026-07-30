#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""title_check.py 回归测试 —— 三要素 HIGH/MEDIUM/LOW + 候选推荐 + 字符串/文件输入 + IMPLICIT_PERP。

判定契约（scripts/title_check.py rate()）：
  三要素：施害者 PERP + 极端行为 EXTREME + 我反手 REVERSE
  全中(3) => HIGH；中 2 => MEDIUM；<2 => LOW
  IMPLICIT_PERP（退婚/退亲/悔婚/和离/休书/退掉/掉头）隐含伴侣即施害者，计入 PERP
  suggest_titles：HIGH 返回空；非 HIGH 返回 2-3 个补全候选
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

import title_check
import delivery_naming


class TestRate(unittest.TestCase):
    """rate() 三要素判定。"""

    def test_high_three_elements(self):
        # 新娘(PERP) + 跑了(EXTREME) + 翻(REVERSE)
        rating, parts = title_check.rate('婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来')
        self.assertEqual(rating, 'HIGH')
        self.assertTrue(parts['perp'])
        self.assertTrue(parts['extreme'])
        self.assertTrue(parts['reverse'])

    def test_medium_two_elements(self):
        # 新娘(PERP) + 跑了(EXTREME)，无反手
        rating, parts = title_check.rate('新娘跑了')
        self.assertEqual(rating, 'MEDIUM')
        self.assertTrue(parts['perp'])
        self.assertTrue(parts['extreme'])
        self.assertFalse(parts['reverse'])

    def test_low_one_element(self):
        # 仅一个要素或无
        rating, parts = title_check.rate('今天天气真好')
        self.assertEqual(rating, 'LOW')
        self.assertFalse(parts['perp'])
        self.assertFalse(parts['extreme'])
        self.assertFalse(parts['reverse'])

    def test_implicit_perp_tuihun_counts(self):
        # 退婚 => IMPLICIT_PERP 计入 PERP；退婚也在 EXTREME；退在 REVERSE
        rating, parts = title_check.rate('大婚当街退婚')
        self.assertEqual(rating, 'HIGH')
        self.assertTrue(parts['perp'], '退婚应通过 IMPLICIT_PERP 计入施害者')

    def test_implicit_perp_heli(self):
        rating, parts = title_check.rate('她递来一纸和离书，我转身离开')
        # 和离 => IMPLICIT_PERP；书? 和离不在 extreme，离开不在 reverse 列表
        self.assertTrue(parts['perp'], '和离应计入 IMPLICIT_PERP')

    def test_perp_longest_match(self):
        # 多施害者词命中取最长（实现按 len 倒序），但不影响 has_p 判定
        rating, parts = title_check.rate('未婚妻出轨，我当众翻出证据')
        self.assertEqual(rating, 'HIGH')

    def test_reverse_variants(self):
        for rev in ['报警', '反杀', '起诉', '拉黑', '吐出来']:
            with self.subTest(reverse=rev):
                title = f'老公出轨，我{rev}他'
                rating, parts = title_check.rate(title)
                self.assertTrue(parts['reverse'], f'反手词 {rev} 应命中')
                self.assertTrue(parts['perp'])
                self.assertTrue(parts['extreme'])


class TestSuggestTitles(unittest.TestCase):
    """suggest_titles 候选推荐逻辑。"""

    def test_high_returns_empty(self):
        parts = {'perp': True, 'extreme': True, 'reverse': True}
        out = title_check.suggest_titles('新娘跑了，我翻礼簿', parts)
        self.assertEqual(out, [], 'HIGH 不应给候选')

    def test_low_returns_candidates(self):
        parts = {'perp': False, 'extreme': False, 'reverse': False}
        out = title_check.suggest_titles('今天天气真好', parts)
        self.assertGreaterEqual(len(out), 2, '非 HIGH 应给 2-3 候选')
        self.assertLessEqual(len(out), 3)

    def test_missing_extreme_only(self):
        parts = {'perp': True, 'extreme': False, 'reverse': True}
        out = title_check.suggest_titles('老公被我反杀', parts)
        self.assertGreaterEqual(len(out), 1)

    def test_missing_reverse_only(self):
        parts = {'perp': True, 'extreme': True, 'reverse': False}
        out = title_check.suggest_titles('新娘出轨了', parts)
        self.assertGreaterEqual(len(out), 1)

    def test_candidates_deduplicated(self):
        parts = {'perp': False, 'extreme': False, 'reverse': False}
        out = title_check.suggest_titles('随便', parts)
        self.assertEqual(len(out), len(set(out)), '候选不应重复')

    def test_candidates_use_identified_perp(self):
        # 已识别施害者应出现在候选中
        parts = {'perp': True, 'extreme': False, 'reverse': False}
        out = title_check.suggest_titles('闺蜜背叛了我', parts)
        joined = ''.join(out)
        self.assertIn('闺蜜', joined)


class TestExtractTitle(unittest.TestCase):
    """extract_title：文件取首行 / 字符串直传。"""

    def test_string_passthrough(self):
        self.assertEqual(title_check.extract_title('婚礼当天新娘跑了'), '婚礼当天新娘跑了')

    def test_file_takes_first_nonempty_line(self):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write('\n  \n婚礼当天新娘跑了，我翻礼簿\n\n正文内容...')
        try:
            self.assertEqual(title_check.extract_title(path),
                             '婚礼当天新娘跑了，我翻礼簿')
        finally:
            os.unlink(path)

    def test_txt_suffix_treated_as_file(self):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write('标题行\n正文')
        try:
            self.assertEqual(title_check.extract_title(path), '标题行')
        finally:
            os.unlink(path)

    def test_delivery_naming_and_title_check_share_setting_title(self):
        fd, path = tempfile.mkstemp(suffix='.md')
        book = '婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来'
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(f'# 设定\n## 基本信息\n- 标题：{book}\n###1. 开场\n正文\n')
        try:
            with open(path, encoding='utf-8') as f:
                text = f.read()
            self.assertEqual(title_check.extract_title(path), delivery_naming.extract_title_from_text(text))
        finally:
            os.unlink(path)

    def test_skip_section_markers_prefer_title_field(self):
        """###1. 节标不得当标题；优先读「标题：」。"""
        fd, path = tempfile.mkstemp(suffix='.md')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(
                '# 设定\n'
                '- 标题：婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来\n'
                '###1.\n'
                '正文开场……\n'
            )
        try:
            t = title_check.extract_title(path)
            self.assertIn('新娘跑了', t)
            self.assertNotIn('###', t)
            self.assertNotEqual(t, '###1.')
        finally:
            os.unlink(path)

    def test_skip_section_marker_without_title_field(self):
        fd, path = tempfile.mkstemp(suffix='.md')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write('###1. 开场\n他走了，我翻出证据反手清算\n')
        try:
            t = title_check.extract_title(path)
            self.assertNotIn('###', t)
            # 应落到像标题的叙事行，而非节标
            self.assertTrue(len(t) > 4)
        finally:
            os.unlink(path)


class TestCLI(unittest.TestCase):
    """CLI：字符串/文件输入 + --json + 退出码。"""

    def test_string_title_high_json(self):
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'title_check.py'),
             '婚礼当天新娘跑了，我当众翻礼簿', '--json'],
            capture_output=True, text=True, timeout=30)
        data = json.loads(out.stdout)
        self.assertEqual(data[0]['rating'], 'HIGH')
        self.assertEqual(data[0]['suggestions'], [])

    def test_string_title_low_with_suggestions_json(self):
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'title_check.py'),
             '今天天气真好', '--json'],
            capture_output=True, text=True, timeout=30)
        data = json.loads(out.stdout)
        self.assertEqual(data[0]['rating'], 'LOW')
        self.assertGreaterEqual(len(data[0]['suggestions']), 2)

    def test_file_input_json(self):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write('老公出轨了，我当众翻出聊天记录\n正文...')
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'title_check.py'),
                 path, '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['rating'], 'HIGH')
            self.assertEqual(data[0]['title'], '老公出轨了，我当众翻出聊天记录')
        finally:
            os.unlink(path)

    def test_plain_output_three_elements(self):
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'title_check.py'),
             '新娘跑了，我翻礼簿'],
            capture_output=True, text=True, timeout=30)
        self.assertIn('[HIGH]', out.stdout)
        self.assertIn('施害者', out.stdout)
        self.assertIn('极端行为', out.stdout)
        self.assertIn('我反手', out.stdout)

    def test_plain_output_suggestions_list(self):
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'title_check.py'),
             '今天天气真好'],
            capture_output=True, text=True, timeout=30)
        self.assertIn('候选替换标题', out.stdout)
        self.assertIn('《', out.stdout)

    def test_exit_code_zero(self):
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'title_check.py'), '随便'],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0)


class TestErrorHandling(unittest.TestCase):
    """ERR 路径：不存在文件回退为字符串 / 空文件回退 / GBK 编码 / 目录路径。

    契约（scripts/title_check.py extract_title()）：
      - 参数含 / 或 .txt 后缀或路径存在 => 尝试 open 取首行
      - open 失败(except) => 返回 arg 原字符串，不报 ERR（与其他脚本不同）
      - 空文件（无非空行）=> for 循环结束无 return => 返回 arg 原字符串
      - errors='ignore' 吞编码异常，不崩溃
      - title_check 无 ERR 状态，始终返回 rating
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

    def test_nonexistent_txt_falls_back_to_string(self):
        """不存在 .txt 文件 => open 失败 => 返回路径字符串 => rate() 评 LOW。"""
        fake_path = '/nonexistent/NoSuchFile_title.txt'
        # extract_title 返回路径字符串本身
        result = title_check.extract_title(fake_path)
        self.assertEqual(result, fake_path)
        # rate 对路径字符串评级 => 无三要素 => LOW
        rating, parts = title_check.rate(result)
        self.assertEqual(rating, 'LOW')

    def test_nonexistent_path_with_slash_falls_back(self):
        """含 / 的不存在路径 => open 失败 => 返回路径字符串。"""
        fake_path = '/tmp/nonexistent_title_check_path'
        result = title_check.extract_title(fake_path)
        self.assertEqual(result, fake_path)

    def test_empty_file_falls_back_to_arg(self):
        """空文件（无非空行）=> for 循环无 return => 返回 arg（路径字符串）。"""
        path = self._write('   \n\n  \n')  # 只有空白行
        try:
            result = title_check.extract_title(path)
            # 空文件所有行 strip() 后为空，for 循环不 return，走到底部 return arg
            self.assertEqual(result, path)
        finally:
            os.unlink(path)

    def test_gbk_file_no_crash(self):
        """GBK 编码文件以 errors='ignore' 读取，不崩溃，返回有效 rating。"""
        path = self._write_gbk('新娘跑了翻礼簿')  # GBK 编码
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'title_check.py'),
                 path, '--json'],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0)
            data = json.loads(out.stdout)
            self.assertIn(data[0]['rating'], ('HIGH', 'MEDIUM', 'LOW'))
        finally:
            os.unlink(path)

    def test_directory_as_file_falls_back(self):
        """传目录路径 => open 抛 IsADirectoryError => except 返回 arg 字符串。"""
        d = tempfile.mkdtemp()
        try:
            result = title_check.extract_title(d)
            # 目录路径无 / 结尾但 path.exists 为 True，open 抛异常 => 返回 arg
            self.assertEqual(result, d)
        finally:
            os.rmdir(d)


if __name__ == '__main__':
    unittest.main(verbosity=2)
