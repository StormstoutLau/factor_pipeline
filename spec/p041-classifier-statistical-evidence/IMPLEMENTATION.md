# 实施文档：P-041 生产分类决策统计证据接入

---
id: p041-classifier-statistical-evidence-IMPLEMENTATION
type: design
version: 1.1
status: verified
date: 2026-12-04
depends: [p041-classifier-statistical-evidence-DESIGN, p041-classifier-statistical-evidence-RESEARCH]
upstream: docs/PROGRESS.md P-041
---

> **Feature**: 在 `StatisticalClassifier` 抽出 `evidence()`；`AdaptiveFactorClassifier` 在 `(0.40, 0.80)` 仲裁区内用 τ_μ × VR 投票改写诊断标签；`ClassificationResult` 加法暴露读数与来源；编排层接线并产 before/after 快照。
> **创建日期**: 2026-12-04
> **状态**: **verified**（Step 6 异构复核 PASS_WITH_FIXES：0×P1 / 2×P2 / 5×P3 就地修复，记录 §13）
> **Spec 步骤**: Step 5-6
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified；D1-D8 / INV-1~10）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-11）
> **批次档位**: T1 ｜ **包版本**: 3.12.1 → 3.13.1（patch，假设 P-040 先发）｜ **新增依赖**: 0

---

## 1. 实施概述

四层改动：① `modules/statistical_classifier/__init__.py` 新增 `StatEvidence` 与 `evidence()`，`classify()` 改为委托（输出不回归）；② `modules/factor_fingerprint/core/classifier.py` 增加 6 个加法字段、仲裁分支与 `batch_classify(evidence_map)`；③ `pipelines_v2.py` 新增配置开关、为区内因子计算证据、扩展汇总列；④ 新增快照脚本与测试。

关键纪律：`FactorType` 词表不变、`FactorRoutingRecord` 不动、区外零计算、`classify` 早退仍返回 `'static'`（INV-9）。

## 2. 工程细节

### 2.1 技术栈

| 组件 | 技术 | 版本 | 验证状态 |
|------|------|------|---------|
| 语言 | Python | ≥3.9 | ✅ pyproject L10 |
| numpy / pandas / scipy | 运行时 | 2.1.3 / 2.2.3 / 1.15.3 | ✅ `requirements.lock` L626/L704/L1140 |
| 统计实现 | 既有 `StatisticalClassifier`（P-036） | 3.12.1 工作树 | ✅ T036 14 passed |
| 新增依赖 | 无 | — | ✅ |

### 2.2 依赖版本验证

| 依赖 | 声明 | 锁定 | 兼容性 | 验证方式 |
|---|---|---|---|---|
| numpy | `>=1.22.0,<2.2` | 2.1.3 | ✅ | P-039 lock |
| pandas | `>=2.0.0,<2.3` | 2.2.3 | ✅ | 同上 |
| scipy | `>=1.7.0,<1.16` | 1.15.3 | ✅ | 同上 |

零新增依赖；不引入 statsmodels（临界值响应面已在模块内）。

### 2.3 文件结构

```
modules/statistical_classifier/__init__.py   # 改：StatEvidence + evidence()
modules/factor_fingerprint/core/classifier.py # 改：字段 + 仲裁 + batch
pipelines_v2.py                               # 改：配置 + 接线 + 汇总列
scripts/p041_boundary_snapshot.py             # 新增：快照工件
tests/
└── test_p041_classifier_evidence.py          # 新增：T041-1~14
```

## 3. 模块实施

### 3.1 `modules/statistical_classifier/__init__.py`（改）

#### 职责

提供逐列检验读数、面板可检验性与**唯一**的投票判决（DESIGN D3 / INV-8）。

#### 接口签名

```python
@dataclass(frozen=True)
class StatEvidence:
    tau_mu: np.ndarray
    vr_z2: np.ndarray
    is_stationary: np.ndarray
    vr_rejects: np.ndarray
    tau_crit: float
    vote_label: Optional[str]
    eligible: bool
    reason: str

class StatisticalClassifier:
    def evidence(self, factor_data: pd.DataFrame) -> StatEvidence: ...
    def classify(self, factor_data: pd.DataFrame) -> str: ...
    @staticmethod
    def _majority_vote(is_stationary: np.ndarray,
                       vr_rejects: np.ndarray) -> str: ...
```

#### 实施要点

