# P-040 设计 — 回测假设披露链（DESIGN）

---
id: p040-backtest-assumption-disclosure-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-04
depends: [p040-backtest-assumption-disclosure-RESEARCH]
upstream: docs/PROGRESS.md P-040
---

> **Feature**: 回测结果强制携带 `assumptions` 区块（价格基准 / 换手口径 / 空头腿未建模 / 成本模型），由新增的独立报告层渲染；缺失即抛错，而不是静默省略。
> **创建日期**: 2026-12-04
> **状态**: **verified**（Step 4 异构复核 PASS_WITH_FIXES：0×P1 / 1×P2 / 4×P3 就地修复，记录 §12）
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-9 + 落点 A/B/C + U-1~U-4）
> **批次档位**: **T1**（`backtest/` 运行时 + `tests/` + golden 兼容）
> **包版本**: 3.12.1 → **3.13.0**（minor：新增公开模块与结果键；默认数值读数逐位不变）

---

## 1. 设计目标

把 P-040 调研裁决写死为可实施、可审计的设计：

1. **强制披露**：`FactorBacktestEngine.run()` 的每个因子结果必含 `assumptions`，四类必需事实（`price_basis` / `turnover_basis` / `short_leg_unmodeled` / `cost_model`）缺一即视为实现缺陷。
2. **独立报告层**：新增 `backtest/report.py` 纯函数层，`build_report(engine_results)` 汇总并**再次校验** assumptions；缺键抛 `AssumptionDisclosureError`（负例门禁）。
3. **口径消歧**：顶层 `assumptions` 同时给出 `price_basis`（输入复权基准，沿用既有语义）与 `return_price_basis`（成交价类型，对齐 P-044 `alignment`），消除同名不同义。
4. **成本只标注不合并**：`cost_model ∈ {tradability_detailed, shell_flat_bps, none}`；本批不改变任何成本数值，分项口径统一留 P-046。
5. **零数值漂移**：默认（无 tradability）路径的 `turnover` / IC / LS / spread 逐位不变；golden `p022_baseline.json` 字节不变。

**职责外（不回答）**：把 engine 接入生产编排；`tradability` 分项成本与 shell 固定 bps 的数值口径统一（P-046）；盘中执行；冲击模型参数标定；报告层的 Web 可视化。

---

## 2. 设计依据

### 2.1 调研结论映射

| 调研发现 | 设计决策 | 引用 |
|---------|---------|------|
| F-1：三键只挂在 `tradability` 子块，默认路径不产生 | D2 在两条评估路径统一注入顶层 `assumptions`（含 off 路径取值） | RESEARCH F-1 / F-2 |
| F-2：`run()` 返回 `{factor: metrics}`，无顶层披露 | D2 保持签名不变，逐因子加法注入 | RESEARCH F-2 |
| F-3/F-4：`reporting.py` 是流水线执行报告，生产侧仅做版本锚点 | D1 新建 `backtest/report.py`，不扩展 `PipelineExecutionReport` | RESEARCH F-3 / F-4 |
| F-5：回测包无 report 模块；`data_contract` 已有披露形态 | D3 采用固定键 + `AssumptionDisclosureError`，不复用 `KnownGap` 表结构 | RESEARCH F-5 |
| F-6：引擎无生产调用方 | D6 报告层提供脚本/测试入口，不等待编排改造 | RESEARCH F-6 |
| F-7：两套成本口径并存且无标注 | D4 `cost_model` 三值枚举，只标注 | RESEARCH F-7 |
| F-8：三键被测试与 p022 golden 固化 | D5 既有键保留、golden 不动，新键只进新测试/新工件 | RESEARCH F-8 |
| F-9：`price_basis` 同名不同义 | D3 增加 `return_price_basis` 消歧 | RESEARCH F-9 |

### 2.2 ADR-0010 三问

