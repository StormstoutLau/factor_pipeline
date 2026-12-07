# 实施文档：P-042b 工程基线收口（CI 静态检查 / adapters 拆分）

---

id: p042b-engineering-baseline-ci-adapters-IMPLEMENTATION
type: implementation
version: 1.2
status: verified
date: 2026-12-07
depends: [p042b-engineering-baseline-ci-adapters-DESIGN, p042b-engineering-baseline-ci-adapters-RESEARCH]
upstream: null
---

> **Feature**: P-042 ① `ruff` + `mypy` 进 CI 且绿；④ `adapters.py`（1546 行）拆为同路径包 `adapters/`。
> **创建日期**: 2026-12-07
> **状态**: verified（v1.2，2026-12-07：Step 9 实施完成并回填 §14；Step 6 异构复核记录 §13，v1.1 时点）
> **Spec 步骤**: Step 5-6
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.2 verified；Step 5 前置回填 S5-0）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **基线**: v3.14.2，全量 **2483 passed / 36 skipped / 0 failed**；测试入口 `python -m pytest`（U-9 方案 A）

---

## 1. 实施目标与验收口径

**零新增运行时依赖、默认数值路径零变更**，完成：

| 债项 | 实施结果 | 验收承载 |
|---|---|---|
| ① ruff | `[tool.ruff]` 窄集 + CI `ruff check .` 绿 | T042b-9/11/13 |
| ① mypy | `[tool.mypy]` + 白名单 + CI `mypy` 绿 | T042b-10/11 + `MYPY_BASELINE.md` |
| ① 阻断缺陷 | L183 类型注释 + 10 处 F821 + 1 处 NameError 顺序 | T042b-13/14/15 |
| ④ adapters | `adapters.py` → `adapters/` 包（8 文件），导入契约不变 | T042b-1~8/17 |
| 发布 | 版本 3.15.0 八锚点 + CHANGELOG + ADR-060 | T042b-16 |

**测试预算**：T042b-1~17 中 **14 红 + 3 守护**（1/2/5/6/7/9/10/11/12/13/14/15/16/17 红；3/4/8 守护）。
**全量目标**：2483 + 17 = **2500 passed / 36 skipped / 0 failed**（环境内存噪声用例按既有协议：deselect 取证 + 单测复跑）。

## 2. 实施前置状态（2026-12-07 树）

| 项 | 当前值 | 核验方式 |
|---|---|---|
| 包版本 | 3.14.2（八锚点） | §7 锚点表 |
| `adapters.py` | 1546 行，6 类 + 2 工具 | `(Get-Content adapters.py).Count` |
| 导入契约 | ~59 处命中（含私有工具/常量/`HAS_ARCH`） | `Grep factor_pipeline\.adapters` |
| CI | 仅 `test` / `lock-check` / `coverage`，无 lint | `ci.yml` L42-L191 |
| tox lint | 仅 yaml + 3×`py_compile` | `tox.ini` L69-L79 |
| ruff | 未安装；0.17.6 实测于隔离 venv | `out/p042b_toolvenv` |
| mypy | 本机 1.14.1；2.4.1 隔离 venv | `out/p042b_mypy241_silent_tv.txt` |
| mypy 基线 | `modules/` **266**（2.4.1）；`backtest/` 被 L183 阻断 | §I-8 |
| F821 | 全仓 **10**（含 notebooks 1） | `out/p042b_ruff_minimal_list.txt` |
| 全量基线 | 2483 passed / 36 skipped / 0 failed | P-042a 收口 |

## 3. 实施顺序总览

| 阶段 | 条目 | 说明 | 可并行 |
|---|---|---|---|
| A 测试先行 | I-9 | 先落测试文件，Step 9 跑红 | — |
| B 阻断缺陷 | I-1 → I-2 → I-3 | L183 必须先修，否则 mypy 无法启动 | 否（I-1 最先） |
| C 工具门禁 | I-4 / I-5 / I-6 / I-8 | 配置 + CI job + tox + 基线台账 | I-4 先于 I-8 |
| D 包化 | I-7 → I-10 | 拆分 + 手工脚本路径同步 | 否（同一次提交） |
| E 发布 | I-11~I-15 | 版本/CHANGELOG/ADR/文档 | I-11 最后 |

**Step 9 执行序**：写 I-9 → 跑红（`out/p042b_step9_red.log`）→ I-1~I-8、I-10 → 拆分 I-7 → I-11~I-15 → 跑绿 → 定向回归 → 全量。

## 4. 逐文件实施清单

### I-1 `backtest/execution/shell/loaders.py` L183 类型注释

- **锚点**：L182-L183。
- **改前**：

```python
rows = []          # type: list
acc = {}           # type: Dict[int, list]  code -> [rsum, r2sum, n]
```

- **改后**：

```python
rows = []          # type: list
# code -> [rsum, r2sum, n]
acc = {}           # type: Dict[int, list]
```

- **验证**：`out/p042b_toolvenv\Scripts\python.exe -m mypy factor_pipeline/backtest ...` 不再出现 `[syntax]`。

### I-2 三处 F821（前向引用/注解导入）

**I-2a `backtest/data_bridge.py`**

- 锚点：L16-L22（导入区）、L117（返回注解）。
- 改动：`from typing import Dict, Optional, Tuple` → 增加 `TYPE_CHECKING`；新增：

```python
if TYPE_CHECKING:  # pragma: no cover - 仅类型检查
    from Factor_Trading_v3_0.core.data_v3 import DataLoaderV3
```

**I-2b `backtest/multiple_testing.py`**

- 锚点：L26（`from typing import List, Tuple`）、L649-L650。
- 改动：

