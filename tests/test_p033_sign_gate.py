# -*- coding: utf-8 -*-
"""P-033: 符号门噪声稳健化 — T033-1~12 (v3.11.6).

门统计对象由 raw β_t 改为平滑 λ̂; 阈值 0.25/0.30 继承;
拟合基准仍为 raw β_t; legacy_abs 零变更.
"""
import numpy as np
import pandas as pd
import pytest

from factor_pipeline.modules.factor_health import (
    SIGN_FLIP_MAX,
    SIGN_NONPOSITIVE_MAX,
    FactorHealthDiagnoser,
    _premium_sign_stats,
)

NO_BP = {'has_breakpoint': False, 'breakpoint_confirmed': False,
         'breakpoint_gap_risk': False}

TD_KEYS = {'has_decay', 'half_life', 'decay_rate', 'decay_t_stat',
           'decay_p_value', 'decay_basis', 'decay_sign_anchor',
           'decay_sign_flip_rate', 'decay_nonpositive_share',
           'decay_sign_unstable', 'decay_hac_lag', 'decay_n_used'}


@pytest.fixture
def diag():
    return FactorHealthDiagnoser(bandwidth=12, alpha=0.05)


def _panel(seed=11, T=120, N=60):
    rng = np.random.RandomState(seed)
    dates = pd.date_range('2015-01-01', periods=T, freq='ME')
    stocks = [f'S{i:02d}' for i in range(N)]
    factor = pd.DataFrame(rng.randn(T, N), index=dates, columns=stocks)
    ret = pd.DataFrame(0.02 * factor.values + rng.randn(T, N) * 0.05,
                       index=dates, columns=stocks)
    return factor, ret


