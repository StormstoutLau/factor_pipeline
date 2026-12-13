# 批次 Session：P-030 审计遗留修复（P-049）

---

id: p049-p030-audit-rework-SESSION
type: session
version: 1.7
status: draft
date: 2026-12-09
depends: [p030-ipca-dml-bayesian-research-AUDIT, p030-ipca-dml-bayesian-research-CHECKLIST]
upstream: null
---

> **批次**：P-030 审计遗留修复（5×P2 + 15×P3），来源 [P-030 AUDIT v1.1](../p030-ipca-dml-bayesian-research/AUDIT.md) §4 / §9。
> **档位**：**T1**（改动 `scripts/p030_ipca_bayes_research.py` + `tests/test_backtest/test_p030_ipca_bayes_research.py` + P-030 spec 文档；不接生产）。
> **判档依据**（SPEC_PROCESS 判档规则 1）：改动路径与 `{scripts/, tests/}` 交集非空 → T1。
> **裁剪理由**：只修审计已取证的问题；不扩研究范围、不改估计路径的数学契约（除 H-1 判据与 H-2 清洗外）、不补新方法、不升版本。
> **Spec 步骤**：Step 1-10；**全部完成（RESEARCH v1.1 / DESIGN v1.3 / IMPLEMENTATION v1.3 / CHECKLIST v1.2 accepted；78/78 通过；ADD 审计 5/5 档 A）**。
> **回退点**：`git checkout -- scripts/p030_ipca_bayes_research.py tests/test_backtest/test_p030_ipca_bayes_research.py spec/p030-ipca-dml-bayesian-research/`（P-049 文档目录删除即可）。

---

## 0. 决策流

| 步 | 动作 | 结论 | 证据出口 |
|---|---|---|---|
| 0 | 立项登记 | **已完成（2026-12-09）**：PROGRESS P-049（pending / P2） | `docs/PROGRESS.md` P-049 行 |
| 1 | 调研 | **已完成（2026-12-09）**：20 项逐项回源（行号 / 修复点 / 影响面）；Q-1 四情形探针——旧 EV 判据 12 格中 **4 格误报**（纯噪声 K=1、弱信号 K=1/2/3），角度判据 5° 在真退化 K=1/2 **漏报**（9.6°），**15° 阈值 11/12 正确**（安全边际 6.7×）；Q-1~Q-7 方案评估；U-1~U-5 | [RESEARCH.md](RESEARCH.md)（v1.0 draft） |
| 2 | 独立复核 | **已完成（2026-12-09）**：PASS_WITH_FIXES（0×P1/0×P2/5×P3，S2-F1~F5 已订正）→ RESEARCH v1.1 verified——20 项行号 20/20 准确；Q-1 定性结论 4/4 独立复现（EV 12/12 在容差内；角度不可逐位复现但分离稳健，安全边际 9.7×）；H-2 调用点订正 3→2；T030-9b 不受 H-13 方案 A 影响；DESIGN D5「winsor_z 对照」句并入 H-5 修复点 | RESEARCH §10 |
| 3-4 | 裁决 | **已完成（2026-12-09）**：Q-1~Q-7 全部方案 A（退化判据改子空间角度 15° / 收益极值 `MAX_ABS_RETURN=1.0` / 不做 `winsor_z` 臂 / 失败不写工件 / 列不匹配 exit 2 / 加法语义键 / 真实维度 smoke）；D1-D10 + INV-1~10 + T049-1~15；**Step 4 独立复核 PASS_WITH_FIXES（0×P1/2×P2/17×P3，S4-1~S4-19 已订正）** → DESIGN v1.1 verified（Step 8 一致性订正后 **v1.2**） | [DESIGN.md](DESIGN.md) §1 / §2 / §4 / §7 |
| 5-6 | 实施 + 复核 | **已完成（2026-12-09）**：IMPLEMENTATION v1.0（I-1~I-18 / D-1~D-8 / T049-1~15）；**Step 6 独立复核 PASS_WITH_FIXES（1×P1/4×P2/7×P3，S6-F1~F12 已订正）**——P1 = I-12 列校验须在 `reindex` 前；确定 T049-15 构造 37×300+3×312→300.9→301、T049-1 真退化 DGP → IMPLEMENTATION v1.1 verified | [IMPLEMENTATION.md](IMPLEMENTATION.md) §7.5 / §8 |
| 7-8 | 清单 + 一致性 | **已完成（2026-12-09）**：新建 CHECKLIST v1.0（V-1~V-78，八类）；20 项可追溯矩阵（H-1~H-16 / R-1~R-4 → 处置 → 落点 → 验收）；Step 8 一致性复核发现 S8-1~S8-6（D7 校验顺序仍为 P1 旧式 / D6 H-9 措辞 / DESIGN 尾部重复节 / SESSION 版本引用 / 变更记录缺行 / **H-2 设计披露缺落点**）→ 已订正，DESIGN v1.2 / IMPLEMENTATION v1.2 | [CHECKLIST.md](CHECKLIST.md) §1 / §2 |
| 9 | TDD | **已完成（2026-12-09）**：红 13 / 守护绿 2（8.58 s）→ I-1~I-18 + D-1~D-7 落地 → 定向 **30 passed**（T049 15 + T030 15，18.30 s）；ruff 三文件 All checks passed；脚本 974 行、新测试 381 行；全量 **2583 passed / 36 skipped / 1 failed**（1343.94 s；唯一失败 T396_9 `MemoryError` 环境瞬时，孤立复跑 1 passed / 78.05 s → **0 新增失败**） | [CHECKLIST.md](CHECKLIST.md) §2.1 |
| 10 | ADD 审计 | **已完成（2026-12-10）**：独立只读子代理（GLM-5.3-Flash，与实施方 DeepSeek 异构，RULE-5 成立）——**PASS_WITH_FIXES（质量门 5/5 档 A；0×P1/1×P2/3×P3）**：S10-1 converged 重置无测试钉住（补 T049-8 双 restart 变体，变异红→修复绿复验）/ S10-2~S10-4 文档卫生项；Iron Law 盲区 4 FAIL→订正后 PASS；**78/78 通过，验收通过** | [CHECKLIST.md](CHECKLIST.md) §9 / §9.1 |

