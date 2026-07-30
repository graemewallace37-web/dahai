#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""platform_fit_check.py 回归。"""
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

import platform_fit_check  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "platform_fit_check.py"

SETTING = """# 设定
## 基本信息
- 标题：婚礼当天新娘跑了
- 类型：婚恋背叛
- 目标平台：小程序短篇
"""
OUTLINE = """# 小节大纲
## 整体结构
- 规划节数：10 节
- 付费点建议：第 2 节末卡"名单公开"。
"""
OPENING = "「新娘跑了？」我当众翻开礼簿，聊天记录和转账截图一起拍在婚礼大屏下，司仪话筒当场砸出尖响！"
FILLER = "我把礼簿、名单、聊天记录、转账截图和酒店监控一页页公开。婆婆反咬伴娘，伴娘又甩锅苏曼，第二份流水还有下一页。"


def _long_body() -> str:
    sections = []
    for i in range(1, 11):
        if i == 1:
            content = OPENING + FILLER * 20 + "手机忽然弹出下一页！"
        elif i == 10:
            content = FILLER * 20 + "我拿出报警回执和退婚协议，让她们签字赔偿，公开清算到最后一笔。"
        else:
            content = FILLER * 20 + "手机忽然弹出下一页！"
        sections.append(f"###{i}.\n{content}")
    return "\n".join(sections)

BODY_PASS = _long_body()
BODY_WEAK = """###1.
清晨的阳光落在窗帘上，我坐在房间里想起过去。
###2.
后来大家说了几句话。
"""


def _delivery(body: str = BODY_PASS, outline: str = OUTLINE, setting: str = SETTING) -> Path:
    d = Path(tempfile.mkdtemp(prefix="sfw-platform-fit-"))
    (d / "设定.md").write_text(setting, encoding="utf-8")
    (d / "小节大纲.md").write_text(outline, encoding="utf-8")
    (d / "正文.md").write_text(body, encoding="utf-8")
    return d


class TestPlatformFitCheck(unittest.TestCase):
    def test_miniapp_fit_passes(self):
        result = platform_fit_check.analyze(SETTING, OUTLINE, BODY_PASS)
        self.assertEqual(result["verdict"], "PASS", result)
        self.assertEqual(result["platform"], "miniapp")

    def test_weak_platform_fit_warns(self):
        result = platform_fit_check.analyze(SETTING, "# 小节大纲\n", BODY_WEAK)
        self.assertEqual(result["verdict"], "WARN", result)
        self.assertTrue(any("付费点" in a or "strict_opening" in a for a in result["actions"]))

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
