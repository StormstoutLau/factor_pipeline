# 实施文档：P-042a 工程基线收口（types 更名 / 死配置 / 降级清单）

---

id: p042a-engineering-baseline-types-config-IMPLEMENTATION
type: implementation
version: 1.1
status: verified
date: 2026-12-06
depends: [p042a-engineering-baseline-types-config-DESIGN]
upstream: null
---

> **Feature**: P-042 拆批后的低风险子批——② `types.py` → `domain_types.py`、③ 三死配置删除（并入 P-034 `volume_data` 死参数）、⑤ 静默降级与过时 manual 清理清单落档。① ruff/mypy 进 CI 与 ④ adapters 拆分属 **P-042b**。
> **状态**: v1.1 verified（Step 5-6 完成；Step 6 异构复核 **PASS_WITH_FIXES**：0×P1/1×P2/2×P3 就地修复，记录 §12）
> **Spec 步骤**: Step 5
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified）
> **基线**: 3.14.1；全量 **2472 passed / 36 skipped / 0 failed**（P-047 收口，`out/p047_step9_full3.log`）
> **U-9 注记（2026-12-07）**：本文档中的 `python out\p046_run_tests.py` 均为**历史命令**，已按方案 A 废弃；现行测试入口统一 `python -m pytest`（详见 [U9_WORKAROUND_DECISION.md](./U9_WORKAROUND_DECISION.md)）。

---

## 1. 实施目标与验收口径

一次性关闭三条工程债，**零新增依赖、默认数值路径零变更、不触碰 adapters/pipelines 逻辑与 CI 命令**：

| 债项 | 实施结果 | 验收承载 |
|---|---|---|
| ② stdlib 遮蔽 | 仓根 `types.py` → `domain_types.py`，2 处导入同步，无兼容 shim | T042a-1~4 |
| ③ 死配置 | `BacktestConfig` 三字段删除；`test_fix5` test_01 改写 | T042a-5~6 |
| ③ P-034 | `FactorHealthMonitor` 两签名删 `volume_data`；demo 调用点同步 | T042a-7~8 |
| ⑤ manual | 删除 `verify_fix5_manual.py`；收集数不变 | T042a-9 |
| ⑤ 清单 | `DEGRADATION_INVENTORY.md`（G-01~G-15 + manual 子表） | T042a-10 |
| 发布 | 版本 3.14.2 八锚点 + CHANGELOG + ADR-059 | T042a-11 |

**测试预算**：T042a-1~11 先红后绿（11 红 → 11 绿）；T042a-12 为全量回归守护（不计入单测数）。
**全量目标**：2472 + 11 = **2483 passed / 36 skipped / 0 failed**。

## 2. 实施前置状态（2026-12-06 树）

| 项 | 当前值 | 核验方式 |
|---|---|---|
| 包版本 | 3.14.1（八锚点） | `grep -rn "3.14.1" pyproject.toml __init__.py config_v2.py reporting.py` |
| 仓根 | `types.py` 存在（145 行，12 个顶层符号） | `Get-ChildItem types.py` |
| 导入面 | `__init__.py` L16、`reporting.py` L13 引用 `.types` | `grep -n "from .types"` |
| 死配置 | `config_v2.py` L237-L249（注释 + 3 字段） | 见 §4.4 |
| `volume_data` | `health.py` 2 签名 + 2 docstring + 1 透传；demo 1 调用 + 1 生成块 | 见 §4.6/§4.7 |
| 降级点 | `pipelines_v2.py` 纯 `except Exception` == 11、非 Exception == 4 | `grep -c '^\s*except Exception' pipelines_v2.py` |
| manual | `tests/manual --collect-only` == 104 | `python -m pytest tests/manual --collect-only -q` |
| 环境 | Windows 10 / PowerShell 5 / Python 3.13.5 Anaconda | — |

> **执行入口**：仓根 `types.py` 在更名完成前会使 `python -m pytest` 存在遮蔽风险，统一经 `python out\p046_run_tests.py <args>` 运行（U-9 绕行保留，D9）。**（U-9 已废弃：更名完成后改用 `python -m pytest`，本行为历史口径）**

## 3. 实施顺序总览

| 阶段 | 条目 | 说明 | 可并行 |
|---|---|---|---|
| A 测试先行 | I-9 | 先落测试文件，Step 9 跑红 | — |
| B 更名 | I-1 → I-2 → I-3 | `git mv` 后立即改两处导入，避免中间态损坏 | 否（顺序） |
| C 删除 | I-4 / I-6 / I-7 / I-8 | 死配置、死参数、demo、manual | 是（互不依赖） |
| D 测试改写 | I-5 | 依赖 C 的 I-4 完成（字段已删） | 否（在 I-4 后） |
| E 清单 | I-10 | 依赖 C 完成后的行号快照 | 否（在 C 后） |
| F 文档 | I-11~I-15、I-18、I-19 | ADR/README/ARCH/DEV_PROGRESS/CI/tox/注释/死链 | 是 |
| G 发布 | I-16 / I-17 / I-20 | 版本八锚点 + CHANGELOG + PROGRESS | 否（最后） |

**Step 9 实际执行序**：写 I-9 → 跑红（`out/p042a_step9_red.log`）→ 执行 I-1~I-19 → 跑绿（`out/p042a_step9_green.log`）→ 定向回归 → 全量回归（`out/p042a_step9_full.log`）。

## 4. 逐文件实施清单

### I-1 仓根 `types.py` → `domain_types.py`

- **操作**：`git mv types.py domain_types.py`；文件内容**逐字不变**（145 行）；禁止保留 `types.py` 兼容文件、禁止新增 `types.py`。
- **验证**：`git status --short` 显示 `R  types.py -> domain_types.py`；`Get-ChildItem types.py` 报不存在。

