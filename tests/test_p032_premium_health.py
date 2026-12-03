# -*- coding: utf-8 -*-
"""P-032: Premium health 口径校准 — T01-T13 (v3.11.4).

覆盖: 符号统计 (D2) / NW1994 滞后 (D3) / raw 衰减检测 (D1/D2) /
legacy 复现 / FM t (D4) / 分类阈值与降档 (D5/D6) / diagnose 契约 /
monkeypatch 兼容 / 退化输入.
"""
import numpy as np
import pandas as pd
import pytest

from factor_pipeline.modules.factor_health import (
    FM_T_INSIGNIFICANT,
    FM_T_STABLE,
    PremiumEstimator,
    SIGN_FLIP_MAX,
    SIGN_NONPOSITIVE_MAX,
    FactorHealthDiagnoser,
    _nw1994_lag,
    _premium_sign_stats,
)

NO_BP = {'has_breakpoint': False, 'breakpoint_confirmed': False,
         'breakpoint_gap_risk': False}

NEW_KEYS = ('decay_basis', 'decay_sign_anchor', 'decay_hac_lag',
            'decay_n_used', 'fm_t_stat', 'fm_t_basis', 'fm_t_n_valid',
            'fm_t_hac_lag', 'premium_sign_flip_rate',
            'premium_nonpositive_share', 'premium_sign_unstable')

OLD_KEYS = ('diagnosis', 'premium_health', 'return_type', 'premium_mean',
            'premium_std', 'has_breakpoint', 'breakpoint_idx',
            'mean_premium_pre_bp', 'mean_premium_post_bp', 'half_life',
            'chow_max_stat', 'chow_critical', 'breakpoint_sup_f_method',
            'breakpoint_mode', 'breakpoint_confirmed', 'breakpoint_material',
            'breakpoint_shift_ratio', 'n_breaks', 'breakpoints',
            'segment_means', 'segment_bounds', 'best_bic_m', 'best_lwz_m',
            'n_nan', 'n_gaps', 'max_gap_run', 'breakpoints_gap_missing',
            'gap_missing_at_bp', 'breakpoint_gap_risk', 'lambda_hat')

TD_KEYS = {'has_decay', 'half_life', 'decay_rate', 'decay_t_stat',
           'decay_p_value', 'decay_basis', 'decay_sign_anchor',
           'decay_sign_flip_rate', 'decay_nonpositive_share',
           'decay_sign_unstable', 'decay_hac_lag', 'decay_n_used'}


@pytest.fixture
def diag():
    return FactorHealthDiagnoser(bandwidth=12, alpha=0.05)


@pytest.fixture
def synthetic_panel():
    """T=120 / N=60 合成面板 (确定种子)."""
    rng = np.random.RandomState(11)
    T, N = 120, 60
    dates = pd.date_range('2015-01-01', periods=T, freq='ME')
    stocks = [f'S{i:02d}' for i in range(N)]
    factor = pd.DataFrame(rng.randn(T, N), index=dates, columns=stocks)
    ret = pd.DataFrame(0.02 * factor.values + rng.randn(T, N) * 0.05,
                       index=dates, columns=stocks)
    return factor, ret


# ---------------------------------------------------------------- T01
class TestT01SignStats:
    """D2: 符号锚定 + 非正占比 + 翻转率 (只计两端非零对)."""

    def test_anchor_by_median(self):
        assert _premium_sign_stats(np.array([0.01, 0.02, 0.03]))[
            'sign_anchor'] == 1
        assert _premium_sign_stats(np.array([-0.03, -0.01, -0.02]))[
            'sign_anchor'] == -1

    def test_empty_all_nan(self):
        s = _premium_sign_stats(np.array([np.nan, np.nan]))
        assert s['n_valid'] == 0
        assert s['sign_anchor'] == 1
        assert s['sign_flip_rate'] is None
        assert s['nonpositive_share'] is None
        assert s['sign_unstable'] is False

    def test_zero_not_double_counted(self):
        """零值不进 flip 配对, 由 nonpositive_share 捕获."""
        y = np.array([0.01, 0.0, -0.01, 0.0, 0.01])
        s = _premium_sign_stats(y)
        assert s['sign_flip_rate'] == 0.0        # 无「两端非零」相邻对
        assert s['nonpositive_share'] == pytest.approx(3.0 / 5.0)
        assert s['sign_unstable'] is True

    def test_nonpositive_boundary_not_strict(self):
        """nonpositive == 0.25 不触发 (严格 >)."""
        y = np.array([0.01, 0.02, 0.03, 0.04, 0.05, 0.06, -0.01, -0.02])
        s = _premium_sign_stats(y)
        assert s['nonpositive_share'] == pytest.approx(SIGN_NONPOSITIVE_MAX)
        assert s['sign_flip_rate'] < SIGN_FLIP_MAX
        assert s['sign_unstable'] is False

    def test_flip_rate_boundary_not_strict(self):
        """flip == 0.30 不触发; nonpositive < 0.25 隔离翻转门."""
        sgn = np.ones(21)
        sgn[[5, 6, 7, 12, 17]] = -1.0           # 6 次翻转 / 20 对
        s = _premium_sign_stats(sgn * 0.01)
        assert s['sign_flip_rate'] == pytest.approx(SIGN_FLIP_MAX)
        assert s['nonpositive_share'] < SIGN_NONPOSITIVE_MAX
        assert s['sign_unstable'] is False

    def test_flip_gate_alone_triggers(self):
        sgn = np.ones(21)
        sgn[[5, 6, 10, 15, 18]] = -1.0           # 8 次翻转 / 20 对 = 0.40
        s = _premium_sign_stats(sgn * 0.01)
        assert s['sign_flip_rate'] == pytest.approx(0.40)
        assert s['nonpositive_share'] < SIGN_NONPOSITIVE_MAX
        assert s['sign_unstable'] is True