1. `evidence()`：
   - `arr = factor_data.values; T, N = arr.shape`；
   - 早退：`T < self.vr_q * 2 or N < 10` → `eligible=False`，`reason="too_short"` / `"too_few_columns"`，`vote_label=None`，`tau_mu/vr_z2/is_stationary/vr_rejects` 返回 `(N,)` 的 NaN/False 占位，`tau_crit=np.nan`；
   - 正常：复用 `_panel_variance_ratio` → `z2`、`p_vr=2*norm.cdf(-|z2|)`、`vr_rejects=p_vr<alpha`；`tau_df=_compute_panel_df_tau(arr)`；`tau_crit=_df_critical_value(T, alpha)`；`is_stationary=tau_df<tau_crit`；
   - `vote_label=self._majority_vote(is_stationary, vr_rejects)`（把现 L74-L83 逻辑原样搬入，含 `>` 比较与平票→mixed）；
   - **不吞异常**：内部计算异常由调用方（编排层）捕获，`evidence()` 本身只处理形状/早退。
2. `classify()`：`ev=self.evidence(df)`；`if not ev.eligible: return 'static'`（**保留旧早退值**，INV-9）；`return ev.vote_label`。T041-1 对读重构前后。
3. 类型与导入：`from dataclasses import dataclass`、`from typing import Optional, Tuple`（已有 Tuple）。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---|---|
| `classify` 与 `evidence` 各算一遍 VR/DF | `classify` 只调用 `evidence`，无二次计算 |
| 逐列 Python 循环 | 保持既有 numpy 向量化（O(T×N)） |
| 重复构造 `StatisticalClassifier` | 编排层单例持有（§3.3） |
| 早退仍计算数组 | 早退路径直接返回占位数组，不做检验 |

### 3.2 `modules/factor_fingerprint/core/classifier.py`（改）

#### 职责

先验软分类 + 仲裁区判决（DESIGN D2/D4）。

#### 接口变更

```python
@dataclass
class ClassificationResult:
    primary_type: FactorType
    primary_prob: float
    secondary_type: Optional[FactorType] = None
    secondary_prob: float = 0.0
    confidence: float = 0.0
    is_hard: bool = True
    prior_type: Optional[FactorType] = None
    prior_prob: float = 0.0
    tau_mu: Optional[float] = None
    vr_z2: Optional[float] = None
    stat_test_status: str = "not_run"
    label_source: str = "prior"

def classify(self, fingerprint: FactorFingerprint,
             evidence: Optional["StatEvidence"] = None) -> ClassificationResult: ...

def batch_classify(self, fingerprints: Dict[str, FactorFingerprint],
                   evidence_map: Optional[Dict[str, "StatEvidence"]] = None
                   ) -> Dict[str, ClassificationResult]: ...
```

- 顶部：`from typing import TYPE_CHECKING` + `if TYPE_CHECKING: from factor_pipeline.modules.statistical_classifier import StatEvidence`（**运行时不硬依赖**）。

#### 实施要点

1. **先验块保持原样**：L77-L122（NaN→UNKNOWN、`_hard_classify`、`_soft_classify`、`sorted_probs`、`confidence`、`is_hard`）。
2. **记录先验对**：在返回前捕获 `prior_type=primary_type`、`prior_prob=primary_prob`（改写前）。
3. **仲裁（Step 6 R-2 修正 label_source 语义）**：
   ```python
   in_zone = (self.config.dynamic_ar1_threshold < ar1
              < self.config.static_ar1_threshold)
   if evidence is not None and in_zone:
       if evidence.eligible and evidence.vote_label:
           after = FactorType(evidence.vote_label)
           if after is not primary_type:
               primary_type = after
               primary_prob = float(soft_prob[evidence.vote_label])
           label_source = "stat_test"      # 一律标注：最终标签经统计确认
           stat_status = "run"
       else:
           stat_status = "not_testable"
   elif evidence is not None and evidence.eligible:
       stat_status = "run"      # 区外但已计算 → 读数可披露
   else:
       stat_status = "not_run"
   ```
   - `primary_prob` 语义 = 「先验分布中**最终标签**的概率」（DESIGN R-2）；标签未被改写时天然等于原值。不伪造仲裁置信度。
   - `label_source="stat_test"` 在区内 eligible 时**一律**标注（含投票标签与先验 argmax 相同的情形）——否则 `get_classification_summary` 无法区分「区内统计确认」与「区外先验」的同类标签；INV-3 是其子集（任何标签变化 ⇒ stat_test），超集不违反。
   - `is_hard` / `confidence` 保持先验值；`confidence` 语义注（Step 6 R-5）= 先验硬分类 `_compute_confidence(ar1, hard_class)` 的置信度，**非仲裁置信度**（仲裁无概率），报告并列 `label_source` 供区分。
   - `getattr` 防御：`evidence.eligible` / `evidence.vote_label` 均经 `getattr(evidence, "eligible", False)` 读取（缺属性 → not_testable）。
