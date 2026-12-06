# 调研文档：P-042a 工程基线收口（types 更名 / 死配置 / 降级清单）

---

id: p042a-engineering-baseline-types-config-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-06
depends: []
upstream: null
---

> **Feature**: P-042 拆批后的低风险子批——② 顶层 `types.py` 更名（消除 stdlib 遮蔽）、③ 三死配置清理（并入 P-034 `volume_data` 死参数）、⑤ 静默降级与过时 manual 清理清单落档。P-042 的 ① ruff/mypy 进 CI 与 ④ `adapters.py` 拆分解耦为 **P-042b**，不在本批。
> **创建日期**: 2026-12-06
> **状态**: verified（Step 1-2 完成；Step 2 异构复核 **PASS_WITH_FIXES**：2×P1/2×P2/5×P3 就地修复，记录 §10）
> **Spec 步骤**: Step 1-2
> **来源**: [PROGRESS.md](../../docs/PROGRESS.md) P-042 行｜[REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) §3.1 / §3.3 / §4.2｜[P-034 并入裁决](../../docs/PROGRESS.md) P-042 ③

---

## 1. 调研目标

1. **② 遮蔽风险定性**：`types.py` 与 stdlib 同名的真实破坏面是什么？在普通解释器、`python -m`、`python -S` 三种启动方式下分别表现如何？更名成本（引用点）与兼容性影响多大？
2. **③ 死配置与 P-034 可删性**：三字段与 `volume_data` 是否确为生产零消费？删除后对 pydantic 配置加载、测试契约、公开 API 的实际影响是什么？
3. **⑤ 清单口径**：`pipelines_v2.py` 当前静默降级点到底有几处、与评审 R3 的 11 处如何对齐？manual/verify 脚本哪些仍被 pytest 收集、哪些已失效？

## 2. 调研方法

### 2.1 使用的工具

| 工具 | 用途 | 工件 |
|---|---|---|
| `Grep` / `Read` | 逐行回读 types.py / config_v2 / health.py / pipelines_v2 / test_fix5 / verify_fix5_manual / ci.yml / tox.ini / ADR-016 | 本文件 §3 行号引用 |
| 启动方式探针（E1） | 普通解释器 / `python -m` / `python -S` 下 `types` 解析结果 | §7 |
| 收集探针（E1） | `pytest --collect-only tests/manual` 判定 manual 是否进套件 | §7 |
| 消费面扫描 | `factor_trading_path` / `factor_db_path` / `fingerprint_path` / `volume_data` 全仓命中 | §3.2 / §3.3 |

### 2.2 调研范围

| 文件 | 角色 | 关注点 |
|---|---|---|
| [types.py](../../types.py) | 顶层类型系统（145 行） | 12 个导出符号；与 stdlib 同名 |
| [__init__.py](../../__init__.py) L16-L29 | 包导出 | `from .types import (` 唯一批量引用点 |
| [reporting.py](../../reporting.py) L13 | 报告层 | `from .types import StepExecutionRecord, PipelineExecutionSummary` |
| [config_v2.py](../../config_v2.py) L192 / L238-L249 | `BacktestConfig` | 三路径字段；`model_config={"validate_assignment": True}` |
| [test_fix5_hardcoded_paths.py](../../tests/test_fix5_hardcoded_paths.py) L47-L82 / L130 / L215 | 死配置契约测试 | test_01 断言默认值；test_03/06 以顶层 `backtest` 导入 |
| [verify_fix5_manual.py](../../tests/test_backtest/verify_fix5_manual.py) L39-L46 / L101 | 过时 manual | 引用已删除的 `data_bridge._FACTOR_TRADING_PATH` / `health_bridge._FINGERPRINT_PATH` |
| [health.py](../../modules/factor_fingerprint/core/health.py) L189-L195 / L302-L332 | `FactorHealthMonitor` | `volume_data` 参数 + 批量透传 |
| [pipelines_v2.py](../../pipelines_v2.py) L1168~L2134 | 编排层降级点 | 12 处 `except Exception` + 3 处非 Exception |
| [ci.yml](../../.github/workflows/ci.yml) L138 / [tox.ini](../../tox.ini) L25/L55 | CI/tox | `types.py` 遮蔽注释与 changedir 绕行 |
| [DECISIONS.md](../../DECISIONS.md) L917 / L1010 / L1050 | ADR-016 | 技术债记录与「不修复」背景 |
| [DEV_PROGRESS.md](../../docs/DEV_PROGRESS.md) L209 | 存量裁决 | `types.py` 重命名 = 不修复（ADR-016 接受债） |

