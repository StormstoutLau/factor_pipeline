# 调研文档：P-045 modules 统计实现缺陷批次

---
id: p045-modules-statistical-defects-RESEARCH
type: design
version: 1.2
status: verified
date: 2026-12-05
depends: [p043-little-input-contract-RESEARCH, p036-statistical-caliber-RESEARCH]
upstream: null
---

> **Feature**: 修复/裁决 `modules/*/core` 的 13 项统计实现缺陷（M-1~M-13）+ AET `abs(SR)` 语义项（P3）；每项给出「修 / 文档化 / 延后」裁决、红→绿单测、before/after 诊断读数，并披露全部相关开关默认关闭、opt-in 默认路径数值不变。
> **创建日期**: 2026-12-05
> **状态**: **verified**（Step 2 异构复核 PASS_WITH_FIXES：0×P1/**1×P2**/6×P3 就地修复，记录 §8；静态证据裁决见 §5.3；**E1 补跑探针** `out/p045_probe.py → out/p045_readings.json`，读数记录 §9）
> **Spec 步骤**: Step 1-2
> **来源**: [PROGRESS.md](../../docs/PROGRESS.md) P-045 行｜[REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) §9.2.1 / §9.2.2 / §9.6 / §10.1 / §10.2 / §10.3 / §10.5｜[P-043 RESEARCH](../p043-little-input-contract/RESEARCH.md)（M-13 耦合与 `_LITTLE_MAX_N` 护栏）

---

## 1. 调研目标

**核心问题**：

1. **13 + 1 项是否原样成立、触发面各是什么**：REVIEW §9.2.1 列出 M-1~M-13，§9.2.2 追加 AET `abs(SR)` 语义项。逐项回到当前工作树（v3.13.2）核对代码、默认开关与实际调用方，区分「可达缺陷 / 潜在缺陷 / 死代码 / 文档缺陷」。
2. **每项应「修 / 文档化 / 延后」**：P2（M-1/M-4/M-5/M-8）是否需改变数值口径？P3（M-2/M-3/M-6/M-7/M-9~M-13 + AET）在无调用方/死代码前提下，修实现是否引入不必要风险？哪些只做语义披露即可？
3. **修复如何被测试与读数锁定**：验收要求「每项红→绿单测（至少覆盖 IFE sign / MAR NaN / pseudo chi2 / Lewbel mask / condition number / bfill）+ before/after 诊断读数 + opt-in 默认不变」。测试矩阵、读数口径与 P-043 护栏（N>80 → `not_testable`）如何对齐？

## 2. 调研方法

### 2.1 使用的工具

| 工具 | 用途 | 查询 / 对象 |
|------|------|-------------|
| Read | 源码逐行直读（T1） | `ife_checker.py` L28-90 / `lewbel_iv.py` 全文 / `regularized_dols.py` L54-88 / `missing_diagnoser.py` L304-331、L544-621 / `missingness_checker.py` 全文 / `evaluators.py` L496-523 / `base.py` 全文 / `FactorNeutralizer.py` L640-710、L780-835、L900-950 / `symmetric.py` L45-110 / `factor_health/__init__.py` L661-695 / `threat_assessor.py` L95-160 / `imputers.py` L125-155 / `aet_checker.py` L60-90 |
| Grep | 调用面、开关、同名符号（T1） | `enable_endogeneity_check` / `enable_endogeneity_estimators` / `enable_ife_endogeneity_check` / `enable_lewbel_endogeneity_check` / `enable_regularized_dols`；`FinalValidator(` / `EffectEvaluator(` / `MissingImputationModule(` / `external_neutralizer` / `process_all_factors` / `industry_neutralization(` / `_andrews_quantile(` / `statsmodels` |
| Read | 既有测试与兼容约束（T1） | `tests/test_endogeneity_check/test_endogeneity.py` L248-345 / `tests/test_endogeneity_estimators/test_estimators.py` L256-322 / `tests/unit/test_td3_neutralizer_semantics.py` L193-210 |
| Read | 评审与流程文档（T2） | `REVIEW_ARCH_2026-12-04.md` §9.2.1 / §9.2.2 / §9.6 / §10.1 / §10.2 / §10.5；`docs/SPEC_COMPLIANCE.md` |
| 外部文献 | 统计口径（T2，转述） | Bai-Ng (2002) IC 惩罚项；MacKinnon (2010) DF 响应面；Stock-Watson (1993) DOLS；Lewbel (2012) 内部 IV；Andrews (1993) Table 1；AET (2005) |

### 2.2 调研范围

- **时间范围**：仓内以当前工作树（`pyproject.toml` `version = "3.13.2"`，HEAD 含 P-043 提交 `95f41db`）为准。
- **领域**：内生性检验（IFE / Lewbel / AET / ThreatAssessor）、E6 估计器（DOLS / 基类预处理）、缺失诊断（MAR / RANDOM）、自适应缩尾评估器（条件数）、中性化（bfill）、正交化（SVD 阈值）、health（Andrews 回退）、插补 docstring。
- **排除**：不改 Little 统计量/EM/α（P-043 已定）；不改 E5 τ 融合权重版本（P-027 冻结）；不处置 P-046（execution）与 P-047（运行时/真实数据）；不重跑全量回归（Step 9 执行）。

### 2.3 降级链（不可直读/未执行的处置）

| 目标通道 | 实际通道 | 读到的事实 / 未取证 |
|---|---|---|
| 动态 before/after 读数（E1） | **用户授权补跑**（2026-12-05）：`out/p045_probe.py` → `out/p045_readings.json`（Python 3.13.5 / numpy 2.1.3 / pandas 2.2.3 / scipy 1.15.3 / statsmodels 0.14.4，seed=2026） | before=当前树实测；after_expected=探针内按 §6.1 提案模拟（不改源码）。Step 9 实施后复跑冻结 |
| Bai-Ng (2002) 原文 | 仓内注释 + 标准式转述 | 惩罚项标准式 `(N+T)/(NT)·ln(NT/(N+T))` 为公开标准；**符号错误本身可由符号分析直接证明**，不依赖原文 |
| MacKinnon (2010) 临界值 | 仓内已有实现 `StatisticalClassifier._df_critical_value` L242-268 | 复用响应面系数（T=250 5% ≈ −2.873）；原文未直读 |
| statsmodels ADF | `pyproject.toml` L33 已声明必装；仓内 `toda_yamamoto.py` L17/L133 已用 `adfuller` | 可用性已由依赖声明与既有用法证实；本步未执行 |
| M-2/M-3 的 REVIEW 行号 | 当前树重定位 | REVIEW 引 L510-516/L568；P-043 改码后实际为 L544-567（`_missing_data_correlation`）/ L594-613（score + type）；本文件用当前行号，并记录漂移 |

## 3. 调研发现

### 3.1 缺陷逐项回读

#### F-1 M-1：IFE Bai-Ng 惩罚项符号错（P2，成立）

