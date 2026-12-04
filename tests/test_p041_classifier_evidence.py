# -*- coding: utf-8 -*-
"""P-041 生产分类决策统计证据接入 — TDD 测试（T041-1 ~ T041-15）。

红→绿纪律：本文件先在未实现 `evidence()` / 仲裁分支的版本上失败。
"""

import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from factor_pipeline.modules.statistical_classifier import (
    StatisticalClassifier,
    StatEvidence,
)
from factor_pipeline.modules.factor_fingerprint import (
    AdaptiveFactorClassifier,
    ClassificationConfig,
    ClassificationResult,
    FactorFingerprint,
    FactorType,
)
from factor_pipeline.pipelines_v2 import (
    FactorProcessingPipelineV2,
    FactorRoutingRecord,
    PipelineV2Config,
)

_REPO_ROOT = os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))


# =============================================================================
# 工具：3.12.1 旧 classify 的独立参考副本（T041-1）
# =============================================================================

def _legacy_vote(is_stationary, vr_rejects):
    n_static = int(np.sum(vr_rejects & is_stationary))
    n_dynamic = int(np.sum(~vr_rejects & is_stationary))
    n_mixed = int(np.sum(~is_stationary))
    if n_static > max(n_dynamic, n_mixed):
        return "static"
    if n_dynamic > max(n_static, n_mixed):
        return "dynamic"
    return "mixed"


def _legacy_classify(sc, df):
    arr = df.values
    T, N = arr.shape
    if T < sc.vr_q * 2 or N < 10:
        return "static"
    _vr, _z1, z2 = sc._panel_variance_ratio(arr, sc.vr_q)
    vr_rejects = (2 * norm.cdf(-np.abs(z2))) < sc.alpha
    tau_df = sc._compute_panel_df_tau(arr)
    tau_crit = sc._df_critical_value(T, sc.alpha)
    return _legacy_vote(tau_df < tau_crit, vr_rejects)


def _panel(seed, T=60, N=20, phi=0.6):
    rng = np.random.default_rng(seed)
    x = np.zeros((T, N))
    eps = rng.normal(0.0, 1.0, (T, N))
    for t in range(1, T):
        x[t] = phi * x[t - 1] + eps[t]
    return pd.DataFrame(x)


def _evidence(vote_label="static", eligible=True, reason="ok",
              tau=-2.9, z2=2.5, n=20):
    tau_arr = np.full(n, tau, dtype=float)
    z2_arr = np.full(n, z2, dtype=float)
    stat = np.full(n, bool(tau < -2.8736))
    rej = np.full(n, bool(vote_label == "static"))
    return StatEvidence(
        tau_mu=tau_arr, vr_z2=z2_arr, is_stationary=stat,
        vr_rejects=rej, tau_crit=-2.8736,
        vote_label=vote_label if eligible else None,
        eligible=eligible, reason=reason)


# =============================================================================
# T041-1 / T041-2：统计层重构不回归 + 读数一致
# =============================================================================

def test_t041_1_classify_refactor_no_regression():
    sc = StatisticalClassifier()
    cases = []
    for i, phi in enumerate((0.0, 0.3, 0.6, 0.9, 0.98)):
        for T in (10, 12, 40, 120):
            for N in (10, 20):
                cases.append((i, T, N, phi))
    assert len(cases) == 40
    for i, T, N, phi in cases:
        df = _panel(seed=100 + i * 7, T=T, N=N, phi=phi)
        assert sc.classify(df) == _legacy_classify(sc, df), (T, N, phi)


def test_t041_2_evidence_readings_consistent():
    sc = StatisticalClassifier()
    df = _panel(seed=31, T=80, N=25, phi=0.55)
    ev = sc.evidence(df)
    arr = df.values
    _vr, _z1, z2 = sc._panel_variance_ratio(arr, sc.vr_q)
    tau = sc._compute_panel_df_tau(arr)
    assert ev.eligible is True
    assert ev.vote_label == sc.classify(df)
    assert np.allclose(ev.tau_mu, tau, equal_nan=True)
    assert np.allclose(ev.vr_z2, z2, equal_nan=True)


