# -*- coding: utf-8 -*-
"""P-042d ruff 宽集扩张与存量清零（T042d-1~10）"""
import ast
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

_SELECT = ["E9", "F63", "F7", "F82", "F541", "E741", "E722", "F841", "F401", "E402"]
_CORE_E402 = [
    "__init__.py",
    "optimizer.py",
    "performance.py",
    "pipelines_v2.py",
    "backtest/health_bridge.py",
    "modules/factor_adaptive_winsor/core/transformers.py",
]


def _read(rel):
    return (_ROOT / rel).read_text(encoding="utf-8")


def _pyproject():
    return tomllib.loads(_read("pyproject.toml"))


def _is_docstring(node):
    return (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    )


def _is_import_region(node):
    """顶层 import，或仅含 import/赋值的 try/except 导入块（对齐 ruff E402 语义）。"""
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return True
    if isinstance(node, ast.Try) and not node.orelse and not node.finalbody:
        return all(
            isinstance(stmt, (ast.Import, ast.ImportFrom, ast.Assign))
            for stmt in node.body
        )
    return False


class TestRuffConfig(unittest.TestCase):
    def test_01_select_ten_rules(self):
        cfg = _pyproject()
        self.assertEqual(cfg["tool"]["ruff"]["lint"]["select"], _SELECT)

    def test_02_per_file_ignores_exact(self):
        cfg = _pyproject()
        self.assertEqual(
            cfg["tool"]["ruff"]["lint"]["per-file-ignores"],
            {"scripts/**": ["E402"], "notebooks/**": ["E402"]},
        )

    def test_03_no_bare_except_in_modules(self):
        offenders = []
        for path in sorted((_ROOT / "modules").rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ExceptHandler) and node.type is None:
                    offenders.append(f"{path.relative_to(_ROOT)}:{node.lineno}")
        self.assertEqual(offenders, [], f"裸 except {len(offenders)} 处: {offenders[:5]}")


class TestImportContracts(unittest.TestCase):
    def test_04_adapters_contract(self):
        import factor_pipeline.adapters as adapters
        public = {
            "PipelineStep", "ImputerAdapter", "ProcessingAdapter",
            "NeutralizerAdapter", "GarchWhiteningAdapter", "OrthogonalizerAdapter",
        }
        private = {
            "_import_external_class", "_temp_sys_path", "HAS_ARCH", "_arch_model",
            "_TRANSFORMATION_ALIASES", "_TRANSFORMATION_METHODS",
            "_MIN_RANK_CROSS_SECTION_OBS",
        }
        self.assertEqual(set(adapters.__all__), public)
        for name in public | private:
            self.assertTrue(hasattr(adapters, name), name)

    def test_05_optional_imports_kept(self):
        neutralizer = _read("modules/factor_neutralizer/core/FactorNeutralizer.py")
        self.assertIn("from numba import jit, prange", neutralizer)
        self.assertIn("NUMBA_AVAILABLE", neutralizer)
        optimizer = _read("optimizer.py")
        self.assertIn("import optuna", optimizer)
        self.assertIn("HAS_OPTUNA", optimizer)

    def test_06_core_imports_on_top(self):
        offenders = []
        for rel in _CORE_E402:
            tree = ast.parse(_read(rel))
            body = list(tree.body)
            if body and _is_docstring(body[0]):
                body = body[1:]
            first_non_import = next(
                (i for i, n in enumerate(body) if not _is_import_region(n)),
                len(body),
            )
            for node in body[first_non_import:]:
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    offenders.append(f"{rel}:{node.lineno}")
        self.assertEqual(offenders, [], f"模块级 import 不在顶部: {offenders}")


class TestReleaseLedger(unittest.TestCase):
    def test_07_version_eleven_pins(self):
        anchors = [
            ("pyproject.toml", 'version = "3.18.1"'),
            ("__init__.py", '__version__ = "3.18.1"'),
            ("config_v2.py", 'default="3.18.1"'),
            ("reporting.py", 'pipeline_version: str = "3.18.1"'),
            ("tests/test_fix3_version_unification.py", 'EXPECTED_VERSION = "3.18.1"'),
            ("tests/test_backtest/verify_fix3_manual.py", 'EXPECTED_VERSION = "3.18.1"'),
            ("README.md", "### v3.18.1"),
            ("CHANGELOG.md", "## v3.18.1"),
            ("tests/test_p042b_ci_adapters.py", "3.18.1"),
            ("tests/test_p042a_types_config_cleanup.py", r"3\.18\.1"),
            ("tests/test_p042c_static_gate_tightening.py", r"3\.18\.1"),
        ]
        for rel, needle in anchors:
            self.assertIn(needle, _read(rel), rel)
        self.assertIn(r"3\\.18\\.1", _read("tests/test_p042b_ci_adapters.py"))

    def test_08_adr_062(self):
        text = _read("DECISIONS.md")
        self.assertIn("## ADR-062", text)
        self.assertIn("| ADR-062 |", text)

    def test_09_release_docs(self):
        readme = _read("README.md")
        changelog = _read("CHANGELOG.md")
        self.assertIn("### v3.18.1", readme)
        self.assertIn("## v3.18.1", changelog)
        self.assertLess(changelog.index("## v3.18.1"), changelog.index("## v3.17.1"))
        self.assertLess(changelog.index("## v3.18.1"), changelog.index("## v3.17.0"))
        self.assertLess(changelog.index("## v3.17.0"), changelog.index("## v3.16.0"))


class TestImportSmoke(unittest.TestCase):
    def test_10_import_smoke(self):
        import factor_pipeline
        import factor_pipeline.adapters as adapters
        import factor_pipeline.pipelines_v2 as pv2
        self.assertEqual(len(adapters.__all__), 6)
        self.assertTrue(hasattr(pv2, "FactorProcessingPipelineV2"))
        self.assertTrue(factor_pipeline.__version__.startswith("3."))


if __name__ == "__main__":
    unittest.main(verbosity=2)
