# 实施文档：P-042c 静态门禁收紧与类型债收敛

---

id: p042c-static-gate-tightening-IMPLEMENTATION
type: design
version: 1.3
status: verified
date: 2026-12-07
depends: [p042c-static-gate-tightening-DESIGN, p042c-static-gate-tightening-RESEARCH]
upstream: null
---

> **Feature**: F-3 Python 下限 3.10、F-1 ruff `F541 + E741` 扩张、F-2 mypy TD-TYPE-04/06 收敛（47 条）；版本 3.16.0 + ADR-061。
> **创建日期**: 2026-12-07
> **状态**: verified（v1.3，2026-12-08：Step 9 实施完成并回填，全量 2512/36/0，见 §9；v1.2 据 Step 8 订正 rolling 行号与性能基线来源）
> **Spec 步骤**: Step 5-6, 9
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.3 verified）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.2 verified）
> **基线**: v3.15.0，全量 **2500 passed / 36 skipped / 0 failed**

---

## 1. 实施目标与前置

### 1.1 目标

1. `pyproject.toml` 四处版本/目标对齐（requires-python、classifier、ruff target、mypy target），配置守卫测试同步。
2. ruff 阻塞集扩为 6 规则；F541 303 条自动修复、E741 12 条手工重命名，全仓 `ruff check .` exit 0。
3. 关闭 TD-TYPE-04/06 共 47 条 mypy 错误：35 条注解加宽 + 12 条不变量断言；删除 2 条 override。
4. 版本 3.16.0（10 个 pin 点）+ ADR-061 + 发布文档/台账同步。
5. 新增 `tests/test_p042c_static_gate_tightening.py`（12 例：红 9 + 守护 3）。

### 1.2 工具与环境

| 项 | 值 |
|---|---|
| 隔离 venv | `out/p042b_toolvenv`（ruff 0.17.6 / mypy 2.4.1） |
| ruff 命令 | 仓根 `f:\Coding\factor_pipeline`，`--config pyproject.toml` |
| mypy 命令 | 父目录 `F:\Coding`，`--config-file factor_pipeline/pyproject.toml`（或临时 scoped 配置） |
| 测试入口 | `python -m pytest`（P-042b U-9 方案 A） |
| 零新增依赖 | 不改 `requirements.in` / `requirements.lock` / CI test job |

### 1.3 低效排除（Step 5 必填）

| 低效操作 | 排除理由 | 替代 |
|---|---|---|
| 全仓 `ruff --fix --unsafe-fixes` | F541 safe 修复已覆盖 303 条（E1：safe/all 修复集合一致） | 仅 `--fix`，无需 unsafe |
| 47 条用 `# type: ignore` / per-file override | 隐藏债务，白名单失去收敛意义 | 注解加宽 + 不变量断言 |
| 每改一个文件跑全量 mypy | 2.45 s/次尚可，但反馈环大 | 先 scoped 5 子树，最后全量 |
| 每步跑全量 pytest（~1000 s） | 反馈慢 | 先定向 12+4 例，末尾一次全量 |
| 顺手扩张 E722/F841/F401/E402 | 564 条，涉异常/副作用/再导出语义 | 另批（P-042d 候选） |
| 重写 `threat_assessor.assess` 实现 | 47 条只需注解修正 | 仅改返回注解 |
| 改 CI 矩阵 / tox envlist / lock | 本批声明对齐 3.10 后矩阵已一致 | 保持不动 |
| 改数值算法或默认参数 | 违反 INV-1/INV-2 | 只改注解/断言 |

## 2. 逐文件实施步骤（I-1~I-10）

### I-1 `pyproject.toml`（F-3 + F-1 + F-2 白名单）

```toml
requires-python = ">=3.10"
# classifiers 删除 "Programming Language :: Python :: 3.9"

[tool.ruff]
target-version = "py310"

[tool.ruff.lint]
select = ["E9", "F63", "F7", "F82", "F541", "E741"]

[tool.mypy]
python_version = "3.10"
```

删除以下两条 override（保留 TD-TYPE-01/02/03/05 共 4 条）；**连同各自的 `# TD-TYPE-04` / `# TD-TYPE-06` 注释行一并删除**（否则 T042c-3 的 `count("# TD-TYPE-") == 4` 会得 6）：