### 2.3 降级链（不可直读/未执行的处置）

- **不修改生产代码**：Step 1 仅只读 + 解释器探针；删除/更名留 DESIGN/IMPLEMENTATION。
- **不安装新工具**：本批不含 ruff/mypy（P-042b）；不评估 lint 基线。
- **不触碰 `adapters.py`**：④ 拆分属 P-042b。
- **历史文档不追改**：`docs/EXECUTION_V2.5.0.md` / `EXECUTION_V3.3.*` 等历史执行记录中的 `types.py` 说明保留原文，仅更新「现行」文档（README / ARCHITECTURE / DEV_PROGRESS / CI/tox 注释）。
- **行号漂移声明**：评审 §4.2 的 11 处行号（L1162/1228/1372/1546/1565/1591/1922/1944/1961/2014/2104）为 2026-12-04 树位置；本文件全部改用**当前树行号**（§3 F-9），行号漂移由 09ff56a→d669295（P-039/40/41/44 批）累积编辑所致，**无新增静默降级点**（计数同为 11，Step 2 git 取证）。

## 3. 调研发现

### F-1 顶层 `types.py` 与 stdlib 同名，但解析结果取决于解释器启动方式

- `types.py` 位于仓根（145 行，含空行），定义 12 个导出符号（`PipelineStepProtocol`、`StepStats`、`StepExecutionRecord`、`PipelineExecutionSummary`、`NeutralizationSummary`、`ARModelSummary`、`FactorData`、`IndustryData`、`MarketCapData`、`FactorDescriptions`、`StepOutput`、`PipelineOutput`）。
- 普通解释器：启动时 stdlib `types` 已在 `sys.modules`，仓根入路径后 `import types` 仍解析为 `C:\ProgramData\Anaconda3\Lib\types.py`；`importlib.util.find_spec('types')` 同样返回 stdlib。
- `python -S`：`types` 未预载，`sys.path.insert(0, 仓根)` 后 `import types` 命中仓根文件 → `typing` 反向 `from types import WrapperDescriptorType...` 形成**循环导入 ImportError**（E1 实测，§7）。
- `python -m pytest`（cwd=仓根）：`--version` 与**真实测试运行**均正常（E1 实测：`python -m pytest tests/test_p047_runtime_memory.py -q` → 11 passed，exit 0）。
- **结论**：遮蔽为**潜伏风险**而非日常必现故障；触发面是 `-S`/嵌入式/清空 `sys.modules` 的场景。更名可彻底消除，不改变任何运行时语义；更名后可解除 CI/tox「从父目录运行」约束与 `out/p046_run_tests.py` 绕行（是否本批实施见 U-9）。

### F-2 更名引用面极小：仅 2 个包内导入点

- `__init__.py` L16 `from .types import (...)`（12 符号批量导出）。
- `reporting.py` L13 `from .types import StepExecutionRecord, PipelineExecutionSummary`。
- 其余 `from types import ...` 共 4 处，全部是 **stdlib** 用法（`SimpleNamespace`）：`test_demo_notebook.py` L23、`test_p044_alignment.py` L14、`test_p047_runtime_memory.py` L10、`test_tradability_pipeline.py` L7；另有 `scripts/verify_runtime_memory.py` L21 `import types`（注释说明需在路径注入前导入）。
- 无 `factor_pipeline.types` 外部显式导入命中（`Grep factor_pipeline\.types` = 0）。更名后需同步的代码点 = 2 处，文档点见 F-3。

### F-3 文档/CI/tox 对遮蔽债的记录面