| 问 | 回答 |
|----|------|
| 新增抽象是否必要？ | 是。没有 `assumptions` 区块就无法机械判定「披露是否发生」；没有报告层就无法满足「缺失即抛错」。二者分别对应验收①②。 |
| 放哪层？ | Layer-1（运行时模块 `backtest/report.py`）+ 结果键；不引入服务、不新增依赖。 |
| 激活条件？ | engine 每次评估即注入（无条件）；报告层仅在显式调用 `build_report` 时激活。无触发不产生副作用。 |
| 未激活副作用 = 0？ | 是（Step 4 R-1 修正表述）。engine 会模块级 import `build_assumptions`（注入必需，成本固定、无行为副作用）；report 的**汇总/渲染出口**（`build_report` / `render_markdown`）不被 engine import——不调用则零行为变更，与 INV-8 单向依赖一致。 |
| 是否与现有职责重叠？ | 不重叠。`reporting.PipelineExecutionReport` 负责流水线步骤执行；`data_contract.KnownGap` 负责数据字段缺口；本设计负责回测口径事实。 |
| 是否可逆？ | 是。删除 `result["assumptions"]` 注入与 `backtest/report.py` 即回到现状；无数据迁移、无持久化格式变更。 |

### 2.3 职责边界

- **职责内**：`backtest/engine.py` 两处结果构造注入 assumptions；新增 `backtest/report.py`；`backtest/__init__.py` 导出；版本/CHANGELOG；测试与工件。
- **职责外**：`reporting.py`（保持流水线执行报告）；`tradability.CostModel` 数值；shell 容量工具；生产编排接入；P-046 的成本分项口径。
- **不越界**：不改 IC/LS/turnover 公式；不改 `tradability` 子块既有三键的名与值；不改 golden。

---

## 3. 设计决策

### D1｜报告层落点：新建 `backtest/report.py`

**选择**：新增纯函数模块，不修改 `reporting.py`。

- `backtest/report.py` 只依赖标准库与 `backtest.engine` 的结果结构（duck typing），不 import engine（避免循环）。
- 对外两个能力：`build_report(results, ...) -> BacktestReport`、`render_markdown(report) -> str`。
- `reporting.PipelineExecutionReport` 职责不变（流水线步骤执行），也不把回测假设塞进该类。

### D2｜注入点：两条评估路径的结果构造处

在 [engine.py](../../backtest/engine.py) L494-L518（整幅）与 L652-L672（流式）的 `result` 字典构造后、`return` 前注入：

```python
result["assumptions"] = build_assumptions(
    tradability_block=tradability_block,
    alignment=result["alignment"],
    cost_model=("tradability_detailed" if tradability_block is not None
                else "none"),
)
```

- `build_assumptions` 定义在 `backtest/report.py`，engine 单向 import，无循环。
- `run()` 签名与返回类型不变；空因子场景返回 `{}`（无因子即无结果，报告层对空 dict 合法）。

### D3｜`assumptions` 字段契约（5 个必需键）

| 键 | 取值 | 语义 |
|---|---|---|
| `price_basis` | `raw_close` / `raw_adj_ref` / `high_low` / `unspecified` | **输入价格复权基准**（沿用 `tradability.price_basis` 既有语义；无 tradability 时元数据缺失，取 `unspecified`） |
| `return_price_basis` | `close` / `open` | **指标收益的成交价类型**（对齐 `alignment.price_basis`） |
| `turnover_basis` | `effective_long_only` / `raw_positions` | 换手计算口径 |
| `short_leg_unmodeled` | `True` / `False` | 空头腿是否未建模 |
| `cost_model` | `tradability_detailed` / `shell_flat_bps` / `none` | 成本口径标识（只标注） |