- `[[tool.mypy.overrides]]`：`factor_neutralizer.*` + `factor_orthogonalizer.*`（TD-TYPE-04）
- `[[tool.mypy.overrides]]`：`endogeneity_check.*` + `factor_health.*` + `statistical_classifier.*`（TD-TYPE-06）

### I-2 F541 自动修复（303 条）

```powershell
# 仓根
& 'F:\Coding\factor_pipeline\out\p042b_toolvenv\Scripts\python.exe' `
  -m ruff check --config pyproject.toml . --select F541 --fix
# 复验（期望 0）
& 'F:\Coding\factor_pipeline\out\p042b_toolvenv\Scripts\python.exe' `
  -m ruff check --config pyproject.toml . --select F541
```

- 只用安全修复；E1 预验证：safe / `--unsafe-fixes` 修复集合均为 303 条（236 hunk）。
- 执行后 `git diff --stat` 应覆盖 tests 263 / ROOT 20 / notebooks 10 / scripts 4 / adapters 3 / backtest 3 所在文件。

### I-3 E741 手工重命名（12 条）

| 文件:行 | 现名 | 建议新名 | 同步引用 |
|---|---|---|---|
| `backtest/execution/core/classification.py:60` | `l` | `lo` | L64-L65 `h == l` / `c == l` |
| `backtest/execution/core/spread.py:16` | `l` | `lo` | `_fill_zero_range` 内 L18/20/27/33 |
| `backtest/execution/core/spread.py:51` | `l` | `lo` | L55-L59（`h, lo = ...`、`l0/l1` 派生） |
| `backtest/execution/core/spread.py:55` | `l` | `lo` | 与 L51 同一函数，合并重命名（tuple 赋值） |
| `backtest/execution/core/spread.py:76` | `l` | `lo` | L79 `h == lo` |
| `backtest/execution/core/spread.py:94` | `l` | `lo` | `AbdiRanaldo.estimate` 内 L97+ 全部 `l` |
| `backtest/multiple_testing.py:805` | `l` | `lag_i` | L806-L807 |
| `modules/factor_orthogonalizer/core/cholesky.py:42` | `I` | `identity` | L43 |
| `scripts/verify_portfolio_backtest.py:133` | `l` | `lag_i` | L134-L135 |
| `tests/test_backtest/test_specification_logger.py:56` | `l` | `line` | 列表推导本体 |
| `tests/test_execution_spread.py:155` | `l` | `lo` | L157-L158 |
| `tests/test_factor_orthogonalizer/test_core_algorithms.py:219` | `I` | `identity` | L220 |

> 合计 **12 处 / 8 个文件**；`spread.py` 占 5 处（同文件不同函数，逐函数重命名）。

### I-4 F-2 47 条逐文件补丁

| 文件 | 编辑 |
|---|---|
| `modules/factor_neutralizer/core/FactorNeutralizer.py` | L172/179/180 → `self.factors: Dict[str, Any] = {}` 等 3 个容器注解；`_industry_rotation_analysis` / `_market_value_rotation_analysis` docstring 后各加 `assert self.industry_data is not None` / `assert self.market_value_data is not None`；L1113 → `all_industries_sorted = sorted(all_industries)`，L1117/L1127 改用该变量 |
| `modules/factor_neutralizer/utils/logger_config.py` | L23 → `self.logger: Optional[logging.Logger] = None`；L77/81/85/89/93 各加 `assert self.logger is not None` |
| `modules/factor_neutralizer/utils/config_manager.py` | L58-L61 → `data: Optional[DataConfig] = None` 等 4 字段；L231-L233 → `config = get_config_manager().config; assert config is not None; return config` |
| `modules/factor_orthogonalizer/core/ridge.py` | 新增 `from typing import Optional`；L41-L42 → `self.lambda_used_: Optional[float] = None`、`self.lambda_selection_: Optional[str] = None`；L47-L48、L103-L104 参数 Optional |
| `modules/factor_orthogonalizer/core/symmetric.py` | 新增 `from typing import Optional`；L48-L50、L103-L104 参数 Optional |
| `modules/factor_orthogonalizer/core/pca.py` | L56-L57、L120 → `variance_threshold: Optional[float]`、`center: Optional[bool]` |
| `modules/factor_orthogonalizer/core/gram_schmidt.py` | L40 → `reorthogonalize: Optional[bool] = None` |
| `modules/factor_orthogonalizer/rolling.py` | 导入 `Deque`；L58 → `self.G_: Optional[np.ndarray] = None`；L59 → `self.window_: Deque[np.ndarray] = deque(maxlen=window_size)`；L88/L117 使用前各加 `assert self.G_ is not None`（行号为设计时点；实施插入后第二处实落 L118） |
| `modules/endogeneity_check/core/diagnostic_orchestrator.py` | L46 → `methods: Optional[List[str]] = None`；L67-L71 → `Optional[Dict[str, Any]]`；配套 I-5 |
| `modules/factor_health/__init__.py` | 顶部 typing 补 `Any`；L422 → `m_max: Optional[int] = None`；L1302 → `result: Dict[str, Any] = {` |
| `modules/statistical_classifier/__init__.py` | L68-L70：eligible 后 `assert ev.vote_label is not None` 再 `return ev.vote_label` |

