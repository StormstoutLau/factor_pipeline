# 调研：ρ_step 多因子口径与落盘（P-052）

---
id: p052-rho-step-multifactor-RESEARCH
type: research
version: 1.2
status: draft
date: 2026-12-15
depends: [p051-rho-step-integrity-CHECKLIST]
upstream: null
---

> **批次**：P-052 ρ_step 收尾（P-051 遗留 L-1 / L-3）
> **档位**：**T1**（Layer-1：`backtest/ablation_runner.py` + `scripts/run_ablation*.py` + `tests/`）
> **Spec 步骤**：Step 1-2（本文件，v1.1 = Step 2 复核 PASS_WITH_FIXES 已处置；v1.2 = U-1 追加外部调研 S7~S12）；Step 3-4 DESIGN 待 U-1 裁决
> **约束**：不改 `rho_step` 的**步骤键集合**（unified 5 / dynamic 6）、不改报告列集合、不改生产 `fit/transform` 数值路径

---

## 1. 问题陈述（RQ）

| # | 问题 |
|---|---|
| RQ-1 | 多因子消融时，`_collect_rho_steps` 实际输出哪个因子的 ρ_step？为什么？ |
| RQ-2 | 该口径与同一 runner 的 IC / Sharpe 多因子聚合口径是否一致？应采用哪种聚合（等权均值 / 逐因子 / 最小值）？ |
| RQ-3 | 逐因子明细能否在不破坏 `rho_step` 步骤键集合与报告列的前提下保留？ |
| RQ-4 | 落盘入口有几个？应包含什么？NaN 如何序列化且不使整份工件失败？ |

---

## 2. 事实核对（E1/E3，全部仓内）

| # | 事实 | 读数 / 证据 |
|---|---|---|
| F-1 | `_collect_rho_steps` 收集到全部因子的中间数据后，仅取 `next(iter(intermediate.items()))` 的**首个因子**，其余因子被丢弃；`_resolve` / orthogonalizer 全部绑定 `first_name` | `backtest/ablation_runner.py#L800-L801`、`#L808-L819`、`#L828-L829` |
| F-2 | 探针（2 因子，factor_0 秩反转 ρ=−1、factor_1 恒等 ρ=1）实测输出 `imputer = −1.0` → 确认取首因子；**临时探针不入仓、不可复核**（Step 2 P3） | 临时探针 `p052_probe.py`（2026-12-15） |
| F-3 | 指标层多因子口径：逐因子算 IC / 多空收益（跳过 `common_dates` 或 `common_stocks < 3` 的因子），按 `min_len` 截断后 `np.nanmean(axis=1)` 逐期平均，再算 `ic_mean/icir/sharpe_ls`。**近似等权**（逐期 nanmean，缺失期权重不同） | `ablation_runner.py#L885-L971`（跳过 L902-L903、截断+平均 L935-L941、指标 L947-L950） |
| F-4 | `AblationResult.rho_step` 类型为 `Dict[str, float]`（键 = 步骤），无因子维度 | `ablation_runner.py#L397-L408` |
| F-5 | B0 臂直接写 `{step: 1.0}`，**不经过** `_collect_rho_steps`（无管线、无中间数据） | `ablation_runner.py#L542-L546` |
| F-6 | 报告 ρ_step 表列由 `L1_MODULES`（+ dynamic 时 `decoupler`）决定；NaN → `N/A`；`decoupler` 有既有注记段（L1703-L1710），可复用为口径注记位置 | `ablation_runner.py#L1685-L1710`、`#L1615-L1625` |
| F-7 | **两个** JSON 落盘入口：① `scripts/run_ablation.py` → `notebooks/ablation_results.json`（仅 `b3_baseline` + `l1_contributions`，无 rho_step）；② `scripts/run_ablation_real.py#L249-L264` → `notebooks/ablation_real_results.json`（`b3_baseline` 逐字段过滤 NaN，`contributions` 未过滤） | `scripts/run_ablation.py#L125-L134`；`scripts/run_ablation_real.py#L245-L264` |
| F-8 | `json.dump` 默认 `allow_nan=True` → 写出字面量 `NaN`（非法 JSON）；`allow_nan=False` 抛 `ValueError`。**整份 payload 已含 NaN 源**：`sharpe_lo/turnover_mean` 恒 NaN、`p_value_hac` 可 NaN、`delta_ic/ic_impact_pct` 可 NaN | 探针实测；`ablation_runner.py#L962-L971`、`#L1473-L1475`；`scripts/run_ablation.py#L63-L68` |
| F-9 | 多因子测试数据已存在（`_make_factor_data(n_factors=2)`）；P-051 T051-12 已断言「5 键非 NaN + neutralizer<1」，但**无逐因子区分性断言**（首因子与次因子读数不同时不可检出） | `tests/test_backtest/test_ablation_runner.py#L41-L52`、`#L647-L654`；`tests/test_p051_rho_step_integrity.py#L331-L348` |
| F-10 | `rho_step` 不进入生产 `fit/transform`，仅消融诊断；P-051 已确认无对外结论引用 | `ablation_runner.py` 调用点 `#L675-L677` |
| F-11 | 仓内 13 处 `AblationResult(` 构造**全部为关键字参数**，无 `astuple/replace` 用法 → 在 dataclass 末尾追加带默认值字段安全 | `ablation_runner.py#L588-L598`；`tests/test_backtest/test_ablation_runner.py#L79/L307/L319/L895/L906/L948/L1074`；`test_ablation_knob_wiring.py#L91/L220/L358`；`test_ablation_decoupler_arm.py#L74`；`test_p051_rho_step_integrity.py#L278` |
| F-12 | 因子可被 `transform` 跳过（空数据 / 异常 `continue`），此时 `processed_data` 无该因子 → 逐因子聚合必须按因子名取数并对缺失因子记无效，不能假定全因子可测 | `pipelines_v2.py#L1353-L1355`、`#L1378-L1380` |
| F-13 | 版本锚点链：当前 3.18.1 共 11 pin + 4 守卫；**P-051 自身新增 `TestVersionAnchor` 硬断言 6 处 3.18.1**，bump 必须同步 | `tests/test_p051_rho_step_integrity.py#L388-L408`；其余见 P-051 CHECKLIST §4 |

