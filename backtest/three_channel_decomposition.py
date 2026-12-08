# -*- coding: utf-8 -*-
"""三通道分解 (RESEARCH_NOTES E9 §3.1)

log|R_factor| ≈ log|IC| + log(σ_factor) + log(σ_R)

三个通道:
- IC 通道: 因子选股能力
- σ_factor 通道: 因子截面分散度
- σ_R 通道: 收益截面分散度

数学基础:
  R_factor = mean(r_top20%) - mean(r_bottom20%)  (分位数多空组合)
  IC = Spearman rank correlation(factor, returns)
  σ_factor = std(factor), σ_R = std(returns)
  近似关系: log|R| ≈ log|IC| + log(σ_factor) + log(σ_R)  (一阶近似, 非恒等式)

五种发散模式:
- A 一致 / B 放大 / C 仅 R (风险补偿主导) / D 仅 IC (因子误设定) / E 符号翻转 (条件可预测性反转)

异方差检验: White 型辅助回归（默认）/ BP 趋势（opt-in）

文献:
- Grinold (1989): 基本主动管理法则 IR ≈ IC × √(BR), JPM 15(3)
- Ferson & Schadt (1996): 条件绩效评估, JF 51(2), 425-461
- Lewellen & Nagel (2006): 条件 CAPM 无法解释异常, JFE 82(2), 289-314
- Moreira & Muir (2017): 波动率管理组合 (volatility timing), JF 72(4), 1611-1644
  (注: 模式 C 的 "仅 R" 现象是通用分解现象, 非 Moreira-Muir 的直接贡献;
   Moreira-Muir 研究的是波动率择时, 而非 R vs IC 的分解)
"""
from typing import Dict, Any, Optional, Tuple
import logging

import numpy as np
import pandas as pd
from scipy import stats as sps
import statsmodels.api as sm
from statsmodels.stats.diagnostic import het_white

logger = logging.getLogger(__name__)


