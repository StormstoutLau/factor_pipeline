# 实施文档：P-045 modules 统计实现缺陷批次

---
id: p045-modules-statistical-defects-IMPLEMENTATION
type: design
version: 1.2
status: verified
date: 2026-12-05
depends: [p045-modules-statistical-defects-DESIGN]
upstream: null
---

> **Feature**: 按 DESIGN v1.1 的 D1-D15 落地 14 项修正 + 15 例红→绿测试 + 版本 3.13.3；默认开关零变更。
> **创建日期**: 2026-12-05
> **状态**: **verified**（Step 5 自查 PASS_WITH_NOTES 6×P3；Step 6 异构复核 **PASS_WITH_FIXES**：0×P1/0×P2/5×P3 就地修复，记录 §9；**Step 9 实施完成**：红 14F/1P → 绿 15P、定向 98P，记录 §10）
> **Spec 步骤**: Step 5
> **来源**: [DESIGN.md](DESIGN.md) v1.1 verified｜[RESEARCH.md](RESEARCH.md) v1.2 verified（§9 E1 读数）

---

## 1. 实施顺序

| 步 | 内容 | 文件 | 依赖 |
|---|---|---|---|
| I-1 | M-1 IFE 惩罚项符号 | `ife_checker.py` | 无 |
| I-2 | M-4 DOLS ADF MacKinnon | `regularized_dols.py` | 无 |
| I-3 | M-5 Lewbel 掩码 + 不可估计 | `lewbel_iv.py` | 无 |
| I-4 | M-8 E6 因果填充 | `base.py` | 无 |
| I-5 | M-2/M-3/M-13 缺失诊断 | `missing_diagnoser.py` / `missingness_checker.py` | P-043 护栏 |
| I-6 | M-6/M-9/M-10/M-11/M-12/AET/M-7 | 6 文件 | 无 |
| I-7 | 新增测试 `tests/test_p045_statistical_defects.py` | — | I-1~I-6 |
| I-8 | 版本 3.13.3 + CHANGELOG | 八锚点 | I-1~I-7 |

---

## 2. 逐项实施

### I-1 M-1：`ife_checker.py` L62

**旧**：

```python
g_nt = (N + T) / (N * T) * np.log(1.0 / min(N, T))
```

**新**：

```python
# P-045 M-1: Bai-Ng (2002) IC_p1 惩罚项 (正)
g_nt = (N + T) / (N * T) * np.log(N * T / (N + T))
```

**验证**：T045-1；探针 `selected_r` 5 → 1（RESEARCH §9）。

---

### I-2 M-4：`regularized_dols.py`

**① 顶部 import**（`from scipy import stats` 之后）：

```python
from statsmodels.tsa.stattools import adfuller
```

**② `__init__` 末尾**：

```python
self._adf_pvalue_method = 'not_run'
```

**③ `_adf_test` 全量替换**（L54-88）：

```python
def _adf_test(self, residuals: np.ndarray) -> tuple:
    """ADF 检验: 返回 (adf_stat, p_value).

    P-045 M-4: 主路径用 statsmodels.adfuller (MacKinnon 2010 p 值);
    异常时回退 OLS + 正态近似, 并以 _adf_pvalue_method 披露.
    """
    e = residuals
    n = len(e)
    if n < 5:
        self._adf_pvalue_method = 'insufficient_sample'
        return 0.0, 1.0

    try:
        res = adfuller(e, maxlag=0, regression='c', autolag=None)
        self._adf_pvalue_method = 'mackinnon'
        return float(res[0]), float(res[1])
    except Exception:
        self._adf_pvalue_method = 'normal_fallback'

    de = np.diff(e)
    e_lag = e[:-1]
    X = np.column_stack([np.ones(n - 1), e_lag])
    try:
        beta = np.linalg.lstsq(X, de, rcond=None)[0]
        rho = beta[1]
        resid = de - X @ beta
        sigma2 = np.var(resid)
        XtX_inv = np.linalg.inv(X.T @ X)
        se_rho = np.sqrt(sigma2 * XtX_inv[1, 1])
        adf_stat = rho / se_rho if se_rho > 1e-12 else 0.0
        p_value = float(np.clip(
            2 * (1 - stats.norm.cdf(abs(adf_stat))), 0.0, 1.0
        ))
    except (np.linalg.LinAlgError, ValueError):
        adf_stat, p_value = 0.0, 1.0
    return float(adf_stat), p_value
```

**④ `_diagnostics` dict**（L244-259）新增：

```python
'adf_pvalue_method': self._adf_pvalue_method,
```

**验证**：T045-16 守护 E6-T11；探针 normal p=0.0363 vs MacKinnon 0.2505。

---

### I-3 M-5：`lewbel_iv.py`

**① `__init__`**：

```python
def __init__(self, min_samples: int = 100):
    self.min_samples = min_samples
    self._estimable = False   # P-045 M-5
```

**② 样本不足分支（L42-53）** 增加 `self._estimable = False`（与现有赋值并列）。

**③ 样本足够且 `controls is None` 早退**（紧跟样本不足分支之后）：

