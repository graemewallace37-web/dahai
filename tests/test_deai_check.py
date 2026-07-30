#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""deai_check.py 回归测试 —— 6 类 blocking / 量化指标 / verdict 阈值 / ERR。

判定契约（v2.6 加严）：
  - PASS：无 blocking + 禁用词 ≤3/千字
  - WARN：1 blocking 或禁用词 3–8/千字 等
  - FAIL：blocking≥2 或禁用词 >8/千字 或 gate_issues≥3 等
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

import deai_check


class TestBlockingPatterns(unittest.TestCase):
    """6 类 blocking 确定性检测。"""

    def test_not_is_comparison(self):
        """否定翻转「不是A，而是B」应命中。"""
        findings = deai_check.find_blocking('他不是冷漠，而是绝望。这不是巧合，是必然。')
        types = [f['type'] for f in findings]
        self.assertIn('not-is-comparison', types)

    def test_em_dash(self):
        """破折号应命中。"""
        findings = deai_check.find_blocking('他走了——然后停下。')
        types = [f['type'] for f in findings]
        self.assertIn('em-dash', types)

    def test_markdown_table_separator_not_em_dash(self):
        """Markdown 表格分隔线不应误判为破折号 AI 腔。"""
        findings = deai_check.find_blocking('| 项 | 值 |\n|---|---:|\n| 开端 | N1—N3 |')
        types = [f['type'] for f in findings]
        self.assertNotIn('em-dash', types)

    def test_numeric_range_dash_not_em_dash(self):
        """编号/字数范围里的破折号不按叙事破折号处理。"""
        findings = deai_check.find_blocking('这一段覆盖 N1—N3，字数约 1000—1300。')
        types = [f['type'] for f in findings]
        self.assertNotIn('em-dash', types)

    def test_inline_em_dash_still_blocking(self):
        """非表格、非数字范围的内嵌破折号仍应命中。"""
        findings = deai_check.find_blocking('甜—怕—甜—怕的节奏反复出现。')
        types = [f['type'] for f in findings]
        self.assertIn('em-dash', types)

    def test_voice_contrast(self):
        """声线反差腔应命中。"""
        findings = deai_check.find_blocking('她声音不大，却带着不容置疑的力量。')
        types = [f['type'] for f in findings]
        self.assertIn('voice-contrast', types)

    def test_negation_parade(self):
        """否定排比应命中。"""
        findings = deai_check.find_blocking('没有伴奏，没有和声，没有提词器。')
        types = [f['type'] for f in findings]
        self.assertIn('negation-parade', types)

    def test_reverse_not_is(self):
        """反序对比「是A，不是B」应命中。"""
        findings = deai_check.find_blocking('是真嗓子，不是修音修出来的。')
        types = [f['type'] for f in findings]
        self.assertIn('reverse-not-is', types)

    def test_trailer_ending(self):
        """章末预告腔应命中（文末窗口内）。"""
        text = '正文内容很多。' * 50 + '他不知道的是，更大的风暴即将来临。没人知道，这才刚刚开始。'
        findings = deai_check.find_blocking(text)
        types = [f['type'] for f in findings]
        self.assertIn('trailer-ending', types)

    def test_clean_text_no_blocking(self):
        """干净文字无 blocking。"""
        text = '他把礼簿拍在桌上。茶水洒了。她别过脸，把照片塞进抽屉。'
        findings = deai_check.find_blocking(text)
        self.assertEqual(len(findings), 0, f'干净文字不应有 blocking: {findings}')

    def test_quoted_dialogue_exempt(self):
        """引号内台词不算 blocking（口语自然表达）。"""
        text = '她说：「不是我不愿意，而是他不配。」'
        findings = deai_check.find_blocking(text)
        not_is = [f for f in findings if f['type'] == 'not-is-comparison']
        self.assertEqual(len(not_is), 0, '引号内否定翻转不应命中')

    def test_quote_emphasis_tic(self):
        """抽象词反复加引号点题应命中。"""
        text = '所谓「真相」终于浮出水面。那场「审判」也在此刻开始。'
        findings = deai_check.find_blocking(text)
        types = [f['type'] for f in findings]
        self.assertIn('quote-emphasis-tic', types)

    def test_dialogue_quote_emphasis_exempt(self):
        """台词里偶尔说抽象词不应按引号强调 tic 误杀。"""
        text = '她说：「真相？」我回答：「清算。」'
        findings = deai_check.find_blocking(text)
        types = [f['type'] for f in findings]
        self.assertNotIn('quote-emphasis-tic', types)


