# P-043 设计 — S1 Little 输入契约与 N>80 护栏（DESIGN）

---
id: p043-little-input-contract-DESIGN
type: design
version: 1.2
status: verified
date: 2026-12-05
depends: [p043-little-input-contract-RESEARCH, p036-statistical-caliber-DESIGN, p036-statistical-caliber-FOLLOWUP-U6-U7]
upstream: docs/PROGRESS.md P-043
---

> **Feature**: `MissingTypeDiagnoser._little_mcar_test` 增加 **N>80 工程护栏**（有缺失时返回不可检验契约 + `RuntimeWarning`），并把 docstring 契约从「列为资产」修正为「列=变量（因子宽表）」，S1 输出 `little_mcar_status='not_testable'`；`N≤80` 路径与 J2 标定零变更。
> **创建日期**: 2026-12-05
> **状态**: **verified**（Step 4 异构复核 PASS_WITH_FIXES：0×P1/0×P2/4×P3 就地修复，记录 §14；**v1.2**：Step 8 CHECKLIST 复核回填——§2.1 补 F-4/F-5 引用（R-1）、D5 补语言结构（G-2）、D7/§13 七→八锚点（G-3））
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-10 + 方案 A/A′/B/C + U-1~U-5）
> **批次档位**: **T1**（`modules/factor_imputer/` + `modules/endogeneity_check/` 文档 + `tests/`）
> **包版本**: 3.13.1 → **3.13.2**（patch；行为变更：N>80 从「慢算」→「不检验」）

---

## 1. 设计目标

把 RESEARCH 的裁决写死为可实施、可审计的设计：

1. **护栏**：`N > 80` 且有缺失 → 立即返回五键不可检验契约，不进入精确 EM。
2. **顺序**：护栏位于 `n_missing == 0` 早退**之后**、`_em_estimate` **之前**（完全观测数据必须仍得 `p=1`）。
3. **契约**：docstring 明确「行=时间，列=变量；S1 只接受因子宽表 `(T, N_factors)`」，并声明 80 为**工程预算**而非统计常数。
4. **零漂移**：`N≤80` 全部分支（N<2 / 无缺失 / 奇异模式 / 单模式缺失 / 正常）键与数值逐位不变；J2 标定（N=10）读数不变。
5. **可披露**：`RuntimeWarning` 携带 N 与阈值；S1 的 `not_testable → MAR/0.3` 回退链路写入 docstring；CHANGELOG 明示行为变更。

**职责外（不回答）**：Little 统计量 / df 公式 / α / EM 算法；J2 标定重跑；`MissingImputationModule` 交付链（P-045 M-13）；S1 包装完整 `diagnose()` 的性能优化；股票宽表的抛错策略（U-3 维持 warning+not_testable）。

---

## 2. 设计依据

### 2.1 调研结论映射

| 调研发现 | 设计决策 | 引用 |
|---|---|---|
| F-6：N≈110 才出现 10× 跳变；N≤100 <1.5 s | D1 取 80 为预算阈值（预注册 + 1.37× 余量），拒绝 A′（100） | RESEARCH F-6 / §4.2 |
| F-8：`n_missing==0` 早退 0.000 s | D2 护栏必须在其之后（INV-2） | RESEARCH F-8 |
| F-7：`_group_by_missingness` 242×5589 仅 21.5 ms | D3 护栏分支保留 `patterns` 真实计数 | RESEARCH F-7 |
| F-3：S1 由 p 有限性映射 status；NaN → MAR/0.3 | D6 不改 S1 代码，只补 docstring 披露 | RESEARCH F-3 |
| F-2：docstring 写「列为资产」 | D5 三处契约同步修正 | RESEARCH F-2 |
| F-9：既有测试与标定 N≤80 | D7 零漂移 + J2 不变 | RESEARCH F-9 |
| F-10：当前 3.13.1、模块无 logger | D4 用 `RuntimeWarning`；D7 版本 3.13.2 | RESEARCH F-10 |
| F-4：全仓消费方仅 4 处且生产默认关；F-5：真实输入 242/500/5589 列远超预算 | 支撑 D1 护栏必要性与 D3「警告不抛错」（变更面可控，Step 8 R-1 补编号引用） | RESEARCH F-4 / F-5 |

### 2.2 ADR-0010 三问

