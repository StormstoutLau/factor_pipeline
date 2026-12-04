# P-041 设计 — 生产分类决策统计证据接入（DESIGN）

---
id: p041-classifier-statistical-evidence-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-04
depends: [p041-classifier-statistical-evidence-RESEARCH, p044-signal-return-alignment-DESIGN]
upstream: docs/PROGRESS.md P-041
---

> **Feature**: 生产诊断标签采用「先验阈值 + boundary zone 内形式检验」双判据；`ClassificationResult` 加法暴露 `tau_mu` / `vr_z2` 与来源标识；`FactorType` 词表与执行管道选择不变。
> **创建日期**: 2026-12-04
> **状态**: **verified**（Step 4 异构复核 PASS_WITH_FIXES：0×P1 / 2×P2 / 4×P3 就地修复，记录 §12）
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-11 + 框架修正 + 方案 A-D + U-1~U-5）
> **批次档位**: **T1**（`modules/factor_fingerprint/` + `modules/statistical_classifier/` + `pipelines_v2.py` + `tests/`）
> **包版本**: 3.12.1 → **3.13.1**（patch；若 P-041 先于 P-040 发布则本批 3.13.0、P-040 顺延 3.13.1——两批不可同号）

---

## 1. 设计目标

把 P-041 调研裁决写死为可实施、可审计的设计：

1. **准确定位**：只改「诊断标签 + 报告读数」，**不改执行管道选择**（`pipeline_mode` 唯一决定，v3.4.0 ADR-042）。
2. **双判据**：`0.40 < ar1 < 0.80` 为仲裁区；区内按 `StatisticalClassifier` 的投票语义（τ_μ × VR z2）产出标签；区外保持先验软分类标签。
3. **读数出口**：`ClassificationResult` 加法字段 `tau_mu` / `vr_z2` / `stat_test_status` / `label_source` / `prior_type` / `prior_prob`；`FactorType` 四值不变。
4. **可追溯**：每个进入仲裁区的因子产出 before/after 行（含判定依据），落盘 `out/p041_boundary_before_after.{json,md}`。
5. **不调参**：0.40 / 0.80 与 α=0.05 均沿用现有配置，禁止用标签结果反推阈值。
6. **PIT 不重复定义**：`factor_lag_days=0` 维持；报告只引用 P-044 的 `alignment.pit_status`。

**职责外（不回答）**：执行管道选择；`FactorType` 新增类型；`factor_health` Layer 3 溢价；Little MCAR（P-043）；`factor_lag_days>0` 实现；语义-统计融合路径的双判据（U-1）。

---

## 2. 设计依据

### 2.1 调研结论映射

| 调研发现 | 设计决策 | 引用 |
|---------|---------|------|
| F-2：默认 `soft_boundary=True`，标签来自 sigmoid argmax | D2 以「先验软标签」为 baseline；仲裁区外不改 | RESEARCH F-2 |
| F-3：执行管道由 `pipeline_mode` 唯一决定 | D1 只改诊断标签；INV-6 锁路由不变 | RESEARCH F-3 |
| F-5：`StatisticalClassifier` 已有 τ_μ / VR z2 与投票 | D3 抽出 `evidence()` 复用同一实现，不复制公式 | RESEARCH F-5 |
| F-6：T036 14 passed、标定 PASS | D3 直接复用；T041-1 对读 `classify` 不回归 | RESEARCH F-6 |
| F-7：N>80 爆炸属 Little EM，非本路径 | D7 仅早退契约 + 计时预算，不加 N 护栏 | RESEARCH F-7（Step 2 勘误） |
| F-10/F-11：P-044 已有 PIT 契约 | D6 `factor_lag_days=0` 不变，报告引用 alignment | RESEARCH F-10 / F-11 |
| 死代码 `_is_in_boundary_zone`（±0.10 窄带） | D2 不复用；删除归 P-042 | RESEARCH §4.1-4 / U-1 |
| 验收②③：加法字段 + before/after | D3/D5 结构固定 | PROGRESS P-041 |

### 2.2 ADR-0010 三问

