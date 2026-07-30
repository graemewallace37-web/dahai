# 超级无敌番茄短篇小说写手 v2.10（QoderWork 安装说明）

> 主运行时为 **Grok Build**；本文件说明 QoderWork 全量安装。能力与 Grok 同构，**不减配**。用于本地安装验收、自用多端同步与完整性防漂移。

## QoderWork 安装

```bash
python3 scripts/install_skill.py --target qoderwork
python3 scripts/install_skill.py --target qoderwork --force
```

→ `~/.qoderwork/skills/super-fanqie-writer/`

项目级：`<工作区>/.qoderwork/skills/super-fanqie-writer/`  
VM：`/root/.qoderwork/skills/`（安装器在 home 不可写时回退）

也可：扩展 → 技能 → 安装 → 上传**完整目录**。

## 调用

自然语言（写短篇/写番茄/写民俗怪谈/写重生复仇/过审）或 `/` 选 `super-fanqie-writer`。

## 正式交付目录

写作阶段可继续使用 `./交付` / `./交付目录` 作为临时目录；`设定.md` 必须写真实 `标题：...`。`final_gate --strict` 在 `overall=PASS` 且 `deliverable=true` 后，会把临时目录定稿为同级**书名目录**。最终汇报、后续打开与归档路径必须以 final_gate 输出 JSON 的 `delivery` 字段为准；同级已有同名书名目录时不覆盖、不合并、不自动加序号。

## 自检

```bash
SK=~/.qoderwork/skills/super-fanqie-writer
test -f "$SK/SKILL.md" && test -d "$SK/references/chaiku"
grep -E '^name: super-fanqie-writer' "$SK/SKILL.md"
python3 $SK/scripts/profile_resolver.py --genre 民俗 --platform generic --json
python3 $SK/scripts/final_gate.py --help
python3 $SK/scripts/quality_contract.py --root "$SK" --json --strict
python3 $SK/scripts/name_style_check.py --root "$SK" --json --strict
```

权限示例：`permissions-example.qoderwork.json`。总表：`references/runtime-compat.md`。