```python
from typing import TYPE_CHECKING, List, Tuple
if TYPE_CHECKING:  # pragma: no cover
    import pandas as pd
```

**I-2c `notebooks/demo_v3_1_0.py`**

- 锚点：`_plot_W_heatmap` L400-L410。
- 改动：函数体首行加 `import matplotlib.pyplot as plt`（与调用方 L389 的局部导入同构）。

### I-3 中性化模块两处缺陷

**I-3a `modules/factor_neutralizer/core/FactorNeutralizer.py` L772-L774**

- **改前**：

```python
del X_clean, y_clean, residuals
if not NUMBA_AVAILABLE or len(y_clean) <= 50:
    del X_pinv, beta
```

- **改后**：

```python
if not NUMBA_AVAILABLE or len(y_clean) <= 50:
    del X_pinv, beta
del X_clean, y_clean, residuals
```

- 说明：消除 NUMBA 可用时的 `NameError`（错误路径修复，数值不变）。

**I-3b `modules/factor_neutralizer/utils/error_handling.py`**

- 锚点：L5-L11（导入区）、L282（`pd` 注解）、L297-L303（`np` 使用）、L353-L355（`json.dump` 使用）、L369-L371（底部导入）。
- 改动：顶部增加 `import numpy as np`、`import pandas as pd`、`import json`（S6-4：`json` 实际服务于 L355 `json.dump`，L371 底部导入**上移**而非删除）；删除 L369-L370 的重复 `import pandas as pd` 与注释行。
- 验证：`from factor_pipeline.modules.factor_neutralizer.utils.error_handling import create_fallback_data; create_fallback_data((3, 2), "zeros").shape == (3, 2)`。

### I-4 `pyproject.toml`：ruff / mypy 配置

- 锚点：文件末尾（L82 之后）追加；`[tool.pytest.ini_options]` 不动。
- 追加全文：

```toml
[tool.ruff]
target-version = "py39"
extend-exclude = ["out"]

[tool.ruff.lint]
select = ["E9", "F63", "F7", "F82"]

[tool.mypy]
python_version = "3.9"
explicit_package_bases = true
ignore_missing_imports = true
follow_imports = "silent"
warn_unused_configs = true
show_error_codes = true

[[tool.mypy.overrides]]
module = ["factor_pipeline.modules.factor_imputer.*"]
ignore_errors = true
# TD-TYPE-01：基线 135（mypy 2.4.1，2026-12-07）；错误清零后移除

[[tool.mypy.overrides]]
module = ["factor_pipeline.modules.factor_adaptive_winsor.*"]
ignore_errors = true
# TD-TYPE-02：基线 51（mypy 2.4.1，2026-12-07）；错误清零后移除
```

- 说明：白名单候选仅 2 条（≤6 上限）；`backtest` 条目由 Step 9 首跑后按 `MYPY_BASELINE.md` 决定是否新增。

### I-5 `.github/workflows/ci.yml`：lint job

- **env 扩展**（L37-L41 区块内追加 2 行）：

```yaml
  RUFF_VERSION: "0.17.6"
  MYPY_VERSION: "2.4.1"
```

- **新增 job**（插在 L151 空行处、`# lock 新鲜度检查` 注释 L152 之前；S6-6 勘误：`lock-check:` 键在 L153）：

```yaml
  lint:
    name: Lint (ruff + mypy)
    runs-on: ubuntu-latest
    steps:
      - name: Checkout factor_pipeline
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install pinned linters
        run: |
          set -euo pipefail
          python -m pip install --upgrade pip
          pip install "ruff==${RUFF_VERSION}" "mypy==${MYPY_VERSION}"

      - name: Ruff
        run: ruff check .

      - name: Mypy
        run: |
          set -euo pipefail
          cd "$(dirname "$GITHUB_WORKSPACE")"
          python -m mypy --config-file factor_pipeline/pyproject.toml \
            factor_pipeline/modules factor_pipeline/backtest
```

- 约束：不 checkout 外部仓、不进矩阵、不改 `test` job。

### I-6 `tox.ini`：lint env 同步

- 锚点：L69-L79。
- 改后：

```ini
# 快速 lint 环境（版本与 CI 一致；继承 [testenv] changedir={toxinidir}/..，
# 命令与 CI lint job 同构：mypy 从父目录执行以保证模块名 factor_pipeline.*
# 与 overrides 匹配——仓根直跑会解析为顶层 modules.* 且触发重复模块名（S6-2））
[testenv:lint]
description = Lint with ruff and mypy (same versions as CI)
deps =
    ruff==0.17.6
    mypy==2.4.1
commands =
    ruff check --config factor_pipeline/pyproject.toml factor_pipeline
    python -m mypy --config-file factor_pipeline/pyproject.toml factor_pipeline/modules factor_pipeline/backtest
```

- 说明（S6-2）：`[testenv:lint]` 继承 `[testenv] changedir = {toxinidir}/..`（L56），命令实际在父目录执行——与 CI 的 mypy 调用完全同构；ruff 用 `--config` 显式指定配置（父目录 cwd 下无法自动发现仓根 pyproject）。T042b-12 仅校验版本 pin 子串（`ruff==0.17.6` / `mypy==2.4.1`），与命令形态解耦。

### I-7 `adapters.py` → `adapters/` 包（核心）

**I-7a 文件映射**（源行号 = 2026-12-07 树）