- 另含只读透传键（非必需）：`leg_scope ∈ {long_only, long_short}`（on 路径 `long_only`；off 路径 `long_short`——全多空 positions）、`execution_timing`、`pit_status`，用于报告脚注。
- **必需键**由 `REQUIRED_ASSUMPTION_KEYS` 常量固定；报告层校验该常量，不做模糊匹配。
- `short_leg_unmodeled` 语义注（Step 4 R-3）：on 路径 `True` = 空头腿**完全未建模**（无可交易性过滤、无成本）；off 路径 `False` = 空头腿已按全多空对称仓位建模收益（同样无可交易性过滤）。两处 `False/True` 的分界是「是否进 result 的 long_short 收益序列」，不是「是否有可交易性过滤」——后者由 `cost_model` / tradability on/off 表达。
- 为什么是 5 个而非 4 个：验收①的 4 键中 `price_basis` 已被既有 tradability 语义占用；若不加 `return_price_basis`，P-044 的 `alignment.price_basis` 与顶层同名字段将产生二义（RESEARCH F-9）。

### D4｜off / on / shell 三种取值

| 场景 | `price_basis` | `return_price_basis` | `turnover_basis` | `short_leg_unmodeled` | `cost_model` |
|---|---|---|---|---|---|
| tradability off（默认） | `unspecified` | 由 `alignment` 取 | `raw_positions` | `False` | `none` |
| tradability on | `meta.get("price_basis","raw_adj_ref")` | 由 `alignment` 取 | `effective_long_only` | `True` | `tradability_detailed` |
| shell 容量工具 | 不经过本函数 | — | — | — | `shell_flat_bps`（调用方显式传） |

- **依据**：off 路径 [engine.py](../../backtest/engine.py) L437 用 `compute_turnover(positions)`（全多空），与 on 路径的 `effective_long_only` 不同；不得照抄 on 值（RESEARCH U-2 决议）。
- **off 路径为何是 `unspecified` 而非 `raw_close`**：[data_bridge.py](../../backtest/data_bridge.py) L104-L108 只接收并转置调用方传入的 `price_data`，**不携带复权元数据**；`raw_close` 无法从代码事实核实，标注它会把未知事实写成已知。报告层对 `unspecified` 输出脚注「输入价格复权基准未声明」。
- `cost_model="shell_flat_bps"` 只允许由 `build_report(..., cost_model=...)` 显式覆盖，engine 永不产出该值（shell 不被 engine import，RESEARCH F-7）。

### D5｜兼容策略：既有键保留、golden 不动

- `result["tradability"]` 的三键名与值**不变**（[engine.py](../../backtest/engine.py) L469-L472 / L635-L638）。
- p022 golden（[p022_baseline.json](../../tests/golden/p022_baseline.json)）不新增字段、不改字节；新断言只在新测试中做。
- `assumptions` 是加法键；旧消费方按 key 取值不受影响。

### D6｜报告层失败语义：缺失即抛错

```python
class AssumptionDisclosureError(ValueError):
    """回测结果缺少必需 assumptions 键，或值不在词表内。"""
```

- `build_report` 对每个因子校验：① `assumptions` 存在；② 5 个必需键存在且**非 None**（「非空」用 `is None` 判定，禁止 truthiness——否则 `short_leg_unmodeled=False` 会被误判为缺失，Step 4 R-4）；③ 枚举值合法。任一不满足 → 抛错并指明 `factor_name` / 缺失键。
- 负例测试必须覆盖「删掉键」「键值为 None」「枚举越界」三类。
- 不提供 `strict=False` 开关：验收②要求门禁式行为，不给静默旁路。

### D7｜报告输出：dict + markdown 双出口

- `BacktestReport.to_dict()`：`{title, generated_by, factor_count, assumptions_table, factors, warnings}`；`assumptions_table` 按因子列出 5 键，便于机读。
- `render_markdown(report)`：固定章节「假设与限制 / 因子指标 / 口径说明」，`assumptions` 以表格呈现；空因子时输出「无因子」而非空文件。
- 不写文件：落盘由调用方决定（P-039 的 `out/` 工件纪律），报告层保持纯函数、无 I/O。

---

## 4. 接口定义

### 4.1 `build_assumptions`

