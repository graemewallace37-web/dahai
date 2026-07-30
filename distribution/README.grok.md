# 超级无敌番茄短篇小说写手 v2.10（Grok Build 主 · 六端全量）

全能短篇写作与题材自适应审核 skill。「写一篇」先扫近一周热门短篇类型，用户选定并确认内置 / 本地对标来源后一气呵成交付；99 篇内置资料库；**profile_resolver + market_recommend + benchmark_discover + chaiku_retrieve + final_gate --strict**。strict 覆盖完整质量链，实际 hard / soft / advisory 由当前 `audit_profile` 决定：默认 `generic_short` 严查结构、字数、格式、去 AI、节奏与引用真实性；`social_evidence_miniapp` 保留世情证据流的强开头、付费点、证据阶梯、公开反杀、书面清算和情绪曲线高标准。

> 自用定位：该树用于本地安装验收、自用多端同步与完整性防漂移。

**主运行时：Grok Build**。同一完整目录全能力适配：

| 运行时 | 安装 |
|---|---|
| **Grok Build** | `~/.grok/skills/super-fanqie-writer/` |
| OpenCode | `~/.config/opencode/skills/` 或项目 `skills/` |
| Claude Code | `~/.claude/skills/` |
| QoderWork | `~/.qoderwork/skills/` |
| WorkBuddy | `~/.workbuddy/skills/` |
| Codex | `~/.codex/skills/` |

**不减配**：须整夹复制（`scripts/` + `references/chaiku/` + `assets/`），禁止只拷 `SKILL.md`。

## Grok Build 安装

```bash
python3 scripts/install_skill.py                # 默认 grok
python3 scripts/install_skill.py --target grok --force
```

或手动：完整 `super-fanqie-writer/` → `~/.grok/skills/super-fanqie-writer/`，确认入口 `SKILL.md`，新开会话。

## 六端一键

```bash
python3 scripts/install_skill.py --target all
# 或单端：opencode | claude | qoderwork | workbuddy | codex
```

## 依赖

- **Python 3.8+**（stdlib-only）

## 自检

```bash
SK=~/.grok/skills/super-fanqie-writer
TAGS="${TAGS:-民俗,规则}"
python3 $SK/scripts/profile_resolver.py --genre "$TAGS" --platform generic --json
python3 $SK/scripts/market_recommend.py --fallback --out 市场扫榜推荐.md --json
python3 $SK/scripts/benchmark_discover.py --skill-root "$SK" --tags "$TAGS" --top 8 --json
python3 $SK/scripts/chaiku_retrieve.py --source builtin --tags "$TAGS" --top 3 --json
python3 $SK/scripts/final_gate.py --delivery ./交付目录 \
  --skill-root "$SK" --json --strict
python3 $SK/scripts/quality_contract.py --root "$SK" --json --strict
python3 $SK/scripts/name_style_check.py --root "$SK" --json --strict
python3 $SK/scripts/run_all_checks.py --root "$SK" --json --strict
# 仅 overall=PASS 且 deliverable=true 可交付；profile 不适用项不会被误当全局世情 hard gate
```

## 正式交付目录

写作阶段可继续使用 `./交付` / `./交付目录` 作为临时目录；`设定.md` 必须写真实 `标题：...`。`final_gate --strict` 在 `overall=PASS` 且 `deliverable=true` 后，会把临时目录定稿为同级**书名目录**。最终汇报、后续打开与归档路径必须以 final_gate 输出 JSON 的 `delivery` 字段为准；同级已有同名书名目录时不覆盖、不合并、不自动加序号。

触发：「写短篇」「写篇番茄」「写民俗怪谈」「写重生复仇」「写双男主」「过审」「/super-fanqie-writer」。

各端专页：

| 端 | 文件 |
|---|---|
| OpenCode | `README.opencode.md` |
| Claude Code | `README.claude.md` |
| Codex | `README.codex.md` |
| QoderWork | `README.qoderwork.md` |
| WorkBuddy | `README.workbuddy.md` |

总表：`references/runtime-compat.md`。

## 完整性校验

```bash
shasum -a 256 -c 超级无敌番茄短篇小说写手-v2.10-GrokBuild全端版.zip.sha256
```

授权见 `LICENSE`。