# ---------------------------------------------------------------- T02
class TestT02NWLag:
    """D3: NW1994 自动滞后 (单一来源)."""

    @pytest.mark.parametrize('n,expected', [(72, 3), (120, 4), (250, 4),
                                            (500, 5), (1, 1), (0, 1)])
    def test_values(self, n, expected):
        assert _nw1994_lag(n) == expected


# ---------------------------------------------------------------- T03
def test_t03_constant_positive_no_decay(diag):
    rng = np.random.RandomState(3)
    y = 0.05 + 0.005 * rng.randn(120)
    td = diag._detect_decay(y)
    assert td['has_decay'] is False
    assert td['decay_basis'] == 'raw'
    assert td['decay_sign_anchor'] == 1
    assert td['decay_sign_unstable'] is False
    assert td['decay_n_used'] > 0


# ---------------------------------------------------------------- T04
def test_t04_positive_decay_half_life(diag):
    rng = np.random.RandomState(4)
    T = 120
    y = 0.05 * 0.97 ** np.arange(T) * np.exp(0.05 * rng.randn(T))
    td = diag._detect_decay(y)
    assert td['has_decay'] is True
    assert td['half_life'] == pytest.approx(22.76, abs=3.0)
    assert td['decay_basis'] == 'raw'
    assert td['decay_sign_anchor'] == 1
    assert td['decay_hac_lag'] == _nw1994_lag(td['decay_n_used'])


# ---------------------------------------------------------------- T05
def test_t05_negative_premium_decays_to_zero(diag):
    rng = np.random.RandomState(5)
    T = 120
    y = -0.05 * 0.97 ** np.arange(T) * np.exp(0.05 * rng.randn(T))
    td = diag._detect_decay(y)
    assert td['decay_sign_anchor'] == -1
    assert td['has_decay'] is True
    assert td['half_life'] == pytest.approx(22.76, abs=3.0)


# ---------------------------------------------------------------- T06
def test_t06_zero_mean_variance_shrink_not_decay(diag):
    """旧口径 abs 折叠会误判 TD; 新口径符号门直接拦截."""
    rng = np.random.RandomState(6)
    T = 120
    y = rng.randn(T) * np.linspace(0.08, 0.01, T)
    td = diag._detect_decay(y)
    assert td['decay_sign_unstable'] is True
    assert td['has_decay'] is False
    assert td['half_life'] is None
    assert td['decay_n_used'] == 0


# ---------------------------------------------------------------- T07
def test_t07_sign_flip_not_decay_not_stable(diag):
    rng = np.random.RandomState(7)
    y = np.concatenate([0.03 + 0.005 * rng.randn(60),
                        -0.03 + 0.005 * rng.randn(60)])
    td = diag._detect_decay(y)
    assert td['decay_sign_unstable'] is True
    assert td['has_decay'] is False
    assert td['half_life'] is None
    label = diag._classify_premium_health(y, NO_BP, td)
    assert label != 'stable'