# =============================================================================
# T041-3 ~ T041-7：分类器仲裁
# =============================================================================

def test_t041_3_outside_zone_unchanged():
    clf = AdaptiveFactorClassifier()
    for ar1, prior in ((0.30, FactorType.DYNAMIC), (0.85, FactorType.STATIC)):
        fp = FactorFingerprint(ar1_median=ar1)
        res = clf.classify(fp, _evidence(vote_label="mixed"))
        assert res.primary_type == prior  # 证据不得改写区外标签
        assert res.label_source == "prior"
        assert res.stat_test_status == "run"  # 已计算，读数可披露
        assert res.prior_type == prior


def test_t041_4_in_zone_static_rewrite():
    clf = AdaptiveFactorClassifier()
    fp = FactorFingerprint(ar1_median=0.60)
    res = clf.classify(fp, _evidence(vote_label="static", tau=-4.0, z2=3.0))
    assert res.primary_type == FactorType.STATIC
    assert res.prior_type == FactorType.MIXED
    assert res.label_source == "stat_test"
    assert res.stat_test_status == "run"
    assert res.primary_prob == clf._soft_classify(0.60)["static"]
    assert res.tau_mu is not None and res.vr_z2 is not None


def test_t041_5_in_zone_dynamic_rewrite():
    clf = AdaptiveFactorClassifier()
    fp = FactorFingerprint(ar1_median=0.60)
    res = clf.classify(fp, _evidence(vote_label="dynamic", tau=-1.0, z2=0.2))
    assert res.primary_type == FactorType.DYNAMIC
    assert res.prior_type == FactorType.MIXED
    assert res.label_source == "stat_test"
    assert res.primary_prob == clf._soft_classify(0.60)["dynamic"]


def test_t041_6_in_zone_mixed_confirmed():
    clf = AdaptiveFactorClassifier()
    fp = FactorFingerprint(ar1_median=0.60)
    prior_prob = clf._soft_classify(0.60)["mixed"]
    res = clf.classify(fp, _evidence(vote_label="mixed", tau=-2.0, z2=1.0))
    assert res.primary_type == FactorType.MIXED
    assert res.label_source == "stat_test"  # 区内统计确认，一律标注
    assert res.primary_prob == prior_prob


def test_t041_7_not_testable_keeps_prior():
    sc = StatisticalClassifier()
    short = sc.evidence(_panel(seed=5, T=8, N=20, phi=0.6))
    assert short.eligible is False
    assert short.reason in ("too_short", "too_few_columns")
    assert short.vote_label is None

    few = sc.evidence(_panel(seed=6, T=60, N=5, phi=0.6))
    assert few.eligible is False

    clf = AdaptiveFactorClassifier()
    fp = FactorFingerprint(ar1_median=0.60)
    res = clf.classify(fp, short)
    assert res.primary_type == FactorType.MIXED
    assert res.label_source == "prior"
    assert res.stat_test_status == "not_testable"
    assert res.tau_mu is None and res.vr_z2 is None

    # 缺属性（版本不匹配）→ 按不可用处理
    res2 = clf.classify(fp, object())
    assert res2.stat_test_status == "not_testable"
    assert res2.label_source == "prior"


# =============================================================================
# T041-8 / T041-9：向后兼容与词表
# =============================================================================

def test_t041_8_backward_compat():
    r = ClassificationResult(primary_type=FactorType.MIXED, primary_prob=0.5)
    assert r.prior_type is None
    assert r.prior_prob == 0.0
    assert r.tau_mu is None and r.vr_z2 is None
    assert r.stat_test_status == "not_run"
    assert r.label_source == "prior"

    clf = AdaptiveFactorClassifier()
    nan_res = clf.classify(FactorFingerprint(ar1_median=np.nan), _evidence())
    assert nan_res.primary_type == FactorType.UNKNOWN
    assert nan_res.stat_test_status == "not_run"