| 目标文件 | 源区间 | 内容 | 备注 |
|---|---|---|---|
| `adapters/__init__.py` | 新建 | 再导出 | ≤60 行 |
| `adapters/base.py` | L145-L180 | `PipelineStep` | 需 `abc`/`pandas`/typing |
| `adapters/_imports.py` | L80-L143 | `_temp_sys_path` / `_import_external_class` | 本地 `logger` |
| `adapters/imputer.py` | L182-L327 | `ImputerAdapter` | 依赖 `base`/`_imports`/`AdapterImportError` |
| `adapters/processing.py` | L37-L38 + L49-L69 + L329-L771 | 常量 + `ProcessingAdapter` | `warnings` 在此；L70 空行/L71 注释起属 garch（S6-1） |
| `adapters/neutralizer.py` | L41-L42 + L773-L1124 | 常量 + `NeutralizerAdapter` | `statsmodels.api as sm` |
| `adapters/garch.py` | L44-L47 + L71-L73 + L1126-L1292 | 常量 + `GarchWhiteningAdapter` | `arch` try/except 与 `HAS_ARCH`/`_arch_model` |
| `adapters/orthogonalizer.py` | L1294-L1546 | `OrthogonalizerAdapter` | 非 `PipelineStep` |

**I-7b 导入与常量归属**

- `base.py`：`from abc import ABC, abstractmethod`、`from typing import Any, Dict`、`import pandas as pd`。
- `_imports.py`：`import contextlib, importlib, logging, os, sys`、`from typing import Optional, Type`；`logger = logging.getLogger("factor_pipeline.adapters")`。
- 具体 Adapter：按实际使用导入 `pandas as pd`、`numpy as np`、`logging`、`warnings`、typing；跨模块用 `from .base import PipelineStep`、`from ._imports import _import_external_class`、`from ..exceptions import AdapterImportError`。
- 常量：`DEFAULT_WINSORIZE_LIMITS`、`_OUTLIER_*`、`_TRANSFORMATION_*`、`_MIN_*` → `processing.py`；`MIN_CROSS_SECTIONAL_OBS`、`MIN_INDUSTRY_COMMON_OBS` → `neutralizer.py`；`GARCH_*`、`ROLLING_*` → `garch.py`。
- **logger 名固定为 `factor_pipeline.adapters`**（各子模块同名字符串），保证日志归属不变。
- 方法体逐字保留（仅导入行调整）；禁止顺手格式化。

**I-7c `adapters/__init__.py` 全文**

```python
# -*- coding: utf-8 -*-
"""适配器包：按步骤类型拆分，包级再导出保持既有导入契约。"""
from ._imports import _import_external_class, _temp_sys_path
from .base import PipelineStep
from .garch import GarchWhiteningAdapter, HAS_ARCH, _arch_model
from .imputer import ImputerAdapter
from .neutralizer import NeutralizerAdapter
from .orthogonalizer import OrthogonalizerAdapter
from .processing import (
    ProcessingAdapter,
    _MIN_RANK_CROSS_SECTION_OBS,
    _TRANSFORMATION_ALIASES,
    _TRANSFORMATION_METHODS,
)

__all__ = [
    "PipelineStep",
    "ImputerAdapter",
    "ProcessingAdapter",
    "NeutralizerAdapter",
    "GarchWhiteningAdapter",
    "OrthogonalizerAdapter",
]
```

**I-7d 删除与验证**

- 删除 `adapters.py`（与建包同一次提交，禁止两态共存）。
- 验证：`Get-ChildItem adapters.py` 不存在；`Get-ChildItem adapters` 8 个 `.py`。
- 冒烟：`python -c "import factor_pipeline; from factor_pipeline.adapters import ImputerAdapter, ProcessingAdapter, NeutralizerAdapter, GarchWhiteningAdapter, OrthogonalizerAdapter, PipelineStep, _import_external_class, _temp_sys_path, HAS_ARCH, _arch_model, _TRANSFORMATION_ALIASES, _TRANSFORMATION_METHODS, _MIN_RANK_CROSS_SECTION_OBS"`（13 名，S6-5 补齐）。

### I-8 `MYPY_BASELINE.md` 与冻结流程

- **新建** `spec/p042b-engineering-baseline-ci-adapters/MYPY_BASELINE.md`，schema 按 DESIGN §4.4。
- **初始候选**（Step 9 首跑冻结）：

| TD-ID | module | 基线 | 冻结日期 | 移除触发 |
|---|---|---|---|---|
| TD-TYPE-01 | `factor_pipeline.modules.factor_imputer.*` | 135 | 2026-12-07 | 错误清零 / P-042c 重测 |
| TD-TYPE-02 | `factor_pipeline.modules.factor_adaptive_winsor.*` | 51 | 2026-12-07 | 错误清零 / P-042c 重测 |
| （待定） | `backtest` 子项 | Step 9 首跑 | — | — |

- **流程**：修 L183 → `mypy factor_pipeline/modules factor_pipeline/backtest` → 修复可修项 → 剩余按 module 登记白名单 → 再跑至退出 0 → 冻结台账。

### I-9 新增测试 `tests/test_p042b_ci_adapters.py`

结构（unittest，17 例）：

