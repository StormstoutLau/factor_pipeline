# 实施文档：P-040 回测假设披露链

---
id: p040-backtest-assumption-disclosure-IMPLEMENTATION
type: design
version: 1.1
status: verified
date: 2026-12-04
depends: [p040-backtest-assumption-disclosure-DESIGN, p040-backtest-assumption-disclosure-RESEARCH]
upstream: docs/PROGRESS.md P-040
---

> **Feature**: 在 `backtest/engine.py` 两条评估路径注入 5 键 `assumptions`；新增 `backtest/report.py` 强制校验并渲染；成本口径只标注不合并。
> **创建日期**: 2026-12-04
> **状态**: **verified**（Step 6 异构复核 PASS_WITH_FIXES：0×P1 / 0×P2 / 4×P3 就地修复，记录 §13）
> **Spec 步骤**: Step 5-6
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified；D1-D7 / INV-1~8）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-9）
> **批次档位**: T1 ｜ **包版本**: 3.12.1 → 3.13.0（minor）｜ **新增依赖**: 0

---

## 1. 实施概述

实施分三层：① 新增 `backtest/report.py`（常量 + 异常 + `build_assumptions` + `BacktestReport` + `build_report` + `render_markdown`）；② 在 `engine.py` 整幅 L494-L518 与流式 L652-L676 的 `result['alignment']` 之后注入 `result['assumptions']`；③ `backtest/__init__.py` 导出公开 API。全部为加法，默认数值零漂移。

不变式落地顺序：先建报告层（可单测），再改 engine（注入），最后做 golden/SHA 对照（Step 9）。

## 2. 工程细节

### 2.1 技术栈

| 组件 | 技术 | 版本 | 验证状态 |
|------|------|------|---------|
| 语言 | Python | ≥3.9（`from __future__ import annotations` 已在 engine 使用） | ✅ pyproject L10 |
| 运行时依赖 | numpy / pandas / scipy | 2.1.3 / 2.2.3 / 1.15.3（`requirements.lock` L626/L704/L1140） | ✅ P-039 锁定 |
| 新增依赖 | 无 | — | ✅ 不新增 |

### 2.2 依赖版本验证

| 依赖 | 声明版本 | 锁定版本 | 兼容性 | 验证方式 |
|------|---------|---------|--------|---------|
| numpy | `>=1.22.0,<2.2` | 2.1.3 | ✅ | `requirements.lock`（P-039 `--require-hashes`） |
| pandas | `>=2.0.0,<2.3` | 2.2.3 | ✅ | 同上 |
| scipy | `>=1.7.0,<1.16` | 1.15.3 | ✅ | 同上 |

本批零新增第三方依赖；`importlib.metadata` 属标准库（3.8+）。

### 2.3 文件结构

```
backtest/
├── report.py                     # 新增：披露契约 + 报告层
├── engine.py                     # 改：2 处注入 + 1 处 import
└── __init__.py                   # 改：导出
scripts/
└── p040_backtest_report_demo.py  # 新增：示例入口（生成 out/ 工件）
tests/test_backtest/
└── test_p040_assumption_disclosure.py  # 新增：T040-1~10
```

## 3. 模块实施

### 3.1 `backtest/report.py`（新增）

#### 职责

由 DESIGN D1/D3/D6/D7：定义字段词表与校验、构造 assumptions、汇总报告、渲染 markdown。不 import `backtest.engine`（INV-8）。

#### 接口签名

