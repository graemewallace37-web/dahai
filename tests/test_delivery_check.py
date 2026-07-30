#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""delivery_check.py 测试 —— 5 件套 / 文件缺失 / 字段空 / 检查点 / 标签 / 空行。

契约（scripts/delivery_check.py）：
  - REQUIRED_FILES 含 过程检查点.md
  - 过程检查点缺文件/缺检索 → FAIL；缺摘录 → WARN
  - 退出码恒为 0
"""
import os
import sys
import json
import tempfile
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, 'scripts')
REFERENCES = os.path.join(ROOT, 'references')
ASSETS = os.path.join(ROOT, 'assets')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import delivery_check
import delivery_naming

PY = sys.executable
DELIVERY_CHECK = os.path.join(SCRIPTS, 'delivery_check.py')
VOCAB = os.path.join(REFERENCES, '标签词表.md')
TEMPLATE_DIR = os.path.join(ASSETS, 'delivery_template')

_GOOD_SETTING = """# 标题 设定

## 基本信息
- 标题：测试标题
- 类型：婚姻背叛
- 目标平台：小程序短篇

## 一句话梗概
男主发现秘密，完成清算。

## 主要人物
### 男主：沈砚
- 做事谨慎。

## 核心反转
- 表层反转：背叛不是临时起意，而是长期预谋。
- 深层反转：证据链牵出多人合谋。

## 关键物件
- 备用手机：开启证据链。
- 礼簿：公开清算道具。

## 资料库引用
### A 主对标
1. `chaiku/妻子的第二个手机_副本/` — 用处：证据阶梯（已读：拆文报告开头 / 写作手法 / 原文前 1000 字）

### B 专项对标
1. `chaiku/喜新厌旧要离婚？巧了，我也一样_副本/` — 用处：冷静抽身

### C 轻锚点
1. `assets/sample_婚礼翻礼簿.md` — 标题语气
"""

_GOOD_OUTLINE = """# 标题 小节大纲

## 整体结构
- 规划节数：3 节
- 付费点建议：第 2 节末卡"名单公开"。