| # | 断言 | 红/守护 | 失败机制（实施前） |
|---|---|---|---|
| T042b-1 | `adapters.py` 不存在且 `adapters` 有 `__path__` | 红 | 当前为单文件 |
| T042b-2 | `__all__` == 6 公共名 | 红 | 当前无 `__all__` |
| T042b-3 | 5 类继承关系（`Orthogonalizer` 非 `PipelineStep`） | 守护 | 关系不变 |
| T042b-4 | 4 私有属性 + 3 私有常量可导入 | 守护 | 当前均可导入 |
| T042b-5 | 6 类 `__module__` 映射 | 红 | 当前均为 `...adapters` |
| T042b-6 | 子模块 ≤500 行、`__init__` ≤60 行 | 红 | 无包 |
| T042b-7 | 每个类在全包只定义一次 | 红 | 无包 |
| T042b-8 | `factor_pipeline` / `pipeline` / `pipelines_v2` 导入 + `demo.py` 可编译 | 守护 | 当前可用 |
| T042b-9 | ruff `select`/`target-version` 精确 | 红 | 无配置 |
| T042b-10 | mypy 6 键 + overrides ≤6 且带 TD 注释 | 红 | 无配置 |
| T042b-11 | `ci.yml` 有 lint job + 两条命令 + 版本 env | 红 | 无 job |
| T042b-12 | tox lint 版本与 CI env 一致 | 红 | 无 pin |
| T042b-13 | `loaders.py` L183 类型注释合法 | 红 | 含自然语言尾巴 |
| T042b-14 | `create_fallback_data((3,2)).shape == (3,2)` | 红 | 模块导入/调用 NameError |
| T042b-15 | `_plot_W_heatmap` 源码含局部 `plt` 导入 | 红 | 缺失 |
| T042b-16 | 版本 3.15.0 八锚点 | 红 | 当前 3.14.2 |
| T042b-17 | `ARCHITECTURE.md` 不含 `adapters.py` | 红 | 当前 4 处 |

**测试全文**：

```python
# -*- coding: utf-8 -*-
"""P-042b 工程基线 — CI 静态检查 / adapters 拆分（T042b-1~17）"""
import ast
import py_compile
import re
import sys
import unittest
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

_ROOT = Path(__file__).resolve().parent.parent
_PARENT = _ROOT.parent
if str(_PARENT) not in sys.path:
    sys.path.insert(0, str(_PARENT))

_PUBLIC = {
    "PipelineStep", "ImputerAdapter", "ProcessingAdapter",
    "NeutralizerAdapter", "GarchWhiteningAdapter", "OrthogonalizerAdapter",
}
_PRIVATE = {
    "_import_external_class", "_temp_sys_path", "HAS_ARCH", "_arch_model",
    "_TRANSFORMATION_ALIASES", "_TRANSFORMATION_METHODS",
    "_MIN_RANK_CROSS_SECTION_OBS",
}
_MODULE_MAP = {
    "PipelineStep": "factor_pipeline.adapters.base",
    "ImputerAdapter": "factor_pipeline.adapters.imputer",
    "ProcessingAdapter": "factor_pipeline.adapters.processing",
    "NeutralizerAdapter": "factor_pipeline.adapters.neutralizer",
    "GarchWhiteningAdapter": "factor_pipeline.adapters.garch",
    "OrthogonalizerAdapter": "factor_pipeline.adapters.orthogonalizer",
}


def _read(rel):
    return (_ROOT / rel).read_text(encoding="utf-8")


class TestP042bAdaptersSplit(unittest.TestCase):
    def test_01_package_shape(self):
        import factor_pipeline.adapters as adapters
        self.assertFalse((_ROOT / "adapters.py").exists())
        self.assertTrue(hasattr(adapters, "__path__"))

    def test_02_all_exact(self):
        import factor_pipeline.adapters as adapters
        self.assertEqual(set(adapters.__all__), _PUBLIC)

    def test_03_inheritance(self):
        from factor_pipeline.adapters import (
            PipelineStep, ImputerAdapter, ProcessingAdapter,
            NeutralizerAdapter, GarchWhiteningAdapter, OrthogonalizerAdapter,
        )
        for cls in (ImputerAdapter, ProcessingAdapter, NeutralizerAdapter,
                    GarchWhiteningAdapter):
            self.assertTrue(issubclass(cls, PipelineStep))
        self.assertFalse(issubclass(OrthogonalizerAdapter, PipelineStep))

    def test_04_private_contract(self):
        import factor_pipeline.adapters as adapters
        for name in _PRIVATE:
            self.assertTrue(hasattr(adapters, name), name)

    def test_05_module_mapping(self):
        import factor_pipeline.adapters as adapters
        for name, module in _MODULE_MAP.items():
            self.assertEqual(getattr(adapters, name).__module__, module)

    def test_06_line_limits(self):
        pkg = _ROOT / "adapters"
        for path in sorted(pkg.glob("*.py")):
            lines = len(path.read_text(encoding="utf-8").splitlines())
            limit = 60 if path.name == "__init__.py" else 500
            self.assertLessEqual(lines, limit, f"{path.name}: {lines}")

    def test_07_unique_class_defs(self):
        counts = {}
        for path in (_ROOT / "adapters").glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    counts[node.name] = counts.get(node.name, 0) + 1
        for name in _PUBLIC:
            self.assertEqual(counts.get(name), 1, name)

    def test_08_import_smoke(self):
        import factor_pipeline  # noqa: F401
        import factor_pipeline.pipeline  # noqa: F401
        import factor_pipeline.pipelines_v2  # noqa: F401
        py_compile.compile(str(_ROOT / "demo.py"), doraise=True)

    def test_09_ruff_config(self):
        cfg = tomllib.loads(_read("pyproject.toml"))
        self.assertEqual(cfg["tool"]["ruff"]["target-version"], "py39")
        self.assertEqual(
            cfg["tool"]["ruff"]["lint"]["select"], ["E9", "F63", "F7", "F82"]
        )

    def test_10_mypy_config(self):
        text = _read("pyproject.toml")
        cfg = tomllib.loads(text)
        mypy = cfg["tool"]["mypy"]
        self.assertEqual(mypy["python_version"], "3.9")
        self.assertTrue(mypy["explicit_package_bases"])
        self.assertTrue(mypy["ignore_missing_imports"])
        self.assertEqual(mypy["follow_imports"], "silent")
        self.assertTrue(mypy["warn_unused_configs"])
        self.assertTrue(mypy["show_error_codes"])
        overrides = mypy.get("overrides", [])
        self.assertLessEqual(len(overrides), 6)
        self.assertEqual(text.count("# TD-TYPE-"), len(overrides))

    def test_11_ci_lint_job(self):
        text = _read(".github/workflows/ci.yml")
        self.assertIn("RUFF_VERSION", text)
        self.assertIn("MYPY_VERSION", text)
        self.assertRegex(text, r"\n  lint:\n")
        self.assertIn("ruff check .", text)
        self.assertIn("mypy --config-file factor_pipeline/pyproject.toml", text)

    def test_12_version_pins_match(self):
        ci = _read(".github/workflows/ci.yml")
        tox = _read("tox.ini")
        for name in ("RUFF_VERSION", "MYPY_VERSION"):
            expected = re.search(rf'{name}: "([^"]+)"', ci).group(1)
            tool = name.split('_')[0].lower()
            self.assertIn(f"{tool}=={expected}", tox)

    def test_13_loaders_type_comment(self):
        src = _read("backtest/execution/shell/loaders.py")
        self.assertNotIn("Dict[int, list]  code ->", src)
        self.assertRegex(src, r"# type: Dict\[int, list\]")

    def test_14_fallback_data_callable(self):
        from factor_pipeline.modules.factor_neutralizer.utils.error_handling import (
            create_fallback_data,
        )
        self.assertEqual(create_fallback_data((3, 2), "zeros").shape, (3, 2))

    def test_15_heatmap_local_plt(self):
        src = _read("notebooks/demo_v3_1_0.py")
        start = src.index("def _plot_W_heatmap(")
        end = src.find("\ndef ", start + 1)
        block = src[start:end if end != -1 else len(src)]
        self.assertIn("import matplotlib.pyplot as plt", block)

    def test_16_version_3150_eight_anchors(self):
        anchors = [
            ("pyproject.toml", 'version = "3.15.0"'),
            ("__init__.py", '__version__ = "3.15.0"'),
            ("config_v2.py", 'default="3.15.0"'),
            ("reporting.py", 'pipeline_version: str = "3.15.0"'),
            ("tests/test_fix3_version_unification.py", 'EXPECTED_VERSION = "3.15.0"'),
            ("tests/test_backtest/verify_fix3_manual.py", 'EXPECTED_VERSION = "3.15.0"'),
            ("README.md", "### v3.15.0"),
            ("CHANGELOG.md", "## v3.15.0"),
        ]
        for rel, needle in anchors:
            self.assertIn(needle, _read(rel), rel)

    def test_17_arch_doc_synced(self):
        self.assertNotIn("adapters.py", _read("docs/ARCHITECTURE.md"))


if __name__ == "__main__":
    unittest.main()
```

