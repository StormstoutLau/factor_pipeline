# 设计文档：P-045 modules 统计实现缺陷批次

---
id: p045-modules-statistical-defects-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-05
depends: [p045-modules-statistical-defects-RESEARCH]
upstream: null
---

> **Feature**: 按 RESEARCH v1.2 的 14 项裁决（M-1~M-13 + AET）落地代码修正与文档披露；每项配红→绿单测，默认路径（E3/E6/S1 关闭）读数逐位不变。
> **创建日期**: 2026-12-05
> **状态**: **verified**（Step 3 自查 PASS_WITH_NOTES 7×P3；Step 4 异构复核 **PASS_WITH_FIXES**：0×P1/**2×P2**/7×P3 就地修复，记录 §10）
> **Spec 步骤**: Step 3
> **来源**: [RESEARCH.md](RESEARCH.md) v1.2 verified（§6.1 提案 / §6.5 测试矩阵 / §6.6 E1 读数 / §9 探针）｜[REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) §9.2 / §10

---

## 1. 设计目标与范围

### 1.1 职责内

- 修正 M-1~M-13 的代码/文档缺陷，AET `abs(SR)` 仅补语义披露。
- 每项新增可机械验证的红→绿单测（`tests/test_p045_statistical_defects.py`）。
- 新增诊断键只做加法；不删既有键、不改函数签名。
- 版本 patch 3.13.2 → **3.13.3**，八锚点 + CHANGELOG。

### 1.2 职责外（不做）

- 不重定义 M-2 的 MAR 统计量（跨变量相关）——无调用方，仅 NaN 防护（U-2）。
- 不优化 Little EM / 不改 `_LITTLE_MAX_N=80`（P-043 冻结）。
- 不改 E5 τ 融合权重版本（`TAU_WEIGHTS_VERSION='v1'`，P-027 冻结）。
- 不改任何默认开关（`enable_endogeneity_check` / `enable_endogeneity_estimators` / 子开关全为 False）。
- 不新增依赖（`statsmodels` 已在 `pyproject.toml` L33 必装）。
- 不修复 `MissingImputationModule` 的调用链（无调用方）、不改 `external_neutralizer` 兼容优先级。

---

## 2. 设计决策（D1-D15）

### D1 M-1：IFE 惩罚项改为 Bai-Ng IC_p1

