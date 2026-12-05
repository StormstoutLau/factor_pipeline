# -*- coding: utf-8 -*-
"""Altonji-Elder-Taber (2005) 选择比例检验器.

比较嵌套模型的系数变化, 推断不可观测控制的选择比例.
需要 M0 ⊂ M1 ⊂ M2 三级嵌套控制.

数学公式:
    Selection Ratio = (β* - β1) / (β1 - β0)
其中 β0 = 无控制, β1 = 部分控制, β* = 全控制.

注 (P-045): SR=(β*−β1)/(β1−β0) 为「部分→全控制」的系数移动占比;
AET (2005) 原文报告 β*/(β0−β*). 本实现 threat_tau=min(1, abs(SR)),
abs(SR) 对「远离 0」的移动同样计为威胁; 方向反转问题已驳回
(REVIEW §9.2.2), 此处仅披露语义差异, 不改数值.
"""
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, List
from .base import BaseEndogeneityChecker


class AltonjiElderTaberChecker(BaseEndogeneityChecker):
    """Altonji-Elder-Taber (2005) 选择比例检验器.

    比较嵌套模型的系数变化, 推断不可观测控制的选择比例.
    需要 M0 ⊂ M1 ⊂ M2 三级嵌套控制.
    """

    def __init__(self, threat_threshold: float = 1.0):
        self.threat_threshold = threat_threshold
        # P-031: 是否具备估计条件 (controls + 合法 nested_controls)
        self._estimable = False

    def fit(
        self,
        factor_data: pd.DataFrame,
        returns: pd.DataFrame,
        controls: Optional[pd.DataFrame] = None,
        nested_controls: Optional[List[List[int]]] = None,
    ) -> 'AltonjiElderTaberChecker':
        f_flat = factor_data.values.flatten()
        r_flat = returns.values.flatten()
        valid = ~(np.isnan(f_flat) | np.isnan(r_flat))

        # β0: 无控制
        X0 = np.column_stack([np.ones(valid.sum()), f_flat[valid]])
        beta0, *_ = np.linalg.lstsq(X0, r_flat[valid], rcond=None)
        beta0 = beta0[1]

        if nested_controls is None or controls is None:
            # 无显式三级嵌套 → 不可估计。保留 threat_tau=0.5 供直接调用
            # 向后兼容; 融合层按 `estimable=False` 将其排除 (P-031).
            self._selection_ratio = float('nan')
            self._threat_tau = 0.5
            self._estimable = False
            return self

        c_flat = self._flatten_controls(controls, factor_data.shape)
        self._validate_nested_controls(nested_controls, c_flat.shape[1])
        c_valid = c_flat[valid]
        m1_cols = list(nested_controls[1])
        m2_cols = list(nested_controls[2])

        X1 = np.column_stack([
            np.ones(valid.sum()),
            f_flat[valid],
            c_valid[:, m1_cols],
        ])
        beta1, *_ = np.linalg.lstsq(X1, r_flat[valid], rcond=None)
        beta1 = beta1[1]

        X2 = np.column_stack([
            np.ones(valid.sum()),
            f_flat[valid],
            c_valid[:, m2_cols],
        ])
        beta_star, *_ = np.linalg.lstsq(X2, r_flat[valid], rcond=None)
        beta_star = beta_star[1]

        denom = beta1 - beta0
        if abs(denom) < 1e-10:
            self._selection_ratio = float('inf')
            self._threat_tau = 0.1
        else:
            self._selection_ratio = (beta_star - beta1) / denom
            abs_sr = abs(self._selection_ratio)
            # |SR| 小 → 选择比例小 → 稳健 (低威胁); |SR| 大 → 脆弱 (高威胁)
            # threat_tau 随 |SR| 单调递增: |SR|=0 → 0, |SR|≥1 → 1
            self._threat_tau = float(min(1.0, abs_sr))

        self._beta0 = float(beta0)
        self._beta1 = float(beta1)
        self._beta_star = float(beta_star)
        self._estimable = True
        return self

    @staticmethod
    def _flatten_controls(
        controls: pd.DataFrame,
        factor_shape: tuple,
    ) -> np.ndarray:
        """把 controls 归一化为 (T*N, K)，与因子/收益的 flatten 顺序一致。

        支持 (T, N, K) 3D / (T, N*K) 2D / (T*N, K) 2D。
        """
        T, N = factor_shape
        c_arr = controls.values if hasattr(controls, 'values') else np.asarray(controls)
        if c_arr.ndim == 3:
            K = c_arr.shape[2]
            return c_arr.reshape(T * N, K)
        if c_arr.shape[0] == T * N:
            return c_arr
        if c_arr.shape[0] == T:
            K = c_arr.shape[1] // N
            return c_arr.reshape(T * N, K)
        raise ValueError(
            f"Cannot align controls shape {c_arr.shape} with factor shape {(T, N)}"
        )

    @staticmethod
    def _validate_nested_controls(
        nested_controls: List[List[int]],
        n_controls: int,
    ) -> None:
        """校验嵌套契约: ``[M0, M1, M2]``，M0 为空，∅≠M1⊆M2⊆{0..K-1}。"""
        if not isinstance(nested_controls, (list, tuple)) or len(nested_controls) != 3:
            raise ValueError(
                "nested_controls 必须是 [M0, M1, M2] 三元素列表 "
                f"(M0 为空, M1⊂M2), 当前: {nested_controls!r}"
            )
        m0, m1, m2 = nested_controls
        if len(m0) != 0:
            raise ValueError(f"M0 必须为空列表 (无控制基线), 当前: {m0!r}")
        if len(m1) == 0:
            raise ValueError(f"M1 不能为空 (需要部分控制), 当前: {m1!r}")
        if len(m2) == 0:
            raise ValueError(f"M2 不能为空 (需要全控制), 当前: {m2!r}")
        if not set(m1).issubset(set(m2)):
            raise ValueError(f"M1 必须嵌套于 M2: M1={m1!r}, M2={m2!r}")
        for cols in (m1, m2):
            for c in cols:
                if not isinstance(c, (int, np.integer)) or not (0 <= int(c) < n_controls):
                    raise ValueError(
                        f"控制列索引 {c!r} 越界 (0..{n_controls - 1})"
                    )

    def get_diagnostics(self) -> Dict[str, Any]:
        sr = getattr(self, '_selection_ratio', float('nan'))
        estimable = bool(getattr(self, '_estimable', False))
        if not estimable:
            interpretation = (
                'AET not estimable (requires controls + nested_controls)'
            )
        elif np.isfinite(sr):
            interpretation = f'AET selection ratio={sr:.3f}'
        else:
            interpretation = 'AET selection ratio=inf (稳健)'
        return {
            'estimable': estimable,
            'selection_ratio': sr,
            'beta0_uncontrolled': getattr(self, '_beta0', float('nan')),
            'beta1_partial_control': getattr(self, '_beta1', float('nan')),
            'beta_star_full_control': getattr(self, '_beta_star', float('nan')),
            'threat_tau': getattr(self, '_threat_tau', 0.5),
            'interpretation': interpretation,
        }

    def get_threat_level(self) -> float:
        return getattr(self, '_threat_tau', 0.5)