```python
REQUIRED_ASSUMPTION_KEYS: tuple[str, ...] = (
    "price_basis", "return_price_basis", "turnover_basis",
    "short_leg_unmodeled", "cost_model",
)

def build_assumptions(
    *,
    tradability_block: Optional[Mapping[str, Any]],
    alignment: Mapping[str, Any],
    cost_model: str = "none",
) -> dict[str, Any]:
    """由 tradability 子块与 alignment 构造 5 键 assumptions。

    Raises:
        AssumptionDisclosureError: 枚举值非法或 alignment 缺 return price basis。
    """
```

**回退点**：若 `alignment` 缺 `price_basis`（旧结果注入），回退 `same_close → "close"` 并在 `warnings` 标注；不抛错（保证 P-044 之前的旧结构可读）。

### 4.2 `build_report`

```python
def build_report(
    engine_results: Mapping[str, Mapping[str, Any]],
    *,
    title: str = "Backtest Report",
    cost_model: Optional[str] = None,
) -> BacktestReport:
    """汇总引擎结果为披露报告；逐因子校验 assumptions。

    Raises:
        AssumptionDisclosureError: 任一因子缺必需键/枚举越界。
    """
```

**回退点**：`cost_model` 为 None 时使用各因子自带值；显式传入时覆盖并在 `warnings` 记录来源（供 shell 工具用）。

### 4.3 `render_markdown` 与 `BacktestReport`

```python
@dataclass(frozen=True)
class BacktestReport:
    title: str
    generated_by: str          # "backtest.report:<pkg version>"
    factors: dict[str, dict]   # 标量摘要（可 JSON 序列化；不含 numpy 数组）
    assumptions: dict[str, dict]   # factor -> 5 键
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict: ...
```

`render_markdown` 签名：`def render_markdown(report: BacktestReport) -> str`。

---

## 5. 替代方案

### 5.1 方案 A：新建 `backtest/report.py`（选择）

- 描述：纯函数报告层 + engine 加法注入。
- 优点：职责单一；可独立单测；不触碰 `reporting.py`；不依赖生产编排；可逆。
- 缺点：新增一个模块与一组测试；engine 需 import 报告层的构造器（单向依赖）。
- 选择理由：同时满足验收①②③，且默认数值零漂移。

### 5.2 方案 B：扩展 `PipelineExecutionReport`（否决）

- 描述：给 [reporting.py](../../reporting.py) 的类加 `assumptions` 字段与渲染。
- 优点：复用现有类名与 `to_markdown`。
- 缺点：语义错位（流水线步骤 vs 回测口径）；生产侧该类只做版本锚点（RESEARCH F-4），扩展后仍无调用方；两类报告的字段/生命周期不同。
- 否决理由：会造成「一个类两种报告」的双职责；代价是后续任何报告改动都要同时考虑流水线与回测。

### 5.3 方案 C：只写独立脚本生成报告（否决）

- 描述：不改 engine，仅新增 `scripts/` 脚本读结果并渲染。
- 优点：改动最小。
- 缺点：无法「缺失即抛错」；假设仍可被绕过；报告是否生成取决于是否记得跑脚本。
- 否决理由：不满足验收②的强制语义；代价是把「披露」降级为「可选动作」。

### 5.4 方案 D：engine 级单键 `__meta__`（否决）

- 描述：`run()` 返回 `{factors..., "__meta__": assumptions}`。
- 优点：不重复注入。
- 缺点：现有消费方（health_bridge / drift / 测试）按 `for name, metrics in results.items()` 遍历，保留键会被当作因子；改成新返回类型是破坏性变更。
- 否决理由：破坏性且易触发隐性 bug；代价高于逐因子注入的少量冗余。

---

## 6. 数据结构

```python
ASSUMPTION_KEY_VALUES = {
    "price_basis": ("raw_close", "raw_adj_ref", "high_low", "unspecified"),
    "return_price_basis": ("close", "open"),
    "turnover_basis": ("effective_long_only", "raw_positions"),
    "short_leg_unmodeled": (True, False),
    "cost_model": ("tradability_detailed", "shell_flat_bps", "none"),
}
```