| 位置 | 内容 | 处置 |
|---|---|---|
| `ci.yml` L138 | 注释「从父目录运行 pytest 避免 types.py 遮蔽 stdlib (ADR-016 技术债)」 | 更名后注释失真，改注释（命令不动，属 P-042b ① 范畴之外） |
| `tox.ini` L25 / L55 | 同上 | 同步注释 |
| `ARCHITECTURE.md` §8.3 L402 / §9.1 L420 | 「从父目录运行」「长期: 重命名」 | 改为现状（可在仓根运行） |
| `DEV_PROGRESS.md` L209 | 「**不修复**（ADR-016 接受债）」 | 追加「P-042a 反转并实施」 |
| `DECISIONS.md` ADR-016 L1010 / L1050 | 技术债条目 | 新增 ADR-059（或 ADR-016 附注）见 U-8 |
| `README.md` L1243 / `README.en.md` L871 | 目录树 `types.py` | 改 `domain_types.py` |

### F-4 三死配置确为生产零消费，且 pydantic 默认 `extra='ignore'` 使删除向后容忍

- 定义：`BacktestConfig`（class L192）内 L238-L249 三字段，默认 `F:/Coding/...`。
- 消费面：全仓仅 `config_v2.py` 定义 + `test_fix5_hardcoded_paths.py` test_01（L47-L82）断言默认值与可自定义；**生产代码 0 命中**（`Grep factor_trading_path|factor_db_path|fingerprint_path` 仅配置/测试/manual）。
- `model_config = {"validate_assignment": True}`：pydantic v2 默认 `extra='ignore'`，用户旧配置传这三键不会报错（被忽略），仅属性访问消失 → 删除的外部破坏面小于表面。
- 测试契约必须同步：test_01 删除/改写，否则删字段后 `hasattr` 断言必红。

### F-5 P-034 `volume_data` 为纯死参数（零调用方）

- `evaluate_health` L189-L195 接收 `volume_data`，函数体未消费；docstring L211-L212 描述「用于流动性计算」但无实现。
- `evaluate_health_batch` L302-L307 接收并在 L330-L332 位置透传；同样无消费。
- 全仓 `volume_data` 命中仅 health.py 上述 5 处 + `test_health_bridge.py` L405 文档字符串（断言适配器不改签名，与本参数无关）。**生产管道零调用方**；唯一传参调用点为 **`notebooks/demo_v3_3_0.py` L508**（`volume_data=volume`，Step 2 S2-1 实测，P-034 验收② 已列同步要求）。
- 删除为公开 API 变更（内部化模块仍可能被外部调用）：按 P-034 验收需 CHANGELOG 留痕 + patch 版本。

### F-6 过时 manual：`verify_fix5_manual.py` 保证失效

- L39-L46 引用 `data_bridge._FACTOR_TRADING_PATH` / `health_bridge._FINGERPRINT_PATH`；而 `test_fix5_hardcoded_paths.py` test_02 L98-L101 / test_05 L189-L192 明确断言这两个常量**已删除** → manual 一旦执行必 `AttributeError`。
- 文件名为 `verify_*.py`，不匹配 `python_files = ["test_*.py"]`，**不进 pytest 收集**，故长期静默腐化。
- 同目录另有 10 个 `verify_*` 手工脚本（见 F-8 清单），需逐一裁定保留/删除/迁移。

### F-7 测试缺口（本批需补的机械断言）

| 缺口 | 现状 | 影响 |
|---|---|---|
| 无「仓根不存在 `types.py`」断言 | 无任何测试 | 更名后无法防回归 |
| 无 stdlib 解析守卫 | 无 | 遮蔽风险无法机械证明已消除 |
| 无「三字段不存在」断言 | test_01 反向断言其存在 | 删字段即红，需改写而非丢弃覆盖 |
| 无 `volume_data` 移除断言 | 仅 test_health_bridge 断言适配器不改签名 | 死参数删除无红→绿证据 |

### F-8 manual / verify 收集现状（更正评审 §3.2）