4. **读数**：`tau_mu=float(np.nanmedian(evidence.tau_mu))`、`vr_z2=float(np.nanmedian(evidence.vr_z2))`——**仅当 `evidence is not None and evidence.eligible`**（Step 6 R-4：早退占位数组不取中位数，避免 NaN 伪装成读数）；否则 None。
5. **`batch_classify`**：`evidence_map or {}`，逐因子 `self.classify(fp, evidence_map.get(name))`。
6. **`get_classification_summary`（classifier 版 L222）**：追加 `prior_type` / `tau_mu` / `vr_z2` / `stat_test_status` / `label_source` 列（追加末尾）。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---|---|
| 区外仍算中位数 | 仅当 `evidence is not None and evidence.eligible` 时取 `nanmedian`（Step 6 R-4） |
| 每个因子重建 soft 分布 | 复用既有 `_soft_classify` 一次调用 |
| `FactorType(...)` 字符串解析失败 | 仅接受 `vote_label ∈ {static,dynamic,mixed}`（evidence 保证） |
| 深拷贝结果对象 | 原地构造返回，无复制 |

### 3.3 `pipelines_v2.py`（改）

#### 职责

配置开关、按需计算证据、接线、扩展汇总列（DESIGN D5）。

#### 接口变更

```python
# 顶部 L38 区域
from factor_pipeline.modules.statistical_classifier import StatisticalClassifier

# PipelineV2Config（L506 之后）
enable_stat_evidence: bool = True

# __init__（L1058 区域）
self._stat_classifier = StatisticalClassifier()

# 调用点 L1236
classifications = self._classify_diagnostics(
    fingerprints, descriptions, kwargs, factor_data)

# 方法签名
def _classify_diagnostics(self, fingerprints, descriptions, kwargs,
                          factor_data) -> Dict[str, ClassificationResult]: ...
```

#### 实施要点

1. **关闭开关**：`enable_stat_evidence=False` → 纯统计路径直接 `batch_classify(fingerprints)`，不计算 evidence（INV-7）。
2. **语义融合路径**：保持 `semantic_fusion.classify`；对返回对象显式 `result.stat_test_status = "not_applied"`（DESIGN R-4），`tau_mu/vr_z2` 保持 None。覆盖范围 = 融合分支全部返回（含 `desc` 为空而走 `classifier.classify(fp)` 的因子——Step 6 R-8 补充；该分支不传 evidence，属 U-1 裁决整体不接入）。
3. **纯统计路径（Step 6 R-1 修正：阈值读 config，禁止字面量）**：
   ```python
   evidence_map = {}
   d_thr = self.config.classification.dynamic_ar1_threshold
   s_thr = self.config.classification.static_ar1_threshold
   for name, fp in fingerprints.items():
       ar1 = fp.ar1_median
       if not (d_thr < ar1 < s_thr):   # NaN 比较恒 False → 自然跳过
           continue
       df = factor_data.get(name) if factor_data else None
       if df is None:
           continue
       try:
           evidence_map[name] = self._stat_classifier.evidence(df)
       except Exception as e:
           logger.warning(f"Factor {name}: stat evidence failed - {e}")
   return self.classifier.batch_classify(fingerprints, evidence_map)
   ```
   - 阈值取自 `self.config.classification`（与 `AdaptiveFactorClassifier` 同源），**grep 无字面量 0.40/0.80**（INV-4 机械核验）。
   - `ar1` 为 NaN 时链式比较恒 False → 跳过，与 UNKNOWN 分支无冲突。
   - `factor_data` 为 `{name: DataFrame(T,N)}`（fit 入参），无需转置。