- 枚举以元组常量定义；校验用 `value in tuple`（`True/False` 属布尔，注意 `1 in (True, False)` 为真——校验时先 `isinstance(value, bool)`）。
- `BacktestReport` 为 frozen dataclass；`factors` 只放可 JSON 序列化的标量摘要，不放 numpy 数组（数组留在 engine 原结果）。

## 7. 错误处理

| 错误场景 | 处理方式 | 用户可见信息 |
|---|---|---|
| 因子结果无 `assumptions` | 抛 `AssumptionDisclosureError` | 「factor=<name> 缺少 assumptions 区块」 |
| 缺必需键 | 抛 `AssumptionDisclosureError` | 「factor=<name> 缺少键 `<key>`」 |
| 枚举值越界 | 抛 `AssumptionDisclosureError` | 「factor=<name> 键 `<key>` 值 `<v>` 不在词表」 |
| `short_leg_unmodeled` 传 1/0 | 先做 bool 类型校验，非 bool → 抛错 | 「必须为 bool」 |
| 旧结果缺 `alignment.price_basis` | 回退 `close` + warning | 「alignment 缺 price_basis，按 same_close 回退」 |
| 空结果 `{}` | 合法，生成空报告 | 「无因子」 |

## 8. 不变式（Invariants）

1. **INV-1 强制披露**：`run()` 的每个因子结果都含 `assumptions`，5 个必需键齐全且非空。
2. **INV-2 数值零漂移**：默认路径 `turnover` / `rank_ic_series` / `long_short_returns` / `spread` 与基线逐位相等。
3. **INV-3 既有键不变**：`tradability` 子块的 `price_basis` / `turnover_basis` / `short_leg_unmodeled` 名与值不变。
4. **INV-4 门禁**：报告层缺键必抛 `AssumptionDisclosureError`，无静默旁路。
5. **INV-5 成本只标注**：`cost_model` 不参与任何数值计算；engine 不产出 `shell_flat_bps`。
6. **INV-6 消歧**：`assumptions["price_basis"]` 与 `assumptions["return_price_basis"]` 不得互为同义词；前者取值来自复权基准词表，后者只取 `close`/`open`。
7. **INV-7 golden 不变**：`tests/golden/p022_baseline.json` 字节不变。
8. **INV-8 单向依赖**：`backtest/report.py` 不 import `backtest/engine.py`；engine 可 import 报告层构造器。

## 9. 幻觉抑制审查（Step 4 Review 预检）

### 9.1 设计基于已验证的调研结论

- [x] 所有决策可追溯到 RESEARCH F-1~F-9 / U-1~U-4
- [x] 无未经验证的假设（off 路径取值来自 engine L435-L473 控制流直读）
- [x] 无归因扭曲：不把「报告类存在」当作「披露已发生」

### 9.2 替代方案审查

- [x] 4 个替代方案，各有否决理由与代价（§5）
- [x] 选择方案有明确收益与已知缺点

### 9.3 职责边界审查

- [x] 与 `reporting.py` / `data_contract.py` / P-046 边界清晰（§2.3）
- [x] 不吞并生产编排改造

## 10. 对实施的输入

### 10.1 关键工程约束

- 只改 `backtest/engine.py` 两处结果构造 + 新增 `backtest/report.py` + `backtest/__init__.py` 导出；不改 `reporting.py`。
- 新增测试文件建议 `tests/test_backtest/test_p040_assumption_disclosure.py`（T040-1~T040-10）。
- 默认路径数值对照以 P-044 收口后的 3.12.1 为基线；SHA 对照工件 `out/p040_default_sha.json`。
- 报告工件 `out/p040_report_sample.{json,md}`（由脚本/测试生成，不入包）。

### 10.2 风险与缓解