### I-2 `__init__.py`

- **锚点**：L16-L29（导入块）、L58（版本）。
- **改前**：

```python
from .types import (
```

- **改后**：

```python
from .domain_types import (
```

- 12 个符号与 L60 起 `__all__` **不动**（名称集合与身份不变，T042a-2 守护）。
- L58 `__version__ = "3.14.1"` → `"3.14.2"`（见 I-16）。

### I-3 `reporting.py`

- **锚点**：L13（导入）、L40（版本）。
- **改前**：`from .types import StepExecutionRecord, PipelineExecutionSummary`
- **改后**：`from .domain_types import StepExecutionRecord, PipelineExecutionSummary`
- L40 `pipeline_version: str = "3.14.1"` → `"3.14.2"`（见 I-16）。

### I-4 `config_v2.py`：删除三死配置

- **锚点**：`class BacktestConfig`（L192）内，L237-L249；`model_config` 在 L251。
- **删除**（L237-L249 整块：注释 + 3 个 `Field`）：

```python
    # 外部模块路径 (可通过环境变量覆盖)
    factor_trading_path: str = Field(
        default="F:/Coding/Factor_Trading_v3.0",
        description="Factor_Trading_v3.0 模块路径 (环境变量: FACTOR_TRADING_PATH)"
    )
    factor_db_path: str = Field(
        default="F:/Coding/Factor_DB",
        description="Factor_DB 模块路径 (环境变量: FACTOR_DB_PATH)"
    )
    fingerprint_path: str = Field(
        default="F:/Coding/Factor_Fingerprint",
        description="Factor_Fingerprint 模块路径 (环境变量: FINGERPRINT_PATH)"
    )
```

- **改后**（替换为两行墓碑注释，保留删除依据）：

```python
    # P-042a：删除三死配置（factor_trading_path / factor_db_path / fingerprint_path）
    # 子包化（P-031/TD-1.4）后路径不再由配置注入
```

- `model_config = {"validate_assignment": True}` **不变**；不新增 `extra="forbid"`（pydantic v2 默认 `extra='ignore'`，旧配置键构造成功）。
- L371 `version: str = Field(default="3.14.1", ...)` → `"3.14.2"`（见 I-16）。
- **验证**：`BacktestConfig.model_fields` 无三键；`BacktestConfig(factor_trading_path="x")` 不抛错；`cfg.factor_trading_path` 抛 `AttributeError`。

### I-5 `tests/test_fix5_hardcoded_paths.py`

- **锚点**：L1-L19（docstring）、L25（`patch` 导入，未使用）、L28（`_PROJECT_PARENT` 注释）、L38-L41（`ORIGINAL_*` 常量）、L47-L82（test_01）、L130 / L186 / L215（`from backtest import`）。
- **改动 1：docstring 头部**（删除 3 处硬编码路径字面量，改写为历史说明）：

```python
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
```

- **改动 2**：删除 L25 `from unittest.mock import patch`（全文件无 `patch` 使用）。
- **改动 3**：L28 注释改为不含 `F:/Coding/` 字面量：

```python
_PROJECT_PARENT = _PROJECT_ROOT.parent  # 仓库父目录（P-042a：types.py 已更名，遮蔽风险消除）
```

- **改动 4**：删除 L38-L41 的 `ORIGINAL_FACTOR_TRADING` / `ORIGINAL_FACTOR_DB` / `ORIGINAL_FINGERPRINT` 类常量（不再把默认值固化为契约）。
- **改动 5**：test_01 全文替换（L47-L82）：

```python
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
```

- **改动 6**：3 处 `from backtest import ...` 统一为 `factor_pipeline.*`：

| 行 | 改前 | 改后 |
|---|---|---|
| L130 | `from backtest import data_bridge` | `from factor_pipeline.backtest import data_bridge` |
| L186 | `from backtest import health_bridge` | `from factor_pipeline.backtest import health_bridge` |
| L215 | `from backtest import data_bridge, cached_data_loader, health_bridge` | `from factor_pipeline.backtest import data_bridge, cached_data_loader, health_bridge` |

- **保留**：test_02~test_06 的断言逻辑与 test_06 中的负例字面量 `Path("F:/Coding/...")`（它们用于断言生产源码不含硬编码，必须保留）。
- **验证**：`python out\p046_run_tests.py tests/test_fix5_hardcoded_paths.py` 全绿；`grep -c "from backtest import" tests/test_fix5_hardcoded_paths.py` == 0。

### I-6 `modules/factor_fingerprint/core/health.py`：删除 `volume_data`

- **锚点与改法**（共 5 处）：

| # | 行 | 改前 | 改后 |
|---|---|---|---|
| 1 | L194 | `volume_data: Optional[pd.DataFrame] = None,` | 删除整行 |
| 2 | L211-L212 | docstring `volume_data : pd.DataFrame, optional` + `成交量面板数据，用于流动性计算` | 删除两行 |
| 3 | L306 | `volume_data: Optional[pd.DataFrame] = None,`（`evaluate_health_batch`） | 删除整行 |
| 4 | L319-L320 | 同 #2 的两行 docstring | 删除两行 |
| 5 | L330-L332 | `self.evaluate_health(name, data, returns_data, market_cap_data, volume_data)` | `self.evaluate_health(name, data, returns_data, market_cap_data)` |

- **签名终态**：

```python
    def evaluate_health(self,
                        factor_name: str,
                        factor_data: pd.DataFrame,
                        returns_data: Optional[pd.DataFrame] = None,
                        market_cap_data: Optional[pd.DataFrame] = None,
                        ) -> FactorHealthReport:
```

