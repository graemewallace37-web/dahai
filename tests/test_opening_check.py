#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""opening_check.py 回归测试 —— 前 N 字炸裂度 + HIGH/MEDIUM/LOW + --top/--json。

评分契约（scripts/opening_check.py rate()）：
  +2 强冲突动作（捉/退婚/出轨/撕/翻/逼/跪/报警/离婚/砸…）
  +1 证据媒介（聊天记录/照片/录音/转账/礼簿/账册/监控/截图…）
  +1 首句短（<30 字，以 。！？… 收尾）
  +1 开头即对话（「 或 “）
  +1 钩子悬念（？? / 没想到 / 竟 / 居然 / 原来 / 偏偏 / 不料）
  >=4 => HIGH；2-3 => MEDIUM；<2 => LOW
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

import opening_check


class TestRate(unittest.TestCase):
    """rate() 函数直测：各维度计分与评级。"""

    def test_high_with_conflict_evidence_shortsent(self):
        # 强冲突(+2) + 证据(+1) + 首句短(+1) = 4 => HIGH
        text = '婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来。聊天记录为证。'
        rating, score, hit = opening_check.rate(text, 600)
        self.assertEqual(rating, 'HIGH')
        self.assertGreaterEqual(score, 4)
        self.assertIn('强冲突', hit)
        self.assertIn('证据媒介', hit)

    def test_high_with_all_dimensions(self):
        # 强冲突+证据+首句短+对话+钩子 = 6
        text = '「新娘跑了？」我翻出聊天记录，没想到她竟出轨了。'
        rating, score, hit = opening_check.rate(text, 600)
        self.assertEqual(rating, 'HIGH')
        self.assertIn('开口对话', hit)
        self.assertIn('钩子悬念', hit)

    def test_low_no_markers(self):
        # 长首句 + 无冲突/证据/对话/钩子 => 0 => LOW
        text = ('这是一个非常普通的早晨阳光透过窗帘洒在地板上我静静地坐在窗边'
                '看着远方发呆今天没有什么特别的事情发生。')
        rating, score, hit = opening_check.rate(text, 600)
        self.assertEqual(rating, 'LOW')
        self.assertEqual(score, 0)

    def test_conflict_only_is_medium(self):
        # 仅强冲突(+2)，首句长无证据无对话无钩子 => 2 => MEDIUM
        text = ('她出轨了这是一个很长的开头句子超过三十个字'
                '所以不会命中首句短判定。')
        rating, score, hit = opening_check.rate(text, 600)
        self.assertEqual(rating, 'MEDIUM')
        self.assertEqual(score, 2)

    def test_evidence_only_is_low(self):
        # 仅证据(+1) => 1 => LOW
        text = ('这是一段很长的开头超过三十个字所以不会命中首句短'
                '里面有聊天记录三个字。')
        rating, score, hit = opening_check.rate(text, 600)
        self.assertEqual(rating, 'LOW')
        self.assertEqual(score, 1)

    def test_short_first_sentence_bonus(self):
        # 首句 <30 字 + 。收尾 => +1
        text = '她走了。' + '后续' * 50
        rating, score, hit = opening_check.rate(text, 600)
        self.assertIn('首句短', hit)

    def test_long_first_sentence_no_bonus(self):
        # 首句 >=30 字（句末标点前）才不命中；此处 38 字无标点 => 不命中首句短
        text = ('今天天气非常不错阳光明媚微风轻拂我们一起去公园散步'
                '看看花草树木呼吸新鲜空气啊。后续内容。')
        rating, score, hit = opening_check.rate(text, 600)
        self.assertNotIn('首句短', hit)

    def test_rebirth_keywords_are_conflict(self):
        # 重生/前世 等属 CONFLICT
        text = '上一世她背叛了我，这一世我重生归来。'
        rating, score, hit = opening_check.rate(text, 600)
        self.assertIn('强冲突', hit)


class TestTopParam(unittest.TestCase):
    """--top 控制扫描前 N 字。"""

    def test_top_limits_scan(self):
        # 冲突词放在 top 范围外 => 不计
        head = '今天天气很好阳光明媚微风轻拂。' * 5  # 约 100 字无冲突
        tail = '新娘跑了，翻礼簿。'
        text = head + tail
        # top=50 只扫开头无冲突部分
        r_short, s_short, _ = opening_check.rate(text, 50)
        # top=300 扫到尾部冲突
        r_long, s_long, _ = opening_check.rate(text, 300)
        self.assertGreaterEqual(s_long, s_short)


class TestCLI(unittest.TestCase):
    """CLI：--top/--json/多文件/退出码。"""

    def _write(self, text):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        return path

    def test_json_high(self):
        text = '婚礼当天新娘跑了，我当众翻礼簿。聊天记录为证。'
        path = self._write(text)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'opening_check.py'),
                 path, '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['rating'], 'HIGH')
            self.assertIn('score', data[0])
            self.assertIsInstance(data[0]['hits'], list)
        finally:
            os.unlink(path)

    def test_json_low_with_suggestion(self):
        text = '这是一个非常普通的早晨阳光透过窗帘洒在地板上我静静发呆。'
        path = self._write(text)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'opening_check.py'),
                 path, '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['rating'], 'LOW')
        finally:
            os.unlink(path)

    def test_top_flag(self):
        text = '婚礼当天新娘跑了，我当众翻礼簿。'
        path = self._write(text)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'opening_check.py'),
                 path, '--top', '100', '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]['rating'], 'HIGH')
        finally:
            os.unlink(path)

    def test_plain_output_has_rating(self):
        text = '婚礼当天新娘跑了，我当众翻礼簿。聊天记录为证。'
        path = self._write(text)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'opening_check.py'), path],
                capture_output=True, text=True, timeout=30)
            self.assertIn('[HIGH]', out.stdout)
            self.assertIn('命中', out.stdout)
        finally:
            os.unlink(path)

    def test_low_plain_has_advice(self):
        text = '这是一个非常普通的早晨阳光透过窗帘洒在地板上我静静发呆。'
        path = self._write(text)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'opening_check.py'), path],
                capture_output=True, text=True, timeout=30)
            self.assertIn('建议', out.stdout)
        finally:
            os.unlink(path)

    def test_exit_code_zero(self):
        text = '普通文本。'
        path = self._write(text)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'opening_check.py'), path],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0)
        finally:
            os.unlink(path)