class ThreeChannelDecomposition:
    """三通道分解 (RESEARCH_NOTES §2B.4.3)

    log|R_factor| ≈ log|IC| + log(σ_factor) + log(σ_R)

    三个通道:
    - IC 通道: 因子选股能力
    - σ_factor 通道: 因子截面分散度
    - σ_R 通道: 收益截面分散度

    五种发散模式:
    - A 一致 / B 放大 / C 仅 R (风险补偿主导) / D 仅 IC (因子误设定) / E 符号翻转 (条件可预测性反转)

    异方差检验: White 型辅助回归（默认）/ BP 趋势（opt-in）
    White 型检验作用于固定系数恒等式残差, 不宣称是估计回归的 White 检验.
    """

    PATTERN_NAMES: Dict[str, str] = {
        'A': 'consistent',
        'B': 'amplified',
        'C': 'R_only_risk_premium',
        'D': 'IC_only_misspecification',
        'E': 'sign_flip_reversal',
    }

    _ROLLING_COLUMNS = (
        'window_end', 'n_obs',
        'R_factor_mean', 'IC_mean', 'sigma_factor_mean', 'sigma_R_mean',
        'log_residual_mean', 'log_residual_std',
        'r_trend', 'ic_trend', 'sf_trend', 'sr_trend',
        'pattern', 'pattern_name', 'status',
    )

    def __init__(
        self,
        enable: bool = False,
        heteroskedasticity_test: str = 'white',
        min_observations: int = 60,
        window: Optional[int] = None,
        expanding: bool = False,
    ):
        if heteroskedasticity_test not in {'white', 'bp_trend', 'none'}:
            raise ValueError(
                f"heteroskedasticity_test 必须是 'white'/'bp_trend'/'none'，"
                f"收到 {heteroskedasticity_test!r}"
            )
        if min_observations < 3:
            raise ValueError(f"min_observations 必须 >= 3，收到 {min_observations}")
        if window is not None and window < min_observations:
            raise ValueError(
                f"window({window}) 必须 >= min_observations({min_observations})"
            )
        self.enable = enable
        self.heteroskedasticity_test = heteroskedasticity_test
        self.min_observations = min_observations
        self.window = window
        self.expanding = expanding
        self._factor_returns: Optional[Dict[str, pd.DataFrame]] = None
        self._fwd_returns: Optional[pd.DataFrame] = None
        self._regime_labels: Optional[np.ndarray] = None
        self._decomposition_results: Dict[str, Dict] = {}
        self._rolling_results: Dict[str, pd.DataFrame] = {}

    def fit(
        self,
        factor_returns: Dict[str, pd.DataFrame],
        fwd_returns: pd.DataFrame,
        regime_labels: Optional[np.ndarray] = None,
    ) -> 'ThreeChannelDecomposition':
        """拟合三通道分解

        Args:
            factor_returns: {因子名: (N_stocks, T_dates) DataFrame}
            fwd_returns: (T, N_stocks) 前向收益
            regime_labels: (T,) 体制标签 (可选, 用于体制内分解)

        Returns:
            self (链式调用)
        """
        if not self.enable:
            return self

        self._factor_returns = factor_returns
        self._fwd_returns = fwd_returns
        self._regime_labels = regime_labels
        return self

    def _compute_channel_series(
        self,
        factor_name: str,
    ) -> Tuple[pd.Series, pd.Series, pd.Series, pd.Series]:
        """计算四通道序列: (R_factor, IC, σ_factor, σ_R)

        Args:
            factor_name: 因子名

        Returns:
            (R_factor, IC, σ_factor, σ_R) 四个 pd.Series, index 对齐
        """
        fdata = self._factor_returns[factor_name]
        common_dates = fdata.columns.intersection(self._fwd_returns.index)

        r_list, ic_list, sf_list, sr_list, dates = [], [], [], [], []
        for date in common_dates:
            fvals = fdata[date].dropna()
            if date not in self._fwd_returns.index:
                continue
            rvals = self._fwd_returns.loc[date].dropna()
            common = fvals.index.intersection(rvals.index)
            if len(common) < 10:
                continue
            f_common = fvals.loc[common]
            r_common = rvals.loc[common]

            # R_factor: 高位做多, 低位做空
            q80 = f_common.quantile(0.8)
            q20 = f_common.quantile(0.2)
            long_stocks = f_common[f_common >= q80].index
            short_stocks = f_common[f_common <= q20].index
            if len(long_stocks) == 0 or len(short_stocks) == 0:
                continue
            r_factor = (
                r_common.loc[long_stocks].mean()
                - r_common.loc[short_stocks].mean()
            )

            # IC: Spearman rank
            ic, _ = sps.spearmanr(f_common, r_common)

            # σ_factor: 因子截面标准差
            sigma_f = float(f_common.std())

            # σ_R: 收益截面标准差
            sigma_r = float(r_common.std())

            r_list.append(r_factor)
            ic_list.append(ic)
            sf_list.append(sigma_f)
            sr_list.append(sigma_r)
            dates.append(date)

        index = pd.DatetimeIndex(dates)
        return (
            pd.Series(r_list, index=index),
            pd.Series(ic_list, index=index),
            pd.Series(sf_list, index=index),
            pd.Series(sr_list, index=index),
        )

    def decompose(self, factor_name: str) -> Dict[str, pd.Series]:
        """执行三通道分解

        log|R_factor| ≈ log|IC| + log(σ_factor) + log(σ_R)

        Args:
            factor_name: 因子名

        Returns:
            Dict 含 9 个序列: R_factor, IC, sigma_factor, sigma_R,
            log_R, log_IC, log_sigma_factor, log_sigma_R, log_residual.
            enable=False 时返回 {}.
        """
        if not self.enable or self._factor_returns is None:
            return {}

        if factor_name not in self._factor_returns:
            return {}

        r, ic, sf, sr = self._compute_channel_series(factor_name)

        # 对数变换 (取绝对值, 加小常数避免 log(0))
        eps = 1e-10
        log_r = np.log(np.abs(r) + eps)
        log_ic = np.log(np.abs(ic) + eps)
        log_sf = np.log(np.abs(sf) + eps)
        log_sr = np.log(np.abs(sr) + eps)

        # 残差 (三通道无法解释的部分)
        log_residual = log_r - log_ic - log_sf - log_sr

        result = {
            'R_factor': r,
            'IC': ic,
            'sigma_factor': sf,
            'sigma_R': sr,
            'log_R': log_r,
            'log_IC': log_ic,
            'log_sigma_factor': log_sf,
            'log_sigma_R': log_sr,
            'log_residual': log_residual,
        }

        self._decomposition_results[factor_name] = result
        return result

    def classify_divergence_pattern(
        self, factor_name: str,
    ) -> Dict[str, Any]:
        """分类发散模式 (A/B/C/D/E)

        Args:
            factor_name: 因子名

        Returns:
            Dict 含 factor/pattern/pattern_name/trends/interpretation
        """
        if not self.enable or self._factor_returns is None:
            return {
                'factor': factor_name,
                'pattern': 'unclassified',
                'pattern_name': 'unclassified',
                'status': 'skipped',
            }

        series = self.decompose(factor_name)
        if not series:
            return {
                'factor': factor_name,
                'pattern': 'unclassified',
                'pattern_name': 'unclassified',
                'status': 'skipped',
            }

        r = series['R_factor']
        ic = series['IC']
        sf = series['sigma_factor']
        sr = series['sigma_R']

        if len(r) < self.min_observations:
            return {
                'factor': factor_name,
                'pattern': 'unclassified',
                'pattern_name': 'unclassified',
                'trends': {
                    'R_factor': 0.0, 'IC': 0.0,
                    'sigma_factor': 0.0, 'sigma_R': 0.0,
                },
                'interpretation': self._interpret_pattern('unclassified'),
                'status': 'insufficient_data',
            }

        r_norm = self._trend(r)
        ic_norm = self._trend(ic)
        sf_norm = self._trend(sf)
        sr_norm = self._trend(sr)
        pattern = self._classify_trends(r_norm, ic_norm, sf_norm, sr_norm)

        return {
            'factor': factor_name,
            'pattern': pattern,
            'pattern_name': self.PATTERN_NAMES.get(pattern, 'unclassified'),
            'trends': {
                'R_factor': r_norm,
                'IC': ic_norm,
                'sigma_factor': sf_norm,
                'sigma_R': sr_norm,
            },
            'interpretation': self._interpret_pattern(pattern),
            'status': 'ok',
        }

    def _trend(self, s: pd.Series) -> float:
        """归一化趋势: slope / detrended_residual_std（低于 min_observations 返回 0）。"""
        if len(s) < self.min_observations:
            return 0.0
        x = np.arange(len(s))
        values = s.values
        slope, intercept = np.polyfit(x, values, 1)
        residuals = values - (slope * x + intercept)
        residual_std = float(np.std(residuals))
        if residual_std < 1e-10:
            return 0.0
        return float(slope / residual_std)

    def _classify_trends(
        self, r_norm: float, ic_norm: float, sf_norm: float, sr_norm: float,
    ) -> str:
        threshold = 0.1
        r_up = r_norm > threshold
        ic_up = ic_norm > threshold
        ic_down = ic_norm < -threshold
        sf_up = sf_norm > threshold
        sr_up = sr_norm > threshold

        if r_up and ic_up and sf_up and sr_up:
            return 'A'
        if r_up and not ic_up and sf_up:
            return 'B'
        if r_up and not ic_up and sr_up and not sf_up:
            return 'C'
        if not r_up and ic_up:
            return 'D'
        if r_up and ic_down:
            return 'E'
        return 'unclassified'

    def _interpret_pattern(self, pattern: str) -> str:
        """发散模式解释"""
        interpretations = {
            'A': '一致模式: R/IC/σ 同向变化, 标准因子模型成立',
            'B': '放大模式: R > IC, σ_factor 主导, 因子分散度膨胀',
            'C': '仅 R 模式: R 变化但 IC 不变, 风险补偿主导 (非 Moreira-Muir 2017 的直接贡献, 该论文研究波动率择时)',
            'D': '仅 IC 模式: IC 变化但 R 不变, 因子误设定 (非 Lewellen-Nagel-Shanken 的直接贡献, 该论文研究条件 CAPM)',
            'E': '符号翻转模式: R 与 IC 反向, 条件可预测性反转 (非 Lewellen-Nagel 2006 的直接贡献, 该论文研究条件 CAPM',
            'unclassified': '未分类: 通道趋势组合不属于已知模式',
        }
        return interpretations.get(pattern, '未知模式')

    def _empty_test_result(
        self, factor_name: str, status: str, n_obs: int = 0,
    ) -> Dict[str, Any]:
        nan = float('nan')
        return {
            'factor': factor_name,
            'test': self.heteroskedasticity_test,
            'status': status,
            'statistic': nan,
            'pvalue': nan,
            'f_statistic': nan,
            'f_pvalue': nan,
            'df': 0,
            'n_obs': int(n_obs),
            'is_heteroskedastic': False,
            'white_statistic': nan,
            'white_pvalue': nan,
        }

    def test_heteroskedasticity(
        self, factor_name: str,
    ) -> Dict[str, Any]:
        """异方差检验（White 型 / BP 趋势 / none）

        默认 White 型辅助回归：ê² 对三通道（log_IC / log_sigma_factor /
        log_sigma_R）、平方与交叉项回归（statsmodels het_white）。
        可选 'bp_trend'：ê² 对时间趋势 (t, t²) 回归（原实现）。
        'none' 关闭检验。结果含 status: ok/insufficient_data/skipped/error。

        注：White 型检验作用于固定系数恒等式残差，不宣称是估计回归的
        White 检验；H₀ 为残差方差与三通道水平值（二次型）无关。
        """
        method = self.heteroskedasticity_test
        if not self.enable or self._factor_returns is None:
            return self._empty_test_result(factor_name, 'skipped')
        if factor_name not in self._factor_returns:
            return self._empty_test_result(factor_name, 'skipped')

        series = self.decompose(factor_name)
        if not series:
            return self._empty_test_result(factor_name, 'skipped')

        resid = series['log_residual'].to_numpy()
        n = len(resid)
        if method == 'none':
            return self._empty_test_result(factor_name, 'skipped', n_obs=n)
        if n < self.min_observations:
            return self._empty_test_result(factor_name, 'insufficient_data', n_obs=n)

        statistic = float('nan')
        pvalue = float('nan')
        f_stat = float('nan')
        f_p = float('nan')
        df = 0
        try:
            if method == 'white':
                channels = np.column_stack([
                    series['log_IC'].to_numpy(),
                    series['log_sigma_factor'].to_numpy(),
                    series['log_sigma_R'].to_numpy(),
                ])
                x_aux = sm.add_constant(channels)
                statistic, pvalue, f_stat, f_p = het_white(resid, x_aux)
                i0, i1 = np.triu_indices(x_aux.shape[1])
                aux = x_aux[:, i0] * x_aux[:, i1]
                df = int(sm.OLS(resid ** 2, aux).fit().df_model)
            else:  # bp_trend
                x = np.arange(n)
                X = sm.add_constant(np.column_stack([x, x ** 2]))
                model = sm.OLS(resid ** 2, X).fit()
                statistic = float(n * model.rsquared)
                pvalue = float(sps.chi2.sf(statistic, df=2))
                f_stat = float(model.fvalue)
                f_p = float(model.f_pvalue)
                df = 2
        except Exception as e:
            logger.warning("异方差检验失败: %s", e)
            return self._empty_test_result(factor_name, 'error', n_obs=n)

        return {
            'factor': factor_name,
            'test': method,
            'status': 'ok',
            'statistic': float(statistic),
            'pvalue': float(pvalue),
            'f_statistic': float(f_stat),
            'f_pvalue': float(f_p),
            'df': int(df),
            'n_obs': int(n),
            'is_heteroskedastic': bool(pvalue < 0.05),
            'white_statistic': float(statistic),
            'white_pvalue': float(pvalue),
        }

    def _empty_rolling_result(self, factor_name: str) -> Dict[str, Any]:
        return {
            'factor': factor_name,
            'window': self.window,
            'expanding': self.expanding,
            'min_observations': self.min_observations,
            'records': pd.DataFrame(columns=list(self._ROLLING_COLUMNS)),
            'summary': {
                'n_windows': 0,
                'pattern_counts': {**{k: 0 for k in self.PATTERN_NAMES}, 'unclassified': 0},
                'mean_trends': {
                    'R_factor': float('nan'), 'IC': float('nan'),
                    'sigma_factor': float('nan'), 'sigma_R': float('nan'),
                },
                'status': 'insufficient_data',
            },
        }

    def rolling_decompose(self, factor_name: str) -> Dict[str, Any]:
        """滚动/扩展窗口分解（描述性诊断，不做逐窗显著性检验）"""
        if self.window is None:
            raise ValueError("rolling_decompose 需要 window 配置")
        if not self.enable or self._factor_returns is None:
            return self._empty_rolling_result(factor_name)
        if factor_name not in self._factor_returns:
            return self._empty_rolling_result(factor_name)

        r, ic, sf, sr = self._compute_channel_series(factor_name)
        total = len(r)
        if total < self.min_observations:
            return self._empty_rolling_result(factor_name)

        eps = 1e-10
        first_end = self.min_observations - 1 if self.expanding else self.window - 1
        records = []
        for end in range(first_end, total):
            start = 0 if (self.expanding and end < self.window - 1) else end - self.window + 1
            n_obs = end - start + 1
            if n_obs < self.min_observations:
                continue
            rr = r.iloc[start:end + 1]
            ii = ic.iloc[start:end + 1]
            ss = sf.iloc[start:end + 1]
            sr_ = sr.iloc[start:end + 1]
            log_r = np.log(np.abs(rr) + eps)
            log_ic = np.log(np.abs(ii) + eps)
            log_sf = np.log(np.abs(ss) + eps)
            log_sr = np.log(np.abs(sr_) + eps)
            residual = log_r - log_ic - log_sf - log_sr
            r_norm = self._trend(rr)
            ic_norm = self._trend(ii)
            sf_norm = self._trend(ss)
            sr_norm = self._trend(sr_)
            pattern = self._classify_trends(r_norm, ic_norm, sf_norm, sr_norm)
            records.append({
                'window_end': r.index[end],
                'n_obs': int(n_obs),
                'R_factor_mean': float(rr.mean()),
                'IC_mean': float(ii.mean()),
                'sigma_factor_mean': float(ss.mean()),
                'sigma_R_mean': float(sr_.mean()),
                'log_residual_mean': float(residual.mean()),
                'log_residual_std': float(residual.std(ddof=1)),
                'r_trend': r_norm,
                'ic_trend': ic_norm,
                'sf_trend': sf_norm,
                'sr_trend': sr_norm,
                'pattern': pattern,
                'pattern_name': self.PATTERN_NAMES.get(pattern, 'unclassified'),
                'status': 'ok',
            })
        if not records:
            return self._empty_rolling_result(factor_name)

        frame = pd.DataFrame(records, columns=list(self._ROLLING_COLUMNS))
        pattern_counts = {**{k: 0 for k in self.PATTERN_NAMES}, 'unclassified': 0}
        for pattern in frame['pattern']:
            pattern_counts[pattern] = pattern_counts.get(pattern, 0) + 1
        summary = {
            'n_windows': int(len(frame)),
            'pattern_counts': pattern_counts,
            'mean_trends': {
                'R_factor': float(frame['r_trend'].mean()),
                'IC': float(frame['ic_trend'].mean()),
                'sigma_factor': float(frame['sf_trend'].mean()),
                'sigma_R': float(frame['sr_trend'].mean()),
            },
            'status': 'ok',
        }
        self._rolling_results[factor_name] = frame
        return {
            'factor': factor_name,
            'window': self.window,
            'expanding': self.expanding,
            'min_observations': self.min_observations,
            'records': frame,
            'summary': summary,
        }

    def get_diagnostics(self) -> Dict[str, Any]:
        """返回诊断信息"""
        if self._factor_returns is None:
            return {
                'enabled': self.enable,
                'fitted': False,
                'heteroskedasticity_test': self.heteroskedasticity_test,
                'window': self.window,
                'expanding': self.expanding,
                'n_rolling_decompositions': len(self._rolling_results),
            }
        return {
            'enabled': self.enable,
            'fitted': True,
            'n_factors': len(self._factor_returns),
            'n_decompositions': len(self._decomposition_results),
            'min_observations': self.min_observations,
            'heteroskedasticity_test': self.heteroskedasticity_test,
            'window': self.window,
            'expanding': self.expanding,
            'n_rolling_decompositions': len(self._rolling_results),
        }
