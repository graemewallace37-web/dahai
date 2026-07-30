#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""emotion_curve_check.py 情绪曲线测试。"""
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

import emotion_curve_check  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "emotion_curve_check.py"

SETTING_MINIAPP = """# 设定
## 基本信息
- 标题：测试
- 类型：婚恋
- 目标平台：小程序短篇
"""
SETTING_ZHIHU = SETTING_MINIAPP.replace("小程序短篇", "知乎")
OUTLINE_PASS = """# 小节大纲
## 整体结构
- 规划节数：5 节
###1. 开局
功能：导语 + 爆点。
内容：婚礼逃跑。
情绪：震惊与羞辱。
钩子：证据。
###2. 压迫
功能：递进。
内容：婆婆逼迫。
情绪：冷怒和愤怒。
钩子：名单。
###3. 反击
功能：升级。
内容：公开证据。
情绪：反击。
钩子：监控。
###4. 爽点
功能：高潮。
内容：反派互咬。
情绪：爽感和解气。
钩子：协议。
###5. 余韵
功能：收尾。
内容：签字离开。
情绪：释放和余韵。
钩子：不回头。
"""
OUTLINE_FLAT = OUTLINE_PASS.replace("震惊与羞辱", "平静").replace("冷怒和愤怒", "平静").replace("反击", "平静").replace("爽感和解气", "平静").replace("释放和余韵", "平静")
BODY_PASS = """###1. 开局
新娘跑了，全场哗然，婆婆的嘲笑像刀一样扎过来，我当场愣住！
###2. 压迫
他们逼我认下这场难堪，我咬牙压住愤怒，把礼簿攥紧。
###3. 反击
我亮出聊天记录，公开揭穿她们转移礼金的局。
###4. 爽点
她们开始互咬，伴娘跪下求我别报警，亲戚都说解气！
###5. 余韵
我让她签字赔偿，换锁离开，不回头，心里终于释放下来。
"""
BODY_FLAT = """###1. 开局
大家坐在屋里说话。
###2. 压迫
大家继续坐着说话。
###3. 反击
大家又说了一会儿话。
###4. 爽点
事情慢慢过去了。
###5. 余韵
我回家休息。
"""
BODY_NO_LATE = BODY_PASS.replace("她们开始互咬，伴娘跪下求我别报警，亲戚都说解气！", "她们都没有说话，现场慢慢安静下来。").replace("我让她签字赔偿，换锁离开，不回头，心里终于释放下来。", "我回到房间里，事情暂时停在那里。")


def _delivery(setting=SETTING_MINIAPP, outline=OUTLINE_PASS, body=BODY_PASS) -> Path:
    d = Path(tempfile.mkdtemp(prefix="sfw-emotion-"))
    (d / "设定.md").write_text(setting, encoding="utf-8")
    (d / "小节大纲.md").write_text(outline, encoding="utf-8")
    (d / "正文.md").write_text(body, encoding="utf-8")
    return d


class TestEmotionCurveCheck(unittest.TestCase):
    def test_emotion_curve_pass(self):
        result = emotion_curve_check.check_emotion_curve(SETTING_MINIAPP, OUTLINE_PASS, BODY_PASS)
        self.assertEqual(result["verdict"], "PASS", result)
        self.assertTrue(result["details"]["early_ok"])
        self.assertTrue(result["details"]["middle_ok"])
        self.assertTrue(result["details"]["late_ok"])
        self.assertGreaterEqual(result["details"]["phase_count"], 3)

    def test_flat_outline_fails_for_miniapp(self):
        result = emotion_curve_check.check_emotion_curve(SETTING_MINIAPP, OUTLINE_FLAT, BODY_FLAT)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertIn("outline_flat", result["missing_phases"])

    def test_no_late_release_fails_for_miniapp(self):
        result = emotion_curve_check.check_emotion_curve(SETTING_MINIAPP, OUTLINE_PASS.replace("释放和余韵", "平静"), BODY_NO_LATE)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertIn("late_release", result["missing_phases"])

    def test_zhihu_soft_missing_warns(self):
        result = emotion_curve_check.check_emotion_curve(SETTING_ZHIHU, OUTLINE_FLAT, BODY_FLAT)
        self.assertEqual(result["verdict"], "WARN", result)

    def test_cli_json_strict(self):
        d = _delivery()
        try:
            out = subprocess.run(
                [PY, str(SCRIPT), "--delivery", str(d), "--json", "--strict"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "PASS")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_cli_strict_fails(self):
        d = _delivery(outline=OUTLINE_FLAT, body=BODY_FLAT)
        try:
            out = subprocess.run(
                [PY, str(SCRIPT), "--delivery", str(d), "--json", "--strict"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "FAIL")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_cli_strict_generic_advisory_warn_exits_zero(self):
        d = _delivery(setting=SETTING_ZHIHU, outline=OUTLINE_FLAT, body=BODY_FLAT)
        try:
            out = subprocess.run(
                [PY, str(SCRIPT), "--delivery", str(d), "--json", "--strict"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "WARN")
            self.assertEqual(data["hardness"], "advisory")
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
