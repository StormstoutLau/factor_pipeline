# P-036 实施方案（IMPLEMENTATION）

---
id: p036-statistical-caliber-IMPLEMENTATION
type: implementation
version: 1.1
status: verified
date: 2026-12-02
depends: [p036-statistical-caliber-DESIGN, p036-statistical-caliber-RESEARCH]
upstream: null
---

> **Feature**: 统计口径三缺陷修复——DF 显式含截距 τ_μ + MacKinnon 响应面；VR Lo-MacKinlay m 修正 + 异方差稳健 z2；Little 精确 EM + 全模式 df；checker 删除伪 p。
> **创建日期**: 2026-12-02
> **Spec 步骤**: Step 5-6（v1.1 verified：Step 5 自查 PASS_WITH_NOTES（5×P3）+ Step 6 异构复核 PASS_WITH_FIXES（0×P1 / 1×P2 / 4×P3 全部就地修复，见 §9.2）；Step 9 实施记录由 CHECKLIST 承载）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified；D1-D10 / INV-1~12 / T036-1~15）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-15 + E1 探针 + J1-J6）
> **基线**: P-033 收口后全量 **2339 passed / 36 skipped / 0 failed**（1068.17 s，2026-12-01）；包版本 **3.11.6**
> **目标版本**: **3.11.7**（patch）
> **执行约束**: 运行时只改 `modules/statistical_classifier/__init__.py`、`modules/factor_imputer/core/missing_diagnoser.py`、`modules/endogeneity_check/core/missingness_checker.py`；新增 `tests/test_p036_statistical_caliber.py`、`scripts/p036_size_calibration.py`、`scripts/p036_classifier_snapshot.py`（不被包导入）；零新增运行时依赖；`classify` 词表不变；`_little_mcar_test` 5 键不变；`diagnose` 仅新增 1 键

---

## 1. 实施范围

| # | 改动 | 文件 / 位置 | 决策 |
|---|------|------------|------|
| 1 | DF：`_compute_panel_df_tau(demean=True)` 改显式含截距 τ_μ；valid-pair 均值；残差 df T_eff−2；`demean=False` 零均值分支保留 | `modules/statistical_classifier/__init__.py` L84-L129 | D1 / INV-1 |
| 2 | DF：新增 `_DF_TAU_MU_COEF` / `_DF_TAU_COEF`；`_df_critical_value(T, alpha, intercept=True)` MacKinnon 2010 响应面 + 零均值分支 | 同文件 L131-L150（前置常量） | D2 / INV-2 |
| 3 | VR：新增 `_panel_variance_ratio(arr, q)`（m 修正 + z1 + z2 + NaN/退化分支） | 同文件 L44 前（新方法） | D3 / D4 / INV-4/5 |
| 4 | VR：`classify` Step 1 改调 helper、用 z2 判定；DF 注释 / docstring / 类表 H₀ 文案 | 同文件 L7-L26 / L44-L70 | D4 / D5 / INV-6 |
| 5 | Little：`_em_estimate` 改精确 EM（条件协方差 C + MLE M-step + μ/Σ 双收敛） | `modules/factor_imputer/core/missing_diagnoser.py` L398-L465 | D6 / INV-7 |
| 6 | Little：`_little_mcar_test` 全模式（含 singleton）+ df=Σp_j−p + 奇异 d²/df 同删 + NaN 契约 | 同文件 L324-L396 | D7 / INV-8/9 |
| 7 | checker：删除缺失率回退；`Optional[float]` + `little_mcar_status`；`diagnose` 消费逻辑 / docstring | `modules/endogeneity_check/core/missingness_checker.py` L30-L121 | D8 / INV-10 |
| 8 | 新增 `tests/test_p036_statistical_caliber.py`（T036-1~T036-13） | 新文件 | §4 |
| 9 | 新增 `scripts/p036_size_calibration.py`（DF/VR/Little size 标定）与 `scripts/p036_classifier_snapshot.py`（before/after） | 新文件 | §5 |
| 10 | 版本 3.11.6 → 3.11.7（6 锚点）+ CHANGELOG + 台账 | §7 / §8 | D10 |

**不做**：P-032/P-033 premium 阈值与符号门；E9 White / 滚动窗口；反向因果；MNAR 形式检验；`classify` majority-vote 规则；`_little_mcar_test` 键名 / 数量；新增运行时依赖。

---

## 2. 代码基线与锚点

| 对象 | 位置（改动前快照） | 现状 |
|------|------------------|------|
| `StatisticalClassifier` 类表 | L7-L26 | L13 `uncorrelated`；L19 `VR rejects RW?`（**本批改**）；L25 性能注 |
| `classify` | L32-L82 | L41 早退；L44-L58 VR；L60-L70 DF；L72-L82 majority vote |
| `_compute_panel_df_tau` | L84-L129 | L85 `demean=True`；L105-L106 去均值；L110 valid；L119 T_eff；L122 `/ (T_eff-1)`；L128 τ |
| `_df_critical_value` | L131-L150 | 固定 −2.58 / −1.95 / −1.62；忽略 T；docstring 三方矛盾 |
| `_little_mcar_test` | L324-L396 | L346 N<2；L355-L356 `len(patterns)<2 → p=1`；L361-L363 跳 singleton；L377-L384 奇异 df 累加；L386-L387 df=max(...,1) |
| `_em_estimate` | L398-L465 | L418-L422 初始化；L451-L453 条件均值填充；L457 np.cov(ddof=1)；L460 仅 μ 收敛 |
| `_group_by_missingness` | L467-L487 | 不改 |
| `_calculate_mechanism_score` | L539-L549 | 读 `mcar_test.get('is_mcar', False)`；不改 |
| `MissingnessMechanismChecker.diagnose` | L30-L83 | L47 pvalue；L67 `>0.05 → MCAR`；L79 输出 p；L76-L83 6 键 |
| `_little_mcar_test_simplified` | L85-L121 | L99-L108 真实 p；L112-L121 缺失率回退 |
| 既有测试 | `tests/unit/test_fix_p0_df_tau.py` L80-L98/L135/L180-L188；`test_step7_statistical_classifier.py` L43；`test_fix_p0_little_mcar.py` L84/L107/L118/L142/L162；`tests/test_endogeneity_check/test_endogeneity.py` L66/L88 | 见 §4 兼容性 |
| 版本锚点 | `__init__.py:58` / `config_v2.py:371` / `reporting.py:40` / `pyproject.toml:7` / `tests/test_fix3_version_unification.py:34` / `tests/test_backtest/verify_fix3_manual.py:21` | 3.11.6 |

> **行号纪律**：本表为**改动前**快照。Step 9 一律按唯一代码片段定位（如 `_df_critical_value(T, self.alpha)`、`if len(indices) < 2:`、`return max(0.01, 1.0 - missing_rate * 2.0)`），不按行号硬编码。

---

## 3. 逐项实现

### 3.1 DF：显式含截距 τ_μ（D1）

**改前**（L104-L129）：

```python
        T, N = arr.shape
        if demean:
            arr = arr - np.nanmean(arr, axis=0)

        x_t = arr[1:]      # (T-1, N)
        x_tm1 = arr[:-1]   # (T-1, N)
        valid = ~np.isnan(x_t) & ~np.isnan(x_tm1)
        num = np.nansum(x_t * x_tm1 * valid, axis=0)
        den = np.nansum(x_tm1 * x_tm1 * valid, axis=0)
        den = np.maximum(den, 1e-12)
        rho = num / den
        T_eff = np.sum(valid, axis=0)
        residuals = x_t - rho * x_tm1
        sigma2 = np.nansum(residuals * residuals * valid, axis=0)
        sigma2 = sigma2 / np.maximum(T_eff - 1, 1)
        se_rho = np.sqrt(sigma2 / den)
        tau = (rho - 1.0) / np.maximum(se_rho, 1e-12)
        return tau
```

