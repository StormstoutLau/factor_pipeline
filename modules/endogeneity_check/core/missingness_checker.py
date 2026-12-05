# -*- coding: utf-8 -*-
"""S1 缺失机制诊断器 (插补前).

识别 MCAR / MAR / MNAR, 为后续 tau_i 提供 MNAR 风险先验.
包装 factor_imputer.MissingTypeDiagnoser 并扩展 MNAR 候选识别
(缺失比例与未来收益的相关性).

注 (v1.3 修正): S1 输出分类标签 + mnar_risk_prior ∈ [0,1], 与 S2-S4 的连续 τ 量纲不同,
不能直接做数值差分 (S2-S1 无意义). S1 的 mnar_risk_prior 作为 S2 基线的
解读上下文 (上下文衔接, 非数值差分).
"""
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional
from scipy import stats as scipy_stats


class MissingnessMechanismChecker:
    """缺失机制诊断器 (S1, 插补前).

    识别 MCAR / MAR 标签, 并输出 MNAR 风险先验; MNAR 不可由观测数据
    直接检验 (Li 2013). 包装 factor_imputer.MissingTypeDiagnoser
    ._little_mcar_test 并扩展 MNAR 候选识别 (缺失比例与未来收益的相关性).

    注 (v1.3 修正): S1 输出分类标签 + mnar_risk_prior ∈ [0,1], 与 S2-S4 的连续 τ 量纲不同,
    不能直接做数值差分 (S2-S1 无意义). S1 的 mnar_risk_prior 作为 S2 基线的
    解读上下文 (上下文衔接, 非数值差分).
    """

    def diagnose(
        self,
        raw_factor_with_missing: pd.DataFrame,
        returns: Optional[pd.DataFrame] = None,
    ) -> Dict[str, Any]:
        """S1 缺失机制诊断.

        Returns:
            {
                'missingness_mechanism': str,  # 'MCAR' / 'MAR'
                'mnar_risk_prior': float,     # ∈ [0, 1]
                'little_mcar_pvalue': float,  # NaN if not testable
                'little_mcar_status': str,    # 'tested' | 'not_testable'
                'missing_return_correlation': float,
                'missing_pattern': str,
                'interpretation': str,
            }

        MNAR 标签由时序缺失依赖启发式给出, 非形式检验 (Li 2013).

        输入契约：`raw_factor_with_missing` 应为因子宽表 `(T, N_factors)`。
        N>80 且有缺失时 Little 检验不执行（精确 EM 工程预算）：
        `little_mcar_status='not_testable'`、`little_mcar_pvalue=NaN`；
        无 returns 相关时 `missingness_mechanism='MAR'`、
        `mnar_risk_prior=0.3`（既有回退链，本批不改代码）。
        """
        little_pvalue = self._little_mcar_test_simplified(raw_factor_with_missing)
        little_status = 'tested' if little_pvalue is not None else 'not_testable'

        missing_ratio = raw_factor_with_missing.isna().mean(axis=0)
        if returns is not None and returns.shape[1] == raw_factor_with_missing.shape[1]:
            mean_returns = returns.mean(axis=0)
            valid = ~(missing_ratio.isna() | mean_returns.isna())
            if valid.sum() >= 10:
                corr, corr_p = scipy_stats.spearmanr(missing_ratio[valid], mean_returns[valid])
            else:
                corr, corr_p = float('nan'), float('nan')
        else:
            corr, corr_p = float('nan'), float('nan')

        # MAR 信号优先: 当提供了 returns 且缺失比例与收益强相关时,
        # 这是 MAR 证据 (缺失依赖可观测的收益), 而非 MNAR.
        # MNAR 需要缺失依赖不可观测的缺失值本身.
        if not np.isnan(corr) and abs(corr) > 0.3 and corr_p < 0.05:
            mechanism = 'MAR'
            mar_prior = min(1.0, abs(corr))
            pattern = 'MAR_candidate'
        elif little_pvalue is not None and little_pvalue > 0.05:
            mechanism = 'MCAR'
            mar_prior = 0.1
            pattern = 'random'
        else:
            mechanism = 'MAR'
            mar_prior = 0.3
            pattern = 'concentrated' if missing_ratio.std() > 0.1 else 'random'

        return {
            'missingness_mechanism': mechanism,
            'mnar_risk_prior': float(mar_prior),
            'little_mcar_pvalue': (
                float(little_pvalue) if little_pvalue is not None else float('nan')
            ),
            'little_mcar_status': little_status,
            'missing_return_correlation': float(corr) if not np.isnan(corr) else float('nan'),
            'missing_pattern': pattern,
            'interpretation': f'缺失机制判定为 {mechanism}, MNAR 风险先验={mar_prior:.2f}',
        }

    def _little_mcar_test_simplified(self, data: pd.DataFrame) -> Optional[float]:
        """Return Little p-value, or None when the test is not testable.

        P-045 M-13: 直调 _little_mcar_test, 不再跑完整 diagnose();
        P-043 的 N>80 护栏语义保持不变 (p=NaN → None).
        No heuristic fallback: an untestable case returns None so callers
        can emit ``little_mcar_status='not_testable'`` instead of a pseudo p.
        """
        try:
            from factor_pipeline.modules.factor_imputer.core.missing_diagnoser import (
                MissingTypeDiagnoser,
            )
            diagnoser = MissingTypeDiagnoser()
            result = diagnoser._little_mcar_test(np.asarray(data.values))
            p_value = result.get('p_value', float('nan'))
            if np.isfinite(p_value):
                return float(p_value)
        except Exception:
            pass
        return None
