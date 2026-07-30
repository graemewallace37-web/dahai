# 跨运行时兼容说明（runtime-compat）

> **主目标运行时：Grok Build**。  
> **全能力同构适配（不减配）**：**OpenCode** · **Claude Code** · **QoderWork** · **WorkBuddy** · **Codex**（及通用 Agent）。  
> 本 skill **无多 agent 强制依赖**：创作在主会话 LLM 完成；确定性能力全在 `scripts/*.py`（stdlib-only）。  
> **不减配铁律**：任意运行时必须复制完整目录（`SKILL.md` + `scripts/` + `references/` 含 `chaiku/` + `assets/`），禁止只拷 SKILL.md。  
> 构建 / manifest / ZIP 仅用于**本地安装验收**、**自用多端同步**与**完整性防漂移**。

---

## 一、兼容原则（所有运行时相同）

1. **入口统一**：目录内 `SKILL.md`（frontmatter `name` / `description` 触发发现）。  
2. **`name` 规范**：`super-fanqie-writer`（小写+连字符，兼容 QoderWork / agentskills）；中文展示名在正文与 `description_zh`。  
3. **脚本自定位**：`scripts/*.py` 用 `os.path.dirname(__file__)` 找同包 `references/`、`assets/`，**不依赖 cwd**。  
4. **命令路径**：  
   - 优先：`python3 <skill根>/scripts/xxx.py ...`  
   - Claude Code 可用 `{SKILL_DIR}`（运行时替换）  
   - Grok / QoderWork / WorkBuddy / Codex / OpenCode **通常不**替换 `{SKILL_DIR}` → 用安装绝对路径或 skill 根  
5. **资料库内置**：`references/chaiku/` 随 skill 打包（约 99 篇），安装后离线可用。  
6. **依赖**：仅 **Python 3.8+**（无 pip 依赖）。  
7. **权限**：合并 `permissions-example.json`（或各端权限示例）减少弹窗。

---

## 二、安装路径（完整 `super-fanqie-writer/` 目录）

| 运行时 | 用户级（推荐） | 项目级 | 入口 |
|---|---|---|---|
| **Grok Build（主）** | `~/.grok/skills/super-fanqie-writer/` | `<repo>/.grok/skills/` 或 `.agents/skills/` | `SKILL.md` |
| **OpenCode** | `~/.config/opencode/skills/super-fanqie-writer/`（备选 `~/.opencode/skills/`） | `<repo>/skills/super-fanqie-writer/` | 同上 |
| **Claude Code** | `~/.claude/skills/super-fanqie-writer/` | `<repo>/.claude/skills/super-fanqie-writer/` | 同上 |
| **QoderWork** | `~/.qoderwork/skills/super-fanqie-writer/` | `<workspace>/.qoderwork/skills/`；VM：`/root/.qoderwork/skills/` | 同上 |
| **WorkBuddy** | `~/.workbuddy/skills/super-fanqie-writer/` | `<workspace>/.workbuddy/skills/` | 同上 |
| **Codex** | `~/.codex/skills/super-fanqie-writer/` | `<repo>/.codex/skills/` | 同上 |
| **通用** | `~/.agents/skills/super-fanqie-writer/` | 工作区旁挂 | + `AGENTS.snippet.md` |

```bash
# 默认 = Grok Build
python3 scripts/install_skill.py
python3 scripts/install_skill.py --target grok

# 六端全量（同构）
python3 scripts/install_skill.py --target opencode
python3 scripts/install_skill.py --target claude        # 别名 claude-code
python3 scripts/install_skill.py --target qoderwork
python3 scripts/install_skill.py --target workbuddy
python3 scripts/install_skill.py --target codex
python3 scripts/install_skill.py --target all           # 一次装多端
# 覆盖：--force
```

**规则**：目标已存在默认 **SKIP**（禁静默覆盖）；须 `--force`。Grok 装完后建议新会话；QoderWork 一般实时扫盘。

---

## 三、各运行时调用

### 3.1 Grok Build（主）

- 路径：`~/.grok/skills/super-fanqie-writer/`  
- 触发：自然语言（写短篇/写番茄/写民俗怪谈/写重生复仇/过审/去 AI）或 `/super-fanqie-writer`  
- 亦扫描 `.agents/skills/`、项目 `.grok/skills/`  
- 复测：
  ```bash
  SK=~/.grok/skills/super-fanqie-writer
  python3 $SK/scripts/profile_resolver.py --genre 民俗 --platform generic --json
  python3 $SK/scripts/chaiku_retrieve.py --source builtin --tags 民俗,规则 --top 3 --json
  python3 $SK/scripts/final_gate.py --delivery ./交付 --skill-root $SK --json --strict
  ```

### 3.2 OpenCode

