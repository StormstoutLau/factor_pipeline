# -*- coding: utf-8 -*-
"""P-037 E9 三通道分解检验口径与滚动窗口测试（T037-1~16）。"""
import math
import warnings
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from factor_pipeline.backtest.three_channel_decomposition import ThreeChannelDecomposition

T = 200
_RESULT_KEYS = {
    'factor', 'test', 'status', 'statistic', 'pvalue', 'f_statistic', 'f_pvalue',
    'df', 'n_obs', 'is_heteroskedastic', 'white_statistic', 'white_pvalue',
}
_DECOMPOSE_KEYS = {
    'R_factor', 'IC', 'sigma_factor', 'sigma_R',
    'log_R', 'log_IC', 'log_sigma_factor', 'log_sigma_R', 'log_residual',
}
_ROLLING_COLUMNS = {
    'window_end', 'n_obs',
    'R_factor_mean', 'IC_mean', 'sigma_factor_mean', 'sigma_R_mean',
    'log_residual_mean', 'log_residual_std',
    'r_trend', 'ic_trend', 'sf_trend', 'sr_trend',
    'pattern', 'pattern_name', 'status',
}


def _empty_frame():
    return pd.DataFrame(index=['s'], columns=['d'], dtype=float)


def _fit(dec):
    dec.fit({'f': _empty_frame()}, _empty_frame().T)
    return dec


def _inject(dec, channels):
    dec._compute_channel_series = lambda factor_name: channels  # type: ignore[assignment]
    return dec


def _make_channels(residual, seed):
    rng = np.random.default_rng(seed)
    log_ic = 0.8 + rng.normal(0.0, 0.1, T)
    log_sf = 0.6 + rng.normal(0.0, 0.1, T)
    log_sr = 0.5 + rng.normal(0.0, 0.1, T)
    shift = max(0.0, -(log_ic + log_sf + log_sr + residual).min()) + 0.1
    log_ic, log_sf, log_sr = log_ic + shift, log_sf + shift, log_sr + shift
    log_r = log_ic + log_sf + log_sr + residual
    return (
        pd.Series(np.sign(log_r) * np.exp(np.abs(log_r))),
        pd.Series(np.exp(log_ic)),
        pd.Series(np.exp(log_sf)),
        pd.Series(np.exp(log_sr)),
    )


def _probe_cases():
    """复刻 out/p037_probe.py 的四场景（固定 RNG 顺序）。

    探针的 run_case(residual, channels) 中 residual 参数未被消费，但仍会
    消耗一次 rng.normal draw；这里保留该 draw 以对齐探针的通道数据。
    """
    rng = np.random.default_rng(42)
    t = np.arange(T, dtype=float)
    cases = {}
    rng.normal(0, 1.0, T)  # run_case 的未使用 residual 参数
    h = rng.normal(0, 1.0, T)
    cases['H'] = (_make_channels(h, 1), h)
    rng.normal(0, 1.0, T) * (0.5 + 0.02 * t)  # run_case 的未使用 residual 参数
    v = rng.normal(0, 1.0, T) * (0.5 + 0.02 * t)
    cases['V'] = (_make_channels(v, 2), v)
    0.02 * t + rng.normal(0, 1.0, T)  # run_case 的未使用 residual 参数
    m = 0.02 * t + rng.normal(0, 1.0, T)
    cases['M'] = (_make_channels(m, 3), m)
    r2 = np.random.default_rng(4)
    log_ic = 0.8 + r2.normal(0.0, 0.1, T)
    log_sf = 0.6 + r2.normal(0.0, 0.1, T)
    log_sr = 0.5 + r2.normal(0.0, 0.1, T)
    resid_c = rng.normal(0, 1.0, T) * (0.3 + 0.8 * np.abs(log_ic - log_ic.mean()))
    shift = max(0.0, -(log_ic + log_sf + log_sr + resid_c).min()) + 0.1
    log_ic, log_sf, log_sr = log_ic + shift, log_sf + shift, log_sr + shift
    log_r = log_ic + log_sf + log_sr + resid_c
    channels_c = (
        pd.Series(np.sign(log_r) * np.exp(np.abs(log_r))),
        pd.Series(np.exp(log_ic)),
        pd.Series(np.exp(log_sf)),
        pd.Series(np.exp(log_sr)),
    )
    cases['C'] = (channels_c, resid_c)
    return cases


