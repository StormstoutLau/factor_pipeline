# -*- coding: utf-8 -*-
"""动态导入工具函数（外部模块按路径导入 + sys.path 临时上下文）。"""

import contextlib
import importlib
import logging
import os
import sys
from typing import Optional, Type

logger = logging.getLogger("factor_pipeline.adapters")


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
        # 包化后 __file__ 位于 adapters/ 下, 基准目录上移一级,
        # 与拆分前 adapters.py 的解析口径保持一致（'../Factor_DB' 等调用不变）。
        base_dir = os.path.dirname(os.path.dirname(__file__))
        full_path = os.path.join(base_dir, module_path)
        with _temp_sys_path(full_path):
            module = importlib.import_module(import_path)
            return getattr(module, class_name)
    except (ImportError, AttributeError, ModuleNotFoundError) as e:
        logger.warning(
            f"无法从 {module_path}/{import_path} 导入 {class_name}: {e}"
        )
        return None