class TestMetrics(unittest.TestCase):
    """6 项量化指标。"""

    def test_banned_word_density(self):
        """禁用词密度计算。"""
        text = '心中一惊。鼻子一酸。瞳孔骤缩。如坠冰窟。命运的齿轮。' * 5
        m = deai_check.compute_metrics(text)
        self.assertGreater(m['banned_density'], 0)
        self.assertIn(m['banned_level'], ('轻度', '中度', '重度'))

    def test_dialogue_tag_density(self):
        """对话标签密度计算。"""
        text = '他说道：「你好。」她问道：「什么？」他笑道：「哈哈。」' * 3
        m = deai_check.compute_metrics(text)
        self.assertGreater(m['tag_density'], 0)

    def test_clean_text_light_level(self):
        """干净文字应为轻度。"""
        text = '他把礼簿拍在桌上。茶水洒了。她别过脸。'
        m = deai_check.compute_metrics(text)
        self.assertEqual(m['banned_level'], '轻度')

    def test_metrics_all_fields_present(self):
        """指标 dict 包含所有字段。"""
        m = deai_check.compute_metrics('测试文字。')
        for field in ('banned_density', 'banned_level', 'parallel_count',
                      'parallel_level', 'psych_ratio', 'psych_level',
                      'tag_density', 'tag_level', 'avg_sentences',
                      'sent_level', 'repeat_density', 'repeat_level',
                      'char_count'):
            self.assertIn(field, m, f'指标缺字段 {field}')


class TestVerdictLogic(unittest.TestCase):
    """compute_verdict 阈值。"""

    def test_clean_text_pass(self):
        """干净文字 → PASS。"""
        text = '他把礼簿拍在桌上。茶水洒了。她别过脸。'
        result = deai_check.scan(text)
        self.assertEqual(result['verdict'], 'PASS')

    def test_blocking_warns(self):
        """有 blocking → 至少 WARN。"""
        text = '他走了——然后停下。' + '正常文字。' * 20
        result = deai_check.scan(text)
        self.assertIn(result['verdict'], ('WARN', 'FAIL'))

    def test_heavy_ai_fails(self):
        """重度 AI 味 → FAIL。"""
        text = ('心中一惊。鼻子一酸。瞳孔骤缩。如坠冰窟。命运的齿轮。'
                '眼中闪过一丝悲伤。嘴角勾起一抹冷笑。缓缓开口。'
                '仿佛能穿透一切一般。深吸一口气。不禁微微颤抖。') * 5
        result = deai_check.scan(text)
        self.assertEqual(result['verdict'], 'FAIL')


class TestCliJson(unittest.TestCase):
    """CLI --json + ERR。"""

    def _run(self, text, *extra_args):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'deai_check.py'),
                 path, '--json', *extra_args],
                capture_output=True, text=True, timeout=30)
            return json.loads(out.stdout), out.returncode
        finally:
            os.unlink(path)

    def test_json_output(self):
        data, rc = self._run('他把礼簿拍在桌上。')
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 1)
        self.assertIn('verdict', data[0])
        self.assertEqual(rc, 0, 'advisory: FAIL 也 exit 0')

    def test_err_on_missing_file(self):
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'deai_check.py'),
             '/nonexistent/file.txt', '--json'],
            capture_output=True, text=True, timeout=10)
        data = json.loads(out.stdout)
        self.assertEqual(data[0]['verdict'], 'ERR')

    def test_help_flag(self):
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'deai_check.py'), '--help'],
            capture_output=True, text=True, timeout=10)
        self.assertEqual(out.returncode, 0)
        self.assertIn('Gate', out.stdout)


if __name__ == '__main__':
    unittest.main()
