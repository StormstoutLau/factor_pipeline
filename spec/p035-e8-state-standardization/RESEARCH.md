# P-035 调研 — E8 状态条件性能三缺陷（评审 3.6）

---
id: p035-e8-state-standardization-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-01
depends: []
upstream: docs/private/REVIEW_V3.3.0_STRICT.md §3.6
---

> **Feature**: `backtest/state_conditioned_performance.py` 的 E8 状态条件性能分析——状态变量标准化、Ferson-Schadt 署名纠正、`regime_labels` / 日期索引校验
> **创建日期**: 2026-12-01
> **批次档位**: **T1**（命中 `backtest/` + `tests/`；Layer-1 运行时改动）
> **对应待办**: [PROGRESS.md P-035](../../docs/PROGRESS.md)（P2）
> **上游评审**: [REVIEW_V3.3.0_STRICT.md](../../docs/private/REVIEW_V3.3.0_STRICT.md) §3.6（L252-L261）/ §7 P1-#9
> **范围**: 只回答「12 个状态变量以什么口径标准化、标准化对象 / 窗口 / 前视如何定、FS 1996 是否成立、`regime_labels` 与日期轴如何校验」；**Step 1 不改代码、不重跑真实面板**
> **执行限制**: 工作区为 untrusted；本步只做静态读码 + 公开文献 / 源码检索 + 既有数值复核记录；不执行仓内脚本

---

## 1. 调研目标

| # | 问题 | 结论落点 |
|---|------|---------|
| RQ1 | 用户所说「同一个时间截面 z-score」的标准对象是谁？对 12 个状态变量做**同日行内 z** 是否可用？ | §3.4 / §4.1 / §4.2 / U-1 |
| RQ2 | 学术与开源实践对**状态 / 条件变量**的标准化惯例是什么？窗口、warm-up、前视如何处理？ | §3.5 / §4.2 / §6.1 |
| RQ3 | 当前 `R_factor,t = α + β′S_{t−1} + ε` 对应哪篇文献？标成 Ferson-Schadt (1996) 是否过度宣称？ | §3.3 / §4.1 / §6.1 |
| RQ4 | `regime_labels` 与 `(N,T)` / `(T,N)` 混用最小需要哪些校验？会不会破坏既有调用点？ | §3.1 / §3.6 / §6.2 |

**验收对齐（P-035 行）**：① docstring 改为 Ferson-Harvey 1991 / Ferson 2003 并删 FS 1996 署名；② 状态变量标准化（可选 VIF 披露），默认行为变更留痕；③ `regime_labels` 形状 / 索引校验 + 负例测试；④ 定向 + 全量回归 0 新增失败。

> **口径纠正**：台账行原文写作「截面标准化」。按本轮调研，**同日跨 12 变量行内 z** 与含截距 OLS 不相容（§3.4 E-5），故设计口径落地为**逐变量 as-of 时序 z-score**（§4.2 方案 A）。台账措辞已在本轮同步修正。

---

## 2. 调研方法

### 2.1 工具、查询与结果

| 工具 | 用途 | 查询 / 对象 | 结果 |
|------|------|-------------|------|
| Read / Grep | 仓内代码事实（E3） | `StateConditionedAnalyzer` 全文件 / `tests/test_backtest/test_state_conditioned_performance.py` / `notebooks/demo_v3_3_0.py` / `backtest/` 消费面 | 命中，见 §3 |
| WebSearch | 学术与社区检索 | `Ferson Harvey 1991 conditional performance standardized variable` | 命中 Ferson-Harvey (1991) JPE 线索与 Duke 公开附录 |
| WebSearch | 学术与社区检索 | `Ferson Schadt 1996 conditional performance model benchmark interaction` | 命中 FS 1996 模型式（含基准收益与交互项） |
| WebSearch | 学术与社区检索 | `Qlib ZScoreNorm CSZScoreNorm cross sectional normalize processor` | 命中微软 Qlib 官方源码路径 |
| WebSearch | 学术与社区检索 | `macro variables rolling 12 month z-score standardization` | 命中 Gupea 2025 学位论文（T3 线索，仅摘要级） |
| WebFetch (Crossref) | DOI 元数据核验（T1） | `10.1086/261755` / `10.1111/j.1540-6261.1996.tb02690.x` / `10.1111/biom.13703` | 3/3 元数据命中；标题 / 作者 / 卷期 / 页码 / 日期一致 |
| WebFetch (GitHub raw) | 官方源码核验（T1） | `microsoft/qlib` `qlib/data/dataset/processor.py` | 命中 `ZScoreNorm` L174-L201、`CSZScoreNorm` L233-L254 |
| 本地数值复核（既有记录） | 秩 / 条件数 / 不变量（E1） | 300×12 合成面板（各列 iid N(0,1)，seed 固定） | 记录见 §3.4 E-8；本轮因 untrusted 未重跑 |
| mcp_english-search | 网络检索 | 三条同义查询 | **HTTP 522 全失败**；降级到 WebSearch + Crossref |
| mcp_paper-search | 学术检索 | `conditional performance state variables standardization` | 未命中直接相关条目；降级到 WebSearch / Crossref |