### I-10 `scripts/verify_p3_manual.py` 源路径

- 锚点：L63-L65。
- 改前：

```python
src_path = Path(__file__).resolve().parent.parent / "adapters.py"
src = src_path.read_text(encoding='utf-8')
```

- 改后：

```python
pkg_dir = Path(__file__).resolve().parent.parent / "adapters"
src = "\n".join(
    p.read_text(encoding='utf-8') for p in sorted(pkg_dir.glob("*.py"))
)
```

- 断言 L67-L82 不变。

### I-11 版本 3.15.0 八锚点

| # | 文件 | 锚点 | 改后 |
|---|---|---|---|
| 1 | `pyproject.toml` | L7 | `version = "3.15.0"` |
| 2 | `__init__.py` | L58 | `__version__ = "3.15.0"` |
| 3 | `config_v2.py` | L360 | `version: str = Field(default="3.15.0", ...)` |
| 4 | `reporting.py` | L40 | `pipeline_version: str = "3.15.0"` |
| 5 | `tests/test_fix3_version_unification.py` | L35 | `EXPECTED_VERSION = "3.15.0"` |
| 6 | `tests/test_backtest/verify_fix3_manual.py` | L21 | `EXPECTED_VERSION = "3.15.0"` |
| 7 | `README.md` | L44 前 | 插入 v3.15.0 区块（I-12） |
| 8 | `CHANGELOG.md` | L3 前 | 插入 v3.15.0 条目（I-12） |

### I-12 README / CHANGELOG 文本

**README（插在 L44 前）**：

```markdown
### v3.15.0 工程基线收口：CI 静态检查 / adapters 拆分 (2026.12, 已实施)

> **状态**: 已实施，新增 T042b-1~17（红 14F → 绿 17P）；CI 新增 ruff/mypy lint job，`adapters.py` 拆为 `adapters/` 包；详见 [CHANGELOG](CHANGELOG.md) v3.15.0
> **文档**: [调研](spec/p042b-engineering-baseline-ci-adapters/RESEARCH.md) / [设计](spec/p042b-engineering-baseline-ci-adapters/DESIGN.md) / [实施](spec/p042b-engineering-baseline-ci-adapters/IMPLEMENTATION.md)
> **版本 / 缓存**: 3.15.0 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: `ruff`（`E9,F63,F7,F82`）与 `mypy`（`modules/` + `backtest/`，`follow_imports=silent`）进入 CI；`adapters.py` → `adapters/` 包（6 公共类 + 私有再导出），`factor_pipeline.adapters.X` 导入路径不变；修复 10 处未定义名与 1 处非法类型注释。
```

**CHANGELOG（插在 L3 前）**：