| 问 | 回答 |
|----|------|
| 新增抽象是否必要？ | 否——仅新增一个模块级常量 + 3 行早退分支，无新类/新接口。 |
| 放哪层？ | Layer-1 诊断层：`modules/factor_imputer/core/missing_diagnoser.py`（检验实现唯一处，INV-7）。 |
| 激活条件？ | 输入 `(T, N)` 中 `N > 80` 且 `n_missing > 0`；其余条件零变更。 |
| 未激活副作用 = 0？ | 是。N≤80 走原路径，逐位可比（T043-6 守护）。 |
| 是否与现有职责重叠？ | 不重叠。护栏不改变检验结论，只声明「此规模不检验」。 |
| 是否可逆？ | 是。删除常量 + 3 行分支即回滚；无数据结构/签名变更。 |

### 2.3 职责边界

- **职责内**：`_little_mcar_test` 的 N 护栏与 docstring；`MissingTypeDiagnoser.diagnose` 输入契约 docstring；`MissingnessMechanismChecker.diagnose` 的语义披露 docstring；新增测试。
- **职责外**：Little 公式、EM 实现、`total_df` 口径、α=0.05；`_little_mcar_test_simplified` 的包装方式（M-13）；`MissingImputationModule`；真实矩阵探针（P-047）。
- **不越界**：不改 `_group_by_missingness` / `_em_estimate`；不改 S1 返回键（仅文档）；不改 `calibrate_little` 参数。

---

## 3. 设计决策

### D1｜阈值：模块级常量 `_LITTLE_MAX_N = 80`

- 位置：`missing_diagnoser.py` 模块顶部（`imports` 之后、`class MissingTypeDiagnoser` 之前）。
- 注释必须写明：**工程预算（精确 EM 成本），非统计常数**；依据 RESEARCH F-6（N=80 1.05 s / N=110 11.6–18.8 s / N=120 194.9 s）。
- 不放入 `__init__` 参数：避免调用方自定义阈值造成「同一检验两套口径」（INV-7）。
- 测试与文档可直接引用常量，避免字面量漂移。

### D2｜插入点与早退顺序（唯一正确位置）

```python
T, N = data.shape
if N < 2:                       # 现有（L354-357）——保持
    ...
n_missing = int(np.isnan(data).sum())
if n_missing == 0:              # 现有（L359-363）——必须优先于护栏
    ...
# ── 新增：N 护栏（仅在「有缺失」语义下生效）──
if N > _LITTLE_MAX_N:
    ...                         # 见 D3
# ── 以下不变 ──
mu, sigma = self._em_estimate(data)   # 现有（L365）
```