**改后**：

```python
        T, N = arr.shape
        if demean:
            # P-036 D1: tau_mu, Delta y_t = alpha + gamma*y_{t-1} + eps_t
            dy = np.diff(arr, axis=0)          # (T-1, N)
            yl = arr[:-1]                      # (T-1, N)
            valid = ~np.isnan(dy) & ~np.isnan(yl)
            n_eff = np.sum(valid, axis=0)

            # valid-pair means (NaN-safe; 不用全列 nanmean，避免端点缺失污染)
            yl_mean = np.nansum(yl * valid, axis=0) / np.maximum(n_eff, 1)
            dy_mean = np.nansum(dy * valid, axis=0) / np.maximum(n_eff, 1)
            xc = yl - yl_mean
            yc = dy - dy_mean

            num = np.nansum(xc * yc * valid, axis=0)
            den = np.nansum(xc * xc * valid, axis=0)
            den = np.maximum(den, 1e-12)
            gamma = num / den
            intercept = dy_mean - gamma * yl_mean

            resid = dy - intercept - gamma * yl
            sigma2 = np.nansum(resid * resid * valid, axis=0)
            sigma2 = sigma2 / np.maximum(n_eff - 2, 1)   # 含截距: df = T_eff - 2
            se_gamma = np.sqrt(sigma2 / den)
            return gamma / np.maximum(se_gamma, 1e-12)

        # demean=False: zero-mean branch (D1 保留; 旧测试语义)
        x_t = arr[1:]
        x_tm1 = arr[:-1]
        valid = ~np.isnan(x_t) & ~np.isnan(x_tm1)
        num = np.nansum(x_t * x_tm1 * valid, axis=0)
        den = np.nansum(x_tm1 * x_tm1 * valid, axis=0)
        den = np.maximum(den, 1e-12)
        rho = num / den
        T_eff = np.sum(valid, axis=0)
        residuals = x_t - rho * x_tm1
        sigma2 = np.nansum(residuals * residuals * valid, axis=0)
        sigma2 = sigma2 / np.maximum(T_eff - 1, 1)
        se_rho = np.sqrt(sigma2 / den)
        return (rho - 1.0) / np.maximum(se_rho, 1e-12)
```

**实现要点**：

1. `demean=True` 不再先做全列去均值，而是显式拟合截距；`tau = gamma/se_gamma = (rho−1)/SE(rho)`。
2. valid-pair 均值避免「y 端点缺失但另一端点存在」的均值污染；`n_eff` 是该列有效差分对数量。
3. `sigma2` 分母 `max(n_eff−2,1)`；`demean=False` 保持 `T_eff−1`（INV-1）。
4. 常数 / 零方差列：`den=max(...,1e-12)`、`sigma2=0`、`se=0` → `tau=0`，不抛异常。
5. `_df_critical_value` 由 Step 2 改为 τ_μ；`classify` 调用不变（默认 `intercept=True`）。

### 3.2 DF：MacKinnon 2010 临界值（D2）

**新增模块常量**（放在 `norm` import 之后）：

```python
# MacKinnon (2010) tau_c response surface, N=1, constant only.
# q_alpha(T) = c0 + c1/T + c2/T^2 + c3/T^3
_DF_TAU_MU_COEF = {
    0.01: (-3.43035, -6.5393, -16.786, -79.433),
    0.05: (-2.86154, -2.8903, -4.234, -40.040),
    0.10: (-2.56677, -1.5384, -2.809, 0.0),
}
# DF (1979) zero-mean tau asymptotic values (demean=False legacy)
_DF_TAU_COEF = {0.01: -2.58, 0.05: -1.95, 0.10: -1.62}
```

**改前**（L131-L150）：

```python
    @staticmethod
    def _df_critical_value(T: int, alpha: float = 0.05) -> float:
        """DF τ critical value for no-intercept, no-trend case. ..."""
        if alpha <= 0.01:
            return -2.58
        elif alpha <= 0.05:
            return -1.95
        elif alpha <= 0.10:
            return -1.62
        else:
            return -1.95
```

**改后**：

```python
    @staticmethod
    def _df_critical_value(T: int, alpha: float = 0.05,
                           intercept: bool = True) -> float:
        """DF critical value.

        intercept=True : MacKinnon (2010) tau_c response surface
                         (N=1, constant-only); 5% at T=231 ~= -2.8741.
        intercept=False: DF (1979) zero-mean tau asymptotic values
                         (-2.58 / -1.95 / -1.62), retained for legacy tests.

        T is the panel row count; MacKinnon's nobs is the regression
        sample size (~T-1); the difference is <1e-3 for T >= 120.
        """
        if alpha <= 0.01:
            bucket = 0.01
        elif alpha <= 0.05:
            bucket = 0.05
        elif alpha <= 0.10:
            bucket = 0.10
        else:
            bucket = 0.05

        if not intercept:
            return _DF_TAU_COEF[bucket]

        c0, c1, c2, c3 = _DF_TAU_MU_COEF[bucket]
        x = 1.0 / max(int(T), 1)
        return c0 + c1 * x + c2 * x * x + c3 * x * x * x
```

**实现要点**：

1. 系数与 `statsmodels.tsa.adfvalues.tau_c_2010[0]` 三行逐值一致（T036-2）。
2. α 分档沿用现行（≤0.01 / ≤0.05 / ≤0.10 / else 5%），不新增参数语义。
3. `intercept=False` 返回旧值，保证 `demean=False` 的测试 / 兼容路径可解释（T036-4）。
4. `classify` 调用 `self._df_critical_value(T, self.alpha)` 自动走 τ_μ（INV-2）。

### 3.3 VR：m 修正 + z1 + z2（D3/D4）

**新增方法**（放在 `classify` 之后、`_compute_panel_df_tau` 之前）：

```python
    @staticmethod
    def _panel_variance_ratio(
        arr: np.ndarray, q: int
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Panel Lo-MacKinlay variance ratio with m correction.

        Returns (vr, z1, z2), each shape (N,).

        x_t = factor level (the q-period object is the rolling sum S_t);
        H0: level series serially uncorrelated (VR=1).
        sigma2_1 = sum((x-mu)^2)/(T-1)
        sigma2_q = sum((S_t - q*mu)^2)/m, m=q*(T-q+1)*(1-q/T)
        NaN policy: nanmean/nansum throughout; a column with
        var1 <= 1e-12 (or non-finite) -> vr=1, z1=z2=0 (degenerate branch).
        z1 = homoskedastic; z2 = heteroskedasticity-robust.
        """
        T, N = arr.shape
        q = int(q)
        if q < 2 or T < q:
            return np.ones(N), np.zeros(N), np.zeros(N)

        mu = np.nanmean(arr, axis=0)
        xc = arr - mu
        var1 = np.nansum(xc * xc, axis=0) / max(T - 1, 1)

        rolled = pd.DataFrame(arr).rolling(
            q, min_periods=q).sum().values[q - 1:]
        m = q * (T - q + 1) * (1.0 - q / T)
        if m <= 0:
            return np.ones(N), np.zeros(N), np.zeros(N)
        dev = rolled - q * mu
        var_q = np.nansum(dev * dev, axis=0) / m

        safe = (np.isfinite(var1) & (var1 > 1e-12) &
                np.isfinite(var_q) & (var_q > 1e-12))
        vr = np.where(safe, var_q / np.maximum(var1, 1e-12), 1.0)

        phi1 = 2.0 * (2 * q - 1) * (q - 1) / (3.0 * q * T)
        z1 = np.where(safe, (vr - 1.0) / np.sqrt(phi1), 0.0)

        denom = np.nansum(xc * xc, axis=0) ** 2
        theta = np.zeros(N, dtype=float)
        for j in range(1, q):
            num = T * np.nansum((xc[j:] ** 2) * (xc[:-j] ** 2), axis=0)
            delta = np.where(denom > 0, num / np.maximum(denom, 1e-30), 0.0)
            theta += 4.0 * (1.0 - j / q) ** 2 * delta
        z2 = np.where(
            safe & (theta > 0),
            np.sqrt(T) * (vr - 1.0) / np.sqrt(np.maximum(theta, 1e-30)),
            0.0,
        )
        return vr, z1, z2
```