> **降级链声明**：`mcp_english-search`（HTTP 522）→ `WebSearch`；`mcp_paper-search`（无直接结果）→ `WebSearch` + Crossref 元数据。未出现「工具失败静默跳过」。

### 2.2 证据分层

| 级别 | 含义 | 本档使用 |
|------|------|---------|
| E1 | 本仓实测 / 数值复核 | §3.4 E-8 的秩、条件数与不变量记录（2026-12-01，临时脚本已删除，Step 9 以单测固化） |
| E3 | 本仓代码事实（文件 + 行号） | §3.1-§3.6 全部 |
| E4 | 方法判断（无外部一手来源，需预注册） | 默认窗口 W=12、行内 z 仅展示、VIF 阈值 |
| T1 | 一手学术 / 官方源码 | Ferson-Harvey 1991、Ferson-Schadt 1996、Qlib `processor.py`、Li et al. 2023 |
| T3 | 社区 / 学位论文 / 教材说明 | 12 个月滚动惯例、虚拟变量陷阱（仅作工程惯例与反例线索，不承载阻断性断言） |
| T4 | 转述 | 不使用 |

> **引用纪律**：只有「ID + 摘要级已读」的来源可承载阻断性断言；仅元数据命中的来源只作线索；学位论文 / 技术说明只用于发现工程陷阱。

### 2.3 调研范围

- **时间范围**: 1991-2026。
- **领域**: 金融计量（条件绩效 / 条件可预测性）、横截面标准化工程实践、成分型协变量可识别性。
- **排除**: 非英文一手文献、无 DOI / 无源码的二手博客结论。

---

## 3. 调研发现

### 3.0 发现总表

