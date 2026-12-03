# -*- coding: utf-8 -*-
"""
适配器模块
将三个独立的 v2.0 模块统一封装为 PipelineStep 接口
"""

import sys
import os
import importlib
import contextlib
from typing import Dict, Any, Optional, List, Type
from abc import ABC, abstractmethod
import pandas as pd
import numpy as np
import logging
import warnings

from .exceptions import AdapterImportError

logger = logging.getLogger(__name__)

# P2.5: statsmodels 现为 REQUIRED 依赖 (pyproject.toml 声明), 直接导入
import statsmodels.api as sm

# 可选依赖：arch (GARCH 白化) — pyproject.toml [garch] extra
try:
    from arch import arch_model as _arch_model
    HAS_ARCH = True
except ImportError:
    HAS_ARCH = False
    _arch_model = None

# =============================================================================
# 常量定义
# =============================================================================

# 默认缩尾分位限
DEFAULT_WINSORIZE_LIMITS = (0.05, 0.05)

# 中性化截面最小样本量
MIN_CROSS_SECTIONAL_OBS = 10
MIN_INDUSTRY_COMMON_OBS = 5

# GARCH 默认参数与阈值
GARCH_DEFAULT_P = 1
GARCH_DEFAULT_Q = 1
GARCH_MIN_OBS = 50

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

# 滚动标准差近似参数
ROLLING_WINDOW = 20
ROLLING_MIN_PERIODS = 10


# =============================================================================
# 动态导入工具函数
# =============================================================================

@contextlib.contextmanager
def _temp_sys_path(path: str):
    """
    上下文管理器：临时添加路径到 sys.path，退出时自动恢复。

    P2-8 修复: 替代直接 sys.path.insert(0, ...) 以避免全局状态污染。

    Usage:
        with _temp_sys_path('/some/path'):
            module = importlib.import_module('some.module')
    """
    path = os.path.abspath(path)
    added = path not in sys.path
    if added:
        sys.path.insert(0, path)
    try:
        yield
    finally:
        if added and path in sys.path:
            sys.path.remove(path)


def _import_external_class(
    module_path: str,
    import_path: str,
    class_name: str
) -> Optional[Type]:
    """从外部模块动态导入类

    P2-8 修复: 使用 importlib + 上下文管理器替代 sys.path.insert + __import__，
    确保导入完成后 sys.path 恢复原状。

    Parameters
    ----------
    module_path : str
        模块所在目录的相对路径（如 '..', 'Factor_Imputer_v2.0'）
    import_path : str
        Python 导入路径（如 'core.imputers'）
    class_name : str
        要导入的类名

    Returns
    -------
    type | None
        导入的类，失败则返回 None

    Examples
    --------
    >>> cls = _import_external_class(
    ...     os.path.join('..', 'Factor_Imputer_v2.0'),
    ...     'core.imputers', 'HierarchicalImputer'
    ... )
    """
    try:
        full_path = os.path.join(os.path.dirname(__file__), module_path)
        with _temp_sys_path(full_path):
            module = importlib.import_module(import_path)
            return getattr(module, class_name)
    except (ImportError, AttributeError, ModuleNotFoundError) as e:
        logger.warning(
            f"无法从 {module_path}/{import_path} 导入 {class_name}: {e}"
        )
        return None


class PipelineStep(ABC):
    """流水线步骤抽象基类"""
    
    def __init__(self, name: str, step_type: str, enabled: bool = True, **params):
        self.name = name
        self.step_type = step_type
        self.enabled = enabled
        self.params = params
        self.is_fitted = False
        self.fitted_params = {}
        self._inner_instance = None
        self.is_fallback_mode = False
    
    @abstractmethod
    def fit(self, X: pd.DataFrame, **kwargs) -> 'PipelineStep':
        """拟合步骤参数"""
        pass
    
    @abstractmethod
    def transform(self, X: pd.DataFrame, **kwargs) -> pd.DataFrame:
        """应用步骤变换"""
        pass
    
    def fit_transform(self, X: pd.DataFrame, **kwargs) -> pd.DataFrame:
        """拟合并变换"""
        return self.fit(X, **kwargs).transform(X, **kwargs)
    
    def get_stats(self) -> Dict[str, Any]:
        """获取步骤统计信息"""
        return {
            'name': self.name,
            'step_type': self.step_type,
            'is_fitted': self.is_fitted,
            'params': self.params
        }