**`classify` Step 1 改前**（L44-L58）：

```python
        # ── Step 1: Panel Variance Ratio (Lo & MacKinlay 1988) ──
        var1 = np.nanvar(arr, axis=0)
        var1 = np.maximum(var1, 1e-12)
        rolled = pd.DataFrame(arr).rolling(self.vr_q, min_periods=self.vr_q).sum()
        var_q = np.nanvar(rolled.values[self.vr_q - 1:], axis=0)
        var_q = np.nan_to_num(var_q, nan=0.0)
        vr = var_q / (self.vr_q * var1)
        phi_vr = 2 * (2 * self.vr_q - 1) * (self.vr_q - 1) / (3 * self.vr_q * T)
        z_vr = (vr - 1.0) / np.sqrt(phi_vr)
        p_vr = 2 * norm.cdf(-np.abs(z_vr))
        vr_rejects = p_vr < self.alpha
```

**改后**：

```python
        # ── Step 1: Panel Variance Ratio (Lo & MacKinlay 1988) ──
        # H0: level series serially uncorrelated (VR=1); not a unit-root test.
        vr, _z1, z2 = self._panel_variance_ratio(arr, self.vr_q)
        p_vr = 2 * norm.cdf(-np.abs(z2))
        vr_rejects = p_vr < self.alpha
```

**`classify` Step 2 注释改后**（L60-L70）：

```python
        # ── Step 2: Panel AR(1) stationarity (Dickey-Fuller tau_mu) ──
        # Delta y_t = alpha + gamma*y_{t-1} + eps_t; H0: gamma=0 (rho=1).
        # tau_mu = gamma_hat / SE(gamma_hat); critical values from
        # MacKinnon (2010) response surface (constant-only, N=1).
        tau_df = self._compute_panel_df_tau(arr)      # demean=True -> tau_mu
        tau_crit = self._df_critical_value(T, self.alpha)
        is_stationary = tau_df < tau_crit
```

**类 docstring 文案**（L13 / L19）：

```python
    │ Panel Variance Ratio (q=5)     │ levels uncorrelated (VR=1) │ predictable │
...
    │ VR rejects uncorrelated? │ YES      │ NO       │ —        │
```

并在类 docstring 末尾加：

```python
    VR 检验水平序列自相关 (H0: VR=1); 单位根由 DF tau_mu 检验, 二者不是同一 H0.
    临界值: MacKinnon (2010) 响应面 (含截距, N=1).
```

**实现要点**：

1. 模块顶部新增 `from typing import Tuple`（标准库，零运行时依赖）；返回 `(vr, z1, z2)`。
2. `var1` 用 1/(T−1)、`var_q` 用 1/m + qμ 中心化（LM 1988）；`z2` 的 δ 含 T、统计量 `sqrt(T)`（与 `arch` 8.0.0 一致）。
3. `classify` 只用 `z2`；`z1` 返回供 T036-5/T036-6 / 诊断。
4. 退化列（常数 / 全 NaN / 方差 ≤1e-12）→ `vr=1, z=0`，不伪拒绝；`q<2` / `T<q` / `m≤0` → 全 1/0（不抛异常）。
5. 不改变 `classify` 早退（`T < vr_q*2 or N<10 → 'static'`）与 majority vote。
6. H₀ 文案统一；测试 docstring 同步（§3.6）。

### 3.4 Little：精确 EM（D6）

**改前**（L398-L465，关键行）：

```python
        sigma = np.ma.cov(np.ma.masked_invalid(data), rowvar=False).data
        ...
        for iteration in range(max_iter):
            mu_old = mu.copy()
            data_imputed = data.copy()
            for mask_tuple, indices in pattern_groups.items():
                ...
                imputed = mu[missing] + diff @ beta.T
                data_imputed[np.ix_(indices, np.where(missing)[0])] = imputed
            mu_new = np.mean(data_imputed, axis=0)
            sigma_new = np.cov(data_imputed, rowvar=False)
            if np.max(np.abs(mu_new - mu_old)) < tol:
                mu, sigma = mu_new, sigma_new
                break
            mu, sigma = mu_new, sigma_new
        return mu, sigma
```

**改后**：

```python
    def _em_estimate(
        self, data: np.ndarray, max_iter: int = 100, tol: float = 1e-6
    ):
        """Exact EM for multivariate normal mean/covariance with missing data.

        E-step includes the conditional covariance
            C = Sigma_mm - Sigma_mo inv(Sigma_oo) Sigma_om.
        M-step is MLE (divide by n); convergence checks both mu and Sigma.
        """
        T, N = data.shape
        mu = np.nanmean(data, axis=0)
        mu = np.where(np.isnan(mu), 0.0, mu)
        sigma = np.ma.cov(np.ma.masked_invalid(data), rowvar=False).data
        sigma = np.atleast_2d(np.nan_to_num(sigma, nan=0.0,
                                           posinf=0.0, neginf=0.0))
        sigma = (sigma + sigma.T) / 2.0

        pattern_groups = self._group_by_missingness(data)
        for _ in range(max_iter):
            mu_old = mu.copy()
            sigma_old = sigma.copy()
            sum_y = np.zeros(N)
            sum_yy = np.zeros((N, N))

            for mask_tuple, indices in pattern_groups.items():
                nan_mask = np.array(mask_tuple)
                obs_idx = np.where(~nan_mask)[0]
                mis_idx = np.where(nan_mask)[0]
                group = data[indices]
                n_g = len(indices)

                if len(obs_idx) == 0:
                    fill = np.tile(mu, (n_g, 1))
                    c_block = sigma
                elif len(mis_idx) == 0:
                    fill = group.copy()
                    c_block = None
                else:
                    s_oo = sigma[np.ix_(obs_idx, obs_idx)]
                    s_mo = sigma[np.ix_(mis_idx, obs_idx)]
                    s_mm = sigma[np.ix_(mis_idx, mis_idx)]
                    try:
                        b = s_mo @ np.linalg.inv(s_oo)
                    except np.linalg.LinAlgError:
                        b = np.zeros((len(mis_idx), len(obs_idx)))
                    c_block = s_mm - b @ s_mo.T
                    fill = np.empty((n_g, N))
                    fill[:, obs_idx] = group[:, obs_idx]
                    fill[:, mis_idx] = (
                        mu[mis_idx]
                        + (group[:, obs_idx] - mu[obs_idx]) @ b.T
                    )

                sum_y += fill.sum(axis=0)
                sum_yy += fill.T @ fill
                if c_block is not None:
                    sum_yy[np.ix_(mis_idx, mis_idx)] += n_g * c_block

            mu_new = sum_y / T
            sigma_new = sum_yy / T - np.outer(mu_new, mu_new)
            sigma_new = (sigma_new + sigma_new.T) / 2.0
            converged = (
                np.max(np.abs(mu_new - mu_old)) < tol
                and np.max(np.abs(sigma_new - sigma_old)) < tol
            )
            mu, sigma = mu_new, sigma_new
            if converged:
                break
        return mu, sigma
```