---

## 1. 来源与 20 项处置矩阵（立项核心）

**来源纪律（SPEC_COMPLIANCE D-002）**：P-030 的 AUDIT 由异构基座（MiniMax-M4）执行且**只取证不修复**；本批为独立 REWORK 批次，由实施侧（DeepSeek-V4.1-Flash）修复，审计方不参与修复。复核时以 AUDIT v1.1 的编号（H-* / R-*）逐项对齐。

**修复类型**：A = 代码；B = 判据/设计裁决；C = 文档；D = 测试；E = 观察项登记（不可回溯修复）。

### 1.1 P2（5 项）

| # | 问题 | 类型 | 目标落点 | 验收 |
|---|---|---|---|---|
| H-1 | `ipca_degenerates_to_pca` 比较两种不可比 EV（无截距 `1−SSR/SST` vs 逐股去均值方差份额），且「真退化」与「无信号」不可辨识；EV 口径未定义、可为负 | **B** + C | `run` L802-L809（判定）；`explained_variance` L355-L366（口径注释）；DESIGN D2；IMPL §2 I-6 | Q-1 裁决 + T049-1/2 |
| H-2 | 收益极端值守卫缺失（P-028 有 `r.mask(r.abs()>1.0)`）；设计/实现未披露 | **A** + C | `prepare_panel` L232（`dropna()` 后）；DESIGN D5；IMPL §2 I-4 | Q-2 裁决 + T049-3 + before/after 计数 |
| H-3 | DESIGN D4/D8「月均股票 <300 → exit 3」在 `run` 不可达（`prepare_panel` 已按月 ≥300 过滤） | **A** | `run` L766-L771（删死代码或改表述）；T030-9 注释；CHECKLIST F-11/T-09 | T049-4 |
| H-4 | 贝叶斯臂用共线剔除后特征集（可 <6），与 DESIGN D3「P=6」不一致且未登记 | C | DESIGN D3；IMPL §6（派生需求表新增一行） | 文档比对 |
| H-5 | DESIGN D5 称 `winsor_rank_z`「沿 P-028 固定口径」，但 P-028 当前口径是 `winsor_z`；`winsor_z` 敏感性臂未实现 | C | DESIGN D5；IMPL §2 I-4 | Q-3 裁决 + 文档比对 |

### 1.2 P3（15 项）

