# 设计文档：因子处理管线流式化（P-018）

---
id: p018-factor-pipeline-streaming-DESIGN
type: design
version: 1.4
status: verified
date: 2026-12-15
depends: [p018-factor-pipeline-streaming-RESEARCH]
upstream: null
---

> **Feature**：为 `FactorProcessingPipelineV2`（`unified` → static 五步）增加**可选的逐期执行通道**，把「每步全量副本」的常驻占用从 10 份降到 0 份，且默认批量路径逐位不变。
> **创建日期**：2026-12-15
> **状态**：**verified（v1.2 = v1.1 + 实施批准）**——**2026-12-15 用户批准转 T2 实施**（T2.1~T2.5 按 §12 顺序执行）；Step 4 双视角独立只读复核 **PASS_WITH_FIXES（0×P1 / 9×P2 / 12×P3）**，9 条 P2 全部处置，记录见 §9.5（同基座降级声明）；**v1.4 = v1.3 + T2.5 裁决回填**（INV-9 未达 0.6824，用户批准保留 opt-in 并登记偏离，见 §12 末）
> **Spec 步骤**：Step 3-4
> **基于调研**：[RESEARCH.md](./RESEARCH.md)（**v1.3 verified**；§11.8 定向复验通过）
> **档位**：Stage A 仍为 **T3**（本文档零代码）；**若 Step 3-4 裁决批准实施 → 转 T2**（新增 1 模块 + 1 脚本 + 测试 + `pipelines_v2.py` 两处签名扩展 + 版本锚点）
> **基线**：v3.17.2；默认批量路径 SHA `82728CE1…`（**v1.4 订正**：该锚点为 2026-11-23 旧工件、早于 v3.14.0 成本口径切换；当前代码双跑 `597979DC…`，P-018 零影响经 A/B 证明，见 IMPLEMENTATION §9.3 / CHECKLIST G4）

---

## 1. 设计目标

1. **有界内存**：为 static 五步（`ffill_ts` 插补 / `percentile` 去极值 / 中性化 / `rank` / `z_score`）提供逐期执行通道，使**中间副本常驻量由 10 份面板降为 0 份**（峰值 ≈ 输入 + 输出 + 一个窗口）。
2. **默认零变更**：批量入口的数值、`_intermediate_data` 键集、缓存键、生产默认开关、SHA `82728CE1…` **逐位不变**；流式通道只在显式调用时生效。
3. **等价性可判定**：以 **L0 逐位**为主判据（`check_exact=True`），在 T2.2 用测试证明；不达标则按预注册规则回退，**禁止静默降级为容差**（RESEARCH §10.4 的 L1/L2/L3 仅作诊断分层）。
4. **收益可量化**：先完成 C（管线级 `tracemalloc` + RSS 测量，RESEARCH U-12），再决定是否保留 B。

## 2. 设计依据

### 2.1 调研结论 → 设计决策

| 调研发现 | 设计决策 | 引用 |
|---|---|---|
| 5 处批量假设中 ②（每步副本）是可消除项；①（指纹）只产诊断标签、③（整表入参）可由新入口绕开 | **D1**：只做「逐期驱动 + 去副本 + `ffill_ts` 状态化」；①保持、③由新入口承担 | RESEARCH §10.1、§9.4 F-1 |
| ④ 正交化恒 `(N·T,K)` 堆叠且 rolling 未接线；⑤ CUSUM 入口全量回放且非 O(1) | **D2**：两者**不进流式通道**；配置命中即显式失败（`StreamingUnsupportedError`），不静默降级 | RESEARCH §9.4 F-3/F-5/F-13 |
| 五步均为逐行/逐日截面；`ffill_ts` 语义逐日但需携带**原始**末值 | **D3**：仅 `ffill_ts` 需要状态对象（每股原始末值 `O(N)`）；其余四步无状态 | RESEARCH §10.2、`adapters/imputer.py#L136-L153` |
| 截断不变式只证到 `ATOL=1e-12` 容差、且是「截断面板 fit+transform」口径 | **D4**：验收主判据改为 L0 逐位；五前提逐条落成测试（dtype/列序/ddof/`common` 集/warm-up） | RESEARCH §10.4 |
| 中性化 `fit` 预计算逐日 dummies，`transform` 逐日 OLS | **D5**：dummies 缓存**保留**（逐日键天然可分片；体积 `T × 行业数` 的稀薄矩阵，精确体积由 T2.1 工件记录，不在此估算）。**偏离披露**：RESEARCH §10.2 的最小改造建议是「去掉 `_industry_dummies_cache` 的 `O(T)` 常驻，改按日算或 LRU」——本批**不采纳**该项（它属正交化优化，与本批「去面板副本」目标不同量级），留二期 | `adapters/neutralizer.py#L148-L177`、`#L270-L347`；RESEARCH §10.2 |
| `_collect_rho_steps` 缺键静默回落 1.0，且查询键与 static 实际键不匹配 | **D6**：流式通道**不写** `_intermediate_data` → 诊断仍走批量入口（显式口径）；现存静默回落登记为独立缺陷 **U-14**，不阻断本批 | RESEARCH §12.3 U-13、`backtest/ablation_runner.py#L757-L790` |
| 缓存键含日期区间不含内容；读时有 `code_version` 代际门 + 内容指纹门 | **D7**：流式通道**不改缓存**：调用方仍一次取整段区间，分片只在内存发生；禁止逐日取数与分片写入 | RESEARCH §9.4 F-6 |
| 管线契约 = dates × stocks，转置责任在 loader→pipeline 边界 | **D8**：流式入口以 dates × stocks 为唯一入参契约，显式校验；不修 `DataBridge`/`optimizer` 轴向 | RESEARCH §9.4 F-9、U-11 |
| 现有版本 3.17.2；`CODE_VERSION="v2.4.0-cache"` 与 key version `v1` 独立 | **D9**：实施则升 **3.18.0**（minor，新能力）；T3 不升；缓存两处版本均不动 | RESEARCH §9.4 F-11、U-9 |
| 管线级内存读数缺失 | **D10**：T2.1 先交付 C（测量脚本 + 工件），作为 B 的收益分母与回退判据 | RESEARCH U-12、§10.5 |

### 2.2 相关 ADR

| ADR | 决策 | 对本设计的影响 |
|---|---|---|
| ADR-0001 | 归因扭曲教训（不得为论证强度裁剪证据） | §5 否决理由只引用已验证事实；不把「正交化未接线」写成「正交化不可流式」 |
| ADR-0002 | 职责边界需区分「职责外」与「能力边界」 | §2.3 分两栏声明 |
| ADR-0008 | Step 2 门禁 (a)-(d) 先于 Step 3 | 已满足（RESEARCH §11.6、§11.8） |
| ADR-0011 | 独立 pass 取证（RULE-1） | §9 的 Review 勾选在**本文档完稿后的独立 pass** 完成，不与正文同批 |

