#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""chaiku_contract_check.py 回归。"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import chaiku_contract_check  # noqa: E402
from test_final_gate import _write_golden  # noqa: E402
from test_process_guard import _real_chaiku_and_excerpt  # noqa: E402


class TestChaikuContractCheck(unittest.TestCase):
    def _golden(self) -> Path:
        name, ex = _real_chaiku_and_excerpt()
        self.assertIsNotNone(name)
        d = Path(tempfile.mkdtemp(prefix="sfw-chaiku-contract-"))
        _write_golden(d, name, ex)
        return d

    def test_golden_passes(self):
        d = self._golden()
        try:
            result = chaiku_contract_check.check_delivery(d, ROOT)
            self.assertEqual(result["verdict"], "PASS", result)
            self.assertTrue(result["metrics"]["a_benchmarks"], result)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_a_benchmark_must_match_selected_names(self):
        d = self._golden()
        try:
            setting = (d / "设定.md").read_text(encoding="utf-8")
            setting = setting.replace("妻子的第二个手机_副本", "不存在的主对标_副本")
            (d / "设定.md").write_text(setting, encoding="utf-8")
            result = chaiku_contract_check.check_delivery(d, ROOT)
            self.assertEqual(result["verdict"], "FAIL", result)
            self.assertTrue(any("selected_names" in a or "不存在" in a for a in result["actions"]))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_local_single_file_contract_passes(self):
        d = Path(tempfile.mkdtemp(prefix="sfw-local-contract-"))
        local = d / "本地拆文.md"
        excerpt = "婚礼那天他把礼簿放在桌上"
        local.write_text((excerpt + "，手机截图和转账记录排成一列，所有人都看见证据。") * 30, encoding="utf-8")
        name = "本地_婚礼翻礼簿_a1b2c3_副本"
        payload = {
            "source_mode": "local",
            "selected_names": [name],
            "selected": [{"name": name, "source_type": "local", "format": "single_file", "abs_path": str(local), "path": str(local)}],
        }
        try:
            (d / "设定.md").write_text(f"""# 设定
## 资料库引用
### A 主对标
1. `local://{name}/` — 本地路径：`{local}` — 用处：证据阶梯
""", encoding="utf-8")
            (d / "过程检查点.md").write_text(f"""# 过程检查点
## 2. 检索证据
```json
{json.dumps(payload, ensure_ascii=False)}
```
## 3. 资料库引用摘录
### A1 路径：`local://{name}/`
- 原文摘录：「{excerpt}」
""", encoding="utf-8")
            result = chaiku_contract_check.check_delivery(d, ROOT)
            self.assertEqual(result["verdict"], "PASS", result)
            self.assertEqual(result["projects"][0]["source_type"], "local")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_local_single_file_contract_requires_excerpt_hit(self):
        d = Path(tempfile.mkdtemp(prefix="sfw-local-contract-"))
        local = d / "本地拆文.md"
        local.write_text("婚礼那天他把礼簿放在桌上，手机截图和转账记录排成一列。" * 30, encoding="utf-8")
        name = "本地_婚礼翻礼簿_a1b2c3_副本"
        payload = {
            "source_mode": "local",
            "selected_names": [name],
            "selected": [{"name": name, "source_type": "local", "format": "single_file", "abs_path": str(local), "path": str(local)}],
        }
        try:
            (d / "设定.md").write_text(f"""# 设定
## 资料库引用
### A 主对标
1. `local://{name}/` — 本地路径：`{local}` — 用处：证据阶梯
""", encoding="utf-8")
            (d / "过程检查点.md").write_text(f"""# 过程检查点
## 2. 检索证据
```json
{json.dumps(payload, ensure_ascii=False)}
```
## 3. 资料库引用摘录
### A1 路径：`local://{name}/`
- 原文摘录：「这是一段本地文件里没有的假摘录」
""", encoding="utf-8")
            result = chaiku_contract_check.check_delivery(d, ROOT)
            self.assertEqual(result["verdict"], "FAIL", result)
            self.assertTrue(any("摘录" in a for a in result["actions"]))
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