```python
if controls is None:
    # P-045 M-5: 无控制变量无法构造内部 IV, 标记不可估计并退出融合
    self._estimable = False
    self._threat_tau = 1.0
    self._warning = 'Lewbel 需要 controls 构造内部 IV; controls=None 时不可估计, 退出融合'
    self._bp_pvalue = float('nan')
    self._has_heteroscedasticity = False
    self._beta_ols = float('nan')
    self._beta_iv = float('nan')
    self._sargan_j_stat = float('nan')
    self._sargan_j_pvalue = float('nan')
    self._sargan_j_df = 0
    self._iv_exogeneity_passed = False
    return self
```

**④ 掩码分支**（替换 L69；复用 L41 既有 `n_total = factor_data.size`，与 `f_flat.shape[0]` 同为 T·N，R-2）：

```python
# 复用 L41 的 n_total (= factor_data.size = T·N)
if z_flat.shape[0] == n_total:
    z_valid = z_flat[valid]          # P-045 M-5: 按掩码取子集
elif z_flat.shape[0] == int(valid.sum()):
    z_valid = z_flat                 # 调用方已按 valid 预过滤
else:
    raise ValueError(
        f'Lewbel controls 形状无法对齐: z_flat={z_flat.shape[0]}, '
        f'n_total={n_total}, n_valid={int(valid.sum())}'
    )
```

**⑤ 成功/异常分支**：`try` 内首行 `self._estimable = True`；`except` 分支 `self._estimable = False`。

**⑥ `_sargan_hansen_j_test` 的 `df <= 0` 分支**：

```python
'iv_exogeneity_not_rejected': False,  # 不可检验 ≠ 不拒绝 (P-045 M-5)
```

**⑦ `get_diagnostics`** 新增：

```python
'estimable': bool(getattr(self, '_estimable', False)),
```

**验证**：T045-4/T045-5；探针掩码 β_iv 0.9255 vs 0.3090。

---

### I-4 M-8：`endogeneity_estimators/core/base.py`

**① 模块级函数**（imports 之后）：

```python
def _causal_fill(df: pd.DataFrame) -> pd.DataFrame:
    """P-045 M-8: 用 [0,t] expanding 列均值填充, 不使用未来期."""
    return df.fillna(df.expanding(min_periods=1).mean()).fillna(0.0)
```

**② `fit` 内替换 L62-72**：

```python
# NaN 处理: 因果 expanding 列均值填充, 不引入未来信息 (P-045 M-8)
factor_data = _causal_fill(factor_data)
returns = _causal_fill(returns)
if controls is not None:
    controls = _causal_fill(controls)
```

**③ `fit` docstring L46 同步**（R-3）：「NaN 填充 (列均值)」→「因果 expanding 均值填充 (P-045 M-8)」。

**验证**：T045-8；探针未来敏感 True → False。

---

### I-5 缺失诊断（M-2/M-3/M-13）

#### I-5a M-2：`missing_diagnoser.py` `_missing_data_correlation`（L544-567）

```python
def _missing_data_correlation(self, data: pd.DataFrame,
                              missing_mask: pd.DataFrame) -> Dict[str, Any]:
    """分析观察数据与缺失模式的相关性.

    P-045 M-2: 缺失指示在观测行上恒为 0, corrcoef 必为 NaN;
    非有限值不登记, 并返回 n_valid_pairs 供上层判定信号是否可用.
    当前无生产调用方 (RESEARCH F-2).
    """
    missing_indicators = missing_mask.astype(int)
    correlations = {}

    for asset in data.columns:
        asset_data = data[asset].dropna()
        asset_missing = missing_indicators[asset].loc[asset_data.index]
        if len(asset_data) > 10:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                correlation = np.corrcoef(asset_data, asset_missing)[0, 1]
            if np.isfinite(correlation):
                correlations[asset] = float(correlation)

    vals = [abs(c) for c in correlations.values()]
    return {
        "correlations": correlations,
        "n_valid_pairs": len(correlations),
        "avg_abs_correlation": float(np.mean(vals)) if vals else 0.0,
        "max_correlation": float(max(vals)) if vals else 0.0,
    }
```

**`_detect_missing_mechanism` 返回 dict**（L175-182）新增：

```python
"mar_signal_undefined": len(correlation_analysis.get("correlations", {})) == 0,
```

#### I-5b M-3：`missing_diagnoser.py` `_detect_random_missing_pattern`（L304-331）

全量替换为：

```python
def _detect_random_missing_pattern(self, missing_mask: pd.DataFrame) -> Dict[str, Any]:
    """检测随机缺失模式 (P-045 M-3: 列边际二项卡方).

    H0: 各列缺失计数服从同参数二项分布 T·p̂.
    score = p 值 (越大越随机); expected_missing_per_cell 重定义为
    期望列缺失计数 T·p̂; 新增 df / p_value.
    当前无生产调用方 (RESEARCH F-3).
    """
    total_missing = missing_mask.sum().sum()
    if total_missing == 0:
        return {"score": 0, "is_random_missing": False}

    T, N = missing_mask.shape
    counts = missing_mask.sum(axis=0).values.astype(float)
    p_hat = float(total_missing) / (T * N)
    expected = T * p_hat
    var = expected * (1.0 - p_hat)
    df = max(int(N) - 1, 1)

    if var <= 1e-12:
        chi2_stat, p_value = 0.0, 0.0
    else:
        chi2_stat = float(np.sum((counts - expected) ** 2 / var))
        p_value = float(stats.chi2.sf(chi2_stat, df))

    return {
        "chi2_statistic": chi2_stat,
        "expected_missing_per_cell": float(expected),
        "df": df,
        "p_value": p_value,
        "score": p_value,
        "is_random_missing": bool(p_value > 0.05),
    }
```