- **`tests/manual/test_*_manual.py` 实际会被收集**：`pytest --collect-only tests/manual` = **104 tests collected**（E1 实测），且在全量套件内。评审「manual 不进 pytest 收集」仅对 `verify_*.py` 成立。
- 不收集的脚本（共 22 个）：`tests/manual/verify_v2_5_0_manual.py`、`verify_v2_6_0{,_e5,_e6,_e7,_e8}_manual.py`（6 个）；`tests/test_backtest/verify_*.py` **13 个**（11 个 `*_manual` + `verify_cached_data_loader.py` + `verify_factor_cache.py`，Step 2 S2-4 更正）；`tests/test_factor_fingerprint/verify_v3_0_0_t1_manual.py`（1 个）；`tests/verify_integration_real_data.py`、`tests/verify_objective_function.py`（2 个）。
- 本批 ⑤ 仅要求**清单落档**，不要求全量迁移；重点处置对象是已证伪的 `verify_fix5_manual.py`。

### F-9 `pipelines_v2.py` 静默降级现状（当前树 **11 处**纯 `except Exception` + 4 处非 Exception）

| 行 | 异常 | 继续行为 | 下游影响 |
|---|---|---|---|
| L1168 | `Exception` | `return "unknown"`（仅事件展示） | 无（注释明示不影响拟合） |
| L1234 | `Exception` | 转 `RuntimeError` 重抛 | 阻断（非静默） |
| L1378 | `(ValueError, TypeError, RuntimeError)`（**元组，不计入 11**） | warning + `continue`（跳过该因子变换） | 该因子结果缺失 |
| L1549 | `Exception` | warning + 回退 `batch_classify` | 统计证据降级 |
| L1576 | `Exception` | `return None` | 缓存版本缺失 |
| L1595 | `Exception` | `_CACHE_VERSION='unknown'` | 追溯字段降级 |
| L1621 | `Exception` | warning + `return None`（规格日志） | 治理记录缺失 |
| L1952 | `Exception` | S2 诊断置 None | 内生性报告缺口 |
| L1974 | `Exception` | S3 诊断置 None | 同上 |
| L1991 | `Exception` | S4 诊断置 None | 同上 |
| L2044 | `Exception` | 格兰杰检验回退默认报告 | 诊断缺口 |
| L2134 | `Exception` | warning（指纹性能日志） | 日志缺失 |
| L36 | `ImportError` | 可选依赖降级 | 功能缺失 |
| L1140 | `ImportError` | CUSUM 不可用 → warning | 监测缺失 |
| L1189 | `AttributeError` | 属性缺失分支 | 视上下文 |

> 注（Step 2 S2-2 git 取证后重写）：评审 R3 的 11 处（旧行号）与当前**计数一致（11）**，差异仅为行号漂移（09ff56a→d669295 累积编辑），**无新增静默降级点**；S2/S3/S4 诊断（L1952/1974/1991）自 **v3.1.0（9ae1047）**已存在（`git log -S "S2 内生性诊断失败"`），并非 P-044/P-045 新增；L1621 规格日志块源自 **v3.4.0（1b5a144）**。清单统计范围 = `pipelines_v2.py` 纯 `except Exception`（11）+ 非 Exception 附注（4），避免与全仓 20+ 处混淆。

### F-10 附带发现：`test_fix5_hardcoded_paths.py` 混用模块身份

- 同一文件内 `from factor_pipeline.config_v2 import BacktestConfig`（L55）与 `from backtest import data_bridge`（L130/L215）并存；测试同时把仓根与父目录插入 `sys.path`，存在 `backtest` 与 `factor_pipeline.backtest` 双模块实例风险。
- 本批改写 test_01 时统一为 `factor_pipeline.*` 身份（低风险，避免双实例状态）。

## 4. 方案对比

### 4.1 ② `types.py` 更名