```python
REQUIRED_ASSUMPTION_KEYS: tuple[str, ...] = (
    "price_basis", "return_price_basis", "turnover_basis",
    "short_leg_unmodeled", "cost_model",
)
ASSUMPTION_KEY_VALUES: dict[str, tuple] = {...}  # 见 DESIGN §6

class AssumptionDisclosureError(ValueError): ...

def build_assumptions(
    *,
    tradability_block: Optional[Mapping[str, Any]],
    alignment: Mapping[str, Any],
    cost_model: str = "none",
) -> dict[str, Any]: ...

@dataclass(frozen=True)
class BacktestReport:
    title: str
    generated_by: str
    factors: dict[str, dict]
    assumptions: dict[str, dict]
    warnings: tuple[str, ...] = ()
    def to_dict(self) -> dict: ...

def build_report(
    engine_results: Mapping[str, Mapping[str, Any]],
    *,
    title: str = "Backtest Report",
    cost_model: Optional[str] = None,
) -> BacktestReport: ...

def render_markdown(report: BacktestReport) -> str: ...
```

#### 实施要点

1. **`build_assumptions` 取值分支**（严格按 DESIGN D4）：
   - `tradability_block is None` → `price_basis="unspecified"`、`turnover_basis="raw_positions"`、`short_leg_unmodeled=False`、`leg_scope="long_short"`、`cost_model` 取入参（默认 `none`）。
   - 否则 → `price_basis=tradability_block.get("price_basis","raw_adj_ref")`、`turnover_basis=tradability_block.get("turnover_basis","effective_long_only")`、`short_leg_unmodeled=tradability_block.get("short_leg_unmodeled", True)`、`leg_scope=tradability_block.get("leg_scope","long_only")`、`cost_model` 取入参（engine 传 `tradability_detailed`）。
2. **`return_price_basis`**：`alignment.get("price_basis")`；缺失时回退 `"close"` 并置 `assumptions["return_price_basis_source"]="fallback_same_close"`（只读透传键，供 `build_report` 收集 warning——Step 6 R-3 明确收集点：`build_report` 见此键即追加 warning 并**保留**该披露键）。
3. **`execution_timing` / `pit_status`**：从 `alignment` 原样透传（`None` 则不写），不臆造。
4. **校验函数 `_validate_assumptions(factor_name, assumptions)`**：
   - 必需键存在且 `is not None`（**禁止 truthiness**，DESIGN R-4）；
   - `short_leg_unmodeled` 必须 `isinstance(v, bool)`；
   - 其余键 `v in ASSUMPTION_KEY_VALUES[key]`；
   - 失败抛 `AssumptionDisclosureError`，消息含 `factor_name` 与首个失败键。
5. **`build_report`**：遍历一次 results；`assumptions = {name: result["assumptions"]}`（缺失即抛，不 `.get`）；`cost_model` 显式传入时覆盖副本并追加 warning `"cost_model overridden by caller: <v>"`；若副本含 `return_price_basis_source` 键则追加 warning `"return_price_basis fell back to close"`（键保留，Step 6 R-3）；`factors` 用 `_scalar_summary` 白名单（`rank_icir` / `pearson_icir` / `hit_rate` / `turnover` / `ic_decay` / `spread`），数组类字段丢弃。
6. **`render_markdown`**：固定三节；用 `list.append` + `"\n".join` 拼接；空因子输出「无因子」。
7. **`generated_by`**：`f"backtest.report:{_pkg_version()}"`，`_pkg_version()` = `importlib.metadata.version("factor-pipeline")`，`PackageNotFoundError` 回退 `"unknown"`。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---|---|
| 报告层对 results 多次遍历 | 单次 `for name, metrics in results.items()` 内同时取 assumptions 与 scalar 摘要 |
| markdown 字符串 `+=` O(n²) | `list.append` + `join` |
| 深拷贝 numpy 数组进报告 | `_scalar_summary` 白名单，只保留标量 |
| 逐因子正则校验字段 | 常量 tuple 成员判定（O(1) 查表） |
| 注入时复制 tradability 子块 | 直接引用 `tradability_block`（只读） |

### 3.2 `backtest/engine.py`（改）

#### 职责

在两条评估路径的结果构造后注入 `assumptions`（DESIGN D2）。

#### 接口变更

```python
# 顶部 import（L38-L43 区域之后）
from .report import build_assumptions
```

#### 实施要点