def test_t041_9_factor_type_vocabulary():
    assert {t.value for t in FactorType} == {
        "static", "dynamic", "mixed", "unknown"}


# =============================================================================
# T041-10：汇总列
# =============================================================================

def test_t041_10_summary_new_columns():
    clf = AdaptiveFactorClassifier()
    fp = FactorFingerprint(ar1_median=0.60)
    res = clf.classify(fp, _evidence(vote_label="static", tau=-4.0, z2=3.0))
    df = clf.get_classification_summary({"f1": res})
    for col in ("prior_type", "tau_mu", "vr_z2",
                "stat_test_status", "label_source"):
        assert col in df.columns
    assert list(df.columns[:7]) == [
        "factor_name", "primary_type", "primary_prob", "secondary_type",
        "secondary_prob", "confidence", "is_hard"]

    pipe = FactorProcessingPipelineV2()
    pipe.factor_classifications = {"f1": res}
    sdf = pipe.get_classification_summary()
    for col in ("prior_type", "tau_mu", "vr_z2",
                "stat_test_status", "label_source"):
        assert col in sdf.columns
    assert list(sdf.columns[:9]) == [
        "factor_name", "primary_type", "primary_prob", "secondary_type",
        "secondary_prob", "confidence", "is_hard", "execution_pipe_type",
        "sampling_frequency"]


# =============================================================================
# T041-11：快照工件
# =============================================================================