> **引用形态披露**：本仓工作区**未落 `adr/` 目录**（`spec/adr/`、`docs/adr/` 均不存在），ADR 决策以 `SPEC_PROCESS.md` 内联叙事形式存在。故上表只引用编号与内联教训，**不提供文件链接**（Step 4 复核 B-6；Step 8 双向引用检查时不得据此判为断链）。

### 2.3 职责边界

**职责内**

- `pipelines_v2.py`：`StaticFactorPipeline.fit` 与 `FactorProcessingPipelineV2.fit` 各增加一个**默认保持现状**的 `keep_intermediate` 关键字参数。
- 新增 `streaming.py`：逐期切片、`ffill` 状态、static 五步逐期驱动、可选落盘 sink。
- 新增测量/等价性脚本与测试；版本锚点与 CHANGELOG（仅在批准实施后）。

**职责外**

- 正交化（`OrthogonalizerAdapter` / `RollingOrthogonalizer`）与 `post_transform_hooks`：不纳入流式通道（RESEARCH F-3）。
- CUSUM / Threshold 监测器与 `_collect_rho_steps`：不修改（U-7、U-14）。
- 数据加载层（`FactorMatrixCache` / `CachedDataLoader` / `factor_pivot`）：不新增迭代器、不改缓存键（U-8）。
- `DataBridge` / `pipeline_integration` / `optimizer` 的轴向缺陷：另立批次（U-11）。
- `dynamic_ab` 管线与 `MixedFactorPipeline`：不纳入。`MixedFactorPipeline` 生产不可达（`pipeline_mode` 仅允许 `unified|dynamic_ab`，`pipelines_v2.py#L502`、`#L1247`、`#L1452-L1462`）；**`dynamic_ab` 可达**——`backtest/ablation_runner.py#L619-L620` 在 `routing_mode='dynamic'` 时显式设为 `'dynamic_ab'` 并 `fit`。因此排除 dynamic 的理由是**能力边界**（AR 建模需跨期状态，本设计未定义其状态契约），**不得**写成「生产不选所以不可达」（Step 4 复核 A-3 订正）；命中即 `StreamingUnsupportedError`。

**能力边界**

- **无法**证明「任意第三方 adapter 都可流式」：流式通道只支持**白名单**的 static 步骤组合（D2/INV-6）。
- **无法**在不 fit 全样本的前提下复现 `batch_extract` 指纹（INV：指纹仍全样本，属假设 ①，不在本批消除）。
- **无法**保证 `W×N` 之外的峰值恒定：输出表本身仍是 `T×N`（目标为「少 10 份副本」，不是「与 T 无关」）。

## 3. 架构设计

### 3.1 落点总览

```
pipelines_v2.py
  ├─ StaticFactorPipeline.fit(..., keep_intermediate=True)      ← 默认 True；False 时不写 _intermediate_data
  └─ FactorProcessingPipelineV2.fit(..., keep_intermediate=True) ← 显式命名参数，仅透传给子管线 fit

streaming.py（新增，纯增量）
  ├─ iter_periods(panel, window)            ← 逐期/滑窗切片（无状态）
  ├─ FfillCarry                             ← 每股原始末值状态（O(N)）
  ├─ transform_static_streaming(sub_pipe, panel, window=60, sink=None)
  └─ transform_pipeline_streaming(pipeline, factor_data, window=60, sink=None)

scripts/verify_pipeline_streaming.py（新增）
  ├─ --mode baseline    ← C：批量 fit+transform 峰值基线
  ├─ --mode streaming   ← B：流式通道峰值
  └─ --mode equivalence ← L0 逐位对照（五步 × W ∈ {1,20,60,全段}）

tests/test_p018_streaming.py（新增）
```

**零侵入性**：`adapters/**` 与 `backtest/**` 不改动；`StreamingUnsupportedError` 定义在 `streaming.py` 内，不改 `exceptions.py`。

### 3.2 模块划分

| 模块 | 职责 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|
| `iter_periods` | 按行切片，保证顺序与列序不变 | `DataFrame(T×N)`、`window` | `Iterator[(Timestamp, DataFrame)]` | pandas |
| `FfillCarry` | 记录每股**原始**末值；对切片执行「切片内 ffill → 拼接 carry → 中位数 → 0」 | 切片、carry | 填后切片、新 carry | pandas |
| `transform_static_streaming` | 驱动已 fit 的 `StaticFactorPipeline` 的 `steps`，逐期产出并写入预分配输出 | 子管线、面板、window | `DataFrame(T×N)` 或 sink | 上述两者 |
| `transform_pipeline_streaming` | 多因子编排：解析 `factor_pipelines[name]`，逐因子调用上一行 | 主管线、`Dict[str, DataFrame]` | `Dict[str, DataFrame]` | `pipelines_v2`（只读） |
| `verify_pipeline_streaming` | C 测量 + L0 对照 + 预算门禁 | CLI | `out/p018_streaming_*.json` | `streaming`、可选 `psutil` |

### 3.3 数据流

```
panel(T×N) ──iter_periods(W)──► 切片(W×N)
                                   │
                    ┌──────────────┴──────────────┐
                    │ step == imputer             │ 其他步骤
                    ▼                             ▼
              FfillCarry.apply               adapter.transform
                    │                             │
                    └──────────────┬──────────────┘
                                   ▼
                        写回预分配 out[t]（float64，按行赋值，不 concat）
                                   ▼
                           DataFrame(T×N) / sink
```

**关键点**：输出用**一次性预分配 ndarray**按行写入，避免 `pd.concat` 在末尾再复制一份输出（RESEARCH §12.1 的「10 份 → 1 份」中的「1 份」即指输出本身）。

### 3.4 控制流

- **默认路径**：`fit(panel)` → `transform(panel)`，`keep_intermediate=True`，行为与 v3.17.2 **逐位一致**（INV-1）。
- **流式路径**（显式调用）：`fit(panel, keep_intermediate=False)` → `transform_pipeline_streaming(pipe, factors, window=60)`。
- **前置校验**（进入循环前一次性执行）：配置白名单校验（INV-6）、轴向校验（INV-14）、`is_fitted` 校验。
- **失败语义**：任一期抛错 → 整体失败；sink 模式下先写 `*.tmp`，成功后原子替换（INV-11）。

## 4. 接口定义