| 问 | 回答 |
|----|------|
| 新增抽象是否必要？ | 是。没有读数出口就无法审计标签来源；没有仲裁区规则就无法区分「先验」与「检验」两类证据。 |
| 放哪层？ | Layer-1 运行时：`statistical_classifier.evidence()`（计算）+ `classifier`（仲裁）+ `pipelines_v2`（编排接线）。 |
| 激活条件？ | 因子 `ar1` 落入 `(0.40, 0.80)` 且 `enable_stat_evidence=True`；区外零计算。 |
| 未激活副作用 = 0？ | 是。区外不调用统计检验；`evidence=None` 时 `classify` 行为与现状逐位一致。 |
| 是否与现有职责重叠？ | 不重叠。`StatisticalClassifier.classify` 保持「直接给标签」；本设计新增 `evidence()` 只给读数，仲裁在 `AdaptiveFactorClassifier`。 |
| 是否可逆？ | 是。关闭 `enable_stat_evidence` 或删除仲裁分支即回到纯先验标签；无数据结构迁移。 |

### 2.3 职责边界

- **职责内**：`statistical_classifier.evidence()`；`classifier` 的仲裁分支与加法字段；`pipelines_v2._classify_diagnostics` 接线；汇总表新列；快照脚本；测试。
- **职责外**：路由（`pipeline_mode`）；`FactorType` 词表；`FactorRoutingRecord` 字段（不动治理 payload）；`semantic_fusion` 内部逻辑；`factor_lag_days`；Little MCAR。
- **不越界**：不改 `_compute_panel_df_tau` / `_panel_variance_ratio` / `_df_critical_value` 的公式；不改 α、vr_q、阈值。

---

## 3. 设计决策

### D1｜角色冻结：诊断标签，不是路由

- `FactorProcessingPipelineV2` 的执行管道仍由 `pipeline_mode` 决定（[pipelines_v2.py](../../pipelines_v2.py) L1239-L1248）。
- 本设计只影响 `factor_classifications` / `get_classification_summary()` / 报告读数。
- **不改** `FactorRoutingRecord`（避免治理 hook 的 `asdict` payload 变化）；新读数从 `factor_classifications` 读取。

### D2｜仲裁区与判决规则

**区间**：`0.40 < ar1_median < 0.80`（开区间；等于阈值视为区外，保持先验标签）。

**区外**：标签 = 先验软标签；若已计算读数，`label_source="prior"`、`reason="outside_zone"`。

**区内**：复用 [statistical_classifier](../../modules/statistical_classifier/__init__.py) L73-L83 的投票语义（映射如下，落点为 `StatEvidence.vote_label`）：

| 条件 | 标签 |
|---|---|
| τ_μ 拒绝单位根（`tau < tau_crit`）**且** VR z2 拒绝（`p_vr < α`） | `static` |
| τ_μ 拒绝单位根 **且** VR 不拒绝 | `dynamic` |
| τ_μ 不拒绝单位根 | `mixed` |

- `α=0.05`、`vr_q=5` 与 `StatisticalClassifier` 默认一致；`tau_crit = _df_critical_value(T, α)`。
- **禁止**：看标签结果调 0.40/0.80/α；阈值只作为先验常量（INV-4）。
- **不复用** `_is_in_boundary_zone`（它的语义是「距阈值 ±0.10 的窄带」，不是整段开区间）；该私有死方法删除归 P-042（U-3）。
- **`reason` 的落点（Step 4 R-6）**：`reason` 是快照行字段（§6），不属于 `ClassificationResult`；D2/D4 中的 `reason="..."` 一律只写入 `out/p041_boundary_before_after.*`，不进 result 对象。

### D3｜计算层：`StatisticalClassifier.evidence()`

新增方法（不改 `classify` 的公开签名与返回值）：

```python
@dataclass(frozen=True)
class StatEvidence:
    tau_mu: np.ndarray          # (N,) 逐列 τ_μ
    vr_z2: np.ndarray           # (N,) 逐列稳健 z2
    is_stationary: np.ndarray   # (N,) bool
    vr_rejects: np.ndarray      # (N,) bool
    tau_crit: float
    vote_label: Optional[str]   # eligible 时由本模块同一投票函数产出 static/dynamic/mixed；否则 None
    eligible: bool              # 面板是否可检验
    reason: str                 # ok | too_short | too_few_columns | non_finite

class StatisticalClassifier:
    def evidence(self, factor_data: pd.DataFrame) -> StatEvidence: ...
    def classify(self, factor_data: pd.DataFrame) -> str:  # 改为委托 evidence()
        ...
```