| 方案 | 做法 | 成本 | 风险 | 结论 |
|---|---|---|---|---|
| **A: `domain_types.py`** ✅ | 重命名 + 2 处导入 + 文档/注释 | 极低（2 代码点） | 外部若 `import factor_pipeline.types` 会断（无仓内证据） | **采纳**（评审原建议） |
| B: `types_.py` | 同上 | 极低 | 命名不规范，易误读 | 否 |
| C: 保留 + 导入守卫（sys.modules 预载） | 不更名 | 低 | 治标不治本，`-S` 仍可能触发 | 否 |

### 4.2 ③ 三死配置

| 方案 | 做法 | 风险 | 结论 |
|---|---|---|---|
| **A: 删除字段 + 改写 test_01** ✅ | 删 L238-L249；test_01 改为「字段不存在」防回归 | 外部旧配置键被 pydantic ignore，属性访问断 | **采纳** |
| B: 保留 + `deprecated` 标记 | 不删 | 死配置继续误导 | 否 |
| C: 仅删测试、保留字段 | 最小改动 | 死配置留存，违反验收 | 否 |

### 4.3 P-034 `volume_data`

| 方案 | 做法 | 风险 | 结论 |
|---|---|---|---|
| **A: 删除参数/文档/透传** ✅ | 3 处签名与注释 + L331 调用改 4 参 + **同步 `notebooks/demo_v3_3_0.py` L508 调用点**（去实参） | 外部传 `volume_data=` 将 TypeError | **采纳**（P-034 既定裁决） |
| B: 保留 + DeprecationWarning | 兼容期 | 长期负债、无调用方仍要维护 | 否 |

### 4.4 过时 manual

| 方案 | 做法 | 风险 | 结论 |
|---|---|---|---|
| **A: 删除 `verify_fix5_manual.py`** ✅ | 文件已证伪且不收集；能力由 pytest test_02/05/06 覆盖 | 失去「手工演示」入口 | **采纳** |
| B: 重写为现行架构 | 与 pytest 断言重复 | 维护双份 | 否 |

### 4.5 ⑤ 清单落点

| 方案 | 做法 | 结论 |
|---|---|---|
| **A: spec 内 `DEGRADATION_INVENTORY.md`** ✅ | 与本批 CHECKLIST 同目录，随批次归档；条目含位置/异常/继续行为/下游影响/处置 | **采纳**（倾向） |
| B: `docs/DEGRADATION_INVENTORY.md` 长期文档 | 跨批维护成本高，易过期 | 备选 |

## 5. 未决项（U）

- **U-1 更名目标名**
  - **判据**：全仓无同名冲突，`from factor_pipeline.<新名> import` 可用，README/ARCHITECTURE 一致。
  - **触发条件**：DESIGN 定名时（Step 3）。
  - **当前倾向**：`domain_types.py`（评审 §3.3 原建议）。
  - **证据等级**：E1（引用面已实测）。

- **U-2 是否保留 `factor_pipeline.types` 兼容别名**
  - **判据**：若选择保留，需有仓内/外部消费证据；否则删除。
  - **触发条件**：Step 3 设计裁决。
  - **当前倾向**：不保留（零仓内消费；patch + CHANGELOG 明示）。
  - **证据等级**：E1（`Grep factor_pipeline\.types` = 0）。

- **U-3 死配置删除后的测试形态**
  - **判据**：test_fix5 仍覆盖「源码不含硬编码路径」等有效断言，且新增「三字段不存在」断言。
  - **触发条件**：Step 3。
  - **当前倾向**：test_01 改写为缺失断言；test_02~06 保留（模块身份统一为 `factor_pipeline.*`）。
  - **证据等级**：E1。

- **U-4 `volume_data` 删除的版本位**
  - **判据**：CHANGELOG 明确「移除可选参数」；版本锚点一致。
  - **触发条件**：Step 3。
  - **当前倾向**：patch **3.14.2**（P-034 验收已写「版本 patch」）。
  - **证据等级**：E1。

- **U-5 `verify_fix5_manual.py` 处置**
  - **判据**：删除后全量回归无收集变化；清单记录删除理由与覆盖替代。
  - **触发条件**：Step 3。
  - **当前倾向**：删除（方案 A）。
  - **证据等级**：E1（不收集 + 引用已删常量）。