- 整幅路径：在 L513 `result['alignment'] = build_alignment_info(...)` 之后、L514 `if self._execution_timing == "next_open":` 之前插入：

```python
result['assumptions'] = build_assumptions(
    tradability_block=tradability_block,
    alignment=result['alignment'],
    cost_model=('tradability_detailed' if tradability_block is not None
                else 'none'),
)
```

- 流式路径：在 L671 之后、L672 之前插入同 6 行（变量名 `tradability_block` 同名可用）。
- **不修改** `run()`（L680）与 `_evaluate_factor*` 签名；不改 turnover/IC/LS/spread 计算。
- 注入位置必须晚于 `alignment`（依赖 `return_price_basis`），早于 `overnight_gap` 无影响。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---|---|
| 每条路径重复构造 dict 字段 | 只调用一次 `build_assumptions`；无循环 |
| 为 assumptions 再算一遍价格基准 | 复用已有 `tradability_block` / `alignment`，零额外计算 |
| engine 反向依赖报告汇总 | 仅 import `build_assumptions`，不 import `build_report` |

### 3.3 `backtest/__init__.py`（改）

- 在 `from .engine import FactorBacktestEngine` 后新增：

```python
from .report import (
    AssumptionDisclosureError,
    BacktestReport,
    build_assumptions,
    build_report,
    render_markdown,
)
```

- `__all__` 追加 5 个名字；顺序按「报告」分组放末尾。

### 3.4 `scripts/p040_backtest_report_demo.py`（新增，可选入口）

- 目的：满足 DESIGN §10.2「报告层不得再次成为无调用方」。
- 行为：构造一个最小 `engine_results` 示例（含 on/off 两种 assumptions），调用 `build_report` + `render_markdown`，写 `out/p040_report_sample.json` / `.md`；不依赖真实数据。
- 约束：只 import `backtest.report`，不 import engine（避免加载数据层）。

## 4. 接口实施

### 4.1 `build_assumptions`

```python
def build_assumptions(*, tradability_block, alignment, cost_model="none"):
    """on/off 两分支构造 5 键；off 路径 price_basis=unspecified（DESIGN D4）。"""
    if tradability_block is None:
        assumptions = {
            "price_basis": "unspecified",
            "return_price_basis": alignment.get("price_basis") or "close",
            "turnover_basis": "raw_positions",
            "short_leg_unmodeled": False,
            "cost_model": cost_model,
            "leg_scope": "long_short",
        }
    else:
        assumptions = {
            "price_basis": tradability_block.get("price_basis", "raw_adj_ref"),
            "return_price_basis": alignment.get("price_basis") or "close",
            "turnover_basis": tradability_block.get(
                "turnover_basis", "effective_long_only"),
            "short_leg_unmodeled": bool(
                tradability_block.get("short_leg_unmodeled", True)),
            "cost_model": cost_model,
            "leg_scope": tradability_block.get("leg_scope", "long_only"),
        }
    if "price_basis" not in alignment:
        assumptions["return_price_basis_source"] = "fallback_same_close"
    for key in ("execution_timing", "pit_status"):
        if alignment.get(key) is not None:
            assumptions[key] = alignment[key]
    return assumptions
```

**签名一致性**：与 DESIGN §4.1 一致 ✅

**回退点**：`alignment` 缺 `price_basis` → `close` + source 键；不抛错（旧结果可读）。

### 4.2 `build_report` / `render_markdown`

```python
def build_report(engine_results, *, title="Backtest Report", cost_model=None):
    assumptions_map, factors, warnings = {}, {}, []
    for name, metrics in engine_results.items():
        if "assumptions" not in metrics:
            raise AssumptionDisclosureError(
                f"factor={name} 缺少 assumptions 区块")
        a = dict(metrics["assumptions"])
        if cost_model is not None:
            a["cost_model"] = cost_model
            warnings.append(f"cost_model overridden by caller: {cost_model}")
        _validate_assumptions(name, a)
        if a.get("return_price_basis_source") == "fallback_same_close":
            warnings.append(
                f"factor={name}: return_price_basis fell back to close")
        assumptions_map[name] = a
        factors[name] = _scalar_summary(metrics)
    return BacktestReport(
        title=title, generated_by=f"backtest.report:{_pkg_version()}",
        factors=factors, assumptions=assumptions_map,
        warnings=tuple(warnings))
```

