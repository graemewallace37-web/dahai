#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cover_prompt.py 测试 —— 风格选择 / prompt 完整性 / 负面词 / 作者署名 / ERR。

契约（scripts/cover_prompt.py）：
  - ANIME_KEYWORDS 命中任一 → 二次元；其他 → 超写实
  - 负面词硬编码（对齐 audit_redline）
  - {title} 从正文首行或 --title 提取
  - {author} 从 --author 提取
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

import cover_prompt

PY = sys.executable
COVER_PROMPT = os.path.join(SCRIPTS, 'cover_prompt.py')


def _make_file(text):
    fd, path = tempfile.mkstemp(suffix='.txt')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(text)
    return path


class TestSelectStyle(unittest.TestCase):
    """风格选择：关键词命中 → 二次元；其他 → 超写实。"""

    def test_anime_keyword_chongsheng(self):
        style, reason = cover_prompt.select_style('我重生了，回到十年前。')
        self.assertEqual(style, '二次元')
        self.assertIn('重生', reason)

    def test_anime_keyword_chuanyue(self):
        style, reason = cover_prompt.select_style('穿越到异世界成为勇者。')
        self.assertEqual(style, '二次元')

    def test_anime_keyword_xitong(self):
        style, reason = cover_prompt.select_style('系统提示：你获得了新技能。')
        self.assertEqual(style, '二次元')

    def test_default_realistic(self):
        style, reason = cover_prompt.select_style('老婆出轨了，婚礼上新娘跑了。')
        self.assertEqual(style, '超写实')
        self.assertIn('默认', reason)


class TestGeneratePrompt(unittest.TestCase):
    """prompt 完整性 + 负面词 + 作者署名。"""

    def test_prompt_has_style_and_reason(self):
        r = cover_prompt.generate_prompt('普通都市故事', '测试作者')
        self.assertIn('style', r)
        self.assertIn('style_reason', r)
        self.assertIn('prompt', r)
        self.assertIn('negative_prompt', r)

    def test_realistic_prompt_content(self):
        r = cover_prompt.generate_prompt('老婆出轨了', '大海')
        self.assertEqual(r['style'], '超写实')
        self.assertIn('超写实', r['prompt'])
        self.assertIn('8k', r['prompt'])

    def test_anime_prompt_content(self):
        r = cover_prompt.generate_prompt('我重生了', '大海')
        self.assertEqual(r['style'], '二次元')
        self.assertIn('2.5D', r['prompt'])
        self.assertIn('紫色', r['prompt'])

    def test_negative_prompt_complete(self):
        r = cover_prompt.generate_prompt('测试', '作者')
        np = r['negative_prompt']
        self.assertIn('面部崩坏', np)
        self.assertIn('手指异常', np)
        self.assertIn('低俗暴露', np)
        self.assertIn('水印', np)

    def test_author_in_output(self):
        r = cover_prompt.generate_prompt('测试', '我的作者名')
        self.assertEqual(r['author'], '我的作者名')
        self.assertIn('我的作者名', r['text_layout'])

    def test_title_from_text(self):
        r = cover_prompt.generate_prompt('这是标题行\n正文内容', '作者')
        self.assertEqual(r['title'], '这是标题行')

    def test_title_from_arg(self):
        r = cover_prompt.generate_prompt('正文首行\n内容', '作者', title='自定义标题')
        self.assertEqual(r['title'], '自定义标题')

    def test_manual_style_anime(self):
        r = cover_prompt.generate_prompt('普通文本', '作者', style='anime')
        self.assertEqual(r['style'], '二次元')
        self.assertIn('手动', r['style_reason'])

    def test_manual_style_realistic(self):
        r = cover_prompt.generate_prompt('我重生了穿越了', '作者', style='realistic')
        self.assertEqual(r['style'], '超写实')
        self.assertIn('手动', r['style_reason'])


class TestTitleExtraction(unittest.TestCase):
    """标题提取边界：section marker（###N.）不应被当作标题。

    Bug 场景：正文首行是 '###1.' 节标记，extract_title 剥离 ### 后
    剩 '1.' 被当作标题返回。期望：跳过节标记，回退占位符。
    """

    def test_section_marker_not_extracted_as_title(self):
        """正文首行是 ###1. 时，标题不应是 '1.'。"""
        text = '###1.\n老婆把孕检单摔到我面前那天。\n正文内容'
        r = cover_prompt.generate_prompt(text, '作者')
        self.assertNotEqual(r['title'], '1.')
        self.assertNotEqual(r['title'], '1')

    def test_section_marker_falls_back_to_placeholder(self):
        """正文首行是 ###1. 时，标题应回退到占位符（非空、非纯数字）。"""
        text = '###1.\n正文第一段内容\n正文第二段内容'
        r = cover_prompt.generate_prompt(text, '作者')
        # 不应是节号
        self.assertNotEqual(r['title'], '1.')
        # 应该是占位符（非空）
        self.assertTrue(len(r['title']) > 0)
        # 不应是纯数字
        self.assertFalse(r['title'].strip().replace('.', '').isdigit())

    def test_title_arg_overrides_section_marker(self):
        """--title 参数优先于正文首行 section marker。"""
        text = '###1.\n正文内容'
        r = cover_prompt.generate_prompt(text, '作者', title='我的书名')
        self.assertEqual(r['title'], '我的书名')

    def test_multiple_section_numbers_all_skipped(self):
        """不同节号（###1. ~ ###10.）都不应被提取为标题。"""
        for n in ['1', '2', '3', '10', '99']:
            with self.subTest(n=n):
                text = f'###{n}.\n正文内容'
                r = cover_prompt.generate_prompt(text, '作者')
                self.assertNotEqual(r['title'], f'{n}.')
                self.assertNotEqual(r['title'], n)


class TestCLI(unittest.TestCase):
    """CLI 行为：--json / --author / --style / ERR。"""

    def test_json_output(self):
        path = _make_file('老婆出轨了\n正文内容')
        try:
            out = subprocess.run(
                [PY, COVER_PROMPT, path, '--author', '大海', '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data['style'], '超写实')
            self.assertEqual(data['author'], '大海')
            self.assertIn('prompt', data)
            self.assertIn('negative_prompt', data)
        finally:
            os.unlink(path)

    def test_nonexistent_file_err(self):
        out = subprocess.run(
            [PY, COVER_PROMPT, '/nonexistent/NoSuchFile_cover.txt', '--json'],
            capture_output=True, text=True, timeout=30)
        data = json.loads(out.stdout)
        self.assertIn('error', data)


class TestLoadTemplate(unittest.TestCase):
    """load_template 读取模板文件。"""

    def test_template_exists_and_has_content(self):
        content = cover_prompt.load_template()
        self.assertTrue(len(content) > 0)
        self.assertIn('超写实', content)
        self.assertIn('二次元', content)
        self.assertIn('面部崩坏', content)


if __name__ == '__main__':
    unittest.main(verbosity=2)
