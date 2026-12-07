# -*- coding: utf-8 -*-
"""
P-042a 工程基线收口 — 回归测试（T042a-1~11）

覆盖:
  T042a-1  types.py → domain_types.py 更名
  T042a-2  12 个公共符号身份不变 (factor_pipeline.X is factor_pipeline.domain_types.X)
  T042a-3  仓内无 .types 导入三模式; __init__/reporting 指向 .domain_types
  T042a-4  python -S + 仓根入路径 → import types 解析到 stdlib
  T042a-5  BacktestConfig 三死配置字段删除（旧键忽略 + 属性 AttributeError）
  T042a-6  tests/test_fix5_hardcoded_paths.py 源码卫生
  T042a-7  evaluate_health(_batch) 无 volume_data 参数
  T042a-8  demo 无 volume_data= / volume 生成块且可编译
  T042a-9  verify_fix5_manual.py 删除; tests/manual 收集数仍为 104
  T042a-10 DEGRADATION_INVENTORY.md 覆盖 G-01~G-15; except Exception 计数 == 11
  T042a-11 版本 3.14.2 八锚点

运行: python -m pytest tests/test_p042a_types_config_cleanup.py
"""

import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_PROJECT_PARENT = _PROJECT_ROOT.parent
if str(_PROJECT_PARENT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_PARENT))
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

_PUBLIC_SYMBOLS = (
    'PipelineStepProtocol', 'StepStats', 'StepExecutionRecord',
    'PipelineExecutionSummary', 'NeutralizationSummary', 'ARModelSummary',
    'FactorData', 'IndustryData', 'MarketCapData', 'FactorDescriptions',
    'StepOutput', 'PipelineOutput',
)

_SCAN_EXCLUDE_DIRS = {
    '.git', '__pycache__', 'out', 'spec', 'docs',
    'build', 'dist', '.venv', 'venv', 'node_modules', '.pytest_cache',
}

# INV-3: 仅匹配 import 语句三模式;
# 显式排除 pd.api.types / stdlib `from types import ...` / scripts 白名单 bare `import types`
_TYPES_IMPORT_PATTERNS = (
    re.compile(r'^\s*from\s+\.{1,2}\s*types\s+import\b', re.MULTILINE),
    re.compile(r'^\s*from\s+factor_pipeline\s*\.\s*types\s+import\b', re.MULTILINE),
    re.compile(r'^\s*import\s+factor_pipeline\s*\.\s*types\b', re.MULTILINE),
)


def _read(rel_path):
    return (_PROJECT_ROOT / rel_path).read_text(encoding='utf-8')


def _iter_py_files():
    for path in _PROJECT_ROOT.rglob('*.py'):
        rel = path.relative_to(_PROJECT_ROOT)
        if any(part in _SCAN_EXCLUDE_DIRS for part in rel.parts[:-1]):
            continue
        if path.name == 'domain_types.py':
            continue
        yield rel, path