- `classify` 重构为基于 `evidence()` 的同一投票；T041-1 要求输出与重构前逐例一致（`out/p041_classify_regression.json`）。
- **早退契约（Step 4 R-1 澄清）**：`T < vr_q*2 or N < 10` → `eligible=False, reason="too_short"/"too_few_columns"`。语义分层：① `evidence()` 本身**不产标签**（`vote_label=None`）；② `classify()` 委托后**早退仍返回 `'static'`**（保留 3.12.1 旧语义，满足 INV-9 与 T041-1）；③ 仲裁层（D4）只看 `eligible`——`False` 即保持先验，不受 `classify` 早退值影响。禁止把 `classify` 早退改为其他返回值。
- **投票单一真值源（Step 4 R-3）**：`vote_label` 由 `statistical_classifier` 内部同一投票函数计算（含逐列多数票与平票规则），仲裁层只消费该字段、不重写投票逻辑——否则 INV-8 会退化成「公式一份、判决两处」。

### D4｜仲裁层：`AdaptiveFactorClassifier.classify(fingerprint, evidence=None)`

- 先验标签逻辑不变（软分类 argmax，[classifier.py](../../modules/factor_fingerprint/core/classifier.py) L86-L122）。
- 新增可选参数 `evidence: Optional[StatEvidence] = None`；`evidence=None` → 完全现状（INV-2）。
- 区内且 `evidence.eligible` → 以 `evidence.vote_label` 覆盖 `primary_type`，`label_source="stat_test"`（快照 reason="in_zone_stat_decision"）。
- 区内但 `eligible=False` → 保持先验，`stat_test_status="not_testable"`。
- 区外 → 保持先验，`stat_test_status="run"`（若已算）或 `"not_run"`。
- **`primary_prob` 口径（Step 4 R-2 修正）**：改写标签后 `primary_prob = 先验软分布中仲裁标签的概率`（保持「概率 = 先验对该类型的信心」的 type/prob 配对），同时 `prior_type` / `prior_prob` 记录**先验 argmax 对**（即改写前的 primary_type/prob 原值）。禁止保留先验 argmax 的概率值配在仲裁标签上——那会使 `get_classification_summary` 出现「static + 0.60（实为 mixed 概率）」的错配。不伪造统计置信度：仲裁本身不带概率。

### D5｜编排接线：`_classify_diagnostics` 增加 `factor_data`

- 签名改为 `_classify_diagnostics(fingerprints, descriptions, kwargs, factor_data)`（私有方法）。
- **无 descriptions 路径**：逐因子先判 `ar1` 是否在区；仅对区内因子调用 `statistical_classifier.evidence(df)`，再 `classifier.classify(fp, evidence)`。
- **有 descriptions 路径**（语义融合）：不接入双判据，保持现有 `semantic_fusion.classify`；编排层（`_classify_diagnostics`）对返回对象**显式覆盖** `stat_test_status="not_applied"`（Step 4 R-4：新字段默认值是 `"not_run"`，融合构造点不认识新字段，不显式覆盖会误标 `not_run`），`tau_mu`/`vr_z2` 保持 `None`（U-1）。
- 新增配置 `PipelineV2Config.enable_stat_evidence: bool = True`；关闭时行为回到 3.12.1（INV-7）。
- 受 `enable_fingerprint_diagnostics=False` 控制不变（整体关闭诊断时不计算）。

### D6｜PIT 与因子可得时点

- `factor_lag_days` 仍只允许 0（[engine.py](../../backtest/engine.py) L96）；本设计不新增成交时点定义。
- 报告/汇总如引用时点，只复制 `alignment.pit_status` 与 `alignment.return_price_basis` 原值。
- `factor_lag_days>0` 的语义裁决保持开放（U-2），本批不实现。

### D7｜性能策略：区外零计算 + 早退锁定 + 计时预算

- 区外因子不调用 `evidence()`（主路径零新增开销）。
- 区内因子对整幅 `(T, N_stocks)` 调用向量化实现；`T < 10` 或 `N < 10` 直接 `eligible=False`。
- Step 9 计时工件 `out/p041_perf.json`：单因子 `evidence()` 在 231×500 / 242×5589 两规模上的耗时；预算建议 ≤1 s/因子（Step 7 定稿）。
- 不新增 N>80 拦截（RESEARCH F-7 勘误：该爆炸属 Little MCAR EM，P-043 范围）。

