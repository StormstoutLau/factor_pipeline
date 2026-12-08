# -*- coding: utf-8 -*-
"""适配器模块

将三个独立的 v2.0 模块统一封装为 PipelineStep 接口。
按步骤类型拆分；包级再导出保持既有导入契约。
"""
from ._imports import _import_external_class as _import_external_class
from ._imports import _temp_sys_path as _temp_sys_path
from .base import PipelineStep
from .garch import GarchWhiteningAdapter, HAS_ARCH as HAS_ARCH, _arch_model as _arch_model
from .imputer import ImputerAdapter
from .neutralizer import NeutralizerAdapter
from .orthogonalizer import OrthogonalizerAdapter
from .processing import (
    ProcessingAdapter,
    _MIN_RANK_CROSS_SECTION_OBS as _MIN_RANK_CROSS_SECTION_OBS,
    _TRANSFORMATION_ALIASES as _TRANSFORMATION_ALIASES,
    _TRANSFORMATION_METHODS as _TRANSFORMATION_METHODS,
)

__all__ = [
    "PipelineStep",
    "ImputerAdapter",
    "ProcessingAdapter",
    "NeutralizerAdapter",
    "GarchWhiteningAdapter",
    "OrthogonalizerAdapter",
]