#### I-5c M-13：`missingness_checker.py` `_little_mcar_test_simplified`（L92-110）

```python
def _little_mcar_test_simplified(self, data: pd.DataFrame) -> Optional[float]:
    """Return Little p-value, or None when the test is not testable.

    P-045 M-13: 直调 _little_mcar_test, 不再跑完整 diagnose();
    P-043 的 N>80 护栏语义保持不变 (p=NaN → None).
    """
    try:
        from factor_pipeline.modules.factor_imputer.core.missing_diagnoser import (
            MissingTypeDiagnoser,
        )
        diagnoser = MissingTypeDiagnoser()
        result = diagnoser._little_mcar_test(np.asarray(data.values))
        p_value = result.get('p_value', float('nan'))
        if np.isfinite(p_value):
            return float(p_value)
    except Exception:
        pass
    return None
```

**验证**：T045-2/T045-3/T045-13；探针 N81 71.5 → 0.2 ms。

---

### I-6 其余五项 + AET

#### I-6a M-6：`evaluators.py` L471-477、L508-513

- `result` dict（L471-477）增加 `'condition_number': float('nan')`。
- L508-513 的 if/else 统一写键（R-1：1e10 分支也写键，兑现「所有分支同形」）：

```python
valid_eigenvalues = eigenvalues[eigenvalues > 1e-10]
if len(valid_eigenvalues) == 0:
    condition_number = 1e10
    result['warnings'].append("条件数计算异常：所有特征值过小，使用保守估计")
else:
    condition_number = np.max(eigenvalues) / np.min(valid_eigenvalues)  # P-045 M-6
result['condition_number'] = float(condition_number)

if condition_number > self.validation_rules['modeling_suitability']['max_condition_number']:
    result['warnings'].append(f"条件数过高: {condition_number:.2e}")

result['stability_score'] = max(0, 1 - np.log10(condition_number) / 10)
```

（rows≤cols 与 except 分支保持 `stability_score=0.5`、`condition_number=NaN`。）

- 类 docstring 追加「当前无实例化（死代码），仅测试直调」。

#### I-6b M-9：`symmetric.py` `_compute_threshold`（L89-100）

```python
if threshold_mode == 'relative':
    return float(np.max(eigvals)) * min_eigval
elif threshold_mode == 'absolute':
    return min_eigval
elif threshold_mode == 'auto':
    return max(float(np.max(eigvals)) * min_eigval, 1e-12)
```

#### I-6c M-10：`factor_health/__init__.py` `_andrews_quantile`（L661-695）

函数首部：

```python
if alpha not in (0.05, 0.10):
    raise ValueError(
        f"alpha={alpha} 不在 Andrews (1993) Table 1 支持列表 (0.05, 0.10)"
    )
```

三处 `table[epsilon].get(alpha, 8.85)` → `table[epsilon][alpha]`（L679/L690/L691）；末尾 `return 8.85` 保留为防御（不可达）。

#### I-6d M-11：`threat_assessor.py` L119-138、L162-171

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

返回 dict 增加 `'all_methods_unestimable': bool(all_methods_unestimable)`；`assess` docstring 补该键与 `'unknown'`。

注（R-4）：L144-152 的 S1 MNAR 升级块在推荐链之后运行，仅改写 `'none'/'mild'`；`'unknown'` 不在改写集 → 全不可估计时即便 `s1_context` 为 MNAR，推荐仍为 `'unknown'`（已验证安全，勿在 Step 9 移动分支顺序）。

#### I-6e M-12：`imputers.py` L134-142

docstring 末行替换：

```
注: expanding/rolling 默认 axis=0 (跨时间 per asset)。
本方法 (_transform_causal) 仅实现跨时间因果 (axis=0, per asset),
无 axis=1 截面因果变体。
```

#### I-6f M-7：`FactorNeutralizer.py` L690/L708/L782/L831

```python
return result_aligned.ffill()     # P-045 M-7: 不 bfill, 避免未来值回填
...
return result_aligned.ffill()
...
neutralized_factor = neutralized_factor.ffill()
...
neutralized_factor = neutralized_factor.ffill()
```

`industry_neutralization` docstring 追加「结果仅 ffill，不保证无 NaN」与「当前无生产调用方（仅 `process_all_factors` demo / tests mock）」（RESEARCH §6.1 #7）。

#### I-6g M-14 AET：`aet_checker.py` 模块 docstring

```
注 (P-045): SR=(β*−β1)/(β1−β0) 为「部分→全控制」的系数移动占比;
AET (2005) 原文报告 β*/(β0−β*). 本实现 threat_tau=min(1, abs(SR)),
abs(SR) 对「远离 0」的移动同样计为威胁; 方向反转问题已驳回
(REVIEW §9.2.2), 此处仅披露语义差异, 不改数值.
```

---

## 3. 测试文件全文

**路径**：`tests/test_p045_statistical_defects.py`

