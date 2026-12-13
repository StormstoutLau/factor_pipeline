# 调研文档：IPCA / DML / 贝叶斯收缩研究分支（P-030 / Wave 2）

---
id: p030-ipca-dml-bayesian-research-RESEARCH
type: design
version: 1.2
status: verified
date: 2026-12-08
depends: [p030-ipca-dml-bayesian-research-SESSION, p028-eiv-applicability-audit-SESSION, p029-reverse-causality-diagnostics-RESEARCH]
upstream: null
---

> **Feature**：Wave 2 研究分支——IPCA（Kelly-Pruitt-Su 2019）、DML（Chernozhukov et al. 2018）、贝叶斯收缩（Kozak-Nagel-Santosh 2020 等）的**数据 / 依赖 / 可识别性**评估。独立 research 批次，不接生产、不新增 τ 消费者、默认零新增依赖。
> **状态**：verified（v1.2，2026-12-09：Step 8 互链回填 §10.1，正文结论零改动；v1.1，2026-12-08：Step 2 独立复核 PASS_WITH_FIXES——0×P1 / 1×P2 / 4×P3，S2-1~S2-5 已订正，记录 §10；v1.0 为 Step 1 调研）
> **Spec 步骤**：Step 1-2
> **批次档位**：**T3**（Layer-0 研究 / 文档，零代码）；Stage B 实施若获裁决通过，另立 **T1**
> **基线**：v3.17.1，全量 **2554 passed / 36 skipped / 0 failed**（`out/p029_step9_full.log`）
> **输入依据**：[P-030 SESSION](SESSION.md)（立项 2026-12-08）；[内生性治理分析 §12.7 Wave 2](../../docs/analysis/ENDOGENEITY_PREMIUM_GOVERNANCE_ANALYSIS.md#L545-L562)；[P-028 审计](../p028-eiv-applicability-audit/SESSION.md)；[EIV 构造敏感性](../../docs/analysis/EIV_SENSITIVITY_P028.md)

---

## 1. 调研目标

1. **数据与依赖**：当前仓库的真实面板（因子 / 价格 / 收益）与已锁定的依赖栈，是否足以支撑 IPCA、DML、贝叶斯收缩三类方法？是否需要新增依赖？
2. **可识别性**：在本数据条件（N≈5684、T≈1464 日 / 68-73 月、真实因子池 6-12 个）下，三方法各自「能识别什么、不能识别什么」？哪些必须判「不可行」而非强行代理？
3. **边界**：如何确保研究结果不替代 P-028 的披露结论、不进入 τ 决策、不污染默认路径？Stage B 的最小形态是什么？

**范围**：静态读码 + 既有工件读数 + 外部文献锚点 + 解析推演；不写实现、不改代码、不执行仓内脚本（工作区 untrusted，见 §7 F3/F5）。

**排除**：因果结构识别（P-028 已裁决外部 IV 不可得）；PIT 数据侧修复（P-029 G-5 转入独立批次）；行业 / 风格控制（行业 / barra 止于 2023-06，P-026 blocked）。

---

## 2. 调研方法

### 2.1 通道与工具

| 通道 | 用途 | 查询 / 读取 |
|---|---|---|
| 本仓检索（Grep / Read / Glob） | 代码事实、数据清单、依赖 | `ipca` / `double.?machine` / `\bdml\b` / `bayes` / `shrink` / `treatment` / `construction_id` / `premium_stage` / `multifactor` |
| 既有工件 | 数据面读数（不重复执行） | `out/p029_reverse_causality.json`、`out/eiv_sensitivity_p028.json`、`E:\Ashare_data\_converted\manifest.json`、`docs/analysis/DATA_LAYER_GOVERNANCE_REVIEW.md` |
| Crossref（`mcp_paper-search`） | DOI 元数据 | E-6 / E-7 直接命中；E-1~E-4 的 Elsevier / Wiley DOI 经 WebSearch 降级解析 |
| WebSearch | 出版社 / RePEc / 官方页 | E-1~E-4 卷期页码与 DOI |

### 2.2 降级链（F3）

- **Crossref DOI 直查不稳定**：`get_crossref_paper_by_doi` 对多条 Elsevier DOI 返回 `{}`（E-1 首次猜测的 `10.1016/j.jfineco.2019.05.009` 实际解析为 **另一篇** JFE 论文——King 2019, 134(3):736-760）；Crossref 标题检索对 E-1 / E-3 / E-4 部分返回空。
- **降级路径**：WebSearch 命中出版社 / RePEc / replication 页面，取得完整卷期页码 + DOI；E-5 复用仓内 2026-11-18 的 Crossref 复核记录；E-6 / E-7 由 Crossref 直接命中。
- **结论**：7/7 条外部锚点至少一条通道可解析，无「工具失败静默跳过」；E-1 的 DOI 纠错过程按 F4 记录（**不得沿用首次猜测 DOI**）。通道表现随时间漂移：Step 2 复核时 E-1 / E-3 DOI 直查均成功、仅 E-7 返回空——以复核时通道表现为准，降级链结论不变（S2-3）。

### 2.3 调研范围

- 代码基线：v3.17.1（P-037 收口后）；读取日 **2026-12-08**。
- 外部文献：只收方法学一手来源（T1 定义级 / 摘要级）；不引用二手综述转述数字。
- 探针：**未执行**（工作区 untrusted）；以静态读码 + 既有工件替代，探针需求登记为 Stage B 前置（§6 U-8 / §7 F5）。

---

## 3. 调研发现

### 3.1 本仓代码事实（F-1~F-10）

| # | 事实 | 证据（文件:行） |
|---|---|---|
| F-1 | `PremiumEstimator` 是**单因子**逐期横截面 OLS（`r_{i,t}=α_t+β_t·f_{i,t−1}+ε`）+ Epanechnikov 核平滑；无多因子联合估计、无载荷模型 | [factor_health/__init__.py](../../modules/factor_health/__init__.py#L77-L110)、[#L229-L266](../../modules/factor_health/__init__.py#L229-L266) |
| F-2 | `estimate_with_errors` 提供 HAC（Newey-West / Bartlett）标准误（逐期 + 均值），但 `diagnose` 只消费点估计（P-028 F-2）；无贝叶斯后验 / 联合协方差输出 | [factor_health/__init__.py](../../modules/factor_health/__init__.py#L112-L205)、[P-028 SESSION §1](../p028-eiv-applicability-audit/SESSION.md) |
| F-3 | Layer 3 诊断（`FactorHealthDiagnoser`）**未接入** `pipelines_v2` 生产编排；E3 / E5 / E6 全部 opt-in（P-028 F-8） | [pipelines_v2.py L546/L574/L583](../../pipelines_v2.py#L546-L583)；[P-028 SESSION §1](../p028-eiv-applicability-audit/SESSION.md) |
| F-4 | `endogeneity_estimators` 是 **T×N 面板时序**估计器（Profile GMM / IVX / Regularized DOLS / PFGMM），统一返回残留威胁 τ；`enable_endogeneity_estimators=False` 默认关；**不是**资产定价因子模型，也不含 IPCA / DML | [endogeneity_estimators/core/base.py](../../modules/endogeneity_estimators/core/base.py#L31-L112)、[endogeneity_estimators/\_\_init\_\_.py](../../modules/endogeneity_estimators/__init__.py#L1-L31)、[pipelines_v2.py L583](../../pipelines_v2.py#L583) |
| F-5 | 全仓**无 IPCA / DML 实现**：`ipca` 0 命中；`double.?machine` / `\bdml\b` 0 命中；`treatment` 命中两类**非因果**语义——①「outlier treatment」（缩尾，[data_diagnoser.py L221/L233](../../modules/factor_adaptive_winsor/core/data_diagnoser.py#L221-L233)）；② [factor_significance.py L62-63/L172-175](../../backtest/factor_significance.py#L62-L175) 的**双重 Lasso treatment 轮询**（O4.9.4，Belloni-Chernozhukov-Hansen 2014 PDS；被检验因子当 `treatment D_k`，另见 L20/L91/L146）——②是仓内**最接近 DML 语义的可复用件**，但 `D_k` 是被检验因子的角色，不是可干预的因果 treatment | Grep（2026-12-08；Step 2 复核 S2-1 补全 backtest/ 检索面） |
| F-6 | 现有 `shrinkage` 仅指 Ridge 正交化的 **Ledoit-Wolf 协方差收缩**（λ 选择），不是 SDF 系数先验；无贝叶斯定价 / 后验采样实现 | [factor_orthogonalizer/core/ridge.py L97-L102](../../modules/factor_orthogonalizer/core/ridge.py#L97-L102)；Grep `bayes` 仅命中 `BayesianFactorClassifier`（语义分类器） |
| F-7 | `construction_id` / `premium_stage` 在 `*.py` **0 命中**，仅存在于文档 / 分析报告（P-028 / P-027 口径） | Grep（2026-12-08）；[EIV_SENSITIVITY_P028.md L110](../../docs/analysis/EIV_SENSITIVITY_P028.md#L110)、[TAU_FUSION_STAGE1_P027.md L6](../../docs/analysis/TAU_FUSION_STAGE1_P027.md#L6) |
| F-8 | **无多因子联合溢价 / SDF 模块**：`backtest/` 无 `multifactor` 命中；现有溢价均为逐因子单变量 λ̂ | Grep（2026-12-08）；F-1 |
| F-9 | P-029 的 PIT 缺陷由数据输入继承：`list_date` 违例 **1682/5569**、`factor_as_of` 缺失、`provenance` unknown、early share **1.05%**（>1% 阈值）；任何研究性估计都继承该口径缺陷；**已登记 P-048（2026-12-08，T3 立项）** | [p029_reverse_causality.json L296-L381](../../out/p029_reverse_causality.json#L296-L381)；[P-048 SESSION](../p048-pit-data-repair/SESSION.md) |
| F-10 | P-030 当前为**零代码 T3**；默认路径（`fit/transform`、pipeline、τ 融合）无任何 P-030 相关调用点 | 本批写入范围自证；F-3 / F-4 |

### 3.2 数据面事实（D-1~D-6）

| # | 事实 | 读数 / 证据 |
|---|---|---|
| D-1 | 构造因子（日频宽面板）：`current_ratio` / `debt_ratio` / `LT_debt_ratio` 均 **1464×6231**（2020-01-02~2026-01-15），NaN 16.91% / 16.91% / 18.68%；`ocf_yoy_processed` **1190×6507**（2020-01-02~2025-12-22），NaN 11.71% | `E:\Ashare_data\_converted\manifest.json`（6 条记录逐字段读取） |
| D-2 | 量价因子（月频宽面板）：`UTR_turnover` **72×5659**（2020-02-29~2026-01-31，NaN 0）；`UTR_turnover_new` **73×5686**（~2026-02-28，NaN 13.86%） | 同上 |
| D-3 | 行情 / 辅助：`stock_close.pkl` **1475×5688**（2020-01-02~2026-01-30）；`list_date_df.pkl` **5797×1**；`stock_ind.pkl` 至 **2023-06-13**；`barra_df_tl.pkl` 至 **2023-05-31** | [P-029 RESEARCH D-3](../p029-reverse-causality-diagnostics/RESEARCH.md)（全读数）；[DATA_LAYER_GOVERNANCE_REVIEW.md L89](../../docs/analysis/DATA_LAYER_GOVERNANCE_REVIEW.md#L89)（list_date 5797×1） |
| D-4 | 对齐后研究面板（P-029）：**1464 日 × 5684 股**（2020-01-02~2026-01-15）；月频溢价有效样本 **68-70 个月**（EIV 敏感性），λ̂ 非空 **73 个月** | [p029_reverse_causality.json L275-L295](../../out/p029_reverse_causality.json#L275-L295)、[eiv_sensitivity_p028.json L34-L47](../../out/eiv_sensitivity_p028.json#L34-L47) |
| D-5 | **频率错配**：4 个构造因子为日频，2 个换手因子为月频；联合特征面板 `X_{i,t}` 必须裁决「月频子样本」或「日频 + 月中转填充（PIT 风险）」 | D-1 / D-2；§6 U-6 |
| D-6 | 真实因子池规模：`_converted` 中 **6 个因子文件**（4 构造 + 2 换手）；P-032/P-033 的「6 因子真实面板」为 **6 个价格派生因子**（momentum_1m / reversal_1w / volatility_1m / amihud_1m / momentum_3m / high_52w）。合并候选池约 12 个，但组内高度重叠（momentum_1m 与 momentum_3m、三个债务比率同源） | `E:\Ashare_data\_converted\manifest.json`；[verify_layer3_hac_real.py L52-L60](../../scripts/verify_layer3_hac_real.py#L52-L60)、`out/p032_label_snapshot_before.json`（6 条 `"factor"` 记录） |

### 3.3 依赖面事实（P-1~P-3）

| # | 事实 | 证据 |
|---|---|---|
| P-1 | 核心依赖已含 numpy / pandas / scipy / statsmodels / scikit-learn；IPCA（numpy ALS）、DML（sklearn nuisance + 自实现 cross-fitting）、贝叶斯（scipy 共轭 / Laplace）均**无需新增运行时依赖** | [pyproject.toml L25-L38](../../pyproject.toml#L25-L38) |
| P-2 | 锁文件实测：numpy **2.1.3** / pandas **2.2.3** / scipy **1.15.3** / statsmodels **0.14.6** / scikit-learn **1.7.2**（Py<3.11）、**1.9.1**（Py≥3.11） | [requirements.lock L626/L704/L1062/L1095/L1140/L1334](../../requirements.lock#L626-L1334) |
| P-3 | extras 仅 semantic / backtest / garch / optimizer / calib / dev / all；**无需新增 extra** | [pyproject.toml L40-L57](../../pyproject.toml#L40-L57) |

### 3.4 外部文献锚点（E-1~E-7，读取日 2026-12-08）

| # | 文献 | 出处 / DOI | 对本批用途 | 验证通道 |
|---|---|---|---|---|
| E-1 | Kelly, B. T., Pruitt, S. & Su, Y. *Characteristics Are Covariances: A Unified Model of Risk and Return* | JFE **134(3):501-524**（2019）；DOI **10.1016/j.jfineco.2019.05.001** | IPCA 定义：载荷为特征的线性函数 `β_{i,t}=Γ'z_{i,t}`，交替最小二乘（ALS）；K 选择与特征跨度是识别关键 | WebSearch（ASU Pure / T&F 引文）；**首次猜测 DOI `.05.009` 实为另一篇论文，已纠错** |
| E-2 | Chernozhukov, V., Chetverikov, D., Demirer, M., Duflo, E., Hansen, C., Newey, W. & Robins, J. *Double/Debiased Machine Learning for Treatment and Structural Parameters* | Econometrics Journal **21(1):C1-C68**（2018）；DOI **10.1111/ectj.12097** | DML 定义：低维目标 θ + 高维 nuisance；Neyman 正交 + cross-fitting；需要明确 treatment / outcome / 识别假设 | WebSearch（Wiley / OUP 官方页） |
| E-3 | Kozak, S., Nagel, S. & Santosh, S. *Shrinking the Cross-Section* | JFE **135(2):271-292**（2020）；DOI **10.1016/j.jfineco.2019.06.008** | 贝叶斯 / 收缩 SDF：对大量特征系数施加经济先验，样本外稳健；收缩在 K 较大时才有空间 | WebSearch（RePEc / replication 报告）；Crossref 标题检索空 |
| E-4 | Feng, G., Giglio, S. & Xiu, D. *Taming the Factor Zoo: A Test of New Factors* | JF **75(3):1327-1370**（2020）；DOI **10.1111/jofi.12883** | 高维因子 zoo 的双重选择 / 遗漏变量稳健检验；LASSO 选择不稳定 | WebSearch（Wiley / AFA 官方页） |
| E-5 | Giglio, S., Liao, Y. & Xiu, D. *Thousands of Alpha Tests* | RFS **34(7):3456-3496**（2021）；DOI **10.1093/rfs/hhaa111** | 因子模型调整的 alpha 多重检验（遗漏因子 / 弱因子稳健） | 仓内 2026-11-18 Crossref 复核（[证据链 L167](../../docs/research/RESEARCH_STAT_EVIDENCE_CHAIN.md#L167)） |
| E-6 | Gu, S., Kelly, B. & Xiu, D. *Empirical Asset Pricing via Machine Learning* | RFS **33(5):2223-2273**（2020）；DOI **10.1093/rfs/hhaa009** | ML 资产定价基准；严格样本外协议；树 / NN 优于线性 | Crossref DOI 直接命中 |
| E-7 | Harvey, C. R. & Liu, Y. *Lucky Factors* | JFE **141(2):413-435**（2021）；DOI **10.1016/j.jfineco.2021.04.014** | 因子选择与 bootstrap；单因子显著性需多重检验校准 | Crossref 标题检索命中 |

> **引用边界**：E-1 / E-2 / E-3 / E-4 / E-7 为定义级 / 摘要级取证；未逐式复刻论文证明。E-5 为仓内既有复核，E-6 为 Crossref 直接命中。

### 3.5 静态可识别性推演（R-1~R-6）

> 本节为**解析推演**，不是实测读数；探针未执行（§7 F5）。推演只用于判断「方法是否值得进入 Stage B」，不承载定价结论。

| # | 方法 | 推演 | 判定 |
|---|---|---|---|
| R-1 | IPCA | 观测数 `N·T ≈ 5684×1464 ≈ 8.3M`；K=3、P=6 时参数量约 `N·K + T·K + K·P ≈ 17.1k + 4.4k + 18`，统计上高度可识别（注：标准 IPCA 中 `β_{i,t}=Γ'z_{i,t}` 使 N·K 载荷非独立自由参数，严格自由参数 ≈ `T·K + K·P ≈ 4.4k`；此处按保守上界计，Step 2 S2-2 注记，不影响结论）。**但**：① K 无监督信号（无自然信息准则锚点）；② P=6-12（含现算价格派生因子）远小于典型 IPCA 应用（P≈30-100+），特征跨度窄；③ 当特征恒定时 IPCA 退化为收益面板 PCA——本数据很可能接近该退化端；④ 因子间共线（三个债务比率同源、momentum_1m 与 momentum_3m 重叠）会放大载荷旋转不确定性 | **有条件可行**（研究性）：需预注册 K、做 PCA 对照、披露退化风险 |
| R-2 | IPCA 数据质量 | 构造因子 NaN 16.9%-18.7%；换手因子月频；PIT 缺陷（F-9）；缺失更可能集中在小市值 / 新股，非 MCAR → 对齐后样本存在选择偏差。日频 T=1464 足够，但月频联合面板仅 68-73 期 | 可行但须披露；缺失机制不解决 |
| R-3 | DML | DML 的目标是低维因果 / 结构参数 θ；本场景「因子暴露 → 未来收益」是**连续特征关联**，不是可干预 treatment：① 仓内无因果 treatment 变量（`treatment` 仅缩尾语义，与 [factor_significance.py](../../backtest/factor_significance.py#L62-L63) 双重 Lasso 的「被检验因子当 D_k」角色——后者是 PDS 显著性检验，不是因果干预）；② 无随机化 / 自然实验 / 政策冲击；③ 无有效 IV（P-028 已裁决外部 IV 不可得）；④ 条件 ignorability 不可辩护（同时驱动暴露与收益的公司特征正是缺失的混杂）。改用「暴露分位数」或「高暴露组合」做 D 只是重新包装，不改变识别问题。**注（Step 2 S2-1）**：若未来做「正交化显著性推断」（非因果），仓内 PDS 双重 Lasso 是最接近的可复用锚点 | **不可行**（因果识别）：不得以代理口径强行实现 |
| R-4 | 贝叶斯收缩 | K=6（诊断面板）至多约 12（合并转换因子 + 价格派生因子）、月频 T≈68-73；单参数信息量 `T/K ≈ 6-11`，OLS 已可估。KNS 型先验收缩的收益来自 `K` 远大于 `T` 的高维设定；本数据下先验对后验的影响有限。可行形态只剩「先验敏感性研究」（无信息 vs 弱信息 vs 经济先验），信息增益低，且经济先验来源不可辩护 | **有条件可行（低信息增益）**：仅先验敏感性，不宣称定价改进 |
| R-5 | 因子共线 / 方向 | `current_ratio` / `debt_ratio` / `LT_debt_ratio` 同源，可能高度相关甚至近似共线；价格派生因子中 `momentum_1m` 与 `momentum_3m` 高度重叠；`volatility_1m` / `amihud_1m` 在 `build_factors` 中已取负号定向。联合模型（IPCA / 贝叶斯）必须先做相关矩阵与秩筛查，否则载荷不可解释 | 需 Stage B 前置探针（U-8） |
| R-6 | 多重检验 | 真实因子池仅 6 个，E-4 / E-5 / E-7 的多重检验压力远小于「因子动物园」场景；但这不构成「小池子即可忽略选择偏差」的理由——研究结论仍须标注「未经多重检验校准」 | 披露义务，不是阻断项 |

---

## 4. 三方法评估总表（验收标准①）

| 维度 | IPCA | DML | 贝叶斯收缩 |
|---|---|---|---|
| **数据要求** | 特征面板 `X_{i,t}` + 前瞻收益 `r_{i,t+1}`；N 大、K 小、P 中等 | treatment `D`、outcome `Y`、控制 `X`、cross-fitting 折数 | K 个因子的联合溢价 / 协方差；先验可辩护 |
| **本仓匹配** | 面板齐（1464×5684），但 P=6-12、月频仅 68-73 期、频率错配、PIT 缺陷 | **无 treatment**；无 IV；无干预场景 | K=6-12、T≈68-73；无联合溢价模块（F-8） |
| **依赖路径** | numpy ALS 自实现（零新增） | sklearn nuisance + 自实现 cross-fitting（零新增） | numpy/scipy 共轭先验或 Laplace（零新增） |
| **可识别性** | 统计可识别；K / 旋转 / 退化端不可识别 | **不可识别**（因果参数无定义） | 可估；收缩增益有限 |
| **主要风险** | K 选择事后调参；PCA 退化；共线；PIT 继承 | 把关联冒充因果；代理 treatment 不可辩护 | 先验事后调参；低信息增益被包装成「改进」 |
| **Step 1 倾向** | **有条件可行**（研究性） | **不可行** | **有条件可行（低信息增益）** |
| **Stage B 建议** | 可进入（K 预注册 + PCA 对照） | 不进入 | 可进入（仅先验敏感性）或裁剪 |

> **裁决权在 Step 3-4**：本表是调研结论，不是最终裁决；Step 2 独立复核后可修订。

---

## 5. 结论与边界

1. **零新增依赖可行**（P-1~P-3）：三方法均可落在既有 numpy / scipy / statsmodels / scikit-learn 上；若 Stage B 出现必须新增的依赖，只能以 extra 单独立项。
2. **DML 在本数据下不可行**：没有可辩护的 treatment / 识别假设；强行实现只会产生「伪因果」读数，违反 SESSION §3.4 的诚实性约束。
3. **IPCA 与贝叶斯收缩只能作为研究性估计**：不替代 P-028 的「披露 + 构造敏感性」结论，不进入 τ 决策，不宣称结构因果识别。
4. **PIT 缺陷继承**（F-9）：所有研究读数必须带 `disclosure`（PIT not_supported、行业 / barra 止于 2023-06、构造口径固定）。研究结论的证据等级为「研究级」，不得写成生产结论。
5. **默认路径零变更**：Stage B 若立项，只允许独立 `scripts/` + `tests/`，不接 `fit/transform`、不加 pipeline 开关、不新增 τ 消费者（验收②③④）。

---

## 6. 未决项登记（四元块）

| # | 未决项 | 判据 | 触发条件 | 当前倾向 | 证据等级 |
|---|---|---|---|---|---|
| U-1 | DML 的 treatment / 识别假设是否存在 | Step 2 复核 §3.5 R-3；若确认无 treatment → 关闭 | Step 2 | **关闭（不可行）** | 静态读码 + P-028 |
| U-2 | IPCA 的 K 选择规则 | DESIGN 预注册 K∈{1,2,3}、信息准则或 PCA 对照；禁止看结果调 K | Step 3 | 预注册 + PCA 对照 | 解析推演 |
| U-3 | 贝叶斯先验形态与事后调参边界 | DESIGN 写死先验族与敏感性网格；经济先验须有来源 | Step 3 | 弱信息先验 + 敏感性网格；不造经济先验 | 解析推演 |
| U-4 | 是否允许新增 extra 依赖 | 复核 P-1~P-3 | 已具备关闭条件 | **关闭（不需要）** | 锁文件 |
| U-5 | Stage B 是否单独立 T1 | 裁决通过的方法数 + 脚本规模 | Step 3 | 建议单独立 T1 | 判断 |
| U-6 | 日频构造因子 vs 月频换手因子的频率口径 | DESIGN 二选一：月频子样本（推荐，匹配溢价期限）或日频 + 月中转填充（PIT 风险披露） | Step 3 | 月频子样本；日频仅用于诊断 | D-1/D-2/D-5 |
| U-7 | PIT / 数据缺陷的披露口径 | 工件 `meta.disclosure` 必含 PIT 状态、行业窗口、构造口径 | Step 3 | 强制披露，不修复数据 | F-9 |
| U-8 | 因子共线 / 方向筛查 | Stage B 前置探针：相关矩阵、条件数、秩；量价因子定向核对 | Stage B 启动前 | 先探针后建模 | R-5 |
| U-9 | IPCA 的特征集：仅 6 个转换因子（P=6）或加入现算价格派生因子（P≈12） | DESIGN 固定特征清单与构造口径 | Step 3 | 固定清单，纳入价格派生因子但披露构造依赖 | D-6 |

---

## 7. 幻觉抑制与引用验证

### 7.1 F1/F2 来源版本

- 外部文献以 DOI + 卷期页码为来源版本（§3.4）；本仓文件以「路径 + 行号」为来源版本（§3.1~3.3）。
- 读取日：2026-12-08。

### 7.2 F3 降级链

- 见 §2.2。Crossref DOI 直查对部分 Elsevier DOI 返回空；E-1 首次猜测 DOI 解析为错误论文（King 2019），已用 WebSearch 纠错为 `.05.001`。**不得沿用猜测 DOI**。
- 探针通道降级：工作区 untrusted → **未执行** `out/p030_probe.py`（未创建）；数据面改用既有工件（P-029 PIT 读数、P-028 EIV 读数、manifest.json）。

### 7.3 F4 引用验证表

| 引用 | DOI | 验证方式 | 状态 |
|---|---|---|---|
| E-1 Kelly-Pruitt-Su 2019 | 10.1016/j.jfineco.2019.05.001 | WebSearch：ASU Pure 页面（134(3):501-524）+ 多篇引文页面一致；首次猜测 DOI `.05.009` 被证伪 | ✅ 已验证（定义级） |
| E-2 Chernozhukov et al. 2018 | 10.1111/ectj.12097 | WebSearch：Wiley 官方页 + OUP 期次页（21(1):C1-C68） | ✅ 已验证（定义级） |
| E-3 Kozak-Nagel-Santosh 2020 | 10.1016/j.jfineco.2019.06.008 | WebSearch：RePEc 记录 + replication 报告（135(2):271-292） | ✅ 已验证（定义级） |
| E-4 Feng-Giglio-Xiu 2020 | 10.1111/jofi.12883 | WebSearch：Wiley 官方页 + AFA 期次页（75(3):1327-1370） | ✅ 已验证（定义级） |
| E-5 Giglio-Liao-Xiu 2021 | 10.1093/rfs/hhaa111 | 仓内 Crossref 复核 2026-11-18（RFS 34(7):3456-3496） | ✅ 已验证（仓内既有） |
| E-6 Gu-Kelly-Xiu 2020 | 10.1093/rfs/hhaa009 | Crossref DOI 直接命中（RFS 33(5):2223-2273） | ✅ 已验证 |
| E-7 Harvey-Liu 2021 | 10.1016/j.jfineco.2021.04.014 | Crossref 标题检索命中（JFE 141(2):413-435） | ✅ 已验证 |

### 7.4 F5 先失败记录

- **N/A（零代码）**：本步不写实现、不改代码、不跑测试。
- **探针未执行披露**：工作区标记 untrusted，禁止执行仓内脚本；`out/p030_probe.py` 未创建。Stage B 启动前需在受信环境补跑 U-8（共线 / 条件数 / 缺失机制）与 K 选择探针。

### 7.5 技术声明验证

| 声明 | 来源 | 状态 |
|---|---|---|
| 无 IPCA / DML 实现 | Grep 全仓 | ✅ 已读码（0 命中） |
| `treatment` 无因果语义 | Grep `modules/`，仅缩尾语境 | ✅ 已读码 |
| 现有 shrinkage 为 Ledoit-Wolf 协方差收缩 | `ridge.py` L97-102 | ✅ 已读码 |
| 溢价估计为单因子单遍 | `factor_health` L77-110 / L229-266 | ✅ 已读码 |
| 数据形状 / 日期 / NaN | `manifest.json` | ✅ 已读（6/6 文件） |
| PIT 缺陷读数 | `out/p029_reverse_causality.json` | ✅ 既有工件（P-029 实测） |
| 月频有效样本 68-70 / λ 非空 73 | `out/eiv_sensitivity_p028.json` | ✅ 既有工件（P-028 实测） |

---

## 8. 对 Step 2-4 的输入

### 8.1 Step 2（独立复核）重点

1. DOI 元数据独立重解 7/7（作者 / 年份 / 卷期 / 页码至少两项一致）；重点复核 E-1 的 `.05.001` 与 E-3 的 `.06.008`。
2. 代码锚点回源：F-1~F-10 的路径 / 行号是否命中；`ipca` / `dml` / `treatment` / `multifactor` 的 0 命中是否可复现。
3. 评估表（§4）是否把「解析推演」误写为实测；R-1~R-6 是否越界为定价结论。
4. U-1 / U-4 的关闭是否有充分证据；U-6 / U-8 / U-9 是否遗漏。

### 8.2 Step 3-4（裁决）需拍板

- D-1：DML 是否正式判「不可行、不进入 Stage B」。
- D-2：IPCA 是否进入 Stage B；K 预注册规则与特征清单（U-2 / U-9）。
- D-3：贝叶斯收缩是否进入 Stage B；若进入，仅限先验敏感性（U-3）。
- D-4：Stage B 是否单独立 T1、脚本边界与测试预算（U-5）。
- D-5：频率口径（U-6）与披露模板（U-7）。

---

## 9. Step 1 调研记录（2026-12-08）

- **代码读取**：`modules/factor_health/__init__.py`（PremiumEstimator / estimate_with_errors / _cross_sectional_betas_and_se / _hac_long_run_variance）；`modules/endogeneity_estimators/`（base + 四估计器清单）；`modules/factor_orthogonalizer/core/ridge.py` L85-130；`pipelines_v2.py` 开关行与估计器接线；`scripts/verify_layer3_hac_real.py` L52-60。
- **数据读取**：`E:\Ashare_data\_converted\manifest.json`（6 条逐字段）；`out/p029_reverse_causality.json`（meta + pit）；`out/eiv_sensitivity_p028.json`（params + momentum_1m 段）；`out/p032_label_snapshot_before.json`（6 条 factor）。
- **文献解析**：Crossref DOI 直查（E-6 命中 / E-1 猜测 DOI 解析为 King 2019 证伪）→ WebSearch 降级（E-1~E-4 全命中）；E-5 沿用仓内 2026-11-18 复核。
- **降级链**：Crossref DOI 直查对部分 Elsevier DOI 返回 `{}`；探针未执行（工作区 untrusted），数据面改用既有工件。
- **FALSIFIED**：E-1 首次猜测 DOI `10.1016/j.jfineco.2019.05.009`（实际为 King 2019, JFE 134(3):736-760）→ 纠错为 `.05.001`。
- **下一步**：~~Step 2 独立只读子代理复核~~ → **Step 2 已完成**（见 §10）。

## 10. Step 2 独立复核记录（2026-12-08）
**方式**：独立只读子代理（general-purpose，未参与撰写、未改写文件）执行 DOI 元数据独立重解（7/7）、代码锚点回源（F/D/P 全部 19/19 命中）、算术复核（N·T=8,321,376；21,462）、方法口径与三方一致性检查、互链抽查 12 条。**判定 PASS_WITH_FIXES（0×P1 / 1×P2 / 4×P3）**，主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S2-1 | **P2** | F-5 声明「treatment 仅命中 outlier treatment」不完整：[factor_significance.py L20/L62-63/L91/L146/L172-175](../../backtest/factor_significance.py#L62-L175) 存在**双重 Lasso treatment 轮询**（Belloni-Chernozhukov-Hansen 2014 PDS，被检验因子当 `D_k`）；Step 1 的 `treatment` 检索面只覆盖 `modules/`，漏 `backtest/`。主代理回源 Grep 证实 8 行命中属实 | 订正 F-5（补②类命中 + 「最接近 DML 语义的可复用件」披露）与 R-3 ①；**「无因果 treatment」结论不变**（`D_k` 是被检验因子角色，PDS 是显著性检验非因果干预）；§8.2 D-1 裁决输入同步成立 |
| S2-2 | P3 | R-1 的 N·K 项在标准 IPCA（β=Γ'z）下非独立自由参数（严格 ≈ T·K+K·P ≈ 4.4k）；RESEARCH 口径为保守上界 | R-1 加注记，结论不变 |
| S2-3 | P3 | §2.2 称多条 Elsevier DOI 直查返回空；复核时 E-1/E-3 直查均成功、仅 E-7 返回 `{}`——通道时点差异 | §2.2 加「以复核时通道表现为准」注 |
| S2-4 | P3 | D-3 首引用 DATA_LAYER_GOVERNANCE_REVIEW.md L84-L89 不含 stock_close/stock_ind/barra 读数（仅 L89 list_date 有效） | 引用改为 P-029 RESEARCH D-3（L80）为主 + 数据治理复审 L89（list_date）为辅 |
| S2-5 | P3 | SESSION §5.3 探针计划正文未就地标注「未执行」（仅 §0/§8 披露） | SESSION §5.3 就地注记（随 v1.2） |

**复核员核验读数**：DOI 7/7（含 E-1 纠错声明 `.05.009`→King 2019 属实）；锚点 19/19（F-1~F-10 + D-1~D-6 + P-1~P-3）；R-1 算术正确（8,321,376 ≈ 8.3M；17,052+4,392+18=21,462）；§4 无「实测」误写、无定价数字；U-1/U-4 关闭证据充分、U-2~U-9 无遗漏；SESSION/RESEARCH/PROGRESS 三方一致；互链 12/12 有效。

**不确定项（复核员登记，不构成发现）**：E-2 出版商字段 Crossref 现示 OUP（期刊移转），卷期页/作者/年份一致；`n_valid=70`（reversal_1w）由 p032 快照间接证实，「68-70」区间口径成立。

### 10.1 下游文档（Step 8 互链，2026-12-09）

- 裁决：[DESIGN.md](DESIGN.md)（v1.2 verified）
- 实施：[IMPLEMENTATION.md](IMPLEMENTATION.md)（v1.1 verified）
- 验收：[CHECKLIST.md](CHECKLIST.md)

---

## 11. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-08 | Step 1 调研：F-1~F-10 + D-1~D-6 + P-1~P-3 + E-1~E-7（DOI 解析）+ R-1~R-6 静态可识别性推演 + 三方法评估表 + U-1~U-9；探针未执行（untrusted）已披露 |
| 1.1 | 2026-12-08 | Step 2 独立复核 PASS_WITH_FIXES（0×P1/1×P2/4×P3）：S2-1 F-5 补 factor_significance.py 双重 Lasso treatment 轮询（P2，结论不变）/ S2-2 R-1 参数计数控释注 / S2-3 §2.2 通道时点注 / S2-4 D-3 引用订正 / S2-5 SESSION §5.3 注记；状态 draft → verified |
| 1.2 | 2026-12-09 | Step 8 互链回填：§10.1 补 DESIGN / IMPLEMENTATION / CHECKLIST 下游链接；正文结论零改动 |