**签名一致性**：与 DESIGN §4.2 一致 ✅
**回退点**：`cost_model` 显式覆盖时记 warning；空 `{}` → 合法空报告。

### 4.3 `BacktestReport.to_dict`

- 返回 `{title, generated_by, factor_count, assumptions_table, factors, warnings}`（**输出键名 `assumptions_table`** 对齐 DESIGN D7；dataclass 字段名保持 `assumptions`——Step 6 R-1 统一）；`warnings` 转 `list` 以 JSON 序列化。

**签名一致性**：与 DESIGN §4.3 一致 ✅（`to_dict` 键集为 Step 7 冻结对象，U-3）

## 5. 兼容性

### 5.1 Python 版本兼容

| Python 版本 | 支持 | 说明 |
|---|---|---|
| 3.9+ | ✅ | `from __future__ import annotations`；`tuple[str, ...]` 仅注解（PEP 585 在 3.9 可用） |
| 3.10 / 3.13 | ✅ | 与 requirements.lock 目标一致 |

### 5.2 依赖兼容

| 依赖组合 | 兼容性 | 验证 |
|---|---|---|
| numpy 2.1.3 + pandas 2.2.3 | ✅ | P-039 全量回归 2391 passed |
| importlib.metadata（stdlib） | ✅ | 无版本约束 |

### 5.3 向后兼容

- `run()` 返回类型不变；新增键为加法，旧消费方按 key 读取不受影响。
- `tradability` 子块三键名值不变（INV-3）。
- p022 golden 字节不变（INV-7）。
- 若外部把每个因子 dict 直接 `json.dumps`，新增 `assumptions` 全是标量/字符串 → 可序列化（`short_leg_unmodeled` 为 bool）。

## 6. 错误处理实施

| 错误场景（DESIGN §7） | 异常类型 | 处理代码 | 测试 |
|---|---|---|---|
| 无 `assumptions` | `AssumptionDisclosureError` | `build_report` 首个分支 | T040-5 |
| 缺必需键 | `AssumptionDisclosureError` | `_validate_assumptions` | T040-5 |
| 枚举越界 | `AssumptionDisclosureError` | `_validate_assumptions` | T040-5 |
| `short_leg_unmodeled` 非 bool | `AssumptionDisclosureError` | `isinstance(v, bool)` | T040-6 |
| alignment 缺 price_basis | warning + `close` | `build_assumptions` 回退 | T040-7 |
| 空结果 `{}` | 正常返回空报告 | `build_report` 空循环 | T040-4 |

## 7. 不变式实施

| 不变式（DESIGN §8） | 实施位置 | 验证方式 |
|---|---|---|
| INV-1 强制披露 | engine 两处注入 + `build_report` 校验 | T040-1/2/3 |
| INV-2 数值零漂移 | 未触碰指标计算 | T040-8（SHA/数值对照）+ 全量回归 |
| INV-3 既有键不变 | engine 不改 tradability 子块 | T040-2 断言三键 |
| INV-4 门禁 | `build_report` 抛错 | T040-5 |
| INV-5 成本只标注 | `cost_model` 不进计算 | T040-6 + grep 无 `cost_model` 参与算术 |
| INV-6 消歧 | 两键分列 | T040-7 |
| INV-7 golden 不变 | 不写 golden | T040-9 字节对比 |
| INV-8 单向依赖 | report 不 import engine | T040-4 纯净导入 + grep |

## 8. 测试策略

### 8.1 单元测试