```python
# -*- coding: utf-8 -*-
"""P-045 modules 统计实现缺陷批次 红→绿测试 (T045-1~15).

T045-16 为全量回归命令, 不在文件内.
"""
import inspect
import warnings

import numpy as np
import pandas as pd
import pytest


# ───────────────────────── T045-1 M-1 ─────────────────────────
def test_t045_1_ife_bai_ng_penalty_sign():
    from factor_pipeline.modules.endogeneity_check.core.ife_checker import (
        InteractiveFEChecker,
    )
    rng = np.random.default_rng(1)
    f = pd.DataFrame(
        rng.standard_normal((40, 1)) @ rng.standard_normal((1, 60))
    )
    r = pd.DataFrame(np.zeros((40, 60)))
    chk = InteractiveFEChecker(max_dim=5).fit(f, r, None)
    assert chk.get_diagnostics()["selected_r"] == 1


# ───────────────────────── T045-2 M-2 ─────────────────────────
def test_t045_2_mar_signal_finite_and_disclosed():
    from factor_pipeline.modules.factor_imputer.core.missing_diagnoser import (
        MissingTypeDiagnoser,
    )
    rng = np.random.default_rng(2)
    data = pd.DataFrame(rng.standard_normal((60, 80)))
    data = data.mask(rng.random((60, 80)) < 0.10)
    d = MissingTypeDiagnoser()
    corr = d._missing_data_correlation(data, data.isnull())
    assert np.isfinite(corr["avg_abs_correlation"])
    assert corr["avg_abs_correlation"] == 0.0
    assert corr["n_valid_pairs"] == 0
    diag = d.diagnose(data)
    assert diag["mechanism_analysis"]["mar_signal_undefined"] is True
    # tie 语义文档化: mar=mnar=0 仍落 MNAR
    assert d._determine_missing_type(
        {"mcar_score": 0.0, "mar_score": 0.0, "mnar_score": 0.0}
    ) == "MNAR"


# ───────────────────────── T045-3 M-3 ─────────────────────────
def test_t045_3_random_pattern_column_marginal_chi2():
    from factor_pipeline.modules.factor_imputer.core.missing_diagnoser import (
        MissingTypeDiagnoser,
    )
    rng = np.random.default_rng(2028)  # 探针同 seed: p=0.4126
    T, N = 60, 80
    mask = pd.DataFrame(rng.random((T, N)) < 0.05)
    d = MissingTypeDiagnoser()
    res = d._detect_random_missing_pattern(mask)
    assert res["df"] == N - 1
    assert res["p_value"] > 0.05
    assert res["score"] == pytest.approx(res["p_value"])
    assert res["is_random_missing"] is True

    block = pd.DataFrame(np.zeros((T, N), dtype=bool))
    block.iloc[:30, :20] = True   # 前 20 列 50% 缺失, 其余 0%
    res2 = d._detect_random_missing_pattern(block)
    assert res2["is_random_missing"] is False


# ───────────────────────── T045-4 M-5 mask ─────────────────────────
def test_t045_4_lewbel_mask_subsets_controls():
    from factor_pipeline.modules.endogeneity_check.core.lewbel_iv import (
        LewbelInternalIVChecker,
    )
    rng = np.random.default_rng(4)
    T, N = 60, 80
    f = rng.standard_normal((T, N))
    r = 0.5 * f + 0.5 * rng.standard_normal((T, N))
    f_df = pd.DataFrame(f).mask(rng.random((T, N)) < 0.05)
    controls = rng.standard_normal((T, 2))

    chk = LewbelInternalIVChecker(min_samples=100).fit(
        f_df, pd.DataFrame(r), controls
    )
    diag = chk.get_diagnostics()

    f_flat = f_df.values.flatten()
    r_flat = r.flatten()
    valid = ~(np.isnan(f_flat) | np.isnan(r_flat))
    z = np.repeat(controls, N, axis=0)[valid]
    X1 = np.column_stack([np.ones(valid.sum()), z])
    b1 = np.linalg.lstsq(X1, f_flat[valid], rcond=None)[0]
    e = f_flat[valid] - X1 @ b1
    z_int = (z - z.mean(axis=0)) * (e ** 2)[:, np.newaxis]
    b_iv1 = np.linalg.lstsq(z_int, f_flat[valid], rcond=None)[0]
    f_hat = z_int @ b_iv1
    X2 = np.column_stack([np.ones(valid.sum()), f_hat])
    b2 = np.linalg.lstsq(X2, r_flat[valid], rcond=None)[0]

    assert diag["beta_iv"] == pytest.approx(b2[1], rel=1e-8, abs=1e-10)


# ───────────────────────── T045-5 M-5 controls=None ─────────────────────────
def test_t045_5_lewbel_controls_none_not_estimable():
    from factor_pipeline.modules.endogeneity_check.core.lewbel_iv import (
        LewbelInternalIVChecker,
    )
    rng = np.random.default_rng(5)
    f = pd.DataFrame(rng.standard_normal((60, 80)))
    r = pd.DataFrame(0.5 * f.values + 0.5 * rng.standard_normal((60, 80)))
    chk = LewbelInternalIVChecker(min_samples=100).fit(f, r, None)
    diag = chk.get_diagnostics()
    assert diag["estimable"] is False
    assert diag["iv_exogeneity_not_rejected"] is False
    assert diag["sargan_j_df"] == 0
    assert diag["threat_tau"] == 1.0
    assert diag["warning"] != ""


# ───────────────────────── T045-6 M-6 ─────────────────────────
def test_t045_6_condition_number_not_identity():
    from factor_pipeline.modules.factor_adaptive_winsor.core.evaluators import (
        FinalValidator,
    )
    rng = np.random.default_rng(6)
    common = rng.standard_normal((300, 1))
    arr = common + 0.05 * rng.standard_normal((300, 10))
    out = FinalValidator()._validate_modeling_suitability(pd.DataFrame(arr))
    assert out["condition_number"] > 1.0
    assert out["stability_score"] < 1.0


# ───────────────────────── T045-7 M-7 ─────────────────────────
def test_t045_7_no_bfill_in_neutralizer():
    from factor_pipeline.modules.factor_neutralizer.core.FactorNeutralizer import (
        FactorNeutralizer,
    )
    src = inspect.getsource(FactorNeutralizer)
    assert ".bfill()" not in src


# ───────────────────────── T045-8 M-8 ─────────────────────────
def test_t045_8_e6_preprocessing_is_causal():
    from factor_pipeline.modules.endogeneity_estimators.core.base import (
        BaseEndogeneityEstimator,
    )

    class Capture(BaseEndogeneityEstimator):
        def _fit_impl(self, factor_data, returns, controls=None):
            self.captured = factor_data.copy()

        def get_diagnostics(self):
            return {}

        def get_residual_threat(self):
            return 0.0

    T, N = 12, 3
    base = np.arange(T * N, dtype=float).reshape(T, N) + 1.0
    base[0, 0] = np.nan
    r = np.zeros((T, N))

    a = Capture().fit(pd.DataFrame(base), pd.DataFrame(r))
    mod = base.copy()
    mod[-1, 0] += 1000.0
    b = Capture().fit(pd.DataFrame(mod), pd.DataFrame(r))

    assert a.captured.values[0, 0] == pytest.approx(b.captured.values[0, 0])


# ───────────────────────── T045-9 M-9 ─────────────────────────
def test_t045_9_svd_threshold_matches_eigh():
    from factor_pipeline.modules.factor_orthogonalizer.core.symmetric import (
        SymmetricOrthogonalizer,
    )
    rng = np.random.default_rng(9)
    n, k = 200, 6
    F = rng.standard_normal((n, k))
    F[:, -1] = F[:, 0] + 1e-7 * rng.standard_normal(n)

    o_svd = SymmetricOrthogonalizer(
        min_eigval=1e-6, threshold_mode="relative", decomposition="svd"
    )
    W_svd = o_svd._compute_W(F)
    o_eigh = SymmetricOrthogonalizer(
        min_eigval=1e-6, threshold_mode="relative", decomposition="eigh"
    )
    W_eigh = o_eigh._compute_W(F)

    assert o_svd.n_clipped_ == o_eigh.n_clipped_
    assert np.allclose(W_svd, W_eigh, rtol=1e-6, atol=1e-10)


# ───────────────────────── T045-10 M-10 ─────────────────────────
def test_t045_10_andrews_alpha_explicit_error():
    from factor_pipeline.modules.factor_health import BreakpointDetector
    with pytest.raises(ValueError):
        BreakpointDetector._andrews_quantile(0.15, 0.025)
    assert BreakpointDetector._andrews_quantile(0.15, 0.05) == pytest.approx(8.85)
    assert BreakpointDetector._andrews_quantile(0.15, 0.10) == pytest.approx(7.17)


# ───────────────────────── T045-11 M-11 ─────────────────────────
def test_t045_11_all_unestimable_marks_unknown():
    from factor_pipeline.modules.endogeneity_check.core.threat_assessor import (
        EndogeneityThreatAssessor,
    )
    res = EndogeneityThreatAssessor().assess({
        "oster_delta": {"threat_tau": 0.5, "estimable": False},
        "aet": {"threat_tau": 0.5, "estimable": False},
    })
    assert res["all_methods_unestimable"] is True
    assert res["recommended_regularization"] == "unknown"
    assert res["final_threat_tau"] == 0.0


# ───────────────────────── T045-12 M-12 ─────────────────────────
def test_t045_12_imputer_docstring_no_dangling_ref():
    from factor_pipeline.modules.factor_imputer.core.imputers import (
        CrossSectionalImputer,
    )
    doc = inspect.getdoc(CrossSectionalImputer._transform_causal) or ""
    assert "_transform_causal_cross_sectional" not in doc
    assert "_transform_causal" in doc


# ───────────────────────── T045-13 M-13 ─────────────────────────
def test_t045_13_s1_calls_little_directly():
    import factor_pipeline.modules.factor_imputer.core.missing_diagnoser as md
    from factor_pipeline.modules.endogeneity_check.core.missingness_checker import (
        MissingnessMechanismChecker,
    )

    rng = np.random.default_rng(13)

    def make(T, N):
        df = pd.DataFrame(rng.standard_normal((T, N)))
        return df.mask(rng.random((T, N)) < 0.10)

    df80, df81 = make(60, 80), make(60, 81)
    orig = md.MissingTypeDiagnoser.diagnose

    def boom(self, data):
        raise AssertionError("full diagnose must not be called")

    md.MissingTypeDiagnoser.diagnose = boom
    try:
        p80 = MissingnessMechanismChecker()._little_mcar_test_simplified(df80)
        assert p80 is not None and np.isfinite(p80)
        with pytest.warns(RuntimeWarning):
            p81 = MissingnessMechanismChecker()._little_mcar_test_simplified(df81)
        assert p81 is None
    finally:
        md.MissingTypeDiagnoser.diagnose = orig


# ───────────────────────── T045-14 AET ─────────────────────────
def test_t045_14_aet_abs_sr_documented():
    import factor_pipeline.modules.endogeneity_check.core.aet_checker as aet
    doc = inspect.getdoc(aet) or ""
    assert "abs(SR)" in doc
    assert "2005" in doc


# ───────────────────────── T045-15 默认开关 ─────────────────────────
def test_t045_15_opt_in_defaults_unchanged():
    from factor_pipeline.pipelines_v2 import PipelineV2Config
    cfg = PipelineV2Config()
    assert cfg.enable_endogeneity_check is False
    assert cfg.enable_ife_endogeneity_check is False
    assert cfg.enable_lewbel_endogeneity_check is False
    assert cfg.enable_missingness_diagnosis is False
    assert cfg.enable_endogeneity_estimators is False
    assert cfg.enable_regularized_dols is False
```