**隐式覆盖行（由同一编辑消除，不单独改代码）**：

| 文件 | 隐式覆盖行 | 由何编辑消除 |
|---|---|---|
| `ridge.py` | 81,82,129,130 | 属性注解 `Optional[...]` |
| `FactorNeutralizer.py` | 1015,1020,1196,1200 | 两个 rotation 方法开头断言 |
| `diagnostic_orchestrator.py` | 125,146,199,200 | `threat_assessor.assess` 返回注解加宽（D-042c-1） |
| `factor_health/__init__.py` | 1326,1365 | `_detect_decay` 的 `result: Dict[str, Any]` |
| `rolling.py` | 117 | L117（设计时点；实施后 L118）使用前 `assert self.G_ is not None`（L88 同理） |

**收窄辅助**：若 mypy 在 ridge/symmetric/pca 的参数解析后仍报 Optional 运算，按 D4 只加 `assert <param> is not None`（输入恒非 None），不新增 fallback。

### I-5 派生需求 D-042c-1（`threat_assessor.py`）

```python
def assess(
    self,
    checker_results: Dict[str, Dict[str, Any]],
    s1_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:   # 原 Dict[str, float]
```

- 返回体含 `component_taus` / `component_estimable` / `effective_weights`（dict）、`excluded_methods`（list）、`s1_mechanism`（str）、`all_methods_unestimable`（bool），原注解不实。
- 运行值零变化；orchestrator 4 条 assignment 依赖此修正。

### I-6 既有测试同步

| 文件 | 位置 | 变更 |
|---|---|---|
| `tests/test_p042b_ci_adapters.py` | test_09 | `target-version` → `"py310"`；`select` → 6 规则列表 |
| 同上 | test_10 | `python_version` → `"3.10"`；`assertEqual(len(overrides), 4)` |
| 同上 | `test_16_version_3150_eight_anchors` | 8 条锚点字面量 + L168 的 `3\\.15\\.0` 共 9 处 → `3.16.0` / `3\\.16\\.0`（方法名保留历史） |
| `tests/test_p042a_types_config_cleanup.py` | test_11 | 6 条正则 + L252/L253 的 README/CHANGELOG 断言共 8 处 → 3.16.0 |

### I-7 新增测试文件全文

`tests/test_p042c_static_gate_tightening.py`：

