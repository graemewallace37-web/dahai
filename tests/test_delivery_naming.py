#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""delivery_naming.py 回归：书名提取、安全目录名、最终重命名。"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import delivery_naming  # noqa: E402


BOOK = '婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来'


class TestExtractTitle(unittest.TestCase):
    def test_extract_title_field(self):
        text = f'# 设定\n## 基本信息\n- 标题：{BOOK}\n###1. 开局\n'
        self.assertEqual(delivery_naming.extract_title_from_text(text), BOOK)

    def test_extract_title_heading_block(self):
        text = f'## 基本信息\n## 标题\n《{BOOK}》\n## 类型\n婚恋\n'
        self.assertEqual(delivery_naming.extract_title_from_text(text), BOOK)

    def test_extract_title_top_heading(self):
        text = f'# {BOOK}\n正文开场\n'
        self.assertEqual(delivery_naming.extract_title_from_text(text), BOOK)

    def test_ignore_engineering_heading_and_section_marker(self):
        text = '# 设定\n###1. 开局\n正文开场\n'
        self.assertIsNone(delivery_naming.extract_title_from_text(text))


class TestSanitizeTitle(unittest.TestCase):
    def test_illegal_chars_use_fullwidth(self):
        result = delivery_naming.sanitize_title_for_dir('《婚礼/当天:新娘跑了?》')
        self.assertEqual(result['verdict'], 'PASS')
        self.assertEqual(result['folder_name'], '婚礼／当天：新娘跑了？')
        self.assertTrue(result['sanitized'])

    def test_empty_title_fails(self):
        result = delivery_naming.sanitize_title_for_dir('《》')
        self.assertEqual(result['verdict'], 'FAIL')
        self.assertEqual(result['reason'], 'empty_title')

    def test_reserved_windows_name_fails(self):
        result = delivery_naming.sanitize_title_for_dir('CON')
        self.assertEqual(result['verdict'], 'FAIL')
        self.assertEqual(result['reason'], 'reserved_folder_name')

    def test_placeholder_title_fails(self):
        for title in ('示例标题', '<标题>', '【标题】', '小说标题', '标题待定'):
            with self.subTest(title=title):
                result = delivery_naming.sanitize_title_for_dir(title)
                self.assertEqual(result['verdict'], 'FAIL')
                self.assertEqual(result['reason'], 'placeholder_title')

    def test_reserved_windows_name_with_extension_fails(self):
        for title in ('CON.txt', 'aux.md', 'LPT9.json'):
            with self.subTest(title=title):
                result = delivery_naming.sanitize_title_for_dir(title)
                self.assertEqual(result['verdict'], 'FAIL')
                self.assertEqual(result['reason'], 'reserved_folder_name')

    def test_extract_does_not_truncate_long_title_before_sanitize(self):
        title = 'A' * 250
        extracted = delivery_naming.extract_title_from_text(f'- 标题：{title}\n')
        self.assertEqual(extracted, title)
        result = delivery_naming.sanitize_title_for_dir(extracted)
        self.assertEqual(result['verdict'], 'FAIL')
        self.assertEqual(result['reason'], 'folder_name_too_long')

    def test_too_long_title_fails(self):
        result = delivery_naming.sanitize_title_for_dir('长' * 100)
        self.assertEqual(result['verdict'], 'FAIL')
        self.assertEqual(result['reason'], 'folder_name_too_long')


class TestFinalizeDeliveryDirName(unittest.TestCase):
    def test_rename_temp_dir_to_book_title(self):
        parent = Path(tempfile.mkdtemp(prefix='sfw-naming-'))
        staging = parent / '交付'
        staging.mkdir()
        try:
            (staging / '设定.md').write_text(f'## 基本信息\n- 标题：{BOOK}\n', encoding='utf-8')
            result = delivery_naming.finalize_delivery_dir_name(staging, apply=True)
            target = parent / BOOK
            self.assertEqual(result['verdict'], 'PASS', result)
            self.assertEqual(result['status'], 'RENAMED')
            self.assertTrue(target.is_dir())
            self.assertFalse(staging.exists())
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_noop_when_already_named(self):
        parent = Path(tempfile.mkdtemp(prefix='sfw-naming-'))
        named = parent / BOOK
        named.mkdir()
        try:
            (named / '设定.md').write_text(f'- 标题：{BOOK}\n', encoding='utf-8')
            result = delivery_naming.finalize_delivery_dir_name(named, apply=True)
            self.assertEqual(result['verdict'], 'PASS', result)
            self.assertEqual(result['status'], 'MATCH')
            self.assertFalse(result['renamed'])
            self.assertTrue(named.is_dir())
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_broken_symlink_target_fails_without_overwrite(self):
        parent = Path(tempfile.mkdtemp(prefix='sfw-naming-'))
        staging = parent / '交付'
        target = parent / BOOK
        staging.mkdir()
        try:
            (staging / '设定.md').write_text(f'- 标题：{BOOK}\n', encoding='utf-8')
            target.symlink_to(parent / 'missing-target')
            result = delivery_naming.finalize_delivery_dir_name(staging, apply=True)
            self.assertEqual(result['verdict'], 'FAIL', result)
            self.assertEqual(result['reason'], 'target_exists')
            self.assertTrue(staging.is_dir())
            self.assertTrue(target.is_symlink())
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_target_exists_fails_without_overwrite(self):
        parent = Path(tempfile.mkdtemp(prefix='sfw-naming-'))
        staging = parent / '交付'
        target = parent / BOOK
        staging.mkdir()
        target.mkdir()
        try:
            (staging / '设定.md').write_text(f'- 标题：{BOOK}\n', encoding='utf-8')
            (target / 'keep.txt').write_text('old', encoding='utf-8')
            result = delivery_naming.finalize_delivery_dir_name(staging, apply=True)
            self.assertEqual(result['verdict'], 'FAIL', result)
            self.assertEqual(result['reason'], 'target_exists')
            self.assertTrue(staging.is_dir())
            self.assertEqual((target / 'keep.txt').read_text(encoding='utf-8'), 'old')
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_apply_false_only_reports_pending(self):
        parent = Path(tempfile.mkdtemp(prefix='sfw-naming-'))
        staging = parent / '交付'
        staging.mkdir()
        try:
            (staging / '设定.md').write_text(f'- 标题：{BOOK}\n', encoding='utf-8')
            result = delivery_naming.finalize_delivery_dir_name(staging, apply=False)
            self.assertEqual(result['verdict'], 'PASS', result)
            self.assertEqual(result['status'], 'PENDING_RENAME')
            self.assertTrue(staging.is_dir())
            self.assertFalse((parent / BOOK).exists())
        finally:
            shutil.rmtree(parent, ignore_errors=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
