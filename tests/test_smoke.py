#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""冒烟测试 —— 6 个脚本可 import、--help 可跑、discover 骨架可用。

保证 `python3 -m unittest discover -s tests` 能跑起来的最小契约。
"""
import os
import sys
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, 'scripts')
ASSETS = os.path.join(ROOT, 'assets')

if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)


class TestScriptsImportable(unittest.TestCase):
    """脚本必须能作为模块 import（核心函数直测的前提）。"""

    def test_import_wordcount(self):
        import wordcount
        self.assertTrue(callable(wordcount.count_chars))

    def test_import_utils_cjk(self):
        import utils_cjk
        self.assertTrue(callable(utils_cjk.count_chars))
        self.assertTrue(callable(utils_cjk.count_chars_with_punct))
        self.assertTrue(callable(utils_cjk.split_sections))
        self.assertTrue(callable(utils_cjk.load_text))

    def test_import_audit_check(self):
        import audit_check
        self.assertTrue(callable(audit_check.scan))

    def test_import_opening_check(self):
        import opening_check
        self.assertTrue(callable(opening_check.rate))

    def test_import_title_check(self):
        import title_check
        self.assertTrue(callable(title_check.rate))
        self.assertTrue(callable(title_check.suggest_titles))

    def test_import_ending_check(self):
        import ending_check
        self.assertTrue(callable(ending_check.rate))

    def test_import_check_all(self):
        import check_all
        self.assertTrue(callable(check_all.detect_tone))
        self.assertTrue(callable(check_all.recommend_samples))

    def test_import_section_check(self):
        import section_check
        self.assertTrue(callable(section_check.check_sections))

    def test_import_label_check(self):
        import label_check
        self.assertTrue(callable(label_check.load_vocab))
        self.assertTrue(callable(label_check.check_labels))

    def test_import_label_recommend(self):
        import label_recommend
        self.assertTrue(callable(label_recommend.recommend_labels))

    def test_import_cover_prompt(self):
        import cover_prompt
        self.assertTrue(callable(cover_prompt.generate_prompt))

    def test_import_delivery_check(self):
        import delivery_check
        self.assertTrue(callable(delivery_check.check_delivery))

    def test_import_review_check(self):
        import review_check
        self.assertTrue(callable(review_check.scan))
        self.assertTrue(callable(review_check.compute_verdict))

    def test_import_deai_check(self):
        import deai_check
        self.assertTrue(callable(deai_check.scan))
        self.assertTrue(callable(deai_check.compute_verdict))

    def test_import_degeneration_check(self):
        import degeneration_check
        self.assertTrue(callable(degeneration_check.scan))

    def test_import_chaiku_analyze(self):
        import chaiku_analyze as ca
        self.assertTrue(callable(ca.init_meta))
        self.assertTrue(callable(ca.start_stage))
        self.assertTrue(callable(ca.complete_stage))
        self.assertTrue(callable(ca.validate))


class TestScriptHelp(unittest.TestCase):
    """每个脚本 --help 必须退出码 0 且输出 usage。"""

    SCRIPTS = ['wordcount.py', 'audit_check.py', 'opening_check.py',
               'title_check.py', 'ending_check.py', 'check_all.py',
               'section_check.py', 'label_check.py', 'label_recommend.py',
               'cover_prompt.py', 'delivery_check.py',
               'review_check.py', 'deai_check.py', 'degeneration_check.py',
               'chaiku_analyze.py']

    def test_help_all(self):
        for name in self.SCRIPTS:
            with self.subTest(script=name):
                out = subprocess.run(
                    [sys.executable, os.path.join(SCRIPTS, name), '--help'],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(out.returncode, 0, f'{name} --help 非零退出: {out.stderr}')
                self.assertIn('usage', out.stdout.lower(), f'{name} --help 无 usage')


class TestProjectLayout(unittest.TestCase):
    """关键目录与样稿锚点存在（测试环境自检）。"""

    def test_scripts_dir_exists(self):
        self.assertTrue(os.path.isdir(SCRIPTS))

    def test_assets_dir_exists(self):
        self.assertTrue(os.path.isdir(ASSETS))

    def test_samples_present(self):
        """11 篇样稿锚点齐全（INDEX §二 路由表依赖）。"""
        expected = [
            'sample_婚礼翻礼簿.md', 'sample_退婚翻账册.md',
            'sample_高铁重生撕绿茶.md', 'sample_一车烂菜做局反杀.md',
            'sample_大婚当街退婚.md', 'sample_亲密圈合谋流量背叛.md',
            'sample_身份错位婚礼整蛊.md',
            'sample_弹幕反杀绿茶.md', 'sample_假千金团宠反杀.md',
            'sample_婚礼退婚冷静抽身.md', 'sample_双男主白眼狼反水.md',
        ]
        for s in expected:
            with self.subTest(sample=s):
                self.assertTrue(os.path.isfile(os.path.join(ASSETS, s)),
                                f'缺失样稿锚点: {s}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
