#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""intro_blurb_check.py 回归。"""
from __future__ import annotations

import json
import shutil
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

import intro_blurb_check  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "intro_blurb_check.py"

SETTING_PASS = """# 设定
## 基本信息
- 标题：婚礼当天新娘跑了
- 类型：婚恋背叛
- 目标平台：小程序短篇
- 一句话梗概：我在婚礼上发现逃婚合谋，用礼簿、聊天记录和转账截图当众清算礼金。
"""
BODY_PASS = """###1. 开局
「新娘跑了？」我当众翻开礼簿，聊天记录和转账截图一起拍在婚礼大屏下，司仪话筒当场砸出尖响！
"""
SETTING_WEAK = """# 设定
## 基本信息
- 类型：婚恋
"""
BODY_WEAK = """###1. 开局
清晨的阳光落在窗帘上，我坐在房间里想起过去。
"""


def _delivery(setting: str = SETTING_PASS, body: str = BODY_PASS) -> Path:
    d = Path(tempfile.mkdtemp(prefix="sfw-intro-blurb-"))
    (d / "设定.md").write_text(setting, encoding="utf-8")
    (d / "正文.md").write_text(body, encoding="utf-8")
    return d


class TestIntroBlurbCheck(unittest.TestCase):
    def test_strong_facade_passes(self):
        result = intro_blurb_check.analyze(SETTING_PASS, BODY_PASS)
        self.assertEqual(result["verdict"], "PASS", result)
        self.assertEqual(result["facade"], "STRONG")

    def test_weak_facade_warns(self):
        result = intro_blurb_check.analyze(SETTING_WEAK, BODY_WEAK)
        self.assertEqual(result["verdict"], "WARN", result)
        self.assertTrue(any("标题" in a or "冲突" in a for a in result["actions"]))

    def test_cli_json_strict_warn_exits_one(self):
        d = _delivery(SETTING_WEAK, BODY_WEAK)
        try:
            out = subprocess.run(
                [PY, str(SCRIPT), "--delivery", str(d), "--json", "--strict"],
                cwd=str(ROOT), capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "WARN")
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
