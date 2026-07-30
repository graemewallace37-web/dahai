# 总导航（INDEX）

> `super-fanqie-writer` 超级无敌番茄短篇小说写手 · 文件地图与路由表（**v2.10**）。  
> 主流程看 `SKILL.md`；本文件做导航与同步须知。  
> **主运行时 Grok Build**；六端全量同构不减配：`runtime-compat.md`。  
> 默认安装：`python3 scripts/install_skill.py` → `~/.grok/skills/super-fanqie-writer/`。

---

## 一、目录结构

```
super-fanqie-writer/
├─ SKILL.md                 # 主入口：写作流程 + 脚本说明 + 硬规则
├─ _meta.json               # 技能元信息
├─ scripts/                 # 复测脚本 + 共享模块（stdlib-only）
│  ├─ market_recommend.py   # ★ 扫榜推荐 + 锁定选题 ← v2.5
│  ├─ chaiku_retrieve.py / benchmark_discover.py # ★ 确定性资料库检索 + 主对标发现
│  ├─ final_gate.py         # ★ 终检一键（--strict，19 项 hard）
│  ├─ run_all_checks.py     # ★ 自用总验收（编译/契约/健康/版本/安装/测试/可选终检）
│  ├─ process_guard.py / delivery_check.py / quality_contract.py
│  ├─ format_check.py / dialogue_check.py / beat_density_check.py
│  ├─ chaiku_contract_check.py / plot_node_check.py / reversal_chain_check.py
│  ├─ villain_karma_check.py / style_anchor_check.py / expectation_check.py
│  ├─ platform_fit_check.py / intro_blurb_check.py / platform_score.py
│  ├─ check_all.py / section_check.py / review_check.py / opening_check.py / …
│  └─ utils_cjk.py
├─ references/              # 弹药库
│  ├─ market_scan_protocol.md # ★ 扫榜+一键成稿协议 ← v2.5
│  ├─ anti_lazy_hallucination.md # 反偷懒/反幻觉硬协议
│  ├─ runtime-compat.md     # 跨运行时安装/调用
│  ├─ 写作要求参考样本.md     # 权威写作要求模版（用户样本一～七）
│  ├─ writing_requirements.md # 模版执行手册（对齐样本 + skill 门禁）
│  ├─ chaiku_retrieval.md   # 资料库按需全局检索协议 + 引用清单模板
│  ├─ platform_rules.md     # 平台规则 + 实时榜单
│  ├─ casebook.md           # 拆文库/点众对标提炼的可复用技法
│  ├─ chaiku_index.md       # 拆文库 99 篇拆解索引（已内置随 skill 自用同步）
│  ├─ chaiku_频向路由表.md  # 检索入口：频向 → 篇目（非固定只读 2-3 篇）
│  ├─ chaiku/               # 99 篇完整拆解项目（拆文报告 + 写作手法/文风 + 情节节点 + 原文）
│  ├─ chaiku_pipeline.md    # 动态拆解管道（Stage定义+验收阈值）← v2.2 新增
│  ├─ chaiku_meta_schema.md # _meta.json schema 定义 ← v2.2 新增
│  ├─ review_rubric.md      # 多视角审查 Rubric（番茄/知乎/通用三档）← v2.2 新增
│  ├─ review_findings_schema.md # Findings Schema（S1-S4 + 9类category）← v2.2 新增
│  ├─ emotion_targets.md    # 情绪目标矩阵（6类情绪+反推方法）← v2.2 新增
│  ├─ hooks.md              # 钩子设计手册（章首7+章尾13+段落11）← v2.2 新增
│  ├─ reversal_toolkit.md   # 反转工具箱（7类反转+嵌套+误导+自检）← v2.2 新增
│  ├─ genre_styles/         # 11 题材风格包（世情/复仇/追妻/宅斗/总裁/悬疑/民俗/沙雕/甜宠/双男主/假千金团宠）← v2.2 新增，v2.3 增假千金团宠
│  ├─ dianzhong_开头拆解_代表作.md   # 点众代表作开头拆解
│  ├─ dianzhong_开头拆解_续篇.md     # 点众代表作开头拆解续篇
│  ├─ dianzhong_婚恋背叛线拆解.md    # 点众婚恋/亲密关系背叛线开头拆解
│  ├─ dianzhong_女频短篇.md          # 点众女频短篇
│  ├─ dianzhong_男频短篇.md          # 点众男频短篇
│  ├─ dianzhong_扫榜报告.md          # 点众短篇扫榜报告（题材热点/标题特征/风险阈值）
│  ├─ pacing_conflict.md    # 炸裂节奏/矛盾手册
│  ├─ audit_redline.md      # 过审红线明细
│  ├─ deai_methods.md       # 去 AI 化方法（7 Gate 体系）← v2.2 升级
│  ├─ 标签词表.md           # 番茄短故事可选标签池（5 维 100 词，逐个标注频向）
│  └─ INDEX.md              # 本文件
└─ assets/                  # 模板 + 样稿锚点 + 交付模板
   ├─ outline_template.md   # 9 节 + 7 开头骨架
   ├─ character_template.md # 人物卡模板
   ├─ cover_prompt_template.md  # 封面生图提示词模板（超写实/二次元两套骨架+负面词）
   ├─ delivery_template/    # 5 件套交付模板（设定.md/小节大纲.md/正文.md/标签.txt/过程检查点.md）
   └─ sample_*.md           # 11 篇同调性样稿（标题/开头/结尾切片，含 4 篇新题材原创示范）
```

