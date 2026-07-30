#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import flavor_check

PY = sys.executable
SCRIPT = os.path.join(SCRIPTS, "flavor_check.py")


class TestFlavorCheck(unittest.TestCase):
    def test_strong_text_high_score(self):
        text = (
            "婚礼当天我翻开礼簿，发现他和青梅出轨的微信转账流水。"
            "「证据都在手机里。」我当场退婚。"
            "录音一放，全场哗然！\n"
            "他跪下来求我冷静抽身？我撕了婚约，掉头离开。\n"
            "我点开聊天记录，截图，转发，签字，关门。\n"
        ) * 30
        r = flavor_check.analyze(text)
        self.assertIn(r["verdict"], ("PASS", "WARN"))
        self.assertGreaterEqual(r["score"], 55)

    def test_weak_text_low(self):
        text = "今天天气很好。我吃了饭。然后睡觉。日子平淡。" * 50
        r = flavor_check.analyze(text)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertLess(r["score"], 55)

    def test_ai_phrase_penalty(self):
        text = (
            "他心中一惊，眼中闪过一丝悲伤，嘴角勾起一抹冷笑。"
            "深吸一口气，仿佛时间静止。空气仿佛凝固。"
        ) * 20
        r = flavor_check.analyze(text)
        self.assertGreaterEqual(r["metrics"]["ai_phrase_hits"], 3)
        self.assertIn(r["verdict"], ("WARN", "FAIL"))

    def test_cli_json(self):
        d = tempfile.mkdtemp()
        p = Path(d) / "t.md"
        p.write_text("「离婚。」我甩出手机证据！\n" * 40, encoding="utf-8")
        out = subprocess.run(
            [PY, SCRIPT, str(p), "--json"],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        data = json.loads(out.stdout)
        self.assertIn("verdict", data)
        self.assertIn("score", data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