```python
# -*- coding: utf-8 -*-
"""P-042c 静态门禁收紧与类型债收敛（T042c-1~12）"""
import ast
import sys
import tempfile
import unittest
from pathlib import Path
from typing import get_type_hints

import numpy as np
import pandas as pd

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

_ROOT = Path(__file__).resolve().parent.parent
_PARENT = _ROOT.parent
for _p in (str(_ROOT), str(_PARENT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _read(rel):
    return (_ROOT / rel).read_text(encoding="utf-8")


def _pyproject():
    return tomllib.loads(_read("pyproject.toml"))


def _iter_py_files():
    excluded = {".git", "out", "__pycache__", ".tox", "build", "dist", ".pytest_cache"}
    for path in _ROOT.rglob("*.py"):
        if any(part in excluded for part in path.relative_to(_ROOT).parts):
            continue
        yield path


class _F541Visitor(ast.NodeVisitor):
    """F541：JoinedStr 无 FormattedValue；跳过 format_spec（非独立 f-string）。"""

    def __init__(self):
        self.offenders = []

    def visit_JoinedStr(self, node):
        if not any(isinstance(v, ast.FormattedValue) for v in node.values):
            self.offenders.append(node.lineno)
            return
        for value in node.values:
            self.visit(value)

    def visit_FormattedValue(self, node):
        self.visit(node.value)  # 不访问 node.format_spec


class TestStaticGateConfig(unittest.TestCase):
    def test_01_python_floor_and_targets(self):
        cfg = _pyproject()
        self.assertEqual(cfg["project"]["requires-python"], ">=3.10")
        classifiers = cfg["project"]["classifiers"]
        self.assertNotIn("Programming Language :: Python :: 3.9", classifiers)
        self.assertIn("Programming Language :: Python :: 3.10", classifiers)
        self.assertEqual(cfg["tool"]["ruff"]["target-version"], "py310")
        self.assertEqual(cfg["tool"]["mypy"]["python_version"], "3.10")

    def test_02_ruff_blocking_rules(self):
        cfg = _pyproject()
        self.assertEqual(
            cfg["tool"]["ruff"]["lint"]["select"],
            ["E9", "F63", "F7", "F82", "F541", "E741"],
        )

    def test_03_mypy_whitelist_shrunk(self):
        text = _read("pyproject.toml")
        overrides = _pyproject()["tool"]["mypy"]["overrides"]
        self.assertEqual(len(overrides), 4)
        self.assertEqual(text.count("# TD-TYPE-"), 4)
        modules = "\n".join(m for o in overrides for m in o.get("module", []))
        for removed in (
            "factor_neutralizer", "factor_orthogonalizer", "endogeneity_check",
            "factor_health", "statistical_classifier",
        ):
            self.assertNotIn(removed, modules)
        for kept in (
            "factor_imputer", "factor_adaptive_winsor", "backtest.*",
            "factor_fingerprint", "factor_decoupler",
        ):
            self.assertIn(kept, modules)


class TestRuffAndAnnotations(unittest.TestCase):
    def test_04_no_f541_repo_wide(self):
        offenders = []
        for path in _iter_py_files():
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError):
                continue
            visitor = _F541Visitor()
            visitor.visit(tree)
            offenders.extend(
                f"{path.relative_to(_ROOT)}:{lineno}" for lineno in visitor.offenders
            )
        self.assertEqual(offenders, [], f"F541 残余 {len(offenders)} 处: {offenders[:5]}")

    def test_05_optional_annotations(self):
        from factor_pipeline.modules.endogeneity_check.core.diagnostic_orchestrator import (
            EndogeneityDiagnosticOrchestrator,
        )
        from factor_pipeline.modules.factor_health import BreakpointDetector
        from factor_pipeline.modules.factor_neutralizer.utils.config_manager import (
            FactorNeutralizerConfig,
        )
        from factor_pipeline.modules.factor_orthogonalizer.core.gram_schmidt import (
            GramSchmidtOrthogonalizer,
        )
        from factor_pipeline.modules.factor_orthogonalizer.core.pca import PCAOrthogonalizer
        from factor_pipeline.modules.factor_orthogonalizer.core.ridge import RidgeOrthogonalizer
        from factor_pipeline.modules.factor_orthogonalizer.core.symmetric import (
            SymmetricOrthogonalizer,
        )

        checks = [
            (SymmetricOrthogonalizer._compute_W, "min_eigval"),
            (RidgeOrthogonalizer._compute_W, "lambda_"),
            (PCAOrthogonalizer._compute_W, "variance_threshold"),
            (GramSchmidtOrthogonalizer._compute_W, "reorthogonalize"),
            (BreakpointDetector.detect_multiple, "m_max"),
            (EndogeneityDiagnosticOrchestrator.__init__, "methods"),
        ]
        for func, name in checks:
            hint = get_type_hints(func)[name]
            self.assertIn(
                type(None), getattr(hint, "__args__", ()),
                f"{func.__qualname__}.{name} 非 Optional: {hint}",
            )
        data_hint = get_type_hints(FactorNeutralizerConfig)["data"]
        self.assertIn(type(None), getattr(data_hint, "__args__", ()))


class TestRuntimeGuards(unittest.TestCase):
    def test_06_logger_guard(self):
        from factor_pipeline.modules.factor_neutralizer.utils.logger_config import (
            FactorNeutralizerLogger,
        )
        with tempfile.TemporaryDirectory() as tmp:
            logger = FactorNeutralizerLogger(log_dir=tmp)
            try:
                self.assertIsNotNone(logger.logger)
                logger.info("T042c logger guard")
            finally:
                logger.close()

    def test_07_classifier_eligible_returns_str(self):
        from factor_pipeline.modules.statistical_classifier import StatisticalClassifier
        panel = pd.DataFrame(np.random.default_rng(42).normal(size=(60, 12)))
        label = StatisticalClassifier().classify(panel)
        self.assertIn(label, ("static", "dynamic", "mixed"))

    def test_08_rolling_guard(self):
        from factor_pipeline.modules.factor_orthogonalizer.rolling import (
            RollingOrthogonalizer,
        )
        panel = np.random.default_rng(7).normal(size=(5, 10, 2))
        result, is_orth = RollingOrthogonalizer(min_obs=2).fit_transform(panel)
        self.assertEqual(result.shape, panel.shape)
        self.assertEqual(is_orth.shape, (5,))


class TestReleaseLedger(unittest.TestCase):
    def test_09_version_anchors(self):
        anchors = [
            ("pyproject.toml", 'version = "3.16.0"'),
            ("__init__.py", '__version__ = "3.16.0"'),
            ("config_v2.py", 'default="3.16.0"'),
            ("reporting.py", 'pipeline_version: str = "3.16.0"'),
            ("tests/test_fix3_version_unification.py", 'EXPECTED_VERSION = "3.16.0"'),
            ("tests/test_backtest/verify_fix3_manual.py", 'EXPECTED_VERSION = "3.16.0"'),
            ("README.md", "### v3.16.0"),
            ("CHANGELOG.md", "## v3.16.0"),
            ("tests/test_p042b_ci_adapters.py", "3.16.0"),
            ("tests/test_p042a_types_config_cleanup.py", r"3\.16\.0"),
        ]
        for rel, needle in anchors:
            self.assertIn(needle, _read(rel), rel)
        self.assertIn(r"3\\.16\\.0", _read("tests/test_p042b_ci_adapters.py"))

    def test_10_adr_061(self):
        text = _read("DECISIONS.md")
        self.assertIn("## ADR-061", text)
        self.assertIn("| ADR-061 |", text)

    def test_11_release_docs(self):
        readme = _read("README.md")
        changelog = _read("CHANGELOG.md")
        self.assertIn("### v3.16.0", readme)
        self.assertIn("## v3.16.0", changelog)
        self.assertLess(changelog.index("## v3.16.0"), changelog.index("## v3.15.0"))

    def test_12_mypy_ledger_updated(self):
        text = _read("spec/p042b-engineering-baseline-ci-adapters/MYPY_BASELINE.md")
        self.assertIn("P-042c", text)
        self.assertIn("F-3 已关闭", text)
        self.assertIn("已移除", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
```

