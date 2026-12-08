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
            ["E9", "F63", "F7", "F82", "F541", "E741", "E722", "F841", "F401", "E402"],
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
            ("pyproject.toml", 'version = "3.17.0"'),
            ("__init__.py", '__version__ = "3.17.0"'),
            ("config_v2.py", 'default="3.17.0"'),
            ("reporting.py", 'pipeline_version: str = "3.17.0"'),
            ("tests/test_fix3_version_unification.py", 'EXPECTED_VERSION = "3.17.0"'),
            ("tests/test_backtest/verify_fix3_manual.py", 'EXPECTED_VERSION = "3.17.0"'),
            ("README.md", "### v3.17.0"),
            ("CHANGELOG.md", "## v3.17.0"),
            ("tests/test_p042b_ci_adapters.py", "3.17.0"),
            ("tests/test_p042a_types_config_cleanup.py", r"3\.17\.0"),
        ]
        for rel, needle in anchors:
            self.assertIn(needle, _read(rel), rel)
        self.assertIn(r"3\\.17\\.0", _read("tests/test_p042b_ci_adapters.py"))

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