```python
    def evaluate_health_batch(self,
                              factor_dict: Dict[str, pd.DataFrame],
                              returns_data: Optional[pd.DataFrame] = None,
                              market_cap_data: Optional[pd.DataFrame] = None,
                              ) -> Dict[str, FactorHealthReport]:
```

- **不变**：位置参数前 4 位顺序不变；`volume_data` 原本在函数体内**零消费**（F-5），删除不影响任何数值路径。
- **验证**：T042a-7。

### I-7 `notebooks/demo_v3_3_0.py`：同步调用点

- **锚点**：L95（生成说明注释）、L179-L182（`volume` 生成块）、L508（`volume_data=volume,`）。
- **改动 1** L95：

```python
# 同时生成 forward_returns、industry labels、market_cap、volume 用于后续模块。
```

改为：

```python
# 同时生成 forward_returns、industry labels、market_cap 用于后续模块。
```

- **改动 2** 删除 L179-L182：

```python
volume = pd.DataFrame(
    np.abs(rng.randn(T, N)) * 1e7 + 1e6,
    index=dates, columns=static_factor.columns
)
```

- **改动 3** 删除 L508 `volume_data=volume,`（`evaluate_health` 调用改为 4 参）。
- **数值影响**：`rng`（seed 42）在 L176 `market_cap` 之后才被 `volume` 消费，删除点位于所有 `rng` 消费之后且 L703 起改用 `rng_state` → **demo 输出数值不变**（仅少一个未再使用的局部变量）。
- **验证**：T042a-8（`compile()` 通过 + 两处源码断言）。

### I-8 删除 `tests/test_backtest/verify_fix5_manual.py`

- **操作**：`DeleteFile`（或 `git rm`）。该文件引用已删除的 `data_bridge._FACTOR_TRADING_PATH` / `health_bridge._FINGERPRINT_PATH`，且文件名不匹配 `test_*.py`，本就不被 pytest 收集。
- **验证**：文件不存在；`tests/manual --collect-only` 仍为 104（该文件不在该目录，无连带影响）。

### I-9 新增 `tests/test_p042a_types_config_cleanup.py`

全文见 **§5**。11 个测试（T042a-1~11），不包含 T042a-12（全量回归守护由 Step 9 命令承载）。

### I-10 新增 `spec/p042a-engineering-baseline-types-config/DEGRADATION_INVENTORY.md`

全文见 **§6**。

### I-11 `DECISIONS.md`：ADR-059 + 占用表 + ADR-016 交叉引用

1. **占用表**（L25-L63）末尾行 `| ADR-059 起 | 未占用 | — |` 替换为：

```markdown
| ADR-059 | 仓根 types.py 更名 domain_types.py（消除 stdlib 遮蔽） | v3.14.2, 2026-12-06 |
| ADR-060 起 | 未占用 | — |
```

2. **新增 ADR-059 段**：插入 ADR-058 段结束（L3874 的 `---`）之后、`## 路线图`（L3876）之前，正文见 **§7.4**。
3. **ADR-016 交叉引用**：在 ADR-016 标题（L917）下方首段追加一行：

```markdown
> **P-042a 反转（v3.14.2）**：`types.py` 已更名 `domain_types.py`，遮蔽债关闭；见下文 ADR-059。
```

### I-12 `README.md` / `README.en.md`：目录树

| 文件 | 锚点 | 改前 | 改后 |
|---|---|---|---|
| `README.md` | L1243 | `types.py` | `domain_types.py` |
| `README.en.md` | L871 | `types.py` | `domain_types.py` |

### I-13 `docs/ARCHITECTURE.md`

| 锚点 | 改前语义 | 改后语义 |
|---|---|---|
| L402（§8.3 运行命令注释） | 「从父目录运行以避免 types.py 遮蔽 stdlib」 | 「P-042a 后仓根无 types.py；从父目录运行保留为兼容约定」 |
| L420（§9.1 限制行） | 「types.py 遮蔽 stdlib（接受债）」 | 「已由 P-042a 关闭（更名 domain_types.py）」 |

命令本体不改，仅注释语义同步。

### I-14 `docs/DEV_PROGRESS.md`

- **锚点** L209：条目「不修复（ADR-016 接受债）」→ 追加「；P-042a（v3.14.2）反转并实施：`types.py` → `domain_types.py`」。

### I-15 `.github/workflows/ci.yml` / `tox.ini`：仅注释

| 文件 | 锚点 | 处理 |
|---|---|---|
| `ci.yml` | L138-L140 | 注释改为「P-042a 后仓根无 `types.py`；从父目录运行保留（兼容约定）」；**命令不动** |
| `tox.ini` | L25 / L55-L56 | 注释加「更名后 `changedir` 不再必需，保留兼容」；`changedir={toxinidir}/..` **不动** |

### I-16 版本八锚点（3.14.1 → 3.14.2）

| # | 文件 | 锚点 | 精确替换 |
|---|---|---|---|
| 1 | `pyproject.toml` | L7 | `version = "3.14.2"` |
| 2 | `__init__.py` | L58 | `__version__ = "3.14.2"` |
| 3 | `config_v2.py` | L371 | `version: str = Field(default="3.14.2", description="版本")` |
| 4 | `reporting.py` | L40 | `pipeline_version: str = "3.14.2"` |
| 5 | `tests/test_fix3_version_unification.py` | L35 | `EXPECTED_VERSION = "3.14.2"` |
| 6 | `tests/test_backtest/verify_fix3_manual.py` | L21 | `EXPECTED_VERSION = "3.14.2"` |
| 7 | `README.md` | L44 前 | 新增 v3.14.2 区块（§7.2） |
| 8 | `CHANGELOG.md` | L3 前 | 新增 v3.14.2 条目（§7.3） |