4. **汇总列**（L2297-L2314）：在 `sampling_frequency` 后追加 `prior_type`（`.value if not None`）、`tau_mu`、`vr_z2`、`stat_test_status`、`label_source`；既有列序不动。
5. **`FactorRoutingRecord` 不动**（INV-10）——治理 hook payload 无新增键。
6. **config_hash**：新字段进入 `asdict(self.config)` → `_config_hash()` 必然变化；在 CHANGELOG 与 Step 9 工件中披露（DESIGN R-5）。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---|---|
| 对所有因子跑统计检验 | 仅 `ar1` 在开区间内计算（区外零开销） |
| 每因子 new `StatisticalClassifier` | `self._stat_classifier` 单例 |
| 为诊断重复抽取指纹 | 复用 `fingerprints`（已在 Step 1 得到） |
| 融合路径重复计算 | 融合路径不算 evidence |
| fit 热路径写快照文件 | 快照只在脚本/测试中生成 |

### 3.4 `scripts/p041_boundary_snapshot.py`（新增）

- 构造 3 个确定性合成因子（目标 `ar1≈0.42 / 0.62 / 0.95`，`seed=20261204`），分别调用 `StatisticalClassifier.evidence` + `AdaptiveFactorClassifier.classify`；
- 输出 `out/p041_boundary_before_after.json`（`rows[]`，字段见 DESIGN §6）与同名 `.md` 表；
- 只依赖 `numpy/pandas` 与两个模块，不加载真实数据；可复跑（seed 固定）。

## 4. 接口实施

### 4.1 `evidence()`

```python
def evidence(self, factor_data: pd.DataFrame) -> StatEvidence:
    arr = factor_data.values
    T, N = arr.shape
    if T < self.vr_q * 2 or N < 10:
        reason = "too_short" if T < self.vr_q * 2 else "too_few_columns"
        nan = np.full(N, np.nan)
        return StatEvidence(nan, nan, np.zeros(N, bool), np.zeros(N, bool),
                            float("nan"), None, False, reason)
    if not np.isfinite(arr).any():          # Step 6 R-3：全非有限面板
        nan = np.full(N, np.nan)
        return StatEvidence(nan, nan, np.zeros(N, bool), np.zeros(N, bool),
                            float("nan"), None, False, "non_finite")
    vr, _z1, z2 = self._panel_variance_ratio(arr, self.vr_q)
    vr_rejects = (2 * norm.cdf(-np.abs(z2))) < self.alpha
    tau_df = self._compute_panel_df_tau(arr)
    tau_crit = float(self._df_critical_value(T, self.alpha))
    is_stationary = tau_df < tau_crit
    return StatEvidence(
        tau_mu=tau_df, vr_z2=z2, is_stationary=is_stationary,
        vr_rejects=vr_rejects, tau_crit=tau_crit,
        vote_label=self._majority_vote(is_stationary, vr_rejects),
        eligible=True, reason="ok")
```

**签名一致性**：与 DESIGN §4.1 一致 ✅（含 `non_finite` 分支，对齐 DESIGN D3 reason 枚举与 §4.1 回退点）
**回退点**：早退（形状 / 全非有限）→ `eligible=False` + 占位数组；不抛错。注意判定是 `np.isfinite(arr).any()`（**全**非有限才早退）——真实面板普遍含上市前 NaN，按列含 NaN 属正常，走既有 NaN→False 传播。

### 4.2 `classify()`（统计模块）

```python
def classify(self, factor_data: pd.DataFrame) -> str:
    ev = self.evidence(factor_data)
    if not ev.eligible:
        return 'static'          # 保留 3.12.1 早退语义（INV-9）
    return ev.vote_label
```

**签名一致性**：与 DESIGN §3 D3 一致 ✅
**回退点**：若 `evidence` 抛异常，`classify` 不捕获（由编排层/测试暴露）；编排层另有 try/except。

### 4.3 `AdaptiveFactorClassifier.classify`

**签名一致性**：与 DESIGN §4.2 一致 ✅
**回退点**：`evidence` 对象缺 `eligible` 属性 → `getattr(evidence, "eligible", False)` 视为不可用，`stat_test_status="not_testable"`。

### 4.4 汇总表

**签名一致性**：与 DESIGN §4.4 一致 ✅（追加 5 列，既有列序不动）

## 5. 兼容性

### 5.1 Python 版本兼容

| 版本 | 支持 | 说明 |
|---|---|---|
| 3.9+ | ✅ | `Optional[...]` + `TYPE_CHECKING`；无 `X | Y` 运行期语法 |
| 3.10 / 3.13 | ✅ | 与 lock 目标一致 |