### D8｜配置默认值与影响面

| 配置 | 默认 | 影响 |
|---|---|---|
| `enable_stat_evidence` | `True` | 区内标签可能变化；区外逐位不变 |
| `ClassificationConfig` 阈值 | 0.80 / 0.40 / 0.10 | **不改** |
| `α` / `vr_q` | 0.05 / 5 | 沿用 `StatisticalClassifier` 默认，不暴露新配置 |

默认开启是 P-041 的目的（否则生产仍无统计证据）；影响面以 T041-12/13 与快照工件锁定。

---

## 4. 接口定义

### 4.1 `StatisticalClassifier.evidence`

```python
def evidence(self, factor_data: pd.DataFrame) -> StatEvidence:
    """返回逐列 τ_μ / z2 与面板可检验性；不改变 classify 的返回值。

    Args:
        factor_data: (T, N) 因子面板（行=时间，列=资产）。

    Returns:
        StatEvidence；eligible=False 时各数组仍返回（可能为 NaN），
        调用方不得据此改标签。
    """
```

**回退点**：若面板含非有限值导致 `eligible=False`，返回 NaN 数组与 `reason="non_finite"`；不抛错（保持诊断链路可用）。

### 4.2 `AdaptiveFactorClassifier.classify`

```python
def classify(
    self,
    fingerprint: FactorFingerprint,
    evidence: Optional[StatEvidence] = None,
) -> ClassificationResult:
    """先验软分类 + 可选仲裁区统计判决。evidence=None 时行为与 3.12.1 一致。"""
```

**回退点**：`evidence` 版本不匹配（缺属性）→ 按 `None` 处理并 `stat_test_status="not_testable"`，不抛错。
**依赖方向**：`StatEvidence` 的类型注解用 `typing.TYPE_CHECKING` 导入，运行时不做 `factor_fingerprint → statistical_classifier` 的硬依赖；`classifier.py` 只读属性（duck typing）。

### 4.3 `ClassificationResult`（加法字段）

```python
@dataclass
class ClassificationResult:
    primary_type: FactorType
    primary_prob: float
    secondary_type: Optional[FactorType] = None
    secondary_prob: float = 0.0
    confidence: float = 0.0
    is_hard: bool = True
    # P-041 加法字段（均有默认值）
    prior_type: Optional[FactorType] = None
    prior_prob: float = 0.0
    tau_mu: Optional[float] = None
    vr_z2: Optional[float] = None
    stat_test_status: str = "not_run"   # not_run | run | not_testable | not_applied
    label_source: str = "prior"         # prior | stat_test
```

### 4.4 汇总表新增列

`get_classification_summary()` 追加：`prior_type` / `tau_mu` / `vr_z2` / `stat_test_status` / `label_source`；既有列名与顺序不动（追加在末尾）。

---

## 5. 替代方案

### 5.1 方案 B：先验 + 仲裁区双判据（选择）

- 描述：区外先验、区内统计投票；读数全量暴露。
- 优点：保留经验先验的稳定性；只在高不确定区引入形式检验；可逐因子归因；可逆。
- 缺点：区内标签会变化，需快照与测试迁移；仲裁标签与 `primary_prob` 来源不同（统计投票 vs 先验概率），以 `label_source` 区分、prob 语义=「先验对该类型的信心」（D4 已固定口径）。
- 选择理由：同时满足验收①②③，且不触碰路由。

### 5.2 方案 A：只加读数、不改标签（否决）

- 描述：`ClassificationResult` 只增 `tau_mu` / `vr_z2`，标签不变。
- 优点：零标签漂移，风险最低。
- 缺点：不满足验收③「boundary zone 样本标签变化有 before/after」；统计证据仍不参与决策。
- 否决理由：等于把 P-041 降级为「记录」，未闭合「研究产出 → 生产决策」断点。代价：验收③无法交付。

### 5.3 方案 C：全量用 `StatisticalClassifier.classify` 替代先验（否决）

