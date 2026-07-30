# 超级无敌番茄短篇小说写手 v2.10（Claude Code 安装说明）

> 主运行时为 **Grok Build**；本文件说明 Claude Code 全量安装。能力与 Grok **同构、不减配**。用于本地安装验收、自用多端同步与完整性防漂移。

## Claude Code 安装

```bash
python3 scripts/install_skill.py --target claude
# 别名：--target claude-code
python3 scripts/install_skill.py --target claude --force
```

→ `~/.claude/skills/super-fanqie-writer/`

项目级：`<repo>/.claude/skills/super-fanqie-writer/`（整夹复制）。

## 调用

自然语言触发，或在命令中使用 Claude 的 skill 目录占位：

```bash
python3 {SKILL_DIR}/scripts/final_gate.py \
  --delivery ./交付 --skill-root {SKILL_DIR} --json --strict
```

无强制 multi-agent；主线程即可跑完整流水线。

## 正式交付目录

写作阶段可继续使用 `./交付` / `./交付目录` 作为临时目录；`设定.md` 必须写真实 `标题：...`。`final_gate --strict` 在 `overall=PASS` 且 `deliverable=true` 后，会把临时目录定稿为同级**书名目录**。最终汇报、后续打开与归档路径必须以 final_gate 输出 JSON 的 `delivery` 字段为准；同级已有同名书名目录时不覆盖、不合并、不自动加序号。

## 自检

```bash
SK=~/.claude/skills/super-fanqie-writer
test -f "$SK/SKILL.md" && test -d "$SK/references/chaiku"
python3 $SK/scripts/profile_resolver.py --genre 民俗 --platform generic --json
python3 $SK/scripts/final_gate.py --help
python3 $SK/scripts/quality_contract.py --root "$SK" --json --strict
python3 $SK/scripts/name_style_check.py --root "$SK" --json --strict
```

总表：`references/runtime-compat.md`。主端：`README.md`。