###1. 开局
功能：导语 + 爆点。
内容：男主亮出备用手机和礼簿。
情绪：震惊转冷怒。
钩子：名单即将公开。
###2. 发展
功能：递进。
内容：聊天记录和转账证据压住狡辩。
情绪：羞辱感升级。
钩子：新证据弹出。
###3. 收尾
功能：余温。
内容：签字清算，换锁离开。
情绪：释放和新生活余温。
钩子：旧人跪求也无效。
"""

_GOOD_BODY = '###1. 开局\n新娘跑了。\n我当众翻出礼簿，聊天记录和转账截图拍在桌上，司仪话筒当场砸出尖响！\n###2. 发展\n正文第三段。\n###3. 收尾\n正文最后一段。\n'

_GOOD_LABELS = """### 精选标签
1. **婚姻家庭**（说明）
2. **婚恋**（说明）
3. **先虐后甜**（说明）
4. **救赎**（说明）
5. **萌宝**（说明）
6. **奶爸**（说明）
7. **家庭**（说明）
8. **现代**（说明）
"""

_GOOD_CHECKPOINT = """# 过程检查点
## 1. 需求标签
- 婚恋
## 2. 检索证据
```json
{"tags":["婚恋"],"selected_names":["妻子的第二个手机_副本"],"selected":[{"name":"妻子的第二个手机_副本"}]}
```
## 3. 资料库引用摘录
### A1 路径：`references/chaiku/妻子的第二个手机_副本/`
- 已读文件：原文
- 原文摘录：「他打开了妻子的第二个手机发现秘密」
- 本篇学什么：证据阶梯
## 4. 分章计划
| 1 | a |
| 2 | b |
| 3 | c |
| 4 | d |
| 5 | e |
| 6 | f |
| 7 | g |
| 8 | h |
| 9 | i |
| 10 | j |
## 5. 逐章完成记录
| 1 | OK |
## 6. 终检
- final_gate
"""


def _all_good_files(**overrides):
    base = {
        '设定.md': _GOOD_SETTING,
        '小节大纲.md': _GOOD_OUTLINE,
        '正文.md': _GOOD_BODY,
        '标签.txt': _GOOD_LABELS,
        '过程检查点.md': _GOOD_CHECKPOINT,
    }
    base.update(overrides)
    return base


def _make_delivery_dir(files=None):
    """创建临时交付目录，写入指定文件。files: {filename: content}。"""
    d = tempfile.mkdtemp()
    if files:
        for fname, content in files.items():
            with open(os.path.join(d, fname), 'w', encoding='utf-8') as f:
                f.write(content)
    return d


def _run_json(directory, extra_args=None):
    args = [PY, DELIVERY_CHECK, directory, '--vocab', VOCAB, '--json']
    if extra_args:
        args.extend(extra_args)
    out = subprocess.run(args, capture_output=True, text=True, timeout=30)
    return json.loads(out.stdout)


class TestCheckDeliveryGood(unittest.TestCase):
    """5 文件全 OK → PASS。"""

    def test_all_good_pass(self):
        d = _make_delivery_dir(_all_good_files())
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'PASS', r.get('actions'))
            self.assertEqual(r['files']['设定.md']['status'], 'OK')
            self.assertEqual(r['files']['小节大纲.md']['status'], 'OK')
            self.assertEqual(r['files']['正文.md']['status'], 'OK')
            self.assertEqual(r['files']['标签.txt']['status'], 'OK')
            self.assertEqual(r['files']['过程检查点.md']['status'], 'OK')
            self.assertEqual(r['platform_contract']['target_platform'], 'miniapp')
            self.assertEqual(r['platform_contract']['status'], 'OK')
            self.assertEqual(r['naming']['title'], '测试标题')
            self.assertEqual(r['naming']['status'], 'PENDING_RENAME')
        finally:
            shutil.rmtree(d)

    def test_no_bullet_title_field_is_valid_setting_field(self):
        files = _all_good_files(**{'设定.md': _GOOD_SETTING.replace('- 标题：测试标题', '标题：测试标题')})
        d = _make_delivery_dir(files)
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'PASS', r.get('actions'))
            self.assertNotIn('标题', r['files']['设定.md'].get('missing_fields') or [])
            self.assertEqual(r['naming']['title'], '测试标题')
        finally:
            shutil.rmtree(d)

    def test_require_named_dir_fails_when_folder_not_book_title(self):
        d = _make_delivery_dir(_all_good_files())
        try:
            r = delivery_check.check_delivery(d, VOCAB, require_named_dir=True)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertFalse(r['naming']['matches'])
            self.assertTrue(any('目录名' in a for a in r['actions']))
        finally:
            shutil.rmtree(d)

    def test_require_named_dir_passes_when_folder_is_book_title(self):
        parent = tempfile.mkdtemp()
        title = delivery_naming.sanitize_title_for_dir('测试标题')['folder_name']
        d = os.path.join(parent, title)
        os.mkdir(d)
        try:
            for fname, content in _all_good_files().items():
                with open(os.path.join(d, fname), 'w', encoding='utf-8') as f:
                    f.write(content)
            r = delivery_check.check_delivery(d, VOCAB, require_named_dir=True)
            self.assertEqual(r['verdict'], 'PASS', r.get('actions'))
            self.assertTrue(r['naming']['matches'])
        finally:
            shutil.rmtree(parent)

    def test_template_dir_passes(self):
        """assets/delivery_template/ 模板目录应通过校验。"""
        r = delivery_check.check_delivery(TEMPLATE_DIR, VOCAB)
        self.assertEqual(r['verdict'], 'PASS', r.get('actions'))

class TestFileMissing(unittest.TestCase):
    """文件缺失 → FAIL。"""

    def test_missing_setting_fail(self):
        files = _all_good_files()
        del files['设定.md']
        d = _make_delivery_dir(files)
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertEqual(r['files']['设定.md']['status'], 'FAIL')
        finally:
            shutil.rmtree(d)

    def test_missing_body_fail(self):
        files = _all_good_files()
        del files['正文.md']
        d = _make_delivery_dir(files)
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
        finally:
            shutil.rmtree(d)

    def test_missing_checkpoint_fail(self):
        files = _all_good_files()
        del files['过程检查点.md']
        d = _make_delivery_dir(files)
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertEqual(r['files']['过程检查点.md']['status'], 'FAIL')
        finally:
            shutil.rmtree(d)

    def test_checkpoint_no_retrieve_fail(self):
        bad_cp = """# 过程检查点
