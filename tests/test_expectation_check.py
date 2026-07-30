#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""expectation_check.py 回归。"""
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

import expectation_check  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "expectation_check.py"

OUTLINE = """# 小节大纲
## 整体结构
- 付费点建议：第 2 节末卡"名单公开"。
"""
BODY_PASS = """###1. 开局
「新娘跑了？」我把聊天记录拍在桌上，手机却忽然弹出第二份转账截图！
###2. 升级
名单公开后，婆婆反咬伴娘，新的流水还有下一页！
###3. 揭示
原来她们合谋转移礼金，我当众揭穿真相，律师电话突然打进来！
###4. 清算
我拿出报警回执和退婚协议，让她们签字赔偿，清算到最后一笔。
"""
BODY_WEAK = """###1. 开局
我坐在屋里想了很久。
###2. 经过
后来我去了酒店，大家说了几句话。
###3. 继续
事情慢慢结束，我回到家里。
"""


def _delivery(body: str = BODY_PASS) -> Path:
    d = Path(tempfile.mkdtemp(prefix="sfw-expectation-"))
    (d / "正文.md").write_text(body, encoding="utf-8")
    (d / "小节大纲.md").write_text(OUTLINE, encoding="utf-8")
    return d


class TestExpectationCheck(unittest.TestCase):
    def test_passes_with_setup_progress_payoff(self):
        result = expectation_check.analyze(BODY_PASS, OUTLINE)
        self.assertEqual(result["verdict"], "PASS", result)
        self.assertEqual(result["metrics"]["max_weak_run"], 0)

    def test_warns_on_consecutive_weak_sections(self):
        result = expectation_check.analyze(BODY_WEAK, OUTLINE)
        self.assertEqual(result["verdict"], "WARN", result)
        self.assertGreaterEqual(result["metrics"]["max_weak_run"], 2)

    def test_cli_json(self):
        d = _delivery()
        try:
            out = subprocess.run(
                [PY, str(SCRIPT), "--delivery", str(d), "--json", "--strict"],
                cwd=str(ROOT), capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "PASS")
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
