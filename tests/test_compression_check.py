#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""compression_check.py 电报体 / 过度压缩 advisory 测试。"""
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

import compression_check  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "compression_check.py"

GOOD_TEXT = """###1. 开局
我把礼簿拍在桌上，聊天记录和转账截图压住红布边。
「新娘跑了？」司仪的话筒砸出尖响，满厅亲戚同时回头。
婆婆伸手来抢，我按住文件袋，先把第一张转账截图推到她面前。
她脸色变了，可手机又震了一下，第二份名单弹了出来！
"""

THIN_TEXT = """###1. 开局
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
然后发现问题。
接着继续推进。
随后开始反击。
发现新的情况。
决定继续清算。
开始揭露真相。
继续推进剧情。
最后完成反转。
"""


class TestCompressionCheck(unittest.TestCase):
    def test_good_text_passes(self):
        result = compression_check.analyze(GOOD_TEXT)
        self.assertEqual(result["verdict"], "PASS", result)
        self.assertEqual(result["blocking_count"], 0)

    def test_thin_text_warns_but_not_blocking(self):
        result = compression_check.analyze(THIN_TEXT)
        self.assertEqual(result["verdict"], "WARN", result)
        self.assertEqual(result["blocking_count"], 0)
        self.assertGreaterEqual(result["advisory_count"], 1)
        self.assertIn("advisory-only", result["note"])

    def test_cli_json(self):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write(THIN_TEXT)
            path = Path(f.name)
        try:
            out = subprocess.run(
                [PY, str(SCRIPT), str(path), "--json"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertIn(data[0]["verdict"], {"PASS", "WARN"})
            self.assertEqual(data[0]["blocking_count"], 0)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