| # | 问题 | 类型 | 目标落点 | 验收 |
|---|---|---|---|---|
| H-6 | `winsor_rank_z` 正常路径返回 `ndarray`（注解 `-> pd.Series`） | A | L197-L212（保留索引返回 Series） | T049-5 |
| H-7 | `check_collinearity` 的 `insufficient` 分支缺 `kept_features` | A | L283-L286 | T049-6 |
| H-8 | `_jsonable` 不处理 `np.bool_` | A | L619-L637 | T049-7 |
| H-9 | `als_ipca` 无 `converged` 字段 | A | L419-L426 | T049-8 |
| H-10 | `load_market` 仅 `reindex`，adj/amount 列名不匹配 → 全 NaN → exit 3 无根因 | A | L79-L105；`run` 错误捕获 | Q-5 裁决 + T049-9 |
| H-11 | 掩码口径 `date < list_date` 与 P-028 `build_eligible`（+365 天）差异未登记 | C | DESIGN D7；IMPL §2 I-3 | 文档比对 |
| H-12 | T030-10 性能证据与真实配置不匹配（72×600×6 / 60 迭代 vs 70×4000×10） | **D** + C | 测试 T030-10b；IMPL §4/§5 | Q-7 裁决 + T049-10 |
| H-13 | 失败路径（exit 2/3）JSON 无七顶层键，且覆盖同名 `--output-json` | A | `main` L875-L892 | Q-4 裁决 + T049-11 |
| H-14 | `available_windows` 在掩码后计算（post-mask），IMPL 未说明 | C | IMPL §3 | 文档比对 |
| H-15 | IMPL L16「DESIGN v1.2」（实为 v1.3）、L75 `resample("ME")`（实为 `pd.offsets.MonthEnd()`）；P-030 SESSION §4「877 行 + 14 例」 | C | IMPL L16/L75；SESSION L84 | 文档比对 |
| H-16 | TDD 红阶段未前置（已如实披露） | **E** | 登记为观察项，不回溯 | 文档登记 |
| R-1 | `render_markdown` 对 `l2_distance_to_ols` / `sign_stability` 直出 `nan`/`inf` | A | L686-L689（改用 `_fmt`） | T049-12 |
| R-2 | `monthly_nan_ratio` 实为「日度缺失率月均」，IMPL 写「逐月缺失率」 | A + C | `available_windows` L172-L194（加语义键）；IMPL §3 | Q-6 裁决 + T049-13 |
| R-3 | `--k-max` 无正数校验（0 / -2 → 空 `ipca` + exit 0） | A | `run` / `build_parser` | T049-14 |
| R-4 | `build_disclosure` 的 `n_stocks` 用 `int()` 截断 | A | `run` L841 | T049-15 |

### 1.3 统计

| 类型 | 项数 | 明细 |
|---|---|---|
| A 代码 | 12 | H-2 / H-3 / H-6 / H-7 / H-8 / H-9 / H-10 / H-13 / R-1 / R-2 / R-3 / R-4 |
| B 判据 | 2 | H-1（待 Q-1）/ H-2 的清洗口径（待 Q-2） |
| C 文档 | 10（含与 A/B 重叠者） | H-1 / H-2 / H-4 / H-5 / H-11 / H-12 / H-14 / H-15 / R-2 / H-16 |
| D 测试 | 1 | H-12（T030-10b） |
| E 观察 | 1 | H-16 |
| **合计（去重）** | **20** | 5×P2 + 15×P3 |

---

## 2. 范围与非目标

### 2.1 范围

1. 修复 12 项代码/测试问题（A/D），并补对应单测。
2. 裁决 2 项判据问题（H-1 退化判定、H-2 收益清洗）并落地。
3. 订正 10 处文档（C），使 DESIGN / IMPL / SESSION / CHECKLIST 与实现一致。
4. 建立「AUDIT 20 项 → 修复/登记 → 测试/文档」可追溯矩阵。

### 2.2 非目标

- 不改 IPCA / 贝叶斯 / PCA 的数学契约（旋转归一化、ALS Γ 步、共轭后验、complete-case 口径）。
- 不补 `winsor_z` 敏感性臂以外的任何新方法（Q-3 若选 B 需另行裁决范围）。
- 不改 `fit/transform` / `pipelines_v2` / 生产配置；不新增依赖；不新增 τ 消费者。
- 不升包版本（P-030 研究脚本，保持 3.17.1）。
- 不重跑真实数据（`E:\Ashare_data` 仍 untrusted）；真实读数留受控环境。

---

## 3. 待裁决问题（Step 3 输入）