| # | 发现 | 主要来源 | 置信度 |
|---|------|---------|--------|
| F-1 | 模块 / 类 docstring 已标 Ferson 2003，但 `factor_return_regression` 方法 docstring **仍写 Ferson & Schadt 1996 条件绩效评估**，属残留过度宣称 | 代码 [L5](../../backtest/state_conditioned_performance.py#L5) / [L35](../../backtest/state_conditioned_performance.py#L35) / [L238](../../backtest/state_conditioned_performance.py#L238) | ★★★★★ |
| F-2 | 12 个状态变量在进入 OLS 前**无任何标准化 / 去均值 / 正交化**；`_prepare_regression_data` 只做 `shift(1)`、索引交集与 `dropna` | 代码 [L208-L235](../../backtest/state_conditioned_performance.py#L208-L235) / [L265](../../backtest/state_conditioned_performance.py#L265) | ★★★★★ |
| F-3 | `fit` 仅 `np.asarray(regime_labels)`，无 1-D / 长度 / 索引校验 | 代码 [L66-L92](../../backtest/state_conditioned_performance.py#L66-L92) | ★★★★★ |
| F-4 | `compute_performance_matrix` 用布尔掩码做**位置索引**：`fdata.iloc[:, mask]` 与 `fwd_returns.iloc[mask]`；长度 / 顺序不一致时静默错位 | 代码 [L114-L121](../../backtest/state_conditioned_performance.py#L114-L121) | ★★★★★ |
| F-5 | 原始量纲直接进含截距 OLS，系数跨变量不可比；类内无 VIF / PCA / 条件数披露 | 代码 [L224](../../backtest/state_conditioned_performance.py#L224) / [L265](../../backtest/state_conditioned_performance.py#L265) / [L398-L431](../../backtest/state_conditioned_performance.py#L398-L431) | ★★★★★ |
| F-6 | 消费面极窄：`enable=False` 默认关闭；`backtest/` 其他模块、`pipelines_v2.py`、`scripts/` 零引用；仅 demo 与 12 个测试使用 | Grep + [demo L697-L735](../../notebooks/demo_v3_3_0.py#L697-L735) | ★★★★☆ |
| F-7 | demo 与测试的 `state_data` / `fwd_returns` / `factor_returns.columns` 共用同一 `dates`，严格校验不会破坏现有调用点 | [测试 L23-L60](../../tests/test_backtest/test_state_conditioned_performance.py#L23-L60) / demo | ★★★★☆ |
| F-8 | `get_diagnostics` 现有 10 键；测试只断言 `n_factors` / `n_state_variables` / `n_regimes`，新增键为加法，不破消费面 | 代码 [L398-L431](../../backtest/state_conditioned_performance.py#L398-L431) / 测试 L212-L224 | ★★★★☆ |

> **行号偏移提示**：评审 §3.6 引用 L234-288 / L87 / L111；当前工作区快照对应 L238 / L90 / L114（±3 行）。本文一律以当前快照为准。

### 3.1 `fit` 与校验缺口

| 环节 | 位置 | 事实 |
|------|------|------|
| 关闭语义 | [L85-L86](../../backtest/state_conditioned_performance.py#L85-L86) | `enable=False` 直接返回 `self`，不做任何校验 / 存储 |
| 标签转换 | [L90](../../backtest/state_conditioned_performance.py#L90) | `self._regime_labels = np.asarray(regime_labels)`，无 `ndim` / 长度 / 索引检查 |
| 状态数据 | [L89](../../backtest/state_conditioned_performance.py#L89) | 直接保存 `state_data`，无 `DataFrame` / `DatetimeIndex` / 单调性 / 唯一性检查 |
| 前向收益 | [L91](../../backtest/state_conditioned_performance.py#L91) | 直接保存 `fwd_returns`，无行数 / 索引一致性检查 |

**F-3（代码事实）**：`regime_labels` 可以是任意可 `asarray` 对象；若传入 `(T,1)` 或长度不等于 `T`，直到 `compute_performance_matrix` 的广播 / `iloc` 才可能报错或静默错位。

**F-7（代码事实）**：`make_e8_data` 的 `dates` 同时用于 `state_data.index`、`factor_returns.columns`、`fwd_returns.index`，三者同序等长；demo 同样如此。因此对 `state_data.index` 做严格 `.equals` 校验不会破坏现有调用点。

### 3.2 标准化缺口

| 环节 | 位置 | 事实 |
|------|------|------|
| 滞后 | [L224](../../backtest/state_conditioned_performance.py#L224) | `state_lagged = self._state_data.shift(1)`；仅此一步 |
| 对齐 | [L227-L230](../../backtest/state_conditioned_performance.py#L227-L230) | `y.index ∩ state_lagged.index`，再 `.dropna()`；无标准化 |
| 设计矩阵 | [L265](../../backtest/state_conditioned_performance.py#L265) | `sm.add_constant(X)`，原始量纲 + 截距 |
| 回归 | [L268-L270](../../backtest/state_conditioned_performance.py#L268-L270) | `cov_type='HAC'`, `maxlags=self.n_lags`；无共线性诊断 |

**F-2 / F-5（代码事实）**：12 个状态变量（换手率、波动率、利差等）量纲差异可达数量级；原始系数是「每 1 原始单位状态变化」的效应，不能跨变量比较。模块内也没有 VIF / 条件数 / PCA 输出，评审所指「多重共线性无处理」成立。

### 3.3 署名与文献归属

| 位置 | 当前文本 | 事实 |
|------|---------|------|
| 模块 docstring [L5](../../backtest/state_conditioned_performance.py#L5) | `R_factor,t = α + β' × S_{t-1} + ε_t (Ferson 2003)` | 记号引用，无 FS 1996 |
| 类 docstring [L35](../../backtest/state_conditioned_performance.py#L35) | `R_factor on state (主, Ferson 2003 标准条件因子模型)` | 记号引用，无 FS 1996 |
| 方法 docstring [L238](../../backtest/state_conditioned_performance.py#L238) | `Ferson & Schadt 1996 条件绩效评估, JF 51(2), 425-461` | **残留过度宣称** |

P-031 已对齐模块 docstring 的 L2/L3「规划但未实现」表述（[L14-L16](../../backtest/state_conditioned_performance.py#L14-L16)），但未触及 `factor_return_regression` 的 FS 1996 署名；本 feature 只改这一处归属。

**E-2（T1）**：Ferson & Schadt (1996) 的模型为
`r_{p,t+1} = α₀ + A′z_t + b′r_{b,t+1} + B′(z_t ⊗ r_{b,t+1}) + ε`，
包含**基准组合收益**与**状态 × 基准交互项**。当前实现只有 `R_factor,t = α + β′S_{t−1} + ε`，无 `r_b`、无交互项，因此不能声称是 FS 1996 条件绩效模型。

**E-1（T1）**：Ferson & Harvey (1991) 的条件可预测性框架以滞后公开信息变量解释组合收益；其公开附录把「standardized variable」定义为使用**条件均值函数与条件标准差估计量**（as-of / 条件口径），而非同日跨变量行内标准化。

### 3.4 「同一时间截面 z-score」的对象与可行性

#### E-3 Qlib `ZScoreNorm`（T1，官方源码）

- 路径：`qlib/data/dataset/processor.py` L174-L201。
- 行为：在 `[fit_start_time, fit_end_time]` 上按**列**估计 `mean` / `std`，再对训练段与测试段分别应用；源码注释明确 `fit_end_time` 不得包含测试期信息。
- 与本 feature 的关系：状态变量的标准化应在**每个变量自己的历史**上估计参数，且参数只使用当前时点以前的数据。

#### E-4 Qlib `CSZScoreNorm`（T1，官方源码）

- 路径：`qlib/data/dataset/processor.py` L233-L254。
- 行为：`groupby('datetime').apply(zscore)`，即**同一日期、跨股票**做 z-score；`CSRankNorm` 注释把这类操作称为 Cross Sectional Operation。
- 与本 feature 的关系：文献 / 开源语境的「cross-sectional z-score」对象是**同一日期的股票横截面**，不是「同一日期的 12 个宏观变量」。把 12 个状态变量做同日行内 z，是把「变量维」误当成「股票维」。

#### E-5 行内 z 的零和恒等式与秩亏（E3 代数 + E1 数值）

对任意一期 `t`，行内 z 定义为
`z_{j,t} = (S_{j,t} − μ_t) / σ_t`，其中 `μ_t = mean_j(S_{j,t})`、`σ_t = sd_j(S_{j,t})` 均为**固定 `t`、跨 12 个变量**求值（行内共同分母；`sd_j` 指跨 `j` 的标准差，不是各变量自身的时序标准差——后者不产生零和，也不构成本节讨论的「截面标准化」）。
由构造恒有 `Σ_j z_{j,t} = (Σ_j S_{j,t} − 12·μ_t) / σ_t = 0`，即 `Z · 1 = 0`（`1` 为 12 维全 1 向量）。因此：

- `rank(Z) ≤ 11`；
- 含截距设计矩阵 `[1, Z]` 的列数为 13，但 `Σ_j Z_j = 0`，故 `rank([1, Z]) ≤ 12`；
- 零空间向量为 `(0, 1, 1, ..., 1)`：截距系数 0、12 个斜率系数全为 1，构成**精确共线性**。

**E1 数值复核（2026-12-01，300×12 合成面板）**：

| 统计量 | 读数 |
|--------|------|
| `max_t |Σ_j z_{j,t}|` | `2.44e-15` |
| `rank([1, Z])` | `12 / 13` |
| 条件数 `cond([1, Z])` | `3.934e15` |
| OLS 结果 | 仅 `pinv` 数值解；系数不可识别 |

结论：行内 z 只能保留**相对信息**（每期变量间的相对高低），丢掉了每期的水平信息；与含截距 OLS 不相容。若必须使用，需删除截距、删除一个变量、或施加 `1ᵀβ = 0` 约束——三者都会改变模型含义，且后两者依赖变量顺序 / 约束实现。

#### E-6 全样本逐列 z 的不变量与代价（E3 代数 + E1 数值）

对单列做固定仿射变换 `x → (x − m)/s`：

- 斜率 `β` 与标准误同比例缩放，`t` / `p` / `R²` **不变**；
- 截距因去均值而改变：`α_new = α_old + β_old · m`，故 `alpha_pvalue` 会变。

**E1 数值复核（同一 300×12 面板）**：

| 统计量 | raw | 全样本逐列 z |
|--------|-----|-------------|
| 斜率 t / p | — | 不变 |
| 截距 t | `17.7027` | `2.4599` |
| `max|Δp|` | — | `0.0139` |
| `R²` | — | 不变 |

结论：全样本逐列 z 虽不改变斜率显著性，但使用了**全样本均值 / 标准差**，存在前视；且不解决「窗口内尺度随 t 变化」的问题。它不能作为生产口径。

#### E-7 成分型协变量的可识别性（T1，旁证）

Li et al. (2023, *Biometrics*, DOI `10.1111/biom.13703`) 讨论成分型预测变量（各分量和为常数）的可识别性：在**无截距**或施加零和约束时可识别；含截距的普通 OLS 会因精确共线性不可识别。该结论与 E-5 的代数证明一致，作旁证使用（本轮仅核 DOI 元数据，未解析全文）。

### 3.5 学术 / 开源对条件变量标准化的惯例

#### E-8 as-of 滚动窗口（T3 线索）

WebSearch 命中的 Gupea 2025 学位论文复述 Dichtl et al. (2019) 的做法：宏观状态变量用**过去 12 个月（t−12 至 t−1）**的均值 / 标准差做标准化。该来源为学位论文转述，**未回原文**，只作为「12 个月滚动」工程惯例的线索，不承载阻断性断言。

#### E-9 虚拟变量陷阱（T3，工程反例）

计量教材 / 技术说明普遍指出：`k` 个哑变量 + 截距会产生精确共线性；修复方式是删除一个类别或抑制截距。E-5 的行内 z 是同一代数结构（12 个分量和为 0 + 截距），故该工程反例可直接类比。

### 3.6 消费面与测试面

| 对象 | 事实 | 影响 |
|------|------|------|
| `enable` 默认 | `False`（[L52](../../backtest/state_conditioned_performance.py#L52)） | 默认管线不受影响；严格校验只在 opt-in 后生效 |
| `backtest/` 其他模块 | Grep 零引用 | 无跨模块破坏面 |
| `pipelines_v2.py` / `scripts/` | Grep 零引用 | 无生产管线破坏面 |
| `notebooks/demo_v3_3_0.py` | L697-L735 传参形状与索引一致 | 严格校验不破坏 demo |
| 测试 | 12 个测试；`test_11` 断言 `enable=False` 空操作 | 保留 `fit` 的关闭语义 |
| 诊断键 | 现有 10 键；测试只断言 3 个 | 新增披露键为加法 |

**F-6 / F-8（代码事实）**：本 feature 可以安全地收紧校验与默认标准化，但必须在 DESIGN 中登记默认行为变更，并在 Step 9 给出 6 因子 before/after 系数 diff。

---

## 4. 综合分析

### 4.1 关键发现总结

1. **「截面 z-score」在学术 / 开源语境中指同一日期跨股票，不是跨 12 个状态变量**；把 12 个宏观变量做同日行内 z，是把变量维误当股票维。[置信度: ★★★★★，E-3 / E-4]
2. **行内 z 与含截距 OLS 精确共线**：`Σ_j z_j ≡ 0`，`rank([1,Z])=12/13`，条件数 `3.9e15`；只能保留相对信息，不能识别 12 个独立斜率。[置信度: ★★★★★，E-5]
3. **状态变量的正确 as-of 标准化是逐变量时序 z**：每个变量用自己的历史（rolling 或 expanding）估均值 / 标准差，只用 `≤ t` 的数据；先标准化再 `shift(1)`，保证回归量只用 `≤ t−1` 的信息。[置信度: ★★★★☆，E-1 / E-3 / E-8]
4. **全样本逐列 z 不是合法替代**：它使用全样本参数（前视），且只保证斜率 t / p 不变，截距与 `alpha_pvalue` 会变（数值：截距 t `17.7027 → 2.4599`）。[置信度: ★★★★★，E-6]
5. **Ferson-Schadt 1996 过度宣称成立**：当前回归缺少基准收益与交互项，只能归为 Ferson-Harvey 1991 式条件可预测性回归；FS 1996 署名应删除。[置信度: ★★★★★，E-2 / F-1]
6. **严格校验的破坏面可控**：`enable=False` 默认关闭，消费面仅 demo + 12 测试，且三者日期轴一致。[置信度: ★★★★☆，F-6 / F-7]

### 4.2 技术 landscape

| 方案 | 对象 | 前视 | 秩 / 共线性 | 系数可比性 | 结论 |
|------|------|------|------------|-----------|------|
| A. 逐变量 as-of rolling z（W=12） | 每个变量自己的历史 | 无（只用 `≤ t`） | 满秩概率高；仍需 VIF 披露 | 可比（每 1 个历史标准差） | **选择** |
| B. 逐变量 as-of expanding z | 每个变量自己的历史 | 无 | 同上 | 可比；早期窗口不稳定 | 备选（`standardize_mode='expanding'`） |
| C. 同日 12 变量行内 z | 变量维 | 无 | **秩亏**（`12/13`） | 只能解释相对信息 | **否决**（E-5） |
| D. 全样本逐列 z | 每个变量全样本 | **有** | 满秩 | 斜率 t 不变，截距变 | **否决**（E-6） |
| E. 原始量纲 + VIF / PCA | 原始变量 | 无 | 披露 / 降维 | 原始系数不可比 | 本批不采用；VIF 仅披露，PCA 登记 U-4 |

**方案 A 的「同一时间截面」含义**：不是「同一天跨变量」，而是「**同一 as-of 时点、只用该时点以前的信息**」。这既满足用户「不能用未来信息」的意图，又避免行内 z 的秩亏。

### 4.3 研究空白

- 仓内没有状态变量标准化的既有约定；本 feature 首次把口径写死为「逐变量 as-of z + 可配窗口」。
- 学术文献没有为「12 个宏观状态变量的标准化窗口」给出唯一答案；W=12 是**预注册工程默认值**（月度数据 12 个月），不是文献定论，故登记 U-2。
- 行内 z 若未来用于「单一复合状态指数」展示，需要单独定义并避免进入含截距 OLS；登记 U-3。

---

## 5. 幻觉抑制审查（Step 2 Review）

### 5.1 文献验证

| 引用 | DOI / 路径 | 验证方式 | 状态 |
|------|-----------|---------|------|
| Ferson & Harvey (1991), *JPE* 99(2), **385-415** | `10.1086/261755` | Crossref 元数据（2026-12-01 复核重取）+ Duke 公开附录摘要 | ✅ 元数据命中；**页码勘误**：初稿误写 285-315，复核改为 385-415；附录为公开稿，非期刊排版页 |
| Ferson & Schadt (1996), *JF* 51(2), 425-461 | `10.1111/j.1540-6261.1996.tb02690.x` | Crossref 元数据 + 评审 §3.6 模型式 | ✅ 元数据命中；模型式为评审原文引用 |
| Li et al. (2023), *Biometrics* | `10.1111/biom.13703` | Crossref 元数据 | ✅ 仅元数据；标题未固化，作旁证 |
| Qlib `qlib/data/dataset/processor.py` | GitHub `microsoft/qlib` | WebFetch raw 源码 | ✅ `ZScoreNorm` L174-L201 / `CSZScoreNorm` L233-L254 |
| 12 个月滚动标准化惯例 | Gupea 2025 学位论文 | WebSearch 摘要 | ⚠️ T3 线索，未回原文；不承载阻断性断言 |

### 5.2 技术声明验证

| 声明 | 来源 | 验证状态 |
|------|------|---------|
| 行内 z 满足 `Σ_j z_j ≡ 0` | 代数恒等式（E3） | ✅ 可手算复核 |
| `[1, Z]` 秩 `12/13`、条件数 `3.934e15` | E1 数值复核（2026-12-01） | ✅ 记录在案；Step 9 以单测固化 |
| 全样本逐列 z 的斜率 t / p 不变 | 固定仿射变换代数（E3） | ✅ 与 E1 读数一致 |
| 截距 t `17.7027 → 2.4599`、`max|Δp|=0.0139` | E1 数值复核（特定合成面板） | ✅ 仅对该面板成立，不外推为普适数值 |
| FS 1996 模型含基准收益与交互项 | 评审 §3.6 + DOI 元数据 | ✅ 模型式为评审原文；未回期刊排版页 |
| Qlib `ZScoreNorm` 只用 fit 区间 | 官方源码 L174-L201 | ✅ 源码注释明确 |

### 5.3 待修正项

- [x] 把台账行「截面标准化」纠正为「逐变量 as-of z-score」，理由见 §4.2。
- [x] 删除 `factor_return_regression` 的 FS 1996 署名，改为 Ferson-Harvey 1991 / Ferson 2003。
- [x] W=12 默认值的最终确认 → 已转 U-2（E4 预注册；触发条件：真实面板 warm-up 后样本不足）。
- [x] Ferson 2003 的具体版本 / 页码未核 → 已标注为「仅记号引用」，不作阻断性断言。

> 两项均已按四元块 / 标注处置，不构成「带病进入设计」。

### 5.4 异构复核记录（Step 2，2026-12-01，换模型）

- **结论**：PASS_WITH_FIXES（2×P3 已修 + 1×引用页码勘误）→ v1.1 verified。
- **复核面**：代码锚点 F-1~F-8 逐条对照当前快照全部命中（L5 / L35 / L238 / L90 / L114 / L224 / L227-230 / L265 / L268-270 / L52 / L85-86 / L398-431）；导入面复核——`StateConditionedAnalyzer` 仅 demo + `test_state_conditioned_performance.py` 消费（`test_statistical_decision_bridge.py` 命中的 `state_conditioned` 是 E10 的 `StateConditionedPrior`，不同模块，F-6 论断成立）；代数复算（零空间 `(0,1,…,1)`、`rank([1,Z])=12/13`、列 z 的 `α_new = α_old + β·m` 与斜率 t 不变）；Crossref 独立重取（FS 1996 元数据一致 JF 51(2) 425-461；**FH 1991 页码错配** 285-315 → 385-415，已在 §5.1 / §7 修正）；Qlib 源码重取（`ZScoreNorm` L174 起、fit 区间注释 L177-178；`CSZScoreNorm` L233 起、`groupby("datetime")` L253，与 E-3 / E-4 一致）。
- **P3-1（已修）**：E-5 的 `sd_j` 记号可能被误读为各变量自身时序标准差（此时零和不成立、秩亏结论不适用）→ 已改为「固定 t、跨 12 变量求值（行内共同分母）」的显式定义。
- **P3-2（已修）**：§6.1 方案 E「部分采纳」表述含糊 → 已改为「仅 VIF 半边采纳」。

---

## 6. 对设计的输入

### 6.1 可用的技术方案

1. **方案 A（选择）**：`standardize=True` 默认；`standardize_mode='rolling'`、`zscore_window=12`；逐变量 as-of z；先标准化、后 `shift(1)`；零方差窗口置 NaN。
2. **方案 B（备选）**：`standardize_mode='expanding'`；`min_periods=zscore_window`；无固定窗口，早期样本少。
3. **方案 C（否决）**：同日行内 z；秩亏，只能用于展示型复合指数（U-3）。
4. **方案 D（否决）**：全样本逐列 z；前视，截距口径变化。
5. **方案 E（仅 VIF 半边采纳）**：原始量纲 + VIF 披露——VIF 作为诊断键输出（DESIGN D8），「原始量纲直接进 OLS」的半边否决；PCA 本批不实现（U-4）。

### 6.2 关键约束

- **as-of**：标准化参数只能使用 `≤ t` 的数据；标准化在 `shift(1)` 之前完成，回归量最终只含 `≤ t−1` 的信息。
- **逐变量**：不得对 12 个变量做同日行内 z；不得引入 `Σ_j z_j ≡ 0` 的约束。
- **兼容**：`standardize=False` 必须逐值复现旧口径（raw `shift(1)` + `dropna`）；`enable=False` 保持 no-op。
- **接口**：`__init__` 只增加可选参数；`fit` / 回归方法签名不变；诊断键只增不改。
- **依赖**：零新增运行时依赖（numpy / pandas / statsmodels / scipy 已有）。
- **测试**：现有 12 个测试保持通过；新增负例覆盖形状 / 索引 / 零方差 / 前视不变量。
- **留痕**：默认行为变更写入 DESIGN、CHANGELOG 与 Step 9 的 before/after diff。
- **版本**：patch 级 `3.11.4 → 3.11.5`；六个版本锚点同步。

### 6.3 风险

| 风险 | 说明 | 缓解 |
|------|------|------|
| warm-up 缩短样本 | rolling W=12 丢掉前 11 期，再 `shift(1)` 丢 1 期 | `min_obs_per_cell` 兜底；U-2 触发条件 |
| 趋势型状态被 z 去除水平 | rolling z 对线性趋势近似常数；`test_12` 的 ramp 依赖可能失去显著性 | 保留 `standardize=False` legacy；将已知依赖测试改为平稳状态或显式 legacy |
| 低方差窗口放大 z | 窗口内标准差接近 0 时 z 爆炸 | 零方差阈值置 NaN，不产生 inf |
| 严格校验破坏外部调用 | 日期乱序 / 标签长度不符的调用方会显式失败 | 错误信息给出行数 / 首个不匹配日期；`enable=False` 不受影响 |
| 系数变化被误读为回归 bug | as-of z 的尺度随 t 变化，斜率不再是不变量 | Step 9 输出 before/after diff 并逐项归因 |
| VIF 无界 | 共线列 VIF 可能为 inf | 诊断键允许 `inf`（仓内 `regime_persistence` 已有先例），不抛异常 |

### 6.4 未决项登记（四元块）

> 形态权威定义见 `SPEC_PROCESS.md`「迭代收敛与未决项登记」节；本模板只引不复制。

- **U-1 标准化对象：同日行内 z vs 逐变量 as-of z**（**本轮关闭**）
  - **判据**：用户裁决明确对象；且对 12 变量行内 z 的秩亏给出代数证明与数值读数。
  - **触发条件**：无（已关闭）；若未来下游要求「单一复合状态指数」，按 U-3 重开。
  - **当前倾向**：逐变量 as-of z（方案 A）；行内 z 仅可用于展示型复合指数。
  - **证据等级**：用户裁决（2026-12-01）+ E3 代数 + E1 数值。

- **U-2 默认窗口 W=12 是否足够**
  - **判据**：真实 12 状态面板上，warm-up 后每个因子的回归样本仍 ≥ `min_obs_per_cell`，且 6 因子系数方向可解释。
  - **触发条件**：首次真实面板回测，或任一因子 warm-up 后样本 < `min_obs_per_cell`。
  - **当前倾向**：rolling W=12（月度口径）；不足时改 expanding 或按因子披露。
  - **证据等级**：E4（预注册工程默认值）。

- **U-3 行内 z 是否作为展示型复合指数**
  - **判据**：下游明确需要单一 state index，且该指数不进入含截距 OLS。
  - **触发条件**：下游提出 composite state index 需求，或现有报告需要单一状态评分。
  - **当前倾向**：本批不实现；若实现，必须披露「仅相对信息、不可与截距同时识别」。
  - **证据等级**：E3（秩亏证明）+ E4（产品判断）。

- **U-4 VIF 阈值与 PCA 是否升级为主流程**
  - **判据**：标准化后 `state_vif_max` 持续 > 10，或条件数 > `1e3`，且回归系数符号不稳定。
  - **触发条件**：`get_diagnostics()` 的 VIF 读数越线（可机械识别）。
  - **当前倾向**：仅披露 VIF；PCA 本批不实现。
  - **证据等级**：E4（阈值惯例）。

- **U-5 真实面板 before/after 系数 diff 的解释边界**
  - **判据**：6 因子定向面板上完成逐项归因（尺度变化 / 样本变化 / 共线性变化）。
  - **触发条件**：Step 9 实施完成、产出 before/after 快照。
  - **当前倾向**：把 diff 作为「默认行为变更」证据，不据此回调窗口。
  - **证据等级**：E4（实施期取证）。

> **净进展**：本轮关闭 U-1，新开 U-2~U-5（均带可机械识别的触发条件），满足「关闭 ≥1 或新开 ≥1 且带触发条件」。

---

## 7. 参考文献

1. Ferson, W. E., & Harvey, C. R. (1991). The Variation of Economic Risk Premiums. *Journal of Political Economy*, 99(2), 385-415. DOI: [10.1086/261755](https://doi.org/10.1086/261755). （T1；期刊元数据已核 + 2026-12-01 复核重取；公开附录脚注用于「条件标准化」定义）
2. Ferson, W. E., & Schadt, R. W. (1996). Measuring Fund Strategy and Performance in Changing Economic Conditions. *Journal of Finance*, 51(2), 425-461. DOI: [10.1111/j.1540-6261.1996.tb02690.x](https://doi.org/10.1111/j.1540-6261.1996.tb02690.x). （T1；元数据已核；模型式见评审 §3.6）
3. Ferson, W. E. (2003). Tests of Multifactor Pricing Models, Volatility Bounds and Portfolio Performance. In *Handbook of the Economics of Finance*, Vol. 1B, Elsevier. （仓内既有记号引用；本轮未新增版本 / 页码核验）
4. Li, Z., et al. (2023). *Biometrics*. DOI: [10.1111/biom.13703](https://doi.org/10.1111/biom.13703). （T1 旁证；仅 DOI 元数据，标题未固化）
5. Microsoft Qlib. `qlib/data/dataset/processor.py` — `ZScoreNorm` L174-L201, `CSZScoreNorm` L233-L254. https://github.com/microsoft/qlib/blob/main/qlib/data/dataset/processor.py. （T1 官方源码）
6. Gupea 2025 学位论文（Dichtl et al. 2019 的 12 个月滚动标准化复述）. （T3 线索；未回原文，不承载阻断性断言）
7. 计量教材 / 技术说明：虚拟变量陷阱（`k` 个哑变量 + 截距的精确共线性）. （T3 工程反例）

---

**Review 签字**: _________ 日期: _________