---

## 二、题材 → 样稿路由表

| 频向（check_all 识别） | 读哪篇样稿（轻锚点） | 深锚点首选 chaiku（见 `chaiku_频向路由表.md`，共 99 篇内置） | 标题公式见 |
|---|---|---|---|
| 婚恋背叛 | sample_婚礼翻礼簿.md, sample_退婚翻账册.md, sample_婚礼退婚冷静抽身.md | 妻子的第二个手机 / 从此不再为他点灯 / 喜新厌旧要离婚 | platform_rules §三 |
| 重生复仇 | sample_高铁重生撕绿茶.md | 废缎带与旧银链 / 重回高考路上 / 哥哥说他重生了 | platform_rules §三 |
| 男频做局 | sample_一车烂菜做局反杀.md | 拾金不昧后污蔑我偷钱的贫困生悔疯了 / 兄弟入赘双胞胎白富美 | platform_rules §三 |
| 女频余韵 | sample_大婚当街退婚.md | 合租弟弟战袍 / 看上支教老师 / 强制爱霸总失忆后要和我离婚 | platform_rules §三 |
| 亲密圈合谋 | sample_亲密圈合谋流量背叛.md | 舍友骑坏豪车 / 闺蜜家拆迁借老公领证 / 游泳馆后怀孕 | platform_rules §九 |
| 身份错位整蛊 | sample_身份错位婚礼整蛊.md | 未婚妻被保姆偷换 / 高考顶替军校 / 婚后夫君女子身 | platform_rules §九 |
| 金手指爽文 | sample_弹幕反杀绿茶.md | 弹幕上岸路反杀 / 弹幕青梅自作自受 / 读心贵妃 | platform_rules §九 |
| 假千金团宠 | sample_假千金团宠反杀.md | 八个大佬舅舅团宠 / 护姐狂人 / 社畜变千金 | platform_rules §九 |
| 双男主 | sample_双男主白眼狼反水.md（风格包另见 `genre_styles/双男主.md`） | 白月光与白眼狼 / 自己的老婆自己养 / 太监小哑奴 | platform_rules §九 |

> 轻锚点 5 分钟对标语气；深锚点写稿前必读 `拆文报告.md` 开头分析 + `写作手法.md`/`文风.md` 句式节奏，内化爆款技法（见 SKILL.md §3.1 第 1 步）。

---