---

## 4. 接口与回退点

| 决策 | 文件 | 回退方式 | 风险 |
|---|---|---|---|
| I-1 | `ife_checker.py` | 单行还原 | 低 |
| I-2 | `regularized_dols.py` | 方法体 + import/键还原 | 低（opt-in） |
| I-3 | `lewbel_iv.py` | 分支 + 键还原 | 低（opt-in） |
| I-4 | `base.py` | 六行 + 函数还原 | 中（E6 读数漂移，opt-in） |
| I-5a/b | `missing_diagnoser.py` | 两方法还原 | 低（无调用方） |
| I-5c | `missingness_checker.py` | 恢复 `diagnose(data)` | 低 |
| I-6a | `evaluators.py` | 两行还原 | 低（死代码） |
| I-6b | `symmetric.py` | 两行还原 | 低（SVD opt-in） |
| I-6c | `factor_health/__init__.py` | guard + `.get` 还原 | 低 |
| I-6d | `threat_assessor.py` | 分支 + 键还原 | 低 |
| I-6e | `imputers.py` | docstring 还原 | 无 |
| I-6f | `FactorNeutralizer.py` | 四处加回 `.bfill()` | 低（无生产调用方） |
| I-6g | `aet_checker.py` | docstring 还原 | 无 |
| I-8 | 八锚点 | 版本回退 | 无 |