### I-8 版本 3.16.0（10 个 pin 点）

| # | 文件 | 编辑 |
|---|---|---|
| 1 | `pyproject.toml` L7 | `version = "3.16.0"` |
| 2 | `__init__.py` L58 | `__version__ = "3.16.0"` |
| 3 | `config_v2.py` L360 | `default="3.16.0"` |
| 4 | `reporting.py` L40 | `pipeline_version: str = "3.16.0"` |
| 5 | `tests/test_fix3_version_unification.py` L35 | `EXPECTED_VERSION = "3.16.0"` |
| 6 | `tests/test_backtest/verify_fix3_manual.py` L21 | `EXPECTED_VERSION = "3.16.0"` |
| 7 | `README.md` | 新增 `### v3.16.0 ...` 块（置于 L44 v3.15.0 前） |
| 8 | `CHANGELOG.md` | 新增 `## v3.16.0 ...` 首条 |
| 9 | `tests/test_p042b_ci_adapters.py` test_16 | 8 条字面量 + L168 守卫（9 处）→ 3.16.0 |
| 10 | `tests/test_p042a_types_config_cleanup.py` test_11 | 6 正则 + 2 块断言（8 处）→ 3.16.0 |

### I-9 ADR-061 与占用表

在 `DECISIONS.md` 追加（ADR-060 之后）：

