# -*- coding: utf-8 -*-
"""流水线步骤抽象基类。"""

from abc import ABC, abstractmethod
from typing import Any, Dict

import pandas as pd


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
