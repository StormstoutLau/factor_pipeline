# -*- coding: utf-8 -*-
"""P-036: 统计口径三缺陷 — T036-1~13 + T036-16 (v3.11.7).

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
    # 构造：col2 == col1（浮点精确共线 → Σ̂ 奇异）+ 前 2 行缺第 4 列
    # （引入缺失、产生 2 个模式）；两个模式的 Σ_g 均奇异 → d²/df 同删
    # → df=0 → p=NaN。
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