_CASES = _probe_cases()


def _dec_with(channels, **kwargs):
    dec = ThreeChannelDecomposition(enable=True, **kwargs)
    _fit(dec)
    _inject(dec, channels)
    return dec


def test_t037_1_default_white_contract():
    r = _dec_with(_CASES['H'][0]).test_heteroskedasticity('f')
    assert set(r.keys()) == _RESULT_KEYS
    assert r['test'] == 'white'
    assert r['status'] == 'ok'
    assert r['df'] == 9
    assert r['n_obs'] == T
    assert math.isfinite(r['statistic']) and math.isfinite(r['pvalue'])
    assert math.isfinite(r['f_statistic']) and math.isfinite(r['f_pvalue'])
    assert r['white_statistic'] == r['statistic']
    assert r['white_pvalue'] == r['pvalue']


def test_t037_2_white_homoskedastic_not_rejected():
    r = _dec_with(_CASES['H'][0]).test_heteroskedasticity('f')
    assert r['status'] == 'ok'
    assert r['df'] == 9
    assert r['pvalue'] > 0.05
    assert r['is_heteroskedastic'] is False


def test_t037_3_white_mean_trend_not_heteroskedastic():
    r = _dec_with(_CASES['M'][0]).test_heteroskedasticity('f')
    assert r['status'] == 'ok'
    assert r['pvalue'] > 0.05
    assert r['is_heteroskedastic'] is False


def test_t037_4_white_channel_heteroskedasticity_detected():
    r = _dec_with(_CASES['C'][0]).test_heteroskedasticity('f')
    assert r['status'] == 'ok'
    assert r['pvalue'] < 0.05
    assert r['is_heteroskedastic'] is True


def test_t037_5_bp_trend_variance_trend_detected():
    r = _dec_with(_CASES['V'][0], heteroskedasticity_test='bp_trend').test_heteroskedasticity('f')
    assert r['test'] == 'bp_trend'
    assert r['status'] == 'ok'
    assert r['df'] == 2
    assert r['pvalue'] < 0.05


def test_t037_6_none_skips_test():
    r = _dec_with(_CASES['H'][0], heteroskedasticity_test='none').test_heteroskedasticity('f')
    assert r['test'] == 'none'
    assert r['status'] == 'skipped'
    assert r['df'] == 0
    assert math.isnan(r['pvalue'])
    assert r['is_heteroskedastic'] is False


def test_t037_7_invalid_method_raises():
    with pytest.raises(ValueError):
        ThreeChannelDecomposition(enable=True, heteroskedasticity_test='foo')
    with pytest.raises(ValueError):
        ThreeChannelDecomposition(enable=True, min_observations=2)


def test_t037_8_min_observations_wired_in_classify():
    short = pd.Series(np.linspace(0.1, 0.5, 12) + np.random.default_rng(12).normal(0, 0.01, 12))
    channels = (short, short, short, short)

    strict = _dec_with(channels, min_observations=60).classify_divergence_pattern('f')
    assert strict['status'] == 'insufficient_data'
    assert strict['trends'] == {'R_factor': 0.0, 'IC': 0.0, 'sigma_factor': 0.0, 'sigma_R': 0.0}

    loose = _dec_with(channels, min_observations=5).classify_divergence_pattern('f')
    assert loose['status'] == 'ok'
    assert loose['trends']['R_factor'] != 0.0


def test_t037_9_min_observations_wired_in_test():
    short = pd.Series(np.linspace(0.1, 0.5, 12) + np.random.default_rng(12).normal(0, 0.01, 12))
    r = _dec_with((short, short, short, short), min_observations=60).test_heteroskedasticity('f')
    assert r['status'] == 'insufficient_data'
    assert r['df'] == 0
    assert r['n_obs'] == 12
    assert math.isnan(r['pvalue'])
    assert r['is_heteroskedastic'] is False