def test_t033_1_gate_basis_is_smoothed(diag):
    """raw 符号每期翻转, 平滑 λ̂ 稳定 → 门不触发."""
    T = 120
    y = 0.02 + 0.05 * np.tile([1.0, -1.0], T // 2)
    assert _premium_sign_stats(y)['sign_unstable'] is True
    td = diag._detect_decay(y)
    assert td['decay_sign_unstable'] is False
    assert td['decay_sign_anchor'] == 1


def test_t033_2_threshold_inheritance(diag):
    """常量不变; OR 结构不变 (nonpos 单独越线即触发)."""
    assert SIGN_NONPOSITIVE_MAX == 0.25
    assert SIGN_FLIP_MAX == 0.30
    y = np.concatenate([np.full(70, 0.01), np.full(40, -0.01),
                        np.full(10, 0.01)])
    s = _premium_sign_stats(y)
    assert s['nonpositive_share'] == pytest.approx(40.0 / 120.0)
    assert s['sign_flip_rate'] == pytest.approx(2.0 / 119.0)
    assert s['sign_unstable'] is True


def test_t033_3_p032_direct_call_compat(diag):
    """P-032 T04/T05/T06/T07/T13 语义保持 (bw=12)."""
    rng = np.random.RandomState(4)
    y = 0.05 * 0.97 ** np.arange(120) * np.exp(0.05 * rng.randn(120))
    td = diag._detect_decay(y)
    assert td['has_decay'] is True
    assert td['half_life'] == pytest.approx(22.76, abs=3.0)
    assert td['decay_sign_unstable'] is False

    rng = np.random.RandomState(5)
    y = -0.05 * 0.97 ** np.arange(120) * np.exp(0.05 * rng.randn(120))
    td = diag._detect_decay(y)
    assert td['decay_sign_anchor'] == -1
    assert td['has_decay'] is True

    rng = np.random.RandomState(6)
    y = rng.randn(120) * np.linspace(0.08, 0.01, 120)
    td = diag._detect_decay(y)
    assert td['decay_sign_unstable'] is True
    assert td['has_decay'] is False

    rng = np.random.RandomState(7)
    y = np.concatenate([0.03 + 0.005 * rng.randn(60),
                        -0.03 + 0.005 * rng.randn(60)])
    td = diag._detect_decay(y)
    assert td['decay_sign_unstable'] is True
    assert td['has_decay'] is False

    td = diag._detect_decay(np.zeros(60))
    assert td['decay_sign_unstable'] is True
    assert td['half_life'] is None


def test_t033_4_fit_basis_is_raw(diag):
    """decay_n_used 由 raw β_t 计算, 不是 λ̂ 正计数."""
    T = 120
    y = 0.02 + 0.05 * np.tile([1.0, -1.0], T // 2)
    td = diag._detect_decay(y)
    assert td['decay_sign_anchor'] == 1
    expected_raw = int(np.sum(np.asarray(y) > 1e-12))
    assert expected_raw == 60
    assert td['decay_n_used'] == expected_raw
    assert td['decay_n_used'] != int(np.isfinite(y).sum())   # 120


def test_t033_5_single_source_consistency(diag):
    """diagnose 的 premium_sign_* 与 _detect_decay 的 decay_sign_* 逐值一致."""
    factor, ret = _panel()
    res = diag.diagnose(factor, ret, return_type='static')
    td = diag._detect_decay(diag.estimator._beta_raw)
    assert res['premium_sign_flip_rate'] == td['decay_sign_flip_rate']
    assert res['premium_nonpositive_share'] == td['decay_nonpositive_share']
    assert res['premium_sign_unstable'] == td['decay_sign_unstable']


def test_t033_6_keys_unchanged(diag):
    factor, ret = _panel()
    res = diag.diagnose(factor, ret, return_type='static')
    assert len(res) == 41
    assert res['premium_health'] in ('ES', 'TD', 'ES+TD', 'stable',
                                     'suspect', 'insignificant')
    td = diag._detect_decay(diag.estimator._beta_raw)
    assert set(td) == TD_KEYS


def test_t033_7_legacy_abs_no_smoothing(diag, monkeypatch):
    """legacy_abs 不调用平滑; raw 调用 (证明平滑只在 raw)."""
    def _raise(*args, **kwargs):
        raise AssertionError('_smooth_betas must not be called')

    y = 0.05 * 0.97 ** np.arange(120)
    monkeypatch.setattr(diag.estimator, '_smooth_betas', _raise)
    legacy = diag._detect_decay(y, mode='legacy_abs')
    assert legacy['decay_basis'] == 'legacy_abs'
    assert legacy['has_decay'] is True
    with pytest.raises(AssertionError):
        diag._detect_decay(y)


def test_t033_8_smooth_all_nan_falls_back_raw(diag, monkeypatch):
    """平滑全 NaN → 门统计回退 raw, 不静默放行."""
    rng = np.random.RandomState(6)
    y = rng.randn(120) * np.linspace(0.08, 0.01, 120)
    monkeypatch.setattr(diag.estimator, '_smooth_betas',
                        lambda arr: np.full(len(arr), np.nan))
    td = diag._detect_decay(y)
    raw = _premium_sign_stats(y)
    assert td['decay_sign_flip_rate'] == pytest.approx(raw['sign_flip_rate'])
    assert td['decay_nonpositive_share'] == pytest.approx(
        raw['nonpositive_share'])
    assert td['decay_sign_unstable'] is raw['sign_unstable']
    assert td['has_decay'] is False


def test_t033_9_short_and_all_nan_early_exit(diag, monkeypatch):
    """n_valid<30 / 全 NaN 在平滑前早退."""
    def _raise(*args, **kwargs):
        raise AssertionError('_smooth_betas must not be called')

    monkeypatch.setattr(diag.estimator, '_smooth_betas', _raise)
    for y in (np.full(20, 0.01), np.full(60, np.nan)):
        td = diag._detect_decay(y)
        assert td['has_decay'] is False
        assert td['half_life'] is None
        assert td['decay_n_used'] == 0
        assert td['decay_sign_unstable'] is False


def test_t033_10_sign_switch_unstable_not_td(diag):
    """+0.03 → -0.03 阶跃: 符号不稳定, 不判 TD, 不判 stable."""
    rng = np.random.RandomState(10)
    y = np.concatenate([0.03 + 0.005 * rng.randn(60),
                        -0.03 + 0.005 * rng.randn(60)])
    td = diag._detect_decay(y)
    assert td['decay_sign_unstable'] is True
    assert td['has_decay'] is False
    assert td['half_life'] is None
    assert diag._classify_premium_health(y, NO_BP, td) != 'stable'


def test_t033_11_object_difference_stable_noisy(diag):
    """低信噪比: raw 门触发, λ̂ 门放行 (对象差异的正面用例)."""
    rng = np.random.RandomState(11)
    y = 0.02 + 0.03 * rng.randn(120)
    assert _premium_sign_stats(y)['sign_unstable'] is True
    td = diag._detect_decay(y)
    assert td['decay_sign_unstable'] is False
    assert td['decay_sign_anchor'] == 1


def test_t033_12_zero_and_constant(diag):
    """零序列 gate 触发; 非零常数不触发 (走拟合)."""
    td = diag._detect_decay(np.zeros(60))
    assert td['decay_sign_unstable'] is True
    assert td['half_life'] is None

    td = diag._detect_decay(np.full(60, 0.01))
    assert td['decay_sign_unstable'] is False