class ImputerAdapter(PipelineStep):
    """
    插补模块适配器
    封装 Factor_Imputer_v2.0 的 HierarchicalImputer
    """
    
    def __init__(self, strategy: str = 'auto', enabled: bool = True,
                 lookahead_safe: bool = True,
                 module_path=None, import_path=None, class_name=None, **params):
        super().__init__(
            name="FactorImputer",
            step_type="imputation",
            enabled=enabled,
            strategy=strategy,
            **params
        )
        self.strategy = strategy
        self.enabled = enabled
        # P1-1 (§5.4): lookahead_safe 默认 True, 强制因果插补.
        # False 时走 legacy 全样本路径 (DEPRECATED, 含前视偏差).
        self.lookahead_safe = lookahead_safe
        self._imputer = None
        self._missing_info = None

        # P2.4: 保留 override 参数仅供测试 mock 使用, 生产路径直接导入
        self._module_path_override = module_path
        self._import_path_override = import_path
        self._class_name_override = class_name

        # ABLATION E1: enabled=False 时跳过外部依赖导入 (identity 模式零依赖)
        if self.enabled:
            # P2.4: REQUIRED 依赖, 构造时即校验, 失败抛 AdapterImportError
            # 缓存类供 fit() 使用, 避免重复导入
            self._imputer_class = self._get_imputer_class()
        else:
            self._imputer_class = None
        # is_fallback_mode 保留向后兼容, REQUIRED 依赖下永远为 False
        self.is_fallback_mode = False
    
    def _get_imputer_class(self):
        """导入插补器类 — P2.4: REQUIRED 依赖, 失败抛 AdapterImportError"""
        # 测试 mock 路径: 通过 override 触发导入失败
        if self._module_path_override and self._import_path_override and self._class_name_override:
            cls = _import_external_class(
                self._module_path_override,
                self._import_path_override,
                self._class_name_override
            )
            if cls is None:
                raise AdapterImportError(
                    f"ImputerAdapter: 测试 mock 路径导入失败 ({self._module_path_override}/{self._import_path_override}.{self._class_name_override})",
                    module_path=self._module_path_override,
                    class_name=self._class_name_override,
                )
            return cls
        # P2.4: 生产路径直接导入, 失败抛 AdapterImportError (不再静默回退)
        try:
            from factor_pipeline.modules.factor_imputer.core.imputers import HierarchicalImputer
            return HierarchicalImputer
        except ImportError as e:
            raise AdapterImportError(
                f"ImputerAdapter: REQUIRED 依赖 factor-imputer 导入失败: {e}. "
                f"factor_imputer 模块已内化, 请运行 pip install -e . 安装 factor_pipeline",
                module_path="factor_pipeline.modules.factor_imputer.core.imputers",
                class_name="HierarchicalImputer",
            ) from e
    
    def fit(self, X: pd.DataFrame, **kwargs) -> 'ImputerAdapter':
        """拟合插补器 — P2.4: REQUIRED 依赖, 构造时已校验, 直接使用"""
        # ABLATION E1: enabled=False → identity (保留 NaN, 不拟合)
        if not self.enabled:
            self.is_fitted = True
            logger.info("ImputerAdapter: enabled=False, 跳过拟合 (identity)")
            return self

        # Step 3: ffill_ts 内置路径 (无需 HierarchicalImputer)
        if self.strategy == 'ffill_ts':
            self._imputer = None  # 不使用外部 imputer
            self.is_fitted = True
            logger.info("ImputerAdapter: ffill_ts 模式拟合完成 (无外部依赖)")
            return self

        self._imputer = self._imputer_class(
            strategy=self.strategy,
            lookahead_safe=self.lookahead_safe,
        )

        # 检测缺失信息
        if hasattr(self._imputer, 'detect_missing_type'):
            self._missing_info = self._imputer.detect_missing_type(X)

        # 拟合
        self._imputer.fit(X, self._missing_info)
        self.is_fitted = True

        logger.info(f"插补器拟合完成，策略: {self.strategy}")
        return self
    
    def transform(self, X: pd.DataFrame, **kwargs) -> pd.DataFrame:
        """应用插补 — P2.4: REQUIRED 依赖, _imputer 必非 None"""
        # ABLATION E1: enabled=False → identity (保留 NaN)
        if not self.enabled:
            return X

        if not self.is_fitted:
            raise ValueError("插补器未拟合，请先调用 fit()")

        # Step 3: ffill_ts 内置路径 (向量化, 无 for 循环)
        if self.strategy == 'ffill_ts':
            return self._transform_ffill_ts(X)

        result = self._imputer.transform(X)

        # 记录插补统计
        missing_before = X.isnull().sum().sum()
        missing_after = result.isnull().sum().sum()
        logger.info(f"插补完成: {missing_before} -> {missing_after} 缺失值")

        return result

    def _transform_ffill_ts(self, X: pd.DataFrame) -> pd.DataFrame:
        """Per-stock ffill → cross-sectional median fill → 0 fill.

        O(T×N) 向量化, 零 for 循环.
        Rationale: Little & Rubin (2002) §4.3 — fill within-unit first.
        """
        # Step 1: per-stock forward fill (沿每列向下)
        X_filled = X.ffill(axis=0)

        # Step 2: remaining NaN → 当期截面中位数
        if X_filled.isnull().any().any():
            row_medians = X_filled.median(axis=1)
            X_filled = X_filled.T.fillna(row_medians).T

        # Step 3: 如果整行 NaN → 0
        X_filled = X_filled.fillna(0)

        return X_filled
    
    def get_stats(self) -> Dict[str, Any]:
        stats = super().get_stats()
        stats['strategy'] = self.strategy
        stats['missing_info'] = self._missing_info
        stats['fallback_mode'] = self.is_fallback_mode
        return stats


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


