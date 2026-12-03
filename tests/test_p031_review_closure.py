# -*- coding: utf-8 -*-
"""P-031: Claude 评审 4.3 / 4.4 / 4.5 遗留收口测试.

4.3 AET 死路径: nested_controls 未传 → selection_ratio=NaN/threat_tau=0.5
    仍以权重进入融合. 修复后: estimable=False → 退出融合并重归一化.
4.4 OOS 中性化: transform 遇 fit 未见日期 → 整行 NaN. 修复后按绑定
    industry_data 现算 dummies, 与纳入 fit 同日结果一致.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from factor_pipeline.adapters import NeutralizerAdapter
from factor_pipeline.modules.endogeneity_check import (
    AltonjiElderTaberChecker,
    EndogeneityThreatAssessor,
)
from factor_pipeline.pipelines_v2 import FactorProcessingPipelineV2, PipelineV2Config


def _make_factor_returns(n_t=60, n_n=40, seed=0, beta=0.5, noise=0.5):
    rng = np.random.default_rng(seed)
    f = rng.standard_normal((n_t, n_n))
    r = beta * f + noise * rng.standard_normal((n_t, n_n))
    return pd.DataFrame(f), pd.DataFrame(r)


# ============================================================
# 4.3 AET 可估计契约与融合排除
# ============================================================

class TestAetEstimability:
    def test_P31_1_default_excludes_aet_from_fusion(self):
        """P31-1: 无 controls/nested → AET 不可估计, 退出融合."""
        f_df, r_df = _make_factor_returns(seed=11)
        pipe = FactorProcessingPipelineV2(PipelineV2Config(
            enable_endogeneity_check=True,
            endogeneity_methods=['oster_delta', 'aet'],
        ))
        report = pipe.check_endogeneity(
            raw_factor_with_missing=f_df,
            imputed_factor=f_df,
            returns=r_df,
        )
        s2 = report['s2']
        assert s2['component_estimable']['aet'] is False
        assert s2['component_estimable']['oster_delta'] is True
        assert report['excluded_methods'] == ['aet']
        assert report['effective_weights'] == pytest.approx({
            'oster_delta': 1.0,
        })
        # τ 只由 Oster 决定 (不再被伪造的 AET 0.5 拉向 0.214)
        assert s2['final_threat_tau'] == pytest.approx(
            s2['component_taus']['oster_delta']
        )

    def test_P31_1b_assessor_skips_non_estimable(self):
        """P31-1b: assessor 跳过 estimable=False 并按剩余权重重归一化."""
        assessor = EndogeneityThreatAssessor()
        out = assessor.assess({
            'oster_delta': {'threat_tau': 0.2},
            'aet': {'threat_tau': 0.5, 'estimable': False},
        })
        assert out['final_threat_tau'] == pytest.approx(0.2)
        assert out['effective_weights'] == pytest.approx({'oster_delta': 1.0})
        assert out['excluded_methods'] == ['aet']
        assert out['component_estimable'] == {
            'oster_delta': True, 'aet': False,
        }

    def test_P31_2_nested_controls_restore_aet(self):
        """P31-2: 显式 controls + nested_controls → AET 参与, 权重 4/7 + 3/7."""
        f_df, r_df = _make_factor_returns(seed=12)
        rng = np.random.default_rng(13)
        controls = rng.standard_normal((f_df.shape[0], f_df.shape[1], 2))
        pipe = FactorProcessingPipelineV2(PipelineV2Config(
            enable_endogeneity_check=True,
            endogeneity_methods=['oster_delta', 'aet'],
        ))
        report = pipe.check_endogeneity(
            raw_factor_with_missing=f_df,
            imputed_factor=f_df,
            returns=r_df,
            controls=controls,
            aet_nested_controls=[[], [0], [0, 1]],
        )
        s2 = report['s2']
        assert s2['component_estimable']['aet'] is True
        assert report['excluded_methods'] == []
        assert report['effective_weights'] == pytest.approx({
            'oster_delta': 4.0 / 7.0, 'aet': 3.0 / 7.0,
        })
        assert 0.0 <= s2['final_threat_tau'] <= 1.0

    @pytest.mark.parametrize('nested', [
        [[], [0]],                 # 层级不足 (非 [M0,M1,M2])
        [[], [1], [0]],            # M1 不嵌套于 M2
        [[], [], [0]],             # M1 为空
        [[], [0], [0, 5]],         # 列索引越界 (K=2)
        [[0], [0], [0, 1]],        # M0 非空
    ])
    def test_P31_3_invalid_nesting_raises(self, nested):
        """P31-3: 非法嵌套契约 → ValueError."""
        rng = np.random.default_rng(14)
        f_df = pd.DataFrame(rng.standard_normal((80, 1)))
        r_df = pd.DataFrame(rng.standard_normal((80, 1)))
        controls = pd.DataFrame(rng.standard_normal((80, 2)))
        checker = AltonjiElderTaberChecker()
        with pytest.raises(ValueError):
            checker.fit(f_df, r_df, controls, nested_controls=nested)

    def test_P31_4_nested_without_controls_not_estimable(self):
        """P31-4: 只传 nested_controls 不传 controls → 不可估计, 不报错."""
        rng = np.random.default_rng(15)
        f_df = pd.DataFrame(rng.standard_normal((80, 1)))
        r_df = pd.DataFrame(rng.standard_normal((80, 1)))
        diag = AltonjiElderTaberChecker().fit(
            f_df, r_df, controls=None,
            nested_controls=[[], [0], [0, 1]],
        ).get_diagnostics()
        assert diag['estimable'] is False
        assert np.isnan(diag['selection_ratio'])

    def test_P31_4b_controls_panel_alignment(self):
        """P31-4b: (T,N,K) controls 与 valid 掩码对齐 (非前缀截断)."""
        rng = np.random.default_rng(16)
        T, N, K = 40, 6, 2
        f = rng.standard_normal((T, N))
        r = 0.5 * f + rng.standard_normal((T, N))
        controls = rng.standard_normal((T, N, K))
        # 在 (t=0, n=0) 注入缺失, 若按前缀截断会错位
        f[0, 0] = np.nan
        diag = AltonjiElderTaberChecker().fit(
            pd.DataFrame(f), pd.DataFrame(r), controls,
            nested_controls=[[], [0], [0, 1]],
        ).get_diagnostics()
        assert diag['estimable'] is True
        assert np.isfinite(diag['selection_ratio'])


# ============================================================
# 4.4 OOS 中性化: 未见日期现算 dummies
# ============================================================

class TestOosNeutralizer:
    @pytest.fixture
    def panel(self):
        rng = np.random.default_rng(21)
        dates = pd.date_range('2020-01-01', periods=6, freq='D')
        stocks = [f'S{i:02d}' for i in range(20)]
        factor = pd.DataFrame(
            rng.standard_normal((6, 20)), index=dates, columns=stocks,
        )
        industry = pd.Series(
            ['银行', '医药', '科技', '消费'] * 5, index=stocks,
        )
        return factor, industry

    def test_P31_5_unseen_dates_filled_and_match_fit(self, panel):
        """P31-5: fit 3 日 → transform 6 日; 后 3 日非 NaN 且与 fit 6 日一致."""
        factor, industry = panel

        short = NeutralizerAdapter()
        short.fit(factor.iloc[:3], industry_data=industry)
        out_short = short.transform(factor)

        full = NeutralizerAdapter()
        full.fit(factor, industry_data=industry)
        out_full = full.transform(factor)

        # 未见日期不再整行 NaN
        assert out_short.iloc[3:].notna().all().all(), (
            f"OOS 日期仍有 NaN: {out_short.iloc[3:].isna().sum().sum()}"
        )
        pd.testing.assert_frame_equal(out_short, out_full, atol=1e-12)

    def test_P31_6_cached_dates_unchanged(self, panel):
        """P31-6: 已缓存日期数值不变 (与全量 fit 的前 3 日一致)."""
        factor, industry = panel
        short = NeutralizerAdapter()
        short.fit(factor.iloc[:3], industry_data=industry)
        full = NeutralizerAdapter()
        full.fit(factor, industry_data=industry)
        pd.testing.assert_frame_equal(
            short.transform(factor.iloc[:3]),
            full.transform(factor.iloc[:3]),
            atol=1e-12,
        )
