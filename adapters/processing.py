# -*- coding: utf-8 -*-
"""处理步骤适配器（去极值 / 变换 / 标准化）。"""

import logging
import warnings
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from ..exceptions import AdapterImportError
from ._imports import _import_external_class
from .base import PipelineStep

logger = logging.getLogger("factor_pipeline.adapters")

# 默认缩尾分位限
DEFAULT_WINSORIZE_LIMITS = (0.05, 0.05)

# PL-01: outlier 逐日横截面
_OUTLIER_METHODS = frozenset({
    'percentile', 'quantile', 'z_score', 'mad', 'iqr', 'adaptive', 'sigmoid_soft',
})
_OUTLIER_DETECTOR_PARAM_KEYS = (
    'percentile_lower', 'percentile_upper', 'max_outlier_frac', 'adaptive_threshold',
)
_MIN_OUTLIER_CROSS_SECTION_OBS = 3

# PL-02: transformation 方法解析与截面 rank
_TRANSFORMATION_ALIASES = {
    'auto': 'rank',
    'none': 'identity',
    'box_cox': 'boxcox',
    'yeo_johnson': 'yeojohnson',
    'quantile': 'rank',
}
_TRANSFORMATION_METHODS = frozenset(
    {'rank', 'identity', 'log', 'boxcox', 'yeojohnson', 'power'}
)
_MIN_RANK_CROSS_SECTION_OBS = 10