**实现要点**：

1. `sum_yy` 在缺失块加 `n_g·C`；全缺失模式 `C=Σ`、`fill=μ`；全观测模式 `C=None`。
2. M-step 除以 `T`（MLE），不是 `np.cov` 的 `T−1`；检验时再用 `Σ̃=n/(n−1)Σ̂`（§3.5）。
3. 收敛同时检查 μ 与 Σ；未收敛返回当前估计，不抛异常。
4. `np.atleast_2d` 兼容 N=1 直接调用；`_little_mcar_test` 仍在 N<2 早退。
5. 奇异 `Σ_oo`：`b=0`、`C=Σ_mm`（当前行填充退化为 μ_m），不抛异常。
6. 收敛收紧为 **μ+Σ 双条件**；Step 3 兼容性探针（E3_T01 p=1.0 等）在 μ-only 收敛下实测，收紧后的 p 差异由 T036-13 与 Step 9 全量兜底（复核 V-4）。

### 3.5 Little：全模式 / df / 奇异一致（D7）

**改前**（L345-L396，关键行）：

```python
        T, N = data.shape
        if N < 2:
            return {'statistic': np.nan, 'p_value': np.nan, 'df': 0,
                    'patterns': 0, 'is_mcar': False}
        mu, sigma = self._em_estimate(data)
        patterns = self._group_by_missingness(data)
        if len(patterns) < 2:
            return {'statistic': 0.0, 'p_value': 1.0, 'df': 0,
                    'patterns': 1, 'is_mcar': True}

        d2 = 0.0
        total_df = 0
        for mask_tuple, indices in patterns.items():
            if len(indices) < 2:
                continue
            ...
            try:
                d2 += len(indices) * diff @ sigma_inv @ diff
            except np.linalg.LinAlgError:
                d2 += 0
            total_df += len(observed_cols)

        total_df -= N
        total_df = max(total_df, 1)
        p_value = float(1 - chi2.cdf(d2, total_df))
```

**改后**：

```python
        T, N = data.shape
        if N < 2:
            return {'statistic': np.nan, 'p_value': np.nan, 'df': 0,
                    'patterns': 0, 'is_mcar': False}

        n_missing = int(np.isnan(data).sum())
        if n_missing == 0:
            # no missing: trivial MCAR (single complete pattern)
            return {'statistic': 0.0, 'p_value': 1.0, 'df': 0,
                    'patterns': 1, 'is_mcar': True}

        mu, sigma = self._em_estimate(data)
        sigma_tilde = sigma * T / max(T - 1, 1)
        patterns = self._group_by_missingness(data)

        d2 = 0.0
        total_df = 0
        for mask_tuple, indices in patterns.items():
            nan_mask = np.array(mask_tuple)
            observed_cols = np.where(~nan_mask)[0]
            if len(observed_cols) == 0:
                continue
            mu_g = mu[observed_cols]
            sigma_g = sigma_tilde[np.ix_(observed_cols, observed_cols)]
            y_bar_g = np.nanmean(data[indices][:, observed_cols], axis=0)
            diff = y_bar_g - mu_g
            try:
                d2 += len(indices) * diff @ np.linalg.inv(sigma_g) @ diff
            except np.linalg.LinAlgError:
                continue  # drop from BOTH d2 and df (D7)
            total_df += len(observed_cols)

        total_df -= N
        if total_df < 1:
            return {'statistic': np.nan, 'p_value': np.nan, 'df': 0,
                    'patterns': len(patterns), 'is_mcar': False}

        p_value = float(chi2.sf(d2, total_df))
        return {
            'statistic': float(d2),
            'p_value': p_value,
            'df': int(total_df),
            'patterns': len(patterns),
            'is_mcar': bool(p_value > 0.05),
        }
```

**实现要点**：

1. **执行顺序**：N<2 → NaN；`n_missing==0` → p=1；否则全模式计算；`df<1` → NaN（D7 步骤①-④）。
2. **单模式含缺失**（全部行缺同一列组）：`n_missing>0`，不走 p=1；`df=Σp_j−p<1` → NaN（纠正现行 L355 的伪 MCAR；DESIGN V-2）。
3. singleton（n_j=1）保留；全 NaN 行（p_j=0）跳过 d²/df，但计入 `patterns`。
4. 奇异 `Σ_g` 从 d² 与 df 同时删除；不再 `d2+=0` 而 df 累加。
5. 检验用 `sigma_tilde = sigma * T/(T−1)`；EM 的 sigma 是 MLE。
6. `is_mcar` 用 `bool(...)`；`statistic` 在 NaN 情况为 `np.nan`。
7. `chi2.sf` 替代现行 `1 − chi2.cdf`：左尾更精确（大 d² 时 `1−cdf` 浮点截断为 0）；数值等价（复核 V-3）。

### 3.6 checker：删除伪 p（D8）

**改前**（L47-L83 / L99-L121，关键行）：

```python
        little_pvalue = self._little_mcar_test_simplified(raw_factor_with_missing)
        ...
        elif not np.isnan(little_pvalue) and little_pvalue > 0.05:
            mechanism = 'MCAR'
            ...
        return {
            ...
            'little_mcar_pvalue': float(little_pvalue) if not np.isnan(little_pvalue) else float('nan'),
            ...
        }
...
            if not np.isnan(p_value):
                return float(p_value)
        except Exception:
            pass
        # 回退: 使用缺失率作为启发式信号 (无造假 p 值)
        ...
        return max(0.01, 1.0 - missing_rate * 2.0)
```

**改后**：

```python
        little_pvalue = self._little_mcar_test_simplified(raw_factor_with_missing)
        little_status = 'tested' if little_pvalue is not None else 'not_testable'
        ...
        elif little_pvalue is not None and little_pvalue > 0.05:
            mechanism = 'MCAR'
            mar_prior = 0.1
            pattern = 'random'
        else:
            mechanism = 'MAR'
            mar_prior = 0.3
            pattern = 'concentrated' if missing_ratio.std() > 0.1 else 'random'

        return {
            'missingness_mechanism': mechanism,
            'mnar_risk_prior': float(mar_prior),
            'little_mcar_pvalue': (
                float(little_pvalue) if little_pvalue is not None else float('nan')
            ),
            'little_mcar_status': little_status,
            'missing_return_correlation': float(corr) if not np.isnan(corr) else float('nan'),
            'missing_pattern': pattern,
            'interpretation': f'缺失机制判定为 {mechanism}, MNAR 风险先验={mar_prior:.2f}',
        }
```

```python
    def _little_mcar_test_simplified(self, data: pd.DataFrame) -> Optional[float]:
        """Return Little p-value, or None when the test is not testable.

        No heuristic fallback: an untestable case returns None so callers
        can emit ``little_mcar_status='not_testable'`` instead of a pseudo p.
        """
        try:
            from factor_pipeline.modules.factor_imputer.core.missing_diagnoser import (
                MissingTypeDiagnoser,
            )
            diagnoser = MissingTypeDiagnoser()
            diagnosis = diagnoser.diagnose(data)
            mcar_test = diagnosis.get('mechanism_analysis', {}).get('mcar_test', {})
            p_value = mcar_test.get('p_value', float('nan'))
            if np.isfinite(p_value):
                return float(p_value)
        except Exception:
            pass
        return None
```

**docstring 修改**：