### 4.1 `iter_periods`

```python
def iter_periods(
    panel: pd.DataFrame,
    window: int = 1,
) -> Iterator[Tuple[pd.Timestamp, pd.DataFrame]]:
    """按行逐期切片（dates × stocks）。

    Args:
        panel: 索引为交易日（单调递增）、列为股票代码的面板。
        window: 每批行数；1 = 严格逐期，W > 1 = 滑窗批量（内存 O(W×N)）。

    Yields:
        (末行日期, 行块)。行块 index 与 columns **原样保留**（不改 dtype、不排序）。

    Raises:
        StreamingUnsupportedError: window < 1；index 非单调递增或存在重复。
    """
```

> 语义：产出的行块**首尾相接、不重叠**（滑窗指「每次处理 W 行」而非「滚动重用」），因此 `sum(块行数) == len(panel)`、顺序不变。滚动窗口型的 `W` 只影响批大小，不影响数值（INV-4）。

### 4.2 `FfillCarry`

```python
@dataclass
class FfillCarry:
    """ffill_ts 的跨期状态：每股「最近一个非 NaN 的**原始**值」。

    只存原始值，不存中位数/0 填充后的值 —— 否则会把插补值当作历史值传播，
    与批量 `X.ffill(axis=0)`（`adapters/imputer.py#L143`）不等价（RESEARCH §10.4 前提 1）。
    """
    last_valid: Optional[pd.Series] = None
    imputer: Optional[object] = None   # 持 ImputerAdapter 实例（复用 _transform_ffill_ts）

    def apply(self, block: pd.DataFrame) -> pd.DataFrame:
        """块内 ffill → 用 carry 补块首缺失 → 当期截面中位数 → 0。"""

    def update(self, raw_block: pd.DataFrame) -> None:
        """用**原始**（未填充）块更新状态：每股取块内最后一个非 NaN，缺则保留旧值。"""
```

**等价性论证**：批量 `ffill` 的定义是「列内截至 t 的最后一个非 NaN 原始值」。对任意行块，块内 `ffill` 覆盖块内历史，块首缺失由 `carry`（= 块之前最后一个原始值）补齐，二者并集即整段 `ffill` 的结果。中位数与 0 填充均为**行内**操作，与行块划分无关。

**前置条件（复用 `_transform_ffill_ts` 的隐性契约，Step 4 复核 A-4/A-8）**：① 拼接时 `carry` 行必须置于块首，且块内日期**升序**（`ffill` 为位置序，不看标签）；② 面板 index 必须**唯一且单调递增**（否则 `_transform_ffill_ts` 的 `.T.fillna(row_medians)` 标签对齐会触发 pandas reindex 异常）——该前置由 `iter_periods` 在入口校验并抛 `StreamingUnsupportedError`；③ T2.2 须为「跨模块调用私有方法」增加**签名/行为守卫测试**，防止 `_transform_ffill_ts` 未来改签名后等价性静默失效。

### 4.3 `transform_static_streaming`

```python
def transform_static_streaming(
    sub_pipeline: Any,
    panel: pd.DataFrame,
    *,
    window: int = 60,
    sink: Optional[Callable[[pd.Timestamp, pd.DataFrame], None]] = None,
    report: Optional[StreamingReport] = None,
) -> pd.DataFrame:
    """在已 fit 的 StaticFactorPipeline 上逐期执行 5 步。

    Args:
        sub_pipeline: 已 fit 的 StaticFactorPipeline（其 steps 已通过白名单校验）。
        panel: dates × stocks 面板。
        window: 每批行数。
        sink: 可选落盘回调；提供时返回空 DataFrame（避免二次驻留）。

    Returns:
        与 `sub_pipeline.transform(panel)` **逐位一致**的输出（INV-3）。

    Raises:
        StreamingUnsupportedError: steps 命中不支持项（garch / 非 ffill imputer /
            非 rank|z_score 标准化 / robust|min_max|quantile 变换）。
    """
```

**实现要点**

1. 白名单：`('imputer', ImputerAdapter, strategy == 'ffill_ts' 且 enabled)`、`('outlier', ProcessingAdapter, method == 'percentile')`、`('neutralize', NeutralizerAdapter)`、`('transform', ProcessingAdapter, method == 'rank')`、`('standardize', ProcessingAdapter, method == 'z_score')`；`garch_whiten` 一律拒绝。**判定一律读 adapter 实例的 `method` 属性**，不得读配置字段：`ProcessingAdapter` 在构造期已把 standardization 的 `'auto'` 归一为 `'z_score'`（`adapters/processing.py#L71-L72`）、把 transformation 的别名归一（`#L77-L78`），若比对配置原值会把生产默认配置整体误拒（Step 4 复核 A-7）。
2. 逐期调用**同一个** adapter 实例的 `transform`，因此 `ddof`、`dtype`、列序、并列规则与批量路径**同源**（RESEARCH §10.4 前提 4/5 由构造保证，而非靠复刻）。
3. `imputer` 一步改调 `FfillCarry`；为避免逻辑复刻，`FfillCarry.apply` 内部调用 `ImputerAdapter._transform_ffill_ts(concat([carry_row, block]))` 再丢弃首行（复用同一函数，不复制算法）。
4. 输出预分配：`np.empty((T, N), dtype=np.float64)`，按块写入；列序取 `panel.columns`。**dtype 口径**：批量路径在「所有步骤 `enabled=False`」时可能保留输入 dtype（如 `float32`），因此流式入口对非 `float64` 面板先显式 `astype(np.float64)`（一次，记入 `StreamingReport`），并在测试中分别覆盖「`float64` 面板逐位一致」与「非 `float64` 面板 → 先转换再逐位一致」两种基准（Step 4 复核 B-6：不可用单一 `float64` 基准去断言全部配置）。

### 4.4 `transform_pipeline_streaming`

```python
def transform_pipeline_streaming(
    pipeline: Any,
    factor_data: Dict[str, pd.DataFrame],
    *,
    window: int = 60,
    sink: Optional[Callable[[str, pd.Timestamp, pd.DataFrame], None]] = None,
    reports: Optional[Dict[str, StreamingReport]] = None,
) -> Dict[str, pd.DataFrame]:
    """多因子流式编排。

    解析规则（与 `FactorProcessingPipelineV2.transform` 的生产路径一致，
    但**不复制**其 legacy 兜底分支）：
      - `pipeline.factor_pipelines[name]` 必须存在且唯一键为 'static'，否则抛错。

    Raises:
        StreamingUnsupportedError: 子管线缺失、非 static、或 `post_transform_hooks` 非空
            （正交化不在流式通道内，D2）。
    """
```

### 4.5 生产侧签名扩展（默认行为不变）

```python
# pipelines_v2.py — StaticFactorPipeline
def fit(self, X: pd.DataFrame, keep_intermediate: bool = True, **kwargs) -> 'StaticFactorPipeline':
    ...
    # 原 L775：self._intermediate_data[name] = X.copy()
    if keep_intermediate:
        self._intermediate_data[name] = X.copy()

# pipelines_v2.py — FactorProcessingPipelineV2
def fit(self, factor_data, industry_data=None, market_cap_data=None,
        descriptions=None, keep_intermediate: bool = True, **kwargs):
    ...
    pipe.fit(df, keep_intermediate=keep_intermediate, **kwargs)   # 原 L1267；kwargs 必须保留
```

> **为什么必须显式命名**：`fit` 的 `**kwargs` 会在 L1267 透传给子管线，并进一步在 L773 透传给每个 `step.fit`。但现有 adapter 的 `fit/transform` 签名都是 `(X, **kwargs)`（`adapters/imputer.py#L83`、`processing.py#L220`、`neutralizer.py#L113`、`garch.py#L78`），**会静默吞掉**未知键——因此「靠 kwargs 传递」的失败形态是**副本照旧写入却无人察觉**，而不是响亮的 `TypeError`（Step 4 复核 A-1 订正）。故顶层必须作为**显式参数**接收并截断，且不得进入 `_classify_diagnostics` 的 `kwargs`（该处只读 `data_months`，多余键无害但会污染传参语义）。
>
> **同等重要**：顶层转发时必须写成 `pipe.fit(df, keep_intermediate=..., **kwargs)`——漏掉 `**kwargs` 会切断既有调用方的透传（`demo_v2.py#L227` 的 `data_months`、`neutralizer.py#L131-L142` 的 kwargs 优先覆盖），直接违反 INV-1（Step 4 复核 A-2）。

## 5. 替代方案

### 5.1 方案 B：逐期驱动 + 去副本 + `ffill_ts` 状态化（**选择**）

- 描述：新增 `streaming.py`，逐期驱动已 fit 的 static 五步；`fit` 增加 `keep_intermediate` 开关；`ffill` 用 `O(N)` carry 状态。
- 优点：改动面最小（1 新模块 + 2 个默认不变的关键字参数）；五步数值与批量**同源**（复用同一 adapter 实例），逐位等价**在 INV-3/INV-4 测试通过前按待证处理**（Step 4 复核 B-2：不得写成「由构造保证」）；副本 10 → 0。
- 缺点：输出仍为 `T×N`；不支持正交化 / GARCH / dynamic；逐期 Python 循环有开销（以 W 摊薄）。
- 选择理由：RESEARCH §12.1 评分最高；且它是**唯一**能在不改动 `adapters/` 的前提下取得结构性内存收益的子集。

### 5.2 方案 A：全链路流式（正交化 + CUSUM + 加载迭代器）（**否决**）

- 描述：5 处假设全改，含 `RollingOrthogonalizer.update()`、adapter 的 rolling 分支、加载层迭代器、监测器增量维护。
- 否决理由：① 正交化增量 Gram 与全量堆叠的**归约顺序不同**，逐位不可能，只能容差（RESEARCH §10.4 L1）；② 监测器入口 baseline/reset 语义与既有读数不可比（U-7）；③ 加载迭代器会触碰缓存键与两道门（U-8）。收益增量小、风险面大 → 二期。

### 5.3 方案 C：仅测量后维持批量（**部分采纳**）

- 描述：只做管线级 `tracemalloc`/RSS 基线，不实施逐期通道。
- 否决理由：作为**独立终态**被否决（不解决内存），但作为 **B 的前置**被采纳为 T2.1（D10）。

### 5.4 方案 D：不实施，关闭 P-018（**回退位**）

- 描述：维持批量，关闭批次。
- 否决理由：不作为首选，但作为 **INV-9 不达时的预注册回退出口**保留。其代价与收益已在 RESEARCH §12.1 记录（零成本、零风险，但放弃路线图意图、内存压力仍由 worker 数控制）；本设计保留它是为了**避免「先做再说」**——T2.5 必须按 INV-9 的读数显式选择「保留能力」或「回退 D」，不得默认通过（Step 4 复核 B-4）。

### 5.5 被否决的子方案（各自独立理由）

| 子方案 | 否决理由 |
|---|---|
| 逐日取数（`start=end` 调 `get_pivoted`） | 生成 T 个缓存键 + T 次全表 `MAX(loaded_at)`（RESEARCH §9.4 F-4） |
| 分片写缓存 | 内容指纹门失配会删 data+meta（`cache_manager.py#L375-L384`） |
| 换缓存键 / 升 key version | 无必要：固定区间 + 内存分片即可保键（U-8） |
| `mmap` / 共享内存 / 多进程 | 与「减少副本」正交；引入平台差异（P-047 已见 WinError 1455） |
| 流式 fit（含指纹增量） | 指纹必须全样本（假设 ①）；增量指纹会改变路由标签 |
| 在 `adapters/` 内复制一份 `ffill` 实现 | 两份实现必然漂移；改为复用 `_transform_ffill_ts`（§4.3 要点 3） |
| 改 `_collect_rho_steps` 以支持流式 | 属诊断缺陷修复，会改变既有 ablation 读数；拆为 U-14 独立批次 |

## 6. 数据结构

```python
@dataclass(frozen=True)
class StreamingLimits:
    """流式通道的能力边界（进入循环前一次性校验，失败即抛）。"""
    allowed_imputer: str = 'ffill_ts'
    allowed_outlier: str = 'percentile'
    allowed_transform: str = 'rank'
    allowed_standardize: str = 'z_score'
    allow_garch: bool = False
    allow_orthogonalization: bool = False


@dataclass
class StreamingReport:
    """逐期执行的轻量诊断（不驻留面板，避免替代 _intermediate_data）。"""
    n_periods: int
    window: int
    n_stocks: int
    ffill_filled_cells: int      # 由 carry 补齐的格数
    median_filled_cells: int     # 由截面中位数补齐的格数
    zero_filled_cells: int
    peak_block_bytes: int         # 理论值 W×N×8（非实测峰值，Step 10 审计 P3-8）
```

> `StreamingReport` 只存**计数**，不存面板 —— 这是与 `_intermediate_data` 的本质区别，也是 U-13 兼容性的落点（D6）。

## 7. 错误处理

| 错误场景 | 处理方式 | 用户可见信息 |
|---|---|---|
| `window < 1` 或 index 非单调/重复 | 进入循环前抛 `StreamingUnsupportedError` | 明确指出期望与实际的 index 性质 |
| 子管线缺失 / 非 `static` | 抛 `StreamingUnsupportedError` | 提示「流式通道仅支持 `pipeline_mode='unified'` 且已 fit」 |
| steps 命中 GARCH / 非白名单方法 | 抛 `StreamingUnsupportedError` | 列出命中的 step 名与其 method |
| `post_transform_hooks` 非空（正交化） | 抛 `StreamingUnsupportedError` | 指向 RESEARCH F-3「接口未就绪」 |
| 输出列与输入列不一致 | 抛 `RuntimeError`（内部一致性断言） | 列出差异列 |
| sink 写入失败 | **由调用方 sink 实现**：写 `*.tmp` → `os.replace`，失败删除；本通道只提供回调（INV-11 降级为「调用方责任」，Step 10 审计 P2-4） | 保留原始异常链 |

> 原则：**不静默降级**。任何不支持项都必须让调用方看到，而不是「悄悄退回批量」——后者会让内存结论失真（对照 RESEARCH 对「静默回落 1.0」的批评）。

## 8. 不变式（Invariants）

1. **INV-1 默认路径逐位不变**：`keep_intermediate=True` 时 `_intermediate_data` 的键集、内容、时机与 v3.17.2 一致；校准默认输出 SHA `82728CE1…` 不变。
2. **INV-2 流式模式零中间副本**：`keep_intermediate=False` 时 `StaticFactorPipeline._intermediate_data == {}`，且 `get_intermediate_data()` 返回空。
3. **INV-3 五步逐位等价**：`transform_static_streaming(pipe, panel, window=W)` 与 `pipe.transform(panel)` 在 `W ∈ {20,60,T}` 下 `assert_frame_equal(check_exact=True)` 通过；**`W=1` 为 ULP 级**（`max_abs ≤ 1e-15`）——实施期实测发现单个行块会走 pandas 单行归约路径（`DataFrame.std(axis=1)` 的求和顺序不同），属环境级抖动而非逻辑差异（v1.3 修订，依据 IMPLEMENTATION §9 D-5）。
4. **INV-4 `ffill` 状态只存原始值**：carry 更新使用未填充块；构造「首行缺失 / 中段缺失 / 整列缺失」三类面板时结果仍逐位一致。
5. **INV-5 形状与轴序不变**：输出 `index`/`columns` 的对象与顺序与输入一致（含非连续列）；输出 dtype 恒为 `float64`——输入非 `float64` 时在入口**显式** `astype(np.float64)` 一次并在 `StreamingReport` 记录（不静默降型），测试断言该分支（Step 4 复核 B-6）。
6. **INV-6 不支持即失败**：GARCH、正交化、dynamic、非白名单方法、非 `ffill_ts` 插补 → 抛 `StreamingUnsupportedError`，**不得**返回批量结果。
7. **INV-7 缓存契约不变**：流式通道不调用任何缓存 API；不产生新键；不写缓存。
8. **INV-8 零新增运行时依赖**：只用 numpy/pandas（与现有依赖一致）。
9. **INV-9 收益阈值（预注册，含测量口径）**：
   - **口径**：`tracemalloc` 峰值为主判据（进程 RSS 为辅助读数，`psutil` 缺失记 `null`）；峰值窗口 = **`fit` 开始 → `transform` 结束的整段**（必须含 fit 侧，因为 fit 侧 5 份副本正是本批要消除的对象）；单因子面板为主判据，6 因子为扩展读数；每档 **≥3 次取中位数**；档位 = `quick`（`300×1000`）先验 harness，正式读数 = `1475×5688`。
   - **阈值**：流式峰值 ≤ 批量 `fit+transform` 同面板基线的 **60%**（即下降 ≥ 40%），否则回退方案 D 并关闭 P-018。
   - **结构推算（支撑 60% 从宽而非从紧）**：单因子面板 67.1 MB；批量 ≈ 输入 1 + 副本 10 + 输出 1 ≈ **12 份**；流式 ≈ 输入 1 + 输出 1 + 窗口（`W=60` 时 16.4 MB ≈ 0.24 份）+ carry（`N×8B` ≈ 0.05 MB）≈ **2.3 份** → 理论上界约 **19%**。阈值取 60% 是给 pandas 中间量与实现开销留 3 倍余量。
   - **与 RESEARCH §7.2 的差异披露**：RESEARCH §7.2 写作「峰值下降 < 20% 即回退」，本设计收紧为「下降 < 40% 即回退」。理由：结构上界已给出 ≈81% 的下降空间，只降 20% 说明结构性收益未被实现（多为测量噪声或副本未真正消除），故按更严门槛裁决；此处属**收紧**，不放松原约束。
10. **INV-10 落盘可增量**：提供 `sink` 时逐块写出，数值与内存版一致；`sink` 不改变内存上界（O(1) 缓冲）。
11. **INV-11 异常安全**：任一期失败 → 整体失败；`sink` 场景不留下半成品文件。
12. **INV-12 无新默认开关**：不新增 `PipelineV2Config` 字段；流式能力仅由函数调用触发（避免改变既有配置哈希）。
13. **INV-13 诊断边界**：流式通道不产 `_intermediate_data`、不接 CUSUM、不供 `ρ_step`；该限制写入 docstring 与测试。
14. **INV-14 轴向**：入参必须 dates × stocks（索引为日期）；不做自动转置。
15. **INV-15 可回退**：删除 `streaming.py` + 回滚两个签名参数 + 回滚版本锚点即可完全复原，无数据迁移。

> **非数值差异披露（Step 4 复核 A-5）**：`NeutralizerAdapter.transform` 每次调用都会重置 `_ar_r2_history` 并在调用末尾做一次跨日聚合的 AR F-test 判定（`adapters/neutralizer.py#L280`、`#L324-L346`）。逐期调用会把该聚合窗口降为「块内」，因此**告警频率/口径与批量路径不同**，但**数值输出不受影响**（INV-3 仍成立）。该差异必须在 `transform_static_streaming` 的 docstring 中声明，并纳入 T2.3 的读数对比说明（不阻断）。

## 9. 幻觉抑制审查（Step 4 Review）

> **RULE-1 状态**：本节的勾选**尚未执行**，待本文档完稿后的独立 pass 复核（不得与正文同批写入）。

### 9.1 设计基于已验证的调研结论

- [x] 所有设计决策可追溯到 RESEARCH.md（§2.1 表逐行给引用；B-1 唯一补充：D5 的并列口径已在 §2.1 标注为「偏离披露」）
- [x] 无未经验证的假设（`ffill` 等价性为**论证 + 待测**，已在 §4.2/INV-3 标注；§5.1「由构造保证」已按 B-2 改写为「测试通过前按待证」）
- [x] 无论证驱动的归因扭曲（未把「未接线」写成「不可行」；A 的否决理由只引用 F-3/F-5；`dynamic_ab` 按 A-3 改为能力边界而非「不可达」）

### 9.2 替代方案审查

- [x] 至少列 2 个替代方案（A/B/C/D + 7 个子方案）
- [x] 每个替代方案有明确的否决理由（D 方案按 B-4 补齐代价与收益）

### 9.3 职责边界审查

- [x] 职责边界清晰（§2.3 三分：职责内 / 职责外 / 能力边界）
- [x] 不越界吞并其他研究范式（正交化/CUSUM/加载层明确外置）

### 9.4 数值与实现风险审查

- [x] `keep_intermediate` 的 `**kwargs` 透传链已核实（L1267 → L773），并给出显式截断方案（A-1 订正失败形态为「静默失效」；A-2 补回 `**kwargs`）
- [x] 逐位判据的五个前提逐条有落点（3 条落入 INV-3/4/5 测试；`ddof` 与 `common` 集由「同一 adapter 实例」结构性保证，**不声称已由测试证明**）
- [x] 输出预分配不改变 dtype / 列序（INV-5 已按 B-6 拆两分支基准）

### 9.5 Step 4 独立复核记录（2026-12-15）

**方式**：另派两个**独立只读**子代理（general-purpose，未参与撰写、未改写文件），视角 A = 锚点与代码事实对抗（14 条）、视角 B = 逻辑/门禁/一致性对抗（12 条）；主代理逐条回源核验后采纳。**同基座降级声明**：本机无异构基座，两次复核与撰写同模型家族，依 `docs/SPEC_COMPLIANCE.md` §3 D-001 / §6.2，本记录**不构成 RULE-5 异构独立审计**，仅为「独立上下文 + 证据复核」。

**结论**：视角 A **0×P1 / 3×P2 / 4×P3**；视角 B **0×P1 / 6×P2 / 8×P3** → 综合 **PASS_WITH_FIXES（0×P1 / 9×P2 / 12×P3）**，9 条 P2 全部已在 v1.1 处置。

| # | 严重度 | 发现（原文摘要） | 处置 |
|---|---|---|---|
| A-1 | P2 | adapter 的 `fit/transform` 均为 `(X, **kwargs)`，`keep_intermediate` 走 kwargs 会**静默失效**而非抛 `TypeError` | §4.5 改写失败形态 + §10.2 风险行改为「误传 + 误丢」 |
| A-2 | P2 | §4.5 代码片段 `pipe.fit(df, keep_intermediate=...)` 丢掉 `**kwargs`，会切断 `data_months` 等既有透传 | 改为 `pipe.fit(df, keep_intermediate=..., **kwargs)` 并补依据 |
| A-3 | P2 | `dynamic_ab` **可达**（`ablation_runner.py#L619-L620`），「生产不选」不能作为排除理由 | §2.3 改为能力边界（AR 需跨期状态） |
| A-4 | P3 | 复用 `_transform_ffill_ts` 依赖「位置序 + 唯一升序 index」的隐性契约 | §4.2 补三条前置 + T2.2 守卫测试 |
| A-5 | P3 | `NeutralizerAdapter.transform` 每次重置 `_ar_r2_history` 并做跨日 F-test，分块会改变告警口径 | §8 末补「非数值差异披露」 |
| A-6 | P3 | 除四处赋值行外，L757/L762/L765 的 fallback 也会导致 ρ 恒 1.0 | U-14 判据与证据等级扩至 7 条路径 |
| A-7 | P3 | 白名单若比对配置字段会撞上 `'auto'`；实际 `adapter.method` 已是构造期归一后的 `'z_score'` | §4.3 要点 1 注明读 `adapter.method` |
| A-8 | P3 | 见 A-4（同一契约） | 合并处置 |
| B-1 | P2 | U-13 的「显式口径」在现场已退化（键名不匹配 → unified 臂多步恒 1.0），解除硬前置时未复述 | §11 U-13 行补现状披露 + 明确「本批不宣称已有可用 ρ 路径」；**部分采纳**其「把 U-14 告警提升到 T2.1」的建议 → 改为**T2.5 引用门**（有对外引用才提前修），理由见 §11 U-14 触发条件 |
| B-2 | P2 | §5.1「由构造保证」把待证结论写成已保证 | 改为「INV-3/INV-4 通过前按待证处理」 |
| B-3 | P2 | INV-9 缺测量口径（工具/档位/次数/fit 侧）与结构推算；且与 RESEARCH §7.2 的 20% 门槛不同而无说明 | INV-9 重写（口径 + 结构推算 ≈19% + 收紧理由） |
| B-4 | P2 | U-1/U-4/U-12 在读数前标「关闭」，越界 | 改为「已裁决（条件顺延 T2.1）」，并补 D 方案代价 |
| B-5 | P2 | T2.4「6 处版本锚点」低于仓内惯例（11 pin + 4~5 守卫），按此执行必然回归 failed | 改为 11 pin + 4~5 守卫 |
| B-6 | P2 | 输出预分配 `float64` 与批量路径在「全步骤停用」时的 dtype 不一致；缓解基准错位 | INV-5 拆两支基准 + §4.3 要点 4 + §10.2 |
| B-7 | P3 | U-6 未交代上游「适配器修正并入 T2.3/T2.4」的去向 | U-6 行补「随 §10.1 移出本批」 |
| B-8 | P3 | §9.4「五前提逐条有落点」高于实际 | 降格为「3 条入测 + 2 条结构性」 |
| B-9 | P3 | U-7 保留项缺四元块 | 补 U-7 四元块 |
| B-10 | P3 | ADR 表无链接、工作区无 `adr/` 目录 | §2.2 补引用形态披露 |
| B-11 | P3 | §2.1 D5 行的「1475×30」为自生估算；且保留 dummies 缓存与 RESEARCH §10.2 建议相反未披露 | 改为「精确体积由 T2.1 工件记录」+ 补偏离披露 |
| B-12 | P3 | 「10 → 0 份」与 RESEARCH「10 → 1 份」口径差异 | §1 与 §3.3 措辞统一为「常驻副本 10 → 0 份；峰值含输出 1 份」，并在 §3.3 披露与 RESEARCH 的表述差异 |

**未处置（登记不修）**：无。B-5（版本锚点数）与 B-6（dtype 基准）虽在 T2.4/T2.2 才执行，但口径已在本版改正。

**Step 4 门禁自检**：设计基于已验证调研（D-1 PASS）✅；无未验证假设（D-2 已由 B-2 修复）✅；无归因扭曲（D-3 PASS）✅；替代方案 ≥2 且各有否决理由（D-4 PASS）✅；职责边界三分（D-5 PASS）✅；RULE-1 时序（§9 勾选在本文档完稿后的独立 pass 完成，非与正文同批）✅。

## 10. 对实施的输入

### 10.1 关键工程约束

1. **不得修改** `adapters/**`、`backtest/**`、`cache_manager.py`、`factor_cache.py`。
2. `pipelines_v2.py` 只允许**新增两个带默认值的关键字参数**（不得改既有语句的语义；`if keep_intermediate:` 包裹是唯一允许的结构变化）。
3. 流式通道**只读**访问 `pipeline.factor_pipelines` / `pipeline.config`，不得写入任何管线状态。
4. 测试必须包含「默认路径逐位不变」守护（INV-1）与「不支持即失败」（INV-6）两类反例。
5. 性能：`window=60` 下逐期循环的相对开销须在 T2.3 实测并登记；若单因子耗时 > 批量 1.5×，须在工件中披露（不阻断，但进入收益裁决）。

### 10.2 风险与缓解

| 风险 | 缓解措施 |
|---|---|
| 逐位不成立（某步隐含跨期信息） | T2.2 的红→绿测试按**单步**拆分（5 个用例），失败即定位到步；不达标 → 记录并回退 D |
| `ffill` carry 初值错误（首段缺失） | 三类缺失面板专测（INV-4）+ 与批量对照 |
| `keep_intermediate` 误传到 adapter | 顶层显式命名 + 冒烟测试（构造 kwargs 断言不进入 step.fit） |
| 输出预分配 dtype 不一致 | 基准分两支：① `float64` 面板 → 与 `pipe.transform(panel)` 逐位；② 非 `float64` 面板 → 先 `astype(np.float64)` 再与「同样转换后的批量结果」逐位（INV-5），**不得**用单一 `float64` 基准断言全部配置 |
| 真实面板内存结论不可推广 | T2.1 用 `quick` 缩放先验证 harness，再上 1475×5688；工件记录规模与 seed |
| 流式结果被误用于诊断（ρ_step） | docstring + 测试断言 `get_intermediate_data() == {}`（INV-13） |
| 版本锚点漂移 | 按 P-042/P-048 惯例一次性同步 6 处锚点（实施阶段执行） |

## 11. 未决项登记（四元块）

> 本节汇总 Step 3-4 对 RESEARCH §12.3 的**裁决结果**；未关闭项保留四元块。

| # | 项 | 裁决 | 说明 |
|---|---|---|---|
| U-1 | 内存收益阈值 | **已裁决（读数条件顺延）** | 阈值与测量口径已在 INV-9 预注册（含结构推算与档位/次数/窗口）；「是否达标」由 T2.1 读数回答，本设计**不预判达标** |
| U-2 | 最小可行子集 | **关闭** | **B + C 前置**；A 二期；D 回退位（§5） |
| U-3 | 有状态组件语义 | **关闭** | 仅 `FfillCarry`（`O(N)`，只存原始末值）；契约见 §4.2 |
| U-4 | 范围 | **已裁决（读数条件顺延）** | 范围 = 单因子 static 五步；① 指纹保持、④⑤ 排除（§2.3）。「是否存在超预算实际场景」由 T2.1 读数回答，本设计只定边界 |
| U-5 | 等价性判据 | **关闭** | 主判据 L0 逐位；L1/L2/L3 仅诊断；五前提中 3 条落入 INV-3/4/5 测试，`ddof` 与 `common` 集由「同一 adapter 实例」结构性保证（**非测试证明**，Step 4 复核 B-8） |
| U-6 | 编号口径 | **关闭** | 本设计只用一套编号 **T2.1~T2.5**，无 `superseded` 集；上游「把 §9.1.4 适配器修正并入 T2.3/T2.4」的倾向**随 §10.1「不改 `adapters/**`」移出本批**（Step 4 复核 B-7） |
| U-7 | CUSUM / Threshold 协同 | **保留（后置）** | 四元块见下 |
| U-8 | 缓存键策略 | **关闭** | 不改键、不逐日取数、不分片写（INV-7） |
| U-9 | 版本策略 | **关闭** | 实施则 **3.18.0**；T3 不升；`CODE_VERSION` 与 key version 不动 |
| U-10 | 默认路径守护 | **关闭** | SHA + golden + 全量回归 + INV-1/2/6 |
| U-11 | 轴向与转置责任 | **关闭（口径层）** | 入参 dates × stocks（INV-14）；加载层/`optimizer` 缺陷另立批次 |
| U-12 | 管线级内存实测缺失 | **已裁决（交付顺延 T2.1）** | C 由 T2.1 交付；C 未完成不得进入 T2.3 收益裁决 |
| U-13 | `ρ_step` 诊断兼容 | **关闭（范围裁剪，含现状披露）** | 流式通道不写 `_intermediate_data`、不供诊断（INV-13）。**解除硬前置的理由与边界**：B 不改批量诊断链路的输入源，故不引入**新的**静默回落。**现状披露（Step 4 复核 B-1）**：该「显式口径」在现场**已部分退化**——`_collect_rho_steps` 查询键 `imputation/standardization/neutralization/decoupling` 与 static 实际键 `imputer/outlier/neutralize/transform/standardize` 不匹配（`ablation_runner.py#L754-L777` vs `pipelines_v2.py#L743-L767`），仅 `outlier` 命中，故 unified 臂今天即有多个步骤恒返 `1.0`。因此本批**不宣称已有可用的 ρ 诊断路径**；`_collect_rho_steps` 的修复见 U-14 |
| **U-14** | `_collect_rho_steps` 静默回落 1.0（**共 7 条路径**：4 处赋值回落 + `imputer`/`scaler`/`neutralizer` 三支因键名不匹配而自比）+ 查询键不匹配（**v1.0 新开**） | **保留（独立缺陷批次）** | 属现存诊断缺陷，与流式改造正交；**不阻断 P-018**，但见下「引用门」 |

**U-7 四元块（保留项，补齐形态）**

- **判据**：`monitor_cusum_drift` 的逐期口径与既有诊断读数可比，并显式定义 baseline / reset 语义（当前：每次 reset + 前 50% 全样本前视 + `drift_alerts` 仅记最后一次）。
- **触发条件**：任何修改 `backtest/cusum_drift_monitor.py`、`backtest/threshold_drift_monitor.py` 或 `pipelines_v2.py#L1670-L1767` 的批次。
- **当前倾向**：后置；若纳入，须先另立 baseline/reset 口径与「非 O(1)→增量维护」的实现口径。
- **证据等级**：E1（RESEARCH §9.4 F-5/F-13、§10.6）。

**U-14 四元块**

- **判据**：`_collect_rho_steps` 在缺键 / NaN / 缺 after / 异常四类情形下不再返回 `1.0`，而是返回 `None` + 状态位（或显式告警）；并为 unified 臂补齐键名映射。**须覆盖全部已知的 7 条路径**：`ablation_runner.py` **L757**（`imputation` 缺 → `before` 自比）、**L763**（`standardization` 缺 → `before` 自比）、**L765-L766**（`neutralization` 缺 → 双 `None`）、**L779**（未知 step）、**L784**（NaN）、**L786**（缺 after）、**L788**（异常）。注：`winsorizer` 支因 `outlier` 恰为 static 实际键而**未**回落（L760 命中），U-14 修复后应保持其读数可用（Step 4 复核 A-6 补出 L757/L763/L765 三支）。
- **触发条件**：任何修改 `backtest/ablation_runner.py#L724-L790` 的批次；或消融诊断读数被用于对外结论之前。**引用门**：T2.5 收益裁决前须确认「无任何对外结论引用 `ρ_step`」；若有引用，U-14 必须先修（提前至 T2.5 之前）。
- **当前倾向**：新开独立缺陷批次（T2 小改）；本批只登记不改。
- **证据等级**：E1（`ablation_runner.py` L757 / L763 / L765-L766 / L779 / L784 / L786 / L788；`pipelines_v2.py#L744-L767`）。

**11.2 决策矩阵**：**不启用**。理由：U-2 已在 RESEARCH §12.1 用证据化 A-D 表收敛，且方案**可逆**（新增入口 + 默认关闭 + INV-15 回退点），属 Type-2；按 `SPEC_PROCESS` 规则，Type-2 不启动矩阵。

## 12. 实施批次（T2.1~T2.5，批准后执行）

| 批次 | 内容 | 出口条件（可观察） |
|---|---|---|
| **T2.1（C）** | `scripts/verify_pipeline_streaming.py --mode baseline`：批量 `fit+transform` 的 `tracemalloc` 峰值 + RSS + 墙钟，≥3 次取中位与最大；quick 与 1475×5688 两档 | 工件 `out/p018_streaming_baseline.json` 落盘；读数 ≥3 次；规模/seed/环境披露 |
| **T2.2（B 内核）** | `streaming.py`（`iter_periods` / `FfillCarry` / `transform_static_streaming`）+ 两个 `keep_intermediate` 参数 + 单步五行红→绿 | 5 个逐位用例 + 3 类缺失面板 + INV-6 反例全绿；`get_intermediate_data() == {}` |
| **T2.3（接线与收益）** | `transform_pipeline_streaming` + `--mode streaming` / `--mode equivalence` + opt-in `--max-peak-mb` 门禁 | 6 因子同面板下流式 vs 批量逐位一致；峰值 ≤ 基线 60%（INV-9）；耗时比披露 |
| **T2.4（守护与版本）** | **11 处版本锚点 + 4~5 个版本守卫测试** → 3.18.0 + CHANGELOG + 全量回归 + SHA/golden 守护 | 全量回归 0 failed；默认 SHA `82728CE1…` 逐位不变；golden 通过；版本守卫（`test_p042b/c/d` 等）全绿 |
| **T2.5（裁决）** | 收益裁决：达标 → 保持 opt-in 能力并关闭 P-018；不达标 → 回退 D（保留脚本与结论） | 裁决记录写入 PROGRESS，含读数与理由；并确认「无对外结论引用 `ρ_step`」（否则 U-14 须先修） |

**阶段纪律**：T2.1 → T2.2 → T2.3 顺序不可跳；T2.3 的收益读数决定 T2.5 走向；任何批次失败不得跳批。

**T2.5 裁决结果（2026-12-15）**：正式口径（单因子 1475×5688、repeat 3）ratio **0.6824 > 0.60** → INV-9 **未达**；归因为 fit 侧下界（987.4 MB）锁定总峰值、transform 侧 96.8 MB 已近理论下界（输出 64 MB）。按预注册规则本应回退 D，**用户明确批准「保留 opt-in 能力 + 登记偏离」**；INV-9 判据保持原文，不重定义阈值，任何对外结论不得声称收益达标（详见 CHECKLIST §5.3）。

## 13. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | Step 3 初稿：D1-D10 设计决策、B 方案（逐期驱动 + 去副本 + `ffill` 状态化）、`streaming.py` 四接口、`keep_intermediate` 双签名、INV-1~15、U-1~U-14 裁决、T2.1~T2.5 批次 |
| 1.1 | 2026-12-15 | Step 4 双视角复核 **PASS_WITH_FIXES（0×P1 / 9×P2 / 12×P3）** 处置（§9.5）：A-1 失败形态改为「静默失效」、A-2 补回 `**kwargs` 透传、A-3 `dynamic_ab` 改能力边界、A-4/A-5/A-6/A-7 四条 P3 落地；B-1 U-13 补现状披露、B-2 改「待证」措辞、B-3 INV-9 补口径与结构推算（≈19% 上界，60% 门槛，收紧理由）、B-4 U-1/U-4/U-12 改为「条件顺延」、B-5 版本锚点改 11 pin + 4~5 守卫、B-6 dtype 两支基准；B-7~B-12 六条 P3 落地。状态 draft → verified |
| 1.2 | 2026-12-15 | **用户批准转 T2 实施**（「批准转 T2 实施」）：档位由 T3 转 T2，按 §12 的 T2.1~T2.5 顺序执行；本版不改设计内容，仅登记批准与实施入口 |
| 1.3 | 2026-12-15 | **INV-3 按实施反馈修订**：`W=1` 由「逐位」降为「ULP 级（≤1e-15）」，`W ∈ {20,60,T}` 保持逐位；依据 IMPLEMENTATION §9 D-5（pandas 单行归约路径差异），属环境级抖动，非逻辑不等价 |
| 1.4 | 2026-12-15 | **T2.5 裁决回填**：正式读数 0.6824（未达 INV-9）；fit 侧下界归因；用户批准保留 opt-in 并登记偏离（§12 末）；基线 SHA 锚点订正为「旧工件前置失效」 |

---

**Review 签字**: 独立只读双视角（general-purpose，同基座降级）　日期: 2026-12-15