## 三、一键自用验收与成稿终检

```bash
PY=python3   # 或你的 python3 绝对路径
ROOT=/path/to/super-fanqie-writer
SK=$ROOT/scripts

# 开发源 / 自用同步树总验收
$PY $SK/run_all_checks.py --root "$ROOT" --json --strict

# 成稿目录正式终检：只有 overall=PASS 且 deliverable=true 才可交付
$PY $SK/final_gate.py --delivery ./交付目录 --skill-root "$ROOT" --json --strict

# 旧式单稿复测仍可用于快速定位频向和基础问题
$PY $SK/check_all.py 成稿.txt --min 8000 --max 30000

# 常用单脚本
$PY $SK/format_check.py --delivery ./交付目录 --skill-root "$ROOT" --json --strict
$PY $SK/dialogue_check.py --delivery ./交付目录 --skill-root "$ROOT" --json --strict
$PY $SK/beat_density_check.py --delivery ./交付目录 --skill-root "$ROOT" --json --strict
$PY $SK/chaiku_contract_check.py --delivery ./交付目录 --skill-root "$ROOT" --json --strict
$PY $SK/plot_node_check.py --delivery ./交付目录 --skill-root "$ROOT" --json --strict
$PY $SK/reversal_chain_check.py --delivery ./交付目录 --skill-root "$ROOT" --json --strict
$PY $SK/platform_score.py --delivery ./交付目录 --skill-root "$ROOT" --json --strict
$PY $SK/delivery_check.py ./交付目录/                              # 5 件套交付校验（含过程检查点）
```

> 区间：全文默认 8000-30000；节级默认 800-1400（含标点口径）。写稿前必读 `writing_requirements.md` + `chaiku_retrieval.md`。v2.10 仍只要求 5 件套，质量报告写入既有 `质量终检报告.json/md`。

---

## 四、词表同步须知（改了一处要同步）

以下词表在 `scripts/check_all.py` 里**集中定义**，改了要同步，否则频向/标题判定会漂移：

1. **`TONE_KEYWORDS`**：频向识别关键词。加新题材频向时，在这里加 key + 关键词列表，
   并在 `TONE_SAMPLE` 挂样稿、在 `TONE_TITLE_TEMPLATES` 写公式。
2. **`TONE_SAMPLE`**：频向 → assets 样稿文件名映射。
3. **`TONE_TITLE_TEMPLATES`**：频向 → 标题公式 + 真实书名范例（也是 check_all 行动清单输出）。
4. **`title_check.py` 的 `PERP` / `EXTREME` / `REVERSE`**：标题三要素词表。
   加新题材标题套路时同步（如「新娘/新郎/新妇」已补；退婚类靠 `IMPLICIT_PERP` 隐含施害者）。
5. **`audit_check.py` 的 `HARD` / `SOFT`**：过审红线词表。改了要同步 `audit_redline.md`。
6. **`references/标签词表.md`**：番茄短故事可选标签池（5 维 100 词，逐个标注频向）。由 `label_check.py` / `label_recommend.py` 解析。加新标签时同步此处。
7. **`cover_prompt.py` 的 `ANIME_KEYWORDS` / `NEGATIVE_PROMPT`**：封面风格关键词（重生/穿越/系统/无限流/二次元/异世界）和负面词。负面词对齐 `audit_redline.md`，改了要同步。
8. **`delivery_check.py` 的 `REQUIRED_FILES` / `SETTING_FIELDS`**：5 件套文件名（含 `过程检查点.md`）和设定字段（标题/类型/一句话梗概/主要人物）。改了要同步 `assets/delivery_template/`。

> 改完跑一遍 `check_all.py` 对 11 篇样稿确认不误杀，跑 `delivery_check.py` 对 `assets/delivery_template/` 确认 PASS。

---

## 五、实时榜单刷新

`platform_rules.md` §十一 信号有效期 7-14 天。过期按 §十重扫番茄/点众热榜，更新 §十一 与 §三 公式。