> 锚点 6 为手工脚本（不收集），但其 `EXPECTED_VERSION` 与包版本一致，属一致性锚点（沿用 P-047 白名单口径）。

### I-17 `README.md` 顶部区块 + `CHANGELOG.md`

文本见 **§7.2 / §7.3**。README 新块插入 L44（`### v3.14.1 ...`）之前；CHANGELOG 新条目插入 L3（`## v3.14.1 ...`）之前。

### I-18 跟踪文件内 `types.py` 注释同步（行为不变）

| 文件 | 锚点 | 处理 |
|---|---|---|
| `tests/test_backtest/test_p040_assumption_disclosure.py` | L317 | 注释「types.py 遮蔽」→「P-042a 后已更名」 |
| `tests/unit/test_fix_p0_oster_delta.py` | L17 | 同上 |
| `scripts/verify_runtime_memory.py` | L21 | 同上（bare `import types` 保留，遮蔽前提消失仅注释失真） |
| `tests/test_backtest/test_health_bridge.py` | L404-L405 | docstring 中「该目录 v1.1.0 已移除 `volume_data`，与本仓内部化副本无关」→「P-042a 后本仓内部化副本亦已移除 `volume_data`」（S6-R2 补录，仅注释） |

> `tests/test_fix5_hardcoded_paths.py` L28 已并入 I-5。

### I-19 `docs/research/RESEARCH_V3.8.0_EXECUTION_CAPACITY.md` 死链

- **锚点** L751：相对链接 `../../types.py` → `../../domain_types.py`。

### I-20 `docs/PROGRESS.md`

- L56 P-042 行与 L69 P2 汇总行：状态推进为「P-042a Step 1-5 完成（RESEARCH v1.1 / DESIGN v1.1 / IMPLEMENTATION v1.0 draft），Step 6 待复核；P-042b ①④ pending」。
- 属流程承载，Step 9/10 完成后再更新最终状态。

## 5. 新增测试文件全文

**文件**：`tests/test_p042a_types_config_cleanup.py`

```python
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

运行: python out\\p046_run_tests.py tests/test_p042a_types_config_cleanup.py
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
        """T042a-11: 版本 3.14.2 八锚点"""
        checks = {
            'pyproject.toml': r'version\s*=\s*"3\.14\.2"',
            '__init__.py': r'__version__\s*=\s*"3\.14\.2"',
            'config_v2.py': r'version:\s*str\s*=\s*Field\(default="3\.14\.2"',
            'reporting.py': r'pipeline_version:\s*str\s*=\s*"3\.14\.2"',
            'tests/test_fix3_version_unification.py': r'EXPECTED_VERSION\s*=\s*"3\.14\.2"',
            'tests/test_backtest/verify_fix3_manual.py': r'EXPECTED_VERSION\s*=\s*"3\.14\.2"',
        }
        for rel_path, pattern in checks.items():
            self.assertRegex(_read(rel_path), pattern, f'{rel_path} 未同步到 3.14.2')

        self.assertIn('### v3.14.2', _read('README.md'))
        self.assertIn('## v3.14.2', _read('CHANGELOG.md'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
```

### 5.1 红态推演（未实施时逐项）

| # | 红机制 | 失败点 |
|---|---|---|
| 1 | `types.py` 仍存在 | `assertFalse` 失败 |
| 2 | `domain_types` 不存在 | `ModuleNotFoundError` |
| 3 | `__init__`/`reporting` 为 `.types` | `assertRegex` 失败 + 命中 `.types` |
| 4 | `-S` 下循环 `ImportError` | `returncode != 0` |
| 5 | 三字段存在 | `assertNotIn(model_fields)` 失败 |
| 6 | test_01 为存在断言 + `ORIGINAL_*` + 3 处 `from backtest` | 三条 `assertNotIn` 失败 |
| 7 | 签名含 `volume_data` | `assertNotIn` 失败 |
| 8 | demo 含 `volume_data=`/`volume = pd.DataFrame` | `assertNotIn` 失败 |
| 9 | `verify_fix5_manual.py` 存在 | `assertFalse` 失败 |
| 10 | 清单不存在 | `assertTrue` 失败 |
| 11 | 版本 3.14.1 | 六处 `assertRegex` + README/CHANGELOG 全部失败 |

> 预计红态：**11 failed**（T042a-6 若因 `ORIGINAL_FACTOR_` 未删而失败，属预期）。

## 6. `DEGRADATION_INVENTORY.md` 全文

**文件**：`spec/p042a-engineering-baseline-types-config/DEGRADATION_INVENTORY.md`