```markdown
## v3.15.0 — 工程基线收口：CI 静态检查 / adapters 拆分（P-042b）(已实施, 2026-12-07)

### 概览

为 CI 增加低噪声 ruff 与渐进式 mypy 门禁，修复其暴露的未定义名/类型注释缺陷；把 1546 行的 `adapters.py` 拆为 `adapters/` 包并保持全部导入契约。零新增运行时依赖，默认数值路径零变更。

### 变更

- **CI（D1-D3）**：新增 `lint` job；`ruff==0.17.6`（`E9,F63,F7,F82`）、`mypy==2.4.1`（`modules/` + `backtest/`，`follow_imports=silent`）；工具不进 `requirements.lock`。
- **缺陷（D2）**：`loaders.py` L183 非法类型注释；10 处 F821（含 `error_handling.py` 的 `np` 缺失与 `FactorNeutralizer.py` 的 `del y_clean` 后使用）。
- **包化（D4）**：`adapters.py` → `adapters/{__init__,base,_imports,imputer,processing,neutralizer,garch,orthogonalizer}.py`；6 公共类 + 4 私有属性 + 3 私有常量由包级再导出。
- **mypy 基线**：`MYPY_BASELINE.md` 登记 `imputer` / `adaptive_winsor` 白名单（TD-TYPE-01/02）。
- **版本**：3.14.2 → **3.15.0**（minor），八锚点同步。

### 可见变化

- 类的 `__module__` 变为 `factor_pipeline.adapters.<type>`；`from factor_pipeline.adapters import X` 不变。
- 不承诺跨版本 pickle 兼容（仓内无持久化 Adapter 工件）。
```

### I-13 ADR-060

- 在 `DECISIONS.md` ADR-059 之后追加 ADR-060（标题：`adapters 包化与 CI 静态门禁`）；并在 L63 占用表 `ADR-060 起 | 未占用` 改为 `ADR-060 | adapters 包化与 CI 静态门禁 | v3.15.0, 2026-12-07`。
- 决策要点：D1-D3（ruff/mypy 配置与版本）、D4（包化 + 再导出契约）、D7（3.15.0）；影响/替代/回滚按 DESIGN §5。

### I-14 `docs/ARCHITECTURE.md` 同步

| 行 | 改前 | 改后 |
|---|---|---|
| L50 | `Processing Steps (adapters.py + modules/)` | `Processing Steps (adapters/ + modules/)` |
| L72 | `[adapters.py](../adapters.py) \| 5 个 Adapter...` | `[adapters/](../adapters/) \| 5 个 Adapter...` |
| L258 | `├── adapters.py (ImputerAdapter / ...)` | `├── adapters/ (ImputerAdapter / ...)` |
| L282 | `所有 Adapter 必须实现 PipelineStep 接口 (adapters.py)` | `... (adapters/base.py)` |

### I-15 PROGRESS / DEV_PROGRESS

- `docs/PROGRESS.md` P-042 行：P-042b 改为 `done（Step 1-10 完成，2026-12-07）`，附 CHECKLIST 链接与全量读数。
- `docs/DEV_PROGRESS.md`：新增 P-042b 行（adapters 包化 / CI lint，状态 done，指向 ADR-060 与 spec）。

### I-16 可选标签同步

- `tests/verify_objective_function.py` L348/L366/L368：`"adapters.py"` → `"adapters/"`（仅展示标签，不影响断言）。
- `tests/integration/test_imputer_e2e_causal.py` L60/L163 注释中的 `adapters.py` 行号：改为 `adapters/imputer.py`（仅注释）。

## 5. 接口实施

### 5.1 包级 API

与 DESIGN §4.1 一致，`__init__.py` 全文见 I-7c。签名一致性：`PipelineStep.__init__(name, step_type, enabled=True, **params)` 与 `fit/transform/fit_transform/get_stats` 逐字保留；5 个 Adapter 构造签名逐字保留。

### 5.2 CI 命令

| 入口 | 命令 | 期望 |
|---|---|---|
| 本地 ruff | `out\p042b_toolvenv\Scripts\python.exe -m ruff check .` | exit 0 |
| 本地 mypy | `out\p042b_toolvenv\Scripts\python.exe -m mypy --config-file pyproject.toml modules backtest`（仓根）或父目录 + `factor_pipeline/...` | exit 0 |
| CI | 见 I-5 | lint job 绿 |

## 6. 兼容性

- **导入**：`factor_pipeline.adapters.X` 全部保持；`demo.py` 裸导入保持。
- **Python**：目标 `py39`；不新增 3.10+ 语法。
- **Pickle**：`__module__` 变化，不承诺跨版本反序列化旧 Adapter 对象；仓内无持久化工件。
- **日志**：logger 名固定 `factor_pipeline.adapters`，日志归属不变。
- **测试**：`tests/test_adapters/`、`tests/unit/test_adapters_mock.py` 等零改动。

## 7. 错误处理实施

| 场景 | 实现 | 测试/验证 |
|---|---|---|
| mypy 配置未找到 | CI 显式 `--config-file factor_pipeline/pyproject.toml` | T042b-11 |
| mypy 在 skip 模式崩溃 | 配置固定 `follow_imports = "silent"` | T042b-10 + CI 实跑 |
| 白名单条目超限/无 TD | T042b-10 断言 ≤6 且 `# TD-TYPE-` 数相等 | T042b-10 |
| 拆分遗漏私有符号 | 包级再导出 7 项 | T042b-4 |
| 两态共存（文件+包） | 同提交删除 `adapters.py` | T042b-1 |

## 8. 不变式实施