class TestP042aTypesConfigCleanup(unittest.TestCase):
    """P-042a 11 项不变式守卫"""

    def test_01_types_renamed(self):
        """T042a-1: types.py 不存在, domain_types.py 存在"""
        self.assertTrue(
            (_PROJECT_ROOT / 'domain_types.py').is_file(),
            'domain_types.py 应存在',
        )
        self.assertFalse(
            (_PROJECT_ROOT / 'types.py').exists(),
            'types.py 应已删除 (更名后不保留兼容文件)',
        )

    def test_02_public_symbol_identity(self):
        """T042a-2: 12 个符号可导入且包级再导出身份一致"""
        import factor_pipeline
        import factor_pipeline.domain_types as domain_types

        for name in _PUBLIC_SYMBOLS:
            self.assertTrue(hasattr(domain_types, name), f'domain_types 缺少 {name}')
            self.assertTrue(hasattr(factor_pipeline, name), f'factor_pipeline 缺少 {name}')
            self.assertIs(
                getattr(factor_pipeline, name),
                getattr(domain_types, name),
                f'{name} 包级再导出与 domain_types 不是同一对象',
            )

    def test_03_no_types_imports_in_repo(self):
        """T042a-3: 仓内无 .types 导入三模式; __init__/reporting 指向 .domain_types"""
        init_src = _read('__init__.py')
        reporting_src = _read('reporting.py')
        self.assertRegex(init_src, r'from\s+\.\s*domain_types\s+import')
        self.assertRegex(reporting_src, r'from\s+\.\s*domain_types\s+import')

        hits = []
        for rel, path in _iter_py_files():
            text = path.read_text(encoding='utf-8', errors='ignore')
            for pattern in _TYPES_IMPORT_PATTERNS:
                for match in pattern.finditer(text):
                    line_no = text.count('\n', 0, match.start()) + 1
                    hits.append(f'{rel}:{line_no}: {match.group(0).strip()}')
        self.assertEqual(hits, [], '存在 .types 导入:\n' + '\n'.join(hits))

    def test_04_stdlib_types_not_shadowed(self):
        """T042a-4: python -S + 仓根入路径 → import types 得 stdlib"""
        probe = (
            "import sys; sys.path.insert(0, sys.argv[1]); "
            "sys.modules.pop('types', None); "
            "import types; "
            "print(hasattr(types, 'SimpleNamespace')); "
            "print(getattr(types, '__file__', '<frozen>'))"
        )
        env = {
            key: value for key, value in os.environ.items()
            if key.upper() not in ('PYTHONPATH', 'PYTHONHOME')
        }
        result = subprocess.run(
            [sys.executable, '-S', '-c', probe, str(_PROJECT_ROOT)],
            capture_output=True, text=True, timeout=120, env=env,
        )
        self.assertEqual(
            result.returncode, 0,
            f'python -S 导入 types 失败:\n{result.stderr}',
        )
        lines = result.stdout.strip().splitlines()
        self.assertGreaterEqual(len(lines), 2, f'探针输出不完整: {result.stdout!r}')
        self.assertEqual(lines[0].strip(), 'True',
                         f'types 不是 stdlib (缺 SimpleNamespace): {lines[0]!r}')
        types_file = lines[1].strip().replace('/', '\\').lower()
        root = str(_PROJECT_ROOT).replace('/', '\\').lower()
        self.assertNotIn(root, types_file, f'types 仍解析到仓库内文件: {lines[1]!r}')

    def test_05_backtest_config_fields_removed(self):
        """T042a-5: 三键不在 model_fields; 旧键构造成功; 属性 AttributeError"""
        from factor_pipeline.config_v2 import BacktestConfig

        keys = ('factor_trading_path', 'factor_db_path', 'fingerprint_path')
        for key in keys:
            self.assertNotIn(key, BacktestConfig.model_fields,
                             f'BacktestConfig 不应再声明 {key}')

        config = BacktestConfig()
        for key in keys:
            with self.assertRaises(AttributeError):
                getattr(config, key)

        legacy = BacktestConfig(
            factor_trading_path='/legacy/trading',
            factor_db_path='/legacy/db',
            fingerprint_path='/legacy/fp',
        )
        self.assertIsInstance(legacy, BacktestConfig)

    def test_06_test_fix5_source_hygiene(self):
        """T042a-6: test_fix5 无 from backtest import / 无 ORIGINAL_* 默认值常量 / test_01 为缺失断言"""
        src = _read('tests/test_fix5_hardcoded_paths.py')
        self.assertNotIn('from backtest import', src)
        # 三个常量逐一断言（ORIGINAL_FINGERPRINT 不含 FACTOR 子串，单前缀断言覆盖不到）
        for name in ('ORIGINAL_FACTOR_TRADING', 'ORIGINAL_FACTOR_DB', 'ORIGINAL_FINGERPRINT'):
            self.assertNotIn(name, src, f'test_fix5 不应再保留默认值常量 {name}')
        self.assertIn('def test_01_backtest_config_has_no_path_fields', src)
        self.assertIn('BacktestConfig.model_fields', src)
        self.assertIn('assertRaises(AttributeError)', src)

    def test_07_health_monitor_no_volume_param(self):
        """T042a-7: 两签名无 volume_data; 传该 kw → TypeError"""
        import inspect

        import pandas as pd

        from factor_pipeline.modules.factor_fingerprint.core.health import (
            FactorHealthMonitor,
        )

        single = inspect.signature(FactorHealthMonitor.evaluate_health)
        batch = inspect.signature(FactorHealthMonitor.evaluate_health_batch)
        self.assertNotIn('volume_data', single.parameters)
        self.assertNotIn('volume_data', batch.parameters)
        self.assertEqual(
            list(single.parameters)[:4],
            ['self', 'factor_name', 'factor_data', 'returns_data'],
        )
        self.assertEqual(
            list(batch.parameters)[:3],
            ['self', 'factor_dict', 'returns_data'],
        )

        monitor = FactorHealthMonitor()
        with self.assertRaises(TypeError):
            monitor.evaluate_health('x', pd.DataFrame(), volume_data=pd.DataFrame())

    def test_08_demo_no_volume_usage(self):
        """T042a-8: demo 无 volume_data= / volume 生成块; 可编译"""
        src = _read('notebooks/demo_v3_3_0.py')
        self.assertNotIn('volume_data=', src)
        self.assertNotIn('volume = pd.DataFrame', src)
        compile(src, 'demo_v3_3_0.py', 'exec')

    def test_09_manual_cleanup_collection_unchanged(self):
        """T042a-9: verify_fix5_manual.py 不存在; tests/manual 收集数 == 104"""
        self.assertFalse(
            (_PROJECT_ROOT / 'tests' / 'test_backtest' / 'verify_fix5_manual.py').exists(),
            'verify_fix5_manual.py 应已删除',
        )
        result = subprocess.run(
            [sys.executable, '-m', 'pytest', 'tests/manual', '--collect-only', '-q'],
            cwd=str(_PROJECT_ROOT), capture_output=True, text=True, timeout=180,
        )
        self.assertEqual(result.returncode, 0, f'pytest 收集失败:\n{result.stderr}')
        match = re.search(r'(\d+)\s+tests?\s+collected', result.stdout)
        self.assertIsNotNone(match, f'无法解析收集数:\n{result.stdout}')
        self.assertEqual(int(match.group(1)), 104)

    def test_10_degradation_inventory(self):
        """T042a-10: 清单存在且覆盖 G-01~G-15; 纯 except Exception 计数 == 11"""
        manifest = (
            _PROJECT_ROOT / 'spec' / 'p042a-engineering-baseline-types-config'
            / 'DEGRADATION_INVENTORY.md'
        )
        self.assertTrue(manifest.is_file(), 'DEGRADATION_INVENTORY.md 应存在')
        text = manifest.read_text(encoding='utf-8')
        for idx in range(1, 16):
            self.assertIn(f'G-{idx:02d}', text, f'清单缺少 G-{idx:02d}')

        pipelines_src = _read('pipelines_v2.py')
        count = len(re.findall(r'^\s*except\s+Exception\b', pipelines_src, re.MULTILINE))
        self.assertEqual(count, 11, f'pipelines_v2.py 纯 except Exception 计数 {count} != 11')

    def test_11_version_3142_eight_anchors(self):
        """T042a-11: 版本统一八锚点（字面量随版本 bump 同步，方法名保留历史）"""
        checks = {
            'pyproject.toml': r'version\s*=\s*"3\.16\.0"',
            '__init__.py': r'__version__\s*=\s*"3\.16\.0"',
            'config_v2.py': r'version:\s*str\s*=\s*Field\(default="3\.16\.0"',
            'reporting.py': r'pipeline_version:\s*str\s*=\s*"3\.16\.0"',
            'tests/test_fix3_version_unification.py': r'EXPECTED_VERSION\s*=\s*"3\.16\.0"',
            'tests/test_backtest/verify_fix3_manual.py': r'EXPECTED_VERSION\s*=\s*"3\.16\.0"',
        }
        for rel_path, pattern in checks.items():
            self.assertRegex(_read(rel_path), pattern, f'{rel_path} 未同步到 3.16.0')

        self.assertIn('### v3.16.0', _read('README.md'))
        self.assertIn('## v3.16.0', _read('CHANGELOG.md'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
