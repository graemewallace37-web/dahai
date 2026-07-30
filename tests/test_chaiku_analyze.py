#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""chaiku_analyze.py 回归测试 —— Stage 编排 / meta schema / resume / 验收。

判定契约（scripts/chaiku_analyze.py docstring）：
  - init：创建 _meta.json，stages_completed=[], last_stage_in_progress=null
  - start N：设置 last_stage_in_progress=N
  - complete N：校验文件 → 清空 last_stage_in_progress → append N
  - status：返回管道状态 + next_stage
  - validate：三道检查（AI腔/数值/BLOCK项）
"""
import os
import sys
import json
import tempfile
import shutil
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), 'scripts')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import chaiku_analyze as ca


class TestInitAndMeta(unittest.TestCase):
    """init / _meta.json 读写。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_init_creates_meta(self):
        """init 创建 _meta.json，字段齐全。"""
        meta = ca.init_meta(self.tmpdir, word_count=8500, genre='追妻')
        self.assertEqual(meta['version'], '2.0')
        self.assertEqual(meta['word_count'], 8500)
        self.assertEqual(meta['genre_detected'], '追妻')
        self.assertEqual(meta['stages_completed'], [])
        self.assertIsNone(meta['last_stage_in_progress'])
        self.assertEqual(meta['structure_counts'], {})
        # 文件实际存在
        self.assertTrue(os.path.isfile(ca.meta_path(self.tmpdir)))

    def test_load_save_meta_roundtrip(self):
        """save → load 往返一致。"""
        meta = ca.init_meta(self.tmpdir, 5000, '悬疑')
        loaded = ca.load_meta(self.tmpdir)
        self.assertEqual(loaded['genre_detected'], '悬疑')
        self.assertEqual(loaded['word_count'], 5000)

    def test_load_meta_missing_returns_none(self):
        """不存在时返回 None。"""
        self.assertIsNone(ca.load_meta('/nonexistent/path'))

    def test_save_meta_atomic(self):
        """原子写：写入后 .tmp 不残留。"""
        ca.init_meta(self.tmpdir, 1000, '通用')
        self.assertFalse(os.path.isfile(ca.meta_path(self.tmpdir) + '.tmp'))


class TestStageManagement(unittest.TestCase):
    """Stage start/complete 编排。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        ca.init_meta(self.tmpdir, 8500, '追妻')

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _write_file(self, name, content):
        """写入项目目录文件。"""
        with open(os.path.join(self.tmpdir, name), 'w', encoding='utf-8') as f:
            f.write(content)

    def test_start_sets_in_progress(self):
        """start 2 → last_stage_in_progress=2。"""
        meta = ca.start_stage(self.tmpdir, 2)
        self.assertEqual(meta['last_stage_in_progress'], 2)
        self.assertEqual(meta['stages_completed'], [])

    def test_complete_appends_stage(self):
        """complete 2 → stages_completed=[2]，last_stage_in_progress=null。"""
        # 先写目标文件
        self._write_file('拆文报告.md', '故事核\n结构划分\n' + 'x' * 300)
        self._write_file('情节节点.md', '节点1\n节点2\n' + 'y' * 200)
        ca.start_stage(self.tmpdir, 2)
        success, msg, meta = ca.complete_stage(self.tmpdir, 2)
        self.assertTrue(success, f'complete 应成功: {msg}')
        self.assertEqual(meta['stages_completed'], [2])
        self.assertIsNone(meta['last_stage_in_progress'])

    def test_complete_missing_file_fails(self):
        """目标文件不存在 → complete 失败。"""
        ca.start_stage(self.tmpdir, 2)
        success, msg, meta = ca.complete_stage(self.tmpdir, 2)
        self.assertFalse(success)
        self.assertEqual(meta['stages_completed'], [])
        self.assertEqual(meta['last_stage_in_progress'], 2)

    def test_complete_empty_file_fails(self):
        """目标文件为空 → complete 失败。"""
        self._write_file('拆文报告.md', '')
        self._write_file('情节节点.md', '')
        ca.start_stage(self.tmpdir, 2)
        success, msg, meta = ca.complete_stage(self.tmpdir, 2)
        self.assertFalse(success)


class TestStatusAndResume(unittest.TestCase):
    """status / resume 逻辑。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        ca.init_meta(self.tmpdir, 8500, '追妻')

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_initial_status_next_stage_2(self):
        """初始化后 next_stage=2。"""
        status = ca.get_status(self.tmpdir)
        self.assertFalse(status['is_complete'])
        self.assertEqual(status['next_stage'], 2)

    def test_resume_from_interrupted_stage(self):
        """中断后 next_stage=中断的 stage。"""
        meta = ca.load_meta(self.tmpdir)
        meta['last_stage_in_progress'] = 4
        ca.save_meta(self.tmpdir, meta)
        status = ca.get_status(self.tmpdir)
        self.assertEqual(status['next_stage'], 4)

    def test_resume_from_completed(self):
        """stages_completed=[2,3,4,5] → next_stage=6。"""
        meta = ca.load_meta(self.tmpdir)
        meta['stages_completed'] = [2, 3, 4, 5]
        ca.save_meta(self.tmpdir, meta)
        status = ca.get_status(self.tmpdir)
        self.assertEqual(status['next_stage'], 6)

    def test_complete_pipeline(self):
        """stages_completed 含 6 → is_complete=True。"""
        meta = ca.load_meta(self.tmpdir)
        meta['stages_completed'] = [2, 3, 4, 5, 6]
        ca.save_meta(self.tmpdir, meta)
        status = ca.get_status(self.tmpdir)
        self.assertTrue(status['is_complete'])