| 不变式 | 实施位置 | 验证 |
|---|---|---|
| INV-1 | I-7d | T042b-1 |
| INV-2 | I-7c | T042b-2/4 |
| INV-3 | I-7a | T042b-5 |
| INV-4 | I-7a | T042b-6 |
| INV-5 | I-7b | T042b-7 |
| INV-6 | 不改四文件 | T042b-8 |
| INV-7 | I-4 | T042b-9 |
| INV-8 | I-4 | T042b-10 |
| INV-9 | I-8 | T042b-10 + 台账 |
| INV-10 | I-1 | T042b-13 |
| INV-11 | I-2/I-3 | T042b-14/15 + ruff |
| INV-12 | I-11/I-12 | T042b-16 |
| INV-13 | 全量回归 | Step 9 |
| INV-14 | I-5 不触碰 test job | `git diff` 白名单 |

## 9. 幻觉抑制审查（Step 5 自查）

- [x] 所有文件/行号锚点经 2026-12-07 树回读（§2/§4）
- [x] 工具版本经 PyPI + 隔离 venv 实测（ruff 0.17.6 / mypy 2.4.1）
- [x] 接口签名与 DESIGN §4 一致（I-7c）
- [x] 低效排除表非空（§12）
- [x] 回退点逐项（§11）

**自查结论**：PASS_WITH_NOTES（3×P3）
- N-1：`backtest` mypy 基线仍未知（L183 阻断），I-8 留「待定」行，Step 9 冻结。
- N-2：已解决（S6-2）——tox lint 继承 `changedir` 在父目录执行，命令与 CI 同构；不再有仓根歧义。
- N-3：已解决（S6-4）——`json` 实际服务于 L355 `json.dump`，随顶部一并上移。

## 10. 实施步骤（Step 9 计划）

| 步 | 动作 | 命令/产物 |
|---|---|---|
| 1 | 落测试并跑红 | `python -m pytest tests/test_p042b_ci_adapters.py -q` → 14F/3P，`out/p042b_step9_red.log` |
| 2 | I-1 修 L183 | mypy 可解析 backtest |
| 3 | I-2/I-3 修 10 处 F821 | ruff F821 → 0 |
| 4 | I-4/I-5/I-6 工具配置 | ruff/mypy 本地绿 |
| 5 | I-8 冻结 mypy 基线 | `MYPY_BASELINE.md` + mypy exit 0 |
| 6 | I-7 包化 + I-10 脚本 | 17P 中拆分项转绿 |
| 7 | I-11~I-15 发布/文档 | 版本八锚点 |
| 8 | 定向回归 | `pytest tests/test_adapters tests/unit/test_adapters_mock.py tests/test_p1_fixes.py tests/test_pipelines_v2.py tests/test_factor_orthogonalizer -q` |
| 9 | 全量 | `python -m pytest -q`（U-9）；目标 2500/36/0，环境噪声按协议 |

## 11. 回退点

| 条目 | 回退方式 | 影响 |
|---|---|---|
| I-1~I-3 | `git revert` 对应提交 | 恢复缺陷，CI lint 会红 |
| I-4~I-6 | 删除配置/job | CI 回到无 lint |
| I-7 | 单提交内整体回退（恢复 `adapters.py`） | 导入契约不变 |
| I-11/I-12 | 版本号回退 3.14.2 | 需同步八锚点 |
| 全批 | `git revert` 合并提交 | 无数据/缓存迁移 |

## 12. 低效操作排除

| 潜在低效 | 排除措施 |
|---|---|
| mypy 全仓/跟随外部包 | 仅 `modules/` + `backtest/` + `follow_imports=silent` |
| ruff 默认/宽规则集（926 条） | 仅 `E9,F63,F7,F82`（10 条） |
| 为转绿批量 `# type: ignore` | 以白名单台账替代（≤6 条、带 TD） |
| 拆分时改所有调用点（~59 处） | 包级再导出，零调用点改动 |
| CI 为 lint 重复装全量依赖 | lint job 仅装 ruff/mypy，不 checkout 外部仓 |
| `py_compile` 代替 lint | tox lint 改为真实 ruff/mypy |

---

## 13. Step 6 异构复核记录（2026-12-07，独立 general-purpose 子代理）

- **结论**：**PASS_WITH_FIXES**（0×P1 / 2×P2 / 4×P3，全部就地修复，本文件升 v1.1 verified）。复核者关键断言经主代理回源核验属实（json@L355、L70/L71 边界、L152 注释行、tox changedir 继承）。
- **P2**：
  - **S6-1**：I-7a 源区间重叠——processing 写 `L49-L73` 与 garch 的 `L71-L73` 冲突（实测 L70 空行、L71 注释、L72-73 ROLLING）。processing 已改 `L49-L69`。
  - **S6-2**：I-6 忽略 `[testenv:lint]` 继承 `[testenv] changedir = {toxinidir}/..`（L56）——原命令将在父目录执行，`ruff check .` 会扫外部仓。已改：命令与 CI 同构（mypy 父目录 + `--config-file factor_pipeline/pyproject.toml`；ruff `--config` 显式指定），并写明理由（仓根直跑 mypy 会把 `modules` 解析为顶层包、overrides 失配且触发重复模块名）。
- **P3**：
  - **S6-3**：DESIGN §4.3 TD 注释仍为 1.14.1 旧值 143/57（S4-2 未回填到该处）——DESIGN 升 v1.2 改 135/51。
  - **S6-4**：`json` 实际服务于 error_handling.py L355 `json.dump`，须上移而非删除——I-3b 已改写；N-3 闭环。
  - **S6-5**：I-7d 冒烟命令漏 `_temp_sys_path`——已补齐（13 名）。
  - **S6-6**：I-5 插入锚点勘误（`lock-check:` 键在 L153，L152 为注释行）。