### 5.2 依赖兼容

| 组合 | 兼容 | 验证 |
|---|---|---|
| numpy 2.1.3 + scipy 1.15.3（`norm.cdf`） | ✅ | P-039 lock |
| pandas 2.2.3（`.values` 面板） | ✅ | 既有 T036 |

### 5.3 向后兼容

- `ClassificationResult` 新字段全有默认值，`tests/test_fix1_self_factors_bug.py` L71、`tests/test_p1_fixes.py` L121-L133 等既有构造点不破。
- `StatisticalClassifier.classify` 输出逐例不变（T041-1）。
- `FactorRoutingRecord` / 治理 payload 不变（INV-10）。
- 诊断标签在仲裁区内**会变**——预期行为，CHANGELOG 披露并附快照。
- `config_hash` 全量漂移（新字段）——预期，Step 9 工件记录。

## 6. 错误处理实施

| 错误场景（DESIGN §7） | 异常类型 | 处理代码 | 测试 |
|---|---|---|---|
| T 过短 / N 过小 | 无异常（`eligible=False`） | `evidence()` 早退 | T041-7 |
| 面板非有限 | 计算传播 NaN → `is_stationary=False` | 沿用既有行为；`nanmedian` 容忍 | T041-7 |
| `ar1` 为 NaN | 无（UNKNOWN 分支先返回） | `classify` L79-L84 | T041-8 |
| evidence 缺属性 | 无（按不可用） | `getattr(..., False)` | T041-7 |
| 统计内部异常 | 捕获 → 保持先验 | `_classify_diagnostics` try/except + warning | T041-15 |
| 诊断开关关闭 | 无（unknown 占位） | 既有 `enable_fingerprint_diagnostics` | T041-14 |

## 7. 不变式实施

| 不变式（DESIGN §8） | 实施位置 | 验证方式 |
|---|---|---|
| INV-1 词表 | 未改 `FactorType` | T041-9 |
| INV-2 区外不变 | `in_zone` 判定 | T041-3 |
| INV-3 区内可追溯 | `label_source` + 快照 | T041-4/5/6/11 |
| INV-4 不调参 | 复用 config 阈值 | grep 无新阈值常量 + T041-3 |
| INV-5 向后兼容 | dataclass 默认值 | T041-8 |
| INV-6 路由不变 | 未触碰 L1245 | T041-12 |
| INV-7 可关闭 | `enable_stat_evidence=False` | T041-14 |
| INV-8 单一真值源 | `vote_label` 在统计模块 | T041-1/2 |
| INV-9 classify 不回归 | 委托 + 旧早退值 | T041-1 |
| INV-10 治理 payload | 未改 record | T041-12 |

## 8. 测试策略

### 8.1 单元测试

| 模块 | 测试文件 | 测试数 |
|---|---|---|
| `statistical_classifier.evidence` | `tests/test_p041_classifier_evidence.py` | 4 |
| `AdaptiveFactorClassifier` 仲裁 | 同上 | 6 |
| 编排接线 / 汇总 / 快照 | 同上 | 5 |

| ID | 用例 | 关键断言 |
|---|---|---|
| T041-1 | `classify` 重构不回归 | **内嵌 3.12.1 旧实现参考副本**（VR+DF+投票，~30 行）对读 20 组合成面板（Step 6 R-7：不依赖 git 历史） |
| T041-2 | `evidence` 读数一致 | `tau_mu` / `vr_z2` 与私有方法直算一致；`vote_label` 与 `classify` 一致 |
| T041-3 | 区外不变 | `ar1=0.30/0.85` → 标签同先验，`label_source=prior` |
| T041-4 | 区内 static | stationary & VR rejects → `static` |
| T041-5 | 区内 dynamic | stationary & !VR → `dynamic` |
| T041-6 | 区内 mixed | !stationary → `mixed` |
| T041-7 | 不可检验 | T=8 或 N=5 → `not_testable`，标签保持先验 |
| T041-8 | 向后兼容 | 既有构造点不传新字段仍可用；`ar1=NaN` → UNKNOWN |
| T041-9 | 词表 | `FactorType` 四值集合断言 |
| T041-10 | 汇总列 | `get_classification_summary` 含 5 新列且旧列序不变 |
| T041-11 | 快照工件 | JSON 行含 DESIGN §6 全部字段；md 表头一致 |
| T041-12 | 路由不变 | `execution_pipe_type` 与 `pipeline_mode` 派生一致；`FactorRoutingRecord` 字段集不变 |
| T041-13 | 融合路径 | descriptions 非空 → `stat_test_status="not_applied"` |
| T041-14 | 开关 | `enable_stat_evidence=False` → 与 3.12.1 标签一致 |
| T041-15 | 异常捕获 | monkeypatch `evidence` 抛错 → 编排层捕获 + warning，标签保持先验，fit 不中断 |

