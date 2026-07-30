#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""style_anchor_check.py 回归。"""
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

import style_anchor_check  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "style_anchor_check.py"

SETTING = """# 设定
## 资料库引用
### A 主对标
1. `chaiku/锚点_副本/` — 用处：节奏锚点
"""
LINE = "「新娘跑了？」我把礼簿拍在桌上，聊天记录和转账截图一起亮出来。手机忽然弹出下一页！"
BODY = "\n".join(f"###{i}.\n" + LINE * 8 for i in range(1, 6))


def _skill_root() -> Path:
    root = Path(tempfile.mkdtemp(prefix="sfw-style-root-"))
    base = root / "references" / "chaiku" / "锚点_副本" / "原文"
    base.mkdir(parents=True)
    (base / "a.txt").write_text((LINE + "\n") * 80, encoding="utf-8")
    return root


def _delivery() -> Path:
    d = Path(tempfile.mkdtemp(prefix="sfw-style-delivery-"))
    (d / "设定.md").write_text(SETTING, encoding="utf-8")
    (d / "正文.md").write_text(BODY, encoding="utf-8")
    return d


class TestStyleAnchorCheck(unittest.TestCase):
    def test_passes_when_body_matches_anchor_profile(self):
        root = _skill_root()
        try:
            result = style_anchor_check.analyze(SETTING, BODY, root)
            self.assertEqual(result["verdict"], "PASS", result)
            self.assertEqual(result["metrics"]["anchor_names"], ["锚点_副本"])
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_warns_without_anchor(self):
        result = style_anchor_check.analyze("# 设定\n", BODY, ROOT)
        self.assertEqual(result["verdict"], "WARN", result)
        self.assertTrue(any("锚点" in a or "A 主对标" in a for a in result["actions"]))

    def test_cli_json(self):
        root = _skill_root()
        d = _delivery()
        try:
            out = subprocess.run(
                [PY, str(SCRIPT), "--delivery", str(d), "--skill-root", str(root), "--json", "--strict"],
                cwd=str(ROOT), capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "PASS")
        finally:
            shutil.rmtree(root, ignore_errors=True)
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