---

## 5. 低效/越界排除

- 不为 M-2 引入跨变量 MAR 相关（U-2 裁决）。
- 不为 M-3 引入置换检验（U-3 裁决）。
- 不自实现 MacKinnon p 值（复用 statsmodels）。
- 不重构 `FactorNeutralizer` 缓存/向量化路径。
- 不新增配置项、不改默认值、不新增依赖。
- 不为死代码补生产调用方。
- 不在本批处理 `MissingImputationModule` 调用链与 E5 权重版本。

---

## 6. 版本与 CHANGELOG

**版本**：3.13.2 → **3.13.3**（patch）。八锚点：

| # | 文件 | 锚点 |
|---|---|---|
| 1 | `pyproject.toml` | L7 `version` |
| 2 | `factor_pipeline/__init__.py`（仓根 `__init__.py`） | `__version__` |
| 3 | `config_v2.py` | 版本字段 |
| 4 | `reporting.py` | 报告版本字段 |
| 5 | `README.md` | 版本段落 |
| 6 | `CHANGELOG.md` | 新条目头 |
| 7 | `tests/test_fix3_version_unification.py` | 版本断言 |
| 8 | `tests/test_backtest/verify_fix3_manual.py` | 手工版本断言 |

**CHANGELOG 草稿**：

```markdown
## v3.13.3 — modules 统计实现缺陷批次（P-045）(已实施, 2026-12-05)

### 概览
修复 M-1~M-13 与 AET `abs(SR)` 语义披露：IFE 惩罚项符号、MAR NaN、
伪卡方、DOLS ADF MacKinnon、Lewbel 掩码/不可估计、条件数、
bfill 前视、E6 因果填充、SVD 阈值、Andrews alpha、全不可估计推荐、
插补 docstring、S1 直调 Little。

### 变更
- IFE: `g_nt` 改 `(N+T)/(NT)·ln(NT/(N+T))`（Bai-Ng IC_p1）。
- 缺失诊断: MAR 非有限值防护 + `n_valid_pairs` / `mar_signal_undefined`；
  随机模式改列边际二项卡方（新增 `df`/`p_value`）。
- DOLS: ADF p 改 statsmodels（MacKinnon 2010），新增 `adf_pvalue_method`。
- Lewbel: `z_flat[valid]` 掩码；`controls=None` → `estimable=False`；
  Sargan `df<=0` → `iv_exogeneity_not_rejected=False`。
- E6: 预处理改 expanding 因果均值（不使用未来期）。
- 其余: 条件数 `max/min`；去除四处 `bfill`；SVD 阈值 `np.max`；
  Andrews alpha 显式报错；全不可估计 → `'unknown'`；docstring 修正；
  S1 直调 `_little_mcar_test`（N>80 → not_testable 不变）。

### 默认路径
所有 opt-in 开关默认仍为 False；E3/E6/S1 关闭时数值逐位不变。

### 测试与回归
- 新增 `tests/test_p045_statistical_defects.py` 15 例（红→绿）。
- 全量回归：见本条目收口段。
```

