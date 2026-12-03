# P-036 遗留触发项实证与初步方案（U-6 / U-7）

---
id: p036-statistical-caliber-FOLLOWUP-U6-U7
type: followup
version: 1.1
status: recorded
date: 2026-12-02
depends: [p036-statistical-caliber-DESIGN, p036-statistical-caliber-CHECKLIST]
upstream: docs/PROGRESS.md P-036
---

> **范围**：P-036 验收（Step 10）后遗留的两个开放项 U-6（真实面板快照）与 U-7（精确 EM 大 N 性能）。
> **本轮动作**：仅落档——① 实证操作记录（可审查回放）；② 初步处置方案；**暂不处置**（用户裁决 2026-12-02）。
> **未变更**：生产代码、测试、版本（保持 3.11.7）、CHANGELOG。全部探针脚本位于 `out/`，不被包导入。

---

## 1. 背景与触发判定

| 项 | 预登记判据 | 预登记触发条件 | 本轮判定 |
|---|---|---|---|
| U-6 | `StatisticalClassifier` 不在生产路由 → 合成面板足够 | 下游新增真实面板消费 | **不触发 → 关闭**（真实快照仅补披露） |
| U-7 | `_little_mcar_test`：T=60,N=80 <2 s；T=200,N=10 <0.5 s | Step 9 实测超预算，或下游 N>80 面板进入 S1 | 判据 PASS；**「下游 N>80 进 S1」成立 → 待处置** |

---

## 2. 实证操作记录（可审查回放）

### 2.1 环境

| 项 | 值 |
|---|---|
| OS / Shell | Windows / PowerShell 5 |
| Python | Anaconda 3 / **Python 3.13.5**（`C:\ProgramData\Anaconda3\python.exe`），scipy / numpy / pandas |
| 导入方式 | `$env:PYTHONPATH='F:\Coding'`（包名 `factor_pipeline`，仓库根 `f:\Coding\factor_pipeline`） |
| 数据 | 合成 AR(1) ρ=0.95，MCAR，`RandomState(2026)`；真实矩阵 `cache/*.parquet` |
| 并发约束 | 全量 pytest 未运行；N=231,N=80 的两次读数差异来自并发探针争用（见 2.4 噪声源） |

### 2.2 命令序列（按执行顺序）

```powershell
# 1) U-7 判据两档 + 规模曲线 + S1 端到端（落盘 out/p036_u7_probe.json）
$env:PYTHONPATH='F:\Coding'; python out/p036_u7_probe.py --max-n 80

# 2) U-7 爆炸点单点（约 3 min，用于复现 N=120 的 194.9 s）
$env:PYTHONPATH='F:\Coding'; python out/p036_u7_probe.py --only 60,120

# 3) S1 分段计时（定位瓶颈为 Little EM）
$env:PYTHONPATH='F:\Coding'; python out/p036_u7_stage_probe.py 60 80 0.10

# 4) U-6 真实快照（旧码代理校验 + 真实矩阵 before/after）
$env:PYTHONPATH='F:\Coding'; python out/p036_u6_probe.py

# 5) 旧码导出（before 代理）
git show HEAD:modules/statistical_classifier/__init__.py | Out-File -Encoding utf8 out/classifier_v3112.py
```

### 2.3 读数（落盘件）

#### U-7 判据与规模曲线（`out/p036_u7_probe.json`，seed=2026，10% MCAR）

| T | N | `_em_estimate` | `_little_mcar_test` | df | patterns | p | 判据 |
|---|---|---|---|---|---|---|---|
| 200 | 10 | 0.019 s | **0.021 s** | 343 | 44 | 0.741 | **PASS**（<0.5 s） |
| 60 | 80 | 1.050 s | **1.010 s** | 4259 | 60 | 1.000 | **PASS**（<2 s） |
| 60 | 40 | 0.461 s | 0.470 s | 2080 | 59 | 0.629 | — |
| 120 | 80 | 1.950 s | 1.917 s | 8543 | 120 | 0.208 | — |
| 231 | 80 | 3.572 s | 3.875 s | 16556 | 231 | 0.509 | — |
| 60 | 80（25% 缺失） | 0.931 s | 0.838 s | 3510 | 60 | 0.996 | — |

S1 端到端（`MissingnessMechanismChecker.diagnose`）：

| T | N | 实测 | status / mechanism |
|---|---|---|---|
| 200 | 10 | 0.034 s | tested / MCAR |
| 60 | 80 | 1.055 s | tested / MCAR |