- 描述：所有因子直接用统计检验标签。
- 优点：口径统一、无先验。
- 缺点：全部标签重写；短样本（如 T=12 的 `UTR_turnover`）临界值 −3.155、标签由 dynamic→mixed（RESEARCH F-7 快照）；丢失先验稳定性；影响面不可控。
- 否决理由：验收要求是「先验阈值 + boundary zone」，不是替换。代价：全量标签迁移与回归风险。

### 5.4 方案 D：让诊断标签决定执行管道（否决）

- 描述：恢复分类器选路。
- 优点：语义上「分类决定处理」。
- 缺点：与 v3.4.0 ADR-042 直接冲突；`pipeline_mode` 是唯一可信来源；会重建已拆除的软路由。
- 否决理由：架构回退，超出 P-041 范围。代价：需新 ADR 与全量消融重跑。

### 5.5 方案 E：在 `classifier.py` 内复制统计公式（否决）

- 描述：把 τ_μ / VR 实现搬进 `factor_fingerprint`。
- 优点：无跨模块依赖。
- 缺点：双份公式（P-036 修正需两处同步）；违反单一真值源。
- 否决理由：重复实现必然漂移。代价：未来统计口径修正需双改双测。

### 5.6 方案 F：默认关闭、opt-in（否决）

- 描述：`enable_stat_evidence=False` 默认，用户显式开启。
- 优点：零默认行为变更。
- 缺点：生产仍无统计证据，P-041 目标未达成；验收④要求「不接入须文档化理由」。
- 否决理由：本批的存在理由就是接入；默认开启 + 区外零变化已把风险限制在区内。代价：需接受区内标签迁移。

---

## 6. 数据结构

- `StatEvidence`：见 §4.1，frozen dataclass，数组形状 `(N,)`，`eligible/reason/tau_crit/vote_label` 为标量。
- `ClassificationResult`：见 §4.3，新增 6 个带默认值字段；既有构造点（classifier L80-L84、pipelines_v2 L1535-L1538）不破。
- 快照行（`out/p041_boundary_before_after.json` 的 `rows[]`）：

```json
{
  "factor": "<name>", "ar1_median": 0.62, "in_zone": true,
  "tau_mu": -2.91, "vr_z2": 2.14, "tau_crit": -2.8736,
  "is_stationary": true, "vr_rejects": true,
  "prior_type": "mixed", "prior_prob": 0.71,
  "after_type": "static", "label_source": "stat_test",
  "reason": "in_zone_stat_decision"
}
```

## 7. 错误处理

| 错误场景 | 处理方式 | 用户可见信息 |
|---|---|---|
| `T < vr_q*2` / `N < 10` | `eligible=False`，保持先验，`stat_test_status="not_testable"` | 快照 `reason="too_short"` |
| 面板全 NaN / 非有限 | `eligible=False, reason="non_finite"` | 同上 |
| `ar1` 为 NaN | 现有 `UNKNOWN` 分支优先；不计算 evidence | `primary_type=unknown` |
| 证据对象缺属性（版本不匹配） | 按 None 处理 | `stat_test_status="not_testable"` |
| `enable_fingerprint_diagnostics=False` | 不产标签（既有 unknown 占位） | 汇总表 `primary_type=unknown` |
| 统计检验内部异常 | 捕获 → 保持先验 + `not_testable`，不中断 fit | logger.warning（含因子名） |

## 8. 不变式（Invariants）

1. **INV-1 词表**：`FactorType` 仍为 `static` / `dynamic` / `mixed` / `unknown` 四值。
2. **INV-2 区外不变**：`ar1 ≤ 0.40` 或 `≥ 0.80` 的因子，标签与 3.12.1 逐位一致。
3. **INV-3 区内可追溯**：任何标签变化必须 `label_source="stat_test"` 且进入 before/after 工件。
4. **INV-4 不调参**：0.40 / 0.80 / α=0.05 / vr_q=5 均为常量；不得由数据或标签结果反推。
5. **INV-5 向后兼容**：`ClassificationResult` 新字段均有默认值，既有构造点与外部读取不破。
6. **INV-6 路由不变**：`execution_pipe_type` 仍只由 `pipeline_mode` 派生；标签变化不影响管道。
7. **INV-7 可关闭**：`enable_stat_evidence=False` 时全链路回到 3.12.1 标签。
8. **INV-8 单一真值源**：τ_μ / VR 公式只在 `modules/statistical_classifier/` 实现一份。
9. **INV-9 `classify` 不回归**：重构后 `StatisticalClassifier.classify` 输出与 3.12.1 逐例一致。
10. **INV-10 治理 payload 不变**：`FactorRoutingRecord` 字段集不变，治理 hook 输出无新增键。

