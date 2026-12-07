# -*- coding: utf-8 -*-
"""中性化步骤适配器（行业 + 市值截面回归）。"""

import logging
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
import statsmodels.api as sm

from ..exceptions import AdapterImportError
from ._imports import _import_external_class
from .base import PipelineStep

logger = logging.getLogger("factor_pipeline.adapters")

# 中性化截面最小样本量
MIN_CROSS_SECTIONAL_OBS = 10
MIN_INDUSTRY_COMMON_OBS = 5


class NeutralizerAdapter(PipelineStep):
    """
    中性化模块适配器
    封装 Factor_Neutralizer_v2.0 的 FactorNeutralizer
    
    注意: FactorNeutralizer 的接口与其他两个模块不同，
    它需要在初始化时传入行业/市值等数据路径
    """

    def __init__(self,
                 neutralization_type: str = 'industry',
                 industry_method: str = 'regression',
                 industry_data: Optional[pd.Series] = None,
                 market_value_data: Optional[pd.DataFrame] = None,
                 enabled: bool = True,
                 enable_ar_check: bool = False,
                 module_path=None, import_path=None, class_name=None,
                 **params):
        super().__init__(
            name="FactorNeutralizer",
            step_type="neutralization",
            enabled=enabled,
            neutralization_type=neutralization_type,
            industry_method=industry_method,
            enable_ar_check=enable_ar_check,
            **params
        )
        self.neutralization_type = neutralization_type
        self.industry_method = industry_method
        self.industry_data = industry_data
        self.market_value_data = market_value_data
        self.enabled = enabled
        self.enable_ar_check = enable_ar_check
        self._neutralizer = None

        # Step 8: AR 后验 R² 历史 (监控用)
        self._ar_r2_history: list[tuple] = []

        # TD-3 (ADR-018): fit() 预计算的 industry dummies 缓存
        # {date: (dummy_matrix_with_const, common_stocks_Index)}
        self._industry_dummies_cache: Dict[Any, Any] = {}
        # P0-5: market_cap_data 缓存 (log_mv for each date)
        self._market_cap_data_cache: Dict[Any, np.ndarray] = {}
        # fit() 时绑定的 industry_data (可能来自 kwargs 或 __init__)
        self._fitted_industry_data: Optional[pd.Series] = None
        # P-031: fit() 时绑定的市值数据 (OOS 新日期现算 dummies 时可用)
        self._fitted_market_cap_data: Optional[pd.DataFrame] = None

        # 存储外部模块导入覆盖参数
        self._module_path_override = module_path
        self._import_path_override = import_path
        self._class_name_override = class_name

        # ABLATION E1: enabled=False 时跳过外部依赖导入 (identity 模式零依赖)
        if self.enabled:
            # P3.2: REQUIRED 依赖, 构造时即校验, 失败抛 AdapterImportError
            # 缓存类供 fit() 使用, 避免重复导入
            self._neutralizer_class = self._get_neutralizer_class()
        else:
            self._neutralizer_class = None
        # is_fallback_mode 保留向后兼容, REQUIRED 依赖下永远为 False
        self.is_fallback_mode = False

    def _get_neutralizer_class(self):
        """导入中性化器类 — P3.2: REQUIRED 依赖, 失败抛 AdapterImportError"""
        # 测试 mock 路径
        if self._module_path_override and self._import_path_override and self._class_name_override:
            cls = _import_external_class(
                self._module_path_override,
                self._import_path_override,
                self._class_name_override
            )
            if cls is None:
                raise AdapterImportError(
                    f"NeutralizerAdapter: 测试 mock 路径导入失败 ({self._module_path_override}/{self._import_path_override}.{self._class_name_override})",
                    module_path=self._module_path_override,
                    class_name=self._class_name_override,
                )
            return cls
        # P3.2: 生产路径直接导入, 失败抛 AdapterImportError (不再静默回退)
        try:
            from factor_pipeline.modules.factor_neutralizer.core import FactorNeutralizer
            return FactorNeutralizer
        except ImportError as e:
            raise AdapterImportError(
                f"NeutralizerAdapter: REQUIRED 依赖 factor-neutralizer 导入失败: {e}. "
                f"factor_neutralizer 模块已内化, 请运行 pip install -e . 安装 factor_pipeline",
                module_path="factor_pipeline.modules.factor_neutralizer.core",
                class_name="FactorNeutralizer",
            ) from e

    def fit(self, X: pd.DataFrame, **kwargs) -> 'NeutralizerAdapter':
        """
        拟合中性化器 — TD-3 (ADR-018): 预计算 industry dummies 矩阵

        fit() 对每个截面日期预计算 (dummy_matrix_with_const, common_stocks),
        缓存到 _industry_dummies_cache. transform() 直接用缓存的 dummies 做 OLS,
        不再每次重新计算 pd.get_dummies.

        industry_data 来源优先级:
            1. kwargs['industry_data'] (fit_transform 透传)
            2. self.industry_data (__init__ 传入)
        """
        # ABLATION E1: enabled=False → identity (跳过拟合)
        if not self.enabled:
            self.is_fitted = True
            logger.info("NeutralizerAdapter: enabled=False, 跳过拟合 (identity)")
            return self

        # 解析 industry_data: kwargs 优先 (fit_transform 透传), 其次 __init__
        industry_data = kwargs.get('industry_data', None)
        if industry_data is None:
            industry_data = self.industry_data
        self._fitted_industry_data = industry_data

        # P0-5: 解析 market_cap_data (kwargs 优先)
        market_cap_data = kwargs.get('market_cap_data', None)
        if market_cap_data is None:
            market_cap_data = self.market_value_data
        # P-031: 绑定市值数据供 transform 未见日期使用
        self._fitted_market_cap_data = market_cap_data

        # 重置缓存 (允许重复 fit)
        self._industry_dummies_cache = {}
        self._market_cap_data_cache = {}

        if industry_data is not None:
            for date in X.index:
                date_factor = X.loc[date].dropna()
                if len(date_factor) < MIN_CROSS_SECTIONAL_OBS:
                    continue

                # 对齐行业数据
                common = date_factor.index.intersection(industry_data.index)
                if len(common) < MIN_INDUSTRY_COMMON_OBS:
                    continue

                industries = industry_data[common]

                # 预计算行业哑变量矩阵 (含常数项)
                dummies = pd.get_dummies(industries, drop_first=True).astype(float)
                if dummies.empty or dummies.shape[1] == 0:
                    logger.warning(f"日期 {date} 行业哑变量为空，跳过该日期预计算")
                    continue

                dummy_matrix = sm.add_constant(dummies, has_constant='add').astype(float)
                if dummy_matrix.shape[0] != len(date_factor[common]):
                    logger.warning(f"日期 {date} 回归矩阵维度不匹配，跳过预计算")
                    continue

                self._industry_dummies_cache[date] = (dummy_matrix, common)

            logger.info(
                f"中性化器拟合完成，类型: {self.neutralization_type}, "
                f"预计算 {len(self._industry_dummies_cache)}/{len(X.index)} 个日期的 dummies"
            )

            # P0-5: 预计算 log_mv for market cap neutralization
            if (market_cap_data is not None
                    and self.neutralization_type == 'industry_marketcap'):
                common_stocks_all = list(
                    set(X.columns) & set(market_cap_data.columns)
                )
                for date in self._industry_dummies_cache:
                    if date in market_cap_data.index:
                        mcap_series = market_cap_data.loc[date, common_stocks_all]
                        self._market_cap_data_cache[date] = mcap_series.astype(float)
                logger.info(
                    f"市值数据缓存: {len(self._market_cap_data_cache)} 个日期"
                )
        else:
            logger.info(f"中性化器拟合完成，无 industry_data, transform 时将跳过中性化")

        self._neutralizer = None  # 不使用外部 FactorNeutralizer 实例
        self.is_fitted = True
        return self

    def _build_dummies_for_date(
        self,
        date: Any,
        date_factor: pd.Series,
    ) -> Optional[tuple]:
        """P-031: 用 fit 绑定的行业/市值数据为任意日期现算回归矩阵.

        与 fit() 的预计算口径一致 (dropna → 行业交集 → dummies+const →
        可选 log_mv 列)。返回 ``(dummy_matrix, common, mv_series)``;
        数据不足返回 None (调用方保持 NaN + warning)。
        """
        industry_data = self._fitted_industry_data
        if industry_data is None:
            return None

        date_factor = date_factor.dropna()
        if len(date_factor) < MIN_CROSS_SECTIONAL_OBS:
            return None

        common = date_factor.index.intersection(industry_data.index)
        if len(common) < MIN_INDUSTRY_COMMON_OBS:
            return None

        industries = industry_data[common]
        dummies = pd.get_dummies(industries, drop_first=True).astype(float)
        if dummies.empty or dummies.shape[1] == 0:
            return None

        dummy_matrix = sm.add_constant(dummies, has_constant='add').astype(float)
        if dummy_matrix.shape[0] != len(common):
            return None

        mv_series = None
        market_cap_data = self._fitted_market_cap_data
        if (
            self.neutralization_type == 'industry_marketcap'
            and market_cap_data is not None
            and date in market_cap_data.index
        ):
            mv_series = market_cap_data.loc[date]

        return dummy_matrix, common, mv_series

    def transform(self, X: pd.DataFrame, **kwargs) -> pd.DataFrame:
        """应用中性化 — TD-3 (ADR-018): 用 fit() 缓存的 dummies 做 OLS + 残差

        优先级:
            1. external_neutralizer kwargs (向后兼容, 调用外部完整 Neutralizer)
            2. fit() 缓存的 _industry_dummies_cache (TD-3 新路径, 截面 OLS 残差)
            3. 无缓存且无 external_neutralizer: 跳过中性化 (warning + return X)
        """
        # ABLATION E1: enabled=False → identity (返回 X 原样)
        if not self.enabled:
            return X

        if not self.is_fitted:
            raise ValueError("中性化器未拟合，请先调用 fit()")

        # 优先级 1: external_neutralizer (向后兼容)
        external_neutralizer = kwargs.get('external_neutralizer')
        if external_neutralizer is not None:
            return external_neutralizer.industry_neutralization(X, self.industry_method)

        # 优先级 2: 用 fit() 缓存的 dummies 做 OLS
        if self._industry_dummies_cache:
            return self._neutralize_with_cache(X)

        # 优先级 3: 无 dummies 缓存, 跳过
        logger.warning("无行业数据，跳过中性化")
        return X

    def _neutralize_with_cache(self, X: pd.DataFrame) -> pd.DataFrame:
        """用 fit() 预计算的 dummies 做截面 OLS + 残差 (TD-3 ADR-018)

        P0-5: 当 _market_cap_data_cache 非空时, 将 log_mv 加入回归矩阵
        (行业 dummies + 对数市值), 剥离行业暴露和市值暴露.

        Step 8 (P2): enable_ar_check=True 时计算 R²(residuals~dummies) 监控.
        """
        result = pd.DataFrame(index=X.index, columns=X.columns, dtype=float)

        self._ar_r2_history = []

        for date in X.index:
            date_factor = X.loc[date]

            if date in self._industry_dummies_cache:
                dummy_matrix, common = self._industry_dummies_cache[date]
                mv_series = self._market_cap_data_cache.get(date)
            else:
                # P-031: fit 未见的 OOS 日期 → 用绑定数据现算, 不再整行 NaN
                built = self._build_dummies_for_date(date, date_factor)
                if built is None:
                    logger.warning(
                        f"日期 {date} 无可用行业数据, 该行保持 NaN"
                    )
                    continue
                dummy_matrix, common, mv_series = built

            if mv_series is not None:
                mv_common = mv_series.reindex(common).values
                dummy_matrix_ext = np.column_stack([dummy_matrix, mv_common])
            else:
                dummy_matrix_ext = dummy_matrix

            y = date_factor[common].values.astype(float)

            if dummy_matrix_ext.shape[0] != len(y):
                logger.warning(f"日期 {date} transform 数据维度与 fit 不匹配，跳过")
                result.loc[date, common] = y
                continue

            try:
                model = sm.OLS(y, dummy_matrix_ext).fit()
                residuals = model.resid.values if hasattr(model.resid, 'values') else model.resid
                result.loc[date, common] = residuals

                # Step 8 (P2): Anderson-Rubin R² 监控
                if self.enable_ar_check:
                    ar_r2 = self._compute_ar_r2(residuals, dummy_matrix_ext)
                    self._ar_r2_history.append((float(ar_r2), dummy_matrix_ext.shape[1], len(y)))
            except (ValueError, TypeError, RuntimeError) as e:
                logger.warning(f"日期 {date} 中性化失败: {e}")
                result.loc[date, common] = y

        # Step 8 (P2): AR 后验 F-test (替代硬编码 R²>0.01)
        if self.enable_ar_check and self._ar_r2_history:
            from scipy.stats import f as fdist
            n_periods = len(self._ar_r2_history)
            n_sig = 0
            for r2, k_dummy, n_obs in self._ar_r2_history:
                k = k_dummy - 1
                n = n_obs
                if k > 0 and n > k + 1:
                    f_val = (r2 / k) / ((1 - r2 + 1e-12) / (n - k - 1))
                    f_crit = fdist.ppf(1 - 0.05 / max(n_periods, 1), k, n - k - 1)
                    if f_val > f_crit:
                        n_sig += 1
            sig_ratio = n_sig / max(n_periods, 1)
            if sig_ratio > 0.10:
                logger.warning(
                    f"AR F-test: {n_sig}/{n_periods} periods ({sig_ratio:.1%}) significant "
                    f"(Bonferroni corrected) — possible incomplete neutralization"
                )
            else:
                logger.info(
                    f"AR F-test: {n_sig}/{n_periods} ({sig_ratio:.1%}) significant — neutralization OK"
                )
        return result

    @staticmethod
    def _compute_ar_r2(residuals: np.ndarray, X: np.ndarray) -> float:
        """Anderson-Rubin: R²(residuals ~ X) — 应 ≈ 0 若中性化完全.

        O(T·k) where k = X.shape[1] (≤ 30 for A-share industries).
        """
        ss_tot = np.var(residuals) * len(residuals)
        if ss_tot < 1e-12:
            return 0.0
        try:
            beta = np.linalg.lstsq(X, residuals, rcond=None)[0]
        except np.linalg.LinAlgError:
            return 1.0
        y_hat = X @ beta
        ss_res = np.sum((residuals - y_hat) ** 2)
        return float(np.clip(1.0 - ss_res / ss_tot, 0.0, 1.0))

    def get_stats(self) -> Dict[str, Any]:
        stats = super().get_stats()
        stats['neutralization_type'] = self.neutralization_type
        stats['industry_method'] = self.industry_method
        stats['has_industry_data'] = self.industry_data is not None
        stats['fallback_mode'] = self.is_fallback_mode
        return stats