```markdown
## ADR-061: Python 最低版本 3.10 与 ruff F541/E741 扩张 (v3.16.0)

**日期**: 2026-12-07
**状态**: 已采纳（v3.16.0, 2026-12-07）
**优先级**: P2

### 背景
- Python 3.9 已于 2025-10-31 EOL；mypy 2.4 已放弃 `--python-version 3.9`；
- `requires-python` / classifier / ruff target / mypy target 为 3.9，而 CI/tox 为 3.10-3.12。

### 决策
1. 四处统一到 3.10；CI 矩阵与 tox envlist 不变。
2. ruff 阻塞集追加 `F541`、`E741`；F541 自动修复，E741 手工重命名。

### 影响
- 3.9 安装被拒绝（breaking），以 minor + CHANGELOG 披露；
- 全仓 ruff 新门禁 exit 0；mypy 白名单 6→4（338→291 条忽略）。

### 替代方案
| 方案 | 拒绝理由 |
|---|---|
| 保持 3.9、仅工具改 3.10 | 声明/实测继续不一致，3.9 EOL |
| 提升到 3.11 | 需同步移除 CI/tox 的 3.10，超出本批 |
| 降级 mypy 1.19 保留目标 3.9 | 工具回退，且 1.14.1 有崩溃史 |

### 回滚
恢复 pyproject 四处为 3.9/py39、select 回 4 规则、版本回退；无数据迁移。
```

占用表 `DECISIONS.md` L64 改为：

```markdown
| ADR-061 | Python 最低版本 3.10 与 ruff F541/E741 扩张 | v3.16.0, 2026-12-07 |
```

### I-10 发布/台账文档

| 文件 | 变更 |
|---|---|
| `README.md` | 新增 `### v3.16.0` 块：requires-python 3.10（breaking）、ruff 6 规则、mypy 47 条清零、测试 2512 |
| `CHANGELOG.md` | `## v3.16.0` 首条：同上 + `F541 303 / E741 12` 明细 |
| `docs/DEV_PROGRESS.md` | §2 注记 + §5 版本行（v3.16.0） |
| `spec/p042b-engineering-baseline-ci-adapters/MYPY_BASELINE.md` | §1 TD-TYPE-04/06 行标「已移除（P-042c，2026-12-07）」；§4 追加「F-3 已关闭：目标 3.10」；历史 338/47 读数保留 |
| `docs/PROGRESS.md` | Step 10 收口（P-042 行 ⑦ 更新为 P-042c done） |

## 3. 接口与回退点

### 3.1 接口签名

| 接口 | 变更 | 兼容性 |
|---|---|---|
| 包元数据 `requires-python` | `>=3.9` → `>=3.10` | **breaking**（安装器边界） |
| `threat_assessor.EndogeneityThreatAssessor.assess` | 返回注解 `Dict[str, float]` → `Dict[str, Any]` | 注解级；运行值/键集不变 |
| `Symmetric/PCA/GramSchmidt/Ridge._compute_W` 等 | 默认值为 None 的参数注解加 `Optional[...]` | 参数名/默认值/顺序不变 |
| `FactorNeutralizerConfig` 四字段 | 注解加 `Optional[...]` | dataclass 构造默认值不变 |
| `RollingOrthogonalizer` | 属性注解 `window_`/`G_` | 运行行为不变 |
| ruff/mypy 配置 | select 6 规则；override 4 条 | CI 命令不变 |

### 3.2 回退点

| 面 | 回退 |
|---|---|
| F-3 | 恢复 pyproject 四处 + 两个测试文件 pin |
| F-1 | select 回 4 规则；`git revert` F541/E741 修复 commit |
| F-2 | 重新加入 2 条 override；revert 注解/断言（运行值不变） |
| 版本/ADR | 10 个 pin 回 3.15.0；ADR-061 标撤回；README/CHANGELOG 回退 |
| 无数据迁移 | 无缓存键/格式变更 |

## 4. 红→绿计划

### 4.1 新增 12 例

| 状态 | 用例 | 依据 |
|---|---|---|
| 红（9） | T042c-1/2/3/4/5/9/10/11/12 | 配置仍 3.9/4 规则/6 override；F541 303；注解未 Optional；版本 3.15.0；无 ADR-061；无 v3.16.0；台账无 P-042c |
| 绿（3，守护） | T042c-6/7/8 | logger/classifier/rolling 现状可运行，修复后仍绿 |

### 4.2 既有 4 例（因配置/版本变更必红）

- `tests/test_p042b_ci_adapters.py::test_09_ruff_config`
- `tests/test_p042b_ci_adapters.py::test_10_mypy_config`
- `tests/test_p042b_ci_adapters.py::test_16_version_3150_eight_anchors`
- `tests/test_p042a_types_config_cleanup.py::test_11_version_3142_eight_anchors`