class TestErrorHandling(unittest.TestCase):
    """ERR 路径：不存在文件 / 空文件 / GBK 编码 / 错误输出格式 / 目录路径。

    契约（scripts/opening_check.py main()）：
      - open() 失败 => rating='ERR', error=str(e)
      - 空文件 => rate('', top) 无命中 => score=0, rating='LOW'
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
            [sys.executable, os.path.join(SCRIPTS, 'opening_check.py'),
             path, '--json', *extra],
            capture_output=True, text=True, timeout=30)
        return json.loads(out.stdout)

    def test_nonexistent_file_returns_err(self):
        """不存在文件 => rating='ERR', 含 error 字段。"""
        data = self._run_json('/nonexistent/NoSuchFile_opening.txt')
        self.assertEqual(data[0]['rating'], 'ERR')
        self.assertIn('error', data[0])

    def test_empty_file_returns_low(self):
        """空文件 => rate('', top) 无命中 => score=0, rating='LOW'。"""
        path = self._write('')
        try:
            data = self._run_json(path)
            self.assertEqual(data[0]['rating'], 'LOW')
            self.assertEqual(data[0]['score'], 0)
        finally:
            os.unlink(path)

    def test_gbk_encoded_file_no_crash(self):
        """GBK 编码文件以 errors='ignore' 读取，不崩溃，返回有效 JSON。"""
        path = self._write_gbk('婚礼当天新娘跑了翻礼簿')  # GBK 编码
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'opening_check.py'),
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
            [sys.executable, os.path.join(SCRIPTS, 'opening_check.py'),
             '/nonexistent/NoSuchFile_opening.txt'],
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


class TestOpeningType(unittest.TestCase):
    """classify_opening_type()：开头类型解释层。"""

    def _type(self, text):
        return opening_check.classify_opening_type(text)['opening_type']

    def test_dialogue_open(self):
        text = '「新娘跑了？」我把聊天记录拍在婚礼大屏上。'
        result = opening_check.classify_opening_type(text)
        self.assertEqual(result['opening_type'], 'dialogue_open')
        self.assertIn(result['confidence'], ('HIGH', 'MEDIUM'))

    def test_evidence_open(self):
        text = '聊天记录弹出来的那一秒，婚礼现场所有人都安静了。'
        self.assertEqual(self._type(text), 'evidence_open')

    def test_conflict_action_open(self):
        text = '我冲进婚礼后台，当众甩出退婚协议，逼他们把礼金吐出来。'
        self.assertEqual(self._type(text), 'conflict_action_open')

    def test_rebirth_open(self):
        text = '上一世我跪着求她回头，这一世重生在婚礼前夜。'
        self.assertEqual(self._type(text), 'rebirth_open')

    def test_question_hook_open(self):
        text = '谁能想到，我准备了三年的婚礼，最后成了她转移财产的局？'
        self.assertEqual(self._type(text), 'question_hook_open')

    def test_slow_background_open(self):
        text = '清晨的阳光落在窗帘上，房间里很安静，我心里说不出复杂。'
        self.assertEqual(self._type(text), 'slow_background_open')

    def test_skip_markdown_heading_before_real_opening(self):
        text = '# 正文\n\n###1. 开局\n聊天记录弹出来时，婆婆的脸先白了。'
        result = opening_check.analyze(text)
        self.assertEqual(result['opening_type'], 'evidence_open')
        self.assertIn('opening_type_confidence', result)
        self.assertIn('opening_type_reasons', result)


class TestIntroFacadeAndZeroEnvironment(unittest.TestCase):
    """导语门面 + 零环境增强字段。"""

    def test_strong_intro_facade_fields_present(self):
        text = '「新娘跑了？」我当众翻开礼簿，聊天记录和转账截图一起拍在婚礼大屏下，司仪话筒当场砸出尖响！'
        result = opening_check.analyze(text)
        self.assertEqual(result['intro_facade'], 'STRONG', result)
        self.assertGreaterEqual(result['intro_facade_score'], 5)
        self.assertTrue(result['zero_environment_ok'])
        self.assertIn('intro_facade_actions', result)
        self.assertIn('environment_hits', result)
        self.assertIn('background_delay_hits', result)

    def test_zero_environment_blocks_slow_weather_opening(self):
        text = '清晨的阳光落在窗帘上，房间里很安静，我心里想起很多年前的往事。她后来才出轨。'
        result = opening_check.analyze(text)
        self.assertFalse(result['zero_environment_ok'], result)
        self.assertFalse(result['strict_opening'], result)
        self.assertTrue(result['environment_hits'])
        self.assertTrue(result['background_delay_hits'])
        self.assertTrue(any('零环境' in a for a in result['actions']))


if __name__ == '__main__':
    unittest.main(verbosity=2)
