# -*- coding: utf-8 -*-
"""内生性威胁评估器 — 跨层正则化的上游输入 (§5 依赖此类).

基于 Oster δ / AET / IFE / Lewbel 四方法综合评估因子内生性威胁等级,
输出 τ ∈ [0, 1] 供 E5 三层正则化使用.

融合策略: 加权平均 (Oster δ 权重最高, AET 次之, IFE/Lewbel 按需).

S1 → S2 上下文衔接 (v1.3 修正: 逻辑衔接, 非数值乘法/非数值差分):
S1 的缺失机制诊断结果 (MCAR/MAR/MNAR) 逻辑指导 S2 的正则化策略,
而非对 base_tau 做数值乘法. final_tau 保持为 base_tau 本身.
"""
import numpy as np
from typing import Dict, Any, Optional, List


TAU_WEIGHTS_VERSION = 'v1'


class EndogeneityThreatAssessor:
    """内生性威胁评估器 — 跨层正则化的上游输入 (§5 依赖此类).

    基于 Oster δ / AET / IFE / Lewbel 四方法综合评估因子内生性威胁等级,
    输出 τ ∈ [0, 1] 供 E5 三层正则化使用.

    融合策略: 加权平均 (Oster δ 权重最高, AET 次之, IFE/Lewbel 按需).
    """

    def __init__(
        self,
        weights: Optional[Dict[str, float]] = None,
        final_threshold: float = 0.3,
    ):
        self.weights = weights or {
            'oster_delta': 0.4,
            'aet': 0.3,
            'ife': 0.2,
            'lewbel': 0.1,
        }
        self.final_threshold = final_threshold

    def get_effective_weights(self, methods: Optional[List[str]] = None) -> Dict[str, float]:
        """返回**配置启用**方法的归一化权重 (静态视图, 仅披露).

        只保留权重 > 0 的方法, 并按启用方法重新归一化; 因此同一因子在
        不同 `endogeneity_methods` 配置下的 ``effective_weights`` 不同,
        τ 不可跨配置直接比较.

        注意 (P-031): 实际融合权重取决于分量是否可估计 (如 AET 需显式
        `nested_controls`)。报告中的 `effective_weights` 以 ``assess()``
        输出为准 (不可估计方法已退出分母)。
        """
        active = {}
        for method in methods or []:
            weight = float(self.weights.get(method, 0.0))
            if weight > 0:
                active[method] = weight
        total = sum(active.values())
        if total <= 0:
            return {}
        return {method: weight / total for method, weight in active.items()}

    @staticmethod
    def get_weights_version() -> str:
        """返回当前融合权重版本 (P-027 Stage 0b 披露字段)."""
        return TAU_WEIGHTS_VERSION

    def assess(
        self,
        checker_results: Dict[str, Dict[str, Any]],
        s1_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, float]:
        """综合评估最终内生性威胁等级 τ_i.

        Args:
            checker_results: 各检验器的 get_diagnostics() 结果
                            {'oster_delta': {...}, 'aet': {...}, ...}
            s1_context: S1 缺失机制诊断报告 (上下文衔接, 非数值乘法).
                        含 'missingness_mechanism' (MCAR/MAR/MNAR) 与
                        'mnar_risk_prior' 等字段. S1 的机制标签**逻辑指导**
                        S2 的正则化推荐策略 (非对 τ 做数值乘法).

        Returns:
            {
                'final_threat_tau': float,    # ∈ [0, 1], 供 E5 使用
                'component_taus': Dict[str, float],
                'component_estimable': Dict[str, bool],  # 各分量是否可估计
                'effective_weights': Dict[str, float],   # 实际参与融合的归一化权重
                'excluded_methods': List[str],           # 因不可估计退出融合的方法
                's1_mechanism': str,          # S1 上下文 (MCAR/MAR/MNAR/unknown)
                's1_context_note': str,       # S1→S2 逻辑衔接说明
                'recommended_regularization': str,  # 'none' / 'mild' / 'strong' / 'unknown'
                'all_methods_unestimable': bool,   # True 时推荐为 'unknown'
            }
        """
        component_taus = {}
        component_estimable = {}
        effective_weights: Dict[str, float] = {}
        excluded_methods = []
        weighted_sum = 0.0
        weight_total = 0.0

        for method, result in checker_results.items():
            tau = float(result.get('threat_tau', 0.5))
            estimable = bool(result.get('estimable', True))
            component_taus[method] = tau
            component_estimable[method] = estimable
            weight = float(self.weights.get(method, 0.0))
            if not estimable:
                # P-031: 不可估计分量 (如缺 nested_controls 的 AET) 退出融合,
                # 不再以占位值 0.5 参与加权.
                excluded_methods.append(method)
                continue
            if weight <= 0:
                continue
            effective_weights[method] = weight
            weighted_sum += tau * weight
            weight_total += weight

        if weight_total > 0:
            effective_weights = {
                method: weight / weight_total
                for method, weight in effective_weights.items()
            }

        base_tau = weighted_sum / max(weight_total, 1e-10)

        # S1 → S2 上下文衔接 (v1.3 修正: 逻辑衔接, 非数值乘法/非数值差分).
        # S1 的缺失机制诊断结果 (MCAR/MAR/MNAR) 逻辑指导 S2 的正则化策略,
        # 而非对 base_tau 做数值乘法. final_tau 保持为 base_tau 本身.
        final_tau = float(np.clip(base_tau, 0.0, 1.0))

        s1_mechanism = (s1_context or {}).get('missingness_mechanism', 'unknown')
        all_methods_unestimable = weight_total <= 0

        if all_methods_unestimable:
            # P-045 M-11: 全不可估计 ≠ 无威胁, 显式标记而非推荐 none
            recommendation = 'unknown'
        elif final_tau < 0.3:
            recommendation = 'none'
        elif final_tau < 0.7:
            recommendation = 'mild'
        else:
            recommendation = 'strong'

        # S1 机制标签逻辑指导推荐策略 (离散策略选择, 非 τ 数值调整):
        # - MCAR: 缺失随机, S2 baseline 可信, 不调整推荐
        # - MAR:  缺失依赖可观测变量, S2 baseline 取决于控制变量充分性, 提示但不升级
        # - MNAR: 缺失依赖不可观测, S2 baseline 存在选择偏差风险, 推荐上调一级
        if s1_mechanism == 'MNAR':
            if recommendation == 'none':
                recommendation = 'mild'
            elif recommendation == 'mild':
                recommendation = 'strong'
            s1_context_note = (
                'MNAR: 缺失依赖不可观测, S2 baseline τ 存在选择偏差风险, '
                '推荐正则化策略上调一级 (逻辑衔接, 非 τ 数值乘法)'
            )
        elif s1_mechanism == 'MAR':
            s1_context_note = (
                'MAR: 缺失依赖可观测变量, S2 baseline τ 的可信度取决于控制变量充分性'
            )
        elif s1_mechanism == 'MCAR':
            s1_context_note = 'MCAR: 缺失随机, S2 baseline τ 可信'
        else:
            s1_context_note = 'S1 机制未知, S2 baseline τ 无上下文调整'

        return {
            'final_threat_tau': final_tau,
            'component_taus': component_taus,
            'component_estimable': component_estimable,
            'effective_weights': effective_weights,
            'excluded_methods': excluded_methods,
            's1_mechanism': s1_mechanism,
            's1_context_note': s1_context_note,
            'recommended_regularization': recommendation,
            'all_methods_unestimable': bool(all_methods_unestimable),
        }