**预算**：新增 12（红 9 + 守护 3）+ 既有 4 = 首跑预计 **13 red / 3 green**（4 既有 + 9 新增红）。全量目标 **2512 = 2500 + 12**。

## 5. 验证矩阵

| # | 验证 | 命令/方法 | 通过条件 |
|---|---|---|---|
| V-1 | ruff 新门禁 | 仓根 `ruff check .`（基线 1.09 s，P-042b） | exit 0，`All checks passed`；耗时 ≤2 s |
| V-2 | F541/E741 清零 | `ruff check . --select F541,E741` | 0 条 |
| V-3 | mypy 全量 | 父目录 `mypy --config-file factor_pipeline/pyproject.toml factor_pipeline/modules factor_pipeline/backtest`（基线 2.45 s，P-042b） | `Success: no issues found in 167 source files`；耗时 ≤5 s |
| V-4 | 目标 5 子树清零 | scoped 配置（无 TD-TYPE-04/06 override） | `Success`（47→0） |
| V-5 | 新增测试 | `python -m pytest tests/test_p042c_static_gate_tightening.py -v` | 12 passed |
| V-6 | 既有配置测试 | `python -m pytest tests/test_p042b_ci_adapters.py tests/test_p042a_types_config_cleanup.py -v` | 全绿 |
| V-7 | 版本锚点 | T042c-9 | 10/10 = 3.16.0 |
| V-8 | ADR/发布 | T042c-10/11 | 命中 |
| V-9 | 导入烟测 | `python -c "import factor_pipeline, factor_pipeline.pipelines_v2"` | exit 0 |
| V-10 | 默认路径 | 既有定向回归（含 p022 SHA fixture） | SHA 逐位不变 |
| V-11 | 依赖隔离 | `git diff -- requirements.in requirements.lock` | 空 |
| V-12 | CI 未变 | `git diff -- .github/workflows/ci.yml` | 空 |
| V-13 | 全量回归 | `python -m pytest` | 2512 passed / 36 skipped / 0 failed |

## 6. 不变式映射

| INV | 实施落点 | 验证 |
|---|---|---|
| INV-1 数值路径 | I-2/I-3/I-4/I-5 均为注解/命名/断言 | V-10/V-13 |
| INV-2 签名 | §3.1 仅注解加宽 | T042c-5 + AST 核对 |
| INV-3 零依赖 | 不改 lock/依赖 | V-11 |
| INV-4 CI 不变 | 不改 ci.yml | V-12 |
| INV-5 白名单 4 条 | I-1 | T042c-3 |
| INV-6 ruff 绿 | I-1/I-2/I-3 | V-1/V-2 |
| INV-7 无行为变更 | I-4/I-5 断言仅不变量 | V-10/V-13 |
| INV-8 版本 10 pin | I-8 | T042c-9 |
| INV-9 ADR-061 | I-9 | T042c-10 |
| INV-10 测试入口 | 全部命令 `python -m pytest` | V-5/V-13 |

## 7. Step 5 自查记录

**方式**：主代理自查（单视角）。**PASS_WITH_NOTES（5×P3）**：

| 编号 | 等级 | 内容 | 处置 |
|---|---|---|---|
| N-1 | P3 | T042c-4 的 AST 检查只覆盖 F541，不覆盖 E741 | E741 由 V-2 的 ruff 实跑承载 |
| N-2 | P3 | ridge/symmetric/pca 参数解析后可能仍需局部断言 | 已在 I-4 注记，Step 9 以 mypy 反馈为准 |
| N-3 | P3 | `TemporaryDirectory` 在 Windows 需先 `logger.close()` | 测试已 finally 关闭 |
| N-4 | P3 | 版本 pin 为 10 点，与历史「八锚点」口径不同 | T042c-9 机械覆盖 |
| N-5 | P3 | `threat_assessor.assess` 注解修正超出 47 条文件清单 | 已登记 D-042c-1，运行值不变 |

## 8. Step 6 独立复核（2026-12-07）

**方式**：独立只读子代理（general-purpose，未参与撰写）执行 A-E 核验：I-7 代码块内存 compile、类/方法存在性、当前态红绿预算、47 条映射、计数一致性、幻觉扫描。复核者未改写任何文件。

**核验读数（吻合）**：