class ProcessingAdapter(PipelineStep):
    """
    处理模块适配器
    封装 Factor_AdaptiveWinsor 的去极值、变换、标准化
    支持三种子类型: outlier, transformation, standardization
    """

    STEP_CLASS_MAP = {
        'outlier': ('core.transformers', 'SmartOutlierDetector'),
        'transformation': ('core.transformers', 'AdaptiveTransformer'),
        'standardization': ('core.transformers', 'AdaptiveStandardizer'),
    }

    def __init__(self, process_type: str = 'outlier', method: str = 'auto',
                 enabled: Optional[bool] = None,
                 module_path=None, import_path=None, class_name=None, **params):
        requested_method = method
        # DEFECT-PL-03 修复 (2026-08): standardization 的 'auto' 统一解析为 'z_score'.
        # 理由:
        #   (a) 因果性: 'auto' 原落 per-column 全样本拟合分支, 前 t 期标准化参数
        #       依赖 t 之后的数据 → 截断不变式违反 (实测 max_abs_diff=6.18e-01);
        #   (b) 'auto' 走 AdaptiveStandardizer._vote_on_method, 方法选择依赖全样本
        #       分布特征 (outlier_ratio/heavy_tail/skewness/cv), 自选方法本身即前视源,
        #       并导致同一输入在不同窗口得到不同标准化方法;
        #   (c) 契约: StaticFactorPipeline / MixedFactorPipeline 文档均声明"线性Z-Score",
        #       标准化不应是数据自适应选型.
        # 不覆盖范围: 显式指定 'robust'/'min_max'/'quantile' 仍走 per-column 分支,
        # 那属于独立缺陷 (无生产路径使用, 见 pending_issue 记录).
        if process_type == 'standardization' and method == 'auto':
            method = 'z_score'

        # PL-02: transformation 在构造期解析别名并固定方法.
        # 'auto' 不再做全样本分布选型 (pre-test 式切换无法一致估计),
        # 一律解析为无状态 rank; 显式方法改先验参数模式.
        if process_type == 'transformation':
            method = _TRANSFORMATION_ALIASES.get(method, method)
            if method not in _TRANSFORMATION_METHODS:
                raise ValueError(
                    f"ProcessingAdapter(transformation): 未知 method={requested_method!r}; "
                    f"合法值: {sorted(_TRANSFORMATION_METHODS)} 或 "
                    f"{sorted(_TRANSFORMATION_ALIASES)}"
                )
            target_distribution = params.get('target_distribution', 'normal')
            if target_distribution not in ('normal', 'uniform'):
                raise ValueError(
                    f"ProcessingAdapter(transformation): 未知 "
                    f"target_distribution={target_distribution!r}"
                )
        else:
            target_distribution = None

        # DEFECT-PL-01 修复 (2026-10): outlier 统一逐日横截面.
        # 'auto' 在构造期解析为固定方法, 不再依赖全样本分布特征自选;
        # 显式方法按声明执行, detector 侧始终 auto_select=False.
        if process_type == 'outlier':
            if method == 'auto':
                method = 'percentile'
            if method not in _OUTLIER_METHODS:
                raise ValueError(
                    f"ProcessingAdapter(outlier): 未知 method={method!r}; "
                    f"合法值: {sorted(_OUTLIER_METHODS)} 或 'auto'"
                )
            percentile_lower = float(params.get('percentile_lower', 1.0))
            percentile_upper = float(params.get('percentile_upper', 99.0))
            self._validate_outlier_percentiles(percentile_lower, percentile_upper)
        else:
            percentile_lower = percentile_upper = None

        super().__init__(
            name=f"FactorProcessing_{process_type}",
            step_type=process_type,
            enabled=(enabled if enabled is not None and process_type != 'transformation' else True),
            method=method,
            **params
        )
        self.process_type = process_type
        self.method = method
        self._processor = None
        self._column_processors: Dict[str, Any] = {}
        self._cross_sectional_zscore = (
            process_type == 'standardization' and method == 'z_score'
        )
        self.requested_method = requested_method
        self._cross_sectional_outlier = (process_type == 'outlier')
        self._identity_transformation = (
            process_type == 'transformation' and method == 'identity'
        )
        self._cross_sectional_rank = (
            process_type == 'transformation' and method == 'rank'
        )
        self.target_distribution = target_distribution
        if self._cross_sectional_outlier:
            self._outlier_percentile_lower = percentile_lower
            self._outlier_percentile_upper = percentile_upper
            self._outlier_detector_kwargs = {
                key: params[key]
                for key in _OUTLIER_DETECTOR_PARAM_KEYS
                if key in params
            }
        else:
            self._outlier_detector_kwargs = {}

        # ABLATION E1: enabled 仅对 outlier/standardization 生效; transformation 忽略 (永远 True)
        if process_type in ('outlier', 'standardization'):
            self.enabled = enabled if enabled is not None else True
        else:
            self.enabled = True  # transformation 不消融

        # 存储外部模块导入覆盖参数
        self._module_path_override = module_path
        self._import_path_override = import_path
        self._class_name_override = class_name

        # ABLATION E1: enabled=False 时跳过外部依赖导入 (identity 模式零依赖)
        if self.enabled:
            # P2.4: REQUIRED 依赖, 构造时即校验, 失败抛 AdapterImportError
            self._processor_class = self._get_processor_class()
        else:
            self._processor_class = None
        # is_fallback_mode 保留向后兼容, REQUIRED 依赖下永远为 False
        self.is_fallback_mode = False

    @staticmethod
    def _validate_outlier_percentiles(lo: float, hi: float) -> None:
        """校验 outlier 分位参数 (0-100 百分数约定)."""
        if not (0.0 <= lo < hi <= 100.0):
            raise ValueError(
                f"outlier 分位需满足 0 <= lower < upper <= 100 (0-100 百分数); "
                f"收到 lower={lo}, upper={hi}"
            )
        if hi < 1.0:
            raise ValueError(
                f"outlier percentile_upper={hi} 疑似使用 0-1 小数约定; "
                f"本接口使用 0-100 百分数, 请乘以 100 (如 0.01/0.99 → 1/99)"
            )

    def _get_processor_class(self):
        """导入处理器类 — P2.4: REQUIRED 依赖, 失败抛 AdapterImportError"""
        # 测试 mock 路径
        if self._module_path_override and self._import_path_override and self._class_name_override:
            cls = _import_external_class(
                self._module_path_override,
                self._import_path_override,
                self._class_name_override
            )
            if cls is None:
                raise AdapterImportError(
                    f"ProcessingAdapter({self.process_type}): 测试 mock 路径导入失败",
                    module_path=self._module_path_override,
                    class_name=self._class_name_override,
                )
            return cls
        # P2.4: 生产路径直接导入, 失败抛 AdapterImportError
        module_name, class_name = self.STEP_CLASS_MAP.get(
            self.process_type,
            ('core.transformers', 'SmartOutlierDetector')
        )
        try:
            # v2.4.0 (ADR-019): 内化后路径从 Factor_AdaptiveWinsor 改为
            # factor_pipeline.modules.factor_adaptive_winsor
            mod = __import__(f"factor_pipeline.modules.factor_adaptive_winsor.{module_name}", fromlist=[class_name])
            cls = getattr(mod, class_name, None)
            if cls is None:
                raise AdapterImportError(
                    f"ProcessingAdapter({self.process_type}): {class_name} 不在 factor_pipeline.modules.factor_adaptive_winsor.{module_name}",
                    module_path=f"factor_pipeline.modules.factor_adaptive_winsor.{module_name}",
                    class_name=class_name,
                )
            return cls
        except ImportError as e:
            raise AdapterImportError(
                f"ProcessingAdapter({self.process_type}): 内化模块导入失败: {e}. "
                f"请检查 factor_pipeline.modules.factor_adaptive_winsor 安装状态",
                module_path=f"factor_pipeline.modules.factor_adaptive_winsor.{module_name}",
                class_name=class_name,
            ) from e

    def fit(self, X: pd.DataFrame, **kwargs) -> 'ProcessingAdapter':
        """拟合处理器 — P2.4: REQUIRED 依赖, 构造时已校验, 直接使用"""
        # ABLATION E1: enabled=False → identity (跳过拟合)
        if not self.enabled:
            self.is_fitted = True
            logger.info(f"ProcessingAdapter({self.process_type}): enabled=False, 跳过拟合 (identity)")
            return self

        # DEFECT-PL-01: outlier 逐日截面 — 不存任何拟合参数, 结构上无泄漏面
        if self._cross_sectional_outlier:
            if not isinstance(X, pd.DataFrame):
                raise TypeError(
                    f"ProcessingAdapter(outlier): 需要 pd.DataFrame, "
                    f"收到 {type(X).__name__}"
                )
            self._processor = None
            self._column_processors = {}
            self.is_fitted = True
            logger.info(
                "ProcessingAdapter(outlier): 逐日横截面, fit 无参数 (method=%s)",
                self.method,
            )
            return self

        # PL-02: identity / rank 均无状态, 不做 flatten fit
        if self._identity_transformation or self._cross_sectional_rank:
            if not isinstance(X, pd.DataFrame):
                raise TypeError(
                    f"ProcessingAdapter(transformation, method={self.method}): "
                    f"需要 pd.DataFrame, 收到 {type(X).__name__}"
                )
            if X.index.has_duplicates or X.columns.has_duplicates:
                raise ValueError(
                    "ProcessingAdapter(transformation): index/columns 必须唯一"
                )
            self._processor = None
            self._column_processors = {}
            self.is_fitted = True
            logger.info(
                "ProcessingAdapter(transformation, method=%s): 无状态, fit 为 no-op",
                self.method,
            )
            return self

        # 实例化处理器
        processor_params = {'method': self.method}
        processor_params.update(self.params)

        # P0-3 fix: z_score 模式使用横截面标准化 (rank-preserving)
        # 每期独立计算 (x - cross_mean) / cross_std, 不改变截面排序
        if self._cross_sectional_zscore:
            self._processor = None
            self._column_processors = {}
        elif self.process_type == 'standardization' and isinstance(X, pd.DataFrame):
            self._processor = None
            self._column_processors = {}
            for col in X.columns:
                col_data = X[col].dropna()
                if len(col_data) > 0:
                    col_processor = self._processor_class(**processor_params)
                    col_processor.fit(col_data)
                    self._column_processors[col] = col_processor
        else:
            # 其他类型: 全局展平 fit + 按列 transform
            self._processor = self._processor_class(**processor_params)
            # 拟合 - 需要展平数据
            if isinstance(X, pd.DataFrame):
                flat_data = X.values.flatten()
                flat_data = flat_data[~np.isnan(flat_data)]
            else:
                flat_data = X

            if len(flat_data) > 0:
                self._processor.fit(flat_data)

        self.is_fitted = True
        logger.info(f"{self.process_type} 处理器拟合完成，方法: {self.method}")
        return self

    def transform(self, X: pd.DataFrame, **kwargs) -> pd.DataFrame:
        """应用处理 — P2.4: REQUIRED 依赖, _processor/_column_processors 必非空"""
        # ABLATION E1: enabled=False → identity (返回 X 原样)
        if not self.enabled:
            return X

        if not self.is_fitted:
            raise ValueError("处理器未拟合，请先调用 fit()")

        # DEFECT-PL-01: outlier 逐日截面 (只用当日行)
        if self._cross_sectional_outlier:
            return self._transform_outlier_cross_sectional(X)

        # P0-3 fix: 横截面 z_score (rank-preserving)
        # x_i(t) = (x_i(t) - mean_t) / std_t  → 每期独立, 不改变截面排序
        if self._cross_sectional_zscore:
            result = X.copy()
            row_means = result.mean(axis=1)
            row_stds = result.std(axis=1)
            row_stds = row_stds.replace(0, 1.0)
            result = result.sub(row_means, axis=0).div(row_stds, axis=0)
            return result

        # PL-02: identity 短路 (与 enabled=False 语义一致, 不复制)
        if self._identity_transformation:
            return X

        # PL-02: 逐日截面 rank
        if self._cross_sectional_rank:
            return self._transform_rank_cross_sectional(X)

        # P1.3 修复: standardization 类型按列应用对应 processor
        if self.process_type == 'standardization' and self._column_processors:
            result = X.copy()
            for col in X.columns:
                if col not in self._column_processors:
                    continue
                col_data = X[col].dropna()
                if len(col_data) > 0:
                    try:
                        transformed = self._column_processors[col].transform(col_data)
                        result.loc[col_data.index, col] = transformed
                    except (ValueError, TypeError, RuntimeError) as e:
                        logger.warning(f"列 {col} 变换失败: {e}，保持原值")
            return result

        # 对 DataFrame 的每一列应用变换
        result = X.copy()

        for col in X.columns:
            col_data = X[col].dropna()
            if len(col_data) > 0:
                try:
                    transformed = self._processor.transform(col_data)
                    result.loc[col_data.index, col] = transformed
                except (ValueError, TypeError, RuntimeError) as e:
                    logger.warning(f"列 {col} 变换失败: {e}，保持原值")

        return result

    def _transform_outlier_cross_sectional(self, X: pd.DataFrame) -> pd.DataFrame:
        """逐日横截面去极值: 每行只使用该行数据."""
        if not isinstance(X, pd.DataFrame):
            raise TypeError(
                f"ProcessingAdapter(outlier): 需要 pd.DataFrame, "
                f"收到 {type(X).__name__}"
            )
        if X.index.has_duplicates or X.columns.has_duplicates:
            raise ValueError("ProcessingAdapter(outlier): index/columns 必须唯一")
        if X.empty:
            return X.copy()

        try:
            if self.method == 'percentile':
                return self._transform_outlier_percentile(X)
            return self._transform_outlier_rowwise(X)
        except (TypeError, ValueError) as exc:
            raise TypeError(
                "ProcessingAdapter(outlier): 输入必须为数值型 DataFrame"
            ) from exc

    def _transform_outlier_percentile(self, X: pd.DataFrame) -> pd.DataFrame:
        valid = X.notna().sum(axis=1) >= _MIN_OUTLIER_CROSS_SECTION_OBS
        lower = X.quantile(
            self._outlier_percentile_lower / 100.0, axis=1
        ).where(valid)
        upper = X.quantile(
            self._outlier_percentile_upper / 100.0, axis=1
        ).where(valid)
        return X.clip(lower=lower, upper=upper, axis=0)

    def _transform_outlier_rowwise(self, X: pd.DataFrame) -> pd.DataFrame:
        """其他方法: 逐行复用 detector, 保留原截断语义 (smooth clip / sigmoid)."""
        values = X.to_numpy(dtype=float, copy=True)
        valid = np.sum(~np.isnan(values), axis=1)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', RuntimeWarning)
            dispersion = np.nanstd(values, axis=1)
        rows = np.flatnonzero(
            (valid >= _MIN_OUTLIER_CROSS_SECTION_OBS) & (dispersion > 1e-15)
        )
        if rows.size:
            detector = self._processor_class(
                method=self.method,
                auto_select=False,
                **self._outlier_detector_kwargs,
            )
            for i in rows:
                detector.fit(values[i])
                values[i] = detector.transform(values[i])
        return pd.DataFrame(values, index=X.index, columns=X.columns)

    def _transform_rank_cross_sectional(self, X: pd.DataFrame) -> pd.DataFrame:
        """逐日截面 rank -> target_distribution (PL-02).

        无状态: 每个截面只使用当日有效值. 截断不变式结构成立.
        """
        if not isinstance(X, pd.DataFrame):
            raise TypeError(
                f"ProcessingAdapter(transformation, method='rank'): "
                f"需要 pd.DataFrame, 收到 {type(X).__name__}"
            )
        if X.index.has_duplicates or X.columns.has_duplicates:
            raise ValueError(
                "ProcessingAdapter(transformation, method='rank'): index/columns 必须唯一"
            )
        if X.empty:
            return X.copy()

        # 延迟导入: 保持 mock 路径不受影响
        from factor_pipeline.modules.factor_adaptive_winsor.core.transformers import (
            rank_transform_1d,
        )

        arr = X.to_numpy(dtype=float)
        out = np.empty_like(arr)
        n_valid = np.isfinite(arr).sum(axis=1)

        for i in range(arr.shape[0]):
            row = arr[i]
            if n_valid[i] < 2:
                # N<2 无法排名; 原样返回, 避免 nanmean/nanstd 的空切片警告
                out[i] = row
                continue
            if n_valid[i] < _MIN_RANK_CROSS_SECTION_OBS:
                mu = np.nanmean(row)
                sd = np.nanstd(row, ddof=1)
                if np.isfinite(sd) and sd > 0:
                    out[i] = (row - mu) / sd
                else:
                    out[i] = row
            else:
                out[i] = rank_transform_1d(row, self.target_distribution)

        n_small = int(
            ((n_valid >= 2) & (n_valid < _MIN_RANK_CROSS_SECTION_OBS)).sum()
        )
        n_degenerate = int((n_valid < 2).sum())
        if n_small:
            logger.warning(
                "PL-02 rank: %d 个截面 N<%d, 回落截面 z-score",
                n_small, _MIN_RANK_CROSS_SECTION_OBS,
            )
        if n_degenerate:
            logger.warning(
                "PL-02 rank: %d 个截面 N<2, 原样返回", n_degenerate,
            )

        return pd.DataFrame(out, index=X.index, columns=X.columns)

    def get_stats(self) -> Dict[str, Any]:
        stats = super().get_stats()
        stats['process_type'] = self.process_type
        stats['method'] = self.method
        stats['requested_method'] = self.requested_method
        if self._cross_sectional_outlier:
            stats['outlier_scope'] = 'cross_sectional'
            stats['percentile_lower'] = self._outlier_percentile_lower
            stats['percentile_upper'] = self._outlier_percentile_upper
        if self._cross_sectional_rank:
            stats['transform_scope'] = 'cross_sectional'
            stats['target_distribution'] = self.target_distribution
        stats['fallback_mode'] = self.is_fallback_mode
        if self._processor and hasattr(self._processor, 'fitted_params'):
            stats['fitted_params'] = self._processor.fitted_params
        return stats