- 用户级：`~/.config/opencode/skills/super-fanqie-writer/`  
- 项目级（常见）：`<repo>/skills/super-fanqie-writer/`  
- 可把 `distribution/AGENTS.snippet.md` 合并进项目 `AGENTS.md`  
- 能力与 Grok 相同（全部门禁 + 99 篇库）

### 3.3 Claude Code

- `~/.claude/skills/super-fanqie-writer/`  
- 命令可用 `{SKILL_DIR}`：
  ```bash
  python3 {SKILL_DIR}/scripts/final_gate.py --delivery ./交付 --skill-root {SKILL_DIR} --json --strict
  ```
- 无强制 multi-agent；主线程即可完整使用。

### 3.4 QoderWork

- `~/.qoderwork/skills/super-fanqie-writer/`  
- `/` 列表或自然语言；`description_zh` 辅助中文触发  
- 无 `{SKILL_DIR}` 替换；用绝对 skill 根

### 3.5 WorkBuddy

- `~/.workbuddy/skills/super-fanqie-writer/`  
- 自然语言触发；脚本路径用安装绝对路径

### 3.6 Codex

- `~/.codex/skills/super-fanqie-writer/`  
- 建议 `AGENTS.md` 合并 `AGENTS.snippet.md`；信任配置层后新会话

### 3.7 通用

- 工作区旁挂完整目录，按 `SKILL.md` 执行；`python3 <根>/scripts/...`

---

## 四、能力完整性对照（不减配）

| 能力 | Grok | OpenCode | Claude | QoderWork | WorkBuddy | Codex | 通用 |
|---|---|---|---|---|---|---|---|
| SKILL 流程编排 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 扫榜 + market_recommend | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 99 篇 chaiku | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| chaiku_retrieve 绑定 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| plan 硬对齐 + progress_cli | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 节 800–1400 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| final_gate strict 质量链 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| deai / flavor / degeneration | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| paywall / evidence / reversal / emotion / platform_score | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| prose_rhythm_check / compression_check | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| benchmark_discover / quality_contract / name_style_check | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| install_verify / version_check / health_check | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 质量终检报告落盘 + repair_plan 改稿顺序 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 多 agent 派生 | 不需要 | 不需要 | 不需要 | 不需要 | 不需要 | 不需要 | 不需要 |

> 只装了 SKILL.md = **安装残缺**，须重装完整目录。

---

## 五、命令模板

```bash
# A：Claude Code
python3 {SKILL_DIR}/scripts/profile_resolver.py --genre <当次题材> --platform <目标平台> --json
python3 {SKILL_DIR}/scripts/final_gate.py --delivery ./交付 --skill-root {SKILL_DIR} --json --strict

# B：Grok / 其它已装用户目录
SK=~/.grok/skills/super-fanqie-writer   # 或 ~/.qoderwork/... / ~/.workbuddy/... 等
TAGS="${TAGS:-民俗,规则}"
python3 $SK/scripts/market_recommend.py --fallback --out 市场扫榜推荐.md --json
python3 $SK/scripts/chaiku_retrieve.py --source builtin --tags "$TAGS" --top 8 --json
python3 $SK/scripts/final_gate.py --delivery ./交付 --skill-root $SK --json --strict

# C：开发源
python3 scripts/final_gate.py --delivery ./交付 --skill-root . --json --strict
```

---

## 六、权限与各端 README

根 `permissions-example.json` 覆盖六端路径。  
按端权限示例：`distribution/permissions-example.grok.json`、`.workbuddy.json`、`.qoderwork.json`。

| 端 | 自用安装说明 |
|---|---|
| Grok（主） | `README.md`（源：`distribution/README.grok.md`） |
| OpenCode | `README.opencode.md` |
| Claude Code | `README.claude.md` |
| Codex | `README.codex.md` |
| QoderWork | `README.qoderwork.md` |
| WorkBuddy | `README.workbuddy.md` |

---

## 七、验证安装

```bash
SK=~/.grok/skills/super-fanqie-writer   # 主
# SK=~/.config/opencode/skills/super-fanqie-writer
# SK=~/.claude/skills/super-fanqie-writer
# SK=~/.qoderwork/skills/super-fanqie-writer
# SK=~/.workbuddy/skills/super-fanqie-writer
# SK=~/.codex/skills/super-fanqie-writer

test -f "$SK/SKILL.md" && test -d "$SK/references/chaiku" && test -f "$SK/scripts/final_gate.py"
grep -E '^name: super-fanqie-writer' "$SK/SKILL.md"
python3 "$SK/scripts/profile_resolver.py" --genre 民俗 --platform generic --json
python3 "$SK/scripts/chaiku_retrieve.py" --source builtin --tags 民俗,规则 --top 3 --json
python3 "$SK/scripts/final_gate.py" --help
```

期望：chaiku 非空（约 99 篇）；`--help` 正常；无本机绝对路径残留。