class TestValidate(unittest.TestCase):
    """验收三道检查。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        ca.init_meta(self.tmpdir, 8500, '追妻')

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_validate_empty_structure_counts_fails(self):
        """structure_counts 为空 → 数值校验失败。"""
        result = ca.validate(self.tmpdir)
        self.assertFalse(result['passed'])
        step2 = [s for s in result['steps'] if s['name'] == '数值校验'][0]
        self.assertFalse(step2['passed'])

    def test_validate_valid_structure_counts_passes(self):
        """structure_counts 各项达标 → 数值校验通过。"""
        meta = ca.load_meta(self.tmpdir)
        meta['structure_counts'] = {
            'beats': 5, 'hooks': 4, 'setup_clues': 3,
            'character_archetypes': 3, 'reusable_structures': 4,
            'reversal_type': '认知反转',
        }
        ca.save_meta(self.tmpdir, meta)
        # 写一个合格的拆文报告
        with open(os.path.join(self.tmpdir, '拆文报告.md'), 'w', encoding='utf-8') as f:
            f.write('故事核\n结构划分\n情感曲线\n爆点\n反转\n写作手法\n人物\n开头分析\n综合评估\n' + 'x' * 300)
        step2 = ca.validate_structure_counts(self.tmpdir)
        self.assertTrue(step2['passed'], f'数值校验应通过: {step2["message"]}')

    def test_validate_no_reversal_skips_setup_clues(self):
        """reversal_type=无反转 时跳过 setup_clues 校验。"""
        meta = ca.load_meta(self.tmpdir)
        meta['structure_counts'] = {
            'beats': 5, 'hooks': 4, 'setup_clues': 0,  # 0 但应跳过
            'character_archetypes': 3, 'reusable_structures': 4,
            'reversal_type': '无反转',
        }
        ca.save_meta(self.tmpdir, meta)
        step2 = ca.validate_structure_counts(self.tmpdir)
        self.assertTrue(step2['passed'], f'无反转时 setup_clues 应跳过: {step2["message"]}')

    def test_validate_block_items_missing(self):
        """拆文报告缺关键段 → BLOCK 项扫描失败。"""
        with open(os.path.join(self.tmpdir, '拆文报告.md'), 'w', encoding='utf-8') as f:
            f.write('只有故事核，其他都没有。' + 'x' * 300)
        step3 = ca.validate_block_items(self.tmpdir)
        self.assertFalse(step3['passed'])

    def test_validate_block_items_present(self):
        """拆文报告含所有关键段 → BLOCK 项扫描通过。"""
        with open(os.path.join(self.tmpdir, '拆文报告.md'), 'w', encoding='utf-8') as f:
            f.write('故事核\n结构划分\n情感曲线\n爆点\n反转\n写作手法\n人物\n开头分析\n综合评估\n' + 'x' * 300)
        step3 = ca.validate_block_items(self.tmpdir)
        self.assertTrue(step3['passed'])


class TestCli(unittest.TestCase):
    """CLI 命令。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_cli_init_json(self):
        import subprocess
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'chaiku_analyze.py'),
             self.tmpdir, 'init', '--word-count', '5000', '--genre', '悬疑', '--json'],
            capture_output=True, text=True, timeout=10)
        self.assertEqual(out.returncode, 0)
        data = json.loads(out.stdout)
        self.assertEqual(data['command'], 'init')
        self.assertEqual(data['meta']['genre_detected'], '悬疑')

    def test_cli_status_json(self):
        import subprocess
        ca.init_meta(self.tmpdir, 5000, '通用')
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'chaiku_analyze.py'),
             self.tmpdir, 'status', '--json'],
            capture_output=True, text=True, timeout=10)
        self.assertEqual(out.returncode, 0)
        data = json.loads(out.stdout)
        self.assertTrue(data['initialized'])
        self.assertEqual(data['next_stage'], 2)

    def test_cli_help(self):
        import subprocess
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'chaiku_analyze.py'), '--help'],
            capture_output=True, text=True, timeout=10)
        self.assertEqual(out.returncode, 0)
        self.assertIn('chaiku', out.stdout.lower() + out.stderr.lower())


if __name__ == '__main__':
    unittest.main()