```markdown
# 静默降级与过时 manual 台账（P-042a）

> **统计时点**: 2026-12-06 树（P-047 收口后，版本 3.14.1）
> **范围**: `pipelines_v2.py` 全部 `except` 降级点 + `verify_*` 手工脚本
> **机器锚**: `grep -c '^\s*except Exception' pipelines_v2.py` == **11**
> **处置口径**: 本批**不改代码**，仅登记；后续批次按「处置」列执行
> **四选一枚举**: 保留+注释 / 收窄异常 / 删除死分支 / 转 P-042b

## 1. 降级点台账（15 处：11 纯 Exception + 4 非 Exception）

| 序号 | 位置（函数@行） | 异常 | 继续行为 | 下游影响 | 处置 | 证据 |
|---|---|---|---|---|---|---|
| G-01 | `<module>` @ L36 | `ImportError` | `_HAS_MULTIPLE_TESTING = False` | 多重检验跳过（可选依赖） | 保留+注释 | `pipelines_v2.py:36` |
| G-02 | `__init__` @ L1140 | `ImportError` | warning「CUSUM 监测器启用失败」 | 漂移监测缺失（可选依赖） | 保留+注释 | `pipelines_v2.py:1140` |
| G-03 | `_pipeline_version` @ L1168 | `Exception` | `return "unknown"` | 仅事件/日志展示，不参与数值 | 保留+注释 | `pipelines_v2.py:1168` |
| G-04 | `_env_fingerprint` @ L1189 | `AttributeError` | `blas = "unknown"` | 环境指纹字段缺失，仅元数据 | 保留+注释 | `pipelines_v2.py:1189` |
| G-05 | `fit` @ L1234 | `Exception` | 转 `RuntimeError` 重抛 | **非静默**：失败向上传播 | 保留+注释 | `pipelines_v2.py:1234` |
| G-06 | `transform` @ L1378 | `(ValueError, TypeError, RuntimeError)` | warning + `continue` | 单因子失败不阻断批次 | 保留+注释 | `pipelines_v2.py:1378` |
| G-07 | `_classify_diagnostics` @ L1549 | `Exception` | warning + 跳过该因子 evidence | 诊断证据可缺省 | 保留+注释 | `pipelines_v2.py:1549` |
| G-08 | `_fmt_ts` @ L1576 | `Exception` | `return None` | 时间戳格式化降级为空 | 收窄异常 | `pipelines_v2.py:1576` |
| G-09 | `_log_spec` @ L1595 | `Exception` | `_CACHE_VERSION = 'unknown'` | 规格日志缓存版本未知 | 保留+注释 | `pipelines_v2.py:1595` |
| G-10 | `_log_spec` @ L1621 | `Exception` | warning「规格日志写入失败」+ `return None` | 规格日志缺省，不阻断主流程 | 保留+注释 | `pipelines_v2.py:1621` |
| G-11 | `_attach_stage_meta` @ L1952 | `Exception` | `report['s2'] = None` | S2 诊断区块缺省 | 保留+注释 | `pipelines_v2.py:1952` |
| G-12 | `_attach_stage_meta` @ L1974 | `Exception` | `report['s3'] = None` | S3 诊断区块缺省 | 保留+注释 | `pipelines_v2.py:1974` |
| G-13 | `_attach_stage_meta` @ L1991 | `Exception` | `report['s4'] = None` | S4 诊断区块缺省 | 保留+注释 | `pipelines_v2.py:1991` |
| G-14 | `check_granger_causality` @ L2044 | `Exception` | 默认 report（`integration_order=0` 等） | 格兰杰检验降级默认读数 | 保留+注释 | `pipelines_v2.py:2044` |
| G-15 | `log_fingerprint_performance` @ L2134 | `Exception` | warning | 性能日志缺失，不阻断主流程 | 保留+注释 | `pipelines_v2.py:2134` |

**计数口径**：G-03/05/07/08/09/10/11/12/13/14/15 为纯 `except Exception`（11 处）；G-01/02 为 `ImportError`，G-04 为 `AttributeError`，G-06 为元组（4 处非 Exception）。

**历史归因**：S2/S3/S4 三处诊断自 v3.1.0（9ae1047）已存在；L1621 规格日志块源自 v3.4.0（1b5a144）；均非本批新增（RESEARCH F-9 / Step 2 复核）。

## 2. manual/verify 清理子表（22 个不被收集的脚本）

| # | 文件 | 名称模式 | 被收集 | 状态 | 处置 |
|---|---|---|---|---|---|
| 1 | `tests/test_backtest/verify_fix5_manual.py` | `verify_*` | 否 | 引用已删常量（`_FACTOR_TRADING_PATH` / `_FINGERPRINT_PATH`） | **删除（P-042a I-8）** |
| 2 | `tests/test_backtest/verify_fix1_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 3 | `tests/test_backtest/verify_fix2_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 4 | `tests/test_backtest/verify_fix3_manual.py` | `verify_*` | 否 | 版本一致性手工校验（3.14.2 同步） | 保留登记 |
| 5 | `tests/test_backtest/verify_fix4_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 6 | `tests/test_backtest/verify_p0_1_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 7 | `tests/test_backtest/verify_p0_2_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 8 | `tests/test_backtest/verify_p1_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 9 | `tests/test_backtest/verify_p2_1_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 10 | `tests/test_backtest/verify_p2_2_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 11 | `tests/test_backtest/verify_v3_0_0_t4_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 12 | `tests/test_backtest/verify_cached_data_loader.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 13 | `tests/test_backtest/verify_factor_cache.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 14 | `tests/test_factor_fingerprint/verify_v3_0_0_t1_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 15 | `tests/manual/verify_v2_5_0_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 16 | `tests/manual/verify_v2_6_0_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 17 | `tests/manual/verify_v2_6_0_e5_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 18 | `tests/manual/verify_v2_6_0_e6_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 19 | `tests/manual/verify_v2_6_0_e7_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 20 | `tests/manual/verify_v2_6_0_e8_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 21 | `tests/verify_integration_real_data.py` | `verify_*` | 否 | 真实数据集成脚本 | 保留登记 |
| 22 | `tests/verify_objective_function.py` | `verify_*` | 否 | 目标函数手工脚本 | 保留登记 |

**收集基线**：`tests/manual` 目录内 `test_*.py` 被收集 **104** 项（P-042a 前后一致，T042a-9 守护）；上表 22 个 `verify_*` 均不匹配 `test_*.py`，不产生收集项。

## 3. 后续批次建议

- **收窄异常**：G-08（`_fmt_ts`）可收窄为 `(ValueError, TypeError, OverflowError)`；执行前需逐行回读调用面。
- **保留+注释**：其余 14 处维持现状，按本表在源码处补「降级影响」注释（独立批次，避免与 P-042a 零逻辑变更冲突）。
- **P-042b 关联**：`adapters.py` 拆分（④）与 ruff/mypy（①）立项时复核本表是否新增降级点。
```

