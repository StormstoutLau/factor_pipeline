# P-036 调研 — 统计口径三缺陷：DF τ / VR / Little MCAR

---
id: p036-statistical-caliber-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-02
depends: []
upstream: docs/PROGRESS.md P-036；docs/private/REVIEW_V3.3.0_STRICT.md §2.1/§3.3/§2.4/§7；out/p036_stat_probe.json；out/p036_little_em_probe.json
---

> **Feature**: `modules/statistical_classifier/__init__.py`（DF τ / VR）与 `modules/factor_imputer/core/missing_diagnoser.py` + `modules/endogeneity_check/core/missingness_checker.py`（Little MCAR）的统计口径残留缺陷。
> **创建日期**: 2026-12-02
> **批次档位**: **T1**（命中 `modules/` 运行时 + `tests/`）
> **对应待办**: [PROGRESS.md P-036](../../docs/PROGRESS.md)（P2）
> **上游遗留**: [REVIEW_V3.3.0_STRICT.md](../../docs/private/REVIEW_V3.3.0_STRICT.md) §2.1 / §3.3 / §2.4 / §7 P0-#1、P0-#4、P2-#18
> **范围**: 只回答「三处统计口径的现码事实、外部锚点、候选路线、测试缺口与版本约束」；**本步不改生产代码、不据真实标签调参、不进入 Step 3 DESIGN**
> **执行限制**: Step 1 只做静态读码 + 公开文献 / DOI 检索 + 只读探针；探针脚本 `out/p036_stat_probe.py` / `out/p036_little_em_probe.py` 只读、不改生产工件

---

## 1. 调研目标

| # | 问题 | 结论落点 |
|---|------|---------|
| RQ1 | 评审 §2.1 所述「Bartlett SE + `+4.8/T`」在现码中是否仍存在？若已修复，DF 的**残留**口径缺陷是什么？ | §3.1.1 / §3.2.1 / §3.4.1 / U-1 |
| RQ2 | `demean=True` 的 DF 统计量对应哪一类临界值？现行 −2.58/−1.95/−1.62 与含截距 τ_μ（5% ≈ −2.86）的错配会造成多大 size 偏差？ | §3.2.1 / §3.4.1 / U-1 |
| RQ3 | VR 的统计对象与 H₀ 应如何表述？现行 z1 的有限样本偏差、m 修正与 z2 稳健版的外部锚点与实测差异是什么？ | §3.1.2 / §3.2.2 / §3.3（E-2）/ U-2 / U-5 |
| RQ4 | Little MCAR 现码已是 EM χ²，但 singleton 跳过、奇异 `d2+=0` 而 df 累加、EM 非精确、df 口径会带来多大 size 偏差？ | §3.1.3 / §3.2.3 / §3.3（E-3）/ U-3 |
| RQ5 | `missingness_checker` 的「缺失率启发式」是否仍属伪 p 值？0.5/0.01 文案与现码是否一致？ | §3.1.4 / §3.2.4 / U-4 |
| RQ6 | 每项修正需要哪些独立单测（§6.1 缺口）、版本与契约约束是什么？ | §3.1.5 / §3.6 / §6.2 / §6.5 |

**验收对齐（PROGRESS P-036 行）**：① DF 改真正 t-ratio（含截距 −2.86 或 MacKinnon 响应面），删除无出处 `+4.8/T`；② VR H₀ 文案更正 + LM 偏差校正 + z2（或显式裁决仅改标签、z2 不实现）；③ Little 改为含组内方差分母的实现，删除伪 p 值与 0.5/0.01 回退；④ 每个修正补独立单测；⑤ 全量回归 0 新增失败 + CHANGELOG 行为变更。

> **本步只完成调研**：给出事实、外部锚点、候选与预注册判据；①~⑤ 的实施由 Step 3-10 完成。

---

## 2. 调研方法

### 2.1 工具、查询与结果

| 工具 | 用途 | 查询 / 对象 | 结果 |
|------|------|-------------|------|
| Read / Grep | 仓内代码事实（E3） | `statistical_classifier/__init__.py` 全文；`missing_diagnoser.py` L300-500；`missingness_checker.py` L1-125；`tests/unit/test_fix_p0_df_tau.py`、`test_fix_p0_little_mcar.py`、`test_step7_statistical_classifier.py`、`test_task4_principled_fixes.py` | 命中，见 §3.1 / §3.1.5 |
| Crossref（`get_crossref_paper_by_doi` / `search_crossref`） | DOI 元数据核验 | Dickey-Fuller 1979/1981；Lo-MacKinlay 1988/1989；1990 RFS 勘误；Little 1988；Little-Rubin 2019；Li 2013；MacKinnon 1994；Charles-Darné 2009 | **10/10 最终 DOI 元数据命中**（标题 / 作者 / 卷期 / 页码一致；另有 2 次错误 DOI 猜测已纠正），见 §5.1 |
| WebSearch | 章节 / 实现锚点 | MacKinnon 1991 章节页码；VR z2 公式；Little df 公式 | 命中：MacKinnon 1991 为 Engle-Granger 书第 13 章 pp. 267-276；LM 公式教学笔记；Li 2013 工作论文 |
| WebFetch（教学笔记 / 工作论文） | 公式级阅读（T1-code / T1） | `mingze-gao.com/posts/lomackinlay1988/`；Li (2013) `mcartest` 工作论文 PDF | 两篇均读取成功，见 §3.3（E-2/E-3） |
| 本地源码（`arch` 8.0.0） | VR z2 实现锚点（T1-code） | `arch/unitroot/unitroot.py` `VarianceRatio._compute_statistic` | 读取成功：`delta_y_q = y[q:]−y[:-q]`；`m = q(nq−q+1)(1−q/nq)`；`theta = 4Σ(1−k/q)²δ_k`；`stat = sqrt(nq)(VR−1)/sqrt(theta)` |
| 本地源码（`statsmodels` 0.14.4） | DF τ_μ 临界值（T1-code） | `statsmodels.tsa.adfvalues.mackinnoncrit` | `regression='c'` 5%：T=120 −2.8859 / T=231 −2.8741 / T=500 −2.8673 / ∞ −2.86154；`regression='n'` 5% ≈ −1.942 |
| 本地只读探针（E1） | 三缺陷量化 | `out/p036_stat_probe.py`（DF size/power、VR bias/size、Little 现行对照、回退可达性）；`out/p036_little_em_probe.py`（精确 EM 对照） | 见 §3.2；JSON 留档，固定种子可复跑 |
| `mcp_paper-search_search_openalex` | MacKinnon 1991 章节检索 | `MacKinnon Critical Values for Cointegration Tests Long-Run Economic Relationships` | **0 条** → 降级 WebSearch / 一手论文引用 |
| WebFetch（Wikipedia） | VR 词条 | `en.wikipedia.org/wiki/Variance_ratio_test` | **返回空** → 降级教学笔记 + `arch` 源码 |
| WebFetch（GitHub raw） | `arch` 源码在线读取 | `raw.githubusercontent.com/bashtage/arch/.../variance_ratio.py` | **返回空**（路径不存在）→ 改为本地 `arch` 8.0.0 源码 |

> **降级链声明**：OpenAlex（0 条）→ WebSearch；Wikipedia（空）→ 教学笔记 + `arch` 源码；GitHub raw（空）→ 本地 `arch` 源码。未出现「工具失败静默跳过」。另有两处**错误 DOI 猜测**已纠正并留痕：`10.2307/1392085` 实际解析为 Ghysels (1994) 而非 MacKinnon (1994)，正确 DOI 为 `10.1080/07350015.1994.10510005`；`10.1111/j.1467-6419.2008.00580.x` 返回空，正确 DOI 为 `...00570.x`（见 §5.2）。

### 2.2 证据分层

| 级别 | 含义 | 本档使用 |
|------|------|---------|
| E1 | 本仓实测 / 只读探针 | §3.2 全部读数（2026-12-02，`out/p036_*.json`） |
| E3 | 本仓代码事实（文件 + 行号） | §3.1 / §3.1.5 全部 |
| E4 | 方法判断（无一手来源，需预注册） | 版本、契约、标签语义、DESIGN 裁决点 |
| T1 | 一手学术（DOI 已核 + 摘要 / 公式级已读） | Li 2013（摘要 + 工作论文全文）、Charles-Darné 2009（摘要）、Little 1988（元数据 + 经 Li 2013 公式级复核） |
| T1-code | 社区 / 官方实现源码（版本固定 + 已读） | `arch` 8.0.0 `VarianceRatio`（LM 1988 公式级）；`statsmodels` 0.14.4 `mackinnoncrit`（DF τ_μ 临界值） |
| T3 | 教科书 / 元数据级 / 章节级 | Fuller 1976 Table 8.5.2；Dickey-Fuller 1979/1981；Lo-MacKinlay 1989；1990 RFS 勘误；MacKinnon 1991 chapter；MacKinnon 1994；MacKinnon 2010 QED WP；Little-Rubin 2019 |

> **引用纪律**（沿用 P-033 §2.2）：只有「DOI 已解析 + 摘要 / 公式级已读」的来源可承载阻断性断言；仅元数据命中的来源只作方法线索，不单独支撑裁决。

### 2.3 调研范围

- **时间范围**: 1976-2026（DF 临界值 → VR 有限样本 → Little MCAR / EM）。
- **领域**: 时间序列单位根检验、方差比检验、缺失数据机制检验。
- **排除**: 无 DOI / 无法解析 ID 的二手博客；未读摘要的论文不作阻断依据；真实因子标签不用于口径选择。

---

## 3. 调研发现

### 3.0 发现总表