## 9. 幻觉抑制审查（Step 4 Review 预检）

### 9.1 设计基于已验证的调研结论

- [x] 全部决策可追溯到 RESEARCH F-1~F-11 / U-1~U-5
- [x] 双判据映射逐条对齐 `statistical_classifier` L73-L83（Step 2 R-1 修正后）
- [x] 无归因扭曲：不把「统计检验存在」当作「已进入决策」

### 9.2 替代方案审查

- [x] 6 个替代方案，各有否决理由与代价（§5）
- [x] 选择方案明确已知缺点（标签漂移、`primary_prob` 与标签不同源）

### 9.3 职责边界审查

- [x] 不碰路由 / 词表 / 治理 payload / PIT 契约（§2.3）
- [x] 不重复实现统计公式（INV-8）

## 10. 对实施的输入

### 10.1 关键工程约束

- 改动面：`modules/statistical_classifier/__init__.py`（+`evidence`）、`modules/factor_fingerprint/core/classifier.py`（+字段/仲裁）、`pipelines_v2.py`（`_classify_diagnostics` 接线 + 配置 + 汇总列）、`scripts/p041_boundary_snapshot.py`、测试。
- 新增测试：`tests/test_p041_classifier_evidence.py`（T041-1~T041-14）。
- 依赖：`classifier.py` 对 `StatEvidence` 仅用 `TYPE_CHECKING` 注解 + 属性读取；`pipelines_v2.py` 负责实际 import 与传参。
- 工件：`out/p041_boundary_before_after.{json,md}`、`out/p041_classify_regression.json`、`out/p041_perf.json`。
- 默认值：`enable_stat_evidence=True`；现有测试若出现区内标签断言，按快照迁移并在 CHANGELOG 披露。
- 版本：本批 patch（3.13.1，假设 P-040 先发）；CHANGELOG 需列「boundary zone 内诊断标签变更」。

### 10.2 风险与缓解

| 风险 | 缓解 |
|---|---|
| 区内标签迁移破坏既有测试 | T041-2/3/12 + 快照逐因子归因；CHANGELOG 明示 |
| `primary_prob` 被误读为仲裁置信度 | 报告并列 `label_source` / `prior_prob`；文档写明 |
| 长尾面板性能 | 区外零计算 + Step 9 计时（D7） |
| 短样本临界值导致标签翻转 | 沿用 P-036 的 `tau_crit(T)`；快照记录 T；U-4 保留 |
| 语义融合路径漏测 | U-1 显式登记；T041-13 锁定 `not_applied` |
| 统计实现漂移 | INV-8 单一真值源 + T041-1 对读 |
| `config_hash` 漂移（Step 4 R-5） | `PipelineV2Config` 新增 `enable_stat_evidence` → `asdict(config)` 进 `_config_hash()`/治理事件，**全部 pipeline 规格事件的 config_hash 将变化**；属预期，CHANGELOG 与 `out/` 规格工件对比中披露（同 P-039 SHA 登记纪律） |

## 11. 未决项登记（四元块）与决策矩阵

### 11.1 未决项登记

- **U-1 语义-统计融合路径的双判据覆盖**
  - **判据**：`descriptions` 非空时也存在仲裁区裁决与读数，或有「不覆盖」的书面裁决
  - **触发条件**：融合路径出现真实使用方（`semantic_fusion` 被生产调用且 descriptions 非空）
  - **当前倾向**：本批不覆盖，`stat_test_status="not_applied"`；先稳定纯统计路径
  - **证据等级**：E3（RESEARCH U-5）

- **U-2 `factor_lag_days>0` 的因子可得时点**
  - **判据**：`validate_pit` 扩展通过、`alignment` 输出含 lag 语义、测试覆盖
  - **触发条件**：出现「因子在 t+1 才可得」的真实数据源
  - **当前倾向**：维持 `=0`；本批不实现，只引用 `alignment.pit_status`
  - **证据等级**：E2（engine L96 / P-044 DESIGN D3）