- `_compute_panel_df_tau`：删除「no-intercept」表述；改为「`demean=True` → τ_μ（含截距，残差 df T_eff−2）；`demean=False` → 零均值 τ（T_eff−1）」。
- `classify`：docstring 注明 VR H₀ = levels uncorrelated (VR=1)、DF = τ_μ、临界值 MacKinnon 2010。
- `_em_estimate`：精确 EM / 条件协方差 C / MLE / μ+Σ 双收敛（代码骨架已含）。
- `_little_mcar_test`：精确 EM、df=Σp_j−p、singleton 保留、奇异 d²/df 同删、NaN 契约。
- `_determine_missing_type`：注明 MNAR 标签由时序缺失依赖启发式给出，非形式检验。
- `diagnose` 返回键说明加 `'little_mcar_status': 'tested' | 'not_testable'`；`little_mcar_pvalue` 注明「不可检验时 NaN」。
- `_little_mcar_test_simplified` 删除「p=0.5 / p=0.01」段，改为「None = not_testable」。
- 类 docstring 改为：`识别 MCAR / MAR 标签，并输出 MNAR 风险先验；MNAR 不可由观测数据直接检验 (Li 2013).`
- `test_step7_statistical_classifier.py` 的 docstring `VR rejects RW` → `VR rejects uncorrelated`（仅文案，不改断言）。

---

## 4. 测试文件 `tests/test_p036_statistical_caliber.py`

> T036-1~T036-13 与 T036-16 为 pytest（共 14 例；T036-16 为 Step 8 派生回填，见 §9.2 注记）；T036-14（版本）/ T036-15（语法/依赖）为 Step 9 机械校验，不新增 pytest。所有随机用例固定 seed；T036-3/T036-8 为粗粒度 size 守卫（精确读数由 §5.1 标定脚本承载）。

```python
# -*- coding: utf-8 -*-
"""P-036: 统计口径三缺陷 — T036-1~13 (v3.11.7).

DF: tau_mu + MacKinnon 2010; VR: LM m + z2;
Little: exact EM + all patterns; checker: no pseudo p.
"""
import numpy as np
import pandas as pd
import pytest
from scipy import stats

from factor_pipeline.modules.statistical_classifier import StatisticalClassifier
from factor_pipeline.modules.factor_imputer.core.missing_diagnoser import (
    MissingTypeDiagnoser,
)
from factor_pipeline.modules.endogeneity_check.core.missingness_checker import (
    MissingnessMechanismChecker,
)


def _ar1_panel(T, N, rho, seed):
    rng = np.random.default_rng(seed)
    eps = rng.standard_normal((T, N))
    arr = np.empty((T, N))
    arr[0] = eps[0]
    for t in range(1, T):
        arr[t] = rho * arr[t - 1] + eps[t]
    return arr


def _random_walk(T, N, seed):
    rng = np.random.default_rng(seed)
    return np.cumsum(rng.standard_normal((T, N)), axis=0)


def _df_tau_mu_reference(y):
    dy = np.diff(y)
    yl = y[:-1]
    X = np.column_stack([np.ones_like(yl), yl])
    beta = np.linalg.lstsq(X, dy, rcond=None)[0]
    resid = dy - X @ beta
    s2 = resid @ resid / (len(dy) - 2)
    se = np.sqrt(s2 * np.linalg.inv(X.T @ X)[1, 1])
    return beta[1] / se


def _df_tau_zero_mean_reference(y):
    dy = np.diff(y)
    yl = y[:-1]
    gamma = np.sum(yl * dy) / np.maximum(np.sum(yl * yl), 1e-12)
    resid = dy - gamma * yl
    s2 = np.sum(resid * resid) / max(len(dy) - 1, 1)
    se = np.sqrt(s2 / np.maximum(np.sum(yl * yl), 1e-12))
    return gamma / se


def _make_mcar(T=200, N=10, mr=0.1, seed=42):
    rng = np.random.default_rng(seed)
    cov = np.eye(N) * 0.5 + 0.5
    data = rng.multivariate_normal(np.zeros(N), cov, size=T)
    data[rng.random((T, N)) < mr] = np.nan
    return data


def _make_mar(T=200, N=10, seed=42):
    rng = np.random.default_rng(seed)
    cov = np.eye(N) * 0.5 + 0.5
    data = rng.multivariate_normal(np.zeros(N), cov, size=T)
    prob = 1.0 / (1.0 + np.exp(-data[:, 0]))
    data[rng.random(T) < prob, 1] = np.nan
    return data


def _little_pvalue(data):
    res = MissingTypeDiagnoser()._little_mcar_test(data)
    return res['p_value']


def test_t036_1_df_tau_mu_matches_ols_with_intercept():
    arr = _ar1_panel(200, 10, 0.8, seed=11)
    tau = StatisticalClassifier._compute_panel_df_tau(arr, demean=True)
    ref = np.array([_df_tau_mu_reference(arr[:, j]) for j in range(arr.shape[1])])
    assert np.allclose(tau, ref, rtol=1e-10, atol=1e-10)


def test_t036_2_df_critical_values():
    crit = StatisticalClassifier._df_critical_value(231, 0.05)
    assert abs(crit - (-2.8741)) < 0.005
    assert StatisticalClassifier._df_critical_value(
        231, 0.05, intercept=False) == -1.95


def test_t036_3_df_size_random_walk():
    crit = StatisticalClassifier._df_critical_value(231, 0.05)
    rej = 0.0
    for r in range(100):
        arr = _random_walk(231, 100, seed=1000 + r)
        tau = StatisticalClassifier._compute_panel_df_tau(arr, demean=True)
        rej += np.mean(tau < crit)
    assert rej / 100 <= 0.10, f"DF size {rej / 100:.3f}"


def test_t036_4_df_zero_mean_branch_unchanged():
    arr = _ar1_panel(200, 10, 0.5, seed=12)
    tau = StatisticalClassifier._compute_panel_df_tau(arr, demean=False)
    ref = np.array([_df_tau_zero_mean_reference(arr[:, j])
                    for j in range(arr.shape[1])])
    assert np.allclose(tau, ref, rtol=1e-10, atol=1e-10)


def test_t036_5_vr_m_correction_unbiased():
    vr_mean = 0.0
    for r in range(100):
        rng = np.random.default_rng(2000 + r)
        arr = rng.standard_normal((231, 500))
        vr, _, _ = StatisticalClassifier._panel_variance_ratio(arr, 5)
        vr_mean += np.mean(vr)
    vr_mean /= 100
    assert abs(vr_mean - 1.0) < 0.01, f"mean VR {vr_mean:.4f}"


def test_t036_6_vr_z2_size_heteroskedastic():
    rej = 0.0
    reps = 300
    for r in range(reps):
        rng = np.random.default_rng(3000 + r)
        eps = rng.standard_normal((231, 500))
        sigma = np.ones(231)
        sigma[:115] = 0.5
        sigma[115:] = 2.0
        arr = eps * sigma[:, None]
        _, _, z2 = StatisticalClassifier._panel_variance_ratio(arr, 5)
        p = 2 * stats.norm.cdf(-np.abs(z2))
        rej += np.mean(p < 0.05)
    assert rej / reps <= 0.08, f"VR z2 size {rej / reps:.3f}"


def test_t036_7_vr_null_label():
    doc = StatisticalClassifier.__doc__ or ''
    assert 'uncorrelated' in doc
    assert 'RW?' not in doc


def test_t036_8_little_mcar_size():
    rej = 0
    reps = 60
    for r in range(reps):
        p = _little_pvalue(_make_mcar(seed=4000 + r))
        if np.isfinite(p) and p < 0.05:
            rej += 1
    assert rej / reps <= 0.15, f"Little MCAR size {rej / reps:.3f}"


def test_t036_9_little_df_all_patterns():
    data = _make_mcar(seed=42)
    patterns = MissingTypeDiagnoser._group_by_missingness(data)
    # 固定 seed=42 下无奇异模式（Step 6 探针实测 n_singular=0），
    # 故 df == Σ_j p_j − p 严格成立；若出现奇异模式则两侧同时删除。
    manual_df = sum(int((~np.array(m)).sum()) for m in patterns) - data.shape[1]
    res = MissingTypeDiagnoser()._little_mcar_test(data)
    assert manual_df > 100
    assert res['df'] == manual_df
    assert res['patterns'] == len(patterns)


def test_t036_10_little_exact_em_covariance():
    data = _make_mcar(T=1000, N=10, mr=0.1, seed=43)
    _, sigma = MissingTypeDiagnoser()._em_estimate(data)
    assert np.mean(np.diag(sigma)) > 0.98


def test_t036_11_little_singular_pattern_dropped_both():
    # Σ_g 是全局 Σ̂ 的观测列子矩阵（非组内样本协方差）：
    # n_g < p_j 不会奇异；奇异需 Σ̂ 本身退化（Step 6 探针 V-1 实测：
    # 原构造「前 2 行缺第 3 列」p=0.4989 / df=3 / n_singular=0，不可达）。
    # 构造：位相同共线列（col2 == col1，浮点精确奇异）+ 前 2 行缺第 4 列
    # （引入缺失、产生 2 个模式；两模式的 Σ_g 均奇异 → d²/df 同删）。
    rng = np.random.default_rng(44)
    data = rng.standard_normal((20, 4))
    data[:, 2] = data[:, 1]
    data[:2, 3] = np.nan
    res = MissingTypeDiagnoser()._little_mcar_test(data)
    assert np.isnan(res['p_value'])
    assert res['df'] == 0


def test_t036_12_checker_no_pseudo_p():
    rng = np.random.default_rng(45)
    df = pd.DataFrame(rng.standard_normal((100, 1)), columns=['S0'])
    df.iloc[:30, 0] = np.nan
    res = MissingnessMechanismChecker().diagnose(df)
    assert np.isnan(res['little_mcar_pvalue'])
    assert res.get('little_mcar_status') == 'not_testable'
    assert res['missingness_mechanism'] != 'MCAR'


def test_t036_13_existing_compatibility():
    # E3_T01: 60x80, 10% MCAR, seed 42 -> MCAR
    rng = np.random.default_rng(42)
    data = rng.standard_normal((60, 80))
    mask = rng.random(data.shape) < 0.1
    res = MissingnessMechanismChecker().diagnose(pd.DataFrame(data).mask(mask))
    assert res['missingness_mechanism'] == 'MCAR'

    # fix_p0_little_mcar seed42: MCAR p>0.01, MAR p<0.01 (RandomState contract)
    rng = np.random.RandomState(42)
    mcar = rng.multivariate_normal(np.zeros(10), np.eye(10) * 0.5 + 0.5, size=200)
    mcar[rng.rand(200, 10) < 0.1] = np.nan
    assert _little_pvalue(mcar) > 0.01

    rng = np.random.RandomState(42)
    mar = rng.multivariate_normal(np.zeros(10), np.eye(10) * 0.5 + 0.5, size=200)
    prob = 1.0 / (1.0 + np.exp(-mar[:, 0]))
    mar[rng.rand(200) < prob, 1] = np.nan
    assert _little_pvalue(mar) < 0.01

    # step7 static / dynamic
    arr = _ar1_panel(200, 50, 0.95, seed=46)
    arr[0] *= 2.0
    assert StatisticalClassifier(alpha=0.05, vr_q=5).classify(
        pd.DataFrame(arr)) in ('static', 'mixed')
    rng = np.random.default_rng(47)
    assert StatisticalClassifier(alpha=0.05, vr_q=5).classify(
        pd.DataFrame(rng.standard_normal((200, 50)))) in ('dynamic', 'mixed')


def test_t036_16_single_pattern_missing_not_pseudo_mcar():
    # 全部行缺同一列组: patterns=1 且 n_missing>0 -> 不走 p=1 早退;
    # df = 3 - 4 < 1 -> p=NaN / df=0 / is_mcar=False (DESIGN D7 步骤④).
    # 旧码 len(patterns)<2 早退返回 p=1.0 / is_mcar=True (伪 MCAR, Step 8 实测红).
    rng = np.random.default_rng(1)
    data = rng.standard_normal((20, 4))
    data[:, 3] = np.nan
    res = MissingTypeDiagnoser()._little_mcar_test(data)
    assert np.isnan(res['p_value'])
    assert res['df'] == 0
    assert res['patterns'] == 1
    assert res['is_mcar'] is False
```

