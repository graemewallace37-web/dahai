#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""交付目录命名工具：从设定标题生成安全书名目录，并在终检时定稿。"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Optional

MAX_DIR_NAME_BYTES = 240
_WRAPPER_CHARS = "《》「」『』“”‘’\"'`* "
_ILLEGAL_TRANSLATION = str.maketrans({
    '/': '／',
    '\\': '＼',
    ':': '：',
    '*': '＊',
    '?': '？',
    '"': '＂',
    '<': '＜',
    '>': '＞',
    '|': '｜',
})
_RESERVED_WINDOWS_NAMES = {
    'CON', 'PRN', 'AUX', 'NUL',
    *(f'COM{i}' for i in range(1, 10)),
    *(f'LPT{i}' for i in range(1, 10)),
}
_ENGINEERING_TITLES = {'基本信息', '设定', '资料库引用', '标题'}
_PLACEHOLDER_TITLES = {
    '示例标题', '小说标题', '标题', '书名', '示例书名',
    '待定标题', '标题待定', '待定书名', '书名待定', '待定', '未定',
}


def _clean_title(value: str) -> str:
    value = re.sub(r'[\x00-\x1f\x7f]', '', value or '')
    return value.strip().strip(_WRAPPER_CHARS).strip()


def extract_title_from_text(text: str) -> Optional[str]:
    """从设定文本提取最终书名，避免把章节号或工程标题当书名。"""
    text = text or ''

    # 1) 字段 标题：整行提取，不在提取阶段截断；长度由目录安全检查统一判断。
    m = re.search(r'(?:^|\n)\s*[-*•]?\s*标题\s*[:：]\s*(\S[^\n]*)', text)
    if m:
        title = _clean_title(m.group(1))
        if title:
            return title

    # 2) ## 标题\n 内容
    m = re.search(r'(?:^|\n)##\s*标题\s*\n+\s*(\S[^\n]*)', text)
    if m:
        title = _clean_title(m.group(1))
        if title and title not in _ENGINEERING_TITLES and '设定' not in title:
            return title

    # 3) 文首一级 # 书名（排除「设定」等工程标题）
    for line in text.splitlines()[:12]:
        s = line.strip()
        if re.match(r'^#\s+\S', s) and not s.startswith('##'):
            title = _clean_title(re.sub(r'^#\s*', '', s))
            if title and title not in _ENGINEERING_TITLES and '设定' not in title:
                return title
    return None


def extract_title_from_setting(delivery: Path) -> Optional[str]:
    """从交付目录的 设定.md 提取最终书名。"""
    path = Path(delivery) / '设定.md'
    if not path.is_file():
        return None
    try:
        return extract_title_from_text(path.read_text(encoding='utf-8', errors='replace'))
    except Exception:
        return None


def sanitize_title_for_dir(title: str) -> Dict[str, Any]:
    """把书名转换成跨平台安全目录名；失败时不自动编造。"""
    raw_title = title or ''
    cleaned = _clean_title(raw_title)
    folder_name = re.sub(r'[\x00-\x1f\x7f]', '', cleaned).translate(_ILLEGAL_TRANSLATION)
    folder_name = re.sub(r'\s+', ' ', folder_name).strip().rstrip('. ')

    result: Dict[str, Any] = {
        'verdict': 'PASS',
        'title': cleaned,
        'folder_name': folder_name,
        'sanitized': folder_name != cleaned,
        'actions': [],
    }
    if not cleaned:
        result.update(verdict='FAIL', reason='empty_title')
        result['actions'].append('设定.md 的「标题」为空，无法生成书名目录。')
        return result
    if not folder_name:
        result.update(verdict='FAIL', reason='empty_folder_name')
        result['actions'].append('标题清洗后为空，无法生成书名目录；请修改 设定.md 的标题。')
        return result
    placeholder_probe = folder_name.strip('【】[]<>＜＞《》「」『』“”\"\'`* ')
    if folder_name in _PLACEHOLDER_TITLES or placeholder_probe in _PLACEHOLDER_TITLES:
        result.update(verdict='FAIL', reason='placeholder_title')
        result['actions'].append(f'标题「{folder_name}」仍是模板/占位值，不能作为正式交付目录名；请改为真实小说名。')
        return result
    reserved_stem = folder_name.split('.', 1)[0].upper()
    if reserved_stem in _RESERVED_WINDOWS_NAMES:
        result.update(verdict='FAIL', reason='reserved_folder_name')
        result['actions'].append(f'标题「{folder_name}」是 Windows 保留名，不能作为交付目录名；请修改标题。')
        return result
    if len(folder_name.encode('utf-8')) > MAX_DIR_NAME_BYTES:
        result.update(verdict='FAIL', reason='folder_name_too_long')
        result['actions'].append(
            f'标题目录名超过 {MAX_DIR_NAME_BYTES} 字节，不能安全落盘；请缩短 设定.md 标题。'
        )
        return result
    return result