- **U-3 死代码 `_is_in_boundary_zone` 清理**
  - **判据**：方法被删除或改名为明确语义并被使用
  - **触发条件**：P-042 工程基线清理时
  - **当前倾向**：本批不复用；删除归 P-042（避免混入无关改动）
  - **证据等级**：E1（全仓 Grep 无调用方）

- **U-4 性能预算定稿与短样本边界**
  - **判据**：`out/p041_perf.json` 两规模读数落定，Step 7 写入预算行；T < 2q 的行为有测试
  - **触发条件**：Step 7 立项 / Step 9 实测
  - **当前倾向**：≤1 s/因子（231×500、242×5589）；T 过短 → `not_testable`
  - **证据等级**：E2 → Step 9 升 E5

### 11.2 决策矩阵

不启用：仲裁区规则与默认值均可逆（关配置即回退），属 Type-2；矩阵留待「是否替换执行管道」类 Type-1 决策。

---

## 12. Step 4 异构复核记录（2026-12-04）

> **异构声明**：§1-§11 由 DeepSeek-V4.1-Flash 会话撰写；本复核由 GLM-5.3-Flash 会话执行 → 异构成立。
> **方式**：① 逐决策对 RESEARCH v1.1 映射核验（§2.1 表逐行回读 F-2/F-3/F-5/F-6/F-7/F-10/F-11）；② 双判据映射对照 `statistical_classifier` L73-L83 与 Step 2 R-1 修正口径；③ 反方审查（仲裁区边界 / prob 语义 / 早退分层 / 融合路径 / 配置哈希）；④ 验收标准覆盖核对（PROGRESS P-041 ①~⑤）；⑤ 文档内部一致性（D3 早退 vs INV-9；D2 reason vs §4.3）。

**结论：PASS_WITH_FIXES**——0×P1 / 2×P2 / 4×P3，全部就地修复：

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P2 | D3「早退**不返回 `static` 标签**」与「classify 委托 evidence + INV-9 输出逐例一致」矛盾——旧 `classify` 早退返回 `'static'`（L56-L57），按字面实现将违反 INV-9 | 澄清三层语义：evidence 不产标签（vote_label=None）；classify 早退**仍返回 'static'**（保 INV-9）；仲裁层只看 `eligible` 不看 classify 返回值 |
| R-2 | P2 | D4「primary_prob 保持先验软概率不变」造成 type/prob 配对断裂：仲裁标签 static 会配上先验 mixed 的 0.60，`get_classification_summary` 展示错配；RESEARCH §6.3 本就要求改写时更新 prob 口径 | 固定口径：`primary_prob` = 先验分布中**仲裁标签**的概率；`prior_type/prior_prob` = 先验 argmax 对；§5.1 缺点行同步 |
| R-3 | P3 | 投票逻辑将由仲裁层重写，与 INV-8「单一真值源」张力（方案 E 否决的理由同样适用于判决逻辑） | `StatEvidence` 增 `vote_label` 字段：投票含平票规则在 statistical_classifier 内一次实现，仲裁层只消费 |
| R-4 | P3 | 融合路径 `stat_test_status="not_applied"` 无设置点：新字段默认 `"not_run"`，融合构造点不认识新字段 | D5 明确编排层对融合返回对象显式覆盖 `not_applied` |
| R-5 | P3 | 新配置字段进入 `asdict(config)` → `_config_hash()`，全部 pipeline 规格事件哈希将漂移，未披露 | §10.2 增风险行：预期变化 + CHANGELOG/工件对比披露 |
| R-6 | P3 | `reason="..."` 出现在 D2/D4 行为描述中，但 `ClassificationResult` 无此字段（reason 属快照行） | D2 明确 `reason` 只进快照工件，不进 result 对象 |

**验收覆盖确认**：①独立 spec 批次裁决双判据+因子可得时点=本文件+D6/U-2（复用 P-044 契约）；②加法字段+词表不变=D4/§4.3+INV-1；③before/after 快照=D2/D5/§6+INV-3；④接入裁决=方案 F 否决留痕+默认开启；⑤全量回归=§10.1。无遗漏。

---

**Review 签字**: _________ 日期: _________
