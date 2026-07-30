#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""evidence_ladder_check.py 证据/反转阶梯测试。"""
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

import evidence_ladder_check  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "evidence_ladder_check.py"

SETTING = """# 设定
## 基本信息
- 标题：测试
- 类型：婚恋
- 目标平台：小程序短篇
## 关键物件
- 礼簿：公开礼金清算。
- 聊天记录：证明逃婚合谋。
"""
OUTLINE = """# 小节大纲
## 整体结构
- 规划节数：5 节
###1. 开局
功能：导语 + 爆点。
内容：礼簿和聊天记录亮相。
情绪：震惊。
钩子：证据。
###2. 升级
功能：递进。
内容：转账。
情绪：冷怒。
钩子：名单。
###3. 中段
功能：升级。
内容：监控。
情绪：反击。
钩子：公开。
###4. 高潮
功能：反杀。
内容：当众公开。
情绪：爽。
钩子：签字。
###5. 收尾
功能：清算。
内容：协议。
情绪：余韵。
钩子：离开。
"""
BODY_PASS = """###1. 开局
新娘跑了，我当众翻开礼簿。聊天记录显示，她和伴娘早就商量好转移礼金！
###2. 升级
我把转账截图递给司仪，名单上的每一笔钱都有去向！
###3. 中段
酒店监控调出来后，苏曼把现金塞进包里的画面清清楚楚。
###4. 高潮
婚礼大屏公开滚动播放证据，全场亲戚都看见她们互相甩锅！
###5. 收尾
我把退婚协议和报警回执放在桌上，让他们签字赔偿，清算到最后一笔。
"""
BODY_NO_EARLY = BODY_PASS.replace("礼簿。聊天记录显示，她和伴娘早就商量好转移礼金", "台词很难听，众人都在看我笑话")
BODY_ONE_TYPE = """###1. 开局
新娘跑了，我当众拿出聊天记录，所有人都愣住！
###2. 升级
新的聊天记录继续弹出，她们还想狡辩！
###3. 中段
聊天记录一页页翻过去，现场越来越安静。
###4. 高潮
我在婚礼大屏公开聊天记录，全场亲戚都看见了！
###5. 收尾
我让她在协议上签字，完成清算。
"""
BODY_NO_PUBLIC = BODY_PASS.replace("婚礼大屏公开滚动播放证据，全场亲戚都看见她们互相甩锅", "我回到房间里慢慢整理证据，她们沉默着不敢再说话")
BODY_NO_SETTLEMENT = BODY_PASS.replace("我把退婚协议和报警回执放在桌上，让他们签字赔偿，清算到最后一笔。", "我转身离开，没有再听她们解释。")


def _delivery(body=BODY_PASS) -> Path:
    d = Path(tempfile.mkdtemp(prefix="sfw-evidence-"))
    (d / "设定.md").write_text(SETTING, encoding="utf-8")
    (d / "小节大纲.md").write_text(OUTLINE, encoding="utf-8")
    (d / "正文.md").write_text(body, encoding="utf-8")
    return d


class TestEvidenceLadderCheck(unittest.TestCase):
    def test_evidence_ladder_pass(self):
        result = evidence_ladder_check.check_evidence_ladder(SETTING, OUTLINE, BODY_PASS)
        self.assertEqual(result["verdict"], "PASS", result)
        self.assertIn("chat_record", result["evidence_types"])
        self.assertIn("image_video", result["evidence_types"])
        self.assertTrue(result["ladder"]["public_reversal"])
        self.assertTrue(result["ladder"]["written_settlement"])
        self.assertIn("礼簿", result["ladder"]["key_prop_hits"])

    def test_no_early_evidence_fails(self):
        result = evidence_ladder_check.check_evidence_ladder(SETTING, OUTLINE, BODY_NO_EARLY)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertIn("early_evidence", result["missing_steps"])

    def test_one_evidence_type_fails(self):
        result = evidence_ladder_check.check_evidence_ladder(SETTING, OUTLINE, BODY_ONE_TYPE)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertIn("evidence_types", result["missing_steps"])

    def test_no_public_reversal_fails(self):
        result = evidence_ladder_check.check_evidence_ladder(SETTING, OUTLINE, BODY_NO_PUBLIC)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertIn("public_reversal", result["missing_steps"])

    def test_no_written_settlement_warns(self):
        result = evidence_ladder_check.check_evidence_ladder(SETTING, OUTLINE, BODY_NO_SETTLEMENT)
        self.assertEqual(result["verdict"], "WARN", result)
        self.assertIn("written_settlement", result["missing_steps"])

    def test_generic_uses_anchor_payoff_not_social_evidence(self):
        setting = """# 设定
## 基本信息
- 类型：民俗怪谈
- 目标平台：generic
## 关键物件
- 红绳：禁忌规则的代价。
"""
        outline = OUTLINE.replace("礼簿和聊天记录亮相", "红绳和村规亮相")
        body = """###1. 开局
门外红灯亮起时，红绳自己缠上了我的手腕，村规第七条忽然变成血字！
###2. 升级
我按规则不许开门，可门里传来母亲的声音，红绳勒得更紧。
###3. 中段
线索指向祠堂旧账，禁忌不是保护村子，而是在喂那盏灯。
###4. 高潮
我剪断红绳，公开念出真正规则，门后的东西第一次后退！
###5. 收尾
红绳埋回槐树下，村规最后一页空了。
"""
        result = evidence_ladder_check.check_evidence_ladder(setting, outline, body)
        self.assertEqual(result["profile_id"], "suspense_folk", result)
        self.assertEqual(result["ladder"]["anchor_mode"], "generic_anchor_payoff")
        self.assertEqual(result["verdict"], "PASS", result)
        self.assertNotIn("early_evidence", result["missing_steps"])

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
        d = _delivery(BODY_NO_PUBLIC)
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
        setting = """# 设定
## 基本信息
- 类型：民俗怪谈
- 目标平台：generic
"""
        body = """###1. 开局
我走进屋里，大家坐着聊天。
###2. 发展
他们继续说些无关紧要的话。
###3. 收尾
事情平平淡淡过去。
"""
        d = _delivery(body=body)
        try:
            (d / "设定.md").write_text(setting, encoding="utf-8")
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