- **理由**：`n_missing == 0` → `p=1` 是「完全观测」的平凡 MCAR；若护栏在前，N=81 无缺失会被误判不可检验（RESEARCH F-8 实测 0.000 s 走早退）。
- **行锚点**：插入于 [missing_diagnoser.py](../../modules/factor_imputer/core/missing_diagnoser.py#L363-L365) 之间。

### D3｜返回契约：五键同形 + 真实 `patterns`

```python
warnings.warn(
    f'Little MCAR skipped: N={N} exceeds exact-EM budget '
    f'(N<={_LITTLE_MAX_N}); mark not_testable instead of blocking.',
    RuntimeWarning,
)
return {
    'statistic': float('nan'),
    'p_value': float('nan'),
    'df': 0,
    'patterns': len(self._group_by_missingness(data)),
    'is_mcar': False,
}
```

- **五键同形**：与 N<2 / `total_df<1` 分支完全一致，调用方无需分支。
- **`patterns` 真实计数**：成本 21.5 ms（242×5589）；保留可诊断性（区别于 `patterns=0` 的「无变量」情形）。
- **`is_mcar=False`**：语义为「**未通过检验**」，不是「拒绝 MCAR」；须在 docstring 明示（N-3）。
- **不抛异常**：诊断器契约是「不阻塞」；抛错会打断 S1 全链路（D4）。

### D4｜告警：`RuntimeWarning` + 固定消息模板

- 模块无 logger（仅 `import warnings`，L7）；使用 `warnings.warn(..., RuntimeWarning)`。
- 消息必须含：`N=<实际值>`、`N<=80`（常量插值）、`not_testable`。测试以 `pytest.warns(RuntimeWarning, match='Little MCAR skipped')` 锁定。
- 不在每次调用去重（无全局状态）；demo/真实宽表每次触发正是期望行为。

### D5｜docstring 契约修正（三处，机械可检）

| 位置 | 现状 | 改为 |
|---|---|---|
| `MissingTypeDiagnoser.diagnose`（L34-37） | 「因子数据，行为时间，列为资产」 | 「行为时间，**列为变量**；S1 只接受**因子宽表 `(T, N_factors)`**，不得传股票宽表 `(T, N_stocks)`」 |
| `_little_mcar_test`（L346-350） | 「(T, N) numpy array」 | 增加：`N<=80`（精确 EM 工程预算）；`N>80` 有缺失 → 不检验（p=NaN/df=0/is_mcar=False）+ RuntimeWarning；`is_mcar=False` 不等于拒绝 MCAR |
| `MissingnessMechanismChecker.diagnose`（L35-49） | 只描述返回键 | 增加：输入应为因子宽表；`N>80 → little_mcar_status='not_testable'`，此时 mechanism 回退 MAR（`mnar_risk_prior=0.3`，无 returns 相关时） |

- 语言结构（Step 8 G-2 回填）：三处 docstring 采用「英文主体 + 中文契约句」；中文契约句为 T043-9 机械断言锚（`因子宽表` / `不等于拒绝` / `not_testable`）。

### D6｜S1 语义：不改代码，只披露

- `missingness_checker.py` L50-51 已把「p 非有限」映射为 `not_testable`，L75-78 已落 MAR/0.3；本批**零代码改动**。
- 只在 docstring 与 CHANGELOG 写明链路：`N>80 → not_testable → 非 MCAR`。
- 理由：改 S1 分支会与 P-045 M-13（S1 包装 `diagnose()` 全流程）耦合；本批保持单一变更面。

### D7｜统计口径与版本策略

- **不改**：Little d²、`total_df = Σp_j − p`、`n/(n−1)` 修正、`chi2.sf`、α=0.05、`max_iter=100`、`tol=1e-6`（INV-5）。
- **J2 不变**：`calibrate_little(T=200, N=10, reps=200)` 参数与读数不变（INV-6）。
- **版本**：3.13.1 → **3.13.2**（patch）；八锚点（Step 8 G-3 回填定数，3.13.1 代码/文档活跃命中）：`pyproject.toml` L7 / `__init__.py` L58 `__version__` / `config_v2.py` L371 / `reporting.py` L40 `pipeline_version` / `README.md` L44-48 / `CHANGELOG.md` 条目头 / `tests/test_fix3_version_unification.py` L35 `EXPECTED_VERSION` / `tests/test_backtest/verify_fix3_manual.py` L21 `EXPECTED_VERSION`；CHANGELOG 明示「N>80 有缺失 → not_testable」。

---

## 4. 接口定义

### 4.1 `_little_mcar_test`（签名不变）

```python
def _little_mcar_test(self, data: np.ndarray) -> Dict[str, Any]:
    """Little (1988) MCAR test: exact-EM chi-squared.

    Args:
        data: (T, N) array, 行=时间, 列=变量（因子）。
              精确 EM 预算 N<=80；N>80 且有缺失 → 不检验。

    Returns:
        dict: statistic / p_value / df / patterns / is_mcar
              N>80 且有缺失: NaN / NaN / 0 / patterns / False (+ RuntimeWarning)
              is_mcar=False 表示「未能判定 MCAR（含不可检验）」，不是拒绝。
    """
```

### 4.2 模块常量

```python
_LITTLE_MAX_N = 80   # 精确 EM 工程预算（非统计常数）；依据 P-043 RESEARCH F-6
```

### 4.3 返回契约（五键，全分支同形）

| 键 | 类型 | N>80 有缺失 | N>80 无缺失 | N≤80 正常 |
|---|---|---|---|---|
| `statistic` | float | NaN | 0.0 | d² |
| `p_value` | float | NaN | 1.0 | chi2.sf |
| `df` | int | 0 | 0 | Σp_j−p |
| `patterns` | int | 真实计数 | 1 | 真实计数 |
| `is_mcar` | bool | False | True | p>0.05 |

---

## 5. 替代方案

### 5.1 方案 A：硬护栏 `N>80`（选择）

- 描述：D1-D3。
- 优点：3 行改动、可回滚；对真实规模（242/500/5589）立即生效；继承 P-036 U-7 预注册。
- 缺点：N∈(80,100] 本可检验（实测 <1.5 s）却被判不可检验。
- 选择理由：与预注册一致、对 N=110 拐点留 1.37× 余量；真实输入远超 80 与 100，实践差异为零。

### 5.2 方案 A′：阈值上调至 100（否决，登记 U-1）

- 优点：覆盖 N=81–100 的可检验区间。
- 否决理由：偏离 P-036 预注册；对拐点的 N 余量从 30 列缩到 10 列（N=110 即 11.6–18.8 s）；属「看实测数据改阈值」，需独立裁决（U-1 触发条件已写死）。

### 5.3 方案 B：仅文档约束（否决）

- 否决理由：demo 的 60×500 仍会阻塞数十秒→小时；契约不可机械验证（REVIEW §3.5 明确要求「入口拒绝或降级」）。

### 5.4 方案 C：算法优化（延后）

- 否决理由：Cholesky 复用/模式聚合会改变检验口径，须重跑 J2 标定；超出本批范围；N>80 成为硬需求时另立项。

---

## 6. 数据结构

无新增数据结构。护栏返回既有 5 键 dict（`§4.3`）；常量 `_LITTLE_MAX_N: int = 80`。

---

## 7. 错误处理

| 场景 | 处理 | 用户可见信息 |
|---|---|---|
| `N < 2` | NaN/df=0/patterns=0（现状，先于护栏） | 无 |
| `N>80` 且无缺失 | `p=1/df=0/patterns=1`（现状早退，先于护栏） | 无 |
| `N>80` 且有缺失 | 不可检验契约 + `RuntimeWarning` | `Little MCAR skipped: N=<N> exceeds exact-EM budget (N<=80); mark not_testable instead of blocking.` |
| `N>80` 且 S1 包装 | `little_mcar_status='not_testable'`；无 returns 相关时 `mechanism='MAR'`、`prior=0.3` | 返回 dict 读数 |
| `Σ_g` 奇异（N≤80） | 现行「d²/df 同删」不变（T036-11/16 守护） | 无 |
| 矩阵为 1 列 | 现状 `N<2` 早退（T043-4 守护） | 无 |

---

## 8. 不变式（Invariants）

1. **INV-1 零漂移**：`N≤80`（含 N<2 / 无缺失 / 奇异 / 单模式缺失）的 `statistic/p_value/df/patterns/is_mcar` 与 3.13.1 逐位一致。
2. **INV-2 早退优先**：`n_missing == 0` 分支必须先于护栏；`N>80` 无缺失必须 `p=1.0 / df=0 / patterns=1 / is_mcar=True`。
3. **INV-3 护栏契约**：`N>80` 且有缺失 → `statistic=NaN / p_value=NaN / df=0 / patterns=len(_group_by_missingness(data)) / is_mcar=False`。
4. **INV-4 不阻塞**：护栏只 `warnings.warn(RuntimeWarning)`，不抛异常、不返回 None。
5. **INV-5 口径冻结**：不新增/修改任何统计公式、df 计算或 α；`grep` 无第二个 Little 实现。
6. **INV-6 J2 冻结**：`calibrate_little(T=200, N=10, reps=200)` 的 size/power/df 读数不变（N=10 ≪ 80）。
7. **INV-7 单一真值源**：`_LITTLE_MAX_N` 与护栏分支只在 `missing_diagnoser.py` 出现一次；S1 不复制阈值判断。
8. **INV-8 可回滚**：删除常量 + 3 行分支即恢复 3.13.1 行为；无签名/数据结构变更。

---

## 9. 测试计划（T043-1 ~ T043-9）

| # | 用例 | 断言（红→绿） | 覆盖 |
|---|---|---|---|
| T043-1 | `N=81, T=60, 10% 缺失` | `p=NaN / df=0 / is_mcar=False / patterns==len(_group_by_missingness(data))`；`pytest.warns(RuntimeWarning)` | D3 / INV-3 |
| T043-2 | `N=80, T=60, 10% 缺失` | `p` 有限、`df > 0`、无 RuntimeWarning | INV-1 守护 |
| T043-3 | `N=81, T=60, 无缺失` | `p=1.0 / df=0 / patterns=1 / is_mcar=True`，无 warning | INV-2 |
| T043-4 | `N=1, T=20` | `p=NaN / df=0 / patterns=0`（N<2 早退，先于护栏） | INV-1 |
| T043-5 | warning 文案 | `match='Little MCAR skipped'` 且消息含 `N=81` 与 `N<=80` | D4 |
| T043-6 | `N≤80` 数值基线 | 固定 seed（200×10 MCAR）的 5 键与改码前基线常量逐位相等（基线在 Step 5 采集） | INV-1 |
| T043-7 | S1 `N=81` | `little_mcar_status=='not_testable'`、`p=NaN`、`mechanism!='MCAR'`、`mnar_risk_prior==0.3`（无 returns） | D6 / INV-3 |
| T043-8 | `patterns` 计数一致性 | 护栏分支 `patterns == len(MissingTypeDiagnoser._group_by_missingness(data))` | D3 |
| T043-9 | 契约文档同步（机械） | **三处** docstring 机械断言：missing_diagnoser 两处含「N<=80」「因子宽表」「is_mcar=False 不等于拒绝」+ S1 docstring 含「not_testable」（Step 4 R-2） | D5 / INV-7 |

> 红→绿纪律（Step 4 R-1 修正 + **Step 9 实测校正**）：**必红 = T043-1/5/7/8/9**（T043-8 因 `pytest.warns` 包裹，改码前同样失败）；**守护型绿 = T043-2/3/4/6**。Step 9 红日志实测 **5 failed / 4 passed**（`out/p043_step9_red.log`）。

---

## 10. 性能预算

| 项 | 预算 | 依据 |
|---|---|---|
| 护栏分支增量（patterns 计数） | ≤50 ms @ 242×5589 | 实测 21.5 ms（RESEARCH F-7） |
| `N>80` 有缺失 E2E | 从 11.6 s–25 min → <0.1 s（不含 patterns） | 护栏短路 EM |
| `N≤80` 路径 | 0 增量（分支判断 O(1)） | 原路径不变 |

---

## 11. Step 3 自查（PASS_WITH_NOTES）

| # | 发现 | 处置 |
|---|---|---|
| N-1 | 阈值形态：模块级常量 vs 类属性 vs 调用参数 | 选模块级（可 grep、可测试引用、不开放自定义）；类属性会被子类覆盖制造双口径；参数化违反 INV-7 |
| N-2 | 护栏分支计算 `patterns` 对极大 N 仍有 O(T·N) 成本 | 实测 21.5 ms @5589；>10000 列场景登记 U-4，不在本批优化 |
| N-3 | `is_mcar=False` 的语义易被误读为「拒绝 MCAR」 | D3/D5 明确写「未判定 ≠ 拒绝」；T043-9 机械断言 docstring 含该句 |

**自查结论**：设计完整覆盖 PROGRESS P-043 六项验收（①~⑥）；无 P1/P2 级缺口；N-1~N-3 为 P3 记录项。待 Step 4 异构复核。

---

## 12. 未决项登记（四元块）

- **U-1 阈值是否上调至 100**（继承 RESEARCH U-1）
  - **判据**：出现真实因子宽表 N∈(81,100] 且被 S1 消费、预算可接受
  - **触发条件**：grep 到该规模的生产/demo 因子宽表输入
  - **当前倾向**：维持 80
  - **证据等级**：E1
- **U-2 T×N 联合预算**（继承）
  - **判据**：出现 N≤80 但 T≥1000 且 S1 端到端 >10 s
  - **触发条件**：S1 耗时读数超预算
  - **当前倾向**：不引入
  - **证据等级**：E1
- **U-3 股票宽表是否抛错**（继承）
  - **判据**：下游需区分「不可检验」与「违反契约」
  - **触发条件**：出现分支捕获需求的调用方
  - **当前倾向**：warning + not_testable
  - **证据等级**：T1
- **U-4 `patterns` 计数上限**（继承）
  - **判据**：目标规模 `_group_by_missingness` >1 s
  - **触发条件**：N>10000 且 T 大
  - **当前倾向**：保留真实计数
  - **证据等级**：E1
- **U-5 `MissingImputationModule` 同批护栏**（继承）
  - **判据**：该模块出现生产调用方
  - **触发条件**：grep 到实例化/调用
  - **当前倾向**：本批不改（随 P-045 M-13）
  - **证据等级**：T1

---

## 13. 对实施的输入

### 13.1 改动清单

| # | 文件 | 符号 | 改动 |
|---|---|---|---|
| 1 | `modules/factor_imputer/core/missing_diagnoser.py` | `_LITTLE_MAX_N` | 新增模块常量 + 注释 |
| 2 | 同上 | `_little_mcar_test` | 插入护栏分支（3 行核心 + warning）；docstring 重写 |
| 3 | 同上 | `diagnose` docstring | 「列为资产」→「列为变量 / 因子宽表」 |
| 4 | `modules/endogeneity_check/core/missingness_checker.py` | `diagnose` docstring | 补 `not_testable → MAR/0.3` 披露 |
| 5 | `tests/test_p043_little_contract.py` | 新增 | T043-1~9 |
| 6 | 版本八锚点 + `CHANGELOG.md` | — | 3.13.2 |

### 13.2 回退点

- 删除 `_LITTLE_MAX_N` 与护栏分支 → 行为完全回到 3.13.1（INV-8）；docstring 可保留。
- 版本回退：3.13.2 → 3.13.1（八锚点反改）。

### 13.3 验收锚点（映射 PROGRESS P-043 ①~⑥）

| PROGRESS 项 | 设计/测试锚点 |
|---|---|
| ① N=81 有缺失 → NaN/df=0/is_mcar=False | T043-1 |
| ② N=80 守护（p 有限） | T043-2 / T043-6 |
| ③ N=81 无缺失 → p=1 | T043-3 |
| ④ docstring 修正 | D5 / T043-9 |
| ⑤ J2 标定读数不变 | INV-6 / Step 9 复跑记录 |
| ⑥ 版本 patch + CHANGELOG + 全量回归 0 新增失败 | D7 / Step 9-10 |

---

## 14. Step 4 异构复核记录（2026-12-05，RULE-5）

> **异构声明**：本文件 v1.0 由 DeepSeek-V4.1-Flash 会话撰写；本复核由 GLM-5.3-Flash 会话执行 → 异构成立。

**复核方式**：① 代码锚点回查——D2 插入点（`n_missing==0` 早退 L359-363 与 `_em_estimate` L365 之间）、`_group_by_missingness` 为 `@staticmethod`（L480-481，`self.` 调用合法）、S1 映射链（L50-51 / L71-78）与 INV-3/D6 一致；② T043 红→绿可达性逐条推演（未加护栏实现上逐例判定）；③ 七锚点机械核实（全仓 grep `3.13.1`，排除 spec/docs 后 8 处命中）；④ D5 三处 docstring 位置核对（`MissingnessMechanismChecker.diagnose` docstring 实际 L35-49，命中）；⑤ 逻辑审计（ADR-0010 六问 / 方案判定链 / INV-1~8 / §13.3 验收映射六项全覆）。

**结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / 4×P3，全部就地修复。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P3 | §9 尾注红→绿分类错误：T043-3（N=81 无缺失走既有早退）与 T043-8（正常路径 patterns 与分组同源）在未加护栏实现上**已绿**，列入「必红」自相矛盾（括号注自称变体） | 必红集合修正为 T043-1/5/7/9；守护型绿 = T043-2/3/4/6/8，变异场景注记 |
| R-2 | P3 | T043-9 写「两处 docstring」与 D5 三处不对齐——S1 docstring 的 not_testable 披露无机械断言承载 | T043-9 改三处断言（含 S1） |
| R-3 | P3 | D7 七锚点清单含糊（「README.md（若含版本）」「specification_logger 版本读数」未核实）——实测 README L44-48 含版本、spec_log 无独立版本字符串 | 清单实测落定 7 处 + verify_fix3_manual.py 随批注记 |
| R-4 | P3 | T043-1 红态运行成本未披露——N=81 精确 EM 实测 ~1 s，红阶段单测可接受；护栏后 <0.1 s | 记录不改（§10 预算已覆盖） |

**机械读数**：锚点命中——早退链 L354-357/L359-363/L365、`@staticmethod` L480-481、S1 L50-78、七锚点 7+1 处；D5 位置 3/3 命中；INV-1~8 无冲突；§13.3 六项验收全映射。

**复核后一致性**：DESIGN v1.1 ↔ RESEARCH v1.1（F-6/F-8/F-7/F-3/F-2/F-9/F-10 引用全存在）↔ PROGRESS P-043 行同步；U-1~U-5 四元块继承完整。

---

**Review 签字**: AI 复核（GLM-5.3-Flash，异构 pass） 日期: 2026-12-05
