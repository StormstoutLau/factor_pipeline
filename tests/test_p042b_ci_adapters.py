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
        # 包不存在时 glob 返回空集合会空跑通过, 显式断言目录存在
        self.assertTrue(pkg.is_dir(), f"{pkg} 不是目录")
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
        self.assertEqual(cfg["tool"]["ruff"]["target-version"], "py310")
        self.assertEqual(
            cfg["tool"]["ruff"]["lint"]["select"],
            ["E9", "F63", "F7", "F82", "F541", "E741", "E722", "F841", "F401", "E402"],
        )

    def test_10_mypy_config(self):
        text = _read("pyproject.toml")
        cfg = tomllib.loads(text)
        mypy = cfg["tool"]["mypy"]
        self.assertEqual(mypy["python_version"], "3.10")
        self.assertTrue(mypy["explicit_package_bases"])
        self.assertTrue(mypy["ignore_missing_imports"])
        self.assertEqual(mypy["follow_imports"], "silent")
        self.assertTrue(mypy["warn_unused_configs"])
        self.assertTrue(mypy["show_error_codes"])
        overrides = mypy.get("overrides", [])
        self.assertEqual(len(overrides), 4)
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
            ("pyproject.toml", 'version = "3.17.1"'),
            ("__init__.py", '__version__ = "3.17.1"'),
            ("config_v2.py", 'default="3.17.1"'),
            ("reporting.py", 'pipeline_version: str = "3.17.1"'),
            ("tests/test_fix3_version_unification.py", 'EXPECTED_VERSION = "3.17.1"'),
            ("tests/test_backtest/verify_fix3_manual.py", 'EXPECTED_VERSION = "3.17.1"'),
            ("README.md", "### v3.17.1"),
            ("CHANGELOG.md", "## v3.17.1"),
        ]
        for rel, needle in anchors:
            self.assertIn(needle, _read(rel), rel)
        # P-042a 自带的版本统一守卫同样 pin 字面量, 版本 bump 须一并同步（S9-2）
        self.assertIn(
            '3\\.17\\.1', _read("tests/test_p042a_types_config_cleanup.py"),
            "test_p042a_types_config_cleanup.py 未同步版本字面量",
        )

    def test_17_arch_doc_synced(self):
        self.assertNotIn("adapters.py", _read("docs/ARCHITECTURE.md"))


if __name__ == "__main__":
    unittest.main()
