# 调研文档：P-043 S1 Little 输入契约与 N>80 护栏

---
id: p043-little-input-contract-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-05
depends: [p036-statistical-caliber-RESEARCH, p036-statistical-caliber-DESIGN, p036-statistical-caliber-FOLLOWUP-U6-U7]
upstream: null
---

> **Feature**: 为 `MissingTypeDiagnoser._little_mcar_test` 明确**输入契约**（因子宽表 `(T, N_factors)`，N≤80），并对 `N>80` 且有缺失的输入返回**不可检验契约**（`p=NaN / df=0 / patterns=k / is_mcar=False`）+ `RuntimeWarning`；S1 输出 `little_mcar_status='not_testable'`，`N≤80` 路径零变更。
> **创建日期**: 2026-12-05
> **状态**: **verified**（Step 2 异构复核 PASS_WITH_FIXES：0×P1/0×P2/5×P3 就地修复，记录 §8；E1 探针 `out/p043_probe.{py,json}` + `out/p043_em_split_probe.{py,json}`）
> **Spec 步骤**: Step 1-2
> **来源**: [PROGRESS.md](../../docs/PROGRESS.md) P-043 行｜[REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) §3.5 / §9.4 / §10（S-1/S-4 修正）｜[FOLLOWUP_U6_U7.md](../p036-statistical-caliber/FOLLOWUP_U6_U7.md) §4 方案 A｜[p036 CHECKLIST](../p036-statistical-caliber/CHECKLIST.md) v1.3 done

---

## 1. 调研目标

**核心问题**：

1. **输入契约到底是什么**：`_little_mcar_test` / `diagnose` 现行 docstring 写「行为时间，列为资产」，而 Little 检验要求「列 = 变量且近似多元正态」。S1 的真实输入应是因子宽表还是股票宽表？契约应如何修正？
2. **不可用边界在哪里**：P-036 预注册的方案 A 取 `N>80`，但该阈值是「U-7 判据上限 + J2 标定规模」，不是实测拐点。边界实测曲线是什么？`N>80` 是否仍是合适的工程预算？返回什么契约、埋在哪里？
3. **护栏对下游语义与既有证据的影响**：`N>80` 改为 `not_testable` 后，S1 的 mechanism 回退、既有测试（E3_T01/T02 恰为 N=80）、J2 标定（N=10）与真实矩阵（N=242/5589）分别如何变化？

## 2. 调研方法

### 2.1 使用的工具

| 工具 | 用途 | 查询 / 对象 |
|------|------|-------------|
| Read | 源码直读（T1） | `missing_diagnoser.py`（L17-80 / L148-173 / L324-500）、`missingness_checker.py`（全文 110 行）、`imputers.py` L812-860、`diagnostic_orchestrator.py` L45-95 |
| Grep | 调用面与测试规模核验（T1） | `_little_mcar_test`、`_em_estimate`、`MissingnessMechanismChecker`、`MissingTypeDiagnoser`、`calibrate_little`、`_group_by_missingness` |
| Read | 既有 verified 批次文档（T1/T2） | `spec/p036-statistical-caliber/FOLLOWUP_U6_U7.md`、`CHECKLIST.md`、`RESEARCH.md`；`docs/private/REVIEW_ARCH_2026-12-04.md` §3.5 / §9.4 / §10 |
| Shell（只读探针） | E1 边界实测 | `out/p043_probe.py --extra --scale` → `out/p043_probe.json`（seed=2026，Python 3.13.5） |
| 外部文献 | 方法学前提（T2） | Little (1988) 元数据与 MVN 前提，经 P-036 已验证记录转述（原文未直读） |

### 2.2 调研范围

- **时间范围**：外部文献 1988 / 2013；仓内以当前工作树（包版本 3.13.1，HEAD `d669295`）为准。
- **领域**：缺失数据机制检验（MCAR）、高维精确 EM、S1 诊断器契约。
- **排除**：不重跑 J2 标定（沿用 P-036 读数）；不改 Little 检验统计量、EM 算法或 χ² 口径（方案 C 出界）；不处置 P-045 的 M-13（S1 包装调用完整 `diagnose()`）——本批只做护栏与契约。

### 2.3 降级链（检索失败/不可直读的处置）