- **位置**：[ife_checker.py](../../modules/endogeneity_check/core/ife_checker.py#L56-L66)。
- **代码**：`g_nt = (N + T) / (N * T) * np.log(1.0 / min(N, T))`（L62）；`ic_r = np.log(v_r + 1e-10) + r * g_nt`（L63）；`_selected_r = argmin(ic_values) + 1`（L66）。
- **静态读数**：`ln(1/min(N,T)) < 0` ⇒ `g_nt < 0`。N=T=100 时 `g_nt = 0.02 × ln(0.01) = −0.09210`；标准 IC_p1 应为 `+0.02 × ln(50) = +0.07824`。由于 `v_r` 随 r 单调不增、`ln(v_r)` 单调不增，负惩罚使 `IC(r)` 单调递减 ⇒ **`argmin` 恒为 `max_r`（默认 5）**。
- **触发面**：`enable_ife_endogeneity_check=False`（[pipelines_v2.py](../../pipelines_v2.py#L552)）+ 总开关 `enable_endogeneity_check=False`（L550），双重 opt-in；`max_dim` 默认 5（L556）。
- **影响**：IFE 恒吸收最多维度 → `absorption_ratio` 最大 → `threat_tau` 偏小（威胁被低估）。
- **证据等级**：T1（代码）+ T1-静态（数值/单调性）。置信度 ★★★★★。

#### F-2 M-2：MAR 相关在观测行上恒为 0 → NaN → 落入 MNAR（P3，成立）

- **位置**：[missing_diagnoser.py](../../modules/factor_imputer/core/missing_diagnoser.py#L544-L567)（`_missing_data_correlation`）、L594-604（`_calculate_mechanism_score`）、L606-613（`_determine_missing_type`）。
- **代码**：`asset_data = data[asset].dropna()`（L553）；`asset_missing = missing_indicators[asset].loc[asset_data.index]`（L554）——在 `asset_data` 的索引上缺失指示恒为 0；`np.corrcoef(asset_data, asset_missing)`（L557）分母为 0 → NaN；`avg_abs_correlation = np.mean([...])`（L561）→ NaN；`mar_score = min(NaN*2, 1.0)`（L600）→ NaN。
- **静态读数**：`_determine_missing_type` 中 `NaN > mnar_score` 恒为 False（L610）⇒ 非 MCAR 数据**必然落 MNAR**（L613）。这是一个由 NaN 而非证据驱动的标签。
- **触发面**：`MissingImputationModule`（`imputers.py` L812）全仓**无实例化/无调用方**；S1 自算 `mechanism`/`pattern`，**只消费 Little p**（`missingness_checker.py` L50-90）→ 潜在缺陷。
- **证据等级**：T1。置信度 ★★★★★。

#### F-3 M-3：伪卡方使 RANDOM 永不 dominant（P3，成立）

- **位置**：[missing_diagnoser.py](../../modules/factor_imputer/core/missing_diagnoser.py#L304-L331)。
- **代码**：`expected_missing_per_cell = total_missing / (T*N)`（L313）为常数；`chi2_stat = Σ (obs − exp)² / (exp + 1e-10)`（L321）；`random_score = 1/(1+chi2)`（L324）；`is_random_missing = random_score > 0.7`（L330）。
- **静态读数**：令 `p = total_missing/(T*N)`，则 `E[χ²] = n_cells·(1−p)`；`p=0.05` 时 `χ² ≈ 0.95·n_cells`（60×80=4800 → ≈4560），`random_score ≈ 1/4561 ≈ 2.19e-4 << 0.7` ⇒ `is_random_missing` 恒 False，`MissingPattern.RANDOM` 永不 dominant。
- **触发面**：同 F-2；`dominant_pattern` 无生产消费方。
- **证据等级**：T1 + T1-静态。置信度 ★★★★★。

#### F-4 M-4：DOLS ADF 用正态近似而非 DF/MacKinnon（P2，成立）

- **位置**：[regularized_dols.py](../../modules/endogeneity_estimators/core/regularized_dols.py#L54-L88)。
- **代码**：`p_value = 2 * (1 - stats.norm.cdf(abs(adf_stat)))`（L81），注释自认「ADF 临界值偏移（MacKinnon），简化处理」（L82）。
- **静态读数**：ADF 统计量服从 Dickey-Fuller 分布，5% 双侧正态临界 ±1.96，而 MacKinnon (2010) `tau_c`（含常数）T=250 时 ≈ **−2.873**（响应面 `c0+c1/T+c2/T²+c3/T³`）。ADF 为单侧左尾拒绝域（t<−2.873），正态近似下 `|t|>1.96` 即判显著 → 左尾 (−2.873, −1.96) 区间被错误判为「平稳/协整」→ 过度拒绝单位根 → 协整与 DOLS 结论偏乐观。
- **触发面**：`enable_regularized_dols=False`（[pipelines_v2.py](../../pipelines_v2.py#L593)）+ `enable_endogeneity_estimators=False`（L587），双重 opt-in。
- **证据等级**：T1 + T1-静态；MacKinnon 值复用仓内实现（T2）。置信度 ★★★★★。

#### F-5 M-5：Lewbel 掩码未取子集 + `controls=None` 虚假通过（P2，成立）

- **位置**：[lewbel_iv.py](../../modules/endogeneity_check/core/lewbel_iv.py#L55-L117)。
- **① 掩码错位**：`z_valid = z_flat[:valid.sum()]`（L69）。`valid` 是逐元素掩码，正确写法是 `z_flat[valid]`；取前 `valid.sum()` 行在存在 NaN 时把非有效行也纳入、并丢掉尾部有效行 → 第一阶段回归错位。
- **② `controls=None`**：`z_valid = np.ones((valid.sum(), 1))`（L71）→ `z_internal = (z_valid − z_mean) * e_hat_sq = 0`（L85）→ `beta_iv_1=0`、`f_hat=0`、`beta_iv=0`（L90-94）→ `tau = min(1, |beta_ols−0|/|beta_ols|) = 1`（L100）。
- **③ Sargan 虚假通过**：`z_internal` 形状 `(n, 1)` ⇒ `L=1`、`n_endogenous=1` ⇒ `df=0` ⇒ 返回 `j_statistic=NaN / j_pvalue=NaN / iv_exogeneity_not_rejected=True`（L178-186）。即「没有工具变量」被报告为「外生性不拒绝」。
- **触发面**：`enable_lewbel_endogeneity_check=False`（L553）+ `enable_endogeneity_check=False`（L550），双重 opt-in。
- **证据等级**：T1 + T1-静态。置信度 ★★★★★。

#### F-6 M-6：条件数 `max/max` 恒 1（P3 死代码，成立）

- **位置**：[evaluators.py](../../modules/factor_adaptive_winsor/core/evaluators.py#L496-L523)。
- **代码**：`valid_eigenvalues = eigenvalues[eigenvalues > 1e-10]`（L507）；`condition_number = np.max(eigenvalues) / np.max(valid_eigenvalues)`（L513）。
- **静态读数**：只要存在任一特征值 >1e-10，`max(valid) == max(all)` ⇒ 比值恒 **1.0** ⇒ `stability_score = 1 − log10(1)/10 = 1.0`，条件数告警（L515-516）永不触发；全过小分支给 1e10。
- **触发面**：`FinalValidator` / `EffectEvaluator` 仅在 [core/__init__.py](../../modules/factor_adaptive_winsor/core/__init__.py#L19) 导出，**全仓无实例化** → 死代码。
- **证据等级**：T1 + T1-静态。置信度 ★★★★★。

#### F-7 M-7：FactorNeutralizer 四处 `ffill().bfill()`（P3，成立）

- **位置**：[FactorNeutralizer.py](../../modules/factor_neutralizer/core/FactorNeutralizer.py#L690) / L708 / L782 / L831。
- **代码**：`result_aligned.ffill().bfill()`（缓存路径 L690）、`return result_aligned.ffill().bfill()`（L708）、`neutralized_factor = neutralized_factor.ffill().bfill()`（L782/L831）。
- **含义**：`bfill` 用未来期值回填当前期 → 前视。四处均为中性化结果的后处理。
- **触发面**：`process_all_factors`（L896，L938 内部调用 `industry_neutralization`）仅被模块 `__main__` demo L1365 调用，**无生产调用方**；`external_neutralizer` 仅 tests mock（`tests/unit/test_td3_neutralizer_semantics.py` L199-210）。默认 adapter 路径（`adapters.py` L854 起的 `_neutralize_with_cache` 逐日 OLS）**不含 bfill**。
- **证据等级**：T1。置信度 ★★★★★。

#### F-8 M-8：E6 估计前全样本列均值填充（P2，成立）

- **位置**：[endogeneity_estimators/core/base.py](../../modules/endogeneity_estimators/core/base.py#L56-L76)。
- **代码**：`factor_data = factor_data.fillna(factor_data.mean())`（L63）；`returns = returns.fillna(returns.mean())`（L64）；`controls` 同（L66）；随后全 NaN 列填 0（L69-72）。
- **含义**：`mean()` 在整个样本（含未来期）上计算，t 期缺失被未来信息填充 → 估计器输入前视。E6 全部估计器共用该预处理。
- **触发面**：`enable_endogeneity_estimators=False`（[pipelines_v2.py](../../pipelines_v2.py#L587)），默认关；输出为诊断用 τ/beta，非生产因子值。
- **证据等级**：T1。置信度 ★★★★★。

#### F-9 M-9：SVD 路径把降序 `S²` 传给 `eigvals[-1]`（P3，成立）

- **位置**：[symmetric.py](../../modules/factor_orthogonalizer/core/symmetric.py#L75-L100)。
- **代码**：`S_threshold = self._compute_threshold(S**2, ...)`（L79）；`_compute_threshold` 中 `relative → eigvals[-1] * min_eigval`（L94）、`auto → max(eigvals[-1]*min_eigval, 1e-12)`（L98）。
- **含义**：`eigh` 返回**升序**特征值（`[-1]`=最大），SVD 的 `S**2` 为**降序**（`[-1]`=最小）→ relative/auto 阈值按最小方差计算，实际几乎不截断；`eigh` 与 `svd` 两条路径语义不一致。
- **触发面**：默认 `decomposition='eigh'`、`threshold_mode='auto'`（L33-38）→ 仅 SVD opt-in 暴露。
- **证据等级**：T1。置信度 ★★★★★。

#### F-10 M-10：Andrews 分位数对未列 alpha 静默回退 8.85（P3，成立）

- **位置**：[factor_health/__init__.py](../../modules/factor_health/__init__.py#L661-L695)。
- **代码**：`table[epsilon].get(alpha, 8.85)`（L679/L690/L691）；`return 8.85`（L695）。
- **含义**：表内 alpha 仅 0.05/0.10；传入其他 alpha（如 0.025/0.01）静默返回 8.85（恰为 ε=0.15、α=0.05 的值），不告警不报错。
- **触发面**：`_sup_f_critical_value` → `_andrews_quantile`（L655/L719/L733），alpha 由调用配置传入；默认 0.05 不受影响。
- **证据等级**：T1。置信度 ★★★★★。

#### F-11 M-11：全部方法不可估计 → `tau=0` → 推荐 `none`（P3，成立）

- **位置**：[threat_assessor.py](../../modules/endogeneity_check/core/threat_assessor.py#L101-L138)。
- **代码**：不可估计方法 `continue`（L108-112）；`base_tau = weighted_sum / max(weight_total, 1e-10)`（L125）⇒ `weight_total=0` 时 `base_tau=0`；`final_tau<0.3 → 'none'`（L133-134）。
- **含义**：把「无法估计」当作「无威胁」；且 `final_threat_tau=0.0` 会被 E5（`pipelines_v2.py` L2209 `float(assessment.get('final_threat_tau', 0.0))`）当作零惩罚消费。
- **触发面**：需 `enable_endogeneity_check=True` 且所有启用方法均 `estimable=False`（如 AET 缺 `nested_controls`、IFE/Lewbel 未启用）。
- **证据等级**：T1。置信度 ★★★★★。

#### F-12 M-12：插补 docstring 引用不存在的 `_transform_causal_cross_sectional`（P3，成立）

- **位置**：[imputers.py](../../modules/factor_imputer/core/imputers.py#L134-L142)。
- **代码**：docstring「真正的截面因果 (axis=1, 跨资产) 见 `_transform_causal_cross_sectional`。」（L141）。
- **静态读数**：全仓 grep `_transform_causal_cross_sectional` **仅此一处（docstring 自身）**，方法不存在；实际实现为 `_transform_causal`（axis=0，跨时间 per asset）。
- **证据等级**：T1。置信度 ★★★★★。

#### F-13 M-13：S1 的 Little 包装调用完整 `diagnose()`（P3，成立）

- **位置**：[missingness_checker.py](../../modules/endogeneity_check/core/missingness_checker.py#L92-L110)。
- **代码**：`diagnoser = MissingTypeDiagnoser(); diagnosis = diagnoser.diagnose(data)`（L101-102）→ 取 `mechanism_analysis['mcar_test']['p_value']`（L103-105）。
- **含义**：`diagnose()` 会跑基础缺失、模式（block/temporal/cross-sectional/random）、机制（Little + 相关 + 时序）、时序结构、截面结构、质量评估、建议生成；**S1 只消费 Little p**，其余全是浪费；且 `diagnose()` 内部调用 `_little_mcar_test`，与 P-043 的 N>80 护栏耦合（护栏生效但整条 diagnose 仍执行）。
- **证据等级**：T1。置信度 ★★★★★。

#### F-14 AET `abs(SR)` 语义项（P3，成立，已驳回「方向反转」）

- **位置**：[aet_checker.py](../../modules/endogeneity_check/core/aet_checker.py#L75-L84)。
- **代码**：`self._selection_ratio = (beta_star - beta1) / denom`（L80）；`abs_sr = abs(self._selection_ratio)`（L81）；`threat_tau = min(1.0, abs_sr)`（L84）。
- **含义**：AET (2005) 的威胁语义是「加入控制后系数**向 0 移动**」；`abs()` 把「远离 0 的移动」也计为高威胁 → 语义偏宽。REVIEW §9.2.2 已驳回「方向反转（P1）」，仅保留公式来源披露（P3）。
- **证据等级**：T1 + T2（§9.2.2）。置信度 ★★★★★。

### 3.2 触发面与开关汇总

#### F-15 双重 opt-in 与默认值（T1）

| 模块 | 总开关 | 子开关 | 默认 | 位置 |
|---|---|---|---|---|
| E3 四阶段检验 | `enable_endogeneity_check` | — | **False** | `pipelines_v2.py` L550 |
| IFE | 同上 | `enable_ife_endogeneity_check` | **False** | L552 |
| Lewbel | 同上 | `enable_lewbel_endogeneity_check` | **False** | L553 |
| S1 缺失诊断 | 同上 | `enable_missingness_diagnosis` | **False** | L554 |
| E6 估计层 | `enable_endogeneity_estimators` | — | **False** | L587 |
| DOLS | 同上 | `enable_regularized_dols` | **False** | L593 |

- 结论：M-1/M-4/M-5/M-8/M-11 的默认路径均不执行；M-2/M-3/M-6/M-7/M-9/M-10/M-12/M-13 中，仅 M-9/M-10/M-12 位于默认可用模块（正交化/health/插补），但分别受 SVD opt-in、非默认 alpha、纯文档限制。

#### F-16 既有测试与兼容约束（T1）

| 用例 | 位置 | 断言 | 对修复的约束 |
|---|---|---|---|
| E3-T12 IFE 维度 | `test_endogeneity.py` L259-266 | `0 <= selected_r <= 5` | M-1 修复改变具体值仍通过；**不锁定旧值** |
| E3-T29 Sargan | 同上 L322-344 | `sargan_j_df > 0`（给定 controls，L=3） | M-5 修复必须保留「有 controls 时 df>0」 |
| E3-T14/T16 | 同上 L287-320 | formula 字符串 + `bp_pvalue` 有限 | M-5 不得改公式记号与 BP 输出 |
| E6-T11 DOLS | `test_estimators.py` L263-278 | 无协整 → warning + `tau>0.5` | M-4 改为 MacKinnon 后随机 I(0) 仍应判无协整 |
| E6-T12/13/14 | 同上 L280-321 | lag/λ/R² 字段 | 不得改 DOLS 设计矩阵与字段 |
| E3-T24/T25、E6-T24 | 同上 L498-524 / L567-580 | 默认总开关 False | **默认值零变更** |
| TD-3 neutralizer | `test_td3_neutralizer_semantics.py` L199-210 | `external_neutralizer` mock 可用 | M-7 不得改 adapter 优先级 |

#### F-17 版本与工件（T1）

- 当前版本 **3.13.2**（`pyproject.toml` L7），本批为行为修正 → patch **3.13.3**，八锚点 + CHANGELOG（沿用 P-043 口径）。
- 动态 before/after 工件在 Step 9 生成：`out/p045_step9_red.log` / `out/p045_step9_green.log` / `out/p045_readings.json` / `out/p045_step9_full.log`。

## 4. 综合分析

### 4.1 关键发现总结

| 编号 | 严重度 | 触发面 | 静态读数 | 建议处置 | 证据 |
|---|---|---|---|---|---|
| M-1 | P2 | 双重 opt-in | `g_nt=−0.0921`（N=T=100）→ `selected_r=max_r` | **修**（IC_p1 正惩罚） | T1 |
| M-2 | P3 | 无调用方 | `mar_score=NaN` → 非 MCAR 必落 MNAR | **修**（NaN 防护 + 可判性披露） | T1 |
| M-3 | P3 | 无调用方 | `random_score≈2.19e-4`（60×80, p=5%） | **修**（列边际/独立性检验） | T1 |
| M-4 | P2 | 双重 opt-in | 5% 临界 1.96 vs −2.873（T=250） | **修**（MacKinnon p） | T1 |
| M-5 | P2 | 双重 opt-in | `tau=1`、Sargan `df=0`、虚假通过 | **修**（掩码 + `estimable=False`） | T1 |
| M-6 | P3 | 死代码 | `max/max ≡ 1.0` | **修**（分母改 `min`）+ 调用方标注 | T1 |
| M-7 | P3 | 无生产调用方 | 4 处 `bfill` 前视 | **修**（去 bfill）+ 调用方断言 | T1 |
| M-8 | P2 | opt-in | 全样本均值含未来期 | **修**（expanding 因果均值） | T1 |
| M-9 | P3 | SVD opt-in | 阈值按最小方差 → 近乎不截断 | **修**（`max` 而非 `[-1]`） | T1 |
| M-10 | P3 | 非默认 alpha | 未列 alpha → 8.85 | **修**（显式报错） | T1 |
| M-11 | P3 | 全不可估计 | `weight_total=0 → tau=0 → 'none'` | **修**（`all_methods_unestimable` 标记） | T1 |
| M-12 | P3 | 文档 | 悬空方法名（1 处） | **修**（docstring） | T1 |
| M-13 | P3 | S1 包装 | 走完整 `diagnose()`，只消费 p | **修**（直调 `_little_mcar_test`） | T1 |
| AET `abs(SR)` | P3 | opt-in | 远离 0 的移动亦计威胁 | **文档化**（公式来源/语义披露） | T1/T2 |

- 总判定：**13/13 项原样成立，AET 语义项成立**；P2 四项（M-1/M-4/M-5/M-8）均处双重 opt-in/默认关路径，修复不改变默认数值；P3 中 M-2/M-3/M-6/M-7 无生产调用方或死代码，修复风险低但须补「调用方断言/标注」。

### 4.2 方案对比

| 方案 | 内容 | 判定 | 理由 |
|---|---|---|---|
| **A（选中，分组）** | P2 四项修统计实现；P3 中 M-2/M-3/M-6/M-7/M-9/M-10/M-11/M-12/M-13 修实现（低风险 + 红→绿测试）；AET 仅文档化 | **采纳** | 每项都有可机械验证的红→绿；修复均在默认关/无调用方路径；AET 方向问题已驳回，只补披露 |
| B | 只修 P2（M-1/M-4/M-5/M-8），P3 全部文档化 | 否决 | 不满足验收「每项红→绿单测」；M-6/M-9/M-10 为一行修正，文档化反而留下错误实现 |
| C | 全部修（含 AET 改语义） | 否决 | AET 语义改动与 §9.2.2 驳回结论冲突，且会改变 opt-in 读数；`abs(SR)` 只应披露 |
| D | 仅文档 + 标注，不改代码 | 否决 | M-1/M-4/M-5 的错误结论仍会被 opt-in 用户看到 |

### 4.3 研究空白

- 无真实数据上的 before/after 读数（本步受 untrusted 限制未执行）——Step 9 补齐。
- M-2/M-3 的「正确统计口径」存在多种可行方案（见 U-2/U-3），本步只裁决「必须有限/可判」，具体检验形式留 DESIGN。
- M-11 的推荐词表（是否引入 `'unknown'`）需与 E5 consumers 对齐（U-8）。

## 5. 幻觉抑制审查（Step 2 待执行）

### 5.1 文献验证

| 引用 | 标识 | 验证方式 | 状态 |
|---|---|---|---|
| Bai & Ng (2002) IC_p1 | Econometrica 70(1):191-221 | 标准式转述 + 符号分析自证 | ✅（符号不依赖原文） |
| MacKinnon (2010) tau_c | Queen's QED WP 1227 | 仓内 `_df_critical_value` 实现对读（L242-268） | ✅（系数转述） |
| Stock & Watson (1993) DOLS | Econometrica 61(4):783-820 | 仓内 docstring 转述 | ✅（元数据） |
| Lewbel (2012) 内部 IV | JBES 30(1):67-80 | 仓内 docstring 转述 | ✅（元数据） |
| Andrews (1993) Table 1 | Econometrica 61(4):821-856 | 仓内表值对读（L669-675） | ✅（表值） |
| AET (2005) | JPE 113(1):151-184 | REVIEW §9.2.2 复核记录 | ✅（转述） |

### 5.2 技术声明验证

| 声明 | 来源 | 验证状态 |
|---|---|---|
| `g_nt<0` ⇒ `selected_r=max_r` | 单调性推导 | ✅ 静态证明（T1-静态） |
| `mar_score=NaN` ⇒ 非 MCAR 落 MNAR | 代码路径 L557/L561/L600/L610 | ✅ 读码 |
| `χ²≈0.95·n_cells`（p=5%） | 期望推导 | ✅ 静态证明 |
| `max/max ≡ 1` | 集合包含关系 | ✅ 静态证明 |
| `z_internal≡0`（controls=None） | 代数推导 | ✅ 静态证明 |
| Sargan `df=0 → True` | L178-186 | ✅ 读码 |
| `_transform_causal_cross_sectional` 不存在 | 全仓 Grep 唯一命中 docstring | ✅ 机械核验 |

### 5.3 待修正项（Step 2 处置）

- [x] 动态读数缺失：**已裁决（§8）**——M-1/M-3/M-5/M-6 核心读数为解析证明（符号/单调性/期望/集合包含），静态复算足够；动态 before/after 留 Step 9（CHECKLIST E 门禁）；**后经用户授权已补跑，见 §9**。
- [x] M-2/M-3 的修复方案是否越界：**已裁决（§8 R-2/R-6）**——M-2 仅 NaN 防护不改统计口径（tie 标签语义留 DESIGN/U-2）；M-3 检验形式在 DESIGN 冻结，返回键处置已明确。
- [x] M-11 引入 `'unknown'` 是否破坏既有 consumers：**已裁决（§8）**——`recommended_regularization` 无生产分支消费（仅 E3 内部产出 `threat_assessor.py` L170 + 文档 + 测试读值 `test_endogeneity.py` L384-385），新增值仅出现在「全不可估计」分支；既有测试走可估计路径不受影响。

## 6. 对设计的输入

### 6.1 候选技术方案（逐项落点）

1. **M-1**：`g_nt = (N+T)/(N*T) * np.log(N*T/(N+T))`；保持 `ic_r` 与 `argmin` 不变。可选：`ic_values` 进 diagnostics（现仅 `selected_r`）。
2. **M-2**：`_missing_data_correlation` 对非有限值做显式防护（`np.isfinite` → 0.0），并返回 `n_valid_pairs`；`_determine_missing_type` 对非有限 score 走显式分支（记录 `reason='mar_signal_undefined'`）。不改变 Little 判定优先链；docstring 标注「当前无生产调用方」（R-7）。注意 tie（mar=mnar=0）仍落 MNAR（`0 > 0` 为 False）——是否改 `>=` 留 DESIGN/U-2 裁决（R-2）。
3. **M-3**：以「列缺失计数 vs 二项期望」的卡方拟合优度（df=N−1）替换常数期望伪卡方；`score = chi2.sf(stat, df)`，`is_random_missing = score > 0.05`。保留 `chi2_statistic` 键名；`expected_missing_per_cell` 保留并重定义为期望列缺失计数（T·p̂），新增 `df` / `p_value` 键（R-6）；docstring 标注「当前无生产调用方」（R-7）。
4. **M-4**：`_adf_test` 改用 `statsmodels.tsa.stattools.adfuller(e, maxlag=0, regression='c', autolag=None)` 取 MacKinnon p；异常回退正态近似并置 `warning`（显式披露）。
5. **M-5**：`z_valid = z_flat[valid]`（两分支统一）；`controls is None` → `estimable=False`、`_sargan_j_df=0`、`iv_exogeneity_not_rejected=False`、`warning` 非空；`threat_tau` 维持 1.0 但不再参与融合（`estimable=False`）。
6. **M-6**：`condition_number = np.max(eigenvalues) / np.min(valid_eigenvalues)`；docstring 标注「死代码（全仓无实例化），仅测试直调」（R-7）。
7. **M-7**：四处 `ffill().bfill()` → `ffill()`（或按 DESIGN 裁决保留 NaN）；在 docstring 标注「无生产调用方」。
8. **M-8**：`fillna(factor_data.mean())` → `fillna(factor_data.expanding().mean())`（returns/controls 同）；剩余首行 NaN → 0.0。
9. **M-9**：`_compute_threshold` 用 `np.max(eigvals)` 替代 `eigvals[-1]`（同时修正 `auto` 下限）。
10. **M-10**：alpha ∉ `{0.05, 0.10}` → `raise ValueError`（与 ε 越界分支一致；不得写成开区间 `(0.05, 0.10)`——会把默认 alpha=0.05 一并拒掉，R-1）。
11. **M-11**：`weight_total == 0` → `all_methods_unestimable=True`，`recommended_regularization='unknown'`，`final_threat_tau` 维持 0.0 但披露（U-8 决定是否改 NaN）。
12. **M-12**：docstring 改为 `_transform_causal`，并注明「无截面因果变体」。
13. **M-13**：`_little_mcar_test_simplified` 改为 `diagnoser._little_mcar_test(np.asarray(data.values))`，只取 `p_value`；保留 P-043「N>80 且有缺失 → NaN → not_testable」。
14. **AET**：docstring 标注公式来源（AET 2005 口径差异）与 `abs(SR)` 语义边界；不改 `threat_tau`。

### 6.2 关键约束

- **默认不变**：所有总开关/子开关默认仍为 False；默认路径（E3/E6/S1 关闭）的读数逐位不变。
- **API 兼容**：不删键、不改函数签名；新增键为加法（`estimable` / `all_methods_unestimable` / `reason`）。
- **P-043 护栏**：M-13 修复不得绕过 `_LITTLE_MAX_N=80` 的 not_testable 语义；S1 仍只消费 Little p。
- **测试兼容**：E3-T12（范围）、E3-T29（有 controls 时 `df>0`）、E6-T11（无协整 warning）必须保持通过。
- **版本**：3.13.2 → 3.13.3 patch；八锚点 + CHANGELOG。
- **口径**：M-1 采用 Bai-Ng IC_p1；M-4 采用 MacKinnon (2010)；M-3 的检验形式在 DESIGN 冻结，不得在 Step 9 看数据调参。

### 6.3 风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| M-8 改 expanding 均值 → E6 全部估计器读数变化 | opt-in 用户读数漂移 | 默认关；CHANGELOG 明示；before/after 读数冻结 |
| M-5 `estimable=False` → Lewbel 退出融合 | 启用 Lewbel 但无 controls 时 τ 变化 | 该组合本就无有效 IV；披露 + 测试锁定 |
| M-11 新增 `'unknown'` | 下游按三值分支可能漏判 | 仅在全不可估计时出现；保留 `final_threat_tau` 数值兼容 |
| M-3 更换检验 | `dominant_pattern` 可能变化 | 无生产消费方；测试锁定随机/非随机两类 |
| M-10 改为报错 | 调用方传非表内 alpha 会中断 | 先 grep 调用面（仅默认 0.05）；报错信息给出支持列表 |

### 6.4 未决项登记（四元块）

- **U-1 M-1 惩罚项采用哪一式**
  - **判据**：Bai-Ng IC_p1 与 IC_p2 在仓内数据上的 `selected_r` 稳定性；是否需要在 diagnostics 暴露 IC 序列
  - **触发条件**：Step 3 设计时若 IC_p1 仍偏向大 r，则补 IC_p2 对比
  - **当前倾向**：IC_p1 `(N+T)/(NT)·ln(NT/(N+T))`（与现有式仅差 `ln` 参数）
  - **证据等级**：T1-静态
- **U-2 M-2 的「正确 MAR 信号」口径**
  - **判据**：是否需要真实的 MAR 相关（跨变量）还是仅需非 NaN 的可判分数
  - **触发条件**：若 `MissingImputationModule` 出现调用方，则须真实口径
  - **当前倾向**：本批仅做 NaN 防护 + 可判性披露（无调用方，不重定义统计量）；tie（mar=mnar=0）标签仍为 MNAR，是否改 `mar>=mnar→MAR` 由 DESIGN 裁决（R-2）
  - **证据等级**：T1
- **U-3 M-3 随机性检验形式**
  - **判据**：列边际二项卡方 vs 行×列独立性卡方 vs 置换检验
  - **触发条件**：若 `dominant_pattern` 被生产消费
  - **当前倾向**：列边际二项卡方（df=N−1，简单可解释）
  - **证据等级**：T1-静态
- **U-4 M-4 实现路径**
  - **判据**：statsmodels `adfuller` 与自算 t 统计量是否逐位一致；是否引入 `maxlag=0` 口径差异
  - **触发条件**：Step 9 若两者不一致，则优先 adfuller 的 p 并披露统计量差异
  - **当前倾向**：`adfuller(maxlag=0, regression='c', autolag=None)` **整体采纳**（stat+p 同源）；实测 stat 差 −2.0935 vs −2.0851（≈0.4%，`np.var` 总体方差 vs `n−k` 自由度修正），须在 diagnostics 披露
  - **证据等级**：E1（§9；`out/p045_readings.json` M-4）
- **U-5 M-5 `controls=None` 的 τ 语义**
  - **判据**：是否允许 `get_residual_threat()` 返回 NaN；下游是否要求 [0,1]
  - **触发条件**：若 E5/E6 直接消费该值且不容 NaN，则维持 1.0 + `estimable=False`
  - **当前倾向**：维持 1.0 + `estimable=False` + warning（不破坏 [0,1] 契约）
  - **证据等级**：T1
- **U-6 M-8 前视修复范围**
  - **判据**：expanding 均值 vs 仅披露；是否同时改 `controls`
  - **触发条件**：若 E6 读数对 expanding 极敏感且无 opt-in 用户
  - **当前倾向**：factor/returns/controls 三处统一 expanding
  - **证据等级**：T1
- **U-7 M-9/M-10 的修正边界**
  - **判据**：`_compute_threshold` 是否统一用 `np.max`（同时影响 `auto` 下限）；`_andrews_quantile` 是否允许新 alpha
  - **触发条件**：若出现 alpha∉{0.05,0.10} 的配置
  - **当前倾向**：`np.max` 统一；未列 alpha 报错
  - **证据等级**：T1
- **U-8 M-11 的推荐词表**
  - **判据**：是否引入 `'unknown'`；是否保持 `final_threat_tau=0.0`
  - **触发条件**：若 E5 `apply_*` 只接受 none/mild/strong
  - **当前倾向**：新增 `all_methods_unestimable=True` + `'unknown'`，数值保持 0.0
  - **证据等级**：T1
- **U-9 M-7 无生产调用方的处置**
  - **判据**：去 bfill 后首行 NaN 是否影响 mock/测试
  - **触发条件**：若测试 fixture 依赖 bfill 后的无 NaN
  - **当前倾向**：去 bfill；测试以「首行 NaN 不被未来值回填」锁定
  - **证据等级**：T1
- **U-10 AET `abs(SR)` 是否改语义**
  - **判据**：是否与 §9.2.2 驳回结论一致
  - **触发条件**：若下游需要「向 0 移动」严格语义
  - **当前倾向**：只文档化，不改 `threat_tau`
  - **证据等级**：T1/T2
- **U-11 M-13 与 P-043 的护栏交互**
  - **判据**：直调 `_little_mcar_test` 后 N>80 是否仍返回 NaN/None
  - **触发条件**：Step 9 用 N=81 有缺失用例验证
  - **当前倾向**：直调，保留 not_testable
  - **证据等级**：T1
- **U-12 本批是否需要 `out/p045_probe.py`**
  - **判据**：Step 2 是否接受静态复算；Step 9 是否获执行许可
  - **触发条件**：若要求 Step 1 动态证据，则补探针（只读）
  - **当前倾向**：**已补跑**（用户授权，§9）：`out/p045_probe.py → out/p045_readings.json`；Step 9 实施后复跑覆盖 after 实测
  - **证据等级**：E1（§9）

### 6.5 测试矩阵（Step 9 红→绿计划）

| 测试 | 覆盖 | 红（修复前） | 绿（修复后） |
|---|---|---|---|
| T045-1 | M-1 IFE sign | 秩 1 面板 `selected_r=5` | `selected_r=1` |
| T045-2 | M-2 MAR NaN | `mar_score=NaN` | `np.isfinite(mar_score)` |
| T045-3 | M-3 pseudo chi2 | 随机 mask `is_random_missing=False` | `True`（`score>0.05`） |
| T045-4 | M-5 掩码 | 含 NaN + controls 时 IV 错位 | 与手工掩码回归一致 |
| T045-5 | M-5 controls=None | `iv_exogeneity_not_rejected=True` | `estimable=False` / `False` |
| T045-6 | M-6 condition number | `stability_score=1.0` 无告警 | 条件数 >1、告警触发 |
| T045-7 | M-7 bfill | 首行 NaN 被未来值回填 | 首行保持 NaN（或源码无 `.bfill()`） |
| T045-8 | M-8 前视 | 未来段改动影响 t 期填充 | 不影响 |
| T045-9 | M-9 SVD 阈值 | `eigh`/`svd` 的 `n_clipped_` 不一致 | 一致 |
| T045-10 | M-10 alpha 回退 | `alpha=0.025 → 8.85` | `ValueError` |
| T045-11 | M-11 全不可估计 | `recommendation='none'` | `all_methods_unestimable=True` / `'unknown'` |
| T045-12 | M-12 docstring | 含 `_transform_causal_cross_sectional` | 不含/改为 `_transform_causal` |
| T045-13 | M-13 S1 包装 | `diagnose` 被调用（可 spy） | 只调 `_little_mcar_test`；N>80 → None |
| T045-14 | AET 语义 | docstring 无公式/`abs` 说明 | 含说明 |
| T045-15 | 默认不变 | — | `PipelineV2Config` 全部相关开关仍 False |
| T045-16 | 全量回归 | — | 0 新增失败 |

- **必红/守护划分**（Step 3 冻结）：T045-1/2/3/4/5/6/7/8/9/10/11/12/13/14 为必红；T045-15/16 为守护。

### 6.6 before/after 读数（E1 实测 + Step 9 计划）

| 读数 | 口径 | 预期 before → after | **实测（`out/p045_readings.json`）** |
|---|---|---|---|
| `selected_r` | 秩 1 面板（T=40,N=60,max_dim=5） | 5 → 1 | **5 → 1**（`g_nt` −0.153703 → +0.132419） |
| `mar_score` | 10% 随机缺失面板 / 块状 25% | NaN → 0.0（有限） | **NaN → 0.0**；机制直调标签 NaN→MNAR（tie 仍 MNAR，R-2） |
| `random_score` | 60×80 随机 mask（p=5.4%） | ≈2.19e-4 → p 值 >0.05 | **2.202e-4 → χ²=81.131 / df=79 / p=0.4126**（`is_random` False→True） |
| `threat_tau` / `sargan_j_df` / `iv_exogeneity_not_rejected` | Lewbel + controls=None | 1.0 / 0 / True → 1.0 / 0 / False（`estimable=False`） | **1.0 / 0 / True，`estimable` 键缺失**（before 确认）；after 见提案 |
| Lewbel 掩码 | 含 5.25% NaN + controls | 第一阶段错位 | **max\|Δe\|=0.1169；β_iv 0.9255 vs 0.3090；τ 0.8308 vs 0.3888** |
| condition number | 高相关列（eig 0.001665 / 9.978） | 1.0 → >1 | **1.0（stability=1.0、无告警）→ 5993.0（score 0.6222）** |
| `n_clipped_` | SVD vs eigh（近共线 200×6） | 不一致 → 一致 | **0 vs 1；阈值 9.271e-19 → 3.111e-4；校正后 1** |
| ADF `is_cointegrated` / p | 近单位根 AR(1)=0.98，T=250 | 过度拒绝 → MacKinnon | **normal p=0.0363（拒绝）vs MacKinnon p=0.2505（不拒绝）；crit 5% −2.8732**；ADF stat −2.0935 vs statsmodels −2.0851 |
| E6 填充前视 | t=0 缺失，改动未来值 | 19.0 → 未来敏感 | **19.0 → 109.909091（敏感）；expanding 0.0 → 0.0（不敏感）** |
| S1 包装开销 | N=80 / N=81 | 走完整 diagnose | **N80 1161 ms（diagnose 1 次）vs 直调 979 ms；N81 71.5 ms vs 直调 0.2 ms（p=None/df=0）** |
| 默认读数 | E3/E6/S1 关闭 | 逐位不变（守护） | Step 9 复跑守护 |

## 7. 参考文献

1. Bai, J., & Ng, S. (2002). Determining the Number of Factors in Approximate Factor Models. *Econometrica*, 70(1), 191-221.
2. MacKinnon, J. G. (2010). Critical Values for Cointegration Tests. *Queen's Economics Department Working Paper* 1227.
3. Stock, J. H., & Watson, M. W. (1993). A Simple Estimator of Cointegrating Vectors in Higher Order Integrated Systems. *Econometrica*, 61(4), 783-820.
4. Lewbel, A. (2012). Using Heteroscedasticity to Identify and Estimate Mismeasured and Endogenous Regressor Models. *Journal of Business & Economic Statistics*, 30(1), 67-80.
5. Andrews, D. W. K. (1993). Tests for Parameter Instability and Structural Change with Unknown Change Point. *Econometrica*, 61(4), 821-856.
6. Little, R. J. A. (1988). A Test of Missing Completely at Random for Multivariate Data with Missing Values. *JASA*, 83(404), 1198-1202.
7. Altonji, J. G., Elder, T. E., & Taber, C. R. (2005). Selection on Observed and Unobserved Variables. *Journal of Political Economy*, 113(1), 151-184.
8. 仓内：`REVIEW_ARCH_2026-12-04.md` §9.2 / §10｜`spec/p043-little-input-contract/RESEARCH.md`｜`modules/statistical_classifier/__init__.py` L242-268（MacKinnon 响应面）。

---

## 8. Step 2 异构复核记录（2026-12-05，RULE-5）

> **异构声明**：本文件 v1.0 由 DeepSeek-V4.1-Flash 会话撰写；本复核由 GLM-5.3-Flash 会话执行 → 异构成立。

**复核方式**：① 14 个缺陷锚点逐个回查（`ife_checker.py` L62-66｜`lewbel_iv.py` L69/L71/L85/L100/L111-117/L178-186｜`regularized_dols.py` L79-83｜`missing_diagnoser.py` L304-331 / L386-402 / L544-567 / L594-613｜`missingness_checker.py` L92-110｜`evaluators.py` L496-523｜`FactorNeutralizer.py` L690/L708/L782/L831 + 调用面 L896/L938/L1365｜`base.py` L56-76｜`symmetric.py` L75-100｜`factor_health/__init__.py` L661-695｜`threat_assessor.py` L101-138/L170｜`imputers.py` L134-142｜`aet_checker.py` L75-84）；② 开关与版本回查（`pipelines_v2.py` L550/L552/L553/L554/L587/L593 全部默认 False；`pyproject.toml` L7 = 3.13.2）；③ 调用面复核（`industry_neutralization(` 全仓仅 2 处——L938 内部 + `adapters.py` L1011 external kwarg（仅 tests mock）；生产 `NeutralizerAdapter` 走 TD-3 dummies+OLS（`adapters.py` L852-885，L854 仅类解析不调用该 API）→ M-7 触发面成立；`FinalValidator`/`EffectEvaluator` 零实例化；`recommended_regularization` 无生产分支消费）；④ 静态读数独立复算（M-1：N=T=100 时 `g_nt=−0.0921`、IC_p1 `+0.0782`，`v_r` 非增 + 负惩罚 ⇒ IC 严格递减 ⇒ argmin=max_r｜M-3：E[χ²]=n_cells(1−p)=4560（4800×0.95）｜M-4：MacKinnon T=250 响应面复算 −2.8732｜M-6：max(valid)⊆max(all) ⇒ 比值恒 1｜M-5：z≡1 ⇒ z_internal≡0 的代数链）；⑤ 逻辑审计（方案判定链 A-D / U-1~U-12 四元块 / T045-1~16 必红 14 + 守护 2 划分 / §6.6 读数表 / §6.2 约束与验收①~⑥ 对齐）。

**结论：PASS_WITH_FIXES**——0×P1 / **1×P2** / 6×P3，全部就地修复。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | **P2** | §6.1 #10 M-10 提案原文「alpha 不在 `(0.05, 0.10)` → raise」——开区间不含端点，字面实现会在**默认 alpha=0.05（唯一现用值，§6.3 风险表）**上抛错，破坏默认路径 | 改为「alpha ∉ `{0.05, 0.10}` → raise ValueError」并加反例注记（已修复） |
| R-2 | P3 | §6.1 #2 M-2 提案「NaN→0.0」不改变标签结果：无时序依赖时 mnar_score=0，`0 > 0` 为 False → 仍落 MNAR；修复只消除「NaN 驱动」，若不明示，Step 9 读数会误判「标签已修」 | §6.1 #2 补 tie 语义明示 + U-2 同步（是否改 `>=` 留 DESIGN） |
| R-3 | P3 | F-13 出现 `$Little$` 排版伪影且「再次调用」表述含混（`diagnose()` 恰好调用一次 `_little_mcar_test`） | 改为「`diagnose()` 内部调用 `_little_mcar_test`」 |
| R-4 | P3 | §6.6 Lewbel 行表头「threat_tau / sargan_j_df」与行内三值（tau / df / iv_exogeneity）不符 | 表头补 `iv_exogeneity_not_rejected` |
| R-5 | P3 | F-4「`1.96<\|t\|<2.873` 区间被误判」对正 t 不精确：ADF 为单侧左尾拒绝域，正 t 在正态近似下同样显著、在 MacKinnon 下根本不拒绝 | 措辞收紧为左尾区间 (−2.873, −1.96) |
| R-6 | P3 | §6.1 #3 M-3 提案未处置既有返回键 `expected_missing_per_cell`（新检验下语义改变，与 §6.2「不删键」口径冲突） | 补「键保留并重定义为期望列缺失计数（T·p̂），新增 `df`/`p_value`」 |
| R-7 | P3 | 验收④「无调用方/死代码项补标注」仅 M-7 落到 §6.1 动作；M-2/M-3/M-6 无对应动作 | §6.1 #2/#3/#6 补 docstring 标注动作 |

**机械读数**：缺陷锚点 14/14 命中；开关 6/6 默认 False（L550/L552/L553/L554/L587/L593）；版本 3.13.2（`pyproject.toml` L7）；`industry_neutralization(` 调用面 2 处（L938 内部 / L1011 仅 mock）；`_transform_causal_cross_sectional` 全仓唯一命中为 docstring 自身；`FinalValidator`/`EffectEvaluator` 零实例化；`recommended_regularization` 产出 1 处（threat_assessor L170）+ 测试读值 2 处（`test_endogeneity.py` L384-385，走可估计路径）；MacKinnon T=250 复算 −2.8732 与 F-4 一致；E[χ²] 复算 4560 与 F-3 一致；P-043 护栏在位（`missing_diagnoser.py` L391-402，`_LITTLE_MAX_N=80`）。

**静态证据裁决（§5.3 #1）**：M-1/M-3/M-5/M-6 的核心读数为解析证明（符号/单调性/期望/集合包含/代数恒等），不依赖执行；动态 before/after 读数留 Step 9（CHECKLIST E 门禁）——静态复算作为 Step 1 证据足够；**后续用户授权补跑探针，实测读数见 §9**（原「untrusted 约束维持」已被用户指令解除）。

**复核后一致性**：RESEARCH v1.1 ↔ PROGRESS P-045 行同步；§5.3 三项全部处置；U-1~U-12 维持（R-1/R-2 分别触及 M-10 提案与 U-2 判据，已同步改写）；方案 A 分组判定与验收①~⑥ 映射无缺口。

---

**Review 签字**: AI 复核（GLM-5.3-Flash，异构 pass） 日期: 2026-12-05

---

## 9. E1 补跑探针记录（2026-12-05，用户授权）

> 触发：用户明确要求「补跑探针」，解除 Step 1「untrusted 不执行」的临时约束。
> 工件：`out/p045_probe.py`（只读，不改源码）→ `out/p045_readings.json`（本记录真值源）。
> 环境：Python 3.13.5 / numpy 2.1.3 / pandas 2.2.3 / scipy 1.15.3 / statsmodels 0.14.4；seed=2026；cwd `F:\Coding\factor_pipeline`。
> 口径：`before` = 当前工作树（v3.13.2）实测；`after_expected` = 探针内存中按 §6.1 提案模拟，**未落源码**。

### 9.1 逐项读数

| 项 | before（实测） | after_expected（模拟） | 判定 |
|---|---|---|---|
| M-1 | `selected_r=5`；`g_nt=−0.153703`；IC `[−23.1796, −23.3333, −23.4870, −23.6407, −23.7944]` 严格递减 | `selected_r=1`；`g_nt=+0.132419`；IC `[−22.8934, −22.7610, −22.6286, −22.4962, −22.3638]` 严格递增 | ✅ 符号错误确认；秩 1 面板下 `v_r` 相同，选维完全由惩罚符号决定 |
| M-2 | `avg_abs_correlation=NaN`、`mar_score=NaN`；机制直调（`mcar_score=0`）→ `MNAR`；随机 9.83% / 块状 25% 两数据上 `mar_score` 均为 NaN | NaN→0.0；tie（0 vs 0）→ 仍 `MNAR` | ✅ 缺陷确认；**R-2 成立**（仅 NaN 防护不改标签，`>=` 裁决留 DESIGN） |
| M-3 | `χ²=4541.0`、`score=2.202e-4`、`is_random=False` | 列边际二项 χ²=81.131 / df=79 / p=0.4126 / `is_random=True` | ✅ 伪卡方确认；期望量级 0.95·n_cells 吻合 |
| M-4 | AR(1)=0.98：`adf=−2.0935`、normal `p=0.0363`（拒绝单位根） | MacKinnon `p=0.2505`、5% crit −2.8732（不拒绝） | ✅ **过度拒绝单位根实证**；stat 差 ≈0.4%（自由度修正），U-4 采纳 adfuller 整体 |
| M-5 | `controls=None`：`tau=1.0`、`beta_iv=0.0`、`df=0`、`iv_not_rejected=True`、`estimable` 键缺失 | `estimable=False` / `iv_not_rejected=False` / warning | ✅ 虚假通过确认；掩码错位 `max|Δe|=0.1169`、`β_iv 0.9255 vs 0.3090`、`τ 0.8308 vs 0.3888` |
| M-6 | `stability_score=1.0`、无告警；eig `0.001665 / 9.978` | 条件数 **5993.0**、score 0.6222 | ✅ `max/max≡1` 确认 |
| M-7 | 源码 `.bfill()` **4 处**（L690/L708/L782/L831）；`[NaN,1,2]` → `[1,1,2]` | `ffill` only → `[NaN,1,2]` | ✅ 前视确认（首行被未来值回填） |
| M-8 | t=0 缺失填充 **19.0**；改动未来值后变 **109.909091**（未来敏感） | expanding → 0.0 / 0.0（不敏感） | ✅ 全样本均值前视确认 |
| M-9 | `n_clipped` SVD **0** vs eigh **1**；SVD 阈值 9.271e-19（S_min=9.628e-7） | 校正阈值 3.111e-4 → clipped **1**（与 eigh 一致） | ✅ 降序 `S²` 误用确认 |
| M-10 | `alpha=0.05→8.85`、`0.10→7.17`、`0.025→8.85`、`0.01→8.85` | 非表内 alpha → `ValueError` | ✅ 静默回退 8.85 确认（默认 0.05 未受影响） |
| M-11 | `final_threat_tau=0.0`、`recommended_regularization='none'`、`effective_weights={}`、`excluded=['oster_delta','aet']` | `all_methods_unestimable=True` / `'unknown'` / tau 0.0 | ✅ 「不可估计当无威胁」确认 |
| M-12 | 源码命中 **1 处**（L141 悬空方法名）；类级 docstring 扫描 0 处（该串在方法 docstring） | 改为 `_transform_causal` | ✅ 文档缺陷确认 |
| M-13 | N=80：`diagnose` 调用 **1 次**、1161 ms（直调 979 ms）；N=81：71.5 ms（直调 **0.2 ms**，p=None/df=0） | `diagnose` 调用 0 次，只调 `_little_mcar_test` | ✅ 包装开销确认；N>80 收益最大（≈71 ms → 0.2 ms），N≤80 约 16% |
| AET | `SR=-0.5→τ=0.5`、`SR=+0.8→τ=0.8`（同向计威胁） | 仅文档化 | ✅ 语义偏宽确认，维持 §9.2.2 驳回结论 |

### 9.2 结论与 Step 9 待办

1. **全部 14 项 before 读数与 §3 静态判断一致**，无一项被推翻；M-1/M-3/M-4/M-5/M-6/M-8 得到可直接引用的动态证据。
2. **R-2 被实测强化**：M-2 的 NaN→0 修复后标签仍 MNAR，DESIGN 必须显式裁决 tie 语义（U-2），否则 Step 9 会误报「标签已修」。
3. **M-4 的 stat 差**（−2.0935 vs −2.0851）须在 DESIGN/IMPLEMENTATION 披露，并选择「整体采纳 adfuller」以免 stat 与 p 不同源。
4. **Step 9 待办**：实施后复跑本探针（`after_expected` → 实测 after），以 `out/p045_readings.json` 新时间戳覆盖；同时跑 T045-1~16 红→绿、默认读数逐位不变守护、全量回归。
5. 探针仅写 `out/` 两文件，未改任何源码；`M-12` 类级扫描为空属预期（悬空串位于方法 docstring），Step 9 测试应改用方法级 `inspect.getdoc`。