## 7. 版本与发布文本

### 7.1 版本一致性检查命令

```powershell
python out\p046_run_tests.py tests/test_p042a_types_config_cleanup.py::TestP042aTypesConfigCleanup::test_11_version_3142_eight_anchors
python out\p046_run_tests.py tests/test_fix3_version_unification.py
```

### 7.2 `README.md` 新块（插入 L44 前）

```markdown
### v3.14.2 工程基线收口：types 更名 / 死配置 / 降级清单 (2026.12, 已实施)

> **状态**: 已实施，新增 T042a-1~11（红 11F → 绿 11P）；仓根 `types.py` → `domain_types.py`（消除 stdlib 遮蔽）、删除 `BacktestConfig` 三死配置与 `volume_data` 死参数、降级/过时 manual 清单落档；详见 [CHANGELOG](CHANGELOG.md) v3.14.2
> **文档**: [调研](spec/p042a-engineering-baseline-types-config/RESEARCH.md) / [设计](spec/p042a-engineering-baseline-types-config/DESIGN.md) / [实施](spec/p042a-engineering-baseline-types-config/IMPLEMENTATION.md)
> **版本 / 缓存**: 3.14.2 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: `factor_pipeline.types` → `factor_pipeline.domain_types`（无兼容 shim）；`BacktestConfig` 删除 `factor_trading_path` / `factor_db_path` / `fingerprint_path`（旧键被 pydantic 忽略）；`FactorHealthMonitor.evaluate_health(_batch)` 删除 `volume_data` 参数；新增 [降级台账](spec/p042a-engineering-baseline-types-config/DEGRADATION_INVENTORY.md)（15 处降级点 + 22 个 manual 登记）。
```

### 7.3 `CHANGELOG.md` 新条目（插入 L3 前）

```markdown
## v3.14.2 — 工程基线收口：types 更名 / 死配置 / 降级清单（P-042a）(已实施, 2026-12-06)

### 概览

收口 P-042 拆批后的低风险子批：消除仓根 `types.py` 对 stdlib 的潜伏遮蔽、删除三死配置与 `volume_data` 死参数、把静默降级与过时 manual 落成可审计台账。默认数值路径零变更、零新增依赖，不触碰 adapters/pipelines 逻辑与 CI 命令。

### 公开 API 变更（不兼容，patch 版本需留意）

- **模块更名**：`factor_pipeline.types` → `factor_pipeline.domain_types`；**不保留兼容别名**，外部 `import factor_pipeline.types` 将抛 `ModuleNotFoundError`。
- **配置字段删除**：`BacktestConfig.factor_trading_path` / `factor_db_path` / `fingerprint_path`；旧配置字典中的键被 pydantic 默认 `extra='ignore'` 忽略（构造成功），属性访问抛 `AttributeError`。
- **参数删除**：`FactorHealthMonitor.evaluate_health` / `evaluate_health_batch` 的 `volume_data`；传该关键字将抛 `TypeError`。

### 变更

- **更名（D1）**：`git mv types.py domain_types.py`，`__init__.py` / `reporting.py` 导入同步；仓内无 `.types` 引用（INV-3）。
- **死配置（D3）**：`config_v2.BacktestConfig` 删除三字段；`tests/test_fix5_hardcoded_paths.py` test_01 改写为「缺失 + 旧键忽略 + AttributeError」，3 处顶层 `backtest` 导入统一 `factor_pipeline.*`。
- **死参数（D4 / P-034）**：`health.py` 两签名删除 `volume_data`（docstring + 透传同步）；`notebooks/demo_v3_3_0.py` 删除仅供该参数的 `volume` 生成块与调用实参。
- **manual（D5）**：删除 `tests/test_backtest/verify_fix5_manual.py`（不收集且引用已删常量）；其余 21 个 `verify_*` 登记保留。
- **台账（D6）**：新增 `spec/p042a-engineering-baseline-types-config/DEGRADATION_INVENTORY.md`（G-01~G-15 + manual 子表）。
- **文档（D2）**：README / README.en / ARCHITECTURE / DEV_PROGRESS / ci.yml / tox.ini 注释同步；修复 `docs/research` 相对死链。
- **版本**：3.14.1 → **3.14.2**（patch），八锚点同步。

### 测试与回归

- T042a-1~11：红 11F → 绿 11P（`out/p042a_step9_{red,green}.log`）。
- 全量回归：2472 + 11 = **2483 passed / 36 skipped / 0 failed**（`out/p042a_step9_full.log`）。
```

### 7.4 `DECISIONS.md` ADR-059 正文（插入 `## 路线图` 前）