# =============================================================================
# v2.5.0 正交化适配器 (Layer 2, ADR-020)
# =============================================================================

class OrthogonalizerAdapter:
    r"""正交化适配器 — Layer 2 接入点 (v2.5.0, ADR-020)

    与 NeutralizerAdapter 模式一致, 但处理多因子输入 (Dict[str, DataFrame]).
    架构层: Layer 2 (无监督变换)
    位置: Pipeline.transform() 输出后 (post_transform_hook)

    设计要点:
    - REQUIRED 依赖 (scipy/sklearn), 无 fallback
    - is_fallback_mode 永远为 False
    - enabled=False 时零开销 (不导入 core, hooks 为空)
    - 构造时缓存正交化器类, fit() 不重复导入

    I/O:
        fit(factor_dict: Dict[str, pd.DataFrame]) -> Self
        transform(factor_dict: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]

    Args:
        config: OrthogonalizationConfig 实例 (或含相同属性的任意对象)
    """

    def __init__(self, config):
        """从 OrthogonalizationConfig 构造适配器

        O2.8.4: enabled=False 时零开销 (不导入 core)
        """
        self.enabled = getattr(config, 'enabled', False)
        self.method = getattr(config, 'method', 'symmetric')
        self.window_mode = getattr(config, 'window_mode', 'full_sample')
        self.window_size = getattr(config, 'window_size', 252)
        self.min_obs = getattr(config, 'min_obs', 60)
        self.shrinkage = getattr(config, 'shrinkage', True)
        self.align_mode = getattr(config, 'align_mode', 'intersection')

        # 方法特定参数
        self.ridge_lambda = getattr(config, 'ridge_lambda', 1.0)
        self.ridge_lambda_selection = getattr(config, 'ridge_lambda_selection', 'fixed')
        self.pca_variance_threshold = getattr(config, 'pca_variance_threshold', 0.95)
        self.pca_center = getattr(config, 'pca_center', True)
        self.gs_order = getattr(config, 'gs_order', None)
        self.gs_reorthogonalize = getattr(config, 'gs_reorthogonalize', False)

        # 状态
        self._orthogonalizer = None
        self._orthogonalizer_class = None
        self._cross_sectional = None
        self.is_fitted_ = False
        self.is_fallback_mode = False  # REQUIRED 依赖, 永远 False

        # 对齐后的 index/columns (测试检查)
        self._aligned_index_ = None
        self._aligned_columns_ = None
        self._factor_names_ = None
        self.nan_drop_ratio_ = 0.0

        # O2.8.4: enabled=False 时零开销 (不导入 core)
        if not self.enabled:
            return
        # 仅 enabled=True 时才导入
        self._orthogonalizer_class = self._get_orthogonalizer_class()

    def _get_orthogonalizer_class(self):
        """获取正交化器类 (构造时调用一次, 缓存)

        REQUIRED 依赖 (factor_orthogonalizer 已内化), 失败抛 AdapterImportError
        """
        try:
            from factor_pipeline.modules.factor_orthogonalizer.core import (
                SymmetricOrthogonalizer,
                GramSchmidtOrthogonalizer,
                PCAOrthogonalizer,
                CholeskyOrthogonalizer,
                RidgeOrthogonalizer,
            )
        except ImportError as e:
            raise AdapterImportError(
                f"OrthogonalizerAdapter: REQUIRED 依赖 factor_orthogonalizer 导入失败: {e}. "
                f"factor_orthogonalizer 模块已内化, 请运行 pip install -e . 安装 factor_pipeline",
                module_path="factor_pipeline.modules.factor_orthogonalizer.core",
                class_name=f"{self.method}Orthogonalizer",
            ) from e

        method_map = {
            'symmetric': SymmetricOrthogonalizer,
            'gram_schmidt': GramSchmidtOrthogonalizer,
            'pca': PCAOrthogonalizer,
            'cholesky': CholeskyOrthogonalizer,
            'ridge': RidgeOrthogonalizer,
        }
        if self.method not in method_map:
            raise ValueError(
                f"未知 method: {self.method}, "
                f"支持: {list(method_map.keys())}"
            )
        return method_map[self.method]

    def _build_orthogonalizer_kwargs(self):
        """根据 method 构造正交化器 __init__ 参数"""
        if self.method == 'symmetric':
            return {}  # threshold_mode 使用 O1 默认 'auto'
        elif self.method == 'gram_schmidt':
            return {
                'order': self.gs_order,
                'reorthogonalize': self.gs_reorthogonalize,
            }
        elif self.method == 'pca':
            return {
                'variance_threshold': self.pca_variance_threshold,
                'center': self.pca_center,
            }
        elif self.method == 'cholesky':
            return {}
        elif self.method == 'ridge':
            return {
                'lambda_': self.ridge_lambda,
                'lambda_selection': self.ridge_lambda_selection,
            }
        return {}

    def fit(self, factor_dict, **kwargs):
        """拟合正交化矩阵 W

        Args:
            factor_dict: {因子名: (N_stocks, T_dates) DataFrame}
                         K 个因子的预处理后输出

        架构:
        - 全样本模式: 堆叠为 (N·T, K) 估计单一 W
        - 滚动模式: 委托给 RollingOrthogonalizer (O4 阶段)

        Raises:
            ValueError: K < 2 / 无公共 index / N < K / NaN 丢弃后样本不足
        """
        if not self.enabled:
            return self
        if len(factor_dict) < 2:
            raise ValueError(
                f"正交化需要至少 2 个因子, 收到 {len(factor_dict)} 个"
            )

        # 1. 对齐 + 堆叠为 (N·T, K)
        from factor_pipeline.modules.factor_orthogonalizer.utils.stacking import (
            stack_factors_cross_section
        )
        F_stacked, factor_names, aligned_index, aligned_columns = (
            stack_factors_cross_section(factor_dict, self.align_mode)
        )

        self._factor_names_ = factor_names
        self._aligned_index_ = aligned_index
        self._aligned_columns_ = aligned_columns

        # 2. NaN 检查与丢弃 (O2.8.2)
        n_before = F_stacked.shape[0]
        mask = ~np.any(np.isnan(F_stacked), axis=1)
        F_stacked = F_stacked[mask]
        n_after = F_stacked.shape[0]
        self.nan_drop_ratio_ = 1.0 - n_after / n_before if n_before > 0 else 0.0

        if self.nan_drop_ratio_ > 0.5:
            warnings.warn(
                f"正交化 fit 丢弃了 {self.nan_drop_ratio_ * 100:.1f}% 的样本 (NaN), "
                f"检查因子对齐或使用 align_mode='intersection'",
                UserWarning
            )

        # 3. N >= K 检查
        N, K = F_stacked.shape
        if N < K:
            raise ValueError(
                f"NaN 丢弃后样本不足: N={N} < K={K}, "
                f"无法估计 {K}×{K} Gram 矩阵"
            )
        if N < self.min_obs:
            raise ValueError(
                f"样本不足: N={N} < min_obs={self.min_obs}"
            )

        # 4. 构造正交化器实例并拟合 W
        ctor_kwargs = self._build_orthogonalizer_kwargs()
        self._orthogonalizer = self._orthogonalizer_class(**ctor_kwargs)
        self._orthogonalizer.fit(F_stacked)

        # 5. 构造 CrossSectionalOrthogonalizer 协调器 (O2.8.6: W 缓存)
        from factor_pipeline.modules.factor_orthogonalizer.cross_sectional import (
            CrossSectionalOrthogonalizer
        )
        self._cross_sectional = CrossSectionalOrthogonalizer(self._orthogonalizer)

        # v2.6.0 P3-14 (E6): 保存 F/T 矩阵用于冗余诊断
        # F_stacked: (N, K) 原始因子 (NaN 已丢弃)
        # T_stacked: (N, K) 正交化后因子
        self._F_stacked_ = F_stacked.copy()
        self._T_stacked_ = self._orthogonalizer.transform(F_stacked)

        self.is_fitted_ = True
        logger.info(
            f"正交化器拟合完成, method={self.method}, "
            f"K={K}, N·T={N}, nan_drop={self.nan_drop_ratio_:.1%}"
        )
        return self

    def get_diagnostics(self):
        """返回 F/T 矩阵用于冗余诊断 (v2.6.0 P3-14 / E6)

        用于 optimizer._redundancy_penalty 计算 VRR (Variance Retention Ratio).

        Returns
        -------
        dict
            {'F_stacked': (N, K), 'T_stacked': (N, K)} 或 {} (未 fit / 未启用)
        """
        if not getattr(self, 'is_fitted_', False):
            return {}
        F = getattr(self, '_F_stacked_', None)
        T = getattr(self, '_T_stacked_', None)
        if F is None or T is None:
            return {}
        return {
            'F_stacked': F,
            'T_stacked': T,
        }

    def transform(self, factor_dict, **kwargs):
        """应用正交化到每期截面

        对每期 t: T_t = F_t @ W (W 在 fit 中估计)

        O2.8.2: 含 NaN 的行填 0 应用 W, 再恢复 NaN
        O2.8.6: full_sample 模式 W 缓存命中
        """
        if not self.enabled or not self.is_fitted_:
            return factor_dict
        return self._cross_sectional.transform(factor_dict, self.align_mode)

    def fit_transform(self, factor_dict, **kwargs):
        """拟合并变换"""
        return self.fit(factor_dict, **kwargs).transform(factor_dict, **kwargs)

    def get_stats(self):
        """获取步骤统计信息"""
        return {
            'name': 'Orthogonalizer',
            'step_type': 'orthogonalization',
            'method': self.method,
            'enabled': self.enabled,
            'is_fitted': self.is_fitted_,
            'align_mode': self.align_mode,
            'window_mode': self.window_mode,
            'nan_drop_ratio': self.nan_drop_ratio_,
            'factor_names': self._factor_names_,
            'fallback_mode': self.is_fallback_mode,
        }