---

## 7. 红绿计划与命令

| 阶段 | 命令 | 预期 |
|---|---|---|
| 红 | `$env:PYTHONPATH='F:/Coding'; python -m pytest tests/test_p045_statistical_defects.py -q` | 14 failed / 1 passed（T045-15 守护） |
| 绿 | 同上（实施后） | 15 passed |
| 定向 | `python -m pytest tests/test_endogeneity_check tests/test_endogeneity_estimators tests/test_p043_little_contract.py tests/unit/test_td3_neutralizer_semantics.py -q` | 全 passed |
| 全量 | `python -m pytest -q` | 0 新增失败 |

- 红态日志：`out/p045_step9_red.log`；绿态：`out/p045_step9_green.log`；全量：`out/p045_step9_full.log`。
- 探针复跑：`python out/p045_probe.py` → `out/p045_readings.json`（after 实测）。

---

## 8. Step 5 自查记录（2026-12-05）

**结论：PASS_WITH_NOTES**——0×P1 / 0×P2 / 6×P3。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| S-1 | P3 | T045-3 的随机 mask p 值依赖 seed；已选探针同 seed 2028（p=0.4126） | 固定 seed，不按数据调参 |
| S-2 | P3 | T045-9 的 `allclose` 依赖病态方向被截断到同一阈值；若 Step 9 出现数值不齐，应先核对 `n_clipped_` 再放宽 | 容差 rtol 1e-6 / atol 1e-10（INV-8） |
| S-3 | P3 | T045-13 的 monkeypatch 必须 try/finally 复原，否则污染后续测试 | 已写 finally |
| S-4 | P3 | I-4（M-8）改变 E6 全部估计器输入，opt-in 读数可能漂移 | CHANGELOG 明示；默认关；T045-15 守护 |
| S-5 | P3 | T045-2 调用完整 `diagnose()`（约 1 s） | 可接受（单测单次） |
| S-6 | P3 | I-2 的 `adfuller` 可能对常数/极短序列抛错，回退路径未被单测覆盖 | 主路径 T045 覆盖；回退由 n<5 分支保证不崩 |

**范围核对**：DESIGN D1-D15 全部有对应 I 步骤；T045-1~15 与 DESIGN §5 一一对应；验收①~⑥ 映射完整；无新增依赖。

---

## 9. Step 6 异构复核记录（2026-12-05，RULE-5）

> **异构声明**：本文件 v1.0 由 DeepSeek-V4.1-Flash 会话撰写；本复核由 GLM-5.3-Flash 会话执行 → 异构成立。

**复核方式**：① I-1~I-6 拟改片段与实际代码逐行对读（`lewbel_iv.py` L41-131 / `base.py` L56-76 / `regularized_dols.py` L43-88·L218-259 / `evaluators.py` L466-522 / `symmetric.py` L71-113 / `imputers.py` L82·L118-142 / `FactorNeutralizer.py` L688-831 / `missing_diagnoser.py` L157-182·L544-567·L600-608 / `threat_assessor.py` L115-171）；② T045-1~15 红/绿态逐项推演（红态驱动与绿态断言的字面可达性）；③ 消费面核验（E6-T11 τ 口径 / `_missing_data_correlation` 返回键全集 / `pipelines_v2` 导入惯例 / MNAR 升级块交互）；④ 属性名与键名清单比对。

**结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / **5×P3**，全部就地修复。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P3 | I-6a 片段仅在 else 分支写 `condition_number`，1e10 分支（全特征值过小，L508-511）与 rows≤cols/except 分支不写 → 违反 DESIGN D6「所有分支同形」 | 片段改为 try 内 if/else 后统一写键（1e10 分支写 1e10）；T045-6 绿态不受影响（fixture 走 else） |
| R-2 | P3 | I-3④ 片段重定义 `n_total = f_flat.shape[0]`，与 L41 既有 `n_total = factor_data.size`（同为 T·N）构成遮蔽 | 复用既有 `n_total` |
| R-3 | P3 | I-4 未同步 `fit` docstring L46「NaN 填充 (列均值)」 | 补 ③ docstring 行更新 |
| R-4 | P3 | I-6d 未登记与 L144-152 S1 MNAR 升级块的交互 | 已验证升级块只改写 `none/mild`，`'unknown'` 幸存；注记禁止移动分支顺序 |
| R-5 | P3 | E6-T11 兼容性未论证：M-4 改 p → `is_cointegrated` 标签理论上可翻转 | **论证成立**：tau 为固定 0.3/0.8（L230-234），仅标签受影响；E6-T11 现通过 ⇒ fixture stat > −1.96 ⇒ MacKinnon p > 0.05 ⇒ 标签不变 ⇒ 必然安全；定向回归仍必含 `test_estimators` |