| # | 问题 | 选项 | 倾向 |
|---|---|---|---|
| **Q-1** | H-1 退化判据如何修 | **A** 改用「IPCA 因子与 PCA 因子子空间主角度 < 5°」判定（`angles_vs_pca` 已有；EV 仅读数）；**B** 移除判定，仅报 `angles_vs_pca` + 两 EV；**C** 同口径 EV（PCA 因子逐月横截面回归得 `EV_pca_same = 1−SSR/SST` 与 IPCA 同 SST 比较） | **A**（语义直接、复用已有量、阈值与 T030-1 一致）；需先验证「有信号时角度不会误触发」 |
| **Q-2** | H-2 是否加 `|r|>1` 屏蔽 | **A** 加（沿 P-028），计数 `dropped_returns` 入 `meta`；**B** 仅 DESIGN 登记「不做」 | **A**（审计建议首选；研究估计应剔除极端值） |
| **Q-3** | H-5 `winsor_z` 敏感性臂 | **A** 仅订正引用 + 显式登记「本批不做敏感性臂」；**B** 新增 `--transform {winsor_rank_z,winsor_z}` 并跑双口径 | **A**（B 会使计算量与输出翻倍，超出遗留修复范围） |
| **Q-4** | H-13 失败路径输出 | **A** 失败不写 `--output-json`（只 stderr）；**B** 写独立 `*.error.json` | **A**（避免覆盖成功工件；退出码已表达状态） |
| **Q-5** | H-10 列不匹配处理 | **A** `load_market` 抛 `ValueError`，`run` 捕获 → exit 2；**B** 仅 warning 继续 | **A**（根因明确；避免全 NaN 静默） |
| **Q-6** | R-2 键名 | **A** 保留 `monthly_nan_ratio` + 加法键 `nan_ratio_semantics="daily_mean_by_month"`；**B** 改名为 `monthly_daily_nan_ratio` | **A**（不破坏既有断言/契约） |
| **Q-7** | H-12 性能证据 | **A** 新增 T030-10b（70×4000×10, `max_iter=5`）实测 + IMPL 登记外推；**B** 仅文档登记 | **A**（低成本，真实维度可跑） |

---

## 4. 分阶段计划

| 阶段 | 内容 | 出口 |
|---|---|---|
| Step 1 调研 | 20 项逐项回源（行号 / 现状 / 修复点 / 影响面）；Q-1 的角度判据在「有信号 / 纯噪声 / 真退化」三情形下的探针读数 | RESEARCH.md v1.0 |
| Step 2 复核 | 独立只读复核调研的事实与方案完备性 | RESEARCH v1.1 verified |
| Step 3-4 裁决 | Q-1~Q-7 定案 + INV + 测试计划 T049-1~15 | DESIGN.md |
| Step 5-6 实施 | 代码 12 项 + 文档 10 项 + 测试 | IMPLEMENTATION.md |
| Step 7-8 清单 | 20 项可追溯矩阵 + 文档一致性 | CHECKLIST.md |
| Step 9 TDD | 定向测试红→绿 + 全量回归 | 测试日志 |
| Step 10 ADD | 四阶段审计 + 盲区 | 审计记录 |

---

## 5. 验收标准（PROGRESS P-049 ①~⑤）

| # | 验收标准 | 落点 |
|---|---|---|
| ① | 5×P2 全部处置（修复或显式登记）且有回源证据 | H-1~H-5 矩阵行 |
| ② | 15×P3 全部处置（H-16 观察项登记） | H-6~H-16 + R-1~R-4 矩阵行 |
| ③ | 定向测试全绿 + 全量回归 0 新增失败 | Step 9 日志 |
| ④ | 20 项逐项「修复/登记」可追溯矩阵 | CHECKLIST §2 |
| ⑤ | 生产路径零改动、零新增依赖、不升版本 | `git status` + `pyproject.toml` |

---

## 6. 风险与重访条件

| # | 风险 | 缓解 | 重访 |
|---|---|---|---|
| R-1 | H-2 加过滤改变 EV / 贝叶斯读数 → 与 AUDIT 前的读数不可比 | 保留 before/after 对照（合成面板）+ 在 IMPL 登记 | 真实数据读数后 |
| R-2 | Q-1 角度判据在「IPCA 强但因子空间接近 PCA」时误报 | Step 1 探针三情形验证；若误报 → 退回方案 B（仅读数） | Step 3 裁决 |
| R-3 | 修复引入回归（12 项代码改动） | 定向 15 例 + 新增 ~15 例 + 全量回归 | Step 9 |
| R-4 | 文档订正与实现再次漂移 | Step 8 一致性复核 + 每项锚点回源 | Step 8 |

---