- **文件**：[ife_checker.py](../../modules/endogeneity_check/core/ife_checker.py#L62)。
- **改动**：
  ```python
  g_nt = (N + T) / (N * T) * np.log(N * T / (N + T))
  ```
- **不变**：`ic_r` 公式、`argmin`、`max_dim`、`selected_r` 键。
- **语义**：IC_p1 惩罚严格为正；秩 1 面板下 `selected_r` 由 5 → 1（RESEARCH §9）。
- **回滚**：单行还原。

### D2 M-2：MAR 信号非有限值防护 + 可判性披露

- **文件**：[missing_diagnoser.py](../../modules/factor_imputer/core/missing_diagnoser.py#L544-L567)。
- **改动**：
  1. `_missing_data_correlation`：`np.corrcoef` 包 `warnings.catch_warnings` 忽略 RuntimeWarning；仅把 `np.isfinite(corr)` 的列写入 `correlations`；返回新增 `n_valid_pairs`；`avg_abs_correlation` / `max_correlation` 为空时返回 `0.0`（不再 NaN）。
  2. `_detect_missing_mechanism`（L175-182）新增 `"mar_signal_undefined": len(correlation_analysis["correlations"]) == 0`。
- **文档**：两方法 docstring 标注「当前无生产调用方」（RESEARCH §6.1 #2，Step 8 R-2 承接）。
- **不改**：`_calculate_mechanism_score` 与 `_determine_missing_type`；**tie（`mar_score==mnar_score`）仍落 MNAR**（`0 > 0` 为 False）。理由：MAR 信号缺失时应保守判 MNAR，不应把「无证据」当作「MAR 证据」；标签语义由 `mar_signal_undefined` 披露。
- **回滚**：还原三处。

### D3 M-3：随机缺失检验改为列边际二项卡方

- **文件**：[missing_diagnoser.py](../../modules/factor_imputer/core/missing_diagnoser.py#L304-L331)。
- **改动**（`_detect_random_missing_pattern`）：
  ```python
  total_missing = missing_mask.sum().sum()
  if total_missing == 0:
      return {"score": 0, "is_random_missing": False}   # 保持既有早退
  T, N = missing_mask.shape
  counts = missing_mask.sum(axis=0).values.astype(float)
  p_hat = float(total_missing) / (T * N)
  expected = T * p_hat
  var = expected * (1.0 - p_hat)
  if var <= 1e-12:
      chi2_stat, df, p_value = 0.0, max(N - 1, 1), 0.0
  else:
      chi2_stat = float(np.sum((counts - expected) ** 2 / var))
      df = max(N - 1, 1)
      p_value = float(stats.chi2.sf(chi2_stat, df))
  return {
      "chi2_statistic": chi2_stat,
      "expected_missing_per_cell": float(expected),  # 重定义：期望列缺失计数 T·p̂
      "df": df,
      "p_value": p_value,
      "score": p_value,
      "is_random_missing": bool(p_value > 0.05),
  }
  ```
- **口径**：H0 = 各列缺失计数服从同参数二项分布；`score` 由「越大越随机」的启发式改为 p 值（同为越大越随机）。
- **文档**：方法 docstring 标注「当前无生产调用方」（RESEARCH §6.1 #3，Step 8 R-2 承接）。
- **兼容**：`chi2_statistic` / `expected_missing_per_cell` / `score` / `is_random_missing` 四键保留；`expected_missing_per_cell` 语义变化与新增 `df` / `p_value` 在 docstring 披露。
- **回滚**：方法体还原。

### D4 M-4：ADF p 值改用 statsmodels（MacKinnon 2010）

- **文件**：[regularized_dols.py](../../modules/endogeneity_estimators/core/regularized_dols.py#L54-L88)。
- **改动**：
  1. 顶部 `from statsmodels.tsa.stattools import adfuller`。
  2. `__init__` 增 `self._adf_pvalue_method = 'not_run'`。
  3. `_adf_test` 主路径：
     ```python
     res = adfuller(e, maxlag=0, regression='c', autolag=None)
     self._adf_pvalue_method = 'mackinnon'
     return float(res[0]), float(res[1])
     ```
     异常回退原 OLS + 正态近似，`self._adf_pvalue_method = 'normal_fallback'`；`n<5` 置 `'insufficient_sample'`。注：`_adf_test` 在 Step 1 循环中逐列调用，`_adf_pvalue_method` 反映**最后一次**调用的口径（诊断披露用，非逐列）。
  4. `_diagnostics` 增 `'adf_pvalue_method': self._adf_pvalue_method`。
- **口径**：stat 与 p 同源（adfuller）；实测 stat 较原实现差 ≈0.4%（−2.0851 vs −2.0935，`n−k` 自由度修正），在诊断键中披露。
- **回滚**：还原方法体 + 删 import/键。

### D5 M-5：Lewbel 掩码 + `controls=None` 不可估计 + Sargan 不虚假通过

- **文件**：[lewbel_iv.py](../../modules/endogeneity_check/core/lewbel_iv.py#L55-L117)。
- **改动**：
  0. `__init__` 增 `self._estimable = False`（诊断默认不可估计）。
  1. 掩码：构造 `z_flat` 后按长度分支——`z_flat.shape[0] == f_flat.shape[0]` → `z_valid = z_flat[valid]`；`== valid.sum()` → `z_valid = z_flat`（调用方已按 valid 预过滤的防御性契约，仓内无此调用方）；其它 → `raise ValueError('controls 形状无法对齐 (T,N) 展平样本')`。
  2. `controls is None` → 早退不可估计：
     ```python
     self._estimable = False
     self._threat_tau = 1.0
     self._warning = 'Lewbel 需要 controls 构造内部 IV; controls=None 时不可估计, 退出融合'
     self._bp_pvalue = nan; self._has_heteroscedasticity = False
     self._beta_ols = nan; self._beta_iv = nan
     self._sargan_j_stat = nan; self._sargan_j_pvalue = nan
     self._sargan_j_df = 0; self._iv_exogeneity_passed = False
     return self
     ```
  3. 样本不足 / 2SLS 异常分支均置 `self._estimable = False`；成功路径置 `True`。
  4. `_sargan_hansen_j_test` 的 `df <= 0` 分支：`iv_exogeneity_not_rejected` 由 `True` 改 **`False`**（J 检验不可用 ≠ 不拒绝）。
  5. `get_diagnostics` 增 `'estimable': bool(getattr(self, '_estimable', False))`。
- **不变**：`threat_tau` 仍 ∈ [0,1]；有 controls 且 L>K 时 `df>0`、有限 p（E3-T29 守护）。
- **回滚**：还原分支与键。

### D6 M-6：条件数分母改为最小有效特征值 + 暴露读数

- **文件**：[evaluators.py](../../modules/factor_adaptive_winsor/core/evaluators.py#L513)。
- **改动**：
  ```python
  result = {..., 'condition_number': float('nan')}   # 所有分支同形
  ...
  condition_number = np.max(eigenvalues) / np.min(valid_eigenvalues)
  result['condition_number'] = float(condition_number)
  ```
- **新增键**：`condition_number`（加法，所有分支同形；便于 Step 9 读数与测试）。
- **文档**：类/方法 docstring 标注「FinalValidator/EffectEvaluator 当前无实例化（死代码），本修正仅由测试直调验证」。
- **回滚**：两行还原。

### D7 M-7：移除四处 `bfill()`（避免未来值回填）

- **文件**：[FactorNeutralizer.py](../../modules/factor_neutralizer/core/FactorNeutralizer.py#L690) / L708 / L782 / L831。
- **改动**：`result_aligned.ffill().bfill()` → `result_aligned.ffill()`；`neutralized_factor.ffill().bfill()` → `neutralized_factor.ffill()`；每处加注释 `# P-045 M-7: 不 bfill, 避免用未来值回填`.
- **语义**：首行/前置 NaN 保留；`process_all_factors` 仅 `__main__` demo 调用，无生产调用方（RESEARCH F-7）。
- **文档**：`industry_neutralization` docstring 增「结果仅 ffill；不保证无 NaN」与「当前无生产调用方（仅 `process_all_factors` demo / tests mock）」（RESEARCH §6.1 #7，Step 8 R-2 承接）。
- **回滚**：四处各加回 `.bfill()`。

### D8 M-8：E6 预处理改为因果 expanding 均值

- **文件**：[base.py](../../modules/endogeneity_estimators/core/base.py#L56-L74)。
- **改动**：模块级私有函数：
  ```python
  def _causal_fill(df: pd.DataFrame) -> pd.DataFrame:
      """P-045 M-8: 用 [0,t] expanding 列均值填充, 不使用未来期。"""
      return df.fillna(df.expanding(min_periods=1).mean()).fillna(0.0)
  ```
  `fit` 内 factor/returns/controls 三处统一调用。
- **语义**：t 期填充只依赖 ≤t 的观测；t=0 无历史 → 0.0。实测未来改动不再影响 t=0（RESEARCH §9）。
- **影响面**：E6 全部估计器（默认关）；CHANGELOG 明示读数可能漂移。
- **回滚**：还原六行 + 删函数。

### D9 M-9：SVD 阈值改用最大特征值

- **文件**：[symmetric.py](../../modules/factor_orthogonalizer/core/symmetric.py#L89-L100)。
- **改动**：`eigvals[-1]` → `np.max(eigvals)`（relative 与 auto 两分支）。`eigh`（升序）与 SVD（降序 `S²`）语义统一。
- **回滚**：两行还原。

### D10 M-10：Andrews 分位数对未列 alpha 显式报错

- **文件**：[factor_health/__init__.py](../../modules/factor_health/__init__.py#L661-L695)。
- **改动**：函数首部：
  ```python
  if alpha not in (0.05, 0.10):
      raise ValueError(f"alpha={alpha} 不在 Andrews (1993) Table 1 支持列表 (0.05, 0.10)")
  ```
  三处 `table[epsilon].get(alpha, 8.85)` → `table[epsilon][alpha]`；末尾 `return 8.85` 保留为防御（不可达）。
- **守护**：默认 alpha=0.05 与 0.10 读数不变。
- **回滚**：删 guard + `.get` 还原。

### D11 M-11：全不可估计显式标记，不再推荐 `none`

- **文件**：[threat_assessor.py](../../modules/endogeneity_check/core/threat_assessor.py#L119-L138)。
- **改动**：
  ```python
  all_methods_unestimable = weight_total <= 0
  if all_methods_unestimable:
      recommendation = 'unknown'
  elif final_tau < 0.3:
      recommendation = 'none'
  elif final_tau < 0.7:
      recommendation = 'mild'
  else:
      recommendation = 'strong'
  ```
  返回 dict 增 `'all_methods_unestimable': bool(all_methods_unestimable)`。
- **不变**：`final_threat_tau` 仍为 0.0（避免 NaN 传播到 E5 `float(...)`）；有任一可估计方法时三值映射不变。
- **文档**：`assess` docstring 返回键补 `all_methods_unestimable` 与 `'unknown'`。
- **回滚**：分支 + 键还原。

### D12 M-12：插补 docstring 修正

- **文件**：[imputers.py](../../modules/factor_imputer/core/imputers.py#L134-L142)。
- **改动**：`CrossSectionalImputer._transform_causal` docstring 末行改为（R-2：含字面 `_transform_causal`，保证 T045-12 绿态可达）：
  ```
  注: expanding/rolling 默认 axis=0 (跨时间 per asset)。
  本方法 (_transform_causal) 仅实现跨时间因果 (axis=0, per asset),
  无 axis=1 截面因果变体。
  ```
- **回滚**：单行还原。

### D13 M-13：S1 直调 `_little_mcar_test`

- **文件**：[missingness_checker.py](../../modules/endogeneity_check/core/missingness_checker.py#L92-L110)。
- **改动**：
  ```python
  diagnoser = MissingTypeDiagnoser()
  result = diagnoser._little_mcar_test(np.asarray(data.values))
  p_value = result.get('p_value', float('nan'))
  if np.isfinite(p_value):
      return float(p_value)
  ```
- **不变**：异常 → `None`；P-043 `N>80` 且有缺失 → `p=NaN` → `None`（`not_testable`）与 `RuntimeWarning` 保持。
- **收益**：N=81 实测 71.5 ms → 0.2 ms；N≤80 约 16%（RESEARCH §9）。
- **回滚**：恢复 `diagnose(data)` 调用。

### D14 AET `abs(SR)`：仅文档披露

- **文件**：[aet_checker.py](../../modules/endogeneity_check/core/aet_checker.py#L1-L22)。
- **改动**：模块 docstring 追加（R-1：含字面 `abs(SR)`，保证 T045-14 绿态可达）：
  ```
  注 (P-045): SR=(β*−β1)/(β1−β0) 为「部分→全控制」的系数移动占比;
  AET (2005) 原文报告 β*/(β0−β*). 本实现 threat_tau=min(1, abs(SR)),
  abs(SR) 对「远离 0」的移动同样计为威胁; 方向反转问题已驳回
  (REVIEW §9.2.2), 此处仅披露语义差异, 不改数值.
  ```
- **不改**：`threat_tau` 计算。
- **回滚**：删段落。

### D15 版本与变更面

- `pyproject.toml` L7 → `3.13.3`；八锚点同步（`__init__.py` / `config_v2.py` / `reporting.py` / `README.md` / `CHANGELOG.md` / `test_fix3_version_unification.py` / `verify_fix3_manual.py`）。
- CHANGELOG 新增 `v3.13.3` 条目：14 项、默认关披露、before/after 读数、回归结论。

### 2.16 RESEARCH U-1~U-12 裁决映射（Step 4 R-3 补）

| U | 裁决 | 落点 |
|---|---|---|
| U-1 | 采纳 IC_p1（`ln(NT/(N+T))`） | D1 |
| U-2 | 仅 NaN 防护不改统计口径；tie（mar=mnar=0）仍 MNAR | D2 |
| U-3 | 列边际二项卡方（df=N−1） | D3 |
| U-4 | 整体采纳 `adfuller`（stat/p 同源），`adf_pvalue_method` 披露 | D4 |
| U-5 | `controls=None` → τ 维持 1.0 + `estimable=False` | D5 |
| U-6 | factor/returns/controls 三处统一 expanding | D8 |
| U-7 | 阈值统一 `np.max(eigvals)`；未列 alpha 报错 | D9 / D10 |
| U-8 | 新增 `'unknown'` + `all_methods_unestimable`；τ 保持 0.0 | D11 |
| U-9 | 去 `.bfill()`，首行 NaN 不被回填 | D7 |
| U-10 | AET 仅文档化，不改 `threat_tau` | D14 |
| U-11 | S1 直调 `_little_mcar_test`，N>80 → None 保留 | D13 |
| U-12 | 探针已补跑（RESEARCH §9）；Step 9 实施后复跑覆盖 | §6 |

- 附注（R-9）：`oster_delta` 诊断不产 `estimable` 键，assessor 以 `.get('estimable', True)` 默认视其为可估计——D5/D11 仅对 Lewbel 加键，oster 路径不受影响。
- **F→D 映射（Step 8 R-1 补）**：F-1~F-14 → D1~D14（M-n ≡ F-n ≡ D-n 一一对应）；F-15（开关表）→ §1.2 职责外 + INV-1；F-16（既有测试约束）→ INV-5（E3-T29）/ INV-6（E6-T27）/ §5 定向回归；F-17（版本基线 3.13.2）→ D15。F-1~F-17 无悬空。

---

## 3. 接口与返回键变更表

| 位置 | 变更 | 类型 | 兼容性 |
|---|---|---|---|
| `ife_checker.fit` | `g_nt` 公式 | 数值 | `selected_r` 键不变 |
| `missing_diagnoser._missing_data_correlation` | 新增 `n_valid_pairs`；`correlations` 仅含有限值 | 加法/收窄 | 无生产调用方 |
| `missing_diagnoser._detect_missing_mechanism` | 新增 `mar_signal_undefined` | 加法 | 同上 |
| `missing_diagnoser._detect_random_missing_pattern` | 新增 `df`/`p_value`；`expected_missing_per_cell` 语义重定义 | 加法/语义 | 同上；四键保留 |
| `regularized_dols._diagnostics` | 新增 `adf_pvalue_method` | 加法 | 消费者按 dict 读取 |
| `lewbel_iv.get_diagnostics` | 新增 `estimable`；`df<=0` 的 `iv_exogeneity_not_rejected` 改 False | 加法/语义 | E3-T29 不受影响 |
| `evaluators._validate_modeling_suitability` | 新增 `condition_number` | 加法 | 死代码 |
| `threat_assessor.assess` | 新增 `all_methods_unestimable`；`recommended_regularization` 新增 `'unknown'` | 加法 | 仅全不可估计时出现 |
| `missingness_checker._little_mcar_test_simplified` | 改直调私有方法 | 内部 | 返回契约不变（float/None） |

---

## 4. 不变式（INV-1~INV-11）

- **INV-1**：`PipelineV2Config` 相关开关默认全为 False（E3/E6/S1 默认不执行）。
- **INV-2**：P-043 Little 契约不变：`N>80` 且有缺失 → `p=NaN/df=0/patterns=k/is_mcar=False` + `RuntimeWarning`；N≤80 逐位不变。
- **INV-3**：S1 只消费 Little p；`little_mcar_pvalue` / `little_mcar_status` 键与取值域不变。
- **INV-4**：`LewbelInternalIVChecker.get_residual_threat()` 恒 ∈ [0,1]；`estimable=False` 不改变取值域。
- **INV-5**：Lewbel 有 controls 且 L>K 时 `sargan_j_df>0` 且 p 有限。
- **INV-6**：E6 预处理对全 NaN 列仍填 0，不抛错（E6-T27 守护）。
- **INV-7**：`_determine_missing_type` 仅返回 `MCAR` / `MAR` / `MNAR`。
- **INV-8**：`eigh` 与 `svd` 在相同 F 上 `n_clipped_` 一致，W 满足 `np.allclose(W_svd, W_eigh, rtol=1e-6, atol=1e-10)`（病态方向被截断到同一阈值，故两路径在截断后同值；容差经 R-5 放宽）。
- **INV-9**：`_andrews_quantile` alpha ∈ {0.05, 0.10} 时读数不变。
- **INV-10**：至少一个可估计**且配置权重 >0** 的方法参与融合时，`recommended_regularization` 仍为 none/mild/strong（全零权重或全不可估计 → `'unknown'`）。
- **INV-11**：无新增运行时依赖；所有新键为加法。

---

## 5. 测试设计（`tests/test_p045_statistical_defects.py`，T045-1~16）

| 测试 | 场景 | 断言 | 红/绿 |
|---|---|---|---|
| T045-1 | 秩 1 面板 T=40,N=60,max_dim=5 | `selected_r == 1` | 红（5） |
| T045-2 | 10% 随机缺失 | `avg_abs_correlation == 0.0`；`mar_signal_undefined is True`；tie 下 `_determine_missing_type == 'MNAR'` | 红（NaN） |
| T045-3 | 60×80 随机 5% mask | `p_value > 0.05`、`is_random_missing is True`；块状 mask → `False` | 红（False） |
| T045-4 | 含 NaN + controls(T,2) | `beta_iv` 与手工掩码回归一致（rtol 1e-8） | 红（错位） |
| T045-5 | `controls=None` | `estimable is False`、`iv_exogeneity_not_rejected is False`、`df==0`、`tau==1.0`、`warning` 非空 | 红（缺键/True） |
| T045-6 | 高相关 10 列 | `condition_number > 1`、`stability_score < 1.0` | 红（1.0） |
| T045-7 | 源码扫描 4 处 | `'.bfill()' not in inspect.getsource(FactorNeutralizer)`（类级，覆盖四个方法） | 红（存在） |
| T045-8 | 桩估计器捕获预处理；改未来值 | t=0 填充不变（19.0 → 0.0 均不随未来变化） | 红（19→109.9） |
| T045-9 | 近共线 200×6 | `svd.n_clipped_ == eigh.n_clipped_`，W `allclose` | 红（0 vs 1） |
| T045-10 | `_andrews_quantile(0.15, 0.025)` | `pytest.raises(ValueError)`；0.05/0.10 读数不变 | 红（8.85） |
| T045-11 | 全 `estimable=False` | `all_methods_unestimable is True`、`recommended_regularization == 'unknown'` | 红（'none'） |
| T045-12 | `inspect.getdoc(_transform_causal)` | 不含 `_transform_causal_cross_sectional`；含 `_transform_causal` | 红（含悬空） |
| T045-13 | monkeypatch `diagnose` 抛错 | S1 仍返回有限 p；N=81 → `None` + `RuntimeWarning` | 红（None） |
| T045-14 | AET 模块 docstring | 含 `abs(SR)` 与 `2005` | 红（缺） |
| T045-15 | `PipelineV2Config()` | 六个相关开关全 False | 守护绿 |
| T045-16 | 全量回归 | 0 新增失败 | 守护绿 |

- **必红 14 / 守护 2**；测试文件独立，不修改既有测试。
- **红驱动分支注记（R-8）**：T045-3 红驱动=随机 mask 分支（块状分支红绿同为 False，属守护）；T045-10 红驱动=alpha=0.025（0.05/0.10 分支红绿同值，属守护）；T045-13 红驱动=monkeypatch `diagnose` 分支（N=81 分支红绿同为 None，属守护）；T045-14 红驱动=`abs(SR)` 字面缺失（`2005` 已存在于现有 docstring）。红态判定只看红驱动分支。
- 定向回归额外包含：`tests/test_endogeneity_check/`、`tests/test_endogeneity_estimators/`、`tests/test_p043_little_contract.py`、`tests/unit/test_td3_neutralizer_semantics.py`。

---

## 6. 版本与工件

- 版本 **3.13.3**（patch），八锚点 + CHANGELOG。
- Step 9 工件：`out/p045_step9_red.log` / `out/p045_step9_green.log` / `out/p045_readings.json`（before→after 实测覆盖）/ `out/p045_step9_full.log`。
- 探针复跑：实施后运行 `out/p045_probe.py`，`after_expected` 由实测数值替代。

---

## 7. 回退点

| 决策 | 回退动作 | 风险 |
|---|---|---|
| D1 | 单行公式还原 | 低 |
| D2 | 三处防护还原 | 低 |
| D3 | 方法体还原 | 低 |
| D4 | 方法体 + import/键还原 | 低 |
| D5 | 分支/键还原 | 低（默认关） |
| D6 | 两行还原 | 低（死代码） |
| D7 | 四处加回 `.bfill()` | 低（无生产调用方） |
| D8 | 六行 + 函数还原 | 中（E6 读数变化，opt-in） |
| D9 | 两行还原 | 低（SVD opt-in） |
| D10 | guard + `.get` 还原 | 低 |
| D11 | 分支 + 键还原 | 低 |
| D12-D14 | 文档还原 | 无 |
| D15 | 版本回退 | 无 |

---

## 8. 低效/越界排除

- 不把 M-2 重写为「跨变量 MAR 相关」——无调用方，且会改变统计口径（U-2）。
- 不引入置换检验/多重插补处理 M-3——列边际卡方已足以消除伪卡方（U-3）。
- 不为 M-4 自实现 MacKinnon p 值——`statsmodels` 必装且已有用法。
- 不重构 `FactorNeutralizer` 的缓存/向量化路径——仅去 `bfill`。
- 不新增配置项；不改变任何默认行为。
- 不为死代码（M-6/M-7）补生产调用方。

---

## 9. Step 3 自查记录（2026-12-05）

**结论：PASS_WITH_NOTES**——0×P1 / 0×P2 / 7×P3，无阻塞项。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| N-1 | P3 | D2 明确保留 tie→MNAR，测试 T045-2 只断言「非 NaN + flag + 文档化标签」，不宣称标签修正 | 在 D2 与 T045-2 写明，避免 Step 9 误报 |
| N-2 | P3 | D2 让 `correlations` 只保留有限值，字典大小可能变化（原含 NaN 键） | 无生产调用方；文档披露「非有限项不登记」 |
| N-3 | P3 | T045-7 用源码扫描而非运行路径（`industry_neutralization` 需缓存/行业数据，构造成本高） | 接受机械守卫；生产路径无调用方 |
| N-4 | P3 | D4 主路径 stat 与 p 同源（adfuller），但 stat 较旧实现差 ≈0.4% | `adf_pvalue_method` + CHANGELOG 披露；U-4 已裁决 |
| N-5 | P3 | D10 对非表内 alpha 由「静默」改「报错」，外部未知调用方可能中断 | 全仓 grep 仅内部默认 0.05/0.10；错误信息列支持值 |
| N-6 | P3 | D11 新增 `'unknown'`，下游若穷举三值会漏判 | 仅全不可估计时出现；grep 无分支消费；保留数值 τ |
| N-7 | P3 | D3 的 `total_missing==0` 早退仍返回 `score=0/False`，与新 p 值量纲不一致 | 保持零缺失语义（无随机性可测）；docstring 注明；无消费方 |

**范围核对**：14 项均有对应 D 决策与 T045 用例；验收①~⑥逐项映射（① T045-1~14；② §6/§9 读数；③ 14 项全裁决；④ M-2/M-3/M-6/M-7 标注 + S1 断言；⑤ T045-16；⑥ D15）。无新增依赖，默认开关零变更。

---

## 10. Step 4 异构复核记录（2026-12-05，RULE-5）

> **异构声明**：本文件 v1.0 由 DeepSeek-V4.1-Flash 会话撰写；本复核由 GLM-5.3-Flash 会话执行 → 异构成立。

**复核方式**：① D1-D15 逐项对读 RESEARCH v1.2 §6.1/§6.5/§6.6/§9 与当前树锚点（`ife_checker.py` L62 / `missing_diagnoser.py` L304-331·L544-567 / `regularized_dols.py` L54-88 / `lewbel_iv.py` L55-117 / `evaluators.py` L496-523 / `FactorNeutralizer.py` L690-831 / `base.py` L56-74 / `symmetric.py` L89-100 / `factor_health` L661-695 / `threat_assessor.py` L119-138·L162-171 / `imputers.py` L134-142 / `aet_checker.py` L1-22）；② 红绿矩阵可达性审计（逐测试推演红态驱动与绿态断言的字面匹配）；③ 消费面核验（grep `.bfill` / `iv_exogeneity_not_rejected` / `estimable` / `_andrews_quantile` 调用）；④ 探针读数对读（`out/p045_readings.json`：M-1 selected_r 5→1、M-3 χ²=81.131/df=79/p=0.4126、M-4 crit −2.8732、M-6 5993.0、M-9 0 vs 1、M-13 N81 71.5→0.2 ms）；⑤ 不变式与验收映射审计。

**结论：PASS_WITH_FIXES**——0×P1 / **2×P2** / 7×P3，全部就地修复。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | **P2** | T045-14 绿态不可达：D14 拟增 docstring 只有 `min(1,\|SR\|)` 与 `abs()`，无字面 `abs(SR)`，而测试断言「含 `abs(SR)`」；`2005` 断言在现有 docstring 已满足（红绿同值，非红驱动） | D14 文本改为 `threat_tau=min(1, abs(SR))` 并标注红驱动（已修复） |
| R-2 | **P2** | T045-12 绿态不可达：D12 替换文本无字面 `_transform_causal`（`inspect.getdoc` 不含方法名），测试断言「含 `_transform_causal`」将失败 | D12 文本补「本方法 (_transform_causal)」（已修复） |
| R-3 | P3 | RESEARCH U-1~U-12 实际均已被 D1-D14 裁决，但 DESIGN 无闭合映射，U 项悬空 | 新增 §2.16 映射表 |
| R-4 | P3 | T045-7 类级源码扫描的绿态前提未验证（类内若另有独立 `.bfill(` 则扫描永不绿） | 已验证：全文件 `.bfill` 恰 4 处且全为 `ffill().bfill()` → 扫描可行，记录 |
| R-5 | P3 | INV-8「W 数值一致（1e-8）」未指明 rtol/atol；极端病态 fixture 下 eigh(G) 与 SVD 精度差异未评估 | 改为 `allclose(rtol=1e-6, atol=1e-10)` 并注明截断同值机理 |
| R-6 | P3 | INV-10 未排除「可估计但配置权重 0」情形（全零权重 → weight_total=0 → `'unknown'`，字面违反不变式） | 措辞加「且配置权重>0」 |
| R-7 | P3 | D5 掩码第二分支「原样」含混 | 明确为 `z_valid = z_flat`（预对齐防御契约，仓内无调用方） |
| R-8 | P3 | T045-3/10/13/14 红态由单一分支驱动，其余分支红绿同值；D4 `_adf_pvalue_method` 反映最后一次 `_adf_test` 调用（逐列覆盖）未披露 | §5 加红驱动注记；D4 补注 |
| R-9 | P3 | `oster_delta` 不产 `estimable` 键（assessor 默认 True）——D5/D11 依赖该默认语义，未登记 | §2.16 附注登记 |

**机械读数**：`FactorNeutralizer.py` `.bfill` 4/4（全为 `ffill().bfill()`，无独立用法）；`iv_exogeneity_not_rejected` 既有测试引用 0（D5 df≤0 语义变更零破坏）；`oster_delta.py` 无 `estimable`（默认 True 路径不受 D5 影响）；`adfuller(autolag=None)` 返回 5 元组（索引访问 `res[0]/res[1]` 正确，探针已实证）；D3 的 `stats.chi2` 可用（`missing_diagnoser.py` L11 已 `from scipy import stats`）；版本基线 3.13.2。

**复核后一致性**：DESIGN v1.1 ↔ RESEARCH v1.2（U-1~U-12 全闭合）↔ PROGRESS P-045 行同步；红绿矩阵 16 项可达性全部确认；验收①~⑥映射经 §9 自查与本次复核双重确认无缺口。

---

**Review 签字**: AI 复核（GLM-5.3-Flash，异构 pass） 日期: 2026-12-05