```markdown
### ADR-059: 仓根 types.py 更名 domain_types.py（消除 stdlib 遮蔽）

- **状态**: 已采纳（v3.14.2, 2026-12-06）
- **背景**: 仓根 `types.py` 与 Python 标准库同名；`sys.path` 含仓根时（如从父目录运行 pytest）会遮蔽 stdlib `types`，在 `python -S` / 清空 `sys.modules` 场景可触发循环 `ImportError`。ADR-016 将其记为「接受债」，靠 CI/tox「从父目录运行」规避。P-042 要求收口。
- **决策**:
  1. `git mv types.py domain_types.py`，文件内容不变（12 个顶层符号）；
  2. `__init__.py` / `reporting.py` 两处导入改为 `.domain_types`；
  3. **不保留** `factor_pipeline.types` 兼容别名（无仓内消费证据，属 E1 推定安全）；
  4. CI/tox 仅注释同步，**命令不变**；`out/p046_run_tests.py` 绕行**废弃为规范入口**（U-9 裁决 2026-12-07，方案 A），测试入口统一 `python -m pytest`。
- **影响**:
  - 正面：`-S` / 嵌入式解释器场景遮蔽风险消除；仓根模块命名语义清晰；
  - 代价：外部 `import factor_pipeline.types` 断裂（patch 版本 + CHANGELOG 明示）；
  - 数值：零运行时数值变化（纯符号级）。
- **替代方案**: `types_.py`（命名不规范，否决）；保留 `types.py` + `sys.modules` 预载守卫（治标不治本，`-S` 仍可触发，否决）。
- **回滚**: `git revert` 本批提交；无数据/缓存迁移。
```

## 8. 执行顺序与验证命令

### 8.1 Step 9 标准流程

```powershell
# ① 仅落测试文件（I-9），跑红
python out\p046_run_tests.py tests/test_p042a_types_config_cleanup.py -q 2>&1 | Tee-Object out\p042a_step9_red.log
# 预期: 11 failed

# ② 执行 I-1 ~ I-19（含 I-10 清单与 I-16/I-17 版本锚点）；I-20 PROGRESS 于绿后收口更新

# ③ 跑绿
python out\p046_run_tests.py tests/test_p042a_types_config_cleanup.py -q 2>&1 | Tee-Object out\p042a_step9_green.log
# 预期: 11 passed
```

### 8.2 定向回归

```powershell
python out\p046_run_tests.py tests/test_fix5_hardcoded_paths.py -q
python out\p046_run_tests.py tests/test_fix3_version_unification.py -q
python out\p046_run_tests.py tests/test_factor_fingerprint -q
python out\p046_run_tests.py tests/test_backtest -q
```

### 8.3 静态复核命令

```powershell
# 更名与导入
git status --short
git grep -n "from \.types import" -- "*.py"
git grep -n "factor_pipeline\.types" -- "*.py"

# 降级计数（应 == 11）
(Select-String -Path pipelines_v2.py -Pattern '^\s*except Exception' -AllMatches).Count

# 签名
python -c "import sys; sys.path.insert(0, '.'); import inspect; sys.path.insert(0, '..'); from factor_pipeline.modules.factor_fingerprint.core.health import FactorHealthMonitor as M; print(list(inspect.signature(M.evaluate_health).parameters))"

# manual 收集数（应 == 104）
python -m pytest tests/manual --collect-only -q
```

### 8.4 全量回归

```powershell
python out\p046_run_tests.py -q 2>&1 | Tee-Object out\p042a_step9_full.log
# 目标: 2483 passed / 36 skipped / 0 failed
```

### 8.5 文件白名单（INV-13 承载）

Step 9 以 `git diff --name-only` 断言**仅**以下文件被修改/删除/新增：

```
__init__.py
reporting.py
config_v2.py
types.py            (删除)
domain_types.py     (新增)
modules/factor_fingerprint/core/health.py
notebooks/demo_v3_3_0.py
tests/test_fix5_hardcoded_paths.py
tests/test_backtest/verify_fix5_manual.py (删除)
tests/test_p042a_types_config_cleanup.py  (新增)
tests/test_fix3_version_unification.py
tests/test_backtest/verify_fix3_manual.py
pyproject.toml
README.md
README.en.md
CHANGELOG.md
DECISIONS.md
docs/ARCHITECTURE.md
docs/DEV_PROGRESS.md
docs/PROGRESS.md
docs/research/RESEARCH_V3.8.0_EXECUTION_CAPACITY.md
.github/workflows/ci.yml
tox.ini
tests/test_backtest/test_p040_assumption_disclosure.py
tests/test_backtest/test_health_bridge.py
tests/unit/test_fix_p0_oster_delta.py
scripts/verify_runtime_memory.py
spec/p042a-engineering-baseline-types-config/*.md
```

## 9. 风险与回滚

| 风险 | 触发条件 | 缓解 / 回滚 |
|---|---|---|
| 外部 `factor_pipeline.types` 断裂 | 下游未同步 | CHANGELOG 明示 + patch 版本；本批无仓内消费证据（E1） |
| 外部传 `volume_data` 断裂 | 下游未同步 | CHANGELOG 明示；生产管道零调用、demo 已同步 |
| 旧配置属性访问失败 | 下游读 `cfg.factor_trading_path` | 构造不报错；CHANGELOG 说明键被忽略 |
| `-S` 守卫跨版本差异 | Python 升级 | 断言 stdlib `SimpleNamespace` + 路径排除仓根；失败信息含 stderr |
| 清单行号漂移 | 后续编辑 `pipelines_v2.py` | 以 grep 计数 == 11 为机器锚；行号标注「2026-12-06 树」 |
| demo 数值漂移 | 误删 `rng` 消费 | 已核实 `volume` 位于 `market_cap`（L176）之后且后续改用 `rng_state`；demo 不纳入数值回归 |
| 全量回归失败 | 环境噪声 / 并发 basetemp | 单进程重跑；沿用 P-047 噪声处置口径 |

**回滚**：`git revert <P-042a 提交>`；无数据/缓存迁移、无依赖变更。

## 10. 低效排除（明确不做）