> **测试预算**：T036-3 ~1 s；T036-5 ~3 s；T036-6 ~15-20 s；T036-8 ~10-20 s；T036-10 ~1 s；其余 <1 s。若 T036-6/T036-8 超时，降 reps 并保留标定脚本承载 J2（§9.1 P3-3）。

---

## 5. 标定与快照脚本

### 5.1 `scripts/p036_size_calibration.py`（J2 证据）

- **DF**：T ∈ {120, 231, 500}，N=200，reps=500；ρ=1.0（size）、ρ=0.98/0.95（power）；记录拒绝率 + 二项 95% CI。
- **VR**：T ∈ {120, 231, 500}，N=500，reps=500；DGP = iid / 两段方差 / 正弦方差；记录 `mean VR`、`z1 size`、`z2 size`。
- **Little**：T=200,N=10, MCAR 10%/25%，reps=200/200；记录 size、NaN 次数、`mean df`、`mean diag(Σ̂)`；MAR power reps=200。
- 输出：`out/p036_size_calibration.json` + `out/p036_size_calibration.md`（表格 + CI + J2 判定）。
- **只读**：不写生产工件；脚本可被 Step 9 重复运行。

### 5.2 `scripts/p036_classifier_snapshot.py`（before/after）

- **面板**：random walk（T=231,N=60）、AR(1)=0.95、AR(1)=0.5、白噪声、AR(1)=−0.3、异方差白噪声、常数。
- **字段**：`label`、`n_static/n_dynamic/n_mixed`、`mean_vr`、`z1_reject_count`、`z2_reject_count`、`df_tau_median`、`df_crit`、`df_reject_rate`。
- **模式**：`--mode before|after --output out/p036_classifier_{before,after}.json`；`--compare` → `out/p036_classifier_diff.md`。
- **时序**：before 在 v3.11.6 代码上跑；after 在 v3.11.7 上跑；只读，不改生产。
- **真实面板**：可选（`E:\Ashare_data` 可用时）；不用于选择 q / alpha / 临界值。

---

## 6. INV 映射

| INV | 落点 | 验证 |
|-----|------|------|
| INV-1 DF 对象 | §3.1 `demean=True` 显式截距；`demean=False` 零均值 | T036-1 / T036-4 |
| INV-2 DF 临界值 | §3.2 `_DF_TAU_MU_COEF` / `_DF_TAU_COEF` | T036-2 |
| INV-3 DF size | §3.1 + §3.2 | T036-3（≤10% 守卫）；§5.1（≤7%，500 reps） |
| INV-4 VR 点估计 | §3.3 `var1` 1/(T−1)、`var_q` 1/m | T036-5 |
| INV-5 VR 推断 | §3.3 z2；`classify` 用 z2 | T036-6（≤8% 守卫）；§5.1 |
| INV-6 VR 文案 | §3.3 类表 / 规则表 | T036-7 |
| INV-7 Little EM | §3.4 条件协方差 + MLE | T036-10 |
| INV-8 Little df | §3.5 全模式 / df=Σp_j−p | T036-9 |
| INV-9 Little 奇异 | §3.5 d²/df 同删 | T036-11 |
| INV-10 checker 语义 | §3.6 `None` + status | T036-12 |
| INV-11 契约 | §3.3 `classify` 词表；§3.5 5 键；§3.6 +1 键 | T036-7 / T036-9 / T036-12 |
| INV-12 依赖 / 版本 | §7 六锚点；零新 import | T036-14 / T036-15（机械） |