| 模块 | 测试文件 | 测试数 | 覆盖目标 |
|---|---|---|---|
| `backtest/report.py` | `tests/test_backtest/test_p040_assumption_disclosure.py` | 7 | 分支/异常全覆 |
| `backtest/engine.py` 注入 | 同上 | 3 | 两路径 + 数值 |

| ID | 用例 | 关键断言 |
|---|---|---|
| T040-1 | off 路径 assumptions | `price_basis=unspecified`、`turnover_basis=raw_positions`、`short_leg_unmodeled=False`、`cost_model=none` |
| T040-2 | on 路径 assumptions | 三键保留且值正确、`cost_model=tradability_detailed`、`leg_scope=long_only` |
| T040-3 | 流式路径 | 与整幅同键同值（同一 fixture） |
| T040-4 | 报告双出口 | `to_dict` 键集、`render_markdown` 含「假设与限制」表；空结果输出「无因子」 |
| T040-5 | 门禁负例 | 无区块 / 缺键 / 枚举越界 → `AssumptionDisclosureError`（3 例） |
| T040-6 | bool 类型 | `short_leg_unmodeled=1` → 抛错；`False` 合法不误伤 |
| T040-7 | 消歧 + 回退 | `next_open` 时 `return_price_basis=open` 且 `price_basis` 保持复权词表；alignment 缺键 → `close` + warning |
| T040-8 | 数值零漂移 | off 路径 `turnover`/`rank_ic_series`/`long_short_returns`/`spread` 与基线逐位相等 |
| T040-9 | golden 不变 | `p022_baseline.json` SHA256 == 测试内基线常量（Step 9 首先计算**改动前**文件 SHA 写入常量与 `out/p040_default_sha.json`，此后任何改动触发断言失败） |
| T040-10 | 纯净导入 | 在无 engine 已导入的解释器中 `import backtest.report` 成功（无循环） |

### 8.2 集成测试

- `tests/test_tradability_p022.py` / `tests/test_backtest/test_engine.py` 全量重跑，确认既有断言不变（三键仍在）。
- 全量回归目标：≥2391 passed / 36 skipped / 0 failed。

### 8.3 属性测试（如适用）

- 属性：对任意合法 `tradability_block`，`_validate_assumptions(build_assumptions(...))` 恒通过；对任意删键结果恒抛错（以 5 键参数化，10 例）。

## 9. 幻觉抑制审查（Step 6 预检）

### 9.1 依赖版本验证

- [x] 无新增依赖；既有版本取自 P-039 `requirements.lock`（L626/L704/L1140）
- [x] 无虚构库/函数（`importlib.metadata`、`dataclasses` 均为标准库）
- [x] 版本兼容性：numpy 2.1.3 / pandas 2.2.3 / Python ≥3.9

### 9.2 接口签名验证

- [x] `build_assumptions` / `build_report` / `render_markdown` / `to_dict` 与 DESIGN §4 一致
- [x] 所有签名可实现（无不可能类型；`Mapping` 来自 `typing`）
- [x] engine 注入变量在两条路径均存在（L465-L473 / L663-L671 已核实）

### 9.3 实施与设计对齐

- [x] 模块 ↔ DESIGN D1（report.py）/ D2（engine）/ D5（兼容）
- [x] 接口 ↔ DESIGN §4.1-§4.3
- [x] 无设计未覆盖的实施（脚本入口属 §10.2 风险缓解，已登记）

### 9.4 低效操作排除

- [x] 无 O(n²)：单遍历 + join
- [x] 无不必要 I/O：报告层纯函数；落盘在脚本/测试
- [x] 无重复计算：复用 tradability/alignment，不重算价格基准

## 10. 实施步骤

### Step 1: 建报告层骨架

- 文件：`backtest/report.py`
- 内容：常量、`AssumptionDisclosureError`、`build_assumptions`、`_validate_assumptions`、`BacktestReport`、`_scalar_summary`
- 测试：T040-1/5/6/7（先红后绿）

### Step 2: 报告汇总与渲染