- 不引入 ruff/mypy、不改 CI/tox 命令与依赖（P-042b ①）；
- 不拆分 `adapters.py`、不改 `pipelines_v2.py` 任何 `except` 行为（P-042b ④ / 后续批次）；
- 不重构 `notebooks/demo_v3_3_0.py` 其余逻辑（仅 I-7 的 3 处）；
- 不迁移其余 21 个 `verify_*` 脚本（仅登记）；
- 不改 `docs/EXECUTION_*` 等历史记录（白名单）；
- 不改 `out/` 下临时脚本（git 忽略，非仓库资产）；
- 不新增 `types.py` 兼容 shim、不新增 `__all__`。

## 11. Step 5 自查

- [x] 逐文件锚点均已回读当前树（行号 + 原文），无凭记忆改写
- [x] I-1~I-20 与 DESIGN §10.3 变更清单 20 项一一对应
- [x] 测试文件 11 例与 DESIGN §12 T042a-1~11 一一对应；红态逐项推演（§5.1）
- [x] 版本八锚点精确到正则/赋值行，不含历史区块误伤
- [x] 降级台账 15 行与 §2 实测计数一致（11 + 4）
- [x] manual 子表 22 项与 Glob 实测一致；`tests/manual` 收集 104 实测
- [x] ADR-059 插入位（ADR-058 段后、`## 路线图` 前）与占用表（L62）已定位
- [x] 约束核对：零新增依赖 / 默认数值路径零变更 / CI 命令不动 / 无 shim

**自查发现（就地修正）**：

| # | 级别 | 发现 | 处理 |
|---|---|---|---|
| SN-1 | P3 | DESIGN T042a-6「无路径默认值字面量 `F:/Coding/...`」与 `test_fix5` test_06 的负例字面量自相矛盾（S4-2 修复引入） | T042a-6 收紧为「无 `ORIGINAL_FACTOR_*` 默认值常量 + 无 `from backtest import` + test_01 缺失断言」；DESIGN §12 对应行同步 |
| SN-2 | P3 | DESIGN §12 全量目标写 2484（把守护项 T042a-12 计入单测） | 修正为 2472 + 11 = **2483** |
| SN-3 | P3 | T042a-4 在部分解释器下 `types` 可能已被预载，红态不稳定 | 探针显式 `sys.modules.pop('types', None)` 后再导入 |
| SN-4 | P3 | T042a-9 的 104 为当前树快照，后续 manual 增删会漂移 | 清单标注统计时点；Step 9 以实测为准并留痕 |

## 12. Step 6 异构复核记录（2026-12-06）

- **复核方式**: 独立只读子代理（RULE-5；子代理返回片段模式，机械项由实施侧逐条 Grep/Read 复验闭环）
- **结论**: **PASS_WITH_FIXES**（0×P1 / 1×P2 / 2×P3，全部就地修复，本文件升 v1.1 verified）
- **问题清单**:
  - **R-1（P2）**：T042a-6 `assertNotIn('ORIGINAL_FACTOR_', src)` 覆盖不到 `ORIGINAL_FINGERPRINT`（`FINGERPRINT` 不含 `FACTOR` 子串）——若实施者漏删该常量，测试仍绿。修复：三个常量逐一断言（`tests/test_fix5_hardcoded_paths.py` L39-L41 三个 `ORIGINAL_*` 均 assertNotIn）。
  - **R-2（P3）**：全仓 `volume_data` 扫描发现第 7 处出现——`tests/test_backtest/test_health_bridge.py` L404-L405 docstring（「该目录 v1.1.0 已移除 `volume_data`，与本仓内部化副本无关」），实施后注释失真。修复：并入 I-18（仅注释，行为不变）；§8.5 白名单同步补该文件。
  - **R-4（P3）**：I-11 中 ADR-016 交叉引用使用中文 slug 锚链接（`#adr-059-仓根-typespy-...`），GitHub 中文标题锚生成不可靠。修复：改为纯文本「见下文 ADR-059」。
- **核验通过项（实测）**：
  - 锚点保真：I-2~I-7、I-11（占用表 L62 / ADR-058 段末 L3874 / `## 路线图` L3876 / ADR-016 L917）、I-12（README L1243 + README.en L871）、I-13（ARCH L402/L420）、I-14（DEV_PROGRESS L209）、I-15（ci L138-140 / tox L25/L55-56，命令本体与注释边界清晰）、I-16 六锚点、I-17（README L44 / CHANGELOG L3）、I-18 三文件（L317/L17/L21）、I-19（RESEARCH L751 死链）——全部与当前树逐字一致
  - 计数：`pipelines_v2.py` 纯 `except Exception` == 11（Select-String 实测）；G-01~G-15 抽验（G-03/G-07/G-08/G-09/G-10 行号·函数名·行为逐字一致）；`tests/manual --collect-only` == 104（实测）
  - 遗漏扫描：`.types` 三模式全仓恰 2 命中（`__init__.py:16` / `reporting.py:13`）；三字段名仅 `config_v2.py` + `test_fix5`；`volume_data` 恰 7 处（health 5 + demo 1 + test_health_bridge 注释 1，R-2 已收口）
  - 测试逻辑：T042a-3 三正则无误伤（`pd.api.types` / stdlib `from types import` / scripts bare `import types` / 测试文件自身 `re.compile` 字符串行均不匹配）；T042a-4 红机制已实测复现（`python -S` 循环 `ImportError`）；T042a-7 签名顺序断言与 I-6 终态一致；T042a-11 六正则与六锚点行逐字匹配
  - 打包：pyproject `packages.find`（where=[".."]，include=["factor_pipeline*"]）——`domain_types.py` 为包内模块，更名不影响收录
- **须 Step 9 实测项**：红 11F → 绿 11P 全程、`tests/manual` 收集 104 在删除后不变、全量 2483/36/0、`git diff --name-only` 白名单比对
- **签字**: _________ 日期: _________