---

## 7. 版本 3.11.6 → 3.11.7（6 锚点）+ CHANGELOG 草稿

| 锚点 | 文件:行 | 改前 | 改后 |
|------|---------|------|------|
| 包版本 | `__init__.py:58` | `3.11.6` | `3.11.7` |
| 配置默认 | `config_v2.py:371` | `3.11.6` | `3.11.7` |
| 报告版本 | `reporting.py:40` | `3.11.6` | `3.11.7` |
| 构建版本 | `pyproject.toml:7` | `3.11.6` | `3.11.7` |
| 版本测试 | `tests/test_fix3_version_unification.py:34` | `3.11.6` | `3.11.7` |
| 手工验证 | `tests/test_backtest/verify_fix3_manual.py:21` | `3.11.6` | `3.11.7` |

**CHANGELOG 草稿**：

```markdown
## v3.11.7 — 统计口径三缺陷修复：DF τ_μ / VR m+z2 / Little 精确 EM（P-036）(已实施, 2026-12-02)

### 概览
承接 REVIEW_V3.3.0_STRICT §2.1 / §3.3 / §2.4。① DF：生产路径改为显式含截距 τ_μ，
临界值用 MacKinnon (2010) 响应面；删除「去均值 + 无截距 −1.95」错配。② VR：补
Lo-MacKinlay m 无偏修正 + 异方差稳健 z2，`classify` 用 z2；H0 统一为
"levels uncorrelated (VR=1)"。③ Little：EM 改为精确 EM（条件协方差 + MLE）；
覆盖全部模式（含 singleton）、df=Σp_j−p、奇异模式 d²/df 同删、Σ̃=nΣ̂/(n−1)。
④ checker：删除缺失率启发式回退；不可检验时 NaN + `little_mcar_status`。

### 变更
- `modules/statistical_classifier/__init__.py`：`_compute_panel_df_tau` 显式截距；
  `_df_critical_value` MacKinnon 2010 + `intercept` 分支；新增
  `_panel_variance_ratio`（m + z1 + z2）；`classify` 用 z2；H0 文案。
- `modules/factor_imputer/core/missing_diagnoser.py`：`_em_estimate` 精确 EM；
  `_little_mcar_test` 全模式 / df / 奇异一致 / NaN 契约。
- `modules/endogeneity_check/core/missingness_checker.py`：删除伪 p 回退；
  `little_mcar_status`；docstring。
- 新增 `tests/test_p036_statistical_caliber.py`（T036-1~13）。
- 新增 `scripts/p036_size_calibration.py` / `scripts/p036_classifier_snapshot.py`。
- 包版本 3.11.6 → 3.11.7 落 6 锚点 + 本条目。

### 行为影响
- DF：随机游走面板不再过度拒绝（size ~31% → ~5%）；`StatisticalClassifier` 标签
  分布可能变化（随机游走更趋 mixed）。
- VR：异方差下面板 z1 size 12%-15% → z2 ~5%；mean VR 偏差 −1.8% → ~0；
  标签可能变化。
- Little：MCAR size 36% → ~6%；df 由「删 singleton」改为 Σp_j−p；`missing_type`
  / `recommendations` 可能随 p 修正翻转（合成 E3_T01/E3_T03 探针不翻转）。
- checker：N<2 / 不可检验不再返回伪 p；`little_mcar_pvalue=NaN` +
  `little_mcar_status='not_testable'`；mechanism 默认 MAR（prior 0.3）。
- 无新增词表；checker +1 状态键（`little_mcar_status`）；零新增运行时依赖。
```

---

## 8. 台账与证据

- Step 9 产出：`out/p036_size_calibration.json/.md`、`out/p036_classifier_before.json`、`out/p036_classifier_after.json`、`out/p036_classifier_diff.md`。
- PROGRESS P-036 行：补 IMPLEMENTATION 链接、Step 9 读数、版本 3.11.7、全量回归数。
- CHECKLIST（Step 7）预留：T036-1~13 逐项 DoD、J1-J6 证据出口、E-TODO（U-7 性能）映射。

---

## 9. 自查与 Step 6 复核

### 9.1 Step 5 自查

- **结论**：PASS_WITH_NOTES（0×P1 / 0×P2；5×P3 已处置 / 披露）。
- **P3-1**：`_df_critical_value` 用面板 T 而非逐列 `n_eff`；DESIGN D2 已披露 <1e-3；实现不改签名。
- **P3-2**：`demean` 参数名不再字面（现为「含截距」开关）；docstring + T036-1/T036-4 已覆盖。
- **P3-3**：T036-6（300×500×300 reps）与 T036-8（60 reps 精确 EM）运行时偏长；§4 测试预算 + §5.1 标定脚本承载精确 J2。
- **P3-4**：`little_mcar_status` 为新增键；§3.6 / §6 INV-11 / T036-12 已覆盖；`threat_assessor` 不读该键（Step 4 已核）。
- **P3-5**：精确 EM 大 N 性能；U-7 开放；Step 9 测 T=60,N=80（Step 3 探针 1.01 s）与 T=200,N=10。

### 9.2 Step 6 异构复核记录（2026-12-02，换模型 pass：GLM 独立基座对 DeepSeek 撰写的 v1.0）

- **结论**：**PASS_WITH_FIXES**（0×P1 / **1×P2** / 4×P3，全部就地修复 → 升 v1.1 verified）。
- **复核方式**：① 代码锚点 grep 重定位（三模块 12 锚点全命中：`missing_diagnoser` L343/L355/L362/L382/L387/L389/L421；`missingness_checker` L14/L107/L121；`statistical_classifier` L2-L4/L65/L69）；② **T036 断言机械预验证**——`out/p036_step6_probe.py` 以独立实现模拟「IMPL 骨架落地后的新代码语义」，实测 T036-1/9/11/12 断言可达性；③ 骨架 vs DESIGN D1-D8 逐条对照；④ 版本 6 锚点（Step 5 已 grep 全在位 `3.11.6`）与 CHANGELOG 草稿核对；⑤ import / 依赖核查（`Optional` 已在 checker L14；`Tuple` 需新增且 §3.3 要点已注明）。
- **机械读数**（[out/p036_step6_probe.json](../../out/p036_step6_probe.json)）：

| 项 | 结果 |
|----|------|
| T036-1 | IMPL demean=True 骨架（valid-pair）vs 逐列 lstsq 参考：max diff **5.3e-15**，allclose(1e-10) ✓ |
| T036-9 | seed42 MCAR：manual_df **462 == impl_df 462**，n_singular=0，>100 ✓ |
| T036-11 原构造（前 2 行缺第 3 列） | p=0.4989 / df=3 / **n_singular=0 → 断言不可达**（V-1） |
| T036-11 共线构造（col2=col1 + 前 2 行缺第 4 列） | p=NaN / df=0 / **n_singular=2 → 可达**（V-1 修复采用） |
| T036-11 全 NaN 列备选 | p=0.3149 / df=1 → 不可达（Σ_g 不含全 NaN 列的零行，排除该备选） |
| T036-12 | N=1 → p=NaN / df=0 / patterns=0 ✓ 分支①可达 |
| 内嵌测试代码 | 修改后重编译 224 行 py_compile ✓ |

- **发现清单（1×P2 + 4×P3，全部就地修复）**：

