#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""封面生图提示词生成 —— 按正文关键词选择风格，输出完整生图 prompt。

风格判断：
  - 二次元：正文命中 ANIME_KEYWORDS 任一关键词（重生/穿越/系统/无限流/二次元/异世界）
  - 超写实：其他情况（默认）

输出字段：
  - style: '二次元' | '超写实'
  - style_reason: 风格选择原因
  - prompt: 完整生图提示词（画面描述 + 文字排版）
  - text_layout: 文字排版说明（markdown 块）
  - author: 作者署名
  - negative_prompt: 通用负面词（硬编码，对齐 audit_redline）

用法：
  python3 cover_prompt.py 成稿.txt --author "王王的大海" --json
  python3 cover_prompt.py 成稿.txt --style anime --json
  python3 cover_prompt.py 成稿.txt --title "自定义标题" --author "作者名" --json
"""
import sys
import os
import re
import json
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))

# 二次元风格关键词（命中任一 → 二次元）
ANIME_KEYWORDS = ['重生', '穿越', '系统', '无限流', '二次元', '异世界']

# 通用负面词（硬编码，对齐 audit_redline）
NEGATIVE_PROMPT = (
    '面部崩坏，五官畸形，手指异常，多余肢体，画面模糊，'
    '水印，乱码文字，低画质，油腻质感，比例失调，杂物乱入，低俗暴露'
)

# 超写实骨架
REALISTIC_PROMPT = (
    '3:4 竖版，超写实人像，8k 超清，电影级光影，都市现实情感封面。'
    '画面上半部分是 30 岁气质女性半身特写，黑长微卷发，冷白皮肤，'
    '眼神复杂，有愧疚也有决绝，身穿黑色连衣裙或白色衬衫，'
    '站在昏暗卧室门口，身后床铺与暖黄台灯被虚化，'
    '画面中隐约出现另一道男性背影轮廓，但不露脸。'
    '女主手中握着手机，屏幕微亮，'
    '整体氛围像背叛被发现前的安静瞬间，明暗对比强，现实感强。'
)

REALISTIC_LAYOUT = (
    '主标题（画面下半部核心）：{title}\n'
    '  样式：金红渐变粗体艺术字，带橙红色外发光 + 黑色粗描边，'
    '分两行居中，字号大且醒目。\n'
    '作者名（画面右下角）：{author} 著\n'
    '  样式：白色小号宋体，低调规整。'
)

# 二次元骨架
ANIME_PROMPT = (
    '3:4 竖版，2.5D 头身比例动漫人像，紫色渐变艺术字封面。'
    '画面上半部分是动漫风格女性角色半身像，大眼睛，精致五官，'
    '发色鲜艳（紫粉渐变），身穿带有幻想元素的服装，'
    '背景是异世界或都市奇幻场景，带有光效粒子和魔法元素，'
    '整体色调偏紫蓝系，画面精致细腻，有轻小说插画质感。'
    '角色表情带有故事感，可以是坚定、惊讶或沉思。'
)

ANIME_LAYOUT = (
    '主标题（画面下半部核心）：{title}\n'
    '  样式：紫色渐变艺术字，带白色描边和柔和发光效果，'
    '分两行居中，字号大且醒目，字体风格偏向二次元游戏 UI。\n'
    '作者名（画面右下角）：{author} 著\n'
    '  样式：白色小号圆体，低调规整。'
)


def select_style(text):
    """根据正文关键词选择封面风格。

    Args:
        text: 正文文本。

    Returns:
        tuple: (style, reason)
            - style: '二次元' 或 '超写实'
            - reason: 风格选择原因字符串
    """
    for kw in ANIME_KEYWORDS:
        if kw in text:
            return '二次元', f'命中关键词：{kw}'
    return '超写实', '默认风格'


def extract_title(text, title_arg=None):
    """从正文首行或 --title 参数提取标题。

    跳过 ###N. 节标记行（剥离 ### 后为纯数字+可选点），不把节号当标题。

    Args:
        text: 正文文本。
        title_arg: --title 参数值（优先）。

    Returns:
        str: 标题文本，无可用标题时返回 '未命名'。
    """
    if title_arg:
        return title_arg
    for line in text.split('\n'):
        s = line.strip()
        if s:
            # 去掉 markdown 标题标记
            s = re.sub(r'^#+\s*', '', s)
            # 跳过节标记（###N. 形式，剥离后为纯数字+可选点）
            if re.match(r'^\d+\.?\s*$', s):
                continue
            return s
    return '未命名'


def generate_prompt(text, author, style=None, title=None):
    """生成完整封面生图提示词。

    Args:
        text: 正文文本。
        author: 作者名。
        style: 手动指定风格（'anime' 或 'realistic'），None 则自动判断。
        title: 手动指定标题，None 则从正文首行提取。

    Returns:
        dict: {style, style_reason, prompt, text_layout, author, negative_prompt}
    """
    # 风格判断
    if style == 'anime':
        chosen_style = '二次元'
        reason = '手动指定：anime'
    elif style == 'realistic':
        chosen_style = '超写实'
        reason = '手动指定：realistic'
    else:
        chosen_style, reason = select_style(text)

    # 标题提取
    title_text = extract_title(text, title)

    # 选择骨架
    if chosen_style == '二次元':
        prompt_body = ANIME_PROMPT
        layout_template = ANIME_LAYOUT
    else:
        prompt_body = REALISTIC_PROMPT
        layout_template = REALISTIC_LAYOUT

    # 填充占位符
    text_layout = layout_template.format(title=title_text, author=author)
    full_prompt = prompt_body + '\n\n' + text_layout

    return dict(
        style=chosen_style,
        style_reason=reason,
        prompt=full_prompt,
        text_layout=text_layout,
        author=author,
        title=title_text,
        negative_prompt=NEGATIVE_PROMPT,
    )


def load_template():
    """读取 cover_prompt_template.md，返回模板文本。

    Returns:
        str: 模板文件内容。文件不存在时返回空字符串。
    """
    template_path = os.path.join(HERE, '..', 'assets', 'cover_prompt_template.md')
    try:
        with open(template_path, encoding='utf-8', errors='ignore') as f:
            return f.read()
    except Exception:
        return ''


def main():
    ap = argparse.ArgumentParser(description='封面生图提示词生成')
    ap.add_argument('file', help='正文文件')
    ap.add_argument('--author', default='王王的大海', help='作者名（默认"王王的大海"）')
    ap.add_argument('--title', default=None, help='手动指定标题（默认从正文首行提取）')
    ap.add_argument('--style', choices=['anime', 'realistic'], default=None,
                    help='手动指定风格：anime(二次元) 或 realistic(超写实)')
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    args = ap.parse_args()

    try:
        with open(args.file, encoding='utf-8', errors='ignore') as f:
            text = f.read()
    except Exception as e:
        if args.json:
            print(json.dumps(dict(file=args.file, error=str(e)), ensure_ascii=False, indent=2))
        else:
            print(f'{args.file}\n  读取错误：{e}')
        return

    result = generate_prompt(text, args.author, args.style, args.title)
    result['file'] = args.file

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    print(f'风格：{result["style"]}（{result["style_reason"]}）')
    print(f'标题：{result["title"]}')
    print(f'作者：{result["author"]}')
    print()
    print('=== 生图提示词 ===')
    print(result['prompt'])
    print()
    print('=== 负面提示词 ===')
    print(result['negative_prompt'])


if __name__ == '__main__':
    main()
