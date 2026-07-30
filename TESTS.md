# super-fanqie-writer 测试套件（v2.10）

> v2.10：全能短篇定位 + 题材自适应审核 + 12 项质量增强合流（profile-aware hard/soft/advisory + run_all_checks）· Grok Build 主 · 六端全量不减配。  
> 开发源：`python3 -m unittest discover -s tests`  
> 自用多端完整性验收包不含 `tests/`；构建 / manifest / ZIP 仅服务**本地安装验收**、**自用多端同步**与**完整性防漂移**。

## 覆盖要点

| 模块 | 关键断言 |
|---|---|
| profile_resolver / audit_profiles | 默认 `generic_short`；显式 profile/genre/platform 覆盖；婚恋 + 知乎不误升世情 hard gate；明确世情证据流仍进入 `social_evidence_miniapp` |
| market_recommend | fallback 排名、from-json、select 落盘选题与体量计划、市场信号 TTL / 过期 / 离线非实时；候选项携带 genre / audit_profile / plan |
| process_guard | 过程门禁、节连续、plan 章数/CJK 对齐、progress 只读连续性、伏笔 open/closed、复读频率；本地对标 `abs_path` 与摘录核验全题材 hard |
| final_gate | `--strict` 按 `audit_profile` 执行 hard / soft / advisory；`deliverable`；质量终检报告落盘；黄金夹具 PASS；改稿顺序写入报告 |
| delivery_check | 5 件套与 plan 节数一致；目标平台 / 审核画像 / 付费点字段契约；非付费点 profile 不因缺付费点误阻断 |
| deai_check / flavor_check / degeneration_check | 去 AI、真人网文味、退化指纹 |
| prose_rhythm_check / compression_check | 正文节奏、电报体、提纲腔 hard 检查；过度压缩 advisory |
| format_check / dialogue_check / beat_density_check | 正文格式、对白底线、爽点 / 虐点 / 情绪 beat 密度门禁；题材画像可调整提示强度 |
| chaiku_contract_check / plot_node_check / reversal_chain_check | A 主对标契约、节点密度、多层反转因果链门禁；内置 / 本地样本 selected_names 绑定不可绕过 |
| review_check / opening_check | 多视角 + 平台 / 题材 rubric；开头强度、opening_type、导语门面与零无效环境；generic 不强制世情证据媒介 |
| paywall_check / evidence_ladder_check / reversal_integrity_check / emotion_curve_check | profile-aware：`social_evidence_miniapp` 保留付费点、证据阶梯、公开反杀、羞辱→反击→释放；`generic_short` 改为关键锚点、承诺兑现与张力升级 |
| platform_score / repair_plan | 100 分平台可投评分卡；分项 hardness 跟随 `audit_context`；advisory 不改 blockers；strict FAIL 后文件级改稿闭环 |
| title_check | 跳过 `###`；优先「标题：」；按题材识别标题钩子，不把世情公式当默认唯一解 |
| benchmark_discover / chaiku_retrieve / progress_cli | 主对标发现、检索绑定、进度状态；默认多样性重排，`--no-diversity` 保留旧排序；支持 `--source builtin/local` |
| quality_contract / name_style_check | strict 质量链、profile 配置、5 件套、WARN 不可交付、slug/name/manifest 与自用口径护栏 |
| install_skill / install_verify / version_check | 默认 grok、六端 all、别名、安装后验收、版本单源一致 |
| build_distribution / health_check / run_all_checks | 版本 2.10、runtime grok-build、package-manifest、六端 README、排除 tests/、stdlib-only、profile_resolver / audit_profiles、自用总验收防漂移 |
| e2e_golden_delivery | 真实 5 件套黄金样本；世情证据流能力保留；generic 非世情样本不被付费点/证据清算误杀；破坏样本负测 |

## strict 质量链全集

`final_gate --strict` 会记录完整质量链，但是否 hard 由当前 `audit_profile` 决定：

- `process_guard`
- `delivery_check`
- `deai_check`
- `flavor_check`
- `degeneration_check`
- `prose_rhythm_check`
- `format_check`
- `dialogue_check`
- `beat_density_check`
- `chaiku_contract_check`
- `plot_node_check`
- `reversal_chain_check`
- `review_check`
- `opening_check`
- `paywall_check`
- `evidence_ladder_check`
- `reversal_integrity_check`
- `emotion_curve_check`
- `platform_score`

`generic_short` 下，世情证据流专属项可降级为 soft / advisory；`social_evidence_miniapp` 下，上述专属项继续按旧高标准 hard 执行。