### 8.2 集成测试

- `tests/test_pipelines_v2.py`（L151-L153 打印分类）与所有含 `factor_classifications` 的用例全量重跑；区内标签变化按快照核对。
- 全量回归目标：≥2391 passed / 36 skipped / 0 failed。

### 8.3 性能测试

- `out/p041_perf.json`：`evidence()` 在 231×500 与 242×5589 的耗时；预算 ≤1 s/因子（Step 7 定稿）。
- 断言：区外因子不触发调用（用 monkeypatch 计数）。

## 9. 幻觉抑制审查（Step 6 预检）

### 9.1 依赖版本验证

- [x] 零新增依赖；numpy 2.1.3 / pandas 2.2.3 / scipy 1.15.3 与 lock 一致
- [x] 无虚构函数：`_panel_variance_ratio` / `_compute_panel_df_tau` / `_df_critical_value` 均在 3.12.1 存在
- [x] `TYPE_CHECKING` 导入不产生运行期循环依赖

### 9.2 接口签名验证

- [x] `StatEvidence` / `evidence` / `classify` / `batch_classify` 与 DESIGN §4 一致
- [x] `ClassificationResult` 新字段均有默认值，可实现
- [x] `factor_data` 在 `fit` 作用域可用（L1236 调用点在 `fit` 内）

### 9.3 实施与设计对齐

- [x] 模块 ↔ DESIGN D3/D4/D5
- [x] 接口 ↔ DESIGN §4.1-§4.4
- [x] 无设计未覆盖的实施（快照脚本属 §10.1）

### 9.4 低效操作排除

- [x] 区外零计算（主优化）
- [x] 无重复计算（classify 委托 evidence；evidence 单次）
- [x] 无 fit 热路径 I/O
- [x] 无每因子对象重建

## 10. 实施步骤

### Step 1: 统计层读数

- 文件：`modules/statistical_classifier/__init__.py`
- 内容：`StatEvidence`、`_majority_vote`、`evidence()`、`classify()` 委托
- 测试：T041-1/2（先红后绿）

### Step 2: 分类器仲裁

- 文件：`modules/factor_fingerprint/core/classifier.py`
- 内容：6 字段、`classify(evidence)`、`batch_classify(evidence_map)`、classifier 版汇总列
- 测试：T041-3~9

### Step 3: 编排接线

- 文件：`pipelines_v2.py`
- 内容：配置字段、调用点、`_classify_diagnostics` 新签名、汇总列、融合路径覆盖
- 测试：T041-10/12/13/14/15

### Step 4: 快照与性能

- 文件：`scripts/p041_boundary_snapshot.py`
- 内容：合成 3 因子、写 json/md、计时工件
- 测试：T041-11 + `out/p041_perf.json`

### Step 5: 收口

- 内容：全量回归、CHANGELOG 3.13.1（含「boundary zone 内标签变更」与 `config_hash` 漂移）、**七锚点版本回填 = 3.13.1**（Step 6 R-6 补清单）：`pyproject.toml` version、包 `__init__.py` docstring 版本、`config_v2` 版本常量、[reporting.py](../../reporting.py) L40 `pipeline_version`、两处版本测试断言、README 版本、PROJECT_STATUS 版本；grep 旧值 `3.12.1` 零活跃残留
- 测试：全量 0 新增失败 + 版本测试绿

---

## 11. 回退点汇总

| 接口 | 回退点 |
|---|---|
| `evidence()` | 早退 → `eligible=False` + 占位数组，不抛错 |
| `classify()`（统计） | 早退仍返回 `'static'`（INV-9） |
| `AdaptiveFactorClassifier.classify` | `evidence` 缺失/缺属性 → 纯先验行为 |
| `batch_classify` | `evidence_map=None` → 逐因子走原路径 |
| `_classify_diagnostics` | 计算异常 → try/except 保持先验 + warning |
| 配置开关 | `enable_stat_evidence=False` → 全链路回 3.12.1 |

