#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""villain_karma_check.py 回归。"""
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

import villain_karma_check  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "villain_karma_check.py"

SETTING = """# 设定
## 基本信息
- 标题：婚礼当天新娘跑了
- 类型：婚恋背叛
- 目标平台：小程序短篇
"""
OUTLINE = """# 小节大纲
###1. 开局
功能：导语。
内容：逃婚合谋。
情绪：羞辱。
钩子：截图。
"""
BODY_PASS = """###1. 开局
新娘逃婚后，婆婆还想污蔑我拿了礼金。我把聊天记录拍在桌上，她们当场反咬甩锅，手机忽然弹出第二份转账截图！
###2. 清算
我把礼簿、名单和流水公开到婚礼大屏，报警回执压在协议上，让她们签字赔偿，把拿走的钱全部吐出来。
"""
BODY_WEAK = """###1. 开局
他们说了很多话，我沉默地坐着。
###2. 收尾
后来大家都散了，我也离开了。
"""


def _delivery(body: str = BODY_PASS) -> Path:
    d = Path(tempfile.mkdtemp(prefix="sfw-villain-karma-"))
    (d / "设定.md").write_text(SETTING, encoding="utf-8")
    (d / "小节大纲.md").write_text(OUTLINE, encoding="utf-8")
    (d / "正文.md").write_text(body, encoding="utf-8")
    return d


class TestVillainKarmaCheck(unittest.TestCase):
    def test_passes_when_harm_and_karma_mirror(self):
        result = villain_karma_check.analyze(SETTING, OUTLINE, BODY_PASS)
        self.assertEqual(result["verdict"], "PASS", result)
        self.assertIn("赔偿", result["metrics"]["karma_hits"])

    def test_warns_when_karma_missing(self):
        result = villain_karma_check.analyze(SETTING, OUTLINE, BODY_WEAK)
        self.assertEqual(result["verdict"], "WARN", result)
        self.assertTrue(any("报应" in a or "作恶" in a for a in result["actions"]))

    def test_cli_json_strict_warn_exits_one(self):
        d = _delivery(BODY_WEAK)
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
