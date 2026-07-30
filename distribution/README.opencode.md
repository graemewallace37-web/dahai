# 超级无敌番茄短篇小说写手 v2.10（OpenCode 安装说明）

> 主运行时为 **Grok Build**；本文件说明 OpenCode 全量安装。能力与 Grok **同构、不减配**。用于本地安装验收、自用多端同步与完整性防漂移。

## OpenCode 安装

```bash
# 用户级（默认路径）
python3 scripts/install_skill.py --target opencode
python3 scripts/install_skill.py --target opencode --force
```

→ `~/.config/opencode/skills/super-fanqie-writer/`  
（主路径不可写时安装器回退 `~/.opencode/skills/`）

**项目级（常见，便于进仓共享）**：

```bash
mkdir -p skills
cp -R /path/to/super-fanqie-writer skills/super-fanqie-writer
# 或从开发源：
# rsync -a --exclude '__pycache__' ./ 超级无敌番茄短篇小说写手/ skills/super-fanqie-writer/
```

须含完整 `SKILL.md` + `scripts/` + `references/chaiku/` + `assets/`。

可将 `AGENTS.snippet.md` 合并进项目 `AGENTS.md` 强化路由。

## 正式交付目录

写作阶段可继续使用 `./交付` / `./交付目录` 作为临时目录；`设定.md` 必须写真实 `标题：...`。`final_gate --strict` 在 `overall=PASS` 且 `deliverable=true` 后，会把临时目录定稿为同级**书名目录**。最终汇报、后续打开与归档路径必须以 final_gate 输出 JSON 的 `delivery` 字段为准；同级已有同名书名目录时不覆盖、不合并、不自动加序号。

## 自检

```bash
SK=~/.config/opencode/skills/super-fanqie-writer
# 项目级：SK=skills/super-fanqie-writer
TAGS="${TAGS:-民俗,规则}"
python3 $SK/scripts/profile_resolver.py --genre "$TAGS" --platform generic --json
python3 $SK/scripts/chaiku_retrieve.py --source builtin --tags "$TAGS" --top 3 --json
python3 $SK/scripts/final_gate.py --delivery ./交付 --skill-root "$SK" --json --strict
python3 $SK/scripts/quality_contract.py --root "$SK" --json --strict
python3 $SK/scripts/name_style_check.py --root "$SK" --json --strict
```

总表：`references/runtime-compat.md`。主端：`README.md`。
