# -*- coding: utf-8 -*-
"""StateConditionedAnalyzer 测试 (RESEARCH_NOTES E8 §3.1)

状态条件性能矩阵 + R_factor/IC 双轨回归.

双轨:
- Track 1 (R_factor): R_factor,t = α + β' × S_{t-1} + ε_t  (Ferson 2003)
- Track 2 (IC):       IC_t = α + β' × S_{t-1} + ν_t

Newey-West HAC 标准误, BH-FDR 多重检验校正.

TDD Red 阶段: 测试先于实现.
"""
import inspect
import math

import pytest
import numpy as np
import pandas as pd


# ============================================================
# 辅助函数: 合成数据生成
# ============================================================

def make_e8_data(n_obs: int = 300, n_stocks: int = 100, seed: int = 42):
    """生成 E8 测试合成数据

    Returns:
        factor_returns: Dict[str, pd.DataFrame] — {factor_name: (N_stocks, T_dates)}
        state_data: pd.DataFrame — (T, 12) 状态变量
        regime_labels: np.ndarray — (T,) 体制标签
        fwd_returns: pd.DataFrame — (T, N_stocks) 前向收益
    """
    from factor_pipeline.backtest.state_data_loader import StateDataLoader
    rng = np.random.default_rng(seed)
    dates = pd.date_range('2020-01-01', periods=n_obs, freq='B')
    stocks = [f'S{i:03d}' for i in range(n_stocks)]

    # State data: 12 variables
    state_dict = {}
    for var in StateDataLoader.ALL_VARIABLES:
        state_dict[var] = rng.normal(0, 1, n_obs)
    state_data = pd.DataFrame(state_dict, index=dates)

    # Regime labels: first half regime 0, second half regime 1
    regime_labels = np.zeros(n_obs, dtype=int)
    regime_labels[n_obs // 2:] = 1

    # Factor values: 2 factors, random cross-sectional
    factor_returns = {}
    for fname in ['factor_1', 'factor_2']:
        vals = rng.normal(0, 1, (n_stocks, n_obs))
        factor_returns[fname] = pd.DataFrame(vals, index=stocks, columns=dates)

    # Forward returns: constructed so factor_1 has IC
    # r_{i,t} = 0.3 * f_{i,t} + noise  (IC > 0 for factor_1)
    fwd_vals = np.zeros((n_obs, n_stocks))
    f1 = factor_returns['factor_1'].values.T  # (T, N)
    fwd_vals = 0.3 * f1 + rng.normal(0, 0.5, (n_obs, n_stocks))
    fwd_returns = pd.DataFrame(fwd_vals, index=dates, columns=stocks)

    return factor_returns, state_data, regime_labels, fwd_returns


def make_state_dependent_data(n_obs: int = 300, n_stocks: int = 100, seed: int = 42):
    """生成已知状态依赖数据: R_factor 依赖于 market_turnover

    r_{i,t} = beta * market_turnover[t] * f_{i,t} + noise
    => R_factor ∝ market_turnover, 回归 beta 应显著
    """
    from factor_pipeline.backtest.state_data_loader import StateDataLoader
    rng = np.random.default_rng(seed)
    dates = pd.date_range('2020-01-01', periods=n_obs, freq='B')
    stocks = [f'S{i:03d}' for i in range(n_stocks)]

    # State data with market_turnover having a clear trend
    state_dict = {}
    for var in StateDataLoader.ALL_VARIABLES:
        state_dict[var] = rng.normal(0, 1, n_obs)
    # Make market_turnover have a strong signal
    state_dict['market_turnover'] = np.linspace(-2, 2, n_obs) + rng.normal(0, 0.1, n_obs)
    state_data = pd.DataFrame(state_dict, index=dates)

    regime_labels = np.zeros(n_obs, dtype=int)
    regime_labels[n_obs // 2:] = 1

    # Factor values
    f_vals = rng.normal(0, 1, (n_stocks, n_obs))
    factor_returns = {'factor_dep': pd.DataFrame(f_vals, index=stocks, columns=dates)}

    # Forward returns: r = beta * market_turnover * f + noise
    beta = 0.5
    mt = state_data['market_turnover'].values  # (T,)
    fwd_vals = beta * np.outer(mt, np.ones(n_stocks)) * f_vals.T + rng.normal(0, 0.3, (n_obs, n_stocks))
    fwd_returns = pd.DataFrame(fwd_vals, index=dates, columns=stocks)

    return factor_returns, state_data, regime_labels, fwd_returns


def make_stationary_state_dependent_data(
    n_obs: int = 300, n_stocks: int = 100, seed: int = 42,
):
    """平稳状态已知依赖: market_turnover = 1.5*sin(2πt/50) + N(0,0.1).

    与 make_state_dependent_data 的 ramp 区分: rolling z 会去除趋势水平,
    ramp 依赖只在 raw 口径下可检出; 平稳正弦在默认 z 下仍保留显著依赖.
    """
    from factor_pipeline.backtest.state_data_loader import StateDataLoader
    rng = np.random.default_rng(seed)
    dates = pd.date_range('2020-01-01', periods=n_obs, freq='B')
    stocks = [f'S{i:03d}' for i in range(n_stocks)]

    state_dict = {}
    for var in StateDataLoader.ALL_VARIABLES:
        state_dict[var] = rng.normal(0, 1, n_obs)
    t = np.arange(n_obs)
    state_dict['market_turnover'] = (
        1.5 * np.sin(2 * np.pi * t / 50.0) + rng.normal(0, 0.1, n_obs)
    )
    state_data = pd.DataFrame(state_dict, index=dates)

    regime_labels = np.zeros(n_obs, dtype=int)
    regime_labels[n_obs // 2:] = 1

    f_vals = rng.normal(0, 1, (n_stocks, n_obs))
    factor_returns = {
        'factor_dep': pd.DataFrame(f_vals, index=stocks, columns=dates)
    }
    beta = 0.5
    mt = state_data['market_turnover'].values
    fwd_vals = (
        beta * np.outer(mt, np.ones(n_stocks)) * f_vals.T
        + rng.normal(0, 0.3, (n_obs, n_stocks))
    )
    fwd_returns = pd.DataFrame(fwd_vals, index=dates, columns=stocks)
    return factor_returns, state_data, regime_labels, fwd_returns


# ============================================================
# TestStateConditionedAnalyzer
# ============================================================

class TestStateConditionedAnalyzer:
    """StateConditionedAnalyzer 测试 (RESEARCH_NOTES E8 §3.1.17)"""

    def test_01_fit_returns_self(self):
        """fit 返回 self"""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True, alpha=0.05)
        result = analyzer.fit(fr, sd, rl, fwd)
        assert result is analyzer
        assert isinstance(result, StateConditionedAnalyzer)

    def test_02_compute_performance_matrix_shape(self):
        """性能矩阵形状 == (n_factors, n_regimes)"""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True)
        analyzer.fit(fr, sd, rl, fwd)
        matrix = analyzer.compute_performance_matrix(metric='ic')
        assert isinstance(matrix, pd.DataFrame)
        assert matrix.shape[0] == 2  # 2 factors
        assert matrix.shape[1] == 2  # 2 regimes

    def test_03_compute_performance_matrix_ic_metric(self):
        """IC 指标在 [-1, 1]"""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True, min_obs_per_cell=30)
        analyzer.fit(fr, sd, rl, fwd)
        matrix = analyzer.compute_performance_matrix(metric='ic')
        valid = matrix.dropna()
        for val in valid.values.flatten():
            assert -1.0 <= val <= 1.0, f"IC {val} not in [-1, 1]"

    def test_04_compute_performance_matrix_min_obs(self):
        """观测不足的格为 NaN"""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        # Set min_obs_per_cell higher than any regime's count
        analyzer = StateConditionedAnalyzer(enable=True, min_obs_per_cell=10000)
        analyzer.fit(fr, sd, rl, fwd)
        matrix = analyzer.compute_performance_matrix(metric='ic')
        # All cells should be NaN since min_obs is too high
        assert matrix.isna().all().all()

    def test_05_factor_return_regression_fields(self):
        """R_factor 回归含必要字段: alpha/betas/r_squared"""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True, min_obs_per_cell=30)
        analyzer.fit(fr, sd, rl, fwd)
        result = analyzer.factor_return_regression('factor_1')
        assert isinstance(result, dict)
        assert 'alpha' in result
        assert 'betas' in result
        assert 'r_squared' in result
        assert 'alpha_pvalue' in result
        assert 'n_observations' in result

    def test_06_ic_on_state_regression_fields(self):
        """IC 回归含必要字段: alpha_ic/gammas/r_squared"""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True, min_obs_per_cell=30)
        analyzer.fit(fr, sd, rl, fwd)
        result = analyzer.ic_on_state_regression('factor_1')
        assert isinstance(result, dict)
        assert 'alpha_ic' in result
        assert 'gammas' in result
        assert 'r_squared' in result
        assert 'n_observations' in result

    def test_07_newey_west_lags_applied(self):
        """Newey-West 滞后应用"""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True, min_obs_per_cell=30, n_lags=5)
        analyzer.fit(fr, sd, rl, fwd)
        result = analyzer.factor_return_regression('factor_1')
        assert result.get('n_lags') == 5

    def test_08_test_all_factors_returns_dict(self):
        """test_all_factors 返回字典"""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True, min_obs_per_cell=30)
        analyzer.fit(fr, sd, rl, fwd)
        results = analyzer.test_all_factors()
        assert isinstance(results, dict)
        # Each factor should have both tracks
        for fname in ['factor_1', 'factor_2']:
            assert fname in results
            assert 'R_factor_on_state' in results[fname]
            assert 'IC_on_state' in results[fname]

    def test_09_bh_fdr_correction_applied(self):
        """BH-FDR 校正应用"""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(
            enable=True, min_obs_per_cell=30,
            correction='benjamini_hochberg',
        )
        analyzer.fit(fr, sd, rl, fwd)
        results = analyzer.test_all_factors()
        assert '_global_correction' in results
        gc = results['_global_correction']
        assert gc['method'] == 'benjamini_hochberg'
        assert gc['n_tests'] > 0

    def test_10_get_diagnostics_fields(self):
        """诊断含 n_factors/n_state_variables"""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True, min_obs_per_cell=30)
        analyzer.fit(fr, sd, rl, fwd)
        diag = analyzer.get_diagnostics()
        assert isinstance(diag, dict)
        assert 'n_factors' in diag
        assert 'n_state_variables' in diag
        assert 'n_regimes' in diag
        assert diag['n_factors'] == 2
        assert diag['n_state_variables'] == 12

    def test_11_disabled_no_op(self):
        """enable=False 时返回空"""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=False)
        analyzer.fit(fr, sd, rl, fwd)
        matrix = analyzer.compute_performance_matrix(metric='ic')
        assert matrix.empty
        diag = analyzer.get_diagnostics()
        assert diag['enabled'] is False

    def test_12_known_state_dependency(self):
        """构造已知状态依赖, beta 应显著非零"""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_state_dependent_data(n_obs=300, n_stocks=100)
        analyzer = StateConditionedAnalyzer(
            enable=True, min_obs_per_cell=30, n_lags=3,
            standardize=False,
        )
        analyzer.fit(fr, sd, rl, fwd)
        result = analyzer.factor_return_regression('factor_dep')
        # market_turnover beta should be significant (p < 0.05)
        assert 'betas' in result
        assert 'market_turnover' in result['betas']
        beta = result['betas']['market_turnover']
        pval = result['beta_pvalues']['market_turnover']
        assert abs(beta) > 0.01, f"beta too small: {beta}"
        assert pval < 0.10, f"p-value not significant: {pval}"

    def test_13_standardized_known_dependency(self):
        """平稳状态 + 默认 as-of z: market_turnover β 仍显著."""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_stationary_state_dependent_data()
        analyzer = StateConditionedAnalyzer(
            enable=True, min_obs_per_cell=30, n_lags=3,
        )
        analyzer.fit(fr, sd, rl, fwd)
        result = analyzer.factor_return_regression('factor_dep')
        assert 'market_turnover' in result['betas']
        assert abs(result['betas']['market_turnover']) > 0.01
        assert result['beta_pvalues']['market_turnover'] < 0.10

    def test_14_docstring_attribution(self):
        """T035-1: FS 1996 署名删除, FH 1991 保留."""
        from factor_pipeline.backtest import state_conditioned_performance as scp
        module_doc = inspect.getdoc(scp) or ''
        class_doc = inspect.getdoc(scp.StateConditionedAnalyzer) or ''
        method_doc = inspect.getdoc(
            scp.StateConditionedAnalyzer.factor_return_regression
        ) or ''
        for doc in (module_doc, class_doc, method_doc):
            assert 'Ferson & Schadt' not in doc
        assert 'Ferson & Harvey 1991' in method_doc

    def test_15_default_standardization_diagnostics(self):
        """T035-2: 默认 rolling W=12 诊断披露."""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True)
        analyzer.fit(fr, sd, rl, fwd)
        diag = analyzer.get_diagnostics()
        assert diag['standardized'] is True
        assert diag['standardize_mode'] == 'rolling'
        assert diag['zscore_window'] == 12
        assert diag['state_vif_max'] is None or diag['state_vif_max'] >= 1.0

    def test_16_standardization_no_lookahead(self):
        """T035-3: 未来状态不污染过去 X."""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data(n_obs=300)
        analyzer = StateConditionedAnalyzer(enable=True)
        analyzer.fit(fr, sd, rl, fwd)
        y = fwd.mean(axis=1)
        _, x_before = analyzer._prepare_regression_data(y)

        cut = sd.index[200]
        sd_future = sd.copy()
        sd_future.loc[cut:, :] = 999.0
        analyzer2 = StateConditionedAnalyzer(enable=True)
        analyzer2.fit(fr, sd_future, rl, fwd)
        _, x_after = analyzer2._prepare_regression_data(y)

        pd.testing.assert_frame_equal(
            x_before.loc[x_before.index < cut],
            x_after.loc[x_after.index < cut],
        )

    def test_17_legacy_raw_reproduction(self):
        """T035-4: standardize=False 逐值复现旧口径."""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True, standardize=False)
        analyzer.fit(fr, sd, rl, fwd)
        y = fwd.mean(axis=1)
        _, x_actual = analyzer._prepare_regression_data(y)

        lagged = sd.shift(1)
        common = y.index.intersection(lagged.index)
        expected = lagged.loc[common].dropna()
        pd.testing.assert_frame_equal(x_actual, expected)

    def test_18_expanding_and_invalid_config(self):
        """T035-5: expanding 可运行; 非法配置 ValueError."""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        with pytest.raises(ValueError):
            StateConditionedAnalyzer(enable=True, standardize_mode='row')
        with pytest.raises(ValueError):
            StateConditionedAnalyzer(enable=True, zscore_window=1)

        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(
            enable=True, standardize=True, standardize_mode='expanding',
        )
        analyzer.fit(fr, sd, rl, fwd)
        assert analyzer.get_diagnostics()['standardize_mode'] == 'expanding'
        assert 'betas' in analyzer.factor_return_regression('factor_1')

        short_state = sd.iloc[:5]
        short_labels = rl[:5]
        short_fwd = fwd.iloc[:5]
        short_factors = {
            name: frame.iloc[:, :5] for name, frame in fr.items()
        }
        analyzer_short = StateConditionedAnalyzer(enable=True)
        with pytest.raises(ValueError):
            analyzer_short.fit(
                short_factors, short_state, short_labels, short_fwd,
            )

    def test_19_zero_variance_window(self):
        """T035-6: 常数列 -> z NaN, 无 inf; 回归 error."""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        sd = sd.copy()
        sd['market_turnover'] = 1.0
        analyzer = StateConditionedAnalyzer(enable=True)
        analyzer.fit(fr, sd, rl, fwd)
        z = analyzer._standardize_state_data(sd)
        assert z['market_turnover'].isna().all()
        assert not np.isinf(z['market_turnover'].dropna().to_numpy()).any()
        result = analyzer.factor_return_regression('factor_1')
        assert 'error' in result

    def test_20_regime_label_validation(self):
        """T035-7: regime_labels 形状/长度/NaN/Series 索引校验."""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True)
        with pytest.raises(ValueError):
            analyzer.fit(fr, sd, rl[:-1], fwd)
        with pytest.raises(ValueError):
            analyzer.fit(fr, sd, np.column_stack([rl, rl]), fwd)
        bad = np.array(rl, dtype=float)
        bad[0] = np.nan
        with pytest.raises(ValueError):
            analyzer.fit(fr, sd, bad, fwd)
        with pytest.raises(ValueError):
            analyzer.fit(fr, sd, pd.Series(rl, index=sd.index[::-1]), fwd)

        good = pd.Series(rl, index=sd.index)
        analyzer.fit(fr, sd, good, fwd)
        assert np.array_equal(analyzer._regime_labels, rl)

    def test_21_date_alignment_validation(self):
        """T035-8: 日期轴/索引/列名校验; enable=False 不校验."""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True)
        with pytest.raises(ValueError):
            analyzer.fit(fr, sd, rl, fwd.iloc[::-1])
        with pytest.raises(ValueError):
            analyzer.fit(
                {'f': fr['factor_1'].iloc[:, ::-1]}, sd, rl, fwd,
            )
        with pytest.raises(ValueError):
            analyzer.fit(fr, sd.iloc[::-1], rl, fwd)

        dup_idx = pd.concat([sd, sd.iloc[[-1]]])
        with pytest.raises(ValueError):
            analyzer.fit(fr, dup_idx, np.append(rl, rl[-1]), fwd)

        dup_cols = sd.copy()
        dup_cols.columns = list(sd.columns[:-1]) + [sd.columns[0]]
        with pytest.raises(ValueError):
            analyzer.fit(fr, dup_cols, rl, fwd)

        disabled = StateConditionedAnalyzer(enable=False)
        assert disabled.fit(
            fr, sd.iloc[::-1], rl[:-1], fwd.iloc[::-1],
        ) is disabled

    def test_22_diagnostics_additive_and_vif(self):
        """T035-9: 诊断 14 键 + VIF 正常/共线."""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True)
        analyzer.fit(fr, sd, rl, fwd)
        diag = analyzer.get_diagnostics()
        for key in (
            'enabled', 'fitted', 'n_factors', 'n_state_variables',
            'n_regimes', 'n_observations', 'min_obs_per_cell',
            'n_lags', 'correction', 'n_regression_results',
            'standardized', 'standardize_mode', 'zscore_window',
            'state_vif_max',
        ):
            assert key in diag
        assert diag['state_vif_max'] is None or diag['state_vif_max'] >= 1.0

        sd_dup = sd.copy()
        sd_dup['market_turnover_copy'] = sd_dup['market_turnover']
        analyzer2 = StateConditionedAnalyzer(enable=True)
        analyzer2.fit(fr, sd_dup, rl, fwd)
        assert math.isinf(analyzer2.get_diagnostics()['state_vif_max'])

    def test_23_performance_matrix_guard(self):
        """T035-11: fit 后篡改 fwd_returns 长度 -> ValueError."""
        from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer
        fr, sd, rl, fwd = make_e8_data()
        analyzer = StateConditionedAnalyzer(enable=True)
        analyzer.fit(fr, sd, rl, fwd)
        analyzer._fwd_returns = analyzer._fwd_returns.iloc[:-1]
        with pytest.raises(ValueError):
            analyzer.compute_performance_matrix(metric='ic')
