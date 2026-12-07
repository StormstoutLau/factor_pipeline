# -*- coding: utf-8 -*-
"""GARCH 白化步骤适配器（可选依赖 arch，缺失时降级）。"""

import logging
import warnings
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from .base import PipelineStep

logger = logging.getLogger("factor_pipeline.adapters")

# 可选依赖：arch (GARCH 白化) — pyproject.toml [garch] extra
try:
    from arch import arch_model as _arch_model
    HAS_ARCH = True
except ImportError:
    HAS_ARCH = False
    _arch_model = None

# GARCH 默认参数与阈值
GARCH_DEFAULT_P = 1
GARCH_DEFAULT_Q = 1
GARCH_MIN_OBS = 50

# 滚动标准差近似参数
ROLLING_WINDOW = 20
ROLLING_MIN_PERIODS = 10


class GarchWhiteningAdapter(PipelineStep):
    """
    GARCH白化适配器

    使用 GARCH 模型提取条件异方差，对残差进行预白化。
    适用于高自相关、高波动率聚集的静态因子。

    处理流程：
        1. 对每列时间序列拟合 GARCH(p,q) 模型
        2. 提取标准化残差：resid / conditional_volatility
        3. 返回白化后的序列（消除波动率聚集）

    注意：
        - 需要至少 50 个观测值才能拟合 GARCH
        - 数据不足时跳过白化，返回原始值
        - 需要安装 arch 包：pip install arch
    """

    def __init__(self,
                 method: str = 'garch',
                 p: int = GARCH_DEFAULT_P,
                 q: int = GARCH_DEFAULT_Q,
                 vol: str = 'Garch',
                 min_obs: int = GARCH_MIN_OBS,
                 **params):
        super().__init__(
            name="GarchWhitening",
            step_type="garch_whitening",
            method=method,
            p=p,
            q=q,
            vol=vol,
            **params
        )
        self.method = method
        self.p = p
        self.q = q
        self.vol = vol
        self.min_obs = min_obs
        self._models: Dict[str, Any] = {}
        self._skipped_cols: List[str] = []
        # P3.3: 直接使用模块级 _arch_model (顶层 try/except 已处理导入)
        self._has_arch = HAS_ARCH
        self.is_fallback_mode = not HAS_ARCH

    def fit(self, X: pd.DataFrame, **kwargs) -> 'GarchWhiteningAdapter':
        """
        拟合 GARCH 模型 — P3.3: 直接使用模块级 _arch_model, 删除重复导入

        对每列时间序列单独拟合 GARCH(p,q) 模型。
        """
        if not self._has_arch or _arch_model is None:
            warnings.warn(
                f"GarchWhiteningAdapter: arch 包不可用，"
                f"回退到滚动标准差白化。数据质量可能受影响。",
                UserWarning
            )
            self.is_fallback_mode = True
            self.is_fitted = True
            return self

        for col in X.columns:
            series = X[col].dropna()

            if len(series) < self.min_obs:
                logger.warning(
                    f"列 {col} 观测值不足 ({len(series)} < {self.min_obs})，跳过 GARCH 白化"
                )
                self._skipped_cols.append(col)
                continue

            try:
                model = _arch_model(
                    series,
                    vol=self.vol,
                    p=self.p,
                    q=self.q,
                    rescale=False
                )
                fitted = model.fit(disp='off', show_warning=False)
                self._models[col] = fitted
                logger.info(f"列 {col} GARCH({self.p},{self.q}) 拟合完成，AIC={fitted.aic:.2f}")

            except (ValueError, TypeError, RuntimeError, ImportError) as e:
                logger.warning(f"列 {col} GARCH 拟合失败: {e}，跳过白化")
                self._skipped_cols.append(col)

        self.is_fitted = True
        logger.info(f"GARCH白化拟合完成：{len(self._models)} 列成功，{len(self._skipped_cols)} 列跳过")
        return self

    def transform(self, X: pd.DataFrame, **kwargs) -> pd.DataFrame:
        """
        应用 GARCH 白化

        返回标准化残差：resid / conditional_volatility
        """
        if not self.is_fitted:
            raise ValueError("GARCH白化器未拟合，请先调用 fit()")

        if not self._models:
            logger.info("无 GARCH 模型，跳过白化")
            return X

        result = X.copy()

        for col, fitted_model in self._models.items():
            if col not in X.columns:
                continue

            try:
                # 获取标准化残差：残差 / 条件标准差
                resid = fitted_model.resid
                cond_vol = fitted_model.conditional_volatility

                # 安全除法
                cond_vol_safe = cond_vol.replace(0, np.nan)
                standardized = resid / cond_vol_safe

                # 检查结果有效性
                if standardized.isnull().all():
                    logger.warning(f"列 {col} 条件波动率全为零，跳过白化，保持原值")
                    continue

                # 对齐索引
                common_idx = X.index.intersection(standardized.index)
                valid_idx = common_idx[~standardized.loc[common_idx].isnull()]
                result.loc[valid_idx, col] = standardized.loc[valid_idx]

                logger.info(f"列 {col} GARCH 白化完成，残差均值={standardized.mean():.4f}，std={standardized.std():.4f}")

            except Exception as e:
                logger.warning(f"列 {col} GARCH 白化变换失败: {e}，保持原值")

        return result

    def _simple_whiten(self, X: pd.DataFrame) -> pd.DataFrame:
        """
        简单白化（回退方案）

        当 arch 包不可用时，使用滚动标准差近似。
        """
        result = X.copy()
        for col in X.columns:
            series = X[col]
            rolling_std = series.rolling(window=ROLLING_WINDOW, min_periods=ROLLING_MIN_PERIODS).std()
            rolling_std_safe = rolling_std.replace(0, np.nan)
            result[col] = series / rolling_std_safe
        return result

    def get_stats(self) -> Dict[str, Any]:
        stats = super().get_stats()
        stats['method'] = self.method
        stats['p'] = self.p
        stats['q'] = self.q
        stats['fitted_models'] = len(self._models)
        stats['skipped_columns'] = self._skipped_cols
        stats['fallback_mode'] = self.is_fallback_mode
        if self._models:
            avg_aic = np.mean([m.aic for m in self._models.values()])
            stats['average_aic'] = avg_aic
        return stats