- **U-6 降级清单落点与粒度**
  - **判据**：清单与 `pipelines_v2.py` 当前 `except Exception` 集合一一对应；含 manual 清理子表。
  - **触发条件**：Step 3。
  - **当前倾向**：spec 内 `DEGRADATION_INVENTORY.md`（方案 A），15 行逐条处置。
  - **证据等级**：E1。

- **U-7 版本位**
  - **判据**：八锚点 + README + CHANGELOG 全为 3.14.2；默认数值路径零变更。
  - **触发条件**：Step 3。
  - **当前倾向**：**3.14.2 patch**（无默认行为变化，仅符号更名/删除）。
  - **证据等级**：E1。

- **U-8 ADR 记录方式**
  - **判据**：ARCHITECTURE/DEV_PROGRESS/ADR 三处口径一致，不产生「既不修复又已修复」的矛盾。
  - **触发条件**：Step 3。
  - **当前倾向**：新增 **ADR-059**（记录反转 ADR-016 技术债接受 + 更名决策；Step 2 实测 `ADR-059` 编号未被占用，DECISIONS L62），DEV_PROGRESS L209 追加反转说明。
  - **证据等级**：E2（流程惯例推断）。

- **U-9 是否废弃 `out/p046_run_tests.py` 绕行（Step 2 新增）**
  - **判据**：`python -m pytest` 真实测试运行实测可用（E1-4：11 passed）；DECISIONS L1050「`-m` 破坏 bootstrap」在本树未复现；CI/tox 注释同步改写。
  - **触发条件**：Step 3 裁决；实施属 P-042b/CI 批次更稳妥（涉及 CI 工作流命令变更）。
  - **当前倾向**：本批**不默认废弃**绕行（避免测试入口变更扩散）；在 P-042b ① CI 收口中一并裁决。
  - **证据等级**：E1。
  - **裁决（2026-12-07）**：**废弃为规范入口（方案 A）**——文档一律改用 `python -m pytest`；`out/` 文件可留可删（不入库）；CI/tox 命令不动；历史 spec 日志命令保留原文并加「U-9 已废弃」注记。依据 [U9_WORKAROUND_DECISION.md](./U9_WORKAROUND_DECISION.md)（v1.1 accepted）。

## 6. T042a 测试矩阵（草案，DESIGN 细化）

| # | 断言 | 红/守护 | 失败机制（未实施时） |
|---|---|---|---|
| T042a-1 | 仓根不存在 `types.py`，存在 `domain_types.py` | 红 | 当前 `Path('types.py').exists()` 为真 |
| T042a-2 | `from factor_pipeline.domain_types import` 12 符号全部可用 | 红 | ModuleNotFoundError |
| T042a-3 | `__init__.py` / `reporting.py` 源码含 `.domain_types` 且不含 `.types` | 红 | 当前为 `.types` |
| T042a-4 | `python -S` 子进程 + 仓根入路径 → `types.__file__` 为 stdlib | 红 | 当前循环 ImportError（E1） |
| T042a-5 | `BacktestConfig.model_fields` 不含三键；构造含旧键不报错（extra ignore） | 红 | 当前字段存在 |
| T042a-6 | test_fix5 改写后全文件通过（test_02~06 保留） | 守护 | 改写遗漏会红 |
| T042a-7 | `evaluate_health` / `evaluate_health_batch` 签名无 `volume_data`；传该 kw → TypeError | 红 | 当前签名含该参数 |
| T042a-8 | `DEGRADATION_INVENTORY.md` 存在且锚定当前树：`^\s*except Exception` grep 计数 = **11**（函数名锚，不用裸行号——Step 2 S2-8 更正） | 红 | 文件不存在或计数不符 |
| T042a-9 | 版本 3.14.2 八锚点 + CHANGELOG/README | 红 | 当前 3.14.1 |
| T042a-10 | 全量回归 0 新增失败 | 守护 | Step 9 |
| T042a-11 | `notebooks/demo_v3_3_0.py` 不再含 `volume_data=` 实参（Step 2 S2-9 新增） | 红 | L508 仍传参 |
| T042a-12 | 删除 `verify_fix5_manual.py` 前后全量收集数不变（该文件本就不收集）、`tests/manual --collect-only` 保持 104（Step 2 S2-9 新增） | 守护 | 清理误伤被收集文件 |

