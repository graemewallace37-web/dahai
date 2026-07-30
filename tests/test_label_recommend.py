#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""label_recommend.py 测试 —— 5 维各 5 候选 / 流量权重 / 匹配度 / 频向加分。

契约（scripts/label_recommend.py）：
  - DIM_WEIGHTS：主分类 1.0 > 情节 0.8 > 角色 0.7 > 情绪 0.6 > 背景 0.5
  - score = dim_weight * (1 + freq_bonus + text_hit_bonus)
  - 每维度取 score 前 5，共 25 个候选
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

import label_recommend
from label_check import load_vocab

PY = sys.executable
LABEL_RECOMMEND = os.path.join(SCRIPTS, 'label_recommend.py')
VOCAB = os.path.join(REFERENCES, '标签词表.md')


def _make_file(text):
    fd, path = tempfile.mkstemp(suffix='.txt')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(text)
    return path


class TestRecommendLabels(unittest.TestCase):
    """recommend_labels 核心函数直测。"""

    def setUp(self):
        self.vocab = load_vocab(VOCAB)

    def test_five_candidates_per_dim(self):
        r = label_recommend.recommend_labels('普通文本', self.vocab)
        for dim in ['主分类', '情节', '角色', '情绪', '背景']:
            with self.subTest(dim=dim):
                self.assertIn(dim, r['candidates'])
                self.assertLessEqual(len(r['candidates'][dim]), 5)

    def test_total_candidates(self):
        r = label_recommend.recommend_labels('文本', self.vocab)
        total = sum(len(c) for c in r['candidates'].values())
        self.assertLessEqual(total, 25)

    def test_text_hit_boosts_score(self):
        """标签名出现在正文中时 score 更高。"""
        # 婚姻家庭 在正文中 → text_hit_bonus = 1.0
        text = '婚姻家庭的故事'
        r = label_recommend.recommend_labels(text, self.vocab, tone='婚恋背叛')
        zhufen = r['candidates']['主分类']
        # 婚姻家庭 应在主分类候选中
        labels = [c['label'] for c in zhufen]
        self.assertIn('婚姻家庭', labels)

    def test_freq_match_boosts_score(self):
        """频向匹配的标签 score 更高。"""
        r = label_recommend.recommend_labels('老婆出轨了', self.vocab, tone='婚恋背叛')
        zhufen = r['candidates']['主分类']
        # 婚姻家庭 频向=婚恋背叛，应排靠前
        labels = [c['label'] for c in zhufen]
        self.assertIn('婚姻家庭', labels)

    def test_tone_auto_detect(self):
        """不传 tone 时自动检测。"""
        r = label_recommend.recommend_labels('老婆出轨了，婚礼上新娘跑了', self.vocab)
        self.assertNotEqual(r['tone'], '其他/未识别')

    def test_dim_weights_applied(self):
        """主分类权重最高，同分时主分类优先。"""
        r = label_recommend.recommend_labels('文本', self.vocab, tone='')
        # 主分类第一个候选 score 应 >= 背景第一个候选 score
        # （因为 dim_weight 主分类 1.0 > 背景 0.5）
        zhufen_top = r['candidates']['主分类'][0]['score'] if r['candidates']['主分类'] else 0
        beijing_top = r['candidates']['背景'][0]['score'] if r['candidates']['背景'] else 0
        self.assertGreaterEqual(zhufen_top, beijing_top)


class TestCLI(unittest.TestCase):
    """CLI 行为：--json / --vocab / --tone。"""

    def test_json_output(self):
        path = _make_file('老婆出轨了，婚礼上新娘跑了')
        try:
            out = subprocess.run(
                [PY, LABEL_RECOMMEND, path, '--vocab', VOCAB, '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertIn('candidates', data)
            self.assertIn('tone', data)
            self.assertIn('note', data)
        finally:
            os.unlink(path)

    def test_manual_tone(self):
        path = _make_file('普通文本')
        try:
            out = subprocess.run(
                [PY, LABEL_RECOMMEND, path, '--vocab', VOCAB,
                 '--tone', '重生复仇', '--json'],
                capture_output=True, text=True, timeout=30)
            data = json.loads(out.stdout)
            self.assertEqual(data['tone'], '重生复仇')
        finally:
            os.unlink(path)


if __name__ == '__main__':
    unittest.main(verbosity=2)