# ---------------------------------------------------------------- T08
def test_t08_legacy_abs_reproducible(diag):
    """legacy_abs 精确复现旧口径 (abs + min(4,n//4)); raw 对正序列同值."""
    T = 120
    y = 0.05 * 0.97 ** np.arange(T)
    legacy = diag._detect_decay(y, mode='legacy_abs')
    raw = diag._detect_decay(y)
    assert legacy['decay_basis'] == 'legacy_abs'
    assert legacy['has_decay'] is True
    assert legacy['decay_hac_lag'] == min(4, T // 4)
    expected_hl = np.log(2.0) / (-np.log(0.97))
    assert legacy['half_life'] == pytest.approx(expected_hl, rel=1e-9)
    assert raw['half_life'] == pytest.approx(legacy['half_life'], rel=1e-9)

    with pytest.raises(ValueError):
        diag._detect_decay(y, mode='bad_mode')


# ---------------------------------------------------------------- T09
def test_t09_fm_t_matches_hac_formula(diag):
    rng = np.random.RandomState(9)
    T = 120
    b = np.zeros(T)
    b[0] = 0.02
    for i in range(1, T):
        b[i] = 0.02 + 0.5 * (b[i - 1] - 0.02) + rng.randn() * 0.01

    fm = diag._premium_fm_t(b)
    n = int(np.isfinite(b).sum())
    q = _nw1994_lag(n)
    omega = PremiumEstimator._hac_long_run_variance(b, q)
    expected = float(np.mean(b) / np.sqrt(omega / n))
    assert fm['fm_t_stat'] == pytest.approx(expected, rel=1e-12)
    assert fm['fm_t_hac_lag'] == q
    assert fm['fm_t_n_valid'] == n
    assert fm['fm_t_basis'] == 'raw'


# ---------------------------------------------------------------- T10
class TestT10Classify:
    """D5/D6: 阈值 2/1 不变; 符号不稳定 stable → suspect."""

    def test_threshold_constants(self):
        assert FM_T_STABLE == 2.0
        assert FM_T_INSIGNIFICANT == 1.0

    def test_high_t_but_unstable_downgraded(self, diag):
        y = np.tile([0.05, -0.01], 100)
        stats = _premium_sign_stats(y)
        fm = diag._premium_fm_t(y)
        assert stats['sign_unstable'] is True
        assert abs(fm['fm_t_stat']) > FM_T_STABLE
        label = diag._classify_premium_health(y, NO_BP, {'has_decay': False},
                                              sign_stats=stats, fm_t=fm)
        assert label == 'suspect'

    def test_zero_mean_insignificant(self, diag):
        y = np.tile([0.01, -0.01], 100)
        fm = diag._premium_fm_t(y)
        assert abs(fm['fm_t_stat']) <= FM_T_INSIGNIFICANT
        label = diag._classify_premium_health(y, NO_BP, {'has_decay': False})
        assert label == 'insignificant'


# ---------------------------------------------------------------- T11
def test_t11_diagnose_contract(diag, synthetic_panel):
    factor, ret = synthetic_panel
    res = diag.diagnose(factor, ret, return_type='static')
    assert len(res) == 41
    for k in OLD_KEYS:
        assert k in res, f'missing legacy key: {k}'
    for k in NEW_KEYS:
        assert k in res, f'missing P-032 key: {k}'
    assert res['premium_health'] in ('stable', 'suspect', 'insignificant',
                                     'TD', 'ES', 'ES+TD')
    assert res['decay_basis'] == 'raw'
    assert res['fm_t_basis'] == 'raw'
    assert isinstance(res['lambda_hat'], np.ndarray)
    assert 0 <= res['fm_t_n_valid'] <= 120
    assert 0 <= res['decay_n_used'] <= 120
    assert res['fm_t_hac_lag'] == _nw1994_lag(res['fm_t_n_valid'])


# ---------------------------------------------------------------- T12
def test_t12_monkeypatch_single_arg_compatible(synthetic_panel):
    factor, ret = synthetic_panel
    d = FactorHealthDiagnoser(bandwidth=12, alpha=0.05)
    d._detect_decay = lambda y: {'has_decay': True, 'half_life': 10.0}
    res = d.diagnose(factor, ret, return_type='static')
    assert res['half_life'] == 10.0
    assert res['premium_health'] in ('TD', 'ES+TD')
    assert res['decay_basis'] == 'raw'          # 缺键时默认
    assert res['decay_sign_anchor'] is None
    assert res['decay_n_used'] == 0
    assert len(res) == 41


# ---------------------------------------------------------------- T13
class TestT13Degenerate:
    def test_short_sample(self, diag):
        td = diag._detect_decay(np.full(20, 0.01))
        assert set(td) == TD_KEYS
        assert td['has_decay'] is False
        assert td['half_life'] is None
        assert td['decay_n_used'] == 0
        assert td['decay_basis'] == 'raw'

    def test_all_nan(self, diag):
        td = diag._detect_decay(np.full(60, np.nan))
        assert set(td) == TD_KEYS
        assert td['has_decay'] is False
        assert td['decay_n_used'] == 0

    def test_zero_variance(self, diag):
        td = diag._detect_decay(np.zeros(60))
        assert set(td) == TD_KEYS
        assert td['has_decay'] is False
        assert td['half_life'] is None
        assert td['decay_sign_unstable'] is True

    def test_fm_t_small_n(self, diag):
        fm = diag._premium_fm_t(np.array([0.01]))
        assert fm['fm_t_stat'] is None
        assert fm['fm_t_n_valid'] == 1
        assert fm['fm_t_hac_lag'] is None

    def test_classify_small_n(self, diag):
        assert diag._classify_premium_health(
            np.full(5, 0.01), NO_BP, {'has_decay': False}) == 'suspect'

    def test_classify_zero_variance(self, diag):
        assert diag._classify_premium_health(
            np.zeros(30), NO_BP, {'has_decay': False}) == 'suspect'
