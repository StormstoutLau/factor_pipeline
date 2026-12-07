# -*- coding: utf-8 -*-
"""插补步骤适配器（封装内化 factor_imputer）。"""

import logging
from typing import Any, Dict

import pandas as pd

from ..exceptions import AdapterImportError
from ._imports import _import_external_class
from .base import PipelineStep

logger = logging.getLogger("factor_pipeline.adapters")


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