#### U-7 爆炸点（不在 json 内，需单点复现）

| T | N | 实测 | 测量方式 |
|---|---|---|---|
| 60 | 120 | **194.9 s**（`_em_estimate` 82.4 s；`_little_mcar_test` 194.9 s——test 内部重跑 em，非两者相加） | 单次 `--only 60,120` |
| 60 | 160 | **> 25 min（下界）** | 两次全量探针均未完成被终止：进程 CPU 分别累计 1093 s / 1516 s；非精确测量 |

#### U-7 分段（`out/p036_u7_stage_probe.py 60 80 0.10`）

| 阶段 | 耗时 |
|---|---|
| `_analyze_missing_basic` | 0.003 s |
| `_analyze_missing_pattern` | 0.044 s |
| **`_detect_missing_mechanism`（含 Little EM）** | **0.963 s** |
| `_analyze_temporal_structure` | 0.000 s |
| `_analyze_cross_sectional_structure` | 0.004 s |
| `_assess_data_quality` | 0.000 s |
| `_generate_recommendations` | 0.000 s |

→ 瓶颈 = Little 精确 EM（约 96%）。

#### U-6 真实快照（`out/p036_u6_real_snapshot.json`）

旧码代理校验（7 合成面板 vs `out/p036_classifier_before.json`）：6/7 逐字段精确匹配；
`random_walk` 仅 `df_reject_rate` 报告舍入差（0.2333 vs 0.233333…）→ 代理有效。

| 面板 | T×N | 缺失率 | 旧 label → 新 label | DF 拒绝率 旧→新 | mean VR 旧→新 |
|---|---|---|---|---|---|
| `LT_debt_ratio` | 242×5589 | 5.03% | mixed → mixed | 5.35% → 0.02% | 4.67 → 4.78 |
| `UTR_turnover` | 12×5659 | 0% | dynamic → mixed | 78.97% → 28.33% | 0.78 → 1.49 |

关键：`LT` 临界值 −1.95 → −2.8736（T=242）；`UTR` −1.95 → −3.155（T=12）。

### 2.4 噪声源与复现注意事项

1. **并发争用**：`T=231,N=80` 首次读数 11.46 s（另一探针并行），复跑 3.88 s。回放时应确保无其他 python 计算进程。
2. **stdout 缓冲**：首版探针未 `flush=True`，后台运行时无法定位卡点；现行脚本已逐行 flush。
3. **N=160 下界**：仅在两次全量探针中被终止，未单独完成计时；如需精确值，运行
   `python out/p036_u7_probe.py --only 60,160`（预计 >25 min，建议单独在空闲机器执行并记录）。
4. **U-6 旧码代理**：`out/classifier_v3112.py` 来自 `git HEAD`（pyproject 3.11.2），非 v3.11.6 标签；
   其行为经 7 面板对照确认与 `out/p036_classifier_before.json`（v3.11.6 实跑）一致。
5. **探针文件**：`out/p036_u7_probe.py`、`out/p036_u7_stage_probe.py`、`out/p036_u6_probe.py`、`out/classifier_v3112.py`
   均为 `out/` 工件，不入包、不参与 pytest；删除后可由本文档 §2.2 重建。

### 2.5 回放检查清单（审查者用）

- [ ] §2.2 步骤 1 → 比对 `out/p036_u7_probe.json` 的 8 行读数（允许计时 ±30% 抖动；`p_value` / `df` / `patterns` 应逐位一致）。
- [ ] §2.2 步骤 2 → 观测 N=120 单点约 195 s（数量级一致即可）。
- [ ] §2.2 步骤 3 → 七阶段耗时，`_detect_missing_mechanism` 占比 >90%。
- [ ] §2.2 步骤 4 → `out/p036_u6_real_snapshot.json` 两份真实面板的 label / df_reject_rate / mean_vr 一致。
- [ ] §2.2 步骤 5 → `out/classifier_v3112.py` 长度 6766 字节、含 `return -1.95`、不含 `_DF_TAU_MU_COEF`。

---

## 3. U-6 关闭记录

