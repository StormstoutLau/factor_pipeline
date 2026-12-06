# 设计文档：P-042a 工程基线收口（types 更名 / 死配置 / 降级清单）

---

id: p042a-engineering-baseline-types-config-DESIGN
type: design
version: 1.2
status: verified
date: 2026-12-06
depends: [p042a-engineering-baseline-types-config-RESEARCH]
upstream: null
---

> **Feature**: P-042 拆批后的低风险子批——② `types.py` → `domain_types.py` 更名、③ 三死配置删除（并入 P-034 `volume_data` 死参数）、⑤ 静默降级与过时 manual 清理清单落档。① ruff/mypy 进 CI 与 ④ adapters 拆分属 **P-042b**，不在本批。
> **创建日期**: 2026-12-06
> **状态**: verified（Step 3-4 完成；Step 4 异构复核 **PASS_WITH_FIXES**：0×P1/3×P2/6×P3 就地修复，记录 §9.5；v1.2 为 Step 5 实施侧回填，见 §9.6）
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified：2×P1/2×P2/5×P3 已修）

---

## 1. 设计目标

以**纯符号/配置/文档级**改动，一次性关闭三条工程债：消除仓根 `types.py` 对 stdlib 的潜伏遮蔽、删除三死配置与 `volume_data` 死参数、把 `pipelines_v2.py` 的静默降级与过时 manual 变成可审计清单。**默认数值路径零变更、零新增依赖、不触碰 adapters/pipelines 逻辑与 CI 命令。**

## 2. 设计依据

### 2.1 调研结论 → 设计决策

| 调研发现 | 设计决策 | 引用 |
|---|---|---|
| F-1/F-2：遮蔽仅在 `-S`/清空 `sys.modules` 下可复现；包内引用仅 2 处 | **D1** 更名 `domain_types.py`，更新 2 处导入，**不保留兼容 shim** | RESEARCH §3 F-1/F-2 |
| F-3：CI/tox/ARCH/DEV_PROGRESS/README 均有遮蔽债记录 | **D2** 同步现行文档与注释；历史 EXECUTION_* 白名单不改 | RESEARCH §3 F-3 |
| F-4：三字段生产零消费，pydantic `extra` 默认 ignore | **D3** 删除三字段；test_01 改写为「缺失 + 旧键容忍」断言 | RESEARCH §3 F-4 |
| F-5：`volume_data` 生产管道零调用，demo L508 传参 | **D4** 删除两函数参数/文档/透传；同步 demo 调用点（含删除仅供该参数的 `volume` 生成块） | RESEARCH §3 F-5 |
| F-6/F-8：`verify_fix5_manual.py` 引用已删常量；manual 的 `test_*` 实际被收集 104 项 | **D5** 删除该 manual；其余 manual 保留；落盘清理清单 | RESEARCH §3 F-6/F-8 |
| F-9：`pipelines_v2.py` 11 处纯 `except Exception` + 4 处非 Exception | **D6** 新建 `DEGRADATION_INVENTORY.md`（15 行 + 机器锚），不改代码 | RESEARCH §3 F-9 |
| F-7：四类缺口无机械断言 | **D7** 新增 `tests/test_p042a_types_config_cleanup.py`（T042a-1~12） | RESEARCH §3 F-7 |
| U-4/U-7：公开 API 删除且无默认行为变化 | **D8** 版本 **3.14.2 patch**，八锚点 + CHANGELOG 留痕 | RESEARCH §5 |
| U-9：`python -m` 实测可用，但改测试入口涉 CI | **D9** 本批**不废弃** `out/p046_run_tests.py` 绕行，留 P-042b ① 裁决（**2026-12-07 补裁：方案 A 废弃为规范入口**，CI/tox 命令不动，见 [U9 简报](./U9_WORKAROUND_DECISION.md)） | RESEARCH §5 U-9 |

### 2.2 相关 ADR