## 7. E1 探针（已执行，2026-12-06）

| # | 命令 | 读数 | 结论 |
|---|---|---|---|
| E1-1 | `python -c "import sys; print('types' in sys.modules); import types; print(types.__file__)"`（cwd=仓根） | `True` / `C:\ProgramData\Anaconda3\Lib\types.py` | 普通解释器预载 stdlib，遮蔽不生效 |
| E1-2 | `python -c "import sys, importlib.util as u; sys.path.insert(0, r'f:\Coding\factor_pipeline'); print(u.find_spec('types').origin)"` | stdlib 路径 | `find_spec` 同样返回 stdlib；`-S` 下 `types` 不预载（实测 `'types' in sys.modules` = False） |
| E1-3 | `python -S -c "sys.path.insert(0, r'f:\Coding\factor_pipeline'); import types; print(types.__file__)"` | `ImportError: cannot import name 'WrapperDescriptorType' from partially initialized module 'types'`（指向 `f:\Coding\factor_pipeline\types.py`） | **遮蔽可复现**：`-S` 下循环导入 |
| E1-4 | `python -m pytest --version` 与 `python -m pytest tests/test_p047_runtime_memory.py -q`（均 cwd=仓根） | `pytest 8.3.4`；**11 passed, exit 0**（Step 2 S2-5 升级证据） | `python -m` 日常场景未破坏（含真实测试运行；ADR/DECISIONS L1050「`-m` 破坏 bootstrap」在本树未复现） |
| E1-5 | `python out/p046_run_tests.py tests/manual --collect-only -q` | **104 tests collected** | 更正评审「manual 不进收集」口径 |
| E1-6 | `Grep factor_trading_path\|factor_db_path\|fingerprint_path`（生产 .py） | 0 命中（仅 config_v2 定义 + test_fix5；manual 引用的是大写常量，小写字段名零命中——Step 2 S2-7 更正） | 死配置坐实 |
| E1-7 | `Grep volume_data` | health.py 5 处 + test_health_bridge L405 文档串 + **demo_v3_3_0.py L508 调用点**（Step 2 S2-1 更正） | 死参数坐实、生产管道零调用方 |

## 8. 风险与降级

| 风险 | 影响 | 缓解 |
|---|---|---|
| 外部消费者 `import factor_pipeline.types` | 断（AttributeError/ModuleNotFoundError） | patch + CHANGELOG 明示；内部化包无公开契约证据（U-2） |
| 外部调用 `evaluate_health(..., volume_data=...)` | TypeError | CHANGELOG 明示移除；仓内零调用（F-5） |
| 删除三字段导致用户配置失效 | 属性访问断（构造不报错） | CHANGELOG 明示；test_01 改写为缺失断言 |
| `-S` 守卫测试跨 Python 版本不稳定 | 误报 | 断言 `types.__file__` 不含仓根；失败信息打印 stderr |
| 文档历史记录与现状冲突 | 读者困惑 | 仅改现行文档；历史 EXECUTION_* 保留原文 |
| 清单与代码漂移 | 清单过期 | 清单标注「统计时点 + grep 命令」，Step 9 复核 |

## 9. 来源引用

- [PROGRESS.md](../../docs/PROGRESS.md) P-042 行（拆批裁决）
- [REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) §3.1（死配置）/ §3.2（CI）/ §3.3（types.py）/ §4.2（静默降级）/ §6 R3/R9/R14
- [DECISIONS.md](../../DECISIONS.md) ADR-016（L917）/ L1010 / L1050
- [DEV_PROGRESS.md](../../docs/DEV_PROGRESS.md) L209（不修复裁决）
- [ARCHITECTURE.md](../../docs/ARCHITECTURE.md) §8.3 L402 / §9.1 L420
- [ci.yml](../../.github/workflows/ci.yml) L138；[tox.ini](../../tox.ini) L25 / L55
- 代码：`types.py`、`__init__.py` L16、`reporting.py` L13、`config_v2.py` L192/L238-L249、`health.py` L189-L332、`pipelines_v2.py` L36~L2134、`test_fix5_hardcoded_paths.py`、`verify_fix5_manual.py`