- **判据复核**：`StatisticalClassifier` 生产路由 0 命中——`pipelines_v2.py` L1239-1240 明确注释「不再调用 StatisticalClassifier」；全仓 import 仅 `notebooks/demo_v3_3_0.py`、`scripts/*`、`tests/*`。
- **触发条件**：下游新增真实面板消费——未发生（真实快照由本轮探针主动补测）。
- **快照已补**：`out/p036_u6_real_snapshot.{json,md}`；不用于调参，仅作行为披露。
- **结论**：**U-6 关闭**（DESIGN §11.1 / CHECKLIST §12.1 #9 已同步）。

---

## 4. U-7 初步处置方案（暂不实施）

### 方案 A：规模护栏（推荐）

**位置**：`modules/factor_imputer/core/missing_diagnoser.py` `_little_mcar_test`，在 `n_missing == 0` 早退之后、`_em_estimate` 之前。

**语义**：当 `N > 80` 且存在缺失时，返回不可检验契约（与现行 `total_df−N < 1` 分支同形）：

```python
# 草案（不实施；模块已 import warnings，无 logger——异构复审 R-5 修正）
if N > 80:
    warnings.warn(
        f'Little MCAR skipped: N={N} exceeds exact-EM budget (N<=80); '
        f'mark not_testable instead of blocking.', RuntimeWarning)
    return {'statistic': float('nan'), 'p_value': float('nan'), 'df': 0,
            'patterns': len(self._group_by_missingness(data)),
            'is_mcar': False}
```

**影响面**：

| 面 | 影响 |
|---|---|
| J2（DF/VR/Little size） | 不变：Little 标定固定 `calibrate_little(T=200, N=10, reps=200)`（`p036_size_calibration.py`），远低于护栏阈值；DF/VR 标定不经 Little |
| 既有测试 | `E3_T01/T02` 恰为 N=80（边界内）；`test_fix_p0_little_mcar` / T036-8~11 均 ≤80 → 预期全绿 |
| 行为变更 | N>80 从「阻塞数十秒~小时」变为「立即 not_testable」；S1 输出 `little_mcar_status='not_testable'`、mechanism 走 MAR 默认（prior 0.3） |
| 版本 | 3.11.7 → 3.11.8（patch，行为变更）+ CHANGELOG |
| 测试 | 新增：N=81 且有缺失 → p=NaN / df=0 / patterns=k / is_mcar=False；N=80 守护（p 有限）；N=81 无缺失 → p=1（早退优先） |
| 回滚 | 删除 3 行护栏即可，无数据结构变更 |

**待确认**：阈值 80 的依据是「U-7 判据上限 + J2 标定规模」，非统计常数；需在 docstring 明示为工程预算而非检验假设。

### 方案 B：仅文档约束

**改动点**：
1. `_little_mcar_test` docstring：`data: (T, N)，N 建议 ≤80（精确 EM 成本）；N>80 时耗时超线性增长`。
2. `MissingnessMechanismChecker.diagnose` docstring：S1 输入应为因子宽表 `(T, N_factors)`，不得直接传股票宽表（`(T, N_stocks)`）。
3. DESIGN §11.1 U-7：登记实测曲线与「N≤80 使用约束」。
4. PROGRESS：登记约束。

**优点**：零行为变更、零回归、零版本变更。
**缺点**：调用方误用（如 demo 的 (60,500)）仍会阻塞。

### 方案 C：算法优化

**方向**：
1. **Cholesky 复用**：E-step 对每个缺失模式只解一次 `s_oo` 方程，用 `cho_solve` 替代 `inv`，并缓存同一模式跨迭代的分解（Σ 变化后需重分解，收益有限）。
2. **模式聚合**：将缺失模式按缺失列集合做聚类，限制模式数（会改变检验口径，需重新论证 J2/J3）。
3. **降维**：S1 前对变量做筛选/主成分（改变被检验对象，超出 P-036 范围）。

**风险**：任何改变检验对象或模式集合的方案都必须重新跑 Little size/power 标定，且可能违反「不得牺牲 J2」。
**结论**：不建议在本批范围内实施；如未来 N>80 成为真实需求，应独立立项。

### 4.4 建议顺序

1. 若维持「S1 只用于因子宽表（N≤80）」的契约 → 方案 B 即可（最低风险）。
2. 若允许调用方传任意宽表（demo / 真实矩阵）→ 方案 A（护栏）是唯一防阻塞手段。
3. 方案 C 仅在 N>80 成为硬需求时立项。

---

## 5. 裁决状态

| 日期 | 裁决 | 执行 |
|---|---|---|
| 2026-12-02 | **暂不处置**：先落档实证操作记录（可审查回放）+ 初步方案，不改代码/版本/测试 | 本文件 + `out/p036_u7_probe.{json,md}` + `out/p036_u6_real_snapshot.{json,md}` + 三探针脚本 |