| # | 发现 | 主要来源 | 置信度 |
|---|------|---------|--------|
| F-1 | 评审 §2.1 所述 Bartlett SE 与 `+4.8/T` **已不在现码**：`_compute_panel_df_tau` 已是真 DF t-ratio（ρ̂ = Σx_t x_{t−1}/Σx_{t−1}²；σ̂² 用残差；SE=√(σ̂²/Σx²_{t−1})）；grep 仅剩「NOT Bartlett」注释 | 代码 [L84-L129](../../modules/statistical_classifier/__init__.py#L84-L129) / Grep | ★★★★★ |
| F-2 | DF 的**残留错配**：`classify` 调用 `_compute_panel_df_tau(arr)` 默认 `demean=True`，但 `_df_critical_value` 返回无截距 τ 临界值 −2.58/−1.95/−1.62；`demean=True` 去均值**近似**含截距（非严格等价：均值参考系与残差自由度均不同；E1 显示两者 size 几乎一致） | 代码 [L65](../../modules/statistical_classifier/__init__.py#L65) / [L131-L150](../../modules/statistical_classifier/__init__.py#L131-L150) | ★★★★★ |
| F-3 | 该错配的实测后果：T=120/231/500 的随机游走面板（ρ=1）上，现行 DF 拒绝率为 **31.47% / 31.44% / 30.70%**；改用 τ_μ 临界值后为 **5.10% / 5.11% / 4.94%**（名义 5%） | E1 `p036_stat_probe.json` A 表 | ★★★★★ |
| F-4 | `_df_critical_value` 的 docstring 自相矛盾：正文说「no-intercept, no-trend」，来源却标「Table 8.5.2 (τ̂_μ quantiles)」；且函数完全忽略 `T`，无有限样本修正 | 代码 [L132-L150](../../modules/statistical_classifier/__init__.py#L132-L150) | ★★★★★ |
| F-5 | DF 测试盲区：`test_fix_p0_df_tau.py` 的随机游走用例使用**不去均值**的参考实现 + −1.95（L80-L98），`test_vectorized_matches_reference` 用 `demean=False`（L135），`test_demean_effect` 只检查数值变化（L180-L188）；生产路径（demean=True + −1.95）的 size 从未被测试 | 测试 [L80-L98](../../tests/unit/test_fix_p0_df_tau.py#L80-L98) / [L135](../../tests/unit/test_fix_p0_df_tau.py#L135) | ★★★★★ |
| F-6 | VR 现码：`np.nanvar`（ddof=0）算 `var1` 与滚动和 `var_q`，`vr=var_q/(q·var1)`，`phi=2(2q−1)(q−1)/(3qT)`，无 LM m 修正、无异方差稳健 z2 | 代码 [L44-L58](../../modules/statistical_classifier/__init__.py#L44-L58) | ★★★★★ |
| F-7 | VR 的有限样本偏差：T=120/231/500 的 iid 面板上，现行 `mean VR` = **0.9649 / 0.9824 / 0.9920**；LM m 修正后 = **0.9994 / 1.0000 / 1.0001**（真值 1） | E1 `p036_stat_probe.json` B 表 | ★★★★★ |
| F-8 | VR 的异方差 size：两段方差 / 正弦方差下，现行 z1 拒绝率 **12.27%-14.70%**；z2 为 **4.92%-5.52%**（名义 5%）；同方差下 z1/z2 均约 5% | E1 `p036_stat_probe.json` B 表 | ★★★★★ |
| F-9 | VR 的 H₀ 标签**只改了一半**：统计表 L13 已写 `uncorrelated`，但分类规则表 L19 仍写 `VR rejects RW?`；`test_step7_statistical_classifier.py` 的 docstring 仍写「VR rejects RW」 | 代码 [L13](../../modules/statistical_classifier/__init__.py#L13) / [L19](../../modules/statistical_classifier/__init__.py#L19)；测试 [L43](../../tests/unit/test_step7_statistical_classifier.py#L43) | ★★★★★ |
| F-10 | Little 现码已是 EM χ²（每模式 d²_g = n_g(ȳ_g−μ̂_g)′Σ̂_g⁻¹(ȳ_g−μ̂_g)，df=Σp_j−p，p=χ².sf），评审所述 `1/(1+F)` 伪 p 值已不存在；但 singleton 被跳过（d² 与 df 同时丢）、奇异 Σ_g 时 `d2+=0` 但 df 仍累加、EM 只做条件均值填充（缺条件协方差） | 代码 [L324-L396](../../modules/factor_imputer/core/missing_diagnoser.py#L324-L396) / [L398-L465](../../modules/factor_imputer/core/missing_diagnoser.py#L398-L465) | ★★★★★ |
| F-11 | Little 的实测 size：10% MCAR（T=200,N=10）下现行实现 **36%**（100 次；40 次子样为 20%）；精确 EM + 全模式为 **6%**；精确 EM + 删 singleton 为 **2%**；现行 EM 的 Σ̂ 对角均值 **0.9479**（真值 1.0），精确 EM 为 **0.9932** | E1 `p036_little_em_probe.json` / `p036_stat_probe.json` C 表 | ★★★★★ |
| F-12 | Little 的 df 失真：10% MCAR 下现行 `mean df`=163.78，而 Little 原始 df=Σp_j−p≈387.9；50 个模式中 30 个 singleton。50% 缺失时 df 塌缩至 1-21（88-96 个 singleton），p 为 0/nan/0.003-0.017，非单调且不稳定 | E1 [p036_stat_probe.json](../../out/p036_stat_probe.json) C 表 / [p036_little_extreme_probe.json](../../out/p036_little_extreme_probe.json)（T=100,N=10,seed=7 存档） | ★★★★★ |
| F-13 | `missingness_checker` 的伪 p 语义仍在：真实 p 为 NaN / 异常时回退 `max(0.01, 1−2·missing_rate)`，但键名仍为 `little_mcar_pvalue`，并被 `diagnose` L67 的 `>0.05 → MCAR` 消费；docstring L95-97 仍写「p=0.5 / p=0.01」，与现码不一致 | 代码 [L67](../../modules/endogeneity_check/core/missingness_checker.py#L67) / [L85-L121](../../modules/endogeneity_check/core/missingness_checker.py#L85-L121) | ★★★★★ |
| F-14 | Little 测试盲区：`test_fix_p0_little_mcar.py` 只检查 p∈[0,1]、MCAR p>0.01、df>0、EM 有限、模式分组覆盖；不检查 size、df 公式、singleton / 奇异 / 精确 EM。现行实现 36% size 仍可通过 | 测试 [test_fix_p0_little_mcar.py](../../tests/unit/test_fix_p0_little_mcar.py) | ★★★★★ |
| F-15 | `StatisticalClassifier` 已不在生产路由：`pipelines_v2.py` L1239-1240 注释「不再调用 StatisticalClassifier」；调用面仅 demo / scripts / tests / 文档。行为变更影响面有限，但公开 API 仍需修正 | 代码 [pipelines_v2.py L1239-L1240](../../pipelines_v2.py#L1239-L1240) | ★★★★★ |

### 3.1 代码事实

#### 3.1.1 DF τ

- `classify` 的 Step 2（[L60-L70](../../modules/statistical_classifier/__init__.py#L60-L70)）调用 `_compute_panel_df_tau(arr)`，默认 `demean=True`；随后 `_df_critical_value(T, alpha)` 返回 `-1.95`（5%）。
- `_compute_panel_df_tau`（[L84-L129](../../modules/statistical_classifier/__init__.py#L84-L129)）：
  - `if demean: arr = arr − np.nanmean(arr, axis=0)`；
  - `rho = Σ x_t x_{t−1} / Σ x_{t−1}²`；
  - `sigma2 = Σ (x_t − rho·x_{t−1})² / max(T_eff−1, 1)`；
  - `se_rho = sqrt(sigma2 / Σx_{t−1}²)`；`tau = (rho−1)/se_rho`。
  - 这是**真 t-ratio**，不是 Bartlett SE；`+4.8/T` 已无踪影（Grep 仅命中「NOT Bartlett」注释）。
- `_df_critical_value`（[L131-L150](../../modules/statistical_classifier/__init__.py#L131-L150)）：返回 −2.58（α≤0.01）/ −1.95（α≤0.05）/ −1.62（α≤0.10），否则 −1.95；**不使用 T**。
- docstring 自相矛盾：标题「no-intercept, no-trend」；来源「Fuller (1976) Table 8.5.2, p. 373 (τ̂_μ quantiles)」；但 −2.58/−1.95/−1.62 是无截距 τ 的值，τ_μ 的对应值为 −3.43/−2.86/−2.57。
- 残差方差分母 `T_eff−1` 对「去均值 + 无截距」回归是正确的；若改为显式含截距回归，应改为 `T_eff−2`。
- `StatisticalClassifier` 不在 `pipelines_v2.py` 的执行路由中（L1239-1240 注释），生产调用面为零；但 `notebooks/demo_v3_3_0.py`、`scripts/test_more_factors.py`、`scripts/test_cross_market.py` 仍使用它。

#### 3.1.2 VR

- Step 1（[L44-L58](../../modules/statistical_classifier/__init__.py#L44-L58)）：
  ```python
  var1 = np.nanvar(arr, axis=0)                       # ddof=0
  rolled = pd.DataFrame(arr).rolling(q, min_periods=q).sum()
  var_q = np.nanvar(rolled.values[q-1:], axis=0)      # ddof=0，窗口均值中心化
  vr = var_q / (q * var1)
  phi_vr = 2 * (2*q - 1) * (q - 1) / (3*q*T)
  z_vr = (vr - 1.0) / np.sqrt(phi_vr)
  p_vr = 2 * norm.cdf(-np.abs(z_vr))
  ```
- 对象是**因子水平序列的 q 期滚动和**；H₀ 应为「水平序列无自相关（VR=1）」，不是「随机游走」。单位根检验是 Step 2 的 DF，不是 VR。
- 无 LM m 修正：LM 的 σ²(q) = (1/m)Σ(S_t−qμ)²，m=q(T−q+1)(1−q/T)；现码用 `np.nanvar`（窗口均值、ddof=0），导致 `mean VR` 偏低（F-7）。
- 无 z2：异方差下 z1 的 φ1 不成立，实测 size 12%-15%（F-8）。
- H₀ 文案：[L13](../../modules/statistical_classifier/__init__.py#L13) 已写 `uncorrelated`，但 [L19](../../modules/statistical_classifier/__init__.py#L19) 仍写 `VR rejects RW?`；测试 docstring 仍写「VR rejects RW」（F-9）。

#### 3.1.3 Little MCAR

- `_little_mcar_test`（[L324-L396](../../modules/factor_imputer/core/missing_diagnoser.py#L324-L396)）：
  - `mu, sigma = self._em_estimate(data)`；
  - `patterns = self._group_by_missingness(data)`；
  - 每个模式：`d2 += len(indices) * diff @ inv(sigma_g) @ diff`；
  - `total_df += len(observed_cols)`；
  - `total_df -= N`；`max(total_df, 1)`；`p = 1 − chi2.cdf(d2, total_df)`。
- singleton：`if len(indices) < 2: continue`（L361-363），d² 与 df 同时丢弃；Little 原始 df=Σ_j p_j−p 要求覆盖所有 p_j>0 的模式。
- 奇异：`except LinAlgError: d2 += 0`（L381-382），但 `total_df += len(observed_cols)` 在 try 之外（L384）→ df 累加、d² 不累加 → 保守。
- `_em_estimate`（[L398-L465](../../modules/factor_imputer/core/missing_diagnoser.py#L398-L465)）：
  - 初始化 `mu=np.nanmean`、`sigma=np.ma.cov(...)`（ddof=1）；
  - E-step 只计算条件均值并填充（L451-453），**未加入**缺失块的条件协方差 `C = Σ_mm − Σ_mo Σ_oo⁻¹ Σ_om`；
  - M-step `np.cov(data_imputed, rowvar=False)`（ddof=1）；
  - 收敛只检查 `max|Δμ| < tol`，不检查 Σ。
  - 这是「fill-in EM」，不是精确 EM；精确 EM 的 M-step 需要 `E[y y'] = fill(fill)' + C`（缺失块），并用 MLE（ddof=0）；检验时再用 Σ̃ = nΣ̂/(n−1)（Li 2013 式 (7)）。
- 现有测试（[test_fix_p0_little_mcar.py](../../tests/unit/test_fix_p0_little_mcar.py)）只断言 p∈[0,1]、MCAR p>0.01、df>0、EM 有限、模式分组覆盖；不检查 size、df 公式、singleton / 奇异 / 精确 EM。

#### 3.1.4 `missingness_checker`

- `_little_mcar_test_simplified`（[L85-L121](../../modules/endogeneity_check/core/missingness_checker.py#L85-L121)）优先返回 `mechanism_analysis['mcar_test']['p_value']`；若 p 为 NaN 或异常，回退：
  ```python
  return max(0.01, 1.0 - missing_rate * 2.0)
  ```
- 回退值是**缺失率的确定性函数**，不是检验 p 值；但 `diagnose` 仍以 `little_mcar_pvalue` 键输出（L79），并在 L67 用 `>0.05 → MCAR` 消费。
- docstring L95-97 仍写「MCAR 下相关性 ≈ 0 → p=0.5；值依赖缺失 → p=0.01」，与现码（缺失率启发式）不一致。
- `diagnose` 只返回 MCAR / MAR；MNAR 仅以 `mnar_risk_prior` 表达。Li (2013) §1 明确指出：MAR 在只有观测数据时不可检验；MCAR 可检验。因此「识别 MCAR / MAR / MNAR」的类 docstring 是过度宣称。

#### 3.1.5 测试覆盖缺口（验收 ④）

| 模块 | 现有测试 | 缺口 |
|------|---------|------|
| DF | `test_fix_p0_df_tau.py`：t-ratio ≠ Bartlett、参考实现 vs 向量化（`demean=False`）、随机游走 ≤15/100（**不去均值 + −1.95**）、平稳拒绝 >90/100 | 生产路径（`demean=True` + −1.95）的 size；τ_μ 临界值；显式截距；残差 df T−2；MacKinnon 有限样本 |
| VR | `test_step7_statistical_classifier.py`：粗分类（static/dynamic/mixed）、耗时 <1s；`test_task4_principled_fixes.py`：多组 AR(1) 粗分类 | m 修正后的 `mean VR≈1`；iid size；异方差 size（z2）；δ_j 公式；H₀ 文案断言 |
| Little | `test_fix_p0_little_mcar.py`：p 范围、MCAR p>0.01、df>0、EM 有限、模式分组 | MCAR size≈5%；df=Σp_j−p（含 singleton）；精确 EM 条件协方差；奇异一致处理；MAR 功效；无伪 p 回退 |
| checker | 无独立单测（`test_endogeneity_check/test_endogeneity.py` 覆盖编排） | N<2 / 异常时 `little_mcar_pvalue` 不为启发式；`little_mcar_status`（若新增）；MCAR 判定不使用伪 p |

### 3.2 E1 读数

> **性质**：只读探针，固定随机种子；**不作为口径选择依据**（选择依据见 §3.3 / §4.5）。数据为合成面板，不使用真实因子标签。
> 脚本：`out/p036_stat_probe.py`（258.7 s）、`out/p036_little_em_probe.py`；JSON：`out/p036_stat_probe.json`、`out/p036_little_em_probe.json`。

#### 3.2.1 DF size / power（N=200，reps=200）

| T | ρ | 现行 demean + −1.95 | demean + τ_μ 临界值 | 显式截距 τ_μ | 不去均值 + τ 临界值 |
|---|---|---------------------|---------------------|--------------|---------------------|
| 120 | 1.00 | **0.3147** | 0.0510 | 0.0500 | 0.0496 |
| 231 | 1.00 | **0.3144** | 0.0511 | 0.0505 | 0.0485 |
| 500 | 1.00 | **0.3070** | 0.0494 | 0.0492 | 0.0490 |
| 231 | 0.98 | 0.5514 | 0.1107 | 0.1092 | 0.2864 |
| 231 | 0.95 | 0.9293 | 0.3953 | 0.3911 | 0.8573 |

- **读数**：现行 DF 在 H₀ 下的 size ≈31%，是名义 5% 的 6 倍；这不是「功效高」，而是过度拒绝。改用 τ_μ 临界值后 size 回到 5%；「demean + τ_μ 临界值」与「显式截距 τ_μ」的 size / power 几乎一致（5.11% vs 5.05%；ρ=0.98 时 11.07% vs 10.92%）。
- τ_μ 5% 临界值（`statsmodels.mackinnoncrit`）：T=120 −2.8859；T=231 −2.8741；T=500 −2.8673；∞ −2.86154。无截距 τ 5%：−1.9435 / −1.9422 / −1.9416 / −1.941。
- **解释**：`demean=True` 把序列中心化，**近似**含截距回归（非严格等价：均值参考系与残差自由度不同，E1 显示 size 几乎一致）；但临界值仍取零均值情形，水平错位约 0.9，size 从 5% 膨胀到 31%。有限样本修正（T 依赖）未单独实测 size 差异；τ_μ 临界值的 T 依赖项 ≤0.025（统计量单位：−2.8859@120 vs −2.86154@∞），远小于水平错配 ≈0.92，**主因是临界值水平错配，不是 T 依赖**（推断式表述，非模拟实测）。

#### 3.2.2 VR 偏差与 size（N=500，reps=300）

| T | 冲击 | mean VR 现行 | mean VR LM | z1 size 现行 | z1 size LM | z2 size LM |
|---|------|-------------|------------|-------------|------------|------------|
| 120 | iid | 0.96492 | 0.99937 | 0.0443 | 0.0513 | 0.0551 |
| 120 | 两段方差 | 0.96466 | 0.99909 | 0.1227 | 0.1293 | 0.0507 |
| 120 | 正弦方差 | 0.97834 | 1.01287 | 0.1231 | 0.1308 | 0.0552 |
| 231 | iid | 0.98235 | 0.99996 | 0.0465 | 0.0501 | 0.0521 |
| 231 | 两段方差 | 0.98325 | 1.00088 | 0.1311 | 0.1340 | 0.0504 |
| 231 | 正弦方差 | 0.98731 | 1.00495 | 0.1377 | 0.1416 | 0.0506 |
| 500 | iid | 0.99198 | 1.00005 | 0.0493 | 0.0513 | 0.0521 |
| 500 | 两段方差 | 0.99200 | 1.00007 | 0.1362 | 0.1377 | 0.0492 |
| 500 | 正弦方差 | 0.99568 | 1.00375 | 0.1470 | 0.1497 | 0.0514 |

- **读数**：现行 VR 的偏差随 T 减小而增大（T=120 −3.5%，T=231 −1.8%，T=500 −0.8%）；同方差下 LM m 修正后均值≈1（0.9994-1.0001），异方差下 1.000-1.013（m 修正的目标是同方差无偏，异方差下仍有少量有限样本偏差）。iid 下现行 z1 的 size 尚可（4.4%-4.9%），但异方差下 12%-15%；z2 在三种 DGP 下均 4.9%-5.5%。**m 修正主要修点估计偏差，z2 主要修异方差 size**。
- 现行 `phi_vr` 与 LM z1 的 φ1 同式；偏差来自 σ²(q) 的估计量，不是 φ1。
- `arch` 8.0.0 的 `VarianceRatio` 实现（`robust=True, debiased=True`）给出可执行锚点；本探针的 z2 已按 `delta = nq·Σ(x_t−μ)²(x_{t−k}−μ)²/[Σ(x−μ)²]²`、`theta = 4Σ(1−k/q)²δ_k`、`stat = sqrt(nq)(VR−1)/sqrt(theta)` 实现。

#### 3.2.3 Little size / df / EM

| 场景 | reps | 现行 size（5%） | 精确 EM + 全模式 | 精确 EM + 删 singleton | 现行 mean df | Little 原始 df | 平均 singleton |
|------|------|----------------|------------------|------------------------|-------------|---------------|----------------|
| MCAR 10%（T=200,N=10） | 40 / 100 | **0.20 / 0.36** | 0.06 | 0.02 | 163.78 | 387.9 | 30.0 / 50.3 模式 |
| MCAR 25% | 20 | **0.90** | — | — | 277.15 | 862.6 | 89.4 / 125.5 模式 |
| MCAR 30%（T=300） | 10 | **1.00** | — | — | 412.60 | 1286.9 | 142.7 / 198.6 模式 |
| MAR | 40 | 1.00 | — | — | 9.0 | 9.0 | 0 |

- **EM 偏差**：10% MCAR 下，现行 fill-in EM 的 Σ̂ 对角均值 **0.9479**（真值 1.0，低估 5.2%）；精确 EM 为 **0.9932**（低估 0.7%）。Σ̂ 低估 → d² 膨胀 → size 36%。这正是评审 §2.4 未覆盖的残留根因。
- **df 失真**：10% MCAR 下现行 df=163.78，Little 原始 df=387.9；50% 缺失时 df 塌缩至 1-21（88-96 个 singleton / 94-98 个模式），p 为 0 / nan / 0.0028-0.0168，非单调且不稳定（[p036_little_extreme_probe.json](../../out/p036_little_extreme_probe.json) 存档，T=100,N=10,seed=7 精确复现 Step 1 一次性命令读数）。
- **singleton**：精确 EM 下「全模式」size 6%、「删 singleton」size 2% → 删 singleton 会保守；正确做法是**全模式 + df=Σp_j−p**（Li 2013 式 (7) 的 df）。
- **MAR 功效**：现行与精确实现均在 40/40 次拒绝 → 功效不是问题；问题是 MCAR 下的 size。表中 MAR 行的 1.00 是**拒绝率 / 功效**，不是 size。
- **重复次数说明**：MCAR 10% 的「0.20 / 0.36」来自两次独立探针（40 次 / 100 次，种子不同）；精确 EM 对照为 100 次。其余场景为较小重复次数的探索性读数，仅用于量级判断，不作为最终标定。
- **奇异**：本组 MCAR 场景 `mean_singular=0`；但代码路径 `d2+=0` + df 累加是确定的（E3），应作为独立负例测试，而不是依赖随机数据触发。

#### 3.2.4 `missingness_checker` 回退可达性

| 输入 | 真实 Little p | `_little_mcar_test_simplified` 返回 | 说明 |
|------|--------------|--------------------------------------|------|
| N=10，缺失率 5% | 0.4751 | 0.4751 | 真实 p，正常路径 |
| N=10，缺失率 10% | 0.1824 | 0.1824 | 真实 p |
| N=10，缺失率 30% | 0.0066 | 0.0066 | 真实 p |
| N=10，缺失率 45% | 0.1924 | 0.1924 | 真实 p |
| N=10，缺失率 60% | 0.0152 | 0.0152 | 真实 p |
| **N=1**，缺失率 30% | NaN（Little 要求 ≥2 变量） | **0.4** | **回退：max(0.01, 1−2×0.3)=0.4** |
| N=10，含全 NaN 列 | 0.1781 | 0.1781 | 真实 p（未触发回退） |

- **读数**：回退只在 N<2 或异常时触发；N=1 时以 `little_mcar_pvalue=0.4` 输出，足以让 `diagnose` L67 判为 MCAR。该值不是 p 值。上表 N=10 各行为单次示例（固定种子），用于展示「真实 p 可用时不触发回退」。
- docstring 的「p=0.5 / p=0.01」与现码不一致（现码是缺失率启发式）；评审 §2.4 的「0.5/0.01 回退」在 `missing_diagnoser` 中已不存在，但 `missingness_checker` 仍有语义等价的伪 p。

### 3.3 学术锚点

#### E-1 DF 单位根检验与临界值（T1 / T1-code / T3）

- **Dickey & Fuller (1979)**：AR 时间序列单位根下估计量的分布；给出 τ 与 τ_μ 的临界值表。DOI [10.1080/01621459.1979.10482531](https://doi.org/10.1080/01621459.1979.10482531)（JASA 74(366a), 427-431）。Crossref 元数据已核。
- **Dickey & Fuller (1981)**：单位根下的似然比统计量；τ 统计量的进一步分布结果。DOI [10.2307/1912517](https://doi.org/10.2307/1912517)（Econometrica 49(4), 1057-1072）。Crossref 元数据已核。
- **Fuller (1976)**：*Introduction to Statistical Time Series*，Table 8.5.2（τ / τ_μ 分位表）。无 DOI；T3 教科书级，不单独承载阻断断言。
- **MacKinnon (1991)**：Critical Values for Cointegration Tests，Engle & Granger (eds.) *Long-Run Economic Relationships* 第 13 章，pp. 267-276；用响应面回归给出有限样本临界值。无 DOI；页码经多个引用源核对（T3），并被 MacKinnon 自己的论文明确引用（「MacKinnon (1991) derives a more extensive set with finite sample corrections based on response surfaces」）。
- **MacKinnon (1994)**：Approximate Asymptotic Distribution Functions for Unit-Root and Cointegration Tests，JBES 12(2), 167-176；DOI [10.1080/07350015.1994.10510005](https://doi.org/10.1080/07350015.1994.10510005)。Crossref 元数据已核；`statsmodels` 文档明确 p 值基于 MacKinnon 1994/2010。
- **MacKinnon (2010)**：Critical Values for Cointegration Tests，Queen's QED WP 1227；响应面 `q_α(T) = θ_∞ + θ_1/T + θ_2/T² + θ_3/T³`。T3（工作论文）。
- **实现锚点**：`statsmodels` 0.14.4 `mackinnoncrit(N=1, regression='c', nobs=T)` 给出 τ_μ 临界值；`adfuller(regression='c')` 的默认检验含截距。E1 实测：T=231 5% = −2.8741；∞ = −2.86154。

> **对 P-036 的含义**：DF 的正确对象是「含截距 DF 回归的 τ_μ」；临界值必须与回归形式匹配。零均值 τ 的 −1.95 不能用于 `demean=True` 的统计量。有限样本修正（MacKinnon 响应面）是锦上添花；实测 T≥120 时 <1%，但验收明确允许「含截距 −2.86 或 MacKinnon 响应面」，DESIGN 可选择表格或响应面。

#### E-2 VR 检验与有限样本修正（T1 / T1-code / T3）

- **Lo & MacKinlay (1988)**：Stock Market Prices Do Not Follow Random Walks: Evidence from a Simple Specification Test，RFS 1(1), 41-66；DOI [10.1093/rfs/1.1.41](https://doi.org/10.1093/rfs/1.1.41)。给出 VR(q)、同方差 z1、异方差稳健 z2、m 无偏修正。Crossref 元数据已核；公式经教学笔记 + `arch` 源码逐条核对。
- **Lo & MacKinlay (1989)**：The Size and Power of the Variance Ratio Test in Finite Samples: A Monte Carlo Investigation，Journal of Econometrics 40(2), 203-238；DOI [10.1016/0304-4076(89)90083-3](https://doi.org/10.1016/0304-4076(89)90083-3)。有限样本 size / power 的 Monte Carlo 证据。Crossref 元数据已核；摘要未读（T3 元数据级；有限样本结论由 E1 + LM 1988 公式支撑）。
- **Lo & MacKinlay (1990) Erratum**：RFS 3(1), ii；DOI [10.1093/rfs/3.1.ii](https://doi.org/10.1093/rfs/3.1.ii)。教学笔记称 1988 原文 δ_j 漏 T、1990 勘误补 T；`arch` 实现采用 `nq` 乘子 + `sqrt(nq)` 统计量，两种参数化等价（θ/T）。Crossref 元数据已核。
- **Charles & Darné (2009)**：Variance-Ratio Tests of Random Walk: An Overview，Journal of Economic Surveys 23(3), 503-527；DOI [10.1111/j.1467-6419.2008.00570.x](https://doi.org/10.1111/j.1467-6419.2008.00570.x)。摘要已读：综述传统 VR 与改进版（power-transformed、rank/sign、subsampling/bootstrap）。T1。
- **实现锚点**：`arch` 8.0.0 `VarianceRatio`（`robust=True, debiased=True`）：`delta_y = diff(y)`；`sigma2_1 = Σ(Δy−μ)²/nq`；`sigma2_q = Σ(Δy_q−qμ)²/(nq·q)`；debiased 时 `sigma2_1 *= nq/(nq−1)`、`m=q(nq−q+1)(1−q/nq)`、`sigma2_q *= nq·q/m`；`theta = 4Σ(1−k/q)²δ_k`，`δ_k = nq·Σ(Δy_t−μ)²(Δy_{t−k}−μ)²/[Σ(Δy−μ)²]²`；`stat = sqrt(nq)(VR−1)/sqrt(theta)`。T1-code。

> **对 P-036 的含义**：VR 的 H₀ 是「水平序列无自相关（VR=1）」，不是随机游走；m 修正让 VR 点估计无偏，z2 让异方差下的 size 回到 5%。若 DESIGN 选择仅改标签，必须在文档中披露 z1 的异方差 size 12%-15%，并登记为 U-2。

#### E-3 Little MCAR 检验（T1 / T3）

- **Little (1988)**：A Test of Missing Completely at Random for Multivariate Data with Missing Values，JASA 83(404), 1198-1202；DOI [10.1080/01621459.1988.10478722](https://doi.org/10.1080/01621459.1988.10478722)。d² = Σ_j n_j(ȳ_oj−μ̂_oj)′Σ̃_oj⁻¹(ȳ_oj−μ̂_oj)，df=Σ_j p_j−p；μ̂、Σ̂ 由 EM 在 H₀ 下估计，检验用 Σ̃=nΣ̂/(n−1)。Crossref 元数据已核；公式经 Li (2013) 工作论文逐条核对。
- **Little & Rubin (2019)**：*Statistical Analysis with Missing Data*, 3rd ed., Wiley；DOI [10.1002/9781119482260](https://doi.org/10.1002/9781119482260)。MCAR / MAR / MNAR 定义与 EM 的教科书锚点。Crossref 元数据已核（monograph）；T3 教科书级。
- **Li (2013)**：Little's Test of Missing Completely at Random，Stata Journal 13(4), 795-809；DOI [10.1177/1536867X1301300407](https://doi.org/10.1177/1536867X1301300407)。摘要已读；工作论文全文已读：给出 d²、df=Σ_j p_j−p、Σ̃=nΣ̂/(n−1)、EM、CDM 扩展、unequal-variance 扩展，以及有限样本模拟。T1。
- **对 P-036 的含义**：
  - true EM 必须在 E-step 计算缺失块的**条件协方差** C = Σ_mm − Σ_mo Σ_oo⁻¹ Σ_om，M-step 用 `E[y y'] = fill(fill)' + C`；只填条件均值会低估 Σ（E1：0.9479 vs 1.0）。
  - df 必须覆盖所有 p_j>0 的模式（含 singleton）；删 singleton 会改变 df，导致保守（E1：2% vs 6%）。
  - 奇异 Σ_g：应从 d² 与 df **同时**删除该模式（或使用 pseudoinverse 并明确 df 口径）；不能 `d2+=0` 而 df 累加。
  - MCAR 检验只回答 MCAR vs 非 MCAR；不能据此返回 MNAR（Li 2013 §1：MAR 在只有观测数据时不可检验；MNAR 更不可检验）。

#### E-4 机制可检验性（T1）

- **Li (2013) §1**：「testing MAR is in general impossible since it requires unavailable information about the missing data」；MCAR 可检验；MNAR 是机制假设，不能由观测数据直接检验。
- **对 P-036 的含义**：`missingness_checker` 的 `diagnose` 不应宣称「识别 MCAR / MAR / MNAR」；`mnar_risk_prior` 是先验 / 上下文，不是检验结论。该项可作为 U-4 / U-5 的披露子项。

### 3.4 概念辨析

#### 3.4.1 DF：零均值 τ vs 去均值 τ vs 含截距 τ_μ

| 情形 | 回归 | 统计量 | 5% 临界值（T→∞） | 现码落点 |
|------|------|--------|-------------------|---------|
| 零均值 | Δy_t = γ y_{t−1} + ε_t | τ | −1.941 | `demean=False`（`test_fix_p0_df_tau.py` 参考实现） |
| 含截距 | Δy_t = α + γ y_{t−1} + ε_t | τ_μ | −2.8615 | **未实现** |
| 去均值近似 | Δ(ỹ_t) = γ ỹ_{t−1} + ε_t，ỹ=y−ȳ | ≈τ_μ | ≈−2.86 | **生产路径**（`demean=True`），但临界值取 −1.95 |
| 现码声明 | 无截距、无趋势 | τ | −1.95 | `_df_critical_value` + docstring |

- 现码的 `_df_critical_value` docstring 说「no-intercept」但来源标「τ̂_μ」；值是无截距 τ，来源应是 τ 而非 τ_μ。这是**文档 / 数值 / 回归形式三方不一致**。
- 修正路线：
  - **D-DF1（精确）**：显式含截距回归，τ=γ̂/SE(γ̂)，残差 df=T−2，临界值用 τ_μ（−3.43/−2.86/−2.57）或 MacKinnon 响应面。
  - **D-DF2（最小改动）**：保留 `demean=True` 的去均值统计量，仅把临界值改为 τ_μ（或 MacKinnon）；探针显示 size 5.1%、power 与精确 τ_μ 几乎一致。
  - **D-DF3（不推荐）**：改回 `demean=False` + τ 临界值；因子水平通常非零均值，零均值假设不成立。
  - **D-DF4（不可接受）**：保持现状 + 文档；size 31%。

#### 3.4.2 VR：水平和的 VR ≠ 随机游走检验

- 现码对 `arr` 做 q 期**滚动和**，再除以 `q·var1`；在 H₀「水平序列无自相关」下，Var(Σ_{i=0}^{q−1} y_{t−i}) = qσ²，VR=1。
- 拒绝 VR=1 意味着水平序列存在序列相关（持续性 / 均值回复），不是「价格不是随机游走」。随机游走 / 单位根由 Step 2 的 DF 检验回答。
- 若把因子水平视为「价格」，则标准 VR 应作用于**一阶差分**（`arch` 的 `delta_y = diff(y)`）；现码作用于水平和，二者在 H₀ 下都≈1，但在备择下含义不同。P-036 不改变对象（保持「水平序列持续性」语义），只修正 H₀ 文案 + 有限样本 / 异方差推断。
- m 修正：σ²(q) = (1/m)Σ(S_t−qμ)²，m=q(T−q+1)(1−q/T)；现码的 `np.nanvar`（窗口均值、ddof=0）使 E[VR] 偏低（T=231,q=5 实测 −1.8%，量级与 q/T 相近）。
- z1 vs z2：
  - z1：φ1=2(2q−1)(q−1)/(3qT)，同方差；
  - z2：θ=4Σ(1−k/q)²δ_k，δ_k=TΣ(y_t−μ)²(y_{t−k}−μ)²/[Σ(y−μ)²]²，统计量 √T(VR−1)/√θ；异方差稳健。
- 参数化注意：教学笔记称 1988 原文 δ 漏 T、1990 勘误补 T；`arch` 用 `nq` 乘子 + `sqrt(nq)`。二者等价；DESIGN 须冻结一个公式并在单测中给出可手算的小样本期望。

#### 3.4.3 Little：df、Σ̃ 与精确 EM

- Little d² 的分母是**每个模式的观测变量子协方差** Σ̃_oj（组内方差分母），不是全局方差；现码已按此实现（`sigma_g = sigma[np.ix_(observed_cols, observed_cols)]`）。
- df=Σ_j p_j−p（p_j=模式 j 的观测变量数；p=总变量数）；现码在删除 singleton 后计算 df，导致 df 偏小。
- Σ̃=nΣ̂/(n−1)：Li 2013 明确用无偏 Σ̃；现码 EM 的 ddof=1 输出近似 Σ̃，但 E-step 用 Σ̃ 而非 Σ̂_MLE（尺度因子在 β=Σ_moΣ_oo⁻¹ 中抵消，故对填充均值无影响）；真正的问题是**缺条件协方差**，不是 ddof。
- 精确 EM（E-step）：
  - 对模式 g 的观测 y_o：缺失条件均值 μ_m + Σ_moΣ_oo⁻¹(y_o−μ_o)；
  - 缺失条件协方差 C = Σ_mm − Σ_moΣ_oo⁻¹Σ_om（同模式所有观测共享）；
  - M-step：μ=(1/n)ΣE[y]；Σ=(1/n)ΣE[yy']−μμ'，其中 E[yy'] 在缺失块加 C；
  - 最后检验用 Σ̃=n/(n−1)Σ̂。
- singleton：n_j=1 的模式 d²_g 仍有定义（组均值=该观测）；Little 的 df 覆盖它。删除会同时丢 d² 与 df，导致 size 偏低（2% vs 6%）。
- 奇异：n_j < p_j 时 Σ_g 可能奇异；应删除该模式（d² 与 df 同时）或使用 pseudoinverse 并调整 df；不能只丢 d²。

### 3.5 候选-锚点映射

#### 3.5.1 DF 候选

| 候选 | 统计量 | 临界值 | 外部锚点 | 改动面 | 实测 size | 裁决倾向 |
|------|--------|--------|---------|--------|-----------|---------|
| **D-DF1** 显式含截距 τ_μ | Δy=α+γy_{t−1}+ε 的 t(γ) | τ_μ 表 / MacKinnon 响应面 | DF 1979/1981；MacKinnon 1991/1994/2010 | `_compute_panel_df_tau` + `_df_critical_value` | 5.05%（T=231） | **推荐（精确）** |
| **D-DF2** 保留 demean + τ_μ 临界值 | 去均值 no-intercept t | τ_μ 表 / MacKinnon | 同上（近似） | 仅 `_df_critical_value` + docstring | 5.11%（T=231） | **备选（最小改动）** |
| D-DF3 改回 no-demean + τ | 零均值 t | τ（−1.95） | DF 1979 零均值表 | 改 `demean` 默认 + 测试 | 4.85% | 不推荐（零均值假设不成立） |
| D-DF4 保持现状 + 文档 | 去均值 no-intercept t | τ（−1.95） | 无 | 仅文档 | **31.44%** | 不可接受 |

#### 3.5.2 VR 候选

| 候选 | 统计量 | H₀ 文案 | 外部锚点 | 改动面 | 实测 size | 裁决倾向 |
|------|--------|---------|---------|--------|-----------|---------|
| **D-VR1** m + z1 + z2 | σ²(q) 用 m；z1/z2 | 水平序列无自相关 | LM 1988/1989；`arch` | Step 1 代码 + docstring + 测试 | z2 4.9%-5.5% | **推荐** |
| **D-VR2** 仅改标签 | 现行 z1 | 水平序列无自相关 | LM 1988（仅 z1） | docstring / 测试文案 | 异方差 12%-15% | **允许的显式回退**（须披露） |
| D-VR3 改为一阶差分 VR | `delta_y` 的 VR | 随机游走（价格） | LM 1988；`arch` | 改变对象 + 分类语义 | 未测 | 不推荐（语义漂移） |

> 验收 ② 明确允许「或显式裁决仅改标签、z2 不实现」。若 DESIGN 选 D-VR2，必须在 docstring / CHANGELOG 披露 z1 的异方差 size，并登记 U-2。

#### 3.5.3 Little 候选

| 候选 | EM | 模式 / df | Σ 处理 | 实测 size | 裁决倾向 |
|------|----|-----------|--------|-----------|---------|
| **D-L1** 精确 EM + 全模式 + Σ̃ + 奇异一致 | 条件协方差 + MLE | 全模式；df=Σp_j−p | Σ̃=n/(n−1)Σ̂；奇异同时删 d²/df | 6%（10% MCAR） | **推荐** |
| D-L2 仅修 singleton/df | 现行 fill-in | 全模式 | 现行 | 20%-36% | 不可接受（size 未修） |
| D-L3 保持现状 + 文档 | 现行 fill-in | 删 singleton | 现行 | 36% | 不可接受 |

> 验收 ③ 要求「Little 改为含组内方差分母的实现，删除伪 p 值与 0.5/0.01 回退」。现码已有组内方差分母；D-L1 补的是**精确 EM + df + 奇异一致性 + 回退删除**。

#### 3.5.4 checker 候选

| 候选 | 真实 p 不可得时 | 输出键 | 机制判定 | 裁决倾向 |
|------|----------------|--------|---------|---------|
| **D-C1** 删除回退 | 返回 NaN + `little_mcar_status='not_testable'` | `little_mcar_pvalue=NaN`（+可选 status） | NaN → 不判 MCAR；走 MAR 默认 / 相关性证据 | **推荐** |
| **D-C2** 改名保留 prior | `mcar_prior_heuristic`（与 p 分离） | 新键；`little_mcar_pvalue=NaN` | prior 仅作上下文，不参与 >0.05 判定 | 备选 |
| D-C3 保持现状 | `max(0.01, 1−2·rate)` | `little_mcar_pvalue` | >0.05 → MCAR | 不可接受（语义误标） |

### 3.6 测试与版本约束

- **零新增运行时依赖**：DF/VR 只用 numpy/pandas/scipy；Little 只用 numpy/scipy。`arch` / `statsmodels` 仅作**调研期**交叉验证，不进入生产 import。
- **Python 3.9 语法**：`Optional[...]` / `Tuple[...]`，不用 PEP 604 `|` / `match`。
- **公开 API**：
  - `StatisticalClassifier(alpha=0.05, vr_q=5)`、`classify(df) -> 'static'|'dynamic'|'mixed'` 不变；
  - `MissingTypeDiagnoser._little_mcar_test(data) -> {'statistic','p_value','df','patterns','is_mcar'}` 键不变；
  - `MissingnessMechanismChecker.diagnose(...) -> {'missingness_mechanism','mnar_risk_prior','little_mcar_pvalue',...}`：D-C1 下 `little_mcar_pvalue` 可为 NaN；若新增 status 键，须在 DESIGN 显式裁决并更新测试契约。
- **版本**：3.11.6 → **3.11.7**（patch；DF 临界值、VR z2、Little 检验均为行为变更）。六锚点与 CHANGELOG 由 DESIGN / IMPLEMENTATION 落。
- **基线**：全量 **2339 passed / 36 skipped / 0 failed**（2026-12-01，v3.11.6，1068.17 s）。
- **回归纪律**（P-033 教训）：后台全量回归期间禁止并发任何 pytest，避免 pytest tmpdir 编号冲突。

---

## 4. 综合分析

### 4.1 关键发现总结

1. **评审 §2.1 的一半已修复，但残留错配更严重**：DF 已是真 t-ratio、`+4.8/T` 已删；但 `demean=True` + 无截距临界值使 size 从 5% 膨胀到 **31%**。这不是「功效高」，是过度拒绝。[E1 F-3；E3 F-2]
2. **DF 的修复以「临界值匹配」为主，不是「重写 t-ratio」**：显式截距 τ_μ 与「demean + τ_μ 临界值」实测 size / power 几乎一致；D-DF1 更精确，D-DF2 改动最小。[E1 §3.2.1]
3. **VR 的 m 修正主要修点估计偏差，z2 主要修异方差 size**：现行 mean VR 在 T=231 偏低 1.8%；异方差下 z1 size 13%-15%，z2 回到 5%。[E1 F-7/F-8]
4. **VR 的 H₀ 标签只改了一半**：统计表已写 `uncorrelated`，分类规则表仍写 `RW`；测试 docstring 仍写 `RW`。[E3 F-9]
5. **Little 的根因是 EM 不是精确 EM**：只填条件均值、缺条件协方差 → Σ̂ 低估 5.2% → d² 膨胀 → size **36%**；精确 EM 回到 **6%**。评审 §2.4 的伪 p 值已修，但这个残留更实质。[E1 F-11；E3 F-10]
6. **Little 的 df 与模式处理是第二层缺陷**：10% MCAR 下 df ≈164 vs 原始 ≈386-388（两次独立探针：stat_probe 387.9 / em_probe 385.85）；50% 缺失时 df 塌缩到 1-21（[存档](../../out/p036_little_extreme_probe.json)），p 非单调；reject 结论不可解释。[E1 F-12]
7. **伪 p 语义仍在 checker**：`max(0.01, 1−2·rate)` 以 `little_mcar_pvalue` 输出，N=1 时 0.4 → `diagnose` 判 MCAR；docstring 的 0.5/0.01 与现码不一致。[E1 F-13/§3.2.4]
8. **测试缺口是系统性的**：三处缺陷的现有测试都只做「形式 / 弱断言」，没有 size、df、偏差、负例；因此 31% / 36% 的 size 仍可通过。[E3 F-5/F-14]

### 4.2 技术 landscape

| 方案族 | 代表 | 检验对象 | 零分布 / 尺寸 | 本批适用 |
|--------|------|---------|---------------|---------|
| DF t-ratio（零均值） | Dickey-Fuller 1979 | 单位根 | τ 表 | 否（因子水平非零均值） |
| DF t-ratio（含截距） | Dickey-Fuller 1979/1981；MacKinnon 1991/1994/2010 | 单位根（含截距） | τ_μ 表 / 响应面 | **是（D-DF1/2）** |
| VR z1（同方差） | Lo-MacKinlay 1988 | 水平序列无自相关 | N(0,1)（同方差） | 部分（仅标签 / 回退） |
| VR z2（异方差稳健） | Lo-MacKinlay 1988；`arch` | 水平序列无自相关 | N(0,1)（异方差稳健） | **是（D-VR1）** |
| Little χ²（EM） | Little 1988；Li 2013 | MCAR | χ²(Σp_j−p) | **是（D-L1）** |
| 缺失率启发式 | 现码 checker | 无 | 无 | 否（伪 p） |

### 4.3 研究空白

- 本仓没有「DF 生产路径 size」的测试记录；现有测试只覆盖 `demean=False` 的参考实现。
- 本仓没有「VR m 修正 / z2」的实现与测试；也没有 H₀ 文案的机械断言。
- 本仓没有「Little 精确 EM / df / singleton / 奇异」的测试；现有测试只覆盖形式。
- 本仓没有「伪 p 回退」的负例；`missingness_checker` 的 N<2 行为未被测试。
- 本仓没有 P-036 的真实因子 before/after 标签快照；`StatisticalClassifier` 已不在生产路由（F-15），是否需要真实面板快照由 DESIGN 裁决（U-6）。

### 4.4 推荐方案与理由（调研倾向，非设计冻结）

**推荐组合：D-DF1（或 D-DF2）+ D-VR1 + D-L1 + D-C1/C2 + 标签修正 + patch 3.11.7。**

- **D-DF1（精确含截距 τ_μ + MacKinnon 响应面）**：
  - J1 对象正确：H₀ 是含截距单位根；τ_μ 与临界值匹配。
  - 外部锚点最强：DF 1979/1981 + MacKinnon 1991/1994/2010 + statsmodels 实现。
  - 代价：修改 `_compute_panel_df_tau` 的回归形式与 `_df_critical_value`；测试需从 `demean=False` 迁移到 τ_μ。
  - 若 DESIGN 优先最小改动，**D-DF2**（保留 demean，仅改临界值）在实测上等价（5.11% vs 5.05%），但需在 docstring 声明「去均值近似 τ_μ」。
- **D-VR1（m + z1 + z2）**：
  - J1 对象正确：保留水平序列持续性语义；H₀=VR=1。
  - J2 尺寸：z2 在异方差下 4.9%-5.5%；z1 仍保留作同方差诊断。
  - 代价：`classify` 的标签可能变化；需 before/after 合成面板快照 + CHANGELOG。
  - 若 DESIGN 选择 D-VR2（仅标签），必须显式披露 z1 异方差 size 12%-15%，并登记 U-2；这是验收 ② 允许的回退。
- **D-L1（精确 EM + 全模式 + Σ̃ + 奇异一致）**：
  - J1 / J2：MCAR size 6%（精确 EM）vs 36%（现行）；df=Σp_j−p；奇异不再 df 累加。
  - 代价：`_em_estimate` 需要条件协方差项；性能需在 IMPLEMENTATION 测量（当前 N=10 的探针 100 次约 20 s，单次 <0.2 s；大 N 需评估）。
  - D-L2（仅修 pattern/df）不能解决 size，**不推荐**。
- **D-C1 / D-C2（删除伪 p / 改名 prior）**：
  - J1：输出键语义一致；N<2 或异常时 NaN + status，不再以 0.4 判 MCAR。
  - 代价：`diagnose` 在 NaN 时走 MAR 默认（prior 0.3），行为变更需披露；若新增 status 键，更新契约。
- **标签修正**：将 `VR rejects RW?` 改为 `VR rejects H₀: uncorrelated (VR=1)?`，并在类 docstring 注明「VR 检验水平序列自相关；单位根由 DF 检验」。这是验收 ② 的文案部分。

> **证据纪律说明**：D-DF1/D-VR1/D-L1 的选择由 §3.3 的 T1 文献 + §3.2 的 E1 读数共同支撑；**不得用真实因子标签反推 q / alpha / 临界值**。合成面板的 size / power 是预注册诊断，不是调参目标。

### 4.5 预注册判据（Step 3 前冻结）

| # | 判据 | 通过条件 | 适用候选 | 证据出口 |
|---|------|---------|---------|---------|
| J1 | 对象 / 口径正确性 | DF：含截距 τ_μ 或明确的去均值近似；VR：H₀=水平序列无自相关；Little：df=Σp_j−p、Σ̃=nΣ̂/(n−1) | 全部 | 本文件 §3.4 |
| J2 | 尺寸控制 | 合成 H₀ 下 size 点估计 ≤7%（DF ρ=1；VR 异方差；Little MCAR；DF/VR ≥500 次、Little ≥200 次；同时报告二项 95% CI） | D-DF1/2；D-VR1；D-L1 | Step 3/9 标定脚本 |
| J3 | 功效 | DF ρ=0.95/0.98；VR AR(1)>0；Little MAR：报告 power（不强制 ≥80%，但不得低于现行同 size 水平） | 同上 | 同上 |
| J4 | 契约 / 依赖 | 公开 API 签名不变；既有诊断键名不变或显式新增并更新测试；零新增运行时依赖；Python 3.9 | 全部 | 代码 diff + 测试 |
| J5 | 可复现 / 无数据迁就 | 探针脚本 + JSON 可复跑；合成面板快照；**不得用真实标签选择口径 / 阈值 / q** | 全部 | `out/p036_*` + Step 9 快照 |
| J6 | 披露 / 版本 | docstring + CHANGELOG 披露行为变更；patch 3.11.7；六锚点 | 全部 | 文档 + 审查 |

**决策规则**：

1. J1 / J4 为硬门：任一不通过 → 排除该候选；
2. 通过硬门的候选比较 J2 / J3；D-VR2（仅标签）可豁免 J2，但必须在 J6 披露 z1 异方差 size 12%-15%，并登记 U-2；
3. 若 D-DF1 与 D-DF2 均通过，优先 D-DF2（最小改动）或 D-DF1（精确性），由 DESIGN 按契约成本裁决；
4. 若 D-L1 的性能不可接受（大 N），可降级为「精确 EM + 全模式」但保留 df/奇异修正；**不得**保留 fill-in EM 而声称 size 已修；
5. **禁止**：看真实标签后调整 q / alpha / 临界值 / singleton 规则；E1 合成读数不得进入任何选择规则。

### 4.6 不建议的做法

| 做法 | 为什么不做 | 证据 |
|------|-----------|------|
| 保持 DF 现状 + 文档 | size 31%，不是可接受的检验 | E1 F-3 |
| 改回 `demean=False` + τ 临界值 | 因子水平非零均值，零均值假设不成立；且与评审「应去均值」相反 | E3 / E1 |
| VR 仅改标签、不披露 | 异方差 size 12%-15%，会误导下游 | E1 F-8 |
| Little 仅修 singleton/df、保留 fill-in EM | size 仍 20%-36% | E1 F-11 |
| 用缺失率启发式冒充 p 值 | `little_mcar_pvalue=0.4` → MCAR；语义误标 | E1 §3.2.4 |
| 用真实因子标签反推 q / alpha / 阈值 | data snooping；违反 P-032/P-033 预注册纪律 | E4 / P-033 E-4 |

### 4.7 键 / 接口 / 版本 / 披露

- **DF**：`classify` 签名不变；`_compute_panel_df_tau` / `_df_critical_value` 为私有方法，可改；docstring 必须写清「τ_μ / 含截距 / MacKinnon」。
- **VR**：`classify` 返回字符串不变；新增 `_panel_variance_ratio`（或内联）返回 `vr, z1, z2`；docstring / 类表 / 测试文案统一为「H₀: levels uncorrelated (VR=1)」。
- **Little**：`_little_mcar_test` 返回键不变；`_em_estimate` 变精确；`missingness_checker` 的 `little_mcar_pvalue` 在不可检验时为 NaN（D-C1）或保留 `mcar_prior_heuristic`（D-C2）。
- **版本**：3.11.6 → **3.11.7**；CHANGELOG 记录「DF 临界值改为含截距 τ_μ / VR 增加 m 修正与 z2 / Little 改为精确 EM + 全模式 / 删除伪 p 回退」。
- **披露**：VR 若选 D-VR2，披露 z1 异方差 size；Little 若采 D-C1，披露 N<2 时不再判 MCAR；DF 披露「去均值近似 vs 精确含截距」的差异（若选 D-DF2）。

### 4.8 风险与回退

| 风险 | 触发条件 | 缓解 |
|------|---------|------|
| DF 标签分布大幅变化 | 随机游走 / 近似单位根面板从「stationary」转「mixed」 | 合成面板 before/after；P-036 不改 P-032/P-033 阈值；`StatisticalClassifier` 不在生产路由（F-15） |
| VR 标签变化 | z2 在异方差面板上改变 `vr_rejects` | 合成 + 真实（若可用）快照；CHANGELOG；可回退 D-VR2 |
| Little 性能 | 大 N / 多模式下精确 EM 变慢 | 在 IMPLEMENTATION 测量；必要时限制模式数 / 迭代；不得牺牲 size |
| Little 契约 | `little_mcar_pvalue` 由数变 NaN | 显式披露；`diagnose` 走 MAR 默认；测试 N<2 负例 |
| 测试迁移 | 现有测试硬编码 −1.95 / «RW» / 弱断言 | 逐案迁移；新增 size / df / 负例；保留 legacy 断言 |
| 误用真实标签 | 用真实因子结果选 q / alpha / 阈值 | J5 禁止；探针只用合成面板 |

---

## 5. 幻觉抑制审查（Step 1 自检 + Step 2 异构复核完成）

### 5.1 文献验证

| 引用 | DOI | 验证方式 | 状态 |
|------|-----|---------|------|
| Dickey & Fuller (1979) | 10.1080/01621459.1979.10482531 | Crossref 元数据（JASA 74(366a), 427-431） | ✅ 元数据已核；摘要未读（T3 元数据级；方法内容由 statsmodels / MacKinnon 1994 支撑） |
| Dickey & Fuller (1981) | 10.2307/1912517 | Crossref 元数据（Econometrica 49(4), 1057-） | ✅ 元数据已核；摘要未读（T3 元数据级） |
| Fuller (1976) | 无 DOI | 教科书 Table 8.5.2；T3 | ⚠️ 未独立核验（仅方法线索，不承载阻断断言） |
| MacKinnon (1991) | 无 DOI | WebSearch 多源页码 267-276；MacKinnon 一手论文引用 | ⚠️ T3 章节级；未读正文 |
| MacKinnon (1994) | 10.1080/07350015.1994.10510005 | Crossref 元数据（JBES 12(2), 167-176）+ statsmodels 文档 | ✅ 元数据已核；摘要未读（T3 元数据级 + T1-code statsmodels） |
| MacKinnon (2010) | 无 DOI（QED WP 1227） | statsmodels 文档 + Queen's WP | ⚠️ T3 工作论文 |
| Lo & MacKinlay (1988) | 10.1093/rfs/1.1.41 | Crossref 元数据（RFS 1(1), 41-66）+ 教学笔记公式 + `arch` 源码 | ✅ 公式级已核（T1 / T1-code） |
| Lo & MacKinlay (1989) | 10.1016/0304-4076(89)90083-3 | Crossref 元数据（J Econometrics 40(2), 203-238） | ✅ 元数据已核；摘要未读（T3 元数据级） |
| Lo & MacKinlay (1990) Erratum | 10.1093/rfs/3.1.ii | Crossref 元数据（RFS 3(1), ii） | ✅ 元数据已核（T3 元数据级） |
| Little (1988) | 10.1080/01621459.1988.10478722 | Crossref 元数据（JASA 83(404), 1198-1202）+ Li (2013) 公式 | ✅ 元数据 + 公式级已核（T1） |
| Little & Rubin (2019) | 10.1002/9781119482260 | Crossref 元数据（Wiley monograph, 3rd ed.） | ✅ 元数据已核（T3 教科书） |
| Li (2013) | 10.1177/1536867X1301300407 | Crossref 元数据 + 摘要 + 工作论文全文 | ✅ 摘要 + 公式级已读（T1） |
| Charles & Darné (2009) | 10.1111/j.1467-6419.2008.00570.x | Crossref 元数据 + 摘要（JES 23(3), 503-527） | ✅ 摘要已读（T1） |
| `arch` 8.0.0 | 软件 | 本地源码 `arch/unitroot/unitroot.py` | ✅ 已读（T1-code） |
| `statsmodels` 0.14.4 | 软件 | 本地 `mackinnoncrit` 实测 + 文档 | ✅ 已实测（T1-code） |

### 5.2 技术声明验证

| 声明 | 来源 | 验证状态 |
|------|------|---------|
| 现行 DF 是真 t-ratio、无 `+4.8/T` | E3 代码 [L84-L129]；Grep | ✅ 已读 |
| `demean=True` + −1.95 的 size ≈31% | E1 `p036_stat_probe.json` A 表 | ✅ 可复跑 |
| τ_μ 5% 临界值 T=231 = −2.8741 / ∞ = −2.86154 | `statsmodels` 0.14.4 实测 | ✅ 已实测 |
| 现行 VR mean 偏低 1.8%（T=231） | E1 B 表 | ✅ 可复跑 |
| 现行 z1 异方差 size 12%-15%；z2 4.9%-5.5% | E1 B 表 | ✅ 可复跑 |
| 现行 Little size 36%；精确 EM 6% | E1 `p036_little_em_probe.json` | ✅ 可复跑 |
| 现行 EM diag 0.9479 vs 精确 0.9932 | E1 | ✅ 可复跑 |
| 现行 df 164 vs 原始 386（10% MCAR） | E1 C 表 | ✅ 可复跑 |
| N=1 回退返回 0.4 | E1 D 表 | ✅ 可复跑 |
| `StatisticalClassifier` 不在生产路由 | E3 `pipelines_v2.py` L1239-1240 | ✅ 已读 |
| LM m / z2 公式 | LM 1988 + 教学笔记 + `arch` 源码 | ✅ 公式级已核 |
| Little df / Σ̃ / 精确 EM | Li 2013 工作论文 + Little 1988 元数据 | ✅ 公式级已核 |

### 5.3 待修正项

- [x] **Step 2 异构复核**：独立重取全部 DOI（10/10：9 条经 `get_crossref_paper_by_doi` 重取命中；Li 2013 两次返回空后经 Crossref REST `api.crossref.org` 降级重取成功——Li / *The Stata Journal* 13(4), 795-809）；复跑 `out/p036_*` JSON 逐字段（`out/p036_step2_verify.py`，**111 PASS / 0 FAIL**）；确认 J1-J6 在 Step 3 前冻结（本轮零改动）。（完成）
- [x] **Step 2 复核**：z2 参数化与 `arch` 8.0.0 一致（`unitroot.py` L1741/L1755/L1757/L1762 独立重读：`m=q(nq−q+1)(1−q/nq)`、`delta=nq·z2[k:]@z2[:-k]/scale`、`theta=4Σ(1−k/q)²δ`、`stat=sqrt(nq)(VR−1)/sqrt(theta)`，与探针逐项一致）；df=Σp_j−p 的 singleton 口径与 Li 2013 / R `misty::na.test` 一致（df 覆盖全部模式、不删 singleton）；精确 EM 的 C 项经完备性 sanity 验证（完整数据下 em_exact 的 mu/sigma 与样本均值 / MLE 协方差差 0 / 6.7e-16）。（完成）
- [x] **Step 2 复核**：D-DF2 近似 size 已由 A 表三档覆盖（5.10% / 5.11% / 4.94%，均 ≤7%）。（完成）
- [x] **Step 2 复核**：checker 回退可达路径确认（N<2 触发；N=1 → 0.4 → `diagnose` 判 MCAR）；D-C1 下 `diagnose` 行为变更已写入 §4.7 / §6.5。（完成）
- [x] **Step 2 复核**：基线 2339/36/0（PROGRESS P-033 行）与 v3.11.6（pyproject L7）确认；受审三模块 + 测试文件 git 无改动（`git status --short` 定向核对）；全量回归纪律沿用 P-033 教训（回归期间禁止并发 pytest）。（完成）

### 5.4 异构复核记录（Step 2，2026-12-02，换模型 pass）

> **异构声明**：RESEARCH 撰写为 DeepSeek 会话（Step 1）；本复核为 GLM 会话（Step 2）→ RULE-5。
> **结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / **4×P3（V-1~V-4），全部就地修复**；v1.0 draft → **v1.1 verified**，可进入 Step 3。

**复核方式**：① 代码 / 测试锚点 `grep -n` 全量重定位（三模块 + 4 测试文件 + `pipelines_v2.py`）；② E1 声明读数对三份 JSON 逐字段复算（`out/p036_step2_verify.py`）；③ DOI 独立重取（本轮 fetch 链独立于 Step 1）；④ `statsmodels` mackinnoncrit 临界值重测 + 精确 EM 完备性 sanity；⑤ `arch` z2 参数化源码独立重读；⑥ 探针只读性质确认；⑦ 四元块 / 预注册判据 / 降级链 / F1 引用日期 / 禁用词逐项检查。

**机械读数**：

| 项 | 结果 |
|----|------|
| 代码锚点 | statistical_classifier 11 锚点（L13/L19/L54/L64-L68/L85/L135/L146/L150 等）+ missing_diagnoser 7（L362/L382/L384/L386/L421/L457/L460）+ missingness_checker 7（L41/L67/L79/L92/L96-97/L121）+ pipelines_v2 L1239 全部命中 |
| 测试锚点 | test_fix_p0_df_tau（L86 −1.95 / L135 demean=False / L181-187 demean effect）+ test_step7（L43 「VR rejects RW」）+ test_fix_p0_little_mcar（L84/L107/L118/L142/L162 弱断言）全部命中；checker 无独立测试文件（glob `**/*missing*` 0 命中）→ F-14 成立 |
| E1 复算 | A 表 3×H₀ 行×4 字段 + 3×crit 对 + 2×power 行×4 字段、B 表 9 行×5 字段、C 表 4 场景×5 字段、D 表 2 键、EM 探针 7 字段——**111/111 与正文吻合** |
| DOI 重取 | 10/10 成功（DF1979/DF1981/LM1988/LM1989/Erratum/Little1988/MacKinnon1994/Charles-Darné/Little-Rubin 经 MCP 重取；Li 2013 两次空 → REST 重取成功）；未静默跳过 |
| mackinnoncrit 重测 | c: −2.88594 / −2.87413 / −2.86734 / −2.86154（∞）；n: −1.94345 / −1.94222 / −1.94155 / −1.941（∞）——与正文四位小数全部吻合 |
| EM sanity | em_exact 完整数据 mu max diff = 0.0；sigma max diff = 6.66e-16（机器精度）→ 条件协方差 C 项实现正确 |
| z1 一致性 | vr_lm 的 z1 与 φ1=2(2q−1)(q−1)/(3qT) 手工重算逐位一致（≤1e-12）；z2 参数化另由实证 size（iid/het ≈5%）+ arch 源码双重支撑 |
| 探针只读 | 3 个探针脚本仅 `write_text` 到 `out/p036_*.json`；生产代码 / 测试 git 无改动 |
| 版本 / 基线 | pyproject L7 `version = "3.11.6"`；PROGRESS P-033 行 2339/36/0（1068.17 s）确认 |
| 禁用词 | 「近期 / 最新 / 待核」0 命中；引用状态无无证据条目 |

**发现清单（4×P3，全部就地修复）**：

| ID | 级别 | 位置 | 缺陷 | 处置 |
|----|------|------|------|------|
| V-1 | P3 | §3.0 F-2 / §3.2.1 | 「demean=True 等价于含截距」表述过强——去均值水平回归与显式截距 Δy 回归的均值参考系、残差自由度（T−1 vs T−2）均不同，是近似而非等价（E1：size 5.11% vs 5.05%） | 已修：F-2 与 §3.2.1 改「去均值近似含截距（非严格等价）」；§3.4.1 表格原分类不变 |
| V-2 | P3 | §3.2.1 | 「有限样本修正（T 依赖）在 T≥120 时 <1%」标注为「实测」，但未单独运行 ∞ 临界值对照模拟 | 已修：改为「未单独实测；T 依赖项 ≤0.025 统计量单位，远小于水平错配 ≈0.92」的推断式表述并显式标注 |
| V-3 | P3 | §3.0 F-12 / §4.1 #6 | 「原始 df」在两处引用不同来源的两次独立读数（stat_probe 387.9 vs em_probe 385.85）未标注双源，§4.1 里的「386」无出处指向 | 已修：两处改为「≈386-388（两次独立探针）」并注明来源 |
| V-4 | P3 | §3.0 F-12 / §3.2.3 | 50% 缺失读数（df 1-21 / singleton 88-96 / 1 次 NaN）来自 Step 1 未存档的一次性命令，不满足 J5 可复现 | 已修：`out/p036_little_extreme_probe.py` 以同一随机流（seed=7，multivariate_normal → mask 顺序）精确复现并落盘 JSON；F-12 / §3.2.3 改引存档工件 |

**未升级 / 维持原判的项**：z2 公式参数化（δ 含 nq + stat √nq）与 arch 一致，无需改；F-9「H₀ 标签只改一半」维持（代码事实：L13 uncorrelated vs L19 RW）；「D-VR2 仅标签」回退路径的披露要求（§4.4 / J2 决策规则）维持；Li 2013 经 REST 降级重取不改变 T1 等级（元数据 + 公式级已读不变）；Step 1 自检已修正的 4 处（VR 异方差均值措辞 / MR 行功效标注 / 双探针重复说明 / J2 样本量口径）复核确认无需再改。

---

## 6. 对设计的输入

### 6.1 候选方案接口形态

| 方案 | 接口 / 计算 | 改动面 | 前置条件 |
|------|------------|--------|---------|
| D-DF1 | `_compute_panel_df_tau(arr, demean=True)` 改为显式截距回归；`_df_critical_value(T, alpha)` 返回 τ_μ / MacKinnon | 2 个私有方法 + docstring | 接受 T−2 残差 df；测试迁移 |
| D-DF2 | 保留去均值统计量；`_df_critical_value` 返回 τ_μ / MacKinnon | 1 个私有方法 + docstring | 接受「去均值近似 τ_μ」表述 |
| D-VR1 | 新增 `_panel_variance_ratio(arr, q)` → `vr, z1, z2`；`classify` 用 z2 | Step 1 内联代码 + docstring | 接受标签变化；合成快照 |
| D-VR2 | 只改 docstring / 类表 / 测试文案 | 文档 | 披露 z1 异方差 size 12%-15% |
| D-L1 | `_em_estimate` 精确 EM；`_little_mcar_test` 全模式 + df + 奇异一致 | 2 个方法 + 测试 | 性能评估；Σ̃ 口径 |
| D-C1 | `_little_mcar_test_simplified` 返回 NaN；`diagnose` 不判 MCAR | checker 1 个方法 + `diagnose` | 契约（NaN）披露 |
| D-C2 | 新增 `mcar_prior_heuristic`；`little_mcar_pvalue=NaN` | checker + 新键 | DESIGN 裁决新键 |

### 6.2 关键约束

- 零新增运行时依赖；生产 import 不得引入 `arch` / `statsmodels`。
- Python 3.9 语法；`StatisticalClassifier` / `MissingTypeDiagnoser` / `MissingnessMechanismChecker` 公开签名不变。
- `StatisticalClassifier` 不在生产路由（`pipelines_v2.py` L1239-1240）；行为变更影响面为 demo / scripts / tests / 公开 API。
- 版本 patch 3.11.7；CHANGELOG + 六锚点；全量回归 0 新增失败。
- 不得用真实因子标签反推 q / alpha / 临界值；合成面板的 size / power 是预注册诊断。
- P-032/P-033 的阈值（0.25/0.30）与 P-036 无关，不得回改。

### 6.3 风险

- **DF**：修正后随机游走面板从「过度判 stationary」转为「mixed」，分类分布变化；需合成面板 before/after。
- **VR**：z2 在异方差面板上改变 `vr_rejects`；m 修正改变 VR 点估计；需快照 + CHANGELOG。
- **Little**：精确 EM 改变 d²/p；现有测试的弱断言需迁移；大 N 性能需测量。
- **checker**：NaN 语义改变 `diagnose` 的 MCAR 判定；N<2 / 异常路径需负例。
- **测试**：现有测试硬编码 −1.95 / «RW» / 弱断言；迁移时须保留 legacy 断言并新增 size 断言。

### 6.4 未决项登记（四元块）

- **U-0 评审原文 vs 现码：P-036 立项前提重述**（**本轮调研关闭**）
  - **判据**：以现码事实为准，区分「已修复」与「残留缺陷」。
  - **触发条件**：无（已关闭）；若后续发现 `e6eddf1` 之外的回归，另立新项。
  - **当前倾向**：DF 的 Bartlett / `+4.8/T` 已修；Little 的 `1/(1+F)` 已修；残留为 DF 临界值错配、VR 无 m/z2、Little 精确 EM / df / 奇异、checker 伪 p。
  - **证据等级**：E3 + git log（`e6eddf1` / `9ae1047`）。

- **U-1 DF 口径：显式含截距 τ_μ vs 去均值近似 vs 仅改声明**
  - **判据**：J1（含截距 / 明确近似）+ J2（size ≤7%）+ J4（契约最小改动）。
  - **触发条件**：Step 3 DESIGN 启动前。
  - **当前倾向**：D-DF1 或 D-DF2；D-DF3/D-DF4 排除。
  - **证据等级**：E1（31% → 5%）+ T1（DF 1979/1981；MacKinnon 1991/1994/2010）+ T1-code（statsmodels）。

- **U-2 VR 口径：m+z1+z2 vs 仅标签 vs 改对象**
  - **判据**：J1（H₀ 语义）+ J2（异方差 size ≤7%，或显式豁免并披露）+ J4。
  - **触发条件**：Step 3 DESIGN 启动前。
  - **当前倾向**：D-VR1；若 DESIGN 选 D-VR2，必须披露 z1 异方差 size。
  - **证据等级**：E1（z1 12%-15% vs z2 5%）+ T1（LM 1988/1989；Charles-Darné 2009）+ T1-code（`arch`）。

- **U-3 Little 实现：精确 EM vs 仅修 pattern/df vs 保持现状**
  - **判据**：J1（df=Σp_j−p；Σ̃）+ J2（MCAR size ≤7%）+ J4。
  - **触发条件**：Step 3 DESIGN 启动前。
  - **当前倾向**：D-L1；D-L2/D-L3 排除。
  - **证据等级**：E1（36% → 6%；diag 0.9479 → 0.9932）+ T1（Little 1988；Li 2013；Little-Rubin 2019）。

- **U-4 checker 伪 p：删除 / 改名 / 保持**
  - **判据**：J1（键语义）+ J4（契约）+ J6（披露）。
  - **触发条件**：Step 3 DESIGN 启动前。
  - **当前倾向**：D-C1（NaN + status）或 D-C2（prior 分离）；D-C3 排除。
  - **证据等级**：E3（L95-121）+ E1（N=1 → 0.4）+ T1（Li 2013 §1）。

- **U-5 H₀ 文案：uncorrelated vs random walk**
  - **判据**：J1（与统计对象一致）；文案可机械断言。
  - **触发条件**：Step 3 DESIGN 启动前（随 VR 一起裁决）。
  - **当前倾向**：`H₀: levels uncorrelated (VR=1)`；删除 `VR rejects RW?`。
  - **证据等级**：E3（L13/L19）+ T1（LM 1988）。

- **U-6 真实因子 before/after 快照**
  - **判据**：`StatisticalClassifier` 是否进入任何决策链；若否，合成面板足够。
  - **触发条件**：Step 9 或下游新增消费。
  - **当前倾向**：合成面板 + 可选真实面板（若数据可得）；不用真实标签选口径。
  - **证据等级**：E4 + E3（`pipelines_v2.py` L1239-1240）。

> **净进展**：本轮关闭 U-0（立项前提重述），新开 U-1~U-6（均带可机械识别的触发条件），满足「关闭 ≥1 或新开 ≥1 且带触发条件」。

### 6.5 决策矩阵（供 Step 3）

| 若 DESIGN 选择 | 需要写死 | 需要新增测试 | 版本 |
|----------------|---------|-------------|------|
| D-DF1 | 显式截距回归；τ_μ 临界值 / MacKinnon；T−2 | size（ρ=1）、power（ρ=0.95/0.98）、τ_μ vs 参考 OLS | 3.11.7 |
| D-DF2 | 去均值近似声明；τ_μ / MacKinnon 临界值 | size、power、文案 | 3.11.7 |
| D-VR1 | m 公式；z1/z2；H₀ 文案 | mean VR≈1；iid/异方差 size；z2 手算例 | 3.11.7 |
| D-VR2 | H₀ 文案；z1 异方差 size 披露 | 文案断言；size 披露（不修） | 3.11.7 |
| D-L1 | 精确 EM；df=Σp_j−p；Σ̃；奇异一致 | MCAR size；df；singleton；奇异；MAR power；EM 解析例 | 3.11.7 |
| D-C1 | NaN 语义；`diagnose` 行为 | N<2 负例；NaN 不判 MCAR | 3.11.7 |
| D-C2 | `mcar_prior_heuristic`；status | 新键契约；prior 不参与判定 | 3.11.7 |

---

## 7. 参考文献

> **F1 口径**：下列条目全部于 **2026-12-02 读取**（读取日）；括注内年份为**发布日**。验证深度分级：DOI 元数据已核 + 摘要 / 公式级已读为 T1；仅元数据或章节级为 T3；软件源码为 T1-code。

1. Charles, A., & Darné, O. (2009). Variance-Ratio Tests of Random Walk: An Overview. *Journal of Economic Surveys*, 23(3), 503-527. DOI: [10.1111/j.1467-6419.2008.00570.x](https://doi.org/10.1111/j.1467-6419.2008.00570.x).（T1；摘要已读）
2. Dickey, D. A., & Fuller, W. A. (1979). Distribution of the Estimators for Autoregressive Time Series with a Unit Root. *Journal of the American Statistical Association*, 74(366a), 427-431. DOI: [10.1080/01621459.1979.10482531](https://doi.org/10.1080/01621459.1979.10482531).（T3 元数据级；方法内容由 statsmodels / MacKinnon 1994 支撑）
3. Dickey, D. A., & Fuller, W. A. (1981). Likelihood Ratio Statistics for Autoregressive Time Series with a Unit Root. *Econometrica*, 49(4), 1057-1072. DOI: [10.2307/1912517](https://doi.org/10.2307/1912517).（T3 元数据级）
4. Fuller, W. A. (1976). *Introduction to Statistical Time Series*. Wiley. Table 8.5.2.（T3；教科书，未独立核验）
5. Li, C. (2013). Little's Test of Missing Completely at Random. *The Stata Journal*, 13(4), 795-809. DOI: [10.1177/1536867X1301300407](https://doi.org/10.1177/1536867X1301300407).（T1；摘要 + 工作论文公式级已读）
6. Little, R. J. A. (1988). A Test of Missing Completely at Random for Multivariate Data with Missing Values. *Journal of the American Statistical Association*, 83(404), 1198-1202. DOI: [10.1080/01621459.1988.10478722](https://doi.org/10.1080/01621459.1988.10478722).（T1；元数据 + 公式级已核）
7. Little, R. J. A., & Rubin, D. B. (2019). *Statistical Analysis with Missing Data* (3rd ed.). Wiley. DOI: [10.1002/9781119482260](https://doi.org/10.1002/9781119482260).（T3；教科书）
8. Lo, A. W., & MacKinlay, A. C. (1988). Stock Market Prices Do Not Follow Random Walks: Evidence from a Simple Specification Test. *The Review of Financial Studies*, 1(1), 41-66. DOI: [10.1093/rfs/1.1.41](https://doi.org/10.1093/rfs/1.1.41).（T1；公式级已核）
9. Lo, A. W., & MacKinlay, A. C. (1989). The Size and Power of the Variance Ratio Test in Finite Samples: A Monte Carlo Investigation. *Journal of Econometrics*, 40(2), 203-238. DOI: [10.1016/0304-4076(89)90083-3](https://doi.org/10.1016/0304-4076(89)90083-3).（T3 元数据级）
10. Lo, A. W., & MacKinlay, A. C. (1990). Erratum. *The Review of Financial Studies*, 3(1), ii. DOI: [10.1093/rfs/3.1.ii](https://doi.org/10.1093/rfs/3.1.ii).（T3 元数据级）
11. MacKinnon, J. G. (1991). Critical Values for Cointegration Tests. In R. F. Engle & C. W. J. Granger (Eds.), *Long-Run Economic Relationships: Readings in Cointegration* (Chapter 13, pp. 267-276). Oxford University Press.（T3；章节级，页码经多源核对）
12. MacKinnon, J. G. (1994). Approximate Asymptotic Distribution Functions for Unit-Root and Cointegration Tests. *Journal of Business & Economic Statistics*, 12(2), 167-176. DOI: [10.1080/07350015.1994.10510005](https://doi.org/10.1080/07350015.1994.10510005).（T3 元数据级 + T1-code statsmodels）
13. MacKinnon, J. G. (2010). Critical Values for Cointegration Tests. Queen's University, Department of Economics, Working Paper 1227. URL: [https://www.econ.queensu.ca/research/working-papers/1227](https://www.econ.queensu.ca/research/working-papers/1227).（T3；工作论文）
14. `arch` 8.0.0. `arch/unitroot/unitroot.py`, `VarianceRatio._compute_statistic`. 本地源码 2026-12-02 读取.（T1-code）
15. `statsmodels` 0.14.4. `statsmodels.tsa.adfuller` / `statsmodels.tsa.adfvalues.mackinnoncrit`. 本地实测 2026-12-02.（T1-code）

---

**Review 签字**: _________ 日期: _________