| 风险 | 缓解 |
|---|---|
| off 路径 assumptions 取值编错（照抄 on） | U-2 已冻结词表；T040-1 专测 off 路径 |
| 新键进入 golden 破坏快照 | 只在新测试断言；golden 字节对比入 T040-9 |
| engine → report 循环 import | report 不 import engine；T040-4 单测从纯净解释器导入 |
| 报告层再次成为无调用方 | 交付 `scripts/` 示例入口 + 测试；生产接入登记 U-1 |
| `price_basis` 语义被误读 | `return_price_basis` 并列 + 文档表 + T040-7 |

## 11. 未决项登记（四元块）与决策矩阵

### 11.1 未决项登记

- **U-1 回测报告层接入生产编排**
  - **判据**：生产管线存在显式调用 `build_report` 的入口，或形成「不接入」的书面裁决
  - **触发条件**：下一次编排改造（P-042 或独立批次）
  - **当前倾向**：本批不接入；报告层以脚本/测试入口交付，避免再次产生「无调用方」模块
  - **证据等级**：E2（RESEARCH F-6）

- **U-2 成本分项口径统一**
  - **判据**：`tradability.CostModel` 与 shell `FEE_BPS` 的差异有口径表与 before/after 读数
  - **触发条件**：P-046 实施时
  - **当前倾向**：本批只标注 `cost_model`，不动数值
  - **证据等级**：E2（RESEARCH F-7）

- **U-3 报告工件格式冻结**
  - **判据**：`BacktestReport` 的 `to_dict` 键集与 markdown 章节在 Step 7 CHECKLIST 中固定，并有 golden 工件
  - **触发条件**：Step 7 立项时
  - **当前倾向**：键集以本文件 §4.3 为准；Step 7 增工件哈希断言
  - **证据等级**：E3（待 Step 9 生成工件）

### 11.2 决策矩阵

不启用：本设计的落点选择可逆（Type-2），删除模块即可回退，无需矩阵。

---

## 12. Step 4 异构复核记录（2026-12-04）

> **异构声明**：§1-§11 由 DeepSeek-V4.1-Flash 会话撰写；本复核由 GLM-5.3-Flash 会话执行 → 异构成立。
> **方式**：① 逐决策对 RESEARCH v1.1 映射核验（§2.1 表逐行回读 RESEARCH F-1~F-9 / U-1~U-4）；② 反方审查（落点/契约/门禁三面）；③ 验收标准覆盖核对（PROGRESS P-040 ①~⑤）；④ 文档内部一致性（三问表 vs D2 vs INV-8；D7 to_dict vs §4.3）。

**结论：PASS_WITH_FIXES**——0×P1 / 1×P2 / 4×P3，全部就地修复：

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P2 | §2.2 ADR-0010 表「report.py 不被 engine import」与 D2「engine 单向 import build_assumptions」自相矛盾 | 三问回答改写：engine import 构造器（必需、无行为副作用）；汇总/渲染出口不被 engine import；与 INV-8 对齐 |
| R-2 | P3 | §4.3 `factors` 注释「原样指标」与「标量摘要」矛盾 | 统一为「标量摘要（可 JSON 序列化）」 |
| R-3 | P3 | off 路径 `short_leg_unmodeled=False` 与 on 路径 `True` 的语义分界未注释，易误读为「有无可交易性过滤」 | D3 补语义注：分界是「是否建模空头收益」，可交易性由 cost_model/tradability 表达 |
| R-4 | P3 | D6「非空」若按 truthiness 实现会误伤 `False` 合法值 | 明确 `is None` 判定 + 禁止 truthiness |
| R-5 | P3 | 透传键 `leg_scope` 未给 off 路径取值 | 补 off=`long_short`（与 D4 全多空 positions 呼应） |

**验收覆盖确认**：①强制区块=D2/D3+INV-1；②强制渲染+负例=D6+INV-4；③cost_model 标注=D4+INV-5；④默认 SHA/golden 不变=D5+INV-2/7+`out/p040_default_sha.json`；⑤全量回归=§10.1。无遗漏。

---

**Review 签字**: _________ 日期: _________
