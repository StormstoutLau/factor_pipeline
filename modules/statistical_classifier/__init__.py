"""Step 7: 向量化 StatisticalClassifier — VR + AR(1) stationarity (零 for 循环)"""
from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np
import pandas as pd
from scipy.stats import norm

# MacKinnon (2010) tau_c response surface, N=1, constant only.
# q_alpha(T) = c0 + c1/T + c2/T^2 + c3/T^3
_DF_TAU_MU_COEF = {
    0.01: (-3.43035, -6.5393, -16.786, -79.433),
    0.05: (-2.86154, -2.8903, -4.234, -40.040),
    0.10: (-2.56677, -1.5384, -2.809, 0.0),
}
# DF (1979) zero-mean tau asymptotic values (demean=False legacy)
_DF_TAU_COEF = {0.01: -2.58, 0.05: -1.95, 0.10: -1.62}


@dataclass(frozen=True)
class StatEvidence:
    """逐列统计检验读数 + 面板可检验性（P-041）。

    数组形状均为 ``(N,)``；``eligible=False`` 时各数组为占位（NaN/False），
    调用方不得据此改标签。
    """

    tau_mu: np.ndarray
    vr_z2: np.ndarray
    is_stationary: np.ndarray
    vr_rejects: np.ndarray
    tau_crit: float
    vote_label: Optional[str]
    eligible: bool
    reason: str


class StatisticalClassifier:
    """基于形式统计检验的因子分类 — 向量化面板实现.

    Test                         H0                            Reject ->
    Panel Variance Ratio (q=5)   levels uncorrelated (VR=1)    predictable
    Panel AR(1) stationarity     unit root                     stationary

    分类规则:
    VR rejects uncorrelated?   stationary?   -> Type
    YES                        YES           STATIC
    NO                         YES           DYNAMIC
    —                          NO            MIXED

    VR 检验水平序列自相关 (H0: VR=1); 单位根由 DF tau_mu 检验,
    二者不是同一 H0. 临界值: MacKinnon (2010) 响应面 (含截距, N=1).

    口径披露 (P-038): 本实现为 VR + DF(tau_mu)，与设计文档 §9.4 / DECISIONS L1773
    的 VR + KPSS 存在漂移——KPSS 未实现（全仓 0 命中）。上述分类规则为内部工程
    约定，无外部学术出处，不应当作统计显著性结论单独引用。

    性能: O(T×N) 向量化 (无 for 循环), 231期×100股 < 5ms.
    """

    def __init__(self, alpha: float = 0.05, vr_q: int = 5):
        self.alpha = alpha
        self.vr_q = vr_q

    def classify(self, factor_data: pd.DataFrame) -> str:
        """向量化分类 — 委托 evidence()，输出与 3.12.1 逐例一致（INV-9）。

        factor_data: (T, N) DataFrame
        Returns: 'static' | 'dynamic' | 'mixed'
        """
        ev = self.evidence(factor_data)
        if not ev.eligible:
            return 'static'  # 保留旧早退语义（safe 回退）
        assert ev.vote_label is not None
        return ev.vote_label

    def evidence(self, factor_data: pd.DataFrame) -> StatEvidence:
        """返回逐列 tau_mu / z2 与面板可检验性；不改变 classify 的返回值。

        VR: H0 = level series serially uncorrelated (VR=1).
        DF: tau_mu from Delta y_t = alpha + gamma*y_{t-1} + eps_t.
        """
        arr = factor_data.values  # (T, N)
        T, N = arr.shape

        if T < self.vr_q * 2 or N < 10:
            reason = ("too_short" if T < self.vr_q * 2
                      else "too_few_columns")
            return self._ineligible(N, reason)
        if not np.isfinite(arr).any():
            return self._ineligible(N, "non_finite")

        _vr, _z1, z2 = self._panel_variance_ratio(arr, self.vr_q)
        p_vr = 2 * norm.cdf(-np.abs(z2))
        vr_rejects = p_vr < self.alpha  # (N,) bool

        tau_df = self._compute_panel_df_tau(arr)
        tau_crit = float(self._df_critical_value(T, self.alpha))
        is_stationary = tau_df < tau_crit

        return StatEvidence(
            tau_mu=tau_df,
            vr_z2=z2,
            is_stationary=is_stationary,
            vr_rejects=vr_rejects,
            tau_crit=tau_crit,
            vote_label=self._majority_vote(is_stationary, vr_rejects),
            eligible=True,
            reason="ok",
        )

    @staticmethod
    def _ineligible(n: int, reason: str) -> StatEvidence:
        nan = np.full(n, np.nan)
        return StatEvidence(nan, nan, np.zeros(n, bool), np.zeros(n, bool),
                            float("nan"), None, False, reason)

    @staticmethod
    def _majority_vote(is_stationary: np.ndarray,
                       vr_rejects: np.ndarray) -> str:
        """逐列多数票（平票 → mixed）；投票逻辑唯一真值源（INV-8）。"""
        n_static = int(np.sum(vr_rejects & is_stationary))
        n_dynamic = int(np.sum(~vr_rejects & is_stationary))
        n_mixed = int(np.sum(~is_stationary))

        if n_static > max(n_dynamic, n_mixed):
            return 'static'
        elif n_dynamic > max(n_static, n_mixed):
            return 'dynamic'
        else:
            return 'mixed'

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

    @staticmethod
    def _compute_panel_df_tau(arr: np.ndarray, demean: bool = True) -> np.ndarray:
        """Vectorized panel Dickey-Fuller tau statistic.

        demean=True : tau_mu, Delta y = alpha + gamma*y_{t-1} + eps,
                      sigma2 / (T_eff-2), used by classify.
        demean=False: zero-mean tau, Delta y = gamma*y_{t-1} + eps,
                      sigma2 / (T_eff-1), retained for legacy tests.

        This is NOT Bartlett (1946) SE = sqrt((1-rho^2)/T).
        Reference: Dickey & Fuller (1979), JASA, 74(366), 427-431.

        Args:
            arr: (T, N) panel of factor values.
            demean: if True, fit an explicit intercept (tau_mu).

        Returns:
            tau: (N,) DF t statistics. H0: rho=1 rejected when tau < tau_crit.
        """
        T, N = arr.shape
        if demean:
            # P-036 D1: tau_mu, Delta y_t = alpha + gamma*y_{t-1} + eps_t
            dy = np.diff(arr, axis=0)          # (T-1, N)
            yl = arr[:-1]                      # (T-1, N)
            valid = ~np.isnan(dy) & ~np.isnan(yl)
            n_eff = np.sum(valid, axis=0)

            # valid-pair means (NaN-safe; 不用全列 nanmean, 避免端点缺失污染)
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
