#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""prose_rhythm_check.py 正文章法节奏测试。"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import prose_rhythm_check  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "prose_rhythm_check.py"

GOOD_TEXT = """###1. 开局
我把礼簿拍在桌上，聊天记录和转账截图压住红布边。
「新娘跑了？」司仪的话筒砸出尖响，满厅亲戚同时回头。
婆婆伸手来抢，我按住文件袋，先把第一张转账截图推到她面前。
她脸色变了，可手机又震了一下，第二份名单弹了出来！
###2. 升级
我没有急着解释，只让大屏切到微信备份，名字、时间、金额一行行亮出来。
顾琛想关投影，伴郎拦了一下，反而把录音笔碰到地上。
那段录音响起时，厅里没人再笑。
门外忽然传来脚步声，律师推门进来！
"""

TELEGRAPH_TEXT = """###1. 开局
我进门。
她看我。
我拿纸。
她后退。
我拍桌。
她沉默。
手机响。
名单出。
众人看。
她哭了。
我离开。
门关上。
###2. 升级
他来了。
我抬头。
他解释。
我摇头。
我翻页。
他抢走。
我夺回。
屏幕亮。
证据出。
全场静。
电话响。
警察到。
"""

OUTLINE_LIKE = """###1. 开局
本节推进矛盾升级，揭示女主发现丈夫背叛，随后展开证据铺垫。
剧情继续推进，情绪递进，读者看到更多信息。
反转开始出现，矛盾升级，高潮逐渐形成。
本节收束前文伏笔，继续铺垫下一节冲突。
剧情展开，人物关系发生变化，读者获得新的线索。
矛盾继续升级，反击即将开始。
剧情推进到新的阶段，情绪继续递进。
本节完成开局功能，进入下一节。
"""


class TestProseRhythmCheck(unittest.TestCase):
    def test_good_text_passes(self):
        result = prose_rhythm_check.analyze(GOOD_TEXT)
        self.assertEqual(result["verdict"], "PASS", result)
        self.assertEqual(result["blocking_count"], 0, result)

    def test_telegraph_text_fails(self):
        result = prose_rhythm_check.analyze(TELEGRAPH_TEXT)
        self.assertEqual(result["verdict"], "FAIL", result)
        types = {f["type"] for f in result["findings"]}
        self.assertIn("telegraph-short-run", types)

    def test_outline_like_text_fails(self):
        result = prose_rhythm_check.analyze(OUTLINE_LIKE)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertTrue(any(f["type"] in {"outline-like-section", "summary-word-leak"} for f in result["findings"]))

    def test_cli_json_strict(self):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write(GOOD_TEXT)
            path = Path(f.name)
        try:
            out = subprocess.run(
                [PY, str(SCRIPT), str(path), "--json", "--strict"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]["verdict"], "PASS")
        finally:
            path.unlink(missing_ok=True)

    def test_cli_strict_fail(self):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write(TELEGRAPH_TEXT)
            path = Path(f.name)
        try:
            out = subprocess.run(
                [PY, str(SCRIPT), str(path), "--json", "--strict"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data[0]["verdict"], "FAIL")
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