## 7. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-09 | 立项：P-030 AUDIT v1.1 的 5×P2 + 15×P3 登记为 P-049（T1）；20 项处置矩阵（A 12 / B 2 / C 10 / D 1 / E 1，去重 20）；Q-1~Q-7 待裁决；Step 1-10 计划；验收①~⑤ |
| 1.1 | 2026-12-09 | Step 1 调研完成：新增 [RESEARCH.md](RESEARCH.md) v1.0 draft——20 项逐项回源（行号 + 修复点 + 影响面）；Q-1 四情形探针读数（旧 EV 判据 4/12 误报；角度 5° 漏报真退化 9.6°；**15° 阈值 11/12 正确**，安全边际 6.7×）；Q-1~Q-7 方案评估（倾向 A×7）；U-1~U-5；引用 16 条；Step 2 复核待启动 |
| 1.2 | 2026-12-09 | Step 2 独立复核完成（PASS_WITH_FIXES，0×P1/0×P2/5×P3）：RESEARCH 升 **v1.1 verified**——S2-F1 H-2 调用点 3→2（P3）/ S2-F2 H-3 补 IMPL L140 + CHECKLIST 落点（P3）/ S2-F3 补 IMPL I-6/I-4 条目（P3）/ S2-F4 DESIGN D5「winsor_z 对照」句并入 H-5 修复点（P3）/ S2-F5 §4 角度以定性分离为准（复核探针 EV 12/12 复现、定性 4/4、安全边际 9.7×）；§0 决策流同步；下一步 Step 3-4 裁决 |
| 1.3 | 2026-12-09 | Step 3-4 完成：新增 [DESIGN.md](DESIGN.md) **v1.1 verified**——Q-1 子空间角度 15° 判据（抽 `_degeneracy_flag`、EV 仅读数、`degeneracy_rule`/`degeneracy_applicable`）/ Q-2 `MAX_ABS_RETURN=1.0` + 4 元组计数 / Q-3 订正引用 + 不做 `winsor_z` 臂 / Q-4 失败不写工件 / Q-5 列不匹配 exit 2（try 包裹 `load_market`）/ Q-6 加法语义键 / Q-7 真实维度 T049-10；D1-D10 + INV-1~10 + T049-1~15；Step 4 独立复核 PASS_WITH_FIXES（0×P1/2×P2/17×P3，S4-1~S4-19 已订正，同基座降级已声明）；§0 决策流同步；Stage 5-6 实施待启动 |
| 1.4 | 2026-12-09 | Step 5-6 完成：新增 [IMPLEMENTATION.md](IMPLEMENTATION.md) v1.1 verified——I-1~I-18 + D-1~D-8 + T049-1~15；Step 6 独立复核 PASS_WITH_FIXES（1×P1/4×P2/7×P3，S6-F1~F12 已订正：I-12 reindex 前校验 / I-11 每 restart 重置 / T049-1 DGP / T049-15 构造 37×300+3×312）；§0 决策流同步 |
| 1.5 | 2026-12-09 | Step 7-8 完成：新建 [CHECKLIST.md](CHECKLIST.md) v1.0（V-1~V-78；20 项可追溯矩阵；八类统计 12/78 通过、66 待 Step 9-10 回填）；Step 8 一致性复核订正 S8-1~S8-6 → DESIGN **v1.2**（D7 校验顺序 / D6 H-9 措辞 / 删除尾部重复节 / SESSION 引用）/ IMPLEMENTATION **v1.2**（引用同步 + D-3 补 H-2 极值屏蔽披露）；§0 决策流同步；Step 9 TDD 待启动 |
| 1.6 | 2026-12-09 | Step 9 TDD 完成：红 13 / 守护绿 2（8.58 s）→ 实施 I-1~I-18 + D-1~D-7 → 定向 **30 passed**（18.30 s）；ruff 绿；全量 **2583/36/1**（唯一 T396_9 `MemoryError` 环境瞬时，孤立复跑通过 → 0 新增失败）；CHECKLIST **v1.1**（72/78 通过，ADD 6 待 Step 10）；P-030 DESIGN v1.4 / IMPLEMENTATION v1.3 / SESSION v1.6 同步；脚本 974 行、测试 381 行 |
| 1.7 | 2026-12-10 | Step 10 ADD 审计完成（GLM-5.3-Flash 异构只读子代理）：**PASS_WITH_FIXES（5/5 档 A；0×P1/1×P2/3×P3）**——S10-1 补 T049-8 双 restart 变体（变异红 `out/p049_s10_1_mutation.log` → 修复绿复验）+ S10-2~S10-4 文档订正（DESIGN v1.3 / IMPLEMENTATION v1.3）；CHECKLIST **v1.2 accepted（78/78）**；**P-049 全步收口**；frontmatter 1.5 → 1.7（S10-2） |