- **通过项佐证**（复核者实测）：八锚点行号全对（pyproject L7 / `__init__` L58 / config_v2 L360 / reporting L40 / test_fix3 L35 / verify_fix3_manual L21 / README L44 / CHANGELOG L3）；tomli 条件依赖闭环（requirements.in L23）；F821 恰 10 条且与 I-2/I-3 一一对应；T042b-14 红态机制确认（error_handling 无 future annotations，import 时 L282 注解先求值即 NameError）；17 例覆盖 INV-1~14；2483+17=2500；ARCHITECTURE 恰 4 处。

---

## 14. Step 9 执行记录（2026-12-07）

### 14.1 测试红→绿

| 阶段 | 结果 | 工件 |
|---|---|---|
| 红（I-9 首跑，按 §I-9 原文） | **13 failed / 4 passed** —— T042b-6 空跑（S9-1） | `out/p042b_step9_red.log`（**现存工件即首跑**，S10-1 注记） |
| 红（S9-1 修正后） | **14 failed / 3 passed**（与 §1 预算一致） | 修正态未另存日志（test_06 补 `is_dir` 断言后，差额恰为该例由 P 转 F，逻辑可推） |
| 绿（I-1~I-16 全部落地后） | **17 passed** | — |

**S9-1（P3，测试空跑）**：T042b-6 原文对 `adapters/` 不存在时 `Path.glob("*.py")` 返回空集合 → 无断言即通过（假绿）。已补 `self.assertTrue(pkg.is_dir())` 前置断言，使红态恢复为 14F/3P。T042b-16 另补一条断言（S9-2）：`tests/test_p042a_types_config_cleanup.py` 的版本字面量必须同步。

### 14.2 静态门禁读数

| 项 | 命令 | 结果 |
|---|---|---|
| ruff 阻塞集 | `ruff check .`（隔离 venv 0.17.6，仓根） | **All checks passed**（基线 10 → 0） |
| mypy | `mypy --config-file factor_pipeline/pyproject.toml factor_pipeline/modules factor_pipeline/backtest`（父目录 2.4.1） | **Success: no issues found in 167 source files**（exit 0） |

**S9-3（P2，白名单扩容）**：修完 L183 后首跑剩余 **152 条 / 34 文件**（backtest 77；modules 75）。按 DESIGN §4.4「≤6 条 / 忽略总数 ≤400」扩为 **6 条 override / 9 个 module 模式 / 338 条**（TD-TYPE-01~06，明细见 [MYPY_BASELINE.md](./MYPY_BASELINE.md)）。不采用 `modules.*` 一把梭（会使门禁形式化），也不做 19 条残余的代码级修复（涉及 None 守卫，超出本批「零行为变更」边界，转 P-042c）。

**S9-4（P3，已知限制）**：mypy 2.4.1 对 `python_version = "3.9"` 输出 `not supported (must be 3.10 or higher)` 但仍按 3.10 语义检查且 exit 0；为与 `requires-python = ">=3.9"` 一致保留 3.9，已在台账 §4 披露并挂 F-3。

### 14.3 包化等价性核对

- 结构：`adapters/` 8 文件，行数 `__init__` 27 / `base` 44 / `_imports` 79 / `imputer` 160 / `garch` 194 / `orthogonalizer` 270 / `neutralizer` 372 / `processing` 484（均 ≤ 上限）。
- **AST 等价**（`out/p042b_ast_check.py`，对照 `HEAD:adapters.py`）：6 个类与 `_temp_sys_path` **逐字一致**（含 docstring）；唯一差异为 `_import_external_class`。
- **S9-5（P2，必须的偏差）**：`_import_external_class` 的基准目录由 `dirname(__file__)` 改为 `dirname(dirname(__file__))`。若逐字照搬，`'../Factor_DB'` 会解析到 `factor_pipeline/Factor_DB`（不存在）→ 静默返回 None，`tests/test_p2_fixes.py` test_39 的 `assertIsNotNone` 将失败（该用例仅断言非 None，故必须维持原解析口径）。实测 `_import_external_class('../Factor_DB', 'query.factor_query', 'FactorQuery')` 返回 `query.factor_query.FactorQuery`。
- 手工脚本：`scripts/verify_p3_manual.py` **5/5 PASS**（I-10 拼接 `adapters/*.py` 后仍可检出 4 项死代码断言）。

### 14.4 回归

| 项 | 读数 |
|---|---|
| 定向（adapters 相关 13 个路径） | **245 passed / 4 skipped**（34.86 s） |
| 版本锚点复跑（p042a + p042b + fix3） | **37 passed** |
| 全量首跑 | **2499 passed / 36 skipped / 1 failed**（2083.87 s，`out/p042b_step9_full.log`） |
| 全量复跑（S9-2 修复后） | **2500 passed / 36 skipped / 0 failed**（1965.45 s，`out/p042b_step9_full2.log`） |

**S9-2（P2，锚点清单缺口）**：首跑唯一失败为 P-042a 自带的 `test_11_version_3142_eight_anchors`（pin 3.14.2）。根因是本批 §I-11 的八锚点清单未纳入「P-042a 版本守卫测试」这一 pin 点。处置：同步该测试字面量至 3.15.0（方法名保留历史），并在 T042b-16 增加断言防复发。修复后全量实测 **2500 passed / 36 skipped / 0 failed**（复跑日志 `out/p042b_step9_full2.log`）。

---

**Review 签字**: _________ 日期: _________