def test_t041_11_boundary_snapshot_artifact():
    script = os.path.join(_REPO_ROOT, "scripts", "p041_boundary_snapshot.py")
    proc = subprocess.run([sys.executable, script], cwd=_REPO_ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr

    json_path = os.path.join(_REPO_ROOT, "out",
                             "p041_boundary_before_after.json")
    with open(json_path, "r", encoding="utf-8") as f:
        artifact = json.load(f)
    assert len(artifact["rows"]) == 3
    required = {
        "factor", "ar1_median", "in_zone", "tau_mu", "vr_z2", "tau_crit",
        "is_stationary", "vr_rejects", "prior_type", "prior_prob",
        "after_type", "label_source", "reason",
    }
    for row in artifact["rows"]:
        assert required <= set(row)

    md_path = os.path.join(_REPO_ROOT, "out",
                           "p041_boundary_before_after.md")
    assert os.path.exists(md_path)


# =============================================================================
# T041-12 ~ T041-15：编排接线
# =============================================================================

def test_t041_12_routing_record_unchanged():
    expected = {
        "factor_name", "pipeline_mode", "execution_pipe_type",
        "diagnostic_type", "diagnostic_prob", "diagnostic_confidence",
        "ar1_median", "fingerprint_meta",
    }
    assert set(FactorRoutingRecord.__dataclass_fields__) == expected

    rng = np.random.default_rng(3)
    dates = pd.date_range("2024-01-01", periods=40, freq="B")
    data = pd.DataFrame(rng.normal(size=(40, 15)), index=dates,
                        columns=[f"s{i}" for i in range(15)])
    pipe = FactorProcessingPipelineV2(PipelineV2Config())
    pipe.fit({"f1": data})
    rec = pipe.factor_routing["f1"]
    # unified → static；标签不参与路由（INV-6）
    assert rec.execution_pipe_type == "static"
    assert rec.pipeline_mode == "unified"


def _fingerprints_and_data():
    fps = {"f1": FactorFingerprint(ar1_median=0.62),
           "f2": FactorFingerprint(ar1_median=0.30)}
    data = {"f1": _panel(seed=11, T=60, N=20, phi=0.7),
            "f2": _panel(seed=12, T=60, N=20, phi=0.1)}
    return fps, data


def test_t041_13_fusion_path_not_applied():
    pipe = FactorProcessingPipelineV2(PipelineV2Config())
    fps, data = _fingerprints_and_data()
    out = pipe._classify_diagnostics(
        fps, {"f1": "动量因子", "f2": "反转因子"}, {}, data)
    assert out
    for res in out.values():
        assert res.stat_test_status == "not_applied"
        assert res.tau_mu is None and res.vr_z2 is None


def test_t041_14_switch_off_matches_legacy():
    pipe = FactorProcessingPipelineV2(
        PipelineV2Config(enable_stat_evidence=False))
    fps, data = _fingerprints_and_data()
    got = pipe._classify_diagnostics(fps, None, {}, data)
    base = AdaptiveFactorClassifier(pipe.config.classification) \
        .batch_classify(fps)
    assert {k: v.primary_type for k, v in got.items()} == \
        {k: v.primary_type for k, v in base.items()}
    for res in got.values():
        assert res.stat_test_status == "not_run"


def test_t041_a3_threshold_read_from_config():
    # Step 10 A-3 / INV-4：仲裁区边界机械断言——同一指纹 + 同一证据，仅改
    # config 阈值即改变区间归属（生产代码无 0.40/0.80 字面量）。
    # 注：dynamic_ar1_threshold 同时决定软先验形状，故区外断言只锁
    # 「不改写」（label_source=prior、primary==prior），不锁具体标签。
    ev = _evidence(vote_label="static", tau=-4.0, z2=3.0)
    fp = FactorFingerprint(ar1_median=0.62)

    base = AdaptiveFactorClassifier().classify(fp, ev)
    assert base.label_source == "stat_test"        # 默认 (0.40,0.80) 区内
    assert base.primary_type == FactorType.STATIC

    clf = AdaptiveFactorClassifier(
        ClassificationConfig(dynamic_ar1_threshold=0.70))
    res = clf.classify(fp, ev)
    assert res.label_source == "prior"             # 0.62 < 0.70 → 区外不改写
    assert res.primary_type == res.prior_type
    assert res.stat_test_status == "run"           # 证据已算，读数仍披露


def test_t041_15_evidence_exception_caught(monkeypatch, caplog):
    import logging

    pipe = FactorProcessingPipelineV2(PipelineV2Config())
    fps, data = _fingerprints_and_data()

    def _boom(_df):
        raise RuntimeError("evidence boom")

    monkeypatch.setattr(pipe._stat_classifier, "evidence", _boom)
    with caplog.at_level(logging.WARNING):
        out = pipe._classify_diagnostics(fps, None, {}, data)

    assert set(out) == set(fps)  # fit 不中断
    for name, res in out.items():
        assert res.primary_type == \
            AdaptiveFactorClassifier().classify(fps[name]).primary_type
        assert res.stat_test_status == "not_run"
    assert any("evidence boom" in r.message for r in caplog.records)


# =============================================================================
# P-3 / E-3：口径补充
# =============================================================================

def test_t041_p3_outside_zone_zero_compute(monkeypatch):
    pipe = FactorProcessingPipelineV2(PipelineV2Config())
    fps = {"in": FactorFingerprint(ar1_median=0.62),
           "out": FactorFingerprint(ar1_median=0.30)}
    data = {"in": _panel(seed=21, T=60, N=20, phi=0.7),
            "out": _panel(seed=22, T=60, N=20, phi=0.1)}
    calls = []
    original = pipe._stat_classifier.evidence

    def _count(df):
        calls.append(1)
        return original(df)

    monkeypatch.setattr(pipe._stat_classifier, "evidence", _count)
    out = pipe._classify_diagnostics(fps, None, {}, data)
    assert len(calls) == 1  # 区外因子零计算
    assert out["out"].label_source == "prior"


def test_t041_e3_non_finite_panel():
    sc = StatisticalClassifier()
    df = pd.DataFrame(np.full((60, 20), np.nan))
    ev = sc.evidence(df)
    assert ev.eligible is False
    assert ev.reason == "non_finite"
    assert ev.vote_label is None
    assert sc.classify(df) == "static"  # 早退旧语义（INV-9）