**机械读数（锚点证实）**：
- `lewbel_iv.py`：10 个私有属性名与 I-3③ 逐字一致（`_threat_tau/_warning/_bp_pvalue/_has_heteroscedasticity/_beta_ols/_beta_iv/_sargan_j_stat/_sargan_j_pvalue/_sargan_j_df/_iv_exogeneity_passed`）；样本不足分支 L42-53 字段集一致；成功路径 `_warning=''`（L118）→ T045-5 的 `warning != ''` 断言成立；T045-4 参考链与实现逐行一致（`X_first` L74-76、`z_mean/z_internal` L84-85、2SLS L88-94）→ rel 1e-8 绿态可达。
- `base.py` L62-72：factor/returns/controls 三处均为「均值 + 0」两段填充 → I-4 三处统一 `_causal_fill` 与现状一一对应，无遗漏（E6-T27 全 NaN 列 → 0.0 语义保持）。
- `regularized_dols.py`：`__init__` L43-52 在位；`_adf_test` L54-88 结构与 I-2③ 一致；`_diagnostics` L244-259 在位；**tau 为固定 0.3/0.8**（L230-234，不随 p 连续变化）→ M-4 不改 τ 公式。
- `evaluators.py`：`result` 初始化 L471-477 ✓；第三分支 1e10 在 L508-511 → R-1。
- `symmetric.py`：`_compute_threshold` L89-100 分支结构与 I-6b 完全吻合（absolute / else-raise 保留）；eigh/gram 路径（L71/L110）升序 `eigvals[-1]` = `np.max` → 语义不变。
- `imputers.py`：L141 悬空串属 `CrossSectionalImputer._transform_causal`（类 L82 / 方法 L134）→ T045-12 导入正确。
- `FactorNeutralizer.py`：4 处变量名与 I-6f 逐行吻合（L690/L708 `result_aligned`、L782/L831 `neutralized_factor`）。
- `threat_assessor.py`：weight_total 循环 L115-117、推荐链 L133-138、返回 dict L162-171 ✓。
- `missing_diagnoser.py`：`_detect_missing_mechanism` 返回 dict L175-182 ✓；`_missing_data_correlation` 现有返回键恰 3 个（correlations/avg/max）→ I-5a 全保留 + 加法；`_calculate_mechanism_score` L600（`mar=min(avg*2,1)`）与 tie 判定 L606-608 ✓ → T045-2 的 tie→MNAR 断言正确。
- T045-15 导入路径 `from factor_pipeline.pipelines_v2 import PipelineV2Config` 为既有惯例（6 处现有测试同款）。

**红态推演（14F/1P 逐项确认）**：T045-1 selected_r 5≠1｜T045-2 NaN 非有限｜T045-3 缺 `p_value` 键 KeyError｜T045-4 β_iv 0.9255 vs 0.3090｜T045-5 缺 `estimable` 键｜T045-6 缺 `condition_number` 键｜T045-7 `.bfill()` 在源码｜T045-8 19.0≠109.909｜T045-9 n_clipped 0≠1｜T045-10 未 raise｜T045-11 'none'≠'unknown'｜T045-12 悬空串在 doc｜T045-13 monkeypatch 被 `except Exception` 捕获 → p80=None｜T045-14 无字面 `abs(SR)`；T045-15 全 False 守护通过。

**绿态风险澄清**：T045-13 的 `pytest.warns(RuntimeWarning)` 对 `evaluators.py` L16 模块级 `warnings.filterwarnings("ignore")`（T045-6 先于 T045-13 导入）免疫——pytest.warns 内部 `catch_warnings + simplefilter("always")`；T045-3 固定 seed=2028（探针同参数 p=0.4126）；T045-2 完整 diagnose N=80 约 1 s（可接受）。

**复核后一致性**：IMPLEMENTATION v1.1 ↔ DESIGN v1.1（D1-D15 全覆盖）↔ T045-1~15 一一对应；I-8 八锚点与 P-043 惯例一致；回退表 14 项齐全；红绿命令与 P-043 工件命名一致。

---

**Review 签字**: AI 复核（GLM-5.3-Flash，异构 pass） 日期: 2026-12-05

---

## 10. Step 9 实测记录（2026-12-05）

| 项 | 实测 |
|---|---|
| 红 | `out/p045_step9_red.log`：14 failed / 1 passed（T045-15 守护） |
| 绿 | `out/p045_step9_green.log`：15 passed in 2.37 s。首轮 1F 为 T045-4 传 `controls` 为 ndarray（生产 API 契约 `Optional[pd.DataFrame]`），测试改 `pd.DataFrame(controls)` 后全绿；未改生产代码 |
| 定向 | `out/p045_step9_directed.log`：98 passed in 4.01 s |
| K-5 补跑 | T036-11/16 + E3-T29 + E6-T11 + E6-T27：5 passed in 0.13 s |
| 手工 E 项 | `out/p045_step9_manual.log`：E-2 ValueError（z_flat/n_total/n_valid）/ E-3 早退 / E-4 `(0.0,1.0)`+`insufficient_sample` / E-5b 1e10 分支 / E-7 引用 E3-T08~T10 |
| 探针 after | `out/p045_readings.json`：M-1 `selected_r` 5→1；M-4 p 0.0363→0.2505；M-5 `controls=None` β_iv→null、iv_not_rejected→False、`estimable` 键出现；M-6 stability 1.0→0.6222；M-9 clipped 0→1；M-13 `diagnose_calls` 1→0、N=81 71.54→0.18 ms |
| 性能 | P-1 0.18 ms；P-2 ≈5.98 s；P-3 无新增热点 |
| 全量回归 | `out/p045_step9_full.log`：**2444 passed / 36 skipped / 0 failed**（1037.32 s；预期 2444 精确命中；K-1 判定留 Step 10） |