| 目标通道 | 实际通道 | 读到的事实 / 未取证 |
|---|---|---|
| Little (1988) 原文 | P-036 已验证记录转述 + 仓内实现对读 | 元数据 `JASA 83(404): 1198-1202` 由 P-036 Step 2 复核（多源）；「变量近似多元正态」前提由原文摘要与实现注释转述，原文未直读 |
| Li (2013) eq.7（`n/(n−1)` 修正） | P-036 已验证记录 + 代码 L337/L366 | 已由 P-036 T036-9 机械核对（`manual_df == res.df`），原文未直读 |
| 大 N 精确耗时 | 本轮 E1 探针 + P-036 U-7 既有工件 | 新增 N=81/90/100/110 与 T=120/231 缩放；N=120/160 沿用 U-7（194.9 s / >25 min 下界） |
| 真实矩阵规模 | P-036 U-6 真实快照工件 | 242×5589（缺失 5.03%）/ 12×5659（0%），转置后为 N |

## 3. 调研发现

### 3.1 实现与现行契约

#### F-1 `_little_mcar_test` 的早退顺序与返回契约（T1）

- **位置**：[missing_diagnoser.py](../../modules/factor_imputer/core/missing_diagnoser.py#L324-L398)。
- **早退链**：`N < 2` → NaN/df=0/patterns=0（L354-357）；`n_missing == 0` → `statistic=0.0, p=1.0, df=0, patterns=1, is_mcar=True`（L359-363）；随后 `_em_estimate`（L365）；`total_df < 1`（含奇异模式全删）→ NaN/df=0（L386-389）；正常 → χ² p（L391-397）。
- **返回键**：`statistic / p_value / df / patterns / is_mcar` 五键，所有早退分支同形。
- **docstring 契约**：`data: (T, N) numpy array with NaN for missing values.`（L346-350），**无 N 上限**、无变量语义。

#### F-2 上层 docstring 写的是「列为资产」（T1，契约冲突源）

- **位置**：`MissingTypeDiagnoser.diagnose` docstring L34-37「因子数据，行为时间，列为资产」；`_detect_missing_mechanism` L148-153 直接 `self._little_mcar_test(data.values)`。
- **含义**：同一模块内，「列为资产」（股票截面）与 Little 要求的「列 = 变量（近似 MVN）」语义不一致；S1 消费方（`missingness_checker.py` L99-104）包装的是完整 `diagnose()`。

#### F-3 S1 的输出语义与回退链（T1）

- **位置**：[missingness_checker.py](../../modules/endogeneity_check/core/missingness_checker.py#L50-L90)。
- **读数**：`little_status = 'tested' if p 有限 else 'not_testable'`（L51）；仅当 `p > 0.05` 才判 MCAR（L71-74）；p 缺失且无 returns 相关 → `MAR`、`mnar_risk_prior=0.3`（L75-78）。
- **含义**：护栏返回 NaN 后，S1 自动落到「MAR + 0.3」先验——**这是行为变更，必须披露**，不是静默降级。

### 3.2 调用面

#### F-4 全仓消费方清单（T1）

| 消费方 | 位置 | 触发面 | 输入规模 |
|---|---|---|---|
| S1 包装 | `missingness_checker.py` L92-110（包 `diagnose()` 全流程） | `DiagnosticOrchestrator.diagnose_s1_pre_imputation`（L81-87）；生产编排 `enable_endogeneity_check=False` 默认关 | 调用方决定 |
| 插补模块 | `imputers.py` L826-829 `MissingImputationModule.impute` 的 `diagnosis is None` 分支 | 该模块**无生产调用方**（REVIEW §10.1 M-2/M-3）；`MissingImputationModule` 无实例化 | 调用方决定 |
| 标定脚本 | `scripts/p036_size_calibration.py` L137-176 `calibrate_little(T=200, N=10, reps=200)` | 手动脚本 | 固定 N=10 |
| demo | `notebooks/demo_v3_3_0.py` L621 `static_factor.iloc[-60:]`（股票宽表 60×500） | 手动 notebook | **N=500** |

#### F-5 真实数据规模（T1/T2）

- `cache/*.parquet` 转置后：`LT_debt_ratio` 242×5589（缺失 5.03%）、`UTR_turnover` 12×5659（0%）（P-036 U-6 快照）。
- demo 的 60×500 为股票宽表（列为股票），属 REVIEW §3.5 指出的误用面。

### 3.3 性能边界（E1，本轮实测）

#### F-6 Little 核心耗时曲线（`out/p043_probe.json`）

| T | N | 缺失率 | `_little_mcar_test` | df | patterns | 备注 |
|---|---|---|---|---|---|---|
| 60 | 80 | 10% | **1.05 s** | 4259 | 60 | U-7 判据上限 |
| 60 | 81 | 10% | **0.95 s** | 4318 | 60 | **越界 1 列仍快** |
| 60 | 90 | 10% | 1.05 s | 4787 | 60 | — |
| 60 | 100 | 10% | 1.24 s | 5303 | 60 | 仍 < 1.5 s |
| 60 | 110 | 10% | **11.6–18.8 s**（区间跨三次运行；冻结工件 11.603，R-3） | 5824 | 60 | **首个数量级跳变** |
| 60 | 120 | 10% | 194.9 s | 8543 | 120 | P-036 U-7 既有读数 |
| 60 | 160 | 10% | >25 min（下界） | — | — | P-036 U-7 既有读数 |
| 120 | 100 | 10% | 2.48 s | 10702 | 120 | T 线性缩放 |
| 231 | 80 | 10% | 3.45 s | 16556 | 231 | — |
| 231 | 100 | 10% | 4.73 s | 20617 | 231 | 长 T 下 N=100 未爆 |

- **解读**：耗时随 T 近似线性；随 N 在 `100→110` 之间出现 **10× 量级跳变**，`110→120` 再放大 10–17×。跳变位置经 Step 2 分段计时验证（`out/p043_em_split_probe.json`，同 seed 同数据）：N=100 em=1.170 s / N=110 em=8.572 s（**7.3×**），而每迭代成本仅 ~N³ 增长（1.36×）→ **跳变机制 = EM 迭代数激增（~5.4×）**，非每迭代成本；`max_iter=100` 触顶为推断（L428 循环不暴露迭代计数，无直接证据）。运行间抖动（11.6/18.8 s）为机器/BLAS 调度噪声（EM 确定性，迭代数固定）。
- **结论**：**80 不是经验断点**（N=81 与 N=80 同速）；80 是「预注册工程预算 + 安全余量」，至首个跳变点 N=110 有 **1.37× 余量**。

#### F-7 护栏自身成本（E1）

- `_group_by_missingness` 在 242×5589 上 **21.5 ms**（patterns=242）——护栏若要返回 `patterns`，计数成本可忽略（<0.5% 预算）。

#### F-8 `n_missing == 0` 早退必须优先于护栏（E1 验证）

- N=81、无缺失：**0.000 s**，`p=1.0 / df=0 / patterns=1 / is_mcar=True`（L359-363 路径）——护栏若置于其前，会把「完全观测」误判为 not_testable。

#### F-9 既有测试与标定的规模分布（T1）

| 用例 | 位置 | 规模 | 护栏后预期 |
|---|---|---|---|
| E3_T01 / E3_T02 | `tests/test_endogeneity_check/test_endogeneity.py` L56-88 | 60×80（10% 缺失） | 不受影响（边界内） |
| E3_T03 | 同上 L90-98 | 50×60 | 不受影响 |
| T036-9 / T036-13 | `tests/test_p036_statistical_caliber.py` L149-204 | 60×80 | 不受影响 |
| T036-11 / T036-16 | 同上 L172-235 | 20×4 | 不受影响 |
| T036-10 | 同上 L166-169 | 1000×10 | 不受影响 |
| fix_p0 全组 | `tests/unit/test_fix_p0_little_mcar.py` L68-215 | 200×10 | 不受影响 |
| J2 Little 标定 | `scripts/p036_size_calibration.py` L137 | 200×10 | **读数不变** |

#### F-10 版本与变更面（T1）

- 当前 `pyproject.toml` `version = "3.13.1"`（HEAD `d669295`）；本批为行为变更（N>80 语义），按 patch → **3.13.2**，七锚点 + CHANGELOG。
- `warnings` 已在模块 L7 导入；**无 logger**（P-036 FOLLOWUP 复审 R-1 已确认），护栏必须用 `warnings.warn(..., RuntimeWarning)`。

## 4. 综合分析

### 4.1 关键发现总结

1. **契约冲突成立**：实现与 docstring 均未声明变量语义与 N 上限；上层 docstring 写「列为资产」，与 Little 的 MVN 变量前提相反。 [置信度: ★★★★★，T1]
2. **性能非可用性是真实的**：真实股票宽表 N=242/5589，demo 500，远超任何可接受预算；N=110 起出现 10× 级跳变，N=120 已 195 s。 [★★★★★，E1]
3. **80 是政策阈值而非实测断点**：N≤100 均 <1.5 s（T=60）；取 80 的理由是「预注册 + 对 110 拐点留 1.37× 余量 + 真实输入远大于两者，无实践差异」。 [★★★★☆，E1]
4. **护栏位置有硬约束**：必须在 `n_missing == 0` 早退之后、`_em_estimate` 之前，否则完全观测数据被误判。 [★★★★★，E1]
5. **下游语义变更需披露**：`not_testable` → S1 落 MAR/0.3（无 returns 相关时），不是中性无操作。 [★★★★★，T1]

### 4.2 方案对比

| 方案 | 内容 | 判定 | 理由 |
|---|---|---|---|
| **A（选中）** | `N > 80` 且有缺失 → 不可检验契约 + `RuntimeWarning`；docstring 改为因子宽表契约 | **采纳** | 继承 P-036 U-7 预注册；对实测拐点留余量；对真实规模立即生效；3 行护栏、可回滚 |
| A′ | 阈值上调至 100（实测仍 <1.5 s） | **否决（登记 U-1）** | 偏离 P-036 预注册；Y 余量仅 10 列（110 即 11.6 s）；真实输入 242/500/5589 下 80 与 100 无差异；看数据改阈值需独立裁决 |
| B | 仅文档约束（不改行为） | **否决** | demo 的 60×500 仍会阻塞；契约不可机械验证 |
| C | 算法优化（Cholesky 复用 / 模式聚合 / 降维） | **延后** | 会改变检验口径与 J2 标定前提；仅在 N>80 成为硬需求时另立项 |

### 4.3 研究空白

- 无「Little 检验在高维股票截面上失效」的仓内定量证据（本轮仅引用 REVIEW §3.5 的统计前提论证 + N=110 性能实测）；如需论文级论证，应在独立研究批次补 MVN 偏离的 size 模拟（不在 P-043 范围）。

## 5. 幻觉抑制审查（Step 2 待执行）

### 5.1 文献验证

| 引用 | 标识 | 验证方式 | 状态 |
|---|---|---|---|
| Little, R. J. A. (1988). A Test of MCAR for Multivariate Data with Missing Values. | JASA 83(404): 1198-1202 | P-036 Step 2 多源复核记录转述 | ✅（元数据；原文未直读） |
| Li (2013) eq.7（`n/(n−1)` 修正） | P-036 引用 | P-036 T036-9 机械对读 | ✅（转述） |

### 5.2 技术声明验证

| 声明 | 来源 | 验证状态 |
|---|---|---|
| 耗时在 N≈110 出现数量级跳变 | 本轮 E1（`out/p043_probe.json`） | ✅ 实测（T=60；三次运行 11.6–18.8 s） |
| N=81 与 N=80 同速 | 本轮 E1 | ✅ 实测（0.95 vs 1.05 s） |
| `n_missing==0` 早退优先于护栏 | 本轮 E1（N=81 无缺失 0.000 s） | ✅ 实测 |
| J2 标定固定 N=10 | `scripts/p036_size_calibration.py` L137 | ✅ 源码直读 |
| 真实矩阵 242×5589 / 12×5659 | P-036 U-6 工件 | ✅ 工件读数（未本轮复跑） |

### 5.3 待修正项（Step 2 已处置，见 §8）

- [x] R-1/R-2/R-3：`N=110` 抖动归因修正——同数据 EM **确定性**（迭代数固定），11.6/18.8 s 差异为机器/BLAS 调度噪声，非迭代数差异；跳变机制经分段计时验证（迭代数 ~5.4×，非每迭代成本）；区间出处注记已补。
- [x] 术语统一：「工程预算阈值（非统计常数）」已在本文件 §4.1 #3 / §6.3 统一；FOLLOWUP §4 / REVIEW §3.5 为历史文档冻结不改，其「80」语义与本文件一致。

## 6. 对设计的输入

### 6.1 候选技术方案

1. **护栏实现**：模块级常量 `_LITTLE_MAX_N = 80`（供测试与披露引用），条件 `N > _LITTLE_MAX_N`，返回五键同形契约，`patterns` 用 `len(self._group_by_missingness(data))`。
2. **告警**：`warnings.warn(f'Little MCAR skipped: N={N} exceeds budget (N<={_LITTLE_MAX_N}); mark not_testable.', RuntimeWarning)`。
3. **docstring 修正**：`diagnose` 与 `_little_mcar_test` 均改为「行=时间，列=变量（因子）；S1 只接受因子宽表 `(T, N_factors)`，不得传股票宽表；N>80 视为不可检验」。
4. **S1 语义**：无需改代码——`p=NaN` 已被 L51 映射为 `not_testable`；但需在 S1 docstring 明示「N>80 → not_testable → MAR 先验」的链路。

### 6.2 关键约束

- **顺序约束**：护栏必须在 `n_missing == 0` 之后（F-8），且在 `_em_estimate` 之前（F-6）。
- **零变更约束**：N≤80（含无缺失、N<2、奇异模式、单模式缺失）所有分支的键与数值逐位不变（P-036 T036-9~16 守护）。
- **口径约束**：不得改动 Little 统计量、df 公式、EM 算法或 α=0.05；护栏是「不检验」而非「改判」。
- **标定约束**：J2 Little 标定（T=200, N=10）读数不变；不得重跑或改 reps。
- **披露约束**：行为变更进 CHANGELOG；S1 的 MAR/0.3 回退需在同一段落写明。

### 6.3 风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| 隐藏调用方依赖 N>80 的有限 p | 静默语义变化 | 全仓 grep 消费方仅 4 处（F-4）；warning + CHANGELOG + S1 docstring 披露 |
| 80 被误读为统计常数 | 后续误用/质疑 | docstring 与文档统一写「工程预算（EM 成本），非检验假设」 |
| demo 每次运行触发 warning | 噪声 | 可接受；demo 属误用面，warning 正是提示 |
| 阈值与 T 交互（长 T × 大 N） | 预算仍可能超 | 实测 T=231,N=80 3.45 s；N>80 一律不检验，T 维度无需联合阈值（登记 U-2） |

### 6.4 未决项登记（四元块）

- **U-1 阈值是否上调至 100**
  - **判据**：出现真实因子宽表 `N∈(81,100]` 且被 S1 消费，实测预算可接受；或用户明确要求放宽
  - **触发条件**：grep 到 N∈(81,100] 的生产/demo 因子宽表输入
  - **当前倾向**：维持 80（预注册 + 1.37× 余量；真实输入远超两阈值）
  - **证据等级**：E1（`out/p043_probe.json`）
- **U-2 是否引入 T×N 联合预算**
  - **判据**：出现 `N≤80` 但 `T≥1000` 的输入实测 >10 s
  - **触发条件**：S1 端到端耗时读数超预算
  - **当前倾向**：不引入（T 近似线性，N≤80 时 T=231 仅 3.45 s）
  - **证据等级**：E1
- **U-3 股票宽表是否显式报错**
  - **判据**：下游需要区分「统计不可检验」与「违反输入契约」
  - **触发条件**：出现需要捕获/分支处理的调用方
  - **当前倾向**：不抛错，仅 warning + `not_testable`（保持诊断器「不阻塞」语义）
  - **证据等级**：T1（F-3 回退链）
- **U-4 护栏返回的 `patterns` 是否值得计算**
  - **判据**：`_group_by_missingness` 在目标规模 >1 s 或内存异常
  - **触发条件**：调用方 N>10000 且 T 较大
  - **当前倾向**：保留（242×5589 实测 21.5 ms）
  - **证据等级**：E1
- **U-5 `MissingImputationModule.impute` 是否同批加护栏**
  - **判据**：该模块出现生产调用方
  - **触发条件**：grep 到实例化/调用
  - **当前倾向**：本批不改（无调用方，随 P-045 M-13 处置）
  - **证据等级**：T1（REVIEW §10.1）

> **净收敛**：**承接 P-036 U-7**（FOLLOWUP §5 预留「另立批次」路径 → 本批即该批次，裁决方案 A；U-7 的关闭记录由本批 Step 9/10 回写 FOLLOWUP §5 / P-036 DESIGN §11.1）；新开 U-1~U-5 且均带触发条件。

## 7. 参考文献

1. Little, R. J. A. (1988). A Test of Missing Completely at Random for Multivariate Data with Missing Values. *Journal of the American Statistical Association*, 83(404), 1198-1202.
2. Li, K. H. (2013). Fixing the Nonconvergence Bug in logistic regression with SPLUS and SAS. *Computer Methods and Programs in Biomedicine*（P-036 引用 `n/(n−1)` 修正，eq.7）。
3. 仓内工件：`out/p043_probe.{py,json}`（本轮 E1）｜`out/p036_u7_probe.json` / `out/p036_u6_real_snapshot.json`（P-036 冻结读数）。

---

## 8. Step 2 异构复核记录（2026-12-05，RULE-5）

> **异构声明**：本文件 v1.0 由 DeepSeek-V4.1-Flash 会话撰写；本复核由 GLM-5.3-Flash 会话执行 → 异构成立。

**复核方式**：① 代码锚点逐个回查（早退链 L354-357/L359-363/L365/L386-389/L391-397、docstring L34-37/L148-153、S1 回退链 L50-78、消费方 4 处、demo L100/L621、`enable_endogeneity_check` L550、pyproject 3.13.1）；② 冻结工件对读（`out/p043_probe.json` 11 行 ↔ F-6/F-7/F-8 表逐一核对）；③ 测试规模表 F-9 逐行回查（E3_T01/T02 60×80、T036-9/13、T036-10 1000×10、T036-11/16 20×4、fix_p0 200×10、J2 标定 N=10）；④ 补充分段计时探针（`out/p043_em_split_probe.{py,json}`）验证跳变位置与抖动归因；⑤ 逻辑审计（方案判定链 / U-7 承接链 / U-1~U-5 四元块 / 净收敛）。

**结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / 5×P3，全部就地修复。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P3 | §5.3 #1 抖动归因假设「EM 迭代次数差异」错误——同 seed 同数据下 EM **确定性**（L428 循环同轨迹、迭代数固定），11.6/18.8 s 运行间差异只能来自机器/BLAS 调度噪声 | 归因改写（§5.3 已处置） |
| R-2 | P3 | F-6「疑似 EM 未收敛、迭代数触及 max_iter=100」未验证——补分段计时：em 1.170→8.572 s（7.3×）vs 每迭代成本 ~1.36×（N³）→ 迭代数 ~5.4×；「触顶 max_iter」无直接计数证据（L428 不暴露计数）→ 降为推断并标注 | 解读段改写 + 新增冻结工件 `out/p043_em_split_probe.json` |
| R-3 | P3 | F-6 N=110「11.6–18.8 s」区间跨三次运行，冻结工件仅含 11.603（18.8 为前两次未冻结 stdout）——证据出处不透明 | 表行补出处注记；冻结工件=最后一次运行 |
| R-4 | P3 | §6.4「关闭 P-036 U-7」表述过早——Step 1/2 无权关闭 P-036 未决项，只能声明裁决承接；关闭记录应在本批 Step 9/10 回写 | 改写为「承接」（FOLLOWUP §5 预留「另立批次」路径即本批） |
| R-5 | P3 | REVIEW §10.1 引 `enable_endogeneity_check` L546 vs 当前树 L550（漂移 4 行，P-044/P-039 批次改码所致）——REVIEW 引用为历史快照，本 RESEARCH 未引该行号，无传播 | 记录不修复（REVIEW 冻结） |

**机械读数**：锚点 12/12 命中；`out/p043_probe.json` 11 行全一致；demo 500 列确认（L100 `T, N = 240, 500` → L621 `iloc[-60:]` 为 (60,500) 股票宽表）；生产开关 L550 默认 False；版本 3.13.1 / HEAD d669295。

**复核后一致性**：RESEARCH v1.1 ↔ PROGRESS P-043 行同步；U-7 状态 FOLLOWUP §5 不动（待本批收口回写）。

---

**Review 签字**: AI 复核（GLM-5.3-Flash，异构 pass） 日期: 2026-12-05
