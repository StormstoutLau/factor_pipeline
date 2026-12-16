# -*- coding: utf-8 -*-
"""v3.9.0 不变量包：导入即注册（副作用），避免 pytest 收集顺序依赖。"""
from .registry import INVARIANTS, Invariant, get_panel, register, run_all
from . import backtest_engine  # noqa: F401,E402
from . import factor_metrics  # noqa: F401,E402
from . import data_bridge  # noqa: F401,E402
from . import execution_core  # noqa: F401,E402
from . import winsor  # noqa: F401,E402
# P-059：v3.9.0 之后新增模块不变量（I13~I20）
from . import overlay  # noqa: F401,E402
from . import streaming  # noqa: F401,E402
from . import pit_mask  # noqa: F401,E402
from . import alignment  # noqa: F401,E402
from . import report  # noqa: F401,E402
from . import tradability_inputs  # noqa: F401,E402
from . import tradability_loader  # noqa: F401,E402
from . import execution_shell_alignment  # noqa: F401,E402

__all__ = ["INVARIANTS", "Invariant", "register", "run_all", "get_panel"]
