"""Layer 3: Factor Health Diagnosis — Premium Estimation + Chow Breakpoint + Multi-State

Architecture:
  Layer 2 (existing): StatisticalClassifier → raw return type (static/dynamic/mixed)
  Layer 3 (new):      FactorHealthDiagnoser → premium health (ES/TD/ES+TD/stable/suspect)

Combined diagnosis = return_type × premium_health → actionable governance label

Academic foundations:
  - Premium estimation: Fama-MacBeth (1973) cross-sectional β_t + Epanechnikov kernel
    smoothing (Nadaraya-Watson local-constant nonparametric regression).
    历史命名 "LGMM" 仅为内部代号，**不是**混合模型，也非同行评审术语（P-038 降级描述）。
  - Breakpoint detection: Chow (1960) F-test grid-search on raw β_t
    (simplified Bai-Perron 1998; CUSUM was tested but abandoned due to F-stat inflation
    on kernel-smoothed data — see DESIGN_DISCUSSION_V3.3.0 §3.3)
  - Self-similarity: H≈1.14 premium process — **[自引]** 内部未发表 working paper，
    非同行评审结论，外部不可验证。
  - Multi-state: AMH (Lo 2004) 仅提供市场状态持续性的框架性灵感，**不定义**
    ES/TD 状态或阈值；ES/TD/IV/EL taxonomy 为 **[自引]** 内部分类法，无外部学术出处。

Design constraints:
  - Per-period cross-sectional regression O(T×N), vectorized per period
  - Kernel smoothing: O(T²) but T≤500 for typical factor history
  - Breakpoint: O(T) grid search, single F-test per candidate split
"""
import numpy as np
import pandas as pd
from scipy.stats import norm
from scipy import stats
from typing import Any, Dict, Tuple, Optional


# ---- P-032 (v3.11.4): premium health 口径常量 (D5) ----
FM_T_STABLE = 2.0          # 单检验双侧 5% (≈1.96) 的可读整数化阈值
FM_T_INSIGNIFICANT = 1.0   # 描述性缓冲: |t| 低于此值视为不显著
SIGN_NONPOSITIVE_MAX = 0.25  # D2 符号门阈值 (E4 预注册, 不得看标签后调整)
SIGN_FLIP_MAX = 0.30         # D2 符号门阈值 (E4 预注册)


def _nw1994_lag(n: int) -> int:
    """Newey & West (1994) automatic Bartlett lag: floor(4*(n/100)^(2/9))."""
    n = max(int(n), 1)
    return max(1, int(4.0 * (n / 100.0) ** (2.0 / 9.0)))


def _premium_sign_stats(beta: np.ndarray) -> Dict[str, object]:
    """Premium 符号统计 (P-032 D2)。

    sign_flip_rate 只在两端均非零的相邻对上统计, 避免精确零值双计;
    零值风险由 nonpositive_share 捕获。
    """
    arr = np.asarray(beta, dtype=float).ravel()
    arr = arr[np.isfinite(arr)]
    n = int(arr.size)
    if n == 0:
        return {'sign_anchor': 1, 'sign_flip_rate': None,
                'nonpositive_share': None, 'sign_unstable': False,
                'n_valid': 0}
    anchor = 1 if float(np.median(arr)) >= 0.0 else -1
    y = anchor * arr
    nonpositive_share = float(np.mean(y <= 0.0))
    if n >= 2:
        s = np.sign(arr)
        pair = (s[:-1] != 0) & (s[1:] != 0)
        denom = int(pair.sum())
        flips = int(np.sum((s[:-1] != s[1:]) & pair))
        flip_rate = float(flips / denom) if denom else 0.0
    else:
        flip_rate = 0.0
    unstable = bool(nonpositive_share > SIGN_NONPOSITIVE_MAX
                    or flip_rate > SIGN_FLIP_MAX)
    return {'sign_anchor': anchor, 'sign_flip_rate': flip_rate,
            'nonpositive_share': nonpositive_share,
            'sign_unstable': unstable, 'n_valid': n}