def test_t037_10_rolling_records():
    res = _dec_with(_CASES['H'][0], min_observations=60, window=60).rolling_decompose('f')
    assert set(res['records'].columns) == _ROLLING_COLUMNS
    assert len(res['records']) == T - 60 + 1
    assert res['summary']['n_windows'] == T - 60 + 1
    assert res['summary']['status'] == 'ok'
    assert set(res['summary'].keys()) == {
        'n_windows', 'pattern_counts', 'mean_trends', 'status',
    }
    assert set(res['summary']['pattern_counts'].keys()) == {
        'A', 'B', 'C', 'D', 'E', 'unclassified',
    }
    assert set(res['summary']['mean_trends'].keys()) == {
        'R_factor', 'IC', 'sigma_factor', 'sigma_R',
    }
    assert sum(res['summary']['pattern_counts'].values()) == len(res['records'])


def test_t037_11_rolling_expanding():
    expanding = _dec_with(
        _CASES['H'][0], min_observations=60, window=90, expanding=True,
    ).rolling_decompose('f')
    rolling = _dec_with(
        _CASES['H'][0], min_observations=60, window=90,
    ).rolling_decompose('f')
    assert expanding['summary']['n_windows'] == T - 60 + 1
    assert rolling['summary']['n_windows'] == T - 90 + 1
    assert expanding['records'].iloc[0]['n_obs'] == 60

    short_expanding = _dec_with(
        _CASES['H'][0], min_observations=60, window=300, expanding=True,
    ).rolling_decompose('f')
    assert short_expanding['summary']['n_windows'] == T - 60 + 1
    assert short_expanding['summary']['status'] == 'ok'


def test_t037_12_rolling_validation():
    with pytest.raises(ValueError):
        ThreeChannelDecomposition(enable=True, min_observations=60, window=50)
    dec = _dec_with(_CASES['H'][0])
    with pytest.raises(ValueError):
        dec.rolling_decompose('f')

    tiny = tuple(c.iloc[:12] for c in _CASES['H'][0])
    empty = _dec_with(tiny, min_observations=60, window=60).rolling_decompose('f')
    assert empty['summary']['n_windows'] == 0
    assert empty['summary']['status'] == 'insufficient_data'
    wide = _dec_with(_CASES['H'][0], min_observations=60, window=300).rolling_decompose('f')
    assert wide['summary']['n_windows'] == 0
    assert wide['summary']['status'] == 'insufficient_data'


def test_t037_13_negative_sigma_logs_finite():
    channels = (
        pd.Series(np.linspace(0.1, 0.2, T)),
        pd.Series(np.linspace(0.2, 0.3, T)),
        pd.Series(-np.linspace(0.1, 1.0, T)),
        pd.Series(-np.linspace(0.1, 0.5, T)),
    )
    dec = _dec_with(channels)
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        series = dec.decompose('f')
    for key in ('log_sigma_factor', 'log_sigma_R', 'log_residual'):
        assert np.isfinite(series[key]).all()


def test_t037_14_decompose_contract_guard():
    dec = _dec_with(_CASES['H'][0])
    assert set(dec.decompose('f').keys()) == _DECOMPOSE_KEYS

    disabled = ThreeChannelDecomposition(enable=False)
    _fit(disabled)
    assert disabled.decompose('f') == {}


def test_t037_15_error_status():
    dec = _dec_with(_CASES['H'][0])
    with patch(
        'factor_pipeline.backtest.three_channel_decomposition.het_white',
        side_effect=RuntimeError('boom'),
    ):
        r = dec.test_heteroskedasticity('f')
    assert r['status'] == 'error'
    assert math.isnan(r['pvalue'])
    assert math.isnan(r['statistic'])
    assert r['is_heteroskedastic'] is False


def test_t037_16_diagnostics_and_disabled_shape():
    dec = _dec_with(_CASES['H'][0], min_observations=60, window=60)
    diag = dec.get_diagnostics()
    assert diag['window'] == 60
    assert diag['expanding'] is False
    assert diag['n_rolling_decompositions'] == 0
    dec.rolling_decompose('f')
    assert dec.get_diagnostics()['n_rolling_decompositions'] == 1

    disabled = ThreeChannelDecomposition(enable=False)
    r = disabled.test_heteroskedasticity('f')
    assert set(r.keys()) == _RESULT_KEYS
    assert r['status'] == 'skipped'
    assert r['df'] == 0
    assert math.isnan(r['pvalue'])
    assert r['is_heteroskedastic'] is False