---

## 3. 缺陷清单

- **D-1（首因子代表）**：多因子时 ρ_step 只反映 `factor_pipelines` 插入顺序的首个因子，其余因子被静默忽略；语义依赖 dict 顺序。
- **D-2（口径不一致）**：同一 `AblationResult` 内，IC/Sharpe 为因子近似等权平均（F-3），ρ_step 却是首因子——两种聚合口径并存。
- **D-3（明细不可追溯）**：无逐因子 ρ 值，异常读数无法定位到因子/链。
- **D-4（落盘缺失 + NaN 非标）**：两个脚本均不落 ρ_step；直接加入会写非法 `NaN`（F-7/F-8）。
- **D-5（首因子失效不可分辨）**：首因子中间数据采集失败（写 `{}`）或被 `transform` 跳过时，ρ 整体/部分 NaN；均值聚合若静默跳过会把单因子失效平均掉（F-1/F-12）。
- **D-6（整份 payload NaN 风险）**：既有指标含恒 NaN 键（`sharpe_lo/turnover_mean`），`allow_nan=False` 会使**整份 JSON 落盘失败**，需全局递归清洗而非只处理 ρ 字段（F-8）。

---

## 4. 影响面

| 面 | 影响 |
|---|---|
| 多因子消融报告 | ρ 行改为因子等权均值；表尾加注记（不改表头/列） |
| 结果对象 | `rho_step` 键集合与类型不变；新增加法字段 `rho_step_by_factor`（末尾默认 `None`，F-11） |
| 落盘工件 | 两个脚本均增 `rho_step` + 明细；全 payload 递归 NaN→null + `allow_nan=False` 守卫（F-7/F-8） |
| 版本锚点/守卫 | 3.18.1 → 3.18.2：11 pin + 4 守卫 + **P-051 `TestVersionAnchor`**（F-13） |
| 生产数值路径 | 零影响（诊断侧） |
| 已知边界（不修） | `intermediate` 为空时提前返回 5 键（无 `pipe_type` 可判，dynamic 的 `decoupler` 不追加）；P-051 T051-14 已覆盖该分支语义 |

---

## 5. 方案草案（供 Step 3-4 裁决）