- 文件：`backtest/report.py`
- 内容：`build_report`、`render_markdown`、`_pkg_version`
- 测试：T040-4/10

### Step 3: engine 注入

- 文件：`backtest/engine.py`
- 内容：顶部 import + 两处 `result['assumptions'] = ...`
- 测试：T040-2/3/8

### Step 4: 导出与示例入口

- 文件：`backtest/__init__.py`、`scripts/p040_backtest_report_demo.py`
- 内容：导出 5 个名字；脚本生成 `out/p040_report_sample.{json,md}`
- 测试：导入冒烟 + 工件存在

### Step 5: 兼容与收口

- 内容：golden SHA 对照（T040-9，先记基线常量）、全量回归、CHANGELOG 3.13.0、**七锚点版本回填 = 3.13.0**（Step 6 R-2 补清单）：`pyproject.toml` version、包 `__init__.py` docstring 版本、`config_v2` 版本常量、[reporting.py](../../reporting.py) L40 `pipeline_version`、两处版本测试断言、README 版本、PROJECT_STATUS 版本；grep 旧值 `3.12.1` 零活跃残留
- 测试：全量 0 新增失败 + 版本测试绿

---

## 11. 回退点汇总

| 接口 | 回退点 |
|---|---|
| `build_assumptions` | alignment 缺 `price_basis` → `close` + `return_price_basis_source` |
| `build_report` | `cost_model` 显式覆盖 → warning；空结果 → 空报告 |
| engine 注入 | 删除两处 6 行 + import 即回到 3.12.1 行为 |
| `render_markdown` | 不调用即零副作用（纯函数） |

## 12. 未决项（承接 DESIGN §11）

- **U-1** 生产编排接入：本批不做，脚本入口交付。
- **U-2** 成本分项口径：本批只标注，P-046。
- **U-3** 报告键集冻结：Step 7 CHECKLIST 增工件哈希断言。

---

## 13. Step 6 异构复核记录（2026-12-04）

> **异构声明**：§1-§12 由 DeepSeek-V4.1-Flash 会话撰写；本复核由 GLM-5.3-Flash 会话执行 → 异构成立。
> **方式**：① 版本存在性核验（requirements.lock L626/L704/L1140 逐行回读 + pyproject L6/L10）；② 代码锚点核验（engine L465-L473/L494-L518/L631-L676、`backtest/__init__.py` 导出面、`reporting.py` L40、p022 golden）；③ 签名可实现性（DESIGN §4 对照）；④ 文档内部一致性（D7 vs §4.3；要点 2 vs §4.2）。

**结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / 4×P3，全部就地修复：

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P3 | §4.3 `to_dict` 键名 `assumptions` 与 DESIGN D7 的 `assumptions_table` 不一致（Step 7 冻结对象将无唯一口径） | 统一：输出键 `assumptions_table`、字段名 `assumptions` |
| R-2 | P3 | Step 5「七锚点版本回填」未列锚点清单（P-039 K-6 惯例为 8 处实体 7 类） | 补清单：pyproject / 包 `__init__` / config_v2 / reporting L40 / 两版本测试 / README / PROJECT_STATUS + grep 旧值零残留 |
| R-3 | P3 | 要点 2 声明「供 build_report 收集 warning」但 §4.2 代码无收集逻辑；T040-9 基线 SHA 机制未写明 | §4.2 补 `return_price_basis_source` → warning（键保留）；T040-9 明确「Step 9 先记改动前 SHA 常量」 |
| R-4 | P3 | `_scalar_summary` 白名单漏 `spread`（标量，报告摘要应有） | 白名单补 `spread` |

**核验通过项**：零新增依赖 ✅；engine 注入变量两路径均在作用域（L432/L646）✅；`bool(...)` 包装不破坏 isinstance 校验 ✅；`build_report` 浅拷贝副本、不污染原结果 ✅；`import backtest.report` 经 `__init__` 连带加载 engine → report 无循环（report 不 import engine）✅。

---

**Review 签字**: _________ 日期: _________