| 项 | 读数 |
|---|---|
| I-7 测试代码 | `compile` OK；12 个类/方法名真实存在 ✓ |
| 47 条映射 | 47/47，无缺失/多出 ✓ |
| E741 / 版本 pin | 12/12；10 pin 行号全对 ✓ |
| 红绿预算 | T042c-6/7/8 当前实测绿，其余 9 例红 ✓ |
| I-6 计数 | test_p042b 9 处 / test_p042a 8 处与文件一致 ✓ |
| D-042c-1 | 探针确认必需（仅加宽 L67-71 仍报 2 错）✓ |

**发现与修复**：

| 编号 | 等级 | 内容 | 处置 |
|---|---|---|---|
| S6-1 | **P1** | T042c-4 朴素 `ast.walk` 实测 1499 处：1197 来自 `FormattedValue.format_spec` 内 JoinedStr，F541 修复后永不为绿 | 改为 `_F541Visitor` 跳过 format_spec；探针实测红态 **302**（ruff 303，`garch.py:86/87` 隐式拼接合并为 1 个 AST 节点）→ 绿 0 |
| S6-2 | P3 | I-4 有 15 行仅隐式覆盖 | 已增列隐式覆盖清单（ridge 81/82/129/130、FactorNeutralizer 1015/1020/1196/1200、orchestrator 125/146/199/200、factor_health 1326/1365、rolling 117） |
| S6-3 | P3 | I-1 未说明 override 注释行同步删除 | 已注明连同 `# TD-TYPE-04/06` 注释删除，T042c-3 计数才为 4 |
| S6-4 | P3 | §4.2 测试标识名错误 | 更正为 `test_16_version_3150_eight_anchors` |

**判定 PASS_WITH_FIXES（1×P1 / 0×P2 / 3×P3，就地修复）→ IMPLEMENTATION v1.1 verified，可进 Step 7。**

## 9. Step 9 TDD 实施记录（2026-12-08）

**红态**：`out/p042c_step9_red.log` = **13 failed / 27 passed**（新增 T042c 9 红 + 守护 3 绿；既有 4 例红），与 §4.2 预算一致。F541 AST 红态 302（ruff 303，`garch.py` 两处隐式拼接合并）。

**实施落点**：

| 面 | 落点 | 结果 |
|---|---|---|
| F-3 | `pyproject.toml` 四处（requires-python / classifier / ruff target / mypy target）+ 2 个守卫测试 pin | T042c-1 绿；T042b-9/10/16 + T042a-11 绿 |
| F-1 | `select` 增补 `F541,E741`；`ruff --select F541 --fix` 303 处；E741 12 处手工重命名（8 文件） | 全仓 `All checks passed!`（0.08 s） |
| F-2 | 12 文件注解/断言（47 条所在 11 文件 + threat_assessor；35 注解类 + 12 断言类，含 D-042c-1） | scoped **34 files Success**；全量 **167 files Success**（0.74 s） |
| 版本/发布 | 10 pin = 3.16.0；ADR-061 + 占用表；README/CHANGELOG/DEV_PROGRESS/MYPY_BASELINE | T042c-9/10/11/12 绿 |

**Step 9 中修正**：

| 编号 | 等级 | 内容 | 处置 |
|---|---|---|---|
| S9-1 | P2 | 首轮 scoped mypy 残余 14 条：`config_manager.validate_config` 的 `data` 未收窄（10 条 union-attr） | `data_config` 后加 `assert data_config is not None` |
| S9-2 | P2 | `symmetric/ridge._compute_W_from_gram` 第二签名仍为隐式 Optional（4 条） | 参数注解改 `Optional[...]`（默认值/顺序不变） |

**绿态**：定向 49 passed（T042c 12 + P-042b 17 + P-042a 11 + Fix3 9）；全量 `out/p042c_step9_full.log` = **2512 passed / 36 skipped / 0 failed**（1539.50 s）。

**门禁复测**：ruff `All checks passed!`；`--select F541,E741` 0 条；scoped mypy `Success: no issues found in 34 source files`（`out/p042c_step9_mypy_scope_green.txt`）；全量 mypy `Success: no issues found in 167 source files`（`out/p042c_step9_mypy_full.txt`）；导入烟测 `import_smoke_ok 3.16.0`。

**判定 PASS（0 失败）→ CHECKLIST 64/68（C/F/I/N/E/P/K 全绿；A-01~A-04 留 Step 10），可进 Step 10 ADD 审计。**