| 方案 | 内容 | 优点 | 代价 | 状态 |
|---|---|---|---|---|
| **A（倾向）** | ① `_resolve` 改为**按因子名**取数（`original_data[name]` / `processed_data[name]`），逐因子算 ρ 后再聚合；② `rho_step` = 因子**近似等权均值**（NaN 感知：跳过无效因子，全无效 → NaN；记录有效因子数）；③ 加法字段 `rho_step_by_factor`（`factor → step → value`；B0 也按因子填 `{step: 1.0}`）；④ 报告**仅在 §6 表尾追加注记行**（不新增列、不改表头）；⑤ 两个脚本落盘 ρ + 明细，全 payload 递归 NaN→null + `allow_nan=False` | 与 `_compute_metrics` 口径一致（F-3）；明细可追溯；键/列契约不变；D-5 可通过 `n_valid` 与明细显式化 | 需改 dataclass（加法）、两个脚本、报告注记；多因子读数变化 | 待裁决 |
| B | 只做逐因子：`rho_step` 改为 `Dict[str, Dict[str, float]]` | 最忠实 | 破坏步骤键契约与报告列；比较逻辑需重写 | 否决 |
| C | 只改文档，注明「首因子代表」 | 零改动 | 不解决 D-2/D-3；多因子读数仍误导 | 否决（U-5 延续） |
| D | 聚合取**最小值**（最弱链） | 保守 | 与 IC/Sharpe 等权口径不一致；因子越多读数越低，不可比 | 备选 |

---

## 6. 未决问题（供 DESIGN 裁决）

| # | 问题 | 选项 |
|---|---|---|
| U-1 | 多因子 `rho_step` 聚合口径 | **A. 因子近似等权均值（推荐；外部依据见 §7.1 + S7~S12，与 `_compute_metrics` 一致）**／B. 最小值（最弱链，可由明细派生）／C. 保持首因子 + 仅文档披露 |
| U-2 | 是否保留逐因子明细 | **A. 加法字段 `rho_step_by_factor: Optional[Dict[str, Dict[str, float]]]`，B0 亦按因子填 1.0（推荐）**／B. 不保留（只聚合） |
| U-3 | 落盘范围与 NaN 处理 | **A. 两个脚本均落盘 `rho_step` + 明细，全 payload 递归 NaN→null + `allow_nan=False`（推荐）**／B. 仅 `run_ablation.py`／C. 独立文件 `ablation_rho_step.json`（不并入现有工件） |
| U-4 | 版本 | **A. patch 3.18.2（推荐）**：11 pin + 4 守卫 + P-051 `TestVersionAnchor` 同步／B. 不升版本 |

**裁决结果（2026-12-15，用户确认）**：**U-1=A（因子近似等权均值）、U-2=A（保留逐因子明细，B0 亦填 1.0）、U-3=A（两脚本落盘 + 全 payload 递归 NaN→null）、U-4=A（patch 3.18.2）**。

---

## 7. 外部调研（Step 1-2，2026-12-15）

> **口径**：按 SPEC_PROCESS §取证分层标注；访问日期均为 2026-12-15。

