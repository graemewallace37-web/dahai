#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""paywall_check.py 付费点正文命中测试。"""
from __future__ import annotations

import json
import os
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

import paywall_check  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "paywall_check.py"

SETTING_MINIAPP = """# 设定
## 基本信息
- 标题：测试
- 类型：婚恋
- 目标平台：小程序短篇
"""
SETTING_ZHIHU = SETTING_MINIAPP.replace("小程序短篇", "知乎")
SETTING_GENERIC = SETTING_MINIAPP.replace("婚恋", "民俗怪谈").replace("小程序短篇", "generic")
OUTLINE = """# 小节大纲
## 整体结构
- 规划节数：3 节
- 付费点建议：第 2 节末卡"名单公开"。
###1. 开局
功能：导语 + 爆点。
内容：开局。
情绪：震惊。
钩子：证据。
###2. 发展
功能：递进。
内容：名单公开。
情绪：冷怒。
钩子：公开。
###3. 收尾
功能：清算。
内容：签字。
情绪：释放。
钩子：余韵。
"""
BODY_PASS = """###1. 开局
新娘跑了，我当众翻出礼簿和聊天记录！
###2. 发展
婆婆还想把话题压下去，我把名单一页页翻给亲戚看。她们谁收了钱，谁替苏曼转移礼金，全在名单里。
手机忽然震动，第二份名单公开！
###3. 收尾
我把协议递过去，签字离开。
"""
BODY_FLAT = """###1. 开局
新娘跑了，我当众翻出礼簿。
###2. 发展
婆婆还想把话题压下去，我把名单一页页翻给亲戚看。她们谁收了钱，谁替苏曼转移礼金，全在名单里。
后来大家慢慢散了，我也回家休息。
###3. 收尾
我把协议递过去，签字离开。
"""
BODY_NO_KEYWORD = """###1. 开局
新娘跑了，我当众翻出礼簿。
###2. 发展
婆婆还想把话题压下去，我把一份材料扣在桌上。
手机忽然震动，新的消息弹出！
###3. 收尾
我把协议递过去，签字离开。
"""


def _delivery_dir(setting=SETTING_MINIAPP, outline=OUTLINE, body=BODY_PASS) -> Path:
    d = Path(tempfile.mkdtemp(prefix="sfw-paywall-"))
    (d / "设定.md").write_text(setting, encoding="utf-8")
    (d / "小节大纲.md").write_text(outline, encoding="utf-8")
    (d / "正文.md").write_text(body, encoding="utf-8")
    return d


class TestPaywallCheck(unittest.TestCase):
    def test_paywall_hit_pass(self):
        result = paywall_check.check_paywall(SETTING_MINIAPP, OUTLINE, BODY_PASS)
        self.assertEqual(result["verdict"], "PASS", result)
        self.assertEqual(result["platform"], "miniapp")
        self.assertEqual(result["payment_sections"], [2])
        self.assertEqual(result["misses"], [])
        self.assertTrue(result["hits"])

    def test_flat_section_tail_fails(self):
        result = paywall_check.check_paywall(SETTING_MINIAPP, OUTLINE, BODY_FLAT)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertTrue(any("未形成付费卡点" in a for a in result["actions"]))

    def test_keyword_missing_fails(self):
        result = paywall_check.check_paywall(SETTING_MINIAPP, OUTLINE, BODY_NO_KEYWORD)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertTrue(any("未命中付费点关键词" in a for a in result["actions"]))

    def test_payment_section_missing_fails(self):
        outline = OUTLINE.replace("第 2 节末", "第 8 节末")
        result = paywall_check.check_paywall(SETTING_MINIAPP, outline, BODY_PASS)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertTrue(any("不存在" in a for a in result["actions"]))

    def test_missing_payment_suggestion_fails(self):
        outline = OUTLINE.replace('- 付费点建议：第 2 节末卡"名单公开"。\n', '')
        result = paywall_check.check_paywall(SETTING_MINIAPP, outline, BODY_PASS)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertTrue(any("付费点建议" in a for a in result["actions"]))

    def test_zhihu_keyword_miss_is_warn_if_tail_has_turn(self):
        result = paywall_check.check_paywall(SETTING_ZHIHU, OUTLINE, BODY_NO_KEYWORD)
        self.assertEqual(result["verdict"], "WARN", result)

    def test_generic_miniapp_keyword_miss_warn_not_fail(self):
        result = paywall_check.check_paywall(
            SETTING_MINIAPP,
            OUTLINE,
            BODY_NO_KEYWORD,
            audit_context={
                "profile_id": "generic_short",
                "platform_id": "miniapp",
                "thresholds": {"paywall_required": False},
                "hardness": {"paywall_check": "advisory"},
            },
        )
        self.assertEqual(result["verdict"], "WARN", result)
        self.assertEqual(result["hardness"], "advisory")

    def test_cli_json_strict(self):
        d = _delivery_dir()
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

    def test_cli_strict_fails_on_bad_paywall(self):
        d = _delivery_dir(body=BODY_FLAT)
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
        d = _delivery_dir(setting=SETTING_GENERIC, body=BODY_NO_KEYWORD)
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