| ID | 级别 | 位置 | 缺陷 | 处置 |
|----|------|------|------|------|
| V-1 | **P2** | §4 T036-11 | 构造不可达：原数据意图触发「奇异 Σ_g」，但 Σ_g 是全局 Σ̂ 的观测列子矩阵而非组内样本协方差——n_g(=2)<p_j(=3) 不致奇异；实测 p=0.4989 / df=3，断言 `isnan(p) & df==0` 在新代码上必然失败，将阻塞 Step 9 红转绿（旧代码该构造：奇异 d² 跳过但 df 累加 → df=3 / p=1.0，同样红） | 已修：重写构造为「位相同共线列（col2=col1，浮点精确奇异）+ 前 2 行缺第 4 列（产生 2 个模式；两模式 Σ_g 均奇异）」；实测 p=NaN / df=0 / n_singular=2 可达；旧代码 df=3 / p=1 红、新代码绿，红→绿路径成立；测试内注明 Σ_g 奇异机理 |
| V-2 | P3 | §4 T036-9 | 缺「无奇异模式」前提注（Step 4 §9.5 已要求） | 已修：测试内注明固定 seed 实测 n_singular=0；奇异出现时两侧同时删除 |
| V-3 | P3 | §3.5 | after 骨架用 `chi2.sf` 而 before 是 `1−chi2.cdf`，属未声明的隐式变更 | 已修：实现要点补第 7 条（sf 左尾更精确、避免大 d² 时 1−cdf 截断、数值等价） |
| V-4 | P3 | §3.4 | 收敛由 μ-only 收紧为 μ+Σ 双条件；Step 3 兼容性探针系 μ-only 实测，差异未声明 | 已修：实现要点补第 6 条（探针 μ-only 实测；收紧后 p 差异由 T036-13 + Step 9 全量兜底） |
| V-5 | P3 | §11 | 预算表缺 T036-5（100 reps × 231×500）行 | 已修：补「<30 s」行 |

- **未升级 / 维持原判的项**：T036-3/6/8 阈值（≤10% / ≤8% / ≤15%）依据 Step 1 探针读数与二项波动维持；`valid-pair` 均值与 DESIGN D1 逐列 nanmean 在无缺失数据下数值等价（T036-1 实测 5.3e-15）、有缺失时 valid-pair 更严谨，维持 IMPL 细化；`classify` 早退 / majority vote / `_group_by_missingness` / `_calculate_mechanism_score` 零改动维持；CHANGELOG 草稿与 6 锚点核对一致维持。
- **Step 7 输入**：CHECKLIST 立项时 T036-11 按 V-1 修复后构造写 DoD（断言 = NaN + df==0，旧码红 p=1.0/df=3）；E-TODO 预登记 U-7（精确 EM 大 N 性能）与「T036-6/T036-8 超时降 reps、精确 J2 由标定脚本承载」处置路径。
- **Step 8 注记（2026-12-02，异构 pass：GLM-5.3-Flash 复核 DeepSeek 撰写的四文档）**：一致性复核 PASS_WITH_FIXES——① §4 增 `test_t036_16_single_pattern_missing_not_pseudo_mcar`（单模式含缺失 → p=NaN / df=0 / patterns=1 / is_mcar=False；旧码同构造实测 p=1.0 / is_mcar=True 伪 MCAR 红）+ 前导 pytest 计数 13→14；② §3.3 VR helper 骨架 docstring 补 DESIGN §4.4 的 NaN-policy 行（V-3 合并形态同步）；③ 其余锚点零漂移；详见 CHECKLIST §1.6。

### 9.3 Step 9 实施记录（2026-12-02）

- **红基线**：`tests/test_p036_statistical_caliber.py` 首跑 **12 failed / 2 passed**（T036-4/13 守护绿；旧码读数 T036-8 size 0.183 / T036-9 df 194 vs 462 / T036-10 diag 0.9546 / T036-11 p=1.0 / T036-12 p=0.4 / T036-16 p=1.0），红集合与 Step 8 预测完全一致。
- **绿**：同一文件 **14 passed**（10.53 s）；既有 `test_fix_p0_df_tau` 7 + `test_step7_statistical_classifier` 4 + `test_fix_p0_little_mcar` 10 + `test_endogeneity_check` 36 = **57 passed**。
- **标定（J2）**：`out/p036_size_calibration.{json,md}`（112.91 s）——DF size **4.95% / 5.08% / 5.14%**（T=120/231/500，500 reps）；VR z2 **4.99%–5.57%** vs z1 **12.77%–13.93%**；Little MCAR **2.5% / 0%**，MAR power 100%；全部 ≤7% PASS。
- **快照**：`out/p036_classifier_{before,after}.json` + `_diff.md`（7 面板）——随机游走 DF 拒绝率 **23.3% → 6.7%**；AR(1)=0.95 **90.0% → 26.7%**；常数面板 VR 伪拒绝 **60 → 0**（vr=1/z=0），标签 static→mixed（设计预期：DF 常数 τ=0 不拒绝单位根）。
- **性能**：P-1 **3.112 ms** / P-2 **1.68 s** / P-3 **0.996 s** / P-4 **0.035 s** / P-5 **5.92 s** / P-6 **1.67 s**，全部预算内。
- **版本**：**3.11.7** 六锚点 + CHANGELOG v3.11.7；版本测试 **9 passed**；旧 `3.11.6` 0 残留。
- **Step 9 文档勘误（P3）**：T036-11 构造描述原写「全 NaN 第 4 列」，实际构造为「col2=col1 位相同线 + 前 2 行缺第 4 列」（奇异来自共线列，非零行/列）；已在 §4 / §9.2、DESIGN §10.3、CHECKLIST F-10 同步更正，测试注释亦写明。
- **全量回归**：**2353 passed / 36 skipped / 0 failed**（968.88 s；`out/p036_full_regression.log`；基线 2339 + 14）。

---

## 10. 风险与回退

| 风险 | 缓解 |
|------|------|
| DF 标签分布变化 | 合成快照 + CHANGELOG；`StatisticalClassifier` 不在生产路由（F-15） |
| VR z2 改变 `vr_rejects` | 快照 + CHANGELOG；可回退 D-VR2（仅标签）并登记 U-2 |
| Little 精确 EM 改变 p / 既有测试 | Step 3 探针：MCAR seed42 p=0.94、E3_T01 p=1.0、E3_T03 p=1.0；T036-13 守护 |
| `little_mcar_status` 新键 | 加法键；threat_assessor 不读；T036-12 |
| `demean` 语义变化 | docstring + T036-1/T036-4 |
| 精确 EM 大 N 性能 | U-7；Step 9 实测；必要时限制模式 / 迭代，不牺牲 J2 |
| 小 df χ² 近似 | docstring 披露；不加任意阈值 |
| 测试超时 | T036-6/T036-8 降 reps；精确 J2 由 §5.1 承载 |

---

## 11. 性能预算

| 项 | 预算 | 依据 |
|----|------|------|
| `classify`（T=231,N=100） | <10 ms | 现行 <5 ms；z2 为 4 次向量化运算，O(q·T·N) |
| T036-5 单测（100 reps × 231×500） | <30 s | 向量化；Step 1 探针同规模实测 |
| `_little_mcar_test`（T=60,N=80，10% MCAR） | <2 s | Step 3 探针精确 EM 1.01 s（现行 0.9 s） |
| `_little_mcar_test`（T=200,N=10） | <0.5 s | 精确 EM 100 次内收敛；Step 9 实测 |
| T036-6 单测（300×500×300 reps） | <60 s | 向量化；超时降 reps 由标定脚本承载 |
| T036-8 单测（60 reps × 精确 EM） | <90 s | 单次 ~0.5-1.5 s；超时降 reps |
| 新增运行时依赖 | 0 | numpy / pandas / scipy 既有 |

---

**Review 签字**: _________ 日期: _________