| # | Layer | 来源 | 关键读数 |
|---|---|---|---|
| S1 | T1 官方文档 | [Alphalens API](https://quantopian.github.io/alphalens/alphalens.html)（0.2.1+） | `factor_information_coefficient` 的输入是「**a single alpha factor**」；IC 逐期截面计算——生态惯例是**逐因子**度量与报告 |
| S2 | T1 官方文档 | [Qlib Analysis: Evaluation & Results Analysis](https://qlib.readthedocs.io/en/latest/component/report.html) | IC 定义为「labels 与 prediction scores 的相关系数序列」，图形报告按**单个预测/因子**评估，无跨因子聚合定义 |
| S3 | T1 学术 | [Fama & MacBeth (1973), JPE](http://www-2.rotman.utoronto.ca/~kan/3032/pdf/EmpiricalTestsOftheCAPMAndMulti-factorModels/Fama_MacBeth_JPE_1973.pdf) | 多因子溢价**逐因子**由截面回归估计；文中的 equal weighting 指**组合内个券权重**，非跨因子聚合口径 |
| S4 | T1 标准 | [RFC 8259 §6](https://www.rfc-editor.org/rfc/rfc8259)（IETF, 2017） | 「Infinity 与 NaN 不允许出现在 JSON 数字中」→ 落盘须转 `null` |
| S5 | T1 官方文档 | [Python `json` 文档](https://docs.python.org/3/library/json.html)（3.12） | 默认 `allow_nan=True` 会输出非法 `NaN`/`Infinity`；`allow_nan=False` 严格遵循 JSON 规范并抛 `ValueError` |
| S6 | T3 社区 | [dsf-alphalens 顶层 API 摘要](https://pypi.org/project/dsf-alphalens/) | 因子检验流程以单因子为输入单位（旁证，不单独承重） |
| S7 | T1 学术 | [DeMiguel, Garlappi & Uppal (2009), *Optimal Versus Naive Diversification*, RFS](https://www.pipelinephysics.com/DiscussionGroup/Papers/Applications/DeMiguel%20et%20al%202009.pdf) | 14 个优化模型在 7 个数据集上**无一**能稳定战胜 1/N（等权）；等权是估计误差下的稳健默认 |
| S8 | T1 学术 | [Asness, Moskowitz & Pedersen (2013), *Value and Momentum Everywhere*](https://pages.stern.nyu.edu/~lpederse/papers/ValMomEverywhere_Slides.pdf) | 多空因子组合采用 **50/50 等权**（`r_COMBO = 0.5 r_VALUE + 0.5 r_MOM`），等权合成为常用基准 |
| S9 | T1 机构研究 | [MSCI (2014), *Multi-Factor Indexes Made Simple*](http://www.msci.com/resources/research/articles/2014/Research_Insight_Multi_Factor_Indexes_Made_Simple_November_2014.pdf) | 「Simple Diversification」多因子指数 = 对 6 个单因子指数**等权**合成 |
| S10 | T1 机构研究 | [JPM (2017), *Accounting for Cross-Factor Interactions in Multifactor Portfolios*](https://docs3.scientificbeta.com/Library/External_use/Academic_papers/JPM_Special_Issue_2017_Cross-Factor_Interactions.pdf) | 多因子组合中**等权**在信息比率上优于按分数加权（score weighting），且极端跟踪误差更低 |
| S11 | T1 学术 | [npj Digital Medicine (2025), *Robustness tests … should tailor to specifications*](https://www.nature.com/articles/s41746-025-01926-2) | 稳健性应以「聚合指标 + 分层比较 + 最坏情况」三类并列报告，而非只报单一聚合值 |
| S12 | T1 学术 | [NeurIPS 2021 附录（消融表）](https://proceedings.neurips.cc/paper_files/paper/2021/file/3f9e3767ef3b10a0de4c256d7ef9805d-Supplemental.pdf) | 消融结果以 **mean ± std** 为主表、逐数据集明细入附录——聚合主值 + 分层明细的常见报告格式 |

### 7.1 调研结论

- **U-1（聚合口径）**：
  - **度量层**：S1/S2/S3 以逐因子度量为主，**不存在跨因子聚合的行业标准**；
  - **组合层**：需要把多个信号合成一个读数时，等权是文献与机构实践的**稳健默认**——S7（14 个优化模型无一稳定战胜 1/N）、S8（value/momentum 50/50 等权）、S9（多因子指数等权合成）、S10（等权 IR 优于分数加权）；
  - **报告层**：稳健性报告建议「聚合值 + 分层明细 + 最坏情况」并列（S11）；消融研究以 mean 为主表、逐项明细入附录（S12）；
  - **结论**：推荐 **U-1=A（因子近似等权均值）+ U-2=A（逐因子明细）**；「最坏链」可由明细派生（min），不作为主读数（避免与 IC/Sharpe 口径不一致、且读数随因子数单调下降）；
  - **边界声明**：S7~S10 的对象是**组合/信号合成**，不是「诊断指标聚合」，属**类比性外部依据**；本批主依据仍是 F-3 的内部口径一致性。
- **U-2（明细）**：外部按因子度量（S1/S2）意味着明细本身有信息量；推荐以**加法字段**保留，不改变 `rho_step` 的步骤键集合（F-4/F-6）。
- **U-3（落盘）**：按 S4/S5，NaN 必须转 `null` 且用 `allow_nan=False` 守门；因 F-8 的既有 NaN 源，必须**对全 payload 递归清洗**并补「含 NaN 输入仍可落盘」的守卫测试。两个脚本落盘口径需一致（F-7）。
- **U-4（版本）**：接口加法 + 诊断口径变更，推荐 **patch 3.18.2**；锚点链含 P-051 自身版本测试（F-13）。

---

## 8. Step 2 复核记录（2026-12-15）

**方式**：独立只读子代理（general-purpose，不改文件）复核本文件 + 代码事实。
**结论**：**PASS_WITH_FIXES**（1×P1 / 3×P2 / 6×P3），全部处置如下。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| S2-1 | P1 | `allow_nan=False` 会因既有 NaN 指标（`sharpe_lo`/`turnover_mean`/`p_value_hac`/`delta_ic`）使整份落盘失败 | 新增 D-6 与 F-8；U-3=A 明确「全 payload 递归清洗 + 守卫测试」 |
| S2-2 | P2 | 首因子失效（采集失败写 `{}` / transform 跳过）不可分辨，均值会静默掩盖 | 新增 D-5、F-12；方案 A 增「`n_valid` + 明细显式化」 |
| S2-3 | P2 | U-4 未列版本锚点/守卫，且遗漏 P-051 自身 `TestVersionAnchor` | 新增 F-13；U-4=A 明确 11 pin + 4 守卫 + P-051 测试 |
| S2-4 | P2 | 方案 A 未写「按因子名取数、逐因子算后再聚合」实现前提，易退化为仍取首因子 | 方案 A① 写明 `_resolve` 按因子名索引；键集合仍由 `pipe_type` 决定 |
| S2-5 | P3 | F-3 行号区间与「等权」措辞不精确（跳过因子 / 逐期 nanmean） | F-3 改为 `#L885-L971` 并注明近似等权 |
| S2-6 | P3 | F-9 未反映 P-051 T051-12 已有非 NaN/neutralizer 断言；F-2 探针不可复核 | F-9 补充；F-2 标注不可复核 |
| S2-7 | P3 | 未定义 B0 的明细取值 | 方案 A③ 明确 B0 按因子填 `{step: 1.0}` |
| S2-8 | P3 | `intermediate` 空时提前返回 5 键（dynamic 无 `decoupler`） | 登记为已知边界（§4），不修（无 `pipe_type` 可判） |
| S2-9 | P3 | 遗漏第二个落盘点 `scripts/run_ablation_real.py` | 新增 F-7；U-3=A 覆盖两个脚本 |
| S2-10 | P3 | S3 的 equal weighting 易被误读为跨因子等权 | S3 行注明「个券权重，非跨因子口径」；§7.1 明确「无文献背书」 |
| S2-11 | P3 | 报告注记边界未界定 | 方案 A④ 改为「仅 §6 表尾注记，不改表头/列」 |

---

## 9. 下一步

1. 用户裁决 U-1（外部依据已补 S7~S12；U-2/U-3/U-4 已裁决为 A）。
2. Step 3-4：DESIGN（逐因子计算 + 聚合 + 明细字段 + 两脚本清洗 + 版本锚点 + INV + 用例）。
3. Step 5-6 IMPLEMENTATION → Step 7-10 CHECKLIST / TDD / 审计 / 台账（版本 3.18.2）。

---

## 10. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | Step 1-2 初稿：F-1~F-10、D-1~D-4、方案 A~D、U-1~U-4、S1~S6 |
| 1.1 | 2026-12-15 | **Step 2 独立复核 PASS_WITH_FIXES（1×P1 / 3×P2 / 6×P3）处置**：新增 D-5/D-6、F-11~F-13；方案 A 补「按因子名取数 / n_valid / B0 明细 / 仅表尾注记 / 全 payload 清洗」；U-3 覆盖两个落盘脚本；U-4 补 P-051 版本守卫；S3 措辞收紧 |
| 1.2 | 2026-12-15 | **U-1 追加外部调研（S7~S12）**：等权作为多信号合成的稳健默认（1/N、50/50 combo、MSCI 等权指数、等权 IR 优于分数加权）；报告层支持「聚合值 + 分层明细 + 最坏情况」；明确类比边界与主依据（F-3 内部口径一致） |
