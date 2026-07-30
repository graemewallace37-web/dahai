#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""真实成稿 E2E 黄金样本回归。"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "scripts"
FIXTURE = HERE / "fixtures" / "e2e_golden_delivery"
PY = sys.executable


def _copy_fixture() -> Path:
    dst = Path(tempfile.mkdtemp(prefix="sfw-e2e-golden-"))
    for src in FIXTURE.iterdir():
        if src.is_file():
            shutil.copy2(src, dst / src.name)
    return dst


def _run(script: str, delivery: Path, *extra: str, strict: bool = True) -> subprocess.CompletedProcess[str]:
    cmd = [PY, str(SCRIPTS / script), "--delivery", str(delivery)]
    if script in {"final_gate.py", "platform_score.py"}:
        cmd.extend(["--skill-root", str(ROOT)])
    cmd.extend(extra)
    cmd.append("--json")
    if strict:
        cmd.append("--strict")
    return subprocess.run(
        cmd,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=240,
    )


def _body_text(delivery: Path) -> str:
    return (delivery / "正文.md").read_text(encoding="utf-8")


def _write_body(delivery: Path, text: str) -> None:
    (delivery / "正文.md").write_text(text, encoding="utf-8")


class TestE2EGoldenDelivery(unittest.TestCase):
    def test_fixture_has_only_required_delivery_inputs(self):
        required = {"设定.md", "小节大纲.md", "正文.md", "标签.txt", "过程检查点.md"}
        actual = {p.name for p in FIXTURE.iterdir() if p.is_file()}
        self.assertEqual(actual, required, actual)
        for path in FIXTURE.iterdir():
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            self.assertNotIn("/Users/", text, path.name)

    def test_final_gate_strict_passes_golden(self):
        d = _copy_fixture()
        data = None
        try:
            out = _run("final_gate.py", d)
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["overall"], "PASS", data.get("actions"))
            self.assertTrue(data.get("deliverable"), data)
            steps = data.get("steps") or {}
            for key in (
                "paywall_check",
                "evidence_ladder_check",
                "emotion_curve_check",
                "platform_score",
            ):
                self.assertEqual((steps.get(key) or {}).get("verdict"), "PASS", steps.get(key))
            self.assertEqual((data.get("repair_plan") or {}).get("verdict"), "PASS")
            final_dir = Path(data["delivery"])
            self.assertEqual(final_dir.name, "婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来")
            self.assertFalse(d.exists())
            self.assertTrue((final_dir / "质量终检报告.json").is_file())
            self.assertTrue((final_dir / "质量终检报告.md").is_file())
        finally:
            if isinstance(data, dict) and data.get("delivery"):
                shutil.rmtree(Path(data["delivery"]), ignore_errors=True)
            shutil.rmtree(d, ignore_errors=True)

    def test_broken_paywall_fails_and_repair_plan_points_to_body(self):
        d = _copy_fixture()
        try:
            body = _body_text(d).replace(
                "名单公开那一刻，司仪身后的大屏忽然弹出第二份礼金名单！",
                "我把那张纸折好放回袋子，事情暂时告一段落。",
                1,
            )
            _write_body(d, body)
            out = _run("final_gate.py", d)
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual((data.get("steps") or {}).get("paywall_check", {}).get("verdict"), "FAIL")
            repair = data.get("repair_plan") or {}
            self.assertEqual(repair.get("verdict"), "NEED_REPAIR")
            self.assertTrue(any("正文.md" in item.get("files", []) for item in repair.get("repair_items", [])))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_missing_early_evidence_fails_evidence_ladder(self):
        d = _copy_fixture()
        try:
            body = _body_text(d)
            head, rest = body.split("###3.", 1)
            for word in ("聊天记录", "转账截图", "转账", "截图", "礼簿", "微信备份", "微信", "录音", "文件"):
                head = head.replace(word, "纸页")
            _write_body(d, head + "###3." + rest)
            out = _run("evidence_ladder_check.py", d)
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "FAIL")
            self.assertIn("early_evidence", data.get("missing_steps") or [])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_flat_outline_emotion_fails_emotion_curve(self):
        d = _copy_fixture()
        try:
            outline_path = d / "小节大纲.md"
            outline = outline_path.read_text(encoding="utf-8")
            outline = re.sub(r"(?m)^情绪：.+$", "情绪：平静。", outline)
            outline_path.write_text(outline, encoding="utf-8")
            out = _run("emotion_curve_check.py", d)
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "FAIL")
            self.assertIn("outline_flat", data.get("missing_phases") or [])
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