## 10. Step 2 异构复核记录（2026-12-06）

- **执行口径**：独立只读子代理（fresh context；Grep/Read/python 探针/git log，未修改任何文件）；实施侧对 P1 逐条复验后就地修复。
- **结论**：**PASS_WITH_FIXES**（2×P1 / 2×P2 / 5×P3，全部就地修复，本文件升 v1.1 verified）。
- **P1 修复**：
  - **S2-1**：F-5/E1-7「零调用方传入」不成立——`notebooks/demo_v3_3_0.py:508` 实际传 `volume_data=volume`（实施侧 `Select-String` 复验命中，且 P-034 验收② 原文已列该调用点同步要求）。修复：F-5 改「生产管道零调用、demo 1 处」；§4.3 方案 A 补 demo 调用点同步；新增 T042a-11。
  - **S2-2**：F-9 计数与归因双错——纯 `except Exception` = **11 处**（`Select-String` 复验：1168/1234/1549/1576/1595/1621/1952/1974/1991/2044/2134）；L1378 为元组，非 Exception 共 **4 处**；S2/S3/S4 诊断自 **v3.1.0（9ae1047）**已存在（`git log -S "S2 内生性诊断失败"`），并非 P-044/P-045 新增；与评审 R3 计数同为 11，差异仅行号漂移（09ff56a→d669295 累积编辑），无新增静默降级点。复核员建议中「净新增 L1621」经实施侧 `git log -S` 再证伪：该块源自 **v3.4.0（1b5a144）**。F-9 标题/表/注已重写。
- **P2 修复**：
  - **S2-3**：`types.py` 实测 **145 行（含空行，ast 末行号佐证）**；117 为非空行数（Measure-Object 口径），两处已改。
  - **S2-4**：verify 清单遗漏 3 个脚本——`tests/test_backtest/verify_*.py` 实为 **13 个**（11 个 `*_manual` + `verify_cached_data_loader.py` + `verify_factor_cache.py`），另有 `tests/test_factor_fingerprint/verify_v3_0_0_t1_manual.py`；F-8 已补齐（不收集合计 22 个）。
- **P3 修复**：
  - **S2-5**：E1-4 升级为真实测试运行证据（`python -m pytest tests/test_p047_runtime_memory.py -q` → 11 passed，exit 0）。
  - **S2-6**：E1-2 命令补 `import importlib.util`；补注 `-S` 下 `types` 不预载（False）。
  - **S2-7**：E1-6 括注改「仅 config_v2 定义 + test_fix5」（小写字段名在 manual 零命中）。
  - **S2-8**：T042a-8 改 grep 计数锚（==11）+ 函数名锚，弃裸行号。
  - **S2-9**：新增 T042a-11（demo 调用点）与 T042a-12（收集数守卫 104）。
- **新增 U-9**：是否废弃 `out/p046_run_tests.py` 绕行——E1-4 升级证据表明 `python -m` 实测可用（DECISIONS L1050 主张在本树未复现）；当前倾向本批不默认废弃，留 P-042b ① CI 收口裁决。
- **复验成立项**：F-1~F-4、F-6、F-10、全部文档锚点（README L1243/README.en L871/ARCH L402+L420/DEV_PROGRESS L209/ci.yml L138/tox.ini L25+55/DECISIONS L917+1010+1050）、pydantic `extra` 默认行为实测（未知键构造成功且属性 ABSENT）、`tests/manual` 收集 104、U-4 版本口径（P-034 验收原文「CHANGELOG + patch」）、U-8 ADR-059 未占用（DECISIONS L62）。
- **残留风险**：无阻塞项；T042a 矩阵最终形态在 Step 3 DESIGN 定稿。