class PremiumEstimator:
    """Fama-MacBeth + Epanechnikov kernel estimator of time-varying cross-sectional premium.

    Step 1: For each t, cross-sectional regression: r_{i,t} = α_t + β_t × factor_{i,t-1} + ε_{i,t}
    Step 2: Kernel smooth β_t → λ̂_t = Σ K_h(t-s) × β_s / Σ K_h(t-s)

    Parameters
    ----------
    bandwidth : int
        Epanechnikov kernel half-width in periods. Default 24 (≈2 years monthly).
    min_stocks : int
        Minimum cross-section size. Default 30.
    """

    def __init__(self, bandwidth: int = 24, min_stocks: int = 30):
        self.bandwidth = bandwidth
        self.min_stocks = min_stocks

    def estimate(self, factor: pd.DataFrame, forward_returns: pd.DataFrame) -> np.ndarray:
        """Estimate λ̂(t) — time-varying cross-sectional premium.

        Returns both lambda_hat (kernel-smoothed) and beta_raw (unsmoothed β_t).
        """
        common_idx = factor.index.intersection(forward_returns.index)
        common_cols = factor.columns.intersection(forward_returns.columns)
        factor_aligned = factor.loc[common_idx, common_cols]
        ret_aligned = forward_returns.loc[common_idx, common_cols]

        F = factor_aligned.values
        R = ret_aligned.values

        beta_t = self._cross_sectional_betas(F, R)
        self._beta_raw = beta_t.copy()
        return self._smooth_betas(beta_t)

    def estimate_with_errors(
        self, factor: pd.DataFrame, forward_returns: pd.DataFrame,
        alpha: float = 0.05, max_lag: Optional[int] = None,
    ) -> Dict:
        """Estimate λ̂(t) with Newey-West HAC standard errors.

        逐期: SE(λ̂_t) ≈ sqrt(Ω_t · Σ_s w_s²), Ω_t 为窗口内残差
        u_s = β_s − λ̂_s 的 HAC 长期方差 (局部常数核近似).
        均值: SE(λ̄) = sqrt(Ω_β / T_valid).
        有效点 <3 或 Ω<0 → 对应 SE=NaN; 零方差序列 SE=0.

        Returns
        -------
        dict with keys:
            lambda_hat / lambda_se / lambda_ci_low / lambda_ci_high : ndarray (T,)
            beta_t / beta_se : ndarray (T,)
            premium_mean / premium_mean_se / premium_mean_ci_low /
            premium_mean_ci_high : float
            n_periods / n_valid / hac_lag : int (hac_lag 为全局/均值带宽)
            alpha : float
        """
        common_idx = factor.index.intersection(forward_returns.index)
        common_cols = factor.columns.intersection(forward_returns.columns)
        F = factor.loc[common_idx, common_cols].values
        R = forward_returns.loc[common_idx, common_cols].values

        beta_t, beta_se = self._cross_sectional_betas_and_se(F, R)
        self._beta_raw = beta_t.copy()
        lambda_hat = self._smooth_betas(beta_t)

        T = len(beta_t)
        z = float(norm.ppf(1.0 - alpha / 2.0))

        valid_beta = np.isfinite(beta_t)
        n_valid = int(valid_beta.sum())
        if max_lag is not None:
            q_global = max(1, int(max_lag))
        else:
            q_global = _nw1994_lag(n_valid)

        lambda_se = np.full(T, np.nan)
        h = self.bandwidth
        for t in range(T):
            if not np.isfinite(lambda_hat[t]):
                continue
            lo = max(0, t - h)
            hi = min(T, t + h + 1)
            beta_win = beta_t[lo:hi]
            lam_win = lambda_hat[lo:hi]
            valid = np.isfinite(beta_win) & np.isfinite(lam_win)
            n_win = int(valid.sum())
            if n_win < 3:
                continue
            dist = np.abs(np.arange(lo, hi) - t) / h
            weights = self._epanechnikov(dist)[valid]
            # v3.4.12 复审修正 F1: 与 np.average 的实际归一化一致 (设计口径 sum=1).
            # 窗口含 NaN β 时, 未再归一化的 Σw² 会把 SE 低估 ×W_v.
            weights = weights / weights.sum()
            resid = beta_win[valid] - lam_win[valid]
            q_local = q_global if max_lag is not None else max(
                1, int(4 * (n_win / 100) ** (2 / 9))
            )
            omega = self._hac_long_run_variance(resid, q_local)
            if np.isfinite(omega) and omega >= 0:
                lambda_se[t] = np.sqrt(omega * float(np.sum(weights ** 2)))

        if n_valid >= 3:
            beta_valid = beta_t[valid_beta]
            premium_mean = float(np.mean(beta_valid))
            omega_beta = self._hac_long_run_variance(beta_valid, q_global)
            premium_mean_se = (
                float(np.sqrt(omega_beta / n_valid))
                if np.isfinite(omega_beta) and omega_beta >= 0 else np.nan
            )
        else:
            premium_mean = np.nan
            premium_mean_se = np.nan

        return {
            'lambda_hat': lambda_hat,
            'lambda_se': lambda_se,
            'lambda_ci_low': lambda_hat - z * lambda_se,
            'lambda_ci_high': lambda_hat + z * lambda_se,
            'beta_t': beta_t,
            'beta_se': beta_se,
            'premium_mean': premium_mean,
            'premium_mean_se': premium_mean_se,
            'premium_mean_ci_low': premium_mean - z * premium_mean_se,
            'premium_mean_ci_high': premium_mean + z * premium_mean_se,
            'n_periods': T,
            'n_valid': n_valid,
            'hac_lag': int(q_global),
            'alpha': float(alpha),
        }

    def _smooth_betas(self, beta_t: np.ndarray) -> np.ndarray:
        """Epanechnikov kernel smoothing of β_t → λ̂(t)."""
        T = len(beta_t)
        lambda_hat = np.full(T, np.nan)
        h = self.bandwidth
        for t in range(T):
            lo = max(0, t - h)
            hi = min(T, t + h + 1)
            valid = ~np.isnan(beta_t[lo:hi])
            if valid.sum() < 3:
                continue
            dist = np.abs(np.arange(lo, hi) - t) / h
            weights = self._epanechnikov(dist)
            weights = weights[valid]
            lambda_hat[t] = np.average(beta_t[lo:hi][valid], weights=weights)

        return lambda_hat

    def _cross_sectional_betas(self, F: np.ndarray, R: np.ndarray) -> np.ndarray:
        """Vectorized cross-sectional regression per period (slope only)."""
        return self._cross_sectional_betas_and_se(F, R)[0]

    def _cross_sectional_betas_and_se(
        self, F: np.ndarray, R: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Vectorized cross-sectional regression per period.
        
        Model: r_t = α + β_t × f_{t-1} + ε
        β_t = Cov(r, f) / Var(f) (single-factor OLS slope)
        """
        T, N = F.shape
        beta_t = np.full(T, np.nan)
        beta_se = np.full(T, np.nan)

        for t in range(T):
            f = F[t]   # (N,) factor values
            r = R[t]   # (N,) returns
            valid = ~np.isnan(f) & ~np.isnan(r)
            n_valid = valid.sum()
            if n_valid < self.min_stocks:
                continue

            f_valid = f[valid]
            r_valid = r[valid]

            f_demean = f_valid - np.mean(f_valid)
            r_demean = r_valid - np.mean(r_valid)
            var_f = np.dot(f_demean, f_demean)
            if var_f < 1e-12:
                continue

            beta = np.dot(f_demean, r_demean) / var_f
            resid = r_demean - beta * f_demean
            # v3.4.12 复审修正 F2: max(...,1) 守卫 min_stocks<=2 的配置 (精确拟合 → SE=0)
            sigma2 = np.dot(resid, resid) / max(n_valid - 2, 1)

            beta_t[t] = beta
            beta_se[t] = np.sqrt(max(sigma2, 0.0) / var_f)

        return beta_t, beta_se

    @staticmethod
    def _hac_long_run_variance(x: np.ndarray, max_lag: int) -> float:
        """Newey & West (1987) long-run variance, Bartlett kernel.

        Ω = γ0 + 2 Σ_{l=1}^{q} (1 − l/(q+1)) γ_l, γ_l = (1/n) Σ x̃_t x̃_{t−l}

        注: 纯 NW(1987) 渐近形式, 不含 Stata `newey` 默认的 n/(n−k) 自由度修正
        (差异 O(k/n); 已由 scripts/verify_hac_stata.py 对拍确认仅此一约定差).
        """
        x = np.asarray(x, dtype=float)
        x = x[np.isfinite(x)]
        n = len(x)
        if n < 3:
            return np.nan
        q = max(0, min(int(max_lag), n - 1))
        x_demean = x - np.mean(x)
        omega = float(np.dot(x_demean, x_demean) / n)
        for lag in range(1, q + 1):
            weight = 1.0 - lag / (q + 1.0)
            gamma_l = float(np.dot(x_demean[lag:], x_demean[:-lag]) / n)
            omega += 2.0 * weight * gamma_l
        return omega

    @staticmethod
    def _epanechnikov(u: np.ndarray) -> np.ndarray:
        """Epanechnikov kernel: K(u) = 0.75 * (1 - u²) for |u| ≤ 1."""
        w = 0.75 * (1 - u ** 2)
        w = np.clip(w, 0, None)
        return w / np.maximum(w.sum(), 1e-12)


class BreakpointDetector:
    """Structural break detection via grid-search sup-F test.

    Algorithm:
      1. For each candidate split t ∈ [min_seg, T-min_seg]:
         F = (SSR_pooled - SSR_split) / (SSR_split / (T-2))
      2. sup-F ≡ max F over all candidate splits.
      3. sup-F > critical value → breakpoint detected.

    Critical values: Andrews (1993) asymptotic sup-F distribution.
    NOT pointwise F(1, T-2) — the latter inflates false positive rate.

    References:
      Andrews (1993), Econometrica, 61(4), 821-856.
      Bai & Perron (1998), Econometrica, 66(1), 47-78.

    Parameters
    ----------
    alpha : float
        Significance level. Default 0.05.
    min_segment : float
        Minimum segment length fraction. Default 0.15.
    sup_f_method : str
        'asymptotic' (Andrews 1993 Table 1, default) or 'bootstrap'.
        v3.5.3: 'bootstrap' 修正为 AR(1) sieve 残差自助 (原实现为 iid 高斯,
        未保留自相关, 与文档不符)。
    n_bootstrap : int
        Bootstrap iterations (only for method='bootstrap'); must be >= 50.
    random_state : int
        RNG seed for the bootstrap (only for method='bootstrap').
    """

    def __init__(
        self, alpha: float = 0.05, min_segment: float = 0.15,
        sup_f_method: str = 'asymptotic', n_bootstrap: int = 1000,
        random_state: int = 42,
    ):
        if sup_f_method not in ('asymptotic', 'bootstrap'):
            raise ValueError(
                "sup_f_method must be 'asymptotic' or 'bootstrap', "
                f"got {sup_f_method!r}"
            )
        if sup_f_method == 'bootstrap' and int(n_bootstrap) < 50:
            raise ValueError(
                "n_bootstrap must be >= 50 when sup_f_method='bootstrap', "
                f"got {n_bootstrap!r}"
            )
        self.alpha = alpha
        self.min_segment = min_segment
        self.sup_f_method = sup_f_method
        self.n_bootstrap = int(n_bootstrap)
        self.random_state = int(random_state)

    def detect(self, lambda_hat: np.ndarray) -> Dict:
        valid = ~np.isnan(lambda_hat)
        y = lambda_hat[valid]
        T = len(y)
        if T < 30:
            return self._no_breakpoint_result(T)

        min_seg = max(5, int(T * self.min_segment))
        y_mean = np.mean(y)
        ssr_full = np.sum((y - y_mean) ** 2)
        residuals = y - y_mean
        cusum = np.cumsum(residuals) / (np.std(y) * np.sqrt(T) + 1e-12)

        best_f, best_bp = 0.0, None

        for bp in range(min_seg, T - min_seg):
            y_pre, y_post = y[:bp], y[bp:]
            mp, mp2 = np.mean(y_pre), np.mean(y_post)
            ssr = np.sum((y_pre - mp) ** 2) + np.sum((y_post - mp2) ** 2)
            if ssr < 1e-12:
                continue
            f_val = (ssr_full - ssr) / (ssr / max(T - 2, 1))
            if f_val > best_f:
                best_f, best_bp = f_val, bp

        # Andrews (1993) sup-F critical value, NOT pointwise fdist.ppf
        # (v3.5.3: bootstrap 路径需要观测序列 y 估计 AR(1))
        f_crit = self._sup_f_critical_value(
            T, self.min_segment, self.alpha, y=y)
        has_bp = best_f > f_crit and best_bp is not None

        result = {
            'has_breakpoint': has_bp,
            'chow_max_stat': float(best_f),
            'critical': float(f_crit),
            'critical_method': self.sup_f_method,
            'cusum_path': cusum,
            'pre_mean': float('nan'),
            'post_mean': float('nan'),
        }

        if has_bp and best_bp is not None:
            valid_bp = np.where(valid)[0]
            result['breakpoint_idx'] = int(valid_bp[best_bp])
            result['pre_mean'] = float(np.mean(y[:best_bp]))
            result['post_mean'] = float(np.mean(y[best_bp:]))

        return result

    def _no_breakpoint_result(self, T: int) -> Dict:
        """有效点 <30 的退化结果: 不做 sup-F 网格搜索, 直接判无断点。

        T<30 时 `min_segment` 允许的候选切分过少, Andrews (1993) sup-F 渐近
        临界值不适用, 检验无意义; 返回与正常路径同构的 7 键结果 (cusum 全 NaN,
        不含 `breakpoint_idx`), 供 `diagnose` 与下游安全消费。

        注: v3.4.12 及之前该分支调用未定义的方法 → AttributeError (DEFECT-1),
        v3.4.13 补齐。
        """
        n = max(int(T), 0)
        return {
            'has_breakpoint': False,
            'chow_max_stat': 0.0,
            'critical': float('nan'),
            'critical_method': self.sup_f_method,
            'cusum_path': np.full(n, np.nan),
            'pre_mean': float('nan'),
            'post_mean': float('nan'),
        }

    # ── Bai-Perron 多断点 (v3.5.0, ADR-046) ──────────────────────────────

    def detect_multiple(self, lambda_hat: np.ndarray,
                        m_max: Optional[int] = None) -> Dict:
        """Bai-Perron 多断点: 全局最小 SSR + BIC/LWZ 选段数 (只读诊断)。

        模型与 `detect` 同族 (纯均值分段):
            y_t = μ_j + ε_t,  t ∈ (T_{j-1}, T_j],  j = 1..m+1

        估计: 动态规划求全局最小 SSR (Bai & Perron 1998, §3.2);
        选段数: BIC (Yao 1988) 主, LWZ (Liu-Wu-Zidek 1997; c0=0.1, δ0=0.1) 对照。

        Parameters
        ----------
        lambda_hat : np.ndarray
            待检测序列 (可含 NaN; NaN 会被剔除, 断点索引映射回原序列)。
        m_max : int, optional
            最大断点数。默认 5 (Bai & Perron 2003 常用上界)。实际生效上界为
            `min(m_max, T//h - 1)`, 以输出键 `m_max` 为准。

        Returns
        -------
        dict
            18 键: has_breakpoint / n_breaks / breakpoints / segment_means /
            segment_bounds / ssr / bic / lwz / best_bic_m / best_lwz_m /
            trimming / m_max / n_valid / n_nan / n_gaps / max_gap_run /
            breakpoints_gap_missing / gap_missing_at_bp (v3.5.2 新增后 5 键)。

        Notes
        -----
        - 与 `detect` 完全独立: 后者单断点网格搜索, 本方法不改其行为;
        - T<30 或 `(m_max+1)*h > T` 时返回退化结果 (不抛异常);
        - `has_breakpoint` 由 BIC 选定段数决定 (n_breaks > 0), 不做 sup-F
          临界值判定 — 未硬编码 Bai-Perron 临界值表, 见 ADR-046。
        """
        y_all = np.asarray(lambda_hat, dtype=float).ravel()
        valid = ~np.isnan(y_all)
        y = y_all[valid]
        T = int(len(y))
        m_max = 5 if m_max is None else max(int(m_max), 0)
        n_nan, n_gaps, max_gap_run = self._gap_runs(y_all)

        if T < 30:
            return self._multiple_no_breakpoint_result(
                T, m_max, n_nan=n_nan, n_gaps=n_gaps,
                max_gap_run=max_gap_run)

        h = max(5, int(T * self.min_segment))
        m_cap = min(m_max, T // h - 1)
        if m_cap < 0:
            return self._multiple_no_breakpoint_result(
                T, m_max, n_nan=n_nan, n_gaps=n_gaps,
                max_gap_run=max_gap_run)

        cs, cs2 = self._ssr_prefix(y)
        ssr_mat = self._build_ssr_matrix(cs, cs2, T, h)

        ssr_by_m: Dict[int, float] = {0: float(ssr_mat[0, T])}
        brk_by_m: Dict[int, list] = {0: []}
        for k in range(1, m_cap + 1):
            val, brks = self._dp_breaks(ssr_mat, T, h, k)
            ssr_by_m[k] = val
            brk_by_m[k] = brks

        flat = (not np.isfinite(ssr_by_m[0])) or ssr_by_m[0] < 1e-12
        if flat:
            bic = {k: float('nan') for k in ssr_by_m}
            lwz = {k: float('nan') for k in ssr_by_m}
            best_bic, best_lwz = 0, 0
        else:
            bic = {k: self._bic(v, T, k) for k, v in ssr_by_m.items()}
            lwz = {k: self._lwz(v, T, k) for k, v in ssr_by_m.items()}
            best_bic = int(min(bic, key=lambda k: bic[k]))
            best_lwz = int(min(lwz, key=lambda k: lwz[k]))

        idx_map = np.where(valid)[0]
        breaks = brk_by_m[best_bic]
        bounds = [0] + list(breaks) + [T]
        seg_means = [float(np.mean(y[a:b]))
                     for a, b in zip(bounds[:-1], bounds[1:])]
        seg_bounds = [(int(idx_map[a]), int(idx_map[b - 1]) + 1)
                      for a, b in zip(bounds[:-1], bounds[1:])]
        bp_orig = [int(idx_map[b]) for b in breaks]
        bp_gaps = [self._gap_missing_at(idx_map,
                                       int(np.searchsorted(idx_map, b)))
                   for b in bp_orig]

        return {
            'has_breakpoint': bool(best_bic > 0),
            'n_breaks': int(best_bic),
            'breakpoints': bp_orig,
            'segment_means': seg_means,
            'segment_bounds': seg_bounds,
            'ssr': ssr_by_m,
            'bic': bic,
            'lwz': lwz,
            'best_bic_m': best_bic,
            'best_lwz_m': best_lwz,
            'trimming': int(h),
            'm_max': int(m_cap),
            'n_valid': T,
            'n_nan': int(n_nan),
            'n_gaps': int(n_gaps),
            'max_gap_run': int(max_gap_run),
            'breakpoints_gap_missing': bp_gaps,
            'gap_missing_at_bp': (bp_gaps[0] if bp_gaps else None),
        }

    @staticmethod
    def _gap_runs(y_all: np.ndarray):
        """NaN 连续性统计: (n_nan, n_gaps, max_gap_run)。"""
        nan = np.isnan(np.asarray(y_all, dtype=float).ravel())
        n_nan = int(nan.sum())
        if n_nan == 0:
            return 0, 0, 0
        padded = np.concatenate(([False], nan, [False]))
        diff = np.diff(padded.astype(np.int8))
        starts = np.where(diff == 1)[0]
        ends = np.where(diff == -1)[0]
        runs = ends - starts
        return n_nan, int(len(runs)), int(runs.max())

    @staticmethod
    def _gap_missing_at(idx_map: np.ndarray, pos):
        """断点在有效点序列中的位置 pos 所跨越的缺失期数。"""
        if pos is None or pos <= 0 or pos >= len(idx_map):
            return None
        return int(idx_map[pos] - idx_map[pos - 1] - 1)

    @staticmethod
    def _ssr_prefix(y: np.ndarray):
        """前缀和 (长度 T+1, 首元素 0): ssr(i,j) = Σy² - (Σy)²/(j-i)."""
        cs = np.concatenate(([0.0], np.cumsum(y)))
        cs2 = np.concatenate(([0.0], np.cumsum(y * y)))
        return cs, cs2

    @staticmethod
    def _build_ssr_matrix(cs: np.ndarray, cs2: np.ndarray,
                          T: int, h: int) -> np.ndarray:
        """预计算 ssr_mat[i, j] = 区间 (i, j] 的 SSR; 段长 < h 为 inf."""
        mat = np.full((T + 1, T + 1), np.inf)
        for i in range(T + 1 - h):
            j = np.arange(i + h, T + 1)
            n = (j - i).astype(float)
            s = cs[j] - cs[i]
            s2 = cs2[j] - cs2[i]
            mat[i, j] = np.maximum(s2 - s * s / n, 0.0)
        return mat

    def _dp_breaks(self, ssr_mat: np.ndarray, T: int, h: int, k: int):
        """DP: k 个断点 (k+1 段) 的全局最小 SSR 与断点集 (1-based 段结束)。"""
        cost = np.full((k + 1, T + 1), np.inf)
        arg = np.full((k + 1, T + 1), -1, dtype=int)
        cost[0, :] = ssr_mat[0, :]
        for kk in range(1, k + 1):
            for jj in range((kk + 1) * h, T + 1):
                lo, hi = kk * h, jj - h
                if hi < lo:
                    continue
                cand = cost[kk - 1, lo:hi + 1] + ssr_mat[lo:hi + 1, jj]
                pos = int(np.argmin(cand))
                cost[kk, jj] = cand[pos]
                arg[kk, jj] = lo + pos
        if not np.isfinite(cost[k, T]):
            return float('inf'), []
        breaks = []
        jj = T
        for kk in range(k, 0, -1):
            ii = int(arg[kk, jj])
            breaks.append(ii)
            jj = ii
        breaks.reverse()
        return float(cost[k, T]), breaks

    @staticmethod
    def _bic(ssr: float, T: int, k: int) -> float:
        """Yao (1988) BIC: ln(SSR/T) + (k+1)*ln(T)/T (每段 1 个均值参数)."""
        if not np.isfinite(ssr) or ssr <= 0:
            return float('nan')
        return float(np.log(ssr / T) + (k + 1) * np.log(T) / T)

    @staticmethod
    def _lwz(ssr: float, T: int, k: int) -> float:
        """LWZ: ln(SSR/T) + (k+1)*c0*ln(T)^(2+δ0)/T, c0=0.1, δ0=0.1.

        Liu, Wu & Zidek (1997); 实现口径同 Bai & Perron (2003) §5.2。
        """
        if not np.isfinite(ssr) or ssr <= 0:
            return float('nan')
        ln_t = np.log(T)
        return float(np.log(ssr / T) + (k + 1) * 0.1 * ln_t ** 2.1 / T)

    @staticmethod
    def _multiple_no_breakpoint_result(T: int, m_max: int,
                                       n_nan: int = 0, n_gaps: int = 0,
                                       max_gap_run: int = 0) -> Dict:
        """多断点退化结果 (T<30 或 trimming 不可行): 显式标记未计算。"""
        nan = float('nan')
        return {
            'has_breakpoint': False,
            'n_breaks': 0,
            'breakpoints': [],
            'segment_means': [nan],
            'segment_bounds': [],
            'ssr': {0: nan},
            'bic': {0: nan},
            'lwz': {0: nan},
            'best_bic_m': 0,
            'best_lwz_m': 0,
            'trimming': 0,
            'm_max': int(m_max),
            'n_valid': max(int(T), 0),
            'n_nan': int(n_nan),
            'n_gaps': int(n_gaps),
            'max_gap_run': int(max_gap_run),
            'breakpoints_gap_missing': [],
            'gap_missing_at_bp': None,
        }

    def _sup_f_critical_value(
        self, T: int, epsilon: float, alpha: float,
        y: Optional[np.ndarray] = None,
    ) -> float:
        """sup-F critical value.

        For method='asymptotic': Andrews (1993) Table 1, interpolated by ε.
        For method='bootstrap': AR(1) sieve residual bootstrap (v3.5.3);
        requires the observed NaN-free series `y`.

        Args:
            T: sample size.
            epsilon: trimming fraction.
            alpha: significance level.
            y: observed series (required for method='bootstrap').
        """
        if self.sup_f_method == 'asymptotic':
            return self._andrews_quantile(epsilon, alpha)
        if y is None:
            raise ValueError(
                "sup_f_method='bootstrap' requires the observed series y")
        return self._bootstrap_sup_f_crit(y, epsilon, alpha)

    @staticmethod
    def _andrews_quantile(epsilon: float, alpha: float = 0.05) -> float:
        """Andrews (1993) Table 1 asymptotic critical values for sup-F (p=1).

        References:
            Andrews (1993), Econometrica, 61(4), 821-856, Table 1.
        """
        if alpha not in (0.05, 0.10):
            raise ValueError(
                f"alpha={alpha} 不在 Andrews (1993) Table 1 支持列表 (0.05, 0.10)"
            )
        # Andrews (1993) Table 1, p=1
        table = {
            0.05: {0.05: 10.54, 0.10: 8.65},
            0.10: {0.05: 9.29, 0.10: 7.61},
            0.15: {0.05: 8.85, 0.10: 7.17},
            0.20: {0.05: 8.44, 0.10: 6.90},
            0.25: {0.05: 8.13, 0.10: 6.61},
        }
        eps_values = sorted(table.keys())

        if epsilon in table:
            return table[epsilon][alpha]

        if epsilon < eps_values[0] or epsilon > eps_values[-1]:
            raise ValueError(
                f"ε={epsilon:.3f} outside tabulated range "
                f"[{eps_values[0]:.2f}, {eps_values[-1]:.2f}]"
            )

        for i in range(len(eps_values) - 1):
            if eps_values[i] <= epsilon <= eps_values[i + 1]:
                eps_low, eps_high = eps_values[i], eps_values[i + 1]
                val_low = table[eps_low].get(alpha, 8.85)
                val_high = table[eps_high].get(alpha, 8.85)
                frac = (epsilon - eps_low) / (eps_high - eps_low)
                return val_low + frac * (val_high - val_low)

        return 8.85  # fallback

    def _bootstrap_sup_f_crit(
        self, y: np.ndarray, epsilon: float, alpha: float
    ) -> float:
        """AR(1) sieve residual bootstrap for the sup-F critical value.

        H0: y_t = c + φ y_{t-1} + e_t (no mean break). OLS estimates (c, φ);
        centered residuals are resampled with replacement and used to
        recursively generate B pseudo-series (burn-in 50 discarded). The
        (1-alpha) quantile of the simulated sup-F distribution is returned.

        This preserves first-order autocorrelation. The previous
        implementation drew iid N(0,1) series and therefore did not correct
        the AR(1) over-rejection it claimed to handle (fixed in v3.5.3).
        Same AR(1) proxy bootstrap as `StructuralBreakMonitor`
        (设计 m10), with identical φ clipping and burn-in conventions.

        Complexity: O(n_bootstrap × T).
        References: Andrews (1993); MacKinnon (2002) bootstrap sup-F.
        """
        y = np.asarray(y, dtype=float).ravel()
        T = len(y)
        if T < 5:
            return self._andrews_quantile(epsilon, alpha)

        # OLS: y_t = c + φ y_{t-1} + e_t
        y_lag, y_cur = y[:-1], y[1:]
        X = np.column_stack([np.ones(len(y_lag)), y_lag])
        try:
            beta, *_ = np.linalg.lstsq(X, y_cur, rcond=None)
        except np.linalg.LinAlgError:
            beta = np.array([float(np.mean(y)), 0.0])
        c, phi = float(beta[0]), float(beta[1])
        phi = float(np.clip(phi, -0.99, 0.99))
        resid = y_cur - (c + phi * y_lag)
        resid = resid - float(np.mean(resid))
        if len(resid) < 2 or float(np.std(resid)) <= 0.0:
            return self._andrews_quantile(epsilon, alpha)

        rng = np.random.default_rng(self.random_state)
        burn = 50
        n = T + burn
        U = resid[rng.integers(0, len(resid), size=(self.n_bootstrap, n))]
        E = np.zeros((self.n_bootstrap, n))
        E[:, 0] = c / max(1.0 - phi, 1e-6) + U[:, 0]
        for t in range(1, n):
            E[:, t] = c + phi * E[:, t - 1] + U[:, t]

        sup_f = self._sup_f_batch(E[:, burn:], epsilon)
        return float(np.percentile(sup_f, 100.0 * (1.0 - alpha)))

    @staticmethod
    def _sup_f_batch(Y: np.ndarray, epsilon: float) -> np.ndarray:
        """Vectorized sup-F statistics for a batch of series, shape (B, T).

        Uses cumulative sums: O(B × T) instead of O(B × T²).
        """
        Bn, T = Y.shape
        min_seg = max(5, int(T * epsilon))
        if T - 2 * min_seg <= 0:
            return np.zeros(Bn)

        Yc = Y - Y.mean(axis=1, keepdims=True)
        ssr_full = (Yc ** 2).sum(axis=1)
        cs = np.cumsum(Y, axis=1)
        cs2 = np.cumsum(Y ** 2, axis=1)
        best = np.zeros(Bn)
        for bp in range(min_seg, T - min_seg):
            n1, n2 = bp, T - bp
            s1 = cs[:, bp - 1]
            ss1 = cs2[:, bp - 1]
            s2 = cs[:, -1] - s1
            ss2 = cs2[:, -1] - ss1
            ssr = np.maximum(ss1 - s1 * s1 / n1 + ss2 - s2 * s2 / n2, 1e-12)
            f_val = (ssr_full - ssr) / (ssr / max(T - 2, 1))
            best = np.maximum(best, f_val)
        return best


class FactorHealthDiagnoser:
    """Multi-state factor health diagnosis: Layer 2 type × Layer 3 premium health.

    States
    ------
    Premium health (from λ̂_t):
      - 'stable'      : |FM t| > 2 (mean premium significant), no breakpoint, no decay
      - 'suspect'     : 1 < |FM t| <= 2, or breakpoint detected but pre-post difference small
      - 'insignificant': |FM t| <= 1 (no reliable premium level)
      - 'ES'          : structural breakpoint detected
      - 'TD'          : exponential decay detected (half-life < threshold)
      - 'ES+TD'       : both breakpoint + decay
    Thresholds: |premium| > 1σ 的旧口径已由 FM t 统计量替代 (P-031 文档对齐).

    Combined label (return_type × premium_health):
      - 'pricing'       : stable/healthy + any type
      - 'recalibrate'   : ES/ES+TD + static (structural change in trend factor)
      - 'monitor'       : ES/ES+TD + dynamic (mean-reverting, need more data)
      - 'review'        : TD + any type (decaying → possible obsolescence)
      - 'suspect'       : suspect premium health
      - 'insufficient'  : not enough data

    Parameters
    ----------
    bandwidth : int
        Kernel half-width for premium estimation.
    alpha : float
        Significance level for breakpoint test.
    half_life_threshold : int
        Maximum half-life (months) to classify as TD. Default 60.
    multi_break_shift_threshold : float
        Materiality threshold for *unconfirmed* multi-breakpoints (v3.5.1):
        `max |Δsegment_mean| / sd_within >= threshold` → `suspect`.
        Default 1.0 (one within-segment standard deviation).
    multi_break_gap_min_run : int
        Minimum number of missing periods a label-relevant boundary must span
        before it is treated as a continuity risk (v3.5.2). Default 2
        (isolated single NaN does not trigger). Must be >= 1.
    sup_f_method : str
        Critical-value method for the single-break sup-F test (v3.5.3):
        'asymptotic' (default, Andrews 1993) or 'bootstrap' (AR(1) sieve
        residual bootstrap). Default preserves legacy labels bit-for-bit.
    n_bootstrap : int
        Bootstrap iterations when `sup_f_method='bootstrap'`; must be >= 50.
    random_state : int
        RNG seed for the AR(1) sieve bootstrap.
    """

    def __init__(self, bandwidth: int = 24, alpha: float = 0.05,
                 half_life_threshold: int = 60,
                 multi_break_shift_threshold: float = 1.0,
                 multi_break_gap_min_run: int = 2,
                 sup_f_method: str = 'asymptotic',
                 n_bootstrap: int = 1000, random_state: int = 42):
        self.bandwidth = bandwidth
        self.alpha = alpha
        self.half_life_threshold = half_life_threshold
        self.multi_break_shift_threshold = float(multi_break_shift_threshold)
        gap_min_run = int(multi_break_gap_min_run)
        if gap_min_run < 1:
            raise ValueError(
                "multi_break_gap_min_run must be >= 1, "
                f"got {multi_break_gap_min_run!r}"
            )
        self.multi_break_gap_min_run = gap_min_run
        self.estimator = PremiumEstimator(bandwidth=bandwidth)
        self.detector = BreakpointDetector(
            alpha=alpha, sup_f_method=sup_f_method,
            n_bootstrap=n_bootstrap, random_state=random_state)

    def diagnose(self, factor: pd.DataFrame, forward_returns: pd.DataFrame,
                 return_type: str = 'unknown',
                 breakpoint_mode: str = 'single', m_max: int = 5) -> Dict:
        """Full diagnosis pipeline: estimate λ̂(t) → detect breakpoint → classify.

        Parameters
        ----------
        breakpoint_mode : {'single', 'multiple'}
            'single' (default): 单断点网格 sup-F, 与 v3.5.0 及之前完全一致。
            'multiple': 额外调用 `detect_multiple` 获取多断点分段。存在性仍由
            sup-F 判定 (`breakpoint_confirmed`); 未确认但材料性达标的 BIC 分段
            降级为 `suspect`, 不升级为 ES。见 ADR-047。
        m_max : int
            多断点最大段数 (仅 'multiple' 生效), 透传 `detect_multiple`。

        Returns
        -------
        dict with keys:
            diagnosis : str — combined label
            premium_health : str — ES/TD/ES+TD/stable/suspect/insignificant
            return_type : str — from Layer 2
            premium_mean, premium_std : float
            has_breakpoint : bool
            breakpoint_idx : int or None
            mean_premium_pre_bp, mean_premium_post_bp : float
            half_life : float or None (months)
            chow_max_stat : float
            chow_critical / breakpoint_sup_f_method : 临界值与临界值方法 (v3.5.3;
                单断点 sup-F, 'asymptotic' 或 'bootstrap')
            breakpoint_mode / breakpoint_confirmed / breakpoint_material /
            breakpoint_shift_ratio / n_breaks / breakpoints / segment_means /
            segment_bounds / best_bic_m / best_lwz_m : 诊断描述键 (v3.5.1)
            n_nan / n_gaps / max_gap_run / breakpoints_gap_missing /
            gap_missing_at_bp / breakpoint_gap_risk : 连续性描述与守卫键
            (v3.5.2; single 模式 breakpoint_gap_risk 恒 False)
            decay_basis / decay_sign_anchor / decay_hac_lag / decay_n_used :
                衰减检测口径披露键 (v3.11.4 / P-032)
            fm_t_stat / fm_t_basis / fm_t_n_valid / fm_t_hac_lag :
                raw β_t FM t 与 HAC 口径披露键 (v3.11.4 / P-032)
            premium_sign_flip_rate / premium_nonpositive_share /
            premium_sign_unstable : 溢价符号稳定性披露键 (v3.11.4 / P-032;
                v3.11.6 / P-033: 门统计基准为平滑 λ̂, 阈值继承 P-032
                raw 预注册值 0.25/0.30)
        """
        if breakpoint_mode not in ('single', 'multiple'):
            raise ValueError(
                "breakpoint_mode must be 'single' or 'multiple', "
                f"got {breakpoint_mode!r}"
            )

        # Step 1: Estimate premium
        lambda_hat = self.estimator.estimate(factor, forward_returns)
        beta_raw = getattr(self.estimator, '_beta_raw', lambda_hat)

        # Step 2: Breakpoint detection on RAW betas (not kernel-smoothed)
        bp_result = self._resolve_breakpoints(beta_raw, breakpoint_mode, m_max)

        # Step 3: Sign stats on smoothed lambda_hat (P-033 D1/D5)
        sign_stats = _premium_sign_stats(lambda_hat)
        if sign_stats['n_valid'] == 0:
            sign_stats = _premium_sign_stats(beta_raw)

        # Step 4: Decay detection on RAW betas; gate inside on lambda_hat
        td_result = self._detect_decay(beta_raw)   # 单参, 不传 gate_series
        fm_t = self._premium_fm_t(beta_raw)

        # Step 5: Premium health classification (unchanged)
        premium_health = self._classify_premium_health(
            beta_raw, bp_result, td_result,
            sign_stats=sign_stats, fm_t=fm_t,
        )

        # Step 5: Combined label with return_type
        combined = self._combine_label(return_type, premium_health)

        valid = ~np.isnan(lambda_hat)
        result = {
            'diagnosis': combined,
            'premium_health': premium_health,
            'return_type': return_type,
            'premium_mean': float(np.mean(lambda_hat[valid])) if valid.any() else 0.0,
            'premium_std': float(np.std(lambda_hat[valid])) if valid.any() else 0.0,
            'has_breakpoint': bp_result['has_breakpoint'],
            'breakpoint_idx': bp_result['breakpoint_idx'],
            'mean_premium_pre_bp': bp_result['pre_mean'],
            'mean_premium_post_bp': bp_result['post_mean'],
            'half_life': td_result.get('half_life'),
            'chow_max_stat': bp_result['chow_max_stat'],
            'chow_critical': bp_result['critical'],
            'breakpoint_sup_f_method': self.detector.sup_f_method,
            'breakpoint_mode': bp_result['breakpoint_mode'],
            'breakpoint_confirmed': bp_result['breakpoint_confirmed'],
            'breakpoint_material': bp_result['breakpoint_material'],
            'breakpoint_shift_ratio': bp_result['breakpoint_shift_ratio'],
            'n_breaks': bp_result['n_breaks'],
            'breakpoints': bp_result['breakpoints'],
            'segment_means': bp_result['segment_means'],
            'segment_bounds': bp_result['segment_bounds'],
            'best_bic_m': bp_result['best_bic_m'],
            'best_lwz_m': bp_result['best_lwz_m'],
            'n_nan': bp_result['n_nan'],
            'n_gaps': bp_result['n_gaps'],
            'max_gap_run': bp_result['max_gap_run'],
            'breakpoints_gap_missing': bp_result['breakpoints_gap_missing'],
            'gap_missing_at_bp': bp_result['gap_missing_at_bp'],
            'breakpoint_gap_risk': bp_result['breakpoint_gap_risk'],
            # P-032 (v3.11.4): 口径披露键 (30 → 41)
            'decay_basis': td_result.get('decay_basis', 'raw'),
            'decay_sign_anchor': td_result.get('decay_sign_anchor'),
            'decay_hac_lag': td_result.get('decay_hac_lag'),
            'decay_n_used': td_result.get('decay_n_used', 0),
            'fm_t_stat': fm_t.get('fm_t_stat'),
            'fm_t_basis': fm_t.get('fm_t_basis', 'raw'),
            'fm_t_n_valid': fm_t.get('fm_t_n_valid', 0),
            'fm_t_hac_lag': fm_t.get('fm_t_hac_lag'),
            'premium_sign_flip_rate': sign_stats.get('sign_flip_rate'),
            'premium_nonpositive_share': sign_stats.get('nonpositive_share'),
            'premium_sign_unstable': bool(sign_stats.get('sign_unstable', False)),
            'lambda_hat': lambda_hat,
        }
        return result

    def _resolve_breakpoints(self, beta_raw: np.ndarray, mode: str,
                             m_max: int) -> Dict:
        """统一单/多断点的断点视图 (v3.5.1; v3.5.2 增加 NaN 间隙守卫)。

        `detect` (sup-F) 始终作为**存在性**判定; `detect_multiple` 仅提供分段。
        mode='multiple' 时, 未确认但材料性达标的 BIC 断点标记为 material,
        由 `_classify_premium_health` 降级为 suspect。

        v3.5.2: 标签相关边界跨越 >= `multi_break_gap_min_run` 期缺失时,
        `breakpoint_gap_risk=True`, ES 降级为 suspect; `single` 模式守卫关闭。
        """
        y_all = np.asarray(beta_raw, dtype=float).ravel()
        valid = ~np.isnan(y_all)
        y = y_all[valid]
        idx_map = np.where(valid)[0]
        T = int(len(y))
        n_nan, n_gaps, max_gap_run = self.detector._gap_runs(y_all)

        single = self.detector.detect(y_all)
        confirmed = bool(single['has_breakpoint'])
        single_view = self._single_segment_view(y, idx_map, single)

        sup_gap = None
        if confirmed and single_view['breakpoint_idx'] is not None:
            pos = int(np.searchsorted(idx_map,
                                      int(single_view['breakpoint_idx'])))
            sup_gap = self.detector._gap_missing_at(idx_map, pos)

        if mode == 'single':
            single_view.update(
                breakpoint_mode='single',
                has_breakpoint=confirmed,
                breakpoint_confirmed=confirmed,
                breakpoint_material=confirmed,
                best_bic_m=None,
                best_lwz_m=None,
                n_nan=int(n_nan),
                n_gaps=int(n_gaps),
                max_gap_run=int(max_gap_run),
                breakpoints_gap_missing=([int(sup_gap)]
                                         if sup_gap is not None else []),
                gap_missing_at_bp=(int(sup_gap) if sup_gap is not None
                                   else None),
                breakpoint_gap_risk=False,
            )
            return single_view

        multi = self.detector.detect_multiple(y_all, m_max=m_max)
        material, ratio, driver_k = self._multi_break_materiality(multi, T)
        n_bic = int(multi['n_breaks'])
        raw_bounds = [(int(a), int(b)) for a, b in multi['segment_bounds']]
        breaks = [int(b) for b in multi['breakpoints']]
        bp_gaps = []
        for b in breaks:
            pos = int(np.searchsorted(idx_map, b))
            bp_gaps.append(self.detector._gap_missing_at(idx_map, pos))

        if n_bic > 0:
            seg_means = [float(x) for x in multi['segment_means']]
            seg_bounds = raw_bounds
            label_bp = bool(confirmed or material)
            view = {
                'has_breakpoint': label_bp,
                'breakpoint_idx': breaks[0] if (breaks and label_bp) else None,
                'n_breaks': n_bic,
                'breakpoints': breaks,
                'segment_means': seg_means,
                'segment_bounds': seg_bounds,
                # 旧键语义不变 (复审 H3): pre/post 仅在断点相关告警存在时非 NaN
                'pre_mean': (seg_means[0] if (seg_means and label_bp)
                             else float('nan')),
                'post_mean': (seg_means[-1] if (seg_means and label_bp)
                              else float('nan')),
                'breakpoint_shift_ratio': ratio,
                'chow_max_stat': single_view['chow_max_stat'],
                'critical': single_view['critical'],
            }
            gap_at_bp = bp_gaps[0] if bp_gaps else None
        elif confirmed:
            # G6 回退: 形式检验显著但 BIC 选 0 → 保留单断点分段
            view = dict(single_view)
            view['n_breaks'] = 1
            view['breakpoints'] = ([single_view['breakpoint_idx']]
                                   if single_view['breakpoint_idx'] is not None
                                   else [])
            view['breakpoint_shift_ratio'] = ratio
            view['has_breakpoint'] = True
            bp_gaps = ([sup_gap] if sup_gap is not None else [])
            gap_at_bp = sup_gap
        else:
            multi_means = [float(x) for x in multi['segment_means']
                           if np.isfinite(x)]
            view = {
                'has_breakpoint': False,
                'breakpoint_idx': None,
                'n_breaks': 0,
                'breakpoints': [],
                'segment_means': multi_means,
                'segment_bounds': raw_bounds,
                'pre_mean': float('nan'),
                'post_mean': float('nan'),
                'breakpoint_shift_ratio': ratio,
                'chow_max_stat': single_view['chow_max_stat'],
                'critical': single_view['critical'],
            }
            gap_at_bp = None

        gap_risk = False
        if confirmed:
            gap_risk = (sup_gap is not None
                        and sup_gap >= self.multi_break_gap_min_run)
        elif material:
            driver_gap = None
            if 0 <= driver_k and driver_k + 1 < len(raw_bounds):
                b_orig = raw_bounds[driver_k + 1][0]
                pos = int(np.searchsorted(idx_map, b_orig))
                driver_gap = self.detector._gap_missing_at(idx_map, pos)
            gap_risk = (driver_gap is not None
                        and driver_gap >= self.multi_break_gap_min_run)

        view.update(
            breakpoint_mode='multiple',
            breakpoint_confirmed=confirmed,
            breakpoint_material=material,
            best_bic_m=int(multi['best_bic_m']),
            best_lwz_m=int(multi['best_lwz_m']),
            n_nan=int(n_nan),
            n_gaps=int(n_gaps),
            max_gap_run=int(max_gap_run),
            breakpoints_gap_missing=[0 if g is None else int(g)
                                     for g in bp_gaps],
            gap_missing_at_bp=(int(gap_at_bp) if gap_at_bp is not None
                               else None),
            breakpoint_gap_risk=bool(gap_risk),
        )
        return view

    @staticmethod
    def _single_segment_view(y: np.ndarray, idx_map: np.ndarray,
                             single: Dict) -> Dict:
        """单断点分段视图 (原序列索引)。"""
        nan = float('nan')
        chow = float(single.get('chow_max_stat', 0.0))
        if not single['has_breakpoint'] or 'breakpoint_idx' not in single or len(y) == 0:
            return {
                'has_breakpoint': False,
                'breakpoint_idx': None,
                'n_breaks': 0,
                'breakpoints': [],
                'segment_means': [float(np.mean(y))] if len(y) else [],
                'segment_bounds': ([(int(idx_map[0]), int(idx_map[-1]) + 1)]
                                   if len(y) else []),
                'pre_mean': nan,
                'post_mean': nan,
                'breakpoint_shift_ratio': nan,
                'chow_max_stat': chow,
                'critical': float(single.get('critical', nan)),
            }

        bp_orig = int(single['breakpoint_idx'])
        pos = int(np.searchsorted(idx_map, bp_orig))
        pos = min(max(pos, 1), len(y) - 1)
        pre, post = y[:pos], y[pos:]
        pre_m, post_m = float(np.mean(pre)), float(np.mean(post))
        ssr = float(np.sum((pre - pre_m) ** 2) + np.sum((post - post_m) ** 2))
        sd_w = float(np.sqrt(max(ssr, 0.0) / len(y)))
        ratio = (abs(post_m - pre_m) / sd_w) if sd_w > 0 else nan
        return {
            'has_breakpoint': True,
            'breakpoint_idx': bp_orig,
            'n_breaks': 1,
            'breakpoints': [bp_orig],
            'segment_means': [pre_m, post_m],
            'segment_bounds': [(int(idx_map[0]), int(idx_map[pos - 1]) + 1),
                               (int(idx_map[pos]), int(idx_map[-1]) + 1)],
            'pre_mean': pre_m,
            'post_mean': post_m,
            'breakpoint_shift_ratio': float(ratio),
            'chow_max_stat': chow,
            'critical': float(single.get('critical', nan)),
        }

    def _multi_break_materiality(self, multi: Dict, T: int):
        """材料性: max|Δsegment_mean| / sd_within, 返回 (bool, ratio, driver_k)。

        v3.5.2: 额外返回最大位移所在边界序号 `driver_k`
        （第 k 与第 k+1 段之间），用于判定该边界是否跨越 NaN 间隙。
        """
        nan = float('nan')
        if int(multi.get('n_breaks', 0)) <= 0 or T <= 0:
            return False, nan, -1
        best = multi.get('best_bic_m', 0)
        ssr = multi.get('ssr', {}).get(best, nan)
        if not np.isfinite(ssr):
            return False, nan, -1
        sd_w = float(np.sqrt(max(float(ssr), 0.0) / T))
        if sd_w <= 0:
            return False, nan, -1
        seg = multi.get('segment_means', [])
        if len(seg) < 2 or not all(np.isfinite(seg)):
            return False, nan, -1
        shifts = [abs(seg[i + 1] - seg[i]) for i in range(len(seg) - 1)]
        driver_k = int(np.argmax(shifts))
        ratio = float(shifts[driver_k] / sd_w)
        return (bool(ratio >= self.multi_break_shift_threshold), ratio, driver_k)

    def _premium_fm_t(self, beta: np.ndarray) -> Dict:
        """FM t on raw β_t: mean / HAC SE(mean)（P-032 D4）。

        Ω 复用 `_hac_long_run_variance`（不除 n）；se = sqrt(Ω/n)，
        与 `estimate_with_errors` 的 `premium_mean_se` 同口径。
        """
        arr = np.asarray(beta, dtype=float).ravel()
        b = arr[np.isfinite(arr)]
        n = int(b.size)
        if n < 2:
            return {'fm_t_stat': None, 'fm_t_n_valid': n,
                    'fm_t_hac_lag': None, 'fm_t_basis': 'raw'}

        q = _nw1994_lag(n)
        omega = PremiumEstimator._hac_long_run_variance(b, q)
        se = float(np.sqrt(omega / n)) if np.isfinite(omega) and omega > 0 else np.nan
        if not np.isfinite(se) or se <= 0:
            sd = float(np.std(b, ddof=1))
            se = sd / np.sqrt(n) if sd > 1e-12 else 0.0

        mean = float(np.mean(b))
        if se > 1e-12:
            t = mean / se
        else:
            t = 0.0 if abs(mean) <= 1e-12 else float(np.sign(mean) * np.inf)

        return {'fm_t_stat': float(t), 'fm_t_n_valid': n,
                'fm_t_hac_lag': int(q), 'fm_t_basis': 'raw'}

    def _classify_premium_health(
        self,
        premium_series: np.ndarray,
        bp_result: Dict,
        td_result: Dict,
        sign_stats: Optional[Dict] = None,
        fm_t: Optional[Dict] = None,
    ) -> str:
        """Classify premium into health state.

        Decision tree:
          ES confirmed + no gap risk + TD → 'ES+TD'
          ES confirmed + no gap risk      → 'ES'
          TD (independent of breakpoint)  → 'TD'
          gap risk (v3.5.2)               → 'suspect'
          unconfirmed but material        → 'suspect' (v3.5.1 多断点降级)
          no ES, no TD, |FM t| > 2        → 'stable'
          no ES, no TD, 1 < |FM t| <= 2   → 'suspect'
          no ES, no TD, |FM t| <= 1       → 'insignificant'
          sign_unstable + stable          → 'suspect' (P-032 D6 降档)

        v3.11.4 (P-032 D4): FM t 基于 raw β_t 均值 / HAC 均值 SE；
        不再用 T_eff=非 NaN 个数作分母。
        """
        has_bp = bp_result['has_breakpoint']
        confirmed = bp_result.get('breakpoint_confirmed', has_bp)
        has_td = td_result.get('has_decay', False)
        gap_risk = bool(bp_result.get('breakpoint_gap_risk', False))

        if has_bp and confirmed and not gap_risk:
            return 'ES+TD' if has_td else 'ES'
        if has_td:
            return 'TD'
        if gap_risk:
            return 'suspect'
        if has_bp:
            return 'suspect'

        arr = np.asarray(premium_series, dtype=float).ravel()
        valid = np.isfinite(arr)
        n_valid = int(valid.sum())
        if n_valid < 10:
            return 'suspect'

        b = arr[valid]
        mean_val = float(np.mean(b))
        std_val = float(np.std(b))
        if sign_stats is None:
            sign_stats = _premium_sign_stats(arr)
        sign_unstable = bool(sign_stats.get('sign_unstable', False))

        if std_val < 1e-12:
            label = 'stable' if abs(mean_val) > 0 else 'suspect'
            return 'suspect' if (label == 'stable' and sign_unstable) else label

        if fm_t is None:
            fm_t = self._premium_fm_t(arr)
        t = fm_t.get('fm_t_stat')
        if t is None or not np.isfinite(t):
            # iid 回退: std_val >= 1e-12 且 n_valid >= 10 → se > 0 恒成立,
            # 恒可得有限 t, 不存在第三分支 (复审 V-1 已移除死分支)
            se = std_val / np.sqrt(n_valid)
            t = mean_val / se

        if abs(t) > FM_T_STABLE:
            label = 'stable'
        elif abs(t) > FM_T_INSIGNIFICANT:
            label = 'suspect'
        else:
            label = 'insignificant'

        if label == 'stable' and sign_unstable:
            label = 'suspect'
        return label

    def _detect_decay(self, y: np.ndarray, mode: str = 'raw') -> Dict:
        """Detect exponential decay in premium via log-linear fit.

        mode='raw'        : fit on raw β_t; sign gate on smoothed λ̂
                            (same Epanechnikov bandwidth as estimator); NW1994.
        mode='legacy_abs' : fit on abs(y) with min(4, n//4); no smoothing,
                            no sign gate (legacy reproduction only).

        gate / anchor basis = smoothed λ̂ = _smooth_betas(y)  (mode='raw')
        fit basis           = raw β_t (mode='raw') / abs(y) (mode='legacy_abs')

        前视披露 (P-033 D8): λ̂ 为中心核平滑 (使用 t±h 信息), 属 smoothed
        state; 进入决策链前须改单边 rolling (DESIGN U-2)。门状态依赖
        bandwidth, 换带宽需重新披露, 不得按标签选择带宽 (DESIGN U-5)。

        模型: y_t = sign_anchor · β_t > 0, log(y_t) = log(A) - t/τ
        half_life = τ·ln2；H₀: β ≥ 0，H₁: β < 0（单侧）。
        """
        if mode not in ('raw', 'legacy_abs'):
            raise ValueError(f"unknown decay mode: {mode!r}")

        result: Dict[str, Any] = {
            'has_decay': False, 'half_life': None, 'decay_rate': None,
            'decay_t_stat': None, 'decay_p_value': None,
            'decay_basis': mode, 'decay_sign_anchor': None,
            'decay_sign_flip_rate': None, 'decay_nonpositive_share': None,
            'decay_sign_unstable': False, 'decay_hac_lag': None,
            'decay_n_used': 0,
        }

        arr = np.asarray(y, dtype=float).ravel()
        valid = np.isfinite(arr)
        n_valid = int(valid.sum())
        if n_valid < 30:
            return result

        if mode == 'raw':
            # P-033 D1: 门统计在平滑 λ̂ 上 (潜在均值), 非 raw β_t
            gate = self.estimator._smooth_betas(arr)
            stats_sign = _premium_sign_stats(gate)
            if stats_sign['n_valid'] == 0:
                # 平滑异常退化 (全 NaN): 回退 raw, 不静默放行 (P-033 D7)
                stats_sign = _premium_sign_stats(arr)
        else:
            stats_sign = _premium_sign_stats(arr)
        result.update(
            decay_sign_anchor=stats_sign['sign_anchor'],
            decay_sign_flip_rate=stats_sign['sign_flip_rate'],
            decay_nonpositive_share=stats_sign['nonpositive_share'],
            decay_sign_unstable=bool(stats_sign['sign_unstable']),
        )
        if mode == 'raw' and stats_sign['sign_unstable']:
            return result  # 符号不稳定 → 不判衰减 (half_life=None)

        if mode == 'raw':
            # P-033 D3: 拟合仍用 raw β_t; anchor 来自 λ̂
            series = stats_sign['sign_anchor'] * arr[valid]
        else:
            series = np.abs(arr[valid])

        keep = series > 1e-12
        n_used = int(keep.sum())
        result['decay_n_used'] = n_used
        if n_used < 10:
            return result

        t_valid = np.arange(n_valid, dtype=float)[keep]
        log_y = np.log(series[keep])

        denom = float(np.sum((t_valid - np.mean(t_valid)) ** 2))
        if denom < 1e-12:
            return result
        beta = float(np.sum((t_valid - np.mean(t_valid))
                            * (log_y - np.mean(log_y))) / denom)

        if beta < 0:
            residuals = log_y - (np.mean(log_y)
                                 + beta * (t_valid - np.mean(t_valid)))
            q = _nw1994_lag(n_used) if mode == 'raw' else min(4, n_used // 4)
            se_hac = self._newey_west_se(t_valid, residuals, max_lag=q)
            t_stat = beta / se_hac if se_hac > 1e-12 else 0.0
            # One-sided test: H₀: β ≥ 0, H₁: β < 0
            p_value = float(stats.t.sf(abs(t_stat), df=max(n_used - 2, 1)))
            half_life = float((-1.0 / beta) * np.log(2.0))
            result.update(
                decay_rate=beta, half_life=half_life,
                decay_t_stat=float(t_stat), decay_p_value=p_value,
                decay_hac_lag=int(q),
                has_decay=bool(p_value < 0.05
                               and half_life < self.half_life_threshold),
            )

        return result

    @staticmethod
    def _newey_west_se(x: np.ndarray, residuals: np.ndarray,
                        max_lag: int = 4) -> float:
        """Newey-West HAC standard error for OLS slope coefficient.

        Newey & West (1987), Econometrica, 55(3), 703-708.

        Args:
            x: (n,) regressor (de-meaned).
            residuals: (n,) OLS residuals.
            max_lag: maximum lag for autocorrelation.

        Returns:
            HAC standard error of the slope coefficient.
        """
        n = len(x)
        if n < 3:
            return np.nan

        # Bread: (X'X)⁻¹
        x_demeaned = x - np.mean(x)
        XtX_inv = 1.0 / np.maximum(np.sum(x_demeaned ** 2), 1e-12)

        # Meat: Newey-West kernel-weighted autocovariance
        S0 = np.sum((x_demeaned * residuals) ** 2)
        meat = S0
        for lag in range(1, max_lag + 1):
            w = 1.0 - lag / (max_lag + 1.0)  # Bartlett kernel
            cross = np.sum(x_demeaned[lag:] * residuals[lag:] *
                           x_demeaned[:-lag] * residuals[:-lag])
            meat += 2.0 * w * cross

        # Sandwich: (X'X)⁻¹ × Meat × (X'X)⁻¹
        var_hac = XtX_inv * meat * XtX_inv
        return np.sqrt(np.maximum(var_hac, 1e-12))

    def _combine_label(self, return_type: str, premium_health: str) -> str:
        """Combine Layer 2 return type with Layer 3 premium health."""
        if premium_health in ('stable',):
            return 'pricing'

        if premium_health in ('ES', 'ES+TD'):
            if return_type == 'static':
                return 'recalibrate'
            elif return_type == 'dynamic':
                return 'monitor'
            else:
                return 'review'

        if premium_health == 'TD':
            return 'review'

        return 'suspect'