## 12. 未决项（承接 DESIGN §11）

- **U-1** 语义融合路径双判据：本批 `not_applied`。
- **U-2** `factor_lag_days>0`：本批不实现。
- **U-3** 死代码清理：P-042。
- **U-4** 性能预算：Step 7 定稿，Step 9 实测。

---

## 13. Step 6 异构复核记录（2026-12-04）

> **异构声明**：§1-§12 由 DeepSeek-V4.1-Flash 会话撰写；本复核由 GLM-5.3-Flash 会话执行 → 异构成立。
> **方式**：① 版本存在性核验（requirements.lock L626/L704/L1140 + pyproject L6/L10 + P-039 K-6 七锚点惯例）；② 代码锚点核验（statistical_classifier L42-L83/L139/L199、classifier L24-L42/L63-L131、pipelines_v2 L38/L461-L515/L1058/L1236/L1488-L1521/L2297-L2334、fingerprint L27-L32 小写值）；③ 签名可实现性（DESIGN §4 对照，含 Step 4 R-1/R-2 修正口径）；④ 文档内部一致性（示例代码 vs INV-4；label_source vs D4；reason 枚举 vs §4.1）。

**结论：PASS_WITH_FIXES**——0×P1 / 2×P2 / 5×P3，全部就地修复：

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P2 | §3.3 要点 3 示例代码硬编码 `0.40 < ar1 < 0.80`，与同节「阈值复用 config、不新增常量（INV-4）」矛盾——照抄将违反 INV-4 机械核验且阈值与分类器配置脱钩 | 代码改为读 `self.config.classification.*_ar1_threshold`；补 grep 无字面量核验；注明 NaN 链式比较恒 False 自然跳过 |
| R-2 | P2 | 区内标签相同（投票标签 == 先验 argmax）时 `label_source` 保持 `"prior"`——违反 DESIGN D4「区内 eligible → stat_test」语义，报告系统性低估统计证据参与面 | `label_source="stat_test"` 一律标注（标签改写与否）；INV-3 为其子集不违反；补 INV-3 超集说明 |
| R-3 | P3 | `evidence()` 缺 DESIGN D3 的 `non_finite` 早退分支（全 NaN 面板会走正常路径） | 补 `np.isfinite(arr).any()` 检查 → `reason="non_finite"`；注明「全非有限」而非「含 NaN」（真实面板普遍含上市前 NaN） |
| R-4 | P3 | 读数「evidence 可用且非空」中「非空」未定义；早退 NaN 占位经 `nanmedian` 会伪装成读数 | 条件明确为 `evidence is not None and evidence.eligible`；低效排除表同步 |
| R-5 | P3 | 改写后 `confidence`/`is_hard` 保持先验值但语义未披露（`confidence` 是先验硬分类置信度，非仲裁置信度） | 补语义注：报告并列 `label_source` 区分 |
| R-6 | P3 | Step 5「七锚点」未列清单 | 补 P-039 K-6 惯例清单（3.13.1）+ grep 旧值零残留 |
| R-7 | P3 | T041-1「与 3.12.1 逐例一致」缺对照基准机制 | 明确内嵌旧实现参考副本（~30 行）对读，不依赖 git 历史 |

**核验通过项**：零新增依赖 ✅；`FactorType("static"/"dynamic"/"mixed")` 构造可行（枚举值为小写字符串，fingerprint L29-L31）✅；`soft_prob[vote_label]` 键存在（`_soft_classify` 返回三键 dict）✅；`StatEvidence` 位置参数顺序与字段声明一致 ✅；`classify` 委托后早退返 `'static'` 与旧 L56-L57 一致（INV-9）✅；`_majority_vote` 与旧 L74-L83 投票逐行等价（含 `>` 严格大于与平票→mixed）✅；融合分支 desc 为空因子统一 `not_applied`（R-8 说明并入要点 2）✅；`TYPE_CHECKING` 导入无运行期循环 ✅。

**Step 8 裁决回填（2026-12-04，G-5）**：IMPLEMENTATION §6 错误表「统计内部异常」原挂 T041-13（实为融合路径用例）→ 改挂 **T041-15**；§8.1 补 T041-15 行、编排组测试数 4→5（合计 15）；§10 Step 3 测试清单同步。CHECKLIST 派生 G-5 判定：回填落地，测试总数 14→15。

---

**Review 签字**: _________ 日期: _________
