# -*- coding: utf-8 -*-
"""
修复 5: 硬编码路径改为配置项 — TDD 测试

历史: 3 处硬编码路径曾散落于 backtest/ 模块中, 后由子包化 (P-031/TD-1.4)
改为直接导入; P-042a 进一步删除 BacktestConfig 中的三死配置字段。

本文件验证:
  1. BacktestConfig 不再声明三死配置字段 (旧键被 pydantic 忽略)
  2. backtest 子模块不再依赖模块级路径常量 (直接导入 / lazy import)
  3. 源码中无硬编码路径字面量 (test_06 负例字面量保留)
"""

import os
import sys
import unittest
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_PROJECT_PARENT = _PROJECT_ROOT.parent  # 仓库父目录（P-042a：types.py 已更名，遮蔽风险消除）
if str(_PROJECT_PARENT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_PARENT))
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))


class TestHardcodedPathsConfigurable(unittest.TestCase):
    """测试硬编码路径改为环境变量配置"""

    # ==================================================================
    # 测试 1: BacktestConfig 包含外部路径字段
    # ==================================================================

    def test_01_backtest_config_has_no_path_fields(self):
        """[P-042a] BacktestConfig 不再声明三死配置字段

        手工验证:
          - model_fields 不含 factor_trading_path / factor_db_path / fingerprint_path
          - 旧配置字典含三键仍可构造 (pydantic 默认 extra='ignore')
          - 属性访问抛 AttributeError
        """
        from factor_pipeline.config_v2 import BacktestConfig

        keys = ('factor_trading_path', 'factor_db_path', 'fingerprint_path')
        for key in keys:
            self.assertNotIn(key, BacktestConfig.model_fields,
                             f"BacktestConfig 不应再声明 {key}")

        config = BacktestConfig()
        for key in keys:
            with self.assertRaises(AttributeError):
                getattr(config, key)

        legacy = BacktestConfig(
            factor_trading_path="/legacy/trading",
            factor_db_path="/legacy/db",
            fingerprint_path="/legacy/fp",
        )
        self.assertIsInstance(legacy, BacktestConfig)

        print("[PASS] BacktestConfig 三死配置已删除, 旧键被忽略, 属性访问 AttributeError")

    # ==================================================================
    # 测试 2: data_bridge.py 使用环境变量
    # ==================================================================

    def test_02_data_bridge_uses_env_var(self):
        """TD-1.4 (ADR-016): data_bridge.py 直接导入 DataLoaderV3, 不再用环境变量

        手工验证:
          - data_bridge 模块不再有 _FACTOR_TRADING_PATH 属性 (已删除)
          - DataLoaderV3 通过 lazy import 机制获取 (P1.2 重构后)
        """
        from factor_pipeline.backtest import data_bridge

        # TD-1.4: _FACTOR_TRADING_PATH 已删除 (子包化后不再需要)
        self.assertFalse(
            hasattr(data_bridge, '_FACTOR_TRADING_PATH'),
            "TD-1.4 后 data_bridge 不应有 _FACTOR_TRADING_PATH 属性 (已子包化)"
        )

        # P1.2 重构后: DataLoaderV3 改为 lazy import, 通过 _ensure_dataloader 获取
        # DataBridge 实例化后 _DataLoaderV3 应为 None (尚未 lazy load)
        bridge = data_bridge.DataBridge()
        self.assertIsNone(
            bridge._DataLoaderV3,
            "lazy import 架构: DataBridge 实例化时 _DataLoaderV3 应为 None"
        )
        # _ensure_dataloader 方法应存在
        self.assertTrue(
            callable(getattr(bridge, '_ensure_dataloader', None)),
            "data_bridge 应提供 _ensure_dataloader 方法 (lazy import 机制)"
        )

        print(f"[PASS] data_bridge lazy import DataLoaderV3 (P1.2 + TD-1.4, ADR-016)")

    # ==================================================================
    # 测试 3: data_bridge 环境变量覆盖 (子进程)
    # ==================================================================

    def test_03_data_bridge_env_var_override(self):
        """TD-1.4 (ADR-016): data_bridge.py 源码用直接导入替代 importlib hack

        手工验证:
          - 源码含 from Factor_Trading_v3_0.core.data_v3 import
          - 源码不再含 importlib.util.spec_from_file_location
        """
        import inspect
        from factor_pipeline.backtest import data_bridge

        src = inspect.getsource(data_bridge)
        self.assertIn('from Factor_Trading_v3_0.core.data_v3 import', src,
                        "data_bridge.py 应使用直接导入 DataLoaderV3")
        self.assertNotIn('spec_from_file_location', src,
                         "data_bridge.py 不应再使用 importlib.util.spec_from_file_location hack")

        print("[PASS] data_bridge.py 直接导入 DataLoaderV3 (TD-1.4, ADR-016)")

    # ==================================================================
    # 测试 4: cached_data_loader.py 使用环境变量
    # ==================================================================

    def test_04_cached_data_loader_uses_env_var(self):
        """P1.2 后: cached_data_loader.py 直接导入 Factor_DB, 无需环境变量

        手工验证:
          - _default_price_query_factory 使用 from Factor_DB.query.price_query import
          - 不再含 sys.path.insert / os.environ.get 等黑魔法
        """
        import subprocess

        result = subprocess.run(
            [
                sys.executable, "-c",
                f"""
import sys
sys.path.insert(0, r'{_PROJECT_PARENT}')
from factor_pipeline.backtest import cached_data_loader
import inspect
src = inspect.getsource(cached_data_loader._default_price_query_factory)
# P1.2: 应使用直接导入
print('from Factor_DB.query.price_query import PriceQuery' in src)
                """
            ],
            capture_output=True, text=True, timeout=30,
        )
        output = result.stdout.strip()
        self.assertEqual(output, 'True',
                         f"_default_price_query_factory 应使用直接导入, src检查: {output}\n"
                         f"stderr: {result.stderr[:500]}")

        print("[PASS] cached_data_loader 使用直接导入 (P1.2)")

    # ==================================================================
    # 测试 5: health_bridge.py 直接导入 (P1.2 后)
    # ==================================================================

    def test_05_health_bridge_uses_env_var(self):
        """P1.2 后: health_bridge.py 直接导入 Factor_Fingerprint, 无需环境变量

        手工验证:
          - 模块使用 from factor_pipeline.modules.factor_fingerprint.core.health import
          - 不再有 _FINGERPRINT_PATH 模块常量
        """
        from factor_pipeline.backtest import health_bridge

        # P1.2: 不应有 _FINGERPRINT_PATH 属性 (已删除)
        self.assertFalse(
            hasattr(health_bridge, '_FINGERPRINT_PATH'),
            "P1.2 后 health_bridge 不应有 _FINGERPRINT_PATH 属性"
        )

        # 应能直接导入 FactorHealthMonitor
        self.assertTrue(
            hasattr(health_bridge, 'FactorHealthMonitor'),
            "health_bridge 应通过直接导入提供 FactorHealthMonitor"
        )

        print(f"[PASS] health_bridge 使用直接导入 (P1.2)")

    # ==================================================================
    # 测试 6: 无残留硬编码 (源码检查)
    # ==================================================================

    def test_06_no_hardcoded_paths_in_source(self):
        """[Red-06] 3 个文件中不应再有直接硬编码路径字面量

        手工验证:
          - data_bridge.py 不含 Path("F:/Coding/Factor_Trading_v3.0") 字面量
          - cached_data_loader.py 不含 Path("F:/Coding/Factor_DB") 字面量
          - health_bridge.py 不含 Path("F:/Coding/Factor_Fingerprint") 字面量
        """
        import inspect
        from factor_pipeline.backtest import data_bridge, cached_data_loader, health_bridge

        # data_bridge.py 源码
        src_db = inspect.getsource(data_bridge)
        # 不应直接出现硬编码 (应通过 os.environ.get 引用)
        self.assertNotIn(
            'Path("F:/Coding/Factor_Trading_v3.0")',
            src_db,
            "data_bridge.py 不应直接硬编码 Factor_Trading_v3.0 路径"
        )

        # cached_data_loader.py 源码
        src_cdl = inspect.getsource(cached_data_loader)
        self.assertNotIn(
            'Path("F:/Coding/Factor_DB")',
            src_cdl,
            "cached_data_loader.py 不应直接硬编码 Factor_DB 路径"
        )

        # health_bridge.py 源码
        src_hb = inspect.getsource(health_bridge)
        self.assertNotIn(
            'Path("F:/Coding/Factor_Fingerprint")',
            src_hb,
            "health_bridge.py 不应直接硬编码 Factor_Fingerprint 路径"
        )

        print("[PASS] 3 个文件均无直接硬编码路径字面量")


if __name__ == '__main__':
    unittest.main(verbosity=2)