def build_delivery_naming_status(delivery: Path) -> Dict[str, Any]:
    """返回当前交付目录与书名目录的匹配状态，不产生副作用。"""
    delivery = Path(delivery).expanduser().resolve()
    title = extract_title_from_setting(delivery)
    current = delivery.name
    if not title:
        return {
            'verdict': 'WARN',
            'status': 'NO_TITLE',
            'title': None,
            'folder_name': None,
            'current_folder_name': current,
            'expected_path': None,
            'matches': False,
            'actions': ['无法从 设定.md 提取「标题」，正式交付前不能定稿为书名目录。'],
        }

    sanitized = sanitize_title_for_dir(title)
    folder_name = sanitized.get('folder_name')
    expected = delivery.parent / folder_name if folder_name else None
    matches = bool(folder_name and current == folder_name)
    status = 'MATCH' if matches else 'PENDING_RENAME'
    verdict = 'PASS' if sanitized.get('verdict') == 'PASS' else 'FAIL'
    actions = list(sanitized.get('actions') or [])
    if sanitized.get('verdict') == 'PASS' and not matches:
        actions.append(f'正式交付时目录将从「{current}」定稿为书名目录「{folder_name}」。')

    return {
        'verdict': verdict,
        'status': status if verdict == 'PASS' else 'INVALID_TITLE',
        'title': title,
        'folder_name': folder_name,
        'current_folder_name': current,
        'expected_path': str(expected) if expected else None,
        'matches': matches,
        'sanitized': bool(sanitized.get('sanitized')),
        'actions': actions,
        'reason': sanitized.get('reason'),
    }


def finalize_delivery_dir_name(delivery: Path, apply: bool = True) -> Dict[str, Any]:
    """将交付目录定稿为同级书名目录；不覆盖、不合并、不自动加序号。"""
    delivery = Path(delivery).expanduser().resolve()
    status = build_delivery_naming_status(delivery)
    result: Dict[str, Any] = dict(status)
    result.update({
        'from': str(delivery),
        'to': status.get('expected_path'),
        'renamed': False,
        'applied': bool(apply),
    })

    if status.get('verdict') != 'PASS':
        result['verdict'] = 'FAIL'
        return result
    if status.get('matches'):
        result['verdict'] = 'PASS'
        result['status'] = 'MATCH'
        result['renamed'] = False
        return result
    if not apply:
        result['verdict'] = 'PASS'
        result['status'] = 'PENDING_RENAME'
        return result

    target = Path(str(status.get('expected_path')))
    lock_dir = target.parent / f'.{target.name}.delivery-naming.lock'
    try:
        lock_dir.mkdir()
    except FileExistsError:
        result['verdict'] = 'FAIL'
        result['status'] = 'TARGET_LOCKED'
        result['reason'] = 'target_locked'
        result['actions'] = list(result.get('actions') or [])
        result['actions'].append(f'目标书名目录正在被其他终检进程定稿：{target}；请稍后重跑 final_gate --strict。')
        return result
    except Exception as exc:
        result['verdict'] = 'FAIL'
        result['status'] = 'LOCK_FAILED'
        result['reason'] = 'lock_failed'
        result['actions'] = list(result.get('actions') or [])
        result['actions'].append(f'交付目录命名锁创建失败：{exc}')
        return result

    try:
        target_is_current = False
        try:
            target_is_current = target.exists() and not target.is_symlink() and target.samefile(delivery)
        except Exception:
            target_is_current = False

        if (target.exists() or target.is_symlink()) and not target_is_current:
            result['verdict'] = 'FAIL'
            result['status'] = 'TARGET_EXISTS'
            result['reason'] = 'target_exists'
            result['actions'] = list(result.get('actions') or [])
            result['actions'].append(
                f'目标书名目录已存在：{target}。为保证最终产物文件夹名等于小说名，'
                '不自动覆盖、不合并、不加序号；请移动旧目录或修改小说标题后重跑 final_gate --strict。'
            )
            return result

        if target_is_current:
            tmp = target.parent / f'.{target.name}.delivery-naming-case-tmp'
            idx = 1
            while tmp.exists() or tmp.is_symlink():
                idx += 1
                tmp = target.parent / f'.{target.name}.delivery-naming-case-tmp-{idx}'
            delivery.rename(tmp)
            tmp.rename(target)
        else:
            delivery.rename(target)
    except Exception as exc:
        result['verdict'] = 'FAIL'
        result['status'] = 'RENAME_FAILED'
        result['reason'] = 'rename_failed'
        result['actions'] = list(result.get('actions') or [])
        result['actions'].append(f'交付目录重命名失败：{exc}')
        return result
    finally:
        try:
            lock_dir.rmdir()
        except Exception:
            pass

    result['verdict'] = 'PASS'
    result['status'] = 'RENAMED'
    result['renamed'] = True
    result['from'] = str(delivery)
    result['to'] = str(target)
    result['actions'] = [f'正式交付目录已定稿为书名目录：{target.name}']
    return result