> 后续若裁决为 A/B/C 任一方案，按 SPEC_PROCESS 另立批次（RESEARCH → DESIGN → IMPLEMENTATION → CHECKLIST → Step 10）。

---

## 6. 异构复审记录（2026-12-02，RULE-5）

> **异构声明**：本文件 §1-§5 由 DeepSeek-V4.1-Flash 会话撰写；本复审由 GLM-5.3-Flash 会话执行 → 异构成立。

**复审方式**：① FOLLOWUP ↔ DESIGN §11.1 ↔ CHECKLIST §9/§11/§12.1 ↔ PROGRESS 四处同步面逐行比对；② 机械校验——`out/p036_u7_probe.json`（8 行）↔ §2.3 ↔ `p036_u7_probe.md` 三方读数对读、`p036_u6_real_snapshot.json` ↔ §2.3 U-6 表对读、生产文件 mtime（三模块 02:29 / pyproject 02:32 / CHANGELOG 02:50，本轮零改动）、HEAD commit（a5010d3 = v3.11.2）与 §2.4 #4 一致、`classifier_v3112.py` 6766 字节复测、引用锚点逐个回查（`pipelines_v2.py` L1239-1240 / L550、demo L621 `(60,500)`、`test_endogeneity.py` E3_T01 `(60,80)`、`test_fix_p0_little_mcar.py` 全 N=10、T036-8~11 N≤10 / T036-9 `(60,80)`、checker L75-78 `else → MAR/prior 0.3` 分支、`missing_diagnoser.py` import 面）、Python 版本实测 3.13.5；③ 逻辑审计——U-6 关闭论证链、U-7 触发论证（含 S1 默认关披露）、方案 A 草案契约同形性（5 键与现行 NaN 分支同形 / 位置声明与「有缺失」语义自洽 / staticmethod 经 self 调用合法）、J2 不受影响论证（`calibrate_little(T=200, N=10)` 实测在位）、爆炸点复算（194.9/1.01 ≈ 193×）、N=500 不实测的合理性、DESIGN L714 历史净进展声明与复核段分层无冲突。

**结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / 6×P3；R-1~R-5 就地修复，R-6 记录不修复（工件冻结）。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P3 | 方案 A 草案引用 `logger.warning`，但 `missing_diagnoser.py` **无 logger**（仅 `import warnings`）——按草案实施会 NameError | 已修：草案改 `warnings.warn(..., RuntimeWarning)`，注释标注复审修正 |
| R-2 | P3 | §2.3 爆炸点行「em 82.4 s **+** test 合计 194.9 s」加法暗示错误——194.9 s 为 `_little_mcar_test` 总耗时（内部重跑 em 82.4 s），非两项相加 | 已修：改为「`_em_estimate` 82.4 s；`_little_mcar_test` 194.9 s——test 内部重跑 em，非两者相加」 |
| R-3 | P3 | CHECKLIST §9 DESIGN 行仍写「v1.1 verified」（DESIGN 已升 v1.2） | 已修：v1.2 + 补 §11.1 复核注记 |
| R-4 | P3 | PROGRESS P-036 行证据 cell DESIGN 引用仍写 v1.1 | 已修：v1.2 + 注记（L45/46/48 为 P-033/P-035 批次同名引用，不涉及） |
| R-5 | P3 | §2.1 环境仅写「Anaconda 3」，`p036_u7_probe.md` 写「Python 3.13」，粒度不一 | 已修：补实测 **Python 3.13.5** |
| R-6 | P3 | `out/p036_u6_probe.py` `metrics()` 的 `_df_critical_value` try/except TypeError 为**死分支**（新旧签名两参调用均合法，TypeError 永不触发；且 fallback 对旧码传 3 参反而致命）——不影响任何已落盘读数（走正常路径） | **记录不修复**：out/ 探针工件保持冻结（mtime 12:40:30），回放对照以此版为准 |

**复审后一致性**：FOLLOWUP v1.1 ↔ DESIGN v1.2 ↔ CHECKLIST v1.3（§9/§11/§12.1）↔ PROGRESS 四处同步；`p036_u7_probe.{json,md}` / `p036_u6_real_snapshot.{json,md}` 读数未改动（R-1~R-5 均为文档/草案层修复，不动落盘数据）。