| ADR | 决策 | 对本设计的影响 |
|---|---|---|
| [ADR-016](../../DECISIONS.md#L917) | 技术债清理（子包化 / importlib hack / test_parallel flaky）；`types.py` 遮蔽作为**接受债**记录 | 本批**反转**该债的处置方式 |
| **ADR-059（新增）** | `types.py` → `domain_types.py`；不保留 `factor_pipeline.types` 别名；CI/tox「从父目录运行」注释解除 | 记录反转理由、影响与回滚（见 §10.3） |
| [ADR-0001](../../DECISIONS.md) | 无证据归因是教训 | 本设计不引入任何未取证断言；F-5 调用点、F-9 计数均经 Step 2 实测 |

### 2.3 职责边界

**职责内**：命名空间更名、死配置/死参数删除、测试与文档同步、降级清单落档、版本 patch。

**职责外**（明确不做）：
- 不引入 ruff/mypy、不改 CI/tox 命令与依赖（P-042b ①）；
- 不拆分 `adapters.py`、不改 `pipelines_v2.py` 任何 `except` 行为（P-042b ④ / 后续批次）；
- 不重构 `notebooks/demo_v3_3_0.py` 其余逻辑（仅删该调用点相关 2 处）；
- 不迁移 `verify_*` 手工脚本为自动化（仅登记清单）；
- 不改 `out/` 下脚本（git 忽略，非仓库资产）。

## 3. 架构设计

### 3.1 落点总览

| 债项 | 落点 | 改动类型 |
|---|---|---|
| ② 遮蔽 | `types.py` → `domain_types.py`；`__init__.py` L16；`reporting.py` L13 | 文件更名 + 2 处导入 |
| ③ 死配置 | `config_v2.py` L237-L249；`tests/test_fix5_hardcoded_paths.py` test_01 + 导入身份 | 删字段 + 测试改写 |
| ③ P-034 | `modules/factor_fingerprint/core/health.py` L194/L211-212/L306/L319-320/L330-332；`notebooks/demo_v3_3_0.py` L179-182/L508 | 删参数/文档/透传/调用点 |
| ⑤ manual | 删除 `tests/test_backtest/verify_fix5_manual.py` | 文件删除 |
| ⑤ 清单 | 新建 `spec/p042a-.../DEGRADATION_INVENTORY.md` | 文档 |
| 可审计性 | 新增 `tests/test_p042a_types_config_cleanup.py`；版本 3.14.2 | 测试 + 版本 |

### 3.2 模块划分

| 模块 | 职责 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|
| `domain_types`（更名后） | 类型系统单一真相源 | — | 12 个符号 | stdlib typing/dataclasses |
| `factor_pipeline/__init__` | 包级再导出 | `domain_types` | 12 个公共名 | `domain_types` |
| `reporting` | 执行报告模型 | `domain_types` | 报告 dataclass | `domain_types` |
| `config_v2.BacktestConfig` | 回测配置 | 用户 kwargs | 配置对象（无路径字段） | pydantic |
| `FactorHealthMonitor` | 五维健康度 | 因子/收益/市值面板 | `FactorHealthReport` | pandas/numpy |
| `test_p042a_types_config_cleanup` | 本批不变式守卫 | 仓内文件/子进程 | 12 项断言 | pytest/stdlib |
| `DEGRADATION_INVENTORY.md` | 降级与 manual 台账 | grep/源码 | 15+ 行台账 | — |

### 3.3 数据流

无运行时数据流变化。唯一影响：`evaluate_health` 的参数元数由 5 降为 4（位置参数前四位不变），demo 调用方同步；`BacktestConfig` 的字段集合缩小，旧配置字典中的三个键被 pydantic 忽略。

### 3.4 控制流

无控制流变化。更名后 import 解析顺序变化：`sys.path` 含仓根时，`import types` 不再命中仓内文件（`-S` 场景下的循环导入消失）。

## 4. 接口定义

### 4.1 `domain_types` 导出（D1）

```python
# __init__.py L16（改）
from .domain_types import (
    PipelineStepProtocol, StepStats, StepExecutionRecord,
    PipelineExecutionSummary, NeutralizationSummary, ARModelSummary,
    FactorData, IndustryData, MarketCapData, FactorDescriptions,
    StepOutput, PipelineOutput,
)

# reporting.py L13（改）
from .domain_types import StepExecutionRecord, PipelineExecutionSummary
```

- 文件内容不变（仅改名），**不新增 `__all__`**、不保留 `types.py` 兼容别名。
- 包级再导出名集合与身份不变：`factor_pipeline.X is factor_pipeline.domain_types.X`。

### 4.2 `BacktestConfig`（D3）

```python
class BacktestConfig(BaseModel):
    ...
    enable_health_check: bool = Field(default=True, description="启用健康度评估")

    # P-042a：删除三死配置（factor_trading_path / factor_db_path / fingerprint_path）
    # 子包化（P-031/TD-1.4）后路径不再由配置注入

    model_config = {"validate_assignment": True}
```

语义：
- `model_fields` 不含三键；
- `BacktestConfig(factor_trading_path="x")` **不抛错**（pydantic v2 默认 `extra='ignore'`），但 `config.factor_trading_path` 抛 `AttributeError`；
- 不新增 `extra="forbid"`（避免放大外部破坏面）。

### 4.3 `FactorHealthMonitor`（D4）

```python
def evaluate_health(
    self,
    factor_name: str,
    factor_data: pd.DataFrame,
    returns_data: Optional[pd.DataFrame] = None,
    market_cap_data: Optional[pd.DataFrame] = None,
) -> FactorHealthReport: ...

def evaluate_health_batch(
    self,
    factor_dict: Dict[str, pd.DataFrame],
    returns_data: Optional[pd.DataFrame] = None,
    market_cap_data: Optional[pd.DataFrame] = None,
) -> Dict[str, FactorHealthReport]:
    ...
    results[name] = self.evaluate_health(
        name, data, returns_data, market_cap_data
    )
```

- 同步删除两处 docstring 的 `volume_data` 参数说明（L211-212 / L319-320）。
- 调用点：`notebooks/demo_v3_3_0.py` 删除 `volume_data=volume,`（L508）与仅供该参数的 `volume = pd.DataFrame(...)` 块（L179-182）。

### 4.4 降级清单 schema（D6）

`DEGRADATION_INVENTORY.md` 表列：

| 列 | 含义 |
|---|---|
| 序号 | G-01…G-15 |
| 位置 | `pipelines_v2.py` 函数名 + 行号（行号注明「2026-12-06 树」） |
| 异常 | `Exception` / `ImportError` / `AttributeError` / 元组 |
| 继续行为 | `continue` / `return None` / 默认值 / `raise` 转换 |
| 下游影响 | 对回测结果可解释性的影响 |
| 处置 | 保留+注释 / 收窄异常 / 删除死分支 / 转 P-042b |
| 证据 | 源码行 + grep 命令 |

附「manual/verify 清理子表」：文件、是否被收集、状态、处置。

## 5. 替代方案

### 5.1 ② 更名

- **方案 A（采纳）**：`domain_types.py`，删旧文件、无 shim。
  - 优点：命名语义清晰、彻底消除遮蔽；缺点：外部 `factor_pipeline.types` 断（无仓内证据）。
- 方案 B（否决）：`types_.py`——命名不规范、易误读。
- 方案 C（否决）：保留 `types.py` + `sys.modules` 预载守卫——治标不治本，`-S` 场景仍可触发。

### 5.2 ③ 死配置

- **方案 A（采纳）**：删除字段 + test_01 改写为「缺失 + 旧键忽略」。
  - 优点：消除误导、pydantic 容忍旧键、破坏面可控。
- 方案 B（否决）：保留 + deprecated 标记——死配置继续存在，违反验收。
- 方案 C（否决）：仅删测试保留字段——不满足「删除/改写」要求。

### 5.3 P-034 `volume_data`

- **方案 A（采纳）**：删除参数/文档/透传/demo 调用点（同步上游 v1.1.0）。
- 方案 B（否决）：保留 + DeprecationWarning——无调用方仍需维护，长期负债。

### 5.4 manual

- **方案 A（采纳）**：删除 `verify_fix5_manual.py`（已证伪且不收集；能力由 test_02/05/06 覆盖）。
- 方案 B（否决）：重写为现行架构——与 pytest 断言重复，维护双份。

### 5.5 清单落点

- **方案 A（采纳）**：spec 内 `DEGRADATION_INVENTORY.md`，随批次归档、CHECKLIST 引用。
- 方案 B（否决）：`docs/` 长期文档——跨批维护成本高、易过期。

## 6. 数据结构

### 6.1 清单行（文档内，非代码结构）

| 字段 | 类型 | 约束 |
|---|---|---|
| id | `G-01`…`G-15` | 唯一、连续 |
| anchor | str | `函数名@L行` |
| exc | str | 与源码一致 |
| behavior | str | 与源码一致 |
| impact | str | 一句话 |
| disposition | str | 四选一枚举 |

## 7. 错误处理

| 错误场景 | 处理方式 | 用户可见信息 |
|---|---|---|
| 外部 `import factor_pipeline.types` | 不提供兼容 shim；`ModuleNotFoundError` | CHANGELOG v3.14.2 明示更名与迁移方式 |
| 外部 `evaluate_health(..., volume_data=...)` | `TypeError` | CHANGELOG 明示参数字段移除 |
| 旧配置字典含三键 | pydantic `ignore`，构造成功 | CHANGELOG 说明「键被忽略」 |
| `-S`/清空 `sys.modules` 的 `import types` | 解析到 stdlib | 无（风险消除） |
| 清单与代码漂移 | Step 9 grep 复核（==11） | 清单标注统计时点与命令 |

## 8. 不变式（Invariants）

1. **INV-1** 仓根不存在 `types.py`；存在 `domain_types.py`（12 个顶层符号，无 `__all__` 变化）。
2. **INV-2** 包级导出身份不变：`factor_pipeline.X is factor_pipeline.domain_types.X`（12 个符号逐一）。
3. **INV-3** 仓内不再有 `from .types import` / `from ..types import` / `factor_pipeline.types` 引用（历史文档白名单除外；**正则仅限 import 语句三模式**，显式排除 `pd.api.types`、stdlib `from types import ...` 与 scripts 白名单的 bare `import types`——Step 4 S4-1 口径收紧）。
4. **INV-4** `-S` 子进程 + 仓根入路径：`import types` 得 stdlib，无循环 `ImportError`。
5. **INV-5** `BacktestConfig.model_fields` 不含三键；含旧键构造成功；属性访问抛 `AttributeError`。
6. **INV-6** `tests/test_fix5_hardcoded_paths.py` 全绿，且不再使用顶层 `backtest` 导入（统一 `factor_pipeline.*`）。
7. **INV-7** `evaluate_health` / `evaluate_health_batch` 签名不含 `volume_data`；位置参数前 4 位顺序不变。
8. **INV-8** `notebooks/demo_v3_3_0.py` 不含 `volume_data=` 与 `volume = pd.DataFrame`；文件可 `py_compile`。
9. **INV-9** 删除 `verify_fix5_manual.py`（本就不被收集）不产生连带收集变化：`tests/manual --collect-only` 仍为 104。
10. **INV-10** `DEGRADATION_INVENTORY.md` 覆盖 11 处纯 `except Exception` + 4 处非 Exception；`grep -c '^\s*except Exception' pipelines_v2.py` == 11。
11. **INV-11** 版本 3.14.2 在六代码锚点 + README 区块 + CHANGELOG 一致。
12. **INV-12** 默认数值路径零变更：不修改 `adapters.py` / `pipelines_v2.py` 逻辑 / `backtest/engine.py` 数值代码；零新增依赖。
13. **INV-13** CI/tox 命令与依赖不变（仅注释同步）；`out/p046_run_tests.py` 绕行保留（U-9 留 P-042b；**2026-12-07 已裁决废弃为规范入口，CI/tox 命令仍不变**）。

## 9. 幻觉抑制审查（Step 3 自查）

### 9.1 设计基于已验证的调研结论

- [x] 所有决策可追溯到 RESEARCH F-1~F-10 / U-1~U-9（§2.1 映射表）
- [x] 无未经验证假设：pydantic extra、`-S` 行为、调用点、计数均经 Step 2 实测
- [x] 无归因扭曲：F-9 计数与 git 归因已按实测重写

### 9.2 替代方案审查

- [x] 5 组决策均列 ≥2 替代方案与否决理由（§5）

### 9.3 职责边界审查

- [x] 显式排除 P-042b ①④、adapters 重构、manual 全量迁移（§2.3）

### 9.4 Step 3 自查记录

- **结论**：PASS_WITH_NOTES（3×P3，均接受披露）
  - N-1：demo L95 生成说明注释需同步（Step 4 S4-6 勘误：合成数据概览块 L184-191 从未展示 volume，原「不再展示成交量维度」副作用不存在）。
  - N-2：INV-10 的行号为「2026-12-06 树」快照，后续漂移以 grep 计数为准（已写入 schema）。
  - N-3：外部 `factor_pipeline.types` 无仓内消费证据，属**推定安全**（E1 级，非 E0 绝对）——以 CHANGELOG 显式披露替代兼容层。

### 9.5 Step 4 异构复核记录（2026-12-06，独立只读子代理）

- **结论**：**PASS_WITH_FIXES**（0×P1 / 3×P2 / 6×P3，全部就地修复，本文件升 v1.1 verified）。
- **P2 修复**：
  - **S4-1**：T042a-3「全仓无 `.types` 导入」正则不精确——裸 `\.types` 误伤 `pd.api.types`（backtest/ 生产代码 6 处，实施侧 grep 复验）；旧类正则会误伤 4 处 stdlib `from types import SimpleNamespace` 与 scripts bare `import types`。修复：INV-3 限定 import 语句三模式并显式排除上述白名单。
  - **S4-2**：T042a-6「test_fix5 源码无三字段名」与 test_01 改写自相矛盾（缺失断言必须引用字段名）。修复：改为「无 `from backtest import` + 无路径默认值字面量 `F:/Coding/...` + test_01 为缺失断言」。
  - **S4-3**：§10.3 遗漏 4 处跟踪文件的 types.py 注释（更名后失真）——tests/test_fix5_hardcoded_paths.py L28 / tests/test_backtest/test_p040_assumption_disclosure.py L317 / tests/unit/test_fix_p0_oster_delta.py L17 / scripts/verify_runtime_memory.py L21（实施侧 grep 复验全部跟踪）。修复：L28 并入清单 #5，其余入新增 #18。
- **P3 修复**：S4-4 PROGRESS L56 注记（清单 #20，流程承载）；S4-5 docs/research L751 死链修复（清单 #19）；S4-6 §9.4 N-1 事实勘误（demo 概览块从未展示 volume，改为 L95 注释同步）；S4-7 清单 #16 补 verify_fix3_manual 路径（tests/test_backtest/）；S4-8 INV-13 承载方式登记（§10.1 约束 9：Step 9 git diff 白名单）；S4-9 T042a-2 导入预算 ~3.2 s + 复用已导入模块（§10.1 约束 8）。
- **核验通过项（实测）**：pyproject 用 `packages.find`（更名免打包同步）、无 MANIFEST.in、conftest 干净、`pipelines_v2.py` 纯 `except Exception`==11 + 非 Exception==4、manual 收集 104、D1-D9↔U-1~U-9 九项全关闭、demo volume 恰 3 处（D4 完整、删后无残留消费点）、红绿预算 11 红 + 1 守护逐条成立、pydantic extra 实测（`validate_assignment=True` 不改 ignore 默认、未知键构造成功 + 属性 AttributeError）、`python -S -c` 循环 ImportError 复现（红机制成立）、`import factor_pipeline` 冷启动 3.23 s <5s 预算、tox `changedir` 保留后命令照常工作（仅注释需写明「更名后不再必需，保留兼容」）。

### 9.6 Step 5 实施侧回填（2026-12-06）

- **SN-1（P3）**：T042a-6 原「无路径默认值字面量 `F:/Coding/...`」与 `test_fix5` test_06 的负例字面量（断言生产源码不含该字面量）自相矛盾，绿态不可达。收紧为「无 `from backtest import` + 无 `ORIGINAL_FACTOR_*` 默认值常量 + test_01 缺失断言」，test_06 负例字面量保留。
- **SN-2（P3）**：§12 全量目标把守护项 T042a-12 计入单测数（2472 + 12 = 2484），修正为 2472 + 11 = **2483**。

### 9.7 Step 6 异构复核记录（2026-12-06，针对 IMPLEMENTATION v1.0）

- **结论**：**PASS_WITH_FIXES**（0×P1 / 1×P2 / 2×P3 就地修复，IMPLEMENTATION 升 v1.1 verified，记录其 §12）。
- **P2**：R-1 T042a-6 单前缀断言覆盖不到 `ORIGINAL_FINGERPRINT` → 三个常量逐一断言（本文件 §12 T042a-6 行同步）。
- **P3**：R-2 `tests/test_backtest/test_health_bridge.py` L404-405 `volume_data` 注释遗漏 → 并入变更清单 I-18；R-4 ADR-016 交叉引用中文 slug 锚不可靠 → 纯文本引用。

## 10. 对实施的输入

### 10.1 关键工程约束

1. 更名必须用 `git mv`（保历史）；禁止新增 `types.py` 兼容文件。
2. 所有断言基于**锚点/正则/计数**，不硬编码易漂移行号（清单文档除外，需标注时点）。
3. `-S` 子进程测试需清理 `PYTHONPATH`，输出 `types.__file__` 并断言不含仓根。
4. 删除 `volume_data` 后，批量接口按位置调用（4 参），不得用关键字 `volume_data`。
5. 测试文件命名 `tests/test_p042a_types_config_cleanup.py`，经 `python -m pytest` 运行（U-9 方案 A；历史命令 `python out\p046_run_tests.py` 已废弃）。
6. 版本 bump 只改字符串，不改锁文件/依赖。
7. 文档只改「现行」文件；`docs/EXECUTION_*` 等历史记录列入白名单不改（含 `docs/research/` 中未列出的其他历史链接）。
8. 子进程断言（T042a-4）用 `subprocess.run` **list 参数（无 shell）**；身份断言（T042a-2）**复用已导入模块**做 `is` 比较（`import factor_pipeline` 冷启动实测 ~3.2 s，禁止逐符号子进程）。
9. INV-13（CI/tox 命令不变；绕行保留口径已由 U-9 方案 A 更新为「废弃为规范入口」）的承载方式：Step 9 以 **git diff 文件白名单断言**登记于 CHECKLIST（不设独立单测）。

### 10.2 风险与缓解

| 风险 | 缓解 |
|---|---|
| 外部 `factor_pipeline.types` 导入断裂 | CHANGELOG 明示 + 版本 patch；无仓内消费证据（E1） |
| 外部传 `volume_data` 断裂 | CHANGELOG 明示；生产管道零调用、demo 已同步 |
| 删除字段导致旧配置属性访问失败 | 构造不报错（extra ignore）；CHANGELOG 说明键被忽略 |
| `-S` 守卫在别的 Python 版本行为差异 | 断言 stdlib 路径 + 排除仓根；失败信息含 stderr |
| 文档/清单漂移 | 清单标注时点 + grep 命令；Step 9 复核 |
| demo 未被测试覆盖 | 源码断言 + `py_compile`；不纳入数值回归 |

### 10.3 变更清单（Step 5 实施依据）

| # | 文件 | 变更 | 当前锚点 |
|---|---|---|---|
| 1 | `types.py` → `domain_types.py` | `git mv`，内容不变 | 145 行 |
| 2 | `__init__.py` | `from .types` → `.domain_types` | L16 |
| 3 | `reporting.py` | 同上 | L13 |
| 4 | `config_v2.py` | 删 L237-L249 注释 + 三字段 | L237-L249 |
| 5 | `tests/test_fix5_hardcoded_paths.py` | 改写 test_01（缺失 + 旧键忽略）；docstring/头部注释更新（含 L28 遮蔽注释）；3 处导入统一 `factor_pipeline.*` | L3-L19 / L28 / L47-L82 / L130 / L186 / L215 |
| 6 | `modules/factor_fingerprint/core/health.py` | 删参数/doc/透传 | L194 / L211-212 / L306 / L319-320 / L330-332 |
| 7 | `notebooks/demo_v3_3_0.py` | 删 `volume` 生成块与 `volume_data=`；同步 L95 生成说明注释 | L95 / L179-182 / L508 |
| 8 | `tests/test_backtest/verify_fix5_manual.py` | 删除 | 全文件 |
| 9 | `tests/test_p042a_types_config_cleanup.py` | 新增 T042a-1~12 | — |
| 10 | `spec/p042a-.../DEGRADATION_INVENTORY.md` | 新增 15 行台账 + manual 子表 | — |
| 11 | `DECISIONS.md` | 新增 ADR-059；ADR-016 加交叉引用注 | ADR-016 L917 / 文末 |
| 12 | `README.md` / `README.en.md` | 目录树 `types.py` → `domain_types.py` | L1243 / L871 |
| 13 | `docs/ARCHITECTURE.md` | §8.3 运行命令注释、§9.1 限制行 | L402 / L420 |
| 14 | `docs/DEV_PROGRESS.md` | L209 追加「P-042a 反转并实施」 | L209 |
| 15 | `.github/workflows/ci.yml` / `tox.ini` | 仅注释同步（命令不动） | ci L138 / tox L25,L55 |
| 16 | 版本六锚点 | 3.14.1 → 3.14.2 | pyproject L7 / `__init__.py` L58 / `config_v2.py` L371 / `reporting.py` L40 / `tests/test_fix3_version_unification.py` L35 / `tests/test_backtest/verify_fix3_manual.py` L21 |
| 17 | `README.md` 顶部区块 / `CHANGELOG.md` | 新增 v3.14.2 条目（列明三处公开 API 变更：模块更名 / 字段删除 / 参数删除） | README L44-L48 / CHANGELOG L3 |
| 18 | 跟踪文件内 types.py 注释同步（Step 4 S4-3 补录） | 注释更新或删除（行为不变） | tests/test_backtest/test_p040_assumption_disclosure.py L317 / tests/unit/test_fix_p0_oster_delta.py L17 / scripts/verify_runtime_memory.py L21 |
| 19 | `docs/research/RESEARCH_V3.8.0_EXECUTION_CAPACITY.md` L751 相对链接 `../../types.py` → `../../domain_types.py`（Step 4 S4-5） | 死链修复 | L751 |
| 20 | `docs/PROGRESS.md` L56 P-042 行 | 随步骤状态推进（流程承载，非静态变更） | L56 |

### 10.4 ADR-059 提纲

- **背景**：ADR-016 将 `types.py` 遮蔽记为接受债，靠「从父目录运行」规避；P-042 要求收口。
- **决策**：更名 `domain_types.py`；删除 `types.py`；不保留别名；CI/tox 仅解注释、不改命令。
- **影响**：`-S`/嵌入式场景风险消除；外部 `factor_pipeline.types` 断裂（patch + CHANGELOG）；无运行时数值变化。
- **回滚**：`git revert` 本批提交（无数据/缓存迁移）。

## 11. 未决项登记（四元块）

- **U-1 更名目标名** → **关闭（D1：`domain_types.py`）**
- **U-2 兼容别名** → **关闭（D1：不保留；CHANGELOG 披露）**
- **U-3 死配置测试形态** → **关闭（D3：缺失断言 + 旧键 ignore + AttributeError）**
- **U-4 版本位** → **关闭（D8：3.14.2 patch）**
- **U-5 `verify_fix5_manual.py`** → **关闭（D5：删除）**
- **U-6 清单落点** → **关闭（D6：spec 内 `DEGRADATION_INVENTORY.md`）**
- **U-7 版本一致性** → **关闭（D8：八锚点）**
- **U-8 ADR 记录** → **关闭（新增 ADR-059，ADR-016 交叉引用）**
- **U-9 废弃 `out/p046_run_tests.py` 绕行** → **关闭（2026-12-07 方案 A：废弃为规范入口；CI/tox 命令不动，见 [U9 简报](./U9_WORKAROUND_DECISION.md)）**

**11.2 决策矩阵**：不启用（全部 Type-2 可逆项：更名/删除/文档，均可 `git revert`）。

## 12. 测试矩阵（Step 9 红→绿）

| # | 断言 | 预期 | 失败机制（未实施时） |
|---|---|---|---|
| T042a-1 | `types.py` 不存在；`domain_types.py` 存在 | 红 | 当前 `types.py` 存在 |
| T042a-2 | `domain_types` 12 符号可导入，且 `factor_pipeline.X is domain_types.X` | 红 | `ModuleNotFoundError` |
| T042a-3 | 源码扫描：`__init__.py`/`reporting.py` 含 `.domain_types` 导入；跟踪 .py 无 INV-3 三模式命中（显式排除 `pd.api.types` / stdlib `from types import` / scripts 白名单 bare `import types`） | 红 | 当前为 `.types` |
| T042a-4 | `python -S` 子进程 + 仓根入路径 → `types.__file__` 为 stdlib | 红 | 当前循环 `ImportError` |
| T042a-5 | 三键不在 `model_fields`；旧键构造成功；属性 `AttributeError` | 红 | 当前字段存在 |
| T042a-6 | `test_fix5` 源码无 `from backtest import`、无 `ORIGINAL_*` 默认值常量（三个逐一断言，test_06 负例字面量保留）、test_01 改写为缺失断言 | 红 | 当前均存在 |
| T042a-7 | 两函数 `inspect.signature` 无 `volume_data`；传该 kw → `TypeError` | 红 | 当前签名含该参数 |
| T042a-8 | demo 源码无 `volume_data=`、无 `volume = pd.DataFrame`；`py_compile` 通过 | 红 | 当前均存在 |
| T042a-9 | `verify_fix5_manual.py` 不存在；`tests/manual` 收集数 == 104 | 红 | 当前文件存在 |
| T042a-10 | 清单存在；覆盖 G-01~G-15；`grep -c '^\s*except Exception' == 11` | 红 | 文件不存在 |
| T042a-11 | 版本 3.14.2 六代码锚点 + README/CHANGELOG | 红 | 当前 3.14.1 |
| T042a-12 | 全量回归 0 新增失败（基线 2472 passed / 36 skipped） | 守护 | Step 9 |

**红绿预算**：11 红 + 1 守护；实施后 11/11 绿；全量目标 2472 + 11 = **2483 passed / 36 skipped / 0 failed**（T042a-12 为守护项，不单独计数；实际以 Step 9 为准）。

---

**Review 签字**: _________ 日期: _________