## 1. 需求标签
- x
## 2. 检索证据
- 口头说已检索
## 3. 资料库引用摘录
### A1
- 原文摘录：「这是一段足够长的中文摘录用于测试」
## 4. 分章计划
| 1 | a |
## 5. 逐章完成记录
| 1 | OK |
"""
        d = _make_delivery_dir(_all_good_files(**{'过程检查点.md': bad_cp}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertTrue(any('retrieve' in a or '检索' in a for a in r['actions']))
        finally:
            shutil.rmtree(d)


class TestSettingFieldsEmpty(unittest.TestCase):
    """设定.md 字段空 → FAIL。"""

    def test_missing_field_fail(self):
        bad_setting = _GOOD_SETTING.replace('- 标题：测试标题', '- 标题：')
        d = _make_delivery_dir(_all_good_files(**{'设定.md': bad_setting}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertIn('标题', r['files']['设定.md']['missing_fields'])
        finally:
            shutil.rmtree(d)

    def test_missing_basic_info_section_fail(self):
        bad_setting = '# 标题\n没有基本信息段落\n## 一句话梗概\n内容\n## 主要人物\n人物\n'
        d = _make_delivery_dir(_all_good_files(**{'设定.md': bad_setting}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
        finally:
            shutil.rmtree(d)

    def test_missing_library_ref_fail(self):
        """设定.md 无 ## 资料库引用 => FAIL。"""
        bad = _GOOD_SETTING.split('## 资料库引用')[0]
        d = _make_delivery_dir(_all_good_files(**{'设定.md': bad}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertIn('资料库引用', r['files']['设定.md']['missing_fields'])
            self.assertFalse(r['files']['设定.md'].get('has_ref', True))
        finally:
            shutil.rmtree(d)

    def test_empty_library_ref_fail(self):
        """有 ## 资料库引用 标题但无 chaiku/sample 条目 => FAIL。"""
        bad = _GOOD_SETTING.split('## 资料库引用')[0] + """## 资料库引用
### A 主对标
（待填）
"""
        d = _make_delivery_dir(_all_good_files(**{'设定.md': bad}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertIn('资料库引用', r['files']['设定.md']['missing_fields'])
        finally:
            shutil.rmtree(d)

    def test_missing_core_reversal_fail(self):
        bad = _GOOD_SETTING.replace('## 核心反转', '## 核心卖点')
        d = _make_delivery_dir(_all_good_files(**{'设定.md': bad}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertIn('核心反转', r['files']['设定.md']['missing_fields'])
        finally:
            shutil.rmtree(d)

    def test_missing_key_props_fail(self):
        bad = _GOOD_SETTING.replace('## 关键物件', '## 重要道具')
        d = _make_delivery_dir(_all_good_files(**{'设定.md': bad}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertIn('关键物件', r['files']['设定.md']['missing_fields'])
        finally:
            shutil.rmtree(d)

    def test_library_ref_ok(self):
        """完整资料库引用 => has_ref True。"""
        d = _make_delivery_dir(_all_good_files())
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertIn(r['verdict'], ('PASS', 'WARN'))
            self.assertTrue(r['files']['设定.md'].get('has_ref'))
            self.assertEqual(r['files']['设定.md']['status'], 'OK')
        finally:
            shutil.rmtree(d)

    def test_local_library_ref_ok(self):
        """local://…_副本/ 可作为有效 A 主对标路径。"""
        setting = _GOOD_SETTING.replace(
            '`chaiku/妻子的第二个手机_副本/`',
            '`local://本地_婚礼翻礼簿_a1b2c3_副本/` — 本地路径：`/Users/.../婚礼翻礼簿.md`',
        )
        checkpoint = _GOOD_CHECKPOINT.replace(
            '"selected_names":["妻子的第二个手机_副本"]',
            '"source_mode":"local","selected_names":["本地_婚礼翻礼簿_a1b2c3_副本"]',
        ).replace(
            '{"name":"妻子的第二个手机_副本"}',
            '{"name":"本地_婚礼翻礼簿_a1b2c3_副本","source_type":"local","abs_path":"/Users/.../婚礼翻礼簿.md"}',
        ).replace(
            '`references/chaiku/妻子的第二个手机_副本/`',
            '`local://本地_婚礼翻礼簿_a1b2c3_副本/`',
        )
        d = _make_delivery_dir(_all_good_files(**{'设定.md': setting, '过程检查点.md': checkpoint}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertIn(r['verdict'], ('PASS', 'WARN'))
            self.assertTrue(r['files']['设定.md'].get('has_ref'))
            self.assertEqual(r['files']['设定.md']['status'], 'OK')
        finally:
            shutil.rmtree(d)


class TestOutlineContract(unittest.TestCase):
    def test_outline_missing_required_fields_fail(self):
        bad = """# 小节大纲
## 整体结构
- 规划节数：3 节
- 付费点建议：第 2 节末卡"名单公开"。
###1. 开局
功能：导语 + 爆点。
###2. 发展
功能：递进。
###3. 收尾
功能：余温。
"""
        d = _make_delivery_dir(_all_good_files(**{'小节大纲.md': bad}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertTrue(any('缺少字段' in a for a in r['actions']))
        finally:
            shutil.rmtree(d)


class TestPlatformContract(unittest.TestCase):
    def test_missing_target_platform_fail(self):
        bad = _GOOD_SETTING.replace('- 目标平台：小程序短篇\n', '')
        d = _make_delivery_dir(_all_good_files(**{'设定.md': bad}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertTrue(any('目标平台' in a for a in r['actions']))
        finally:
            shutil.rmtree(d)

    def test_missing_payment_suggestion_fail(self):
        bad = _GOOD_OUTLINE.replace('- 付费点建议：第 2 节末卡"名单公开"。\n', '')
        d = _make_delivery_dir(_all_good_files(**{'小节大纲.md': bad}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertTrue(any('付费点建议' in a for a in r['actions']))
        finally:
            shutil.rmtree(d)

    def test_payment_section_out_of_range_fail(self):
        bad = _GOOD_OUTLINE.replace('第 2 节末卡"名单公开"', '第 9 节末卡"名单公开"')
        d = _make_delivery_dir(_all_good_files(**{'小节大纲.md': bad}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertTrue(any('节号越界' in a for a in r['actions']))
        finally:
            shutil.rmtree(d)

    def test_payment_at_last_section_warn(self):
        bad = _GOOD_OUTLINE.replace('第 2 节末卡"名单公开"', '第 3 节末卡"名单公开"')
        d = _make_delivery_dir(_all_good_files(**{'小节大纲.md': bad}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'WARN', r.get('actions'))
            self.assertEqual(r['platform_contract']['status'], 'WARN')
            self.assertTrue(any('最后一节' in a for a in r['actions']))
        finally:
            shutil.rmtree(d)

    def test_weak_opening_warn(self):
        bad_body = '###1. 开局\n很多年前，我总觉得生活像一条安静的河。\n天气很好，窗外的云很慢。\n###2. 发展\n正文。\n###3. 收尾\n正文。\n'
        d = _make_delivery_dir(_all_good_files(**{'正文.md': bad_body}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'WARN', r.get('actions'))
            self.assertFalse(r['platform_contract']['opening_check']['strict_opening'])
        finally:
            shutil.rmtree(d)


class TestBodyEmptyLines(unittest.TestCase):
    """正文有空行 → WARN（不 FAIL）。"""

    def test_empty_lines_warn(self):
        bad_body = '###1. 开局\n正文第一段。\n\n正文第二段。\n###2. 发展\n正文。\n###3. 收尾\n正文。\n'
        d = _make_delivery_dir(_all_good_files(**{'正文.md': bad_body}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['files']['正文.md']['status'], 'WARN')
            self.assertEqual(r['verdict'], 'WARN')
        finally:
            shutil.rmtree(d)


class TestLabelsCount(unittest.TestCase):
    """标签不足 8 → WARN。"""

    def test_seven_labels_warn(self):
        bad_labels = """### 标签
1. **婚姻家庭**（说明）
2. **婚恋**（说明）
3. **先虐后甜**（说明）
4. **救赎**（说明）
5. **萌宝**（说明）
6. **奶爸**（说明）
7. **家庭**（说明）
"""
        d = _make_delivery_dir(_all_good_files(**{'标签.txt': bad_labels}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['files']['标签.txt']['status'], 'WARN')
            self.assertEqual(r['verdict'], 'WARN')
        finally:
            shutil.rmtree(d)


class TestLabelsNotInVocab(unittest.TestCase):
    """标签未命中词表 → WARN。"""

    def test_unmatched_label_warn(self):
        bad_labels = """### 标签
1. **婚姻家庭**（说明）
2. **婚恋**（说明）
3. **先虐后甜**（说明）
4. **救赎**（说明）
5. **萌宝**（说明）
6. **奶爸**（说明）
7. **家庭**（说明）
8. **不存在的标签**（说明）
"""
        d = _make_delivery_dir(_all_good_files(**{'标签.txt': bad_labels}))
        try:
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['files']['标签.txt']['status'], 'WARN')
            self.assertIn('不存在的标签', r['files']['标签.txt']['unmatched'])
        finally:
            shutil.rmtree(d)


class TestPlanAlignment(unittest.TestCase):
    def test_body_less_than_plan_fail(self):
        # 大纲模板只有 3 节；plan=10 → 大纲也 FAIL
        d = _make_delivery_dir(_all_good_files())
        try:
            with open(os.path.join(d, '用户选题.json'), 'w', encoding='utf-8') as f:
                json.dump({'chapters': 12, 'target_chars': 12000}, f, ensure_ascii=False)
            r = delivery_check.check_delivery(d, VOCAB)
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertTrue(any('选题计划' in a or '12' in a for a in r['actions']))
        finally:
            shutil.rmtree(d)


class TestCLI(unittest.TestCase):
    """CLI 行为：--json / 退出码。"""

    def test_json_output(self):
        d = _make_delivery_dir(_all_good_files())
        try:
            data = _run_json(d)
            self.assertEqual(data['verdict'], 'PASS')
            self.assertIn('files', data)
            self.assertIn('actions', data)
        finally:
            shutil.rmtree(d)

    def test_exit_code_zero(self):
        d = _make_delivery_dir({})
        try:
            out = subprocess.run(
                [PY, DELIVERY_CHECK, d, '--vocab', VOCAB],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0)
        finally:
            shutil.rmtree(d)


if __name__ == '__main__':
    unittest.main(verbosity=2)
