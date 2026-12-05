# -*- coding: utf-8 -*-
"""P-045 modules 统计实现缺陷批次 红→绿测试 (T045-1~15).

T045-16 为全量回归命令, 不在文件内.
"""
import inspect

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
        f_df, pd.DataFrame(r), pd.DataFrame(controls)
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
