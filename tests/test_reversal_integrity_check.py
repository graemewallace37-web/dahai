#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reversal_integrity_check.py 反转信息差闭环测试。"""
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

import reversal_integrity_check  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "reversal_integrity_check.py"

SETTING = """# 设定
## 基本信息
- 标题：婚礼当天新娘跑了，我当众翻礼簿
- 类型：婚恋背叛
- 目标平台：小程序短篇
## 一句话梗概
男主用礼簿和聊天记录揭穿逃婚合谋。
## 主要人物
林晓、苏曼、婆婆
## 核心反转
- 表层反转：新娘逃婚不是临时失控，而是多人合谋转移礼金。
- 深层反转：礼簿名单和聊天记录能反向锁定所有参与者。
## 关键物件
- 礼簿：公开清算礼金和人情债。
- 聊天记录：证明逃婚与转账合谋。
- 判决书：最终书面清算。
"""
OUTLINE = """# 小节大纲
## 整体结构
- 规划节数：5 节
###1. 开局
功能：导语。
内容：礼簿异常。
情绪：震惊。
钩子：名单。
###2. 升级
功能：证据。
内容：聊天记录。
情绪：冷怒。
钩子：转账。
###3. 中段
功能：升级。
内容：监控和流水。
情绪：反击。
钩子：合谋。
###4. 揭示
功能：反杀。
内容：公开合谋。
情绪：爽感。
钩子：报警。
###5. 清算
功能：书面清算。
内容：判决书。
情绪：释放。
钩子：新生活。
"""
BODY = """###1. 开局
「新娘跑了？」我当众翻开礼簿，聊天记录和转账截图一起拍在婚礼大屏下。
礼簿上的名单不对，苏曼昨晚的时间线也异常，婆婆的眼神先躲开。
###2. 升级
我点开聊天记录，里面每一句都提到礼金怎么转走。
苏曼说只是误会，可第二张转账截图又弹了出来。
###3. 中段
银行流水和酒店监控一起恢复，伴娘当场和婆婆互咬。
新的录音备份证明她们提前分好了礼金。
###4. 揭示
原来新娘逃婚不是临时失控，而是多人合谋转移礼金。
我把礼簿名单和聊天记录投到大屏，当众公开揭穿所有参与者，律师同时报警。
###5. 清算
判决书送到那天，聊天记录、礼簿、转账流水都成了证据。
苏曼跪着求我撤案，我把判决书递给她，清算到最后一笔。
"""
CHECKPOINT = """# 过程检查点
## 伏笔追踪
- 礼簿异常：已回扣，第 4-5 节。
- 聊天记录：closed，第 4 节公开。
"""


def _delivery(body: str = BODY, setting: str = SETTING, checkpoint: str = CHECKPOINT) -> Path:
    d = Path(tempfile.mkdtemp(prefix="sfw-reversal-"))
    (d / "设定.md").write_text(setting, encoding="utf-8")
    (d / "小节大纲.md").write_text(OUTLINE, encoding="utf-8")
    (d / "正文.md").write_text(body, encoding="utf-8")
    (d / "过程检查点.md").write_text(checkpoint, encoding="utf-8")
    return d


class TestReversalIntegrityCheck(unittest.TestCase):
    def test_good_reversal_passes(self):
        result = reversal_integrity_check.check_reversal_integrity(SETTING, OUTLINE, BODY, CHECKPOINT)
        self.assertEqual(result["verdict"], "PASS", result)
        self.assertFalse(result["missing_steps"], result)
        self.assertTrue(result["integrity"]["early_seed"])
        self.assertTrue(result["integrity"]["late_reveal"])

    def test_missing_early_seed_fails(self):
        body = BODY.replace("礼簿上的名单不对，苏曼昨晚的时间线也异常，婆婆的眼神先躲开。", "大家都很安静，我站在原地等她解释。")
        body = body.replace("聊天记录和转账截图一起拍在婚礼大屏下", "几张纸一起放在桌上")
        body = body.replace("礼簿", "册子")
        body = body.replace("聊天记录", "话页").replace("转账截图", "材料")
        result = reversal_integrity_check.check_reversal_integrity(SETTING, OUTLINE, body, CHECKPOINT)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertIn("early_seed", result["missing_steps"])

    def test_open_foreshadowing_fails(self):
        checkpoint = "# 过程检查点\n## 伏笔追踪\n- 礼簿异常：status: open，待回收。\n"
        result = reversal_integrity_check.check_reversal_integrity(SETTING, OUTLINE, BODY, checkpoint)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertIn("foreshadowing_open", result["missing_steps"])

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

    def test_cli_strict_social_hard_fail_exits_one(self):
        body = BODY.replace("礼簿上的名单不对，苏曼昨晚的时间线也异常，婆婆的眼神先躲开。", "大家都很安静，我站在原地等她解释。")
        body = body.replace("聊天记录和转账截图一起拍在婚礼大屏下", "几张纸一起放在桌上")
        body = body.replace("礼簿", "册子")
        body = body.replace("聊天记录", "话页").replace("转账截图", "材料")
        d = _delivery(body=body)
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
            self.assertEqual(data["hardness"], "hard")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_cli_strict_generic_advisory_warn_exits_zero(self):
        setting = """# 设定
## 基本信息
- 标题：测试
- 类型：民俗怪谈
- 目标平台：generic
## 一句话梗概
主角发现村规异常。
## 主要人物
阿迟
## 核心反转
- 表层反转：村规不是保护村民，而是在喂门外的东西。
"""
        body = """###1. 开局
大家坐在屋里说话，我站在桌边听他们寒暄。
###2. 发展
他们继续聊天，事情没有变化。
###3. 收尾
人群慢慢散开，事情就这样过去。
"""
        d = _delivery(body=body, setting=setting)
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
