# 调研文档：P-041 生产分类决策统计证据接入

---
id: p041-classifier-statistical-evidence-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-04
depends: [p044-signal-return-alignment-RESEARCH]
upstream: null
---

> **Feature**: 让生产因子分类的**诊断标签**建立在可解释的双判据上——保留 `AR(1)` 先验阈值，在 boundary zone 内用 P-036 已落地的 DF τ_μ（MacKinnon 2010）与 VR z2 作第二判据；`ClassificationResult` 以加法字段暴露 `tau_mu` / `vr_z2`，`FactorType` 词表不变。
> **创建日期**: 2026-12-04
> **状态**: **verified**（Step 2 异构复核 PASS_WITH_FIXES：0×P1 / 2×P2 / 3×P3 就地修复，记录 §8）
> **Spec 步骤**: Step 1-2
> **来源**: [PROGRESS.md](../../docs/PROGRESS.md) P-041 行（2026-12-04）｜[REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) v1.4 §2.1｜[p036 CHECKLIST](../p036-statistical-caliber/CHECKLIST.md) v1.3 done｜[p044 DESIGN](../p044-signal-return-alignment/DESIGN.md) v1.2 verified

---

## 1. 调研目标

**核心问题**：

1. **生产分类决策到底是什么**：`AdaptiveFactorClassifier` 在现行架构中决定「执行管道」还是只产「诊断标签」？统计证据缺口的准确表述是什么（REVIEW §2.1 的「决定变换/中性化路径」是否仍成立）？
2. **双判据口径如何定**：先验阈值 + boundary zone 内 τ_μ / z2 裁决，如何定义区间、平票与回退，且不违反「禁止看标签事后调阈值」？
3. **因子可得时点如何联动 P-044**：`execution_timing` / `factor_availability` / `alignment` 已落地；P-041 的 `factor_lag_days` 与「因子可得时点」应如何裁决，避免两批各自定义成交假设？

## 2. 调研方法

### 2.1 使用的工具

| 工具 | 用途 | 查询 / 对象 |
|------|------|-------------|
| Read | 仓内源码与规范直读（T1） | `modules/factor_fingerprint/core/classifier.py`、`modules/statistical_classifier/__init__.py`、`pipelines_v2.py`、`backtest/engine.py`、`backtest/alignment.py` |
| Grep | 调用面与阈值/死代码核验（T1） | `StatisticalClassifier`、`ClassificationResult`、`factor_routing`、`_is_in_boundary_zone`、`factor_lag_days`、`static_ar1_threshold`、`semantic_fusion.py` 阈值 |
| Read | 既有 verified 批次文档（T1/T2） | `spec/p036-statistical-caliber/CHECKLIST.md`、`spec/p036-statistical-caliber/FOLLOWUP_U6_U7.md`、`spec/p044-signal-return-alignment/DESIGN.md` / `IMPLEMENTATION.md` |
| WebSearch | 外部文献元数据核验（T2） | `Dickey Fuller 1979 JASA 74 427-431 unit root MacKinnon 2010 critical values response surface` |
| WebSearch | 成交时点假设披露（T2） | `backtest assumptions disclosure ... best practice`（与 P-040 共用） |

### 2.2 调研范围

- **时间范围**：外部文献 1979-2010；仓内以当前工作树（包版本 3.12.1）为准。
- **领域**：面板单位根 / 方差比检验、因子分类与路由、PIT（point-in-time）可得性。
- **排除**：不做标定重跑（复用 P-036 J2 读数）；不审 `factor_health` Layer 3 溢价估计（P-032 范围）；不改执行管道选择逻辑（v3.4.0 ADR-042 已冻结）。

### 2.3 降级链（检索失败/不可直读的处置）

| 目标通道 | 实际通道 | 读到的事实 / 未取证 |
|---|---|---|
| Dickey & Fuller (1979) 论文原文 | WebSearch 摘要 + P-036 已验证文档 | 元数据 `JASA 74(366): 427-431` 在检索结果中被独立引用；技术内容（τ_μ、含截距、H₀: ρ=1）由 P-036 RESEARCH / IMPLEMENTATION 已验证记录转述，原文未直读 |
| MacKinnon (2010) 论文原文 | WebSearch 摘要 | `QED Working Paper 1227, Queen's University` 在 Wiley 参考文献列表中被独立引用；响应面系数由仓内源码与 statsmodels `tau_c_2010` 对读（P-036 CHECKLIST F-2） |
| Lo & MacKinlay (1988) 原文 | WebSearch 元数据解析 + P-036 已验证记录 | RFS 1(1): 41-66 经三独立源解析（WashU 扫描件 / MIT 官方页 / NBER w2168 出版版记录）；VR 的 m 修正与 z2 实现由 P-036 CHECKLIST F-5/F-6 支撑；原文未直读 |
| 仓内结论 | 源码/文档直读 | F-1~F-9 均为 T1 直读（文件 + 行号） |

## 3. 调研发现

### 3.1 生产分类的真实角色

#### F-1 生产分类器与阈值（T1）

- **实例化**：[pipelines_v2.py](../../pipelines_v2.py) L1057 `self.classifier = AdaptiveFactorClassifier(self.config.classification)`。
- **阈值**：[classifier.py](../../modules/factor_fingerprint/core/classifier.py) L24-L31 `ClassificationConfig`：`static_ar1_threshold=0.80`、`dynamic_ar1_threshold=0.40`、`soft_boundary=True`、`sigmoid_steepness=10.0`、`mixed_zone_width=0.10`；注释只写规则，无文献。
- **输入**：[classifier.py](../../modules/factor_fingerprint/core/classifier.py) L77 `ar1 = fingerprint.ar1_median`；NaN → `UNKNOWN`（L79-L84）。

#### F-2 默认路径的标签来自 soft argmax，不是 `_hard_classify`（T1，纠偏）

- **位置**：[classifier.py](../../modules/factor_fingerprint/core/classifier.py) L86-L122（`classify`）、L133-L166（`_soft_classify`）、L124-L131（`_hard_classify`）。
- **读数**：默认 `soft_boundary=True` → `primary_type` 取 sigmoid 概率 `static/mixed/dynamic` 的 argmax（L99-L108）；`_hard_classify` 的结果仅用于 `_compute_confidence`（L96），只有 `soft_boundary=False` 时才转成 one-hot 概率（L92-L93）。
- **含义**：REVIEW §2.1「纯阈值三分支」描述的是 `_hard_classify`；生产默认走软分类，但两个 sigmoid 的中点仍是 0.80 / 0.40，阈值仍实质主导标签切换。设计不能假设 `primary_type` 恒等于 `_hard_classify(ar1)`。

#### F-3 路由不由分类器决定（T1，框架修正）

- **位置**：[pipelines_v2.py](../../pipelines_v2.py) L1239-L1248。
- **读数**：注释明确「执行管道由 `pipeline_mode` 唯一决定（**不再调用** StatisticalClassifier）」；L1245 `pipe_type = 'static' if pipeline_mode == 'unified' else 'dynamic'`。`PipelineV2Config.pipeline_mode` 合法值为 `unified` / `dynamic_ab`（L504、L610-L614）。
- **诊断标签路径**：[pipelines_v2.py](../../pipelines_v2.py) L1235-L1237 调 `_classify_diagnostics`；该方法 L1488-L1521 只产标签，不选管道；L1271 `factor_classifications[name] = cls`；L1273-L1288 写入 `FactorRoutingRecord`；L1291-L1301 送治理 hook。
- **记录结构**：[pipelines_v2.py](../../pipelines_v2.py) L647-L658 `FactorRoutingRecord` 同时持有 `pipeline_mode` / `execution_pipe_type` / `diagnostic_type` / `diagnostic_prob` / `diagnostic_confidence` / `ar1_median` / `fingerprint_meta`。
- **复核结论**：REVIEW §2.1 的「因子走静态还是动态管道，决定变换/中性化路径，是全管线杠杆最高的决策之一」在当前代码中**不成立**（v3.4.0 ADR-042 已把路由与诊断解耦）。真实缺口应表述为：**生产报告与治理记录中的诊断标签建立在无出处的经验阈值上，P-036 的统计证据未进入任何生产出口**。

#### F-4 诊断标签的下游消费面（T1）

| 消费方 | 位置 | 说明 |
|---|---|---|
| `factor_classifications` | L1069 / L1271 | 单因子 `ClassificationResult` |
| `factor_routing` | L1072 / L1273-L1288 | 执行事实 + 诊断标签（唯一可信来源） |
| `get_classification_summary()` | L2297-L2314 | 报告表：`primary_type` / `primary_prob` / `confidence` / `is_hard` + 执行管道 |
| `get_routing_summary()` | L2316-L2334 | 报告表：`diagnostic_type` / `ar1_median` / 指纹元数据 |
| 治理 hook | L1291-L1301 | `asdict(routing)` 进入外部治理事件 |
| 规格日志 | L1289 `_log_spec` | 记录执行臂派生规格 |
| 语义-统计融合 | [semantic_fusion.py](../../modules/factor_fingerprint/core/semantic_fusion.py) L264-L267 | 复用同一 `static_ar1_threshold` / `dynamic_ar1_threshold` 做距离判定 |

- **含义**：加 `tau_mu` / `vr_z2` 后，至少 `get_classification_summary` 与 `FactorRoutingRecord` 是可读出口；但验收③要求「标签变化 before/after 快照」，说明标签本身可能被双判据改写。

### 3.2 被搁置的统计证据

#### F-5 `StatisticalClassifier` 的能力（T1）

- **位置**：[modules/statistical_classifier/__init__.py](../../modules/statistical_classifier/__init__.py)
- **读数**：
  - `classify(factor_data: pd.DataFrame) -> str`（L42-L83），返回 `static` / `dynamic` / `mixed`；
  - 早退：`T < vr_q*2 or N < 10 → 'static'`（L56-L57）；
  - VR：Lo-MacKinlay m 修正 + 异方差稳健 `z2`（L85-L136），`p_vr = 2*norm.cdf(-|z2|)`（L62-L63）；
  - DF：`_compute_panel_df_tau(arr, demean=True)` → τ_μ，含截距、`df = n_eff-2`（L138-L196）；临界值 `_df_critical_value` 用 MacKinnon (2010) 响应面（L198-L225）；
  - 投票：`vr_rejects & is_stationary → static`；`~vr_rejects & is_stationary → dynamic`；`~is_stationary → mixed`（L73-L83）。
- **不暴露中间读数**：`classify` 只返回字符串，`tau_mu` / `vr_z2` 未返回；若要接入诊断标签，需新增读数出口（验收②）。

#### F-6 P-036 证据可复用（T1）

- **位置**：[p036 CHECKLIST](../p036-statistical-caliber/CHECKLIST.md) v1.3 done（67/67）。
- **读数**：
  - DF size：T=120/231/500 → **4.95% / 5.08% / 5.14%**（F-3，旧码 31.4%）；
  - VR z2 size：**4.99%-5.57%**，z1 对照 **12.77%-13.93%**（F-6）；
  - `_df_critical_value(231, 0.05) = -2.8741`，与 `statsmodels.tsa.adfvalues.tau_c_2010[0]` 逐值一致（F-2）；
  - T036 定向 **14 passed**；全量 2353/36/0。
- **相关性**：引入第二判据无需重新论证检验有效性，只需裁决「如何与先验阈值组合」。

#### F-7 性能归因勘误与真实面板行为（T1，Step 2 修正）

- **勘误（§8 R-2）**：v1.0 将 **Little MCAR EM**（`missing_diagnoser._little_mcar_test`，P-043 范围）的 N>80 爆炸读数（N=80 → 1.01 s；**N=120 → 194.9 s**；N=160 → >25 min，[FOLLOWUP §2.3](../p036-statistical-caliber/FOLLOWUP_U6_U7.md)）误归因于本批检验路径。该读数**不适用于** `StatisticalClassifier`。
- **本批路径的实际性能**：[statistical_classifier/__init__.py](../../modules/statistical_classifier/__init__.py) L35 docstring「O(T×N) 向量化（无 for 循环），231 期 × 100 股 < 5 ms」——⚠️ 文档声明，Step 9 须计时实测。
- **真实面板行为**：P-036 U-6 快照（`out/p036_u6_real_snapshot.{json,md}`）——`LT_debt_ratio` 242×5589 mixed→mixed；`UTR_turnover` 12×5659 dynamic→mixed（T=12 → 临界值 −3.155）。短历史因子在统计口径下标签可能漂移 → 支撑验收③的 before/after 快照。
- **相关性**：接入的护栏不应是「N>80 拦截」，而是「早退契约锁定 + 真实规模计时探针」（U-4 已改写）。

#### F-8 生产无调用（T1）

- **位置**：全仓 Grep `StatisticalClassifier|statistical_classifier`。
- **读数**：代码侧仅 `modules/statistical_classifier/` 自身、`tests/`、`scripts/p036_*` 命中；`modules/factor_health/__init__.py` L4 仅在 docstring 里把 Layer 2 描述为 `StatisticalClassifier`，**不是调用**；`pipelines_v2.py` L1239-L1240 明确不再调用。
- **相关性**：P-041 是「研究产出 → 生产出口」的第一次真实接线，需给出回退点与默认不变承诺。

#### F-9 阈值无出处有仓内自认（T1，双源）

- [classifier.py](../../modules/factor_fingerprint/core/classifier.py) L27-L28 注释只写规则；
- [academic_literature_decision_criteria.md](../../docs/analysis/academic_literature_decision_criteria.md) L18「Routing AR(1) > 0.80 三分类 … **硬编码阈值无依据**」、L198-L206「阈值 0.40/0.80 无学术引文 / AR(1) 点估计有偏 / 忽略统计显著性」。
- **相关性**：无需外部文献即可确证「无出处」（代码 + 仓内评审文档两个独立来源）；外部文献用于支撑替代方案。

### 3.3 与 P-044 的联动面

#### F-10 因子可得时点契约已存在（T1）

- **位置**：[engine.py](../../backtest/engine.py) L76-L96（参数与约束）、L141-L189（解析）、L182-L184（`validate_pit`）；[alignment.py](../../backtest/alignment.py) L23-L65。
- **读数**：
  - `execution_timing ∈ {auto, same_close, next_open, next_close}`（alignment.py L23-L25）；
  - `factor_availability ∈ {None, before_close, close}`，`(availability="close", timing="same_close")` → `PITViolationError`；
  - **`factor_lag_days` 本批仅允许 0，`>0` 抛 `ValueError`，注释「延后 P-041」**（engine.py L96）。
- **含义**：P-041 不需要、也不得重新定义成交时点；若要支持因子滞后，必须复用 `alignment` / `validate_pit`，并把 `factor_lag_days>0` 的语义写进契约。

#### F-11 `alignment` 是唯一可机械读取的 PIT 出口（T1）

- **位置**：[spec/p044 DESIGN](../p044-signal-return-alignment/DESIGN.md) D3（L119-L136）、D7；`alignment.py` L231-L260 `build_alignment_info`。
- **读数**：结果携带 `signal_time` / `execution_time` / `return_start` / `price_basis` / `turnover_timing` / `pit_status` / `consistent` 等字段；默认 A 口径 `pit_status="assumed_before_close"`。
- **含义**：P-041 的分类标签不直接消费价格，但「因子可得时点」的裁决必须引用同一契约，避免出现第二套 `assumed_before_close` 表述。

### 3.4 外部文献

#### S-1 Dickey & Fuller (1979)（T2）

- **元数据**：JASA 74(366), 427-431（WebSearch 结果独立引用）。
- **要点**：DF 单位根检验与 τ 统计量；仓内实现为含截距 τ_μ（P-036 D1）。

#### S-2 MacKinnon (2010)（T2）

- **元数据**：QED Working Paper 1227, Queen's University（Wiley 参考文献列表独立引用）。
- **要点**：以响应面回归给出单位根/协整临界值随样本量的近似；仓内 `_DF_TAU_MU_COEF` 与其 `tau_c_2010` 对读通过（P-036 F-2）。

#### S-3 Lo & MacKinlay (1988)（T2，经 P-036 验证记录）

- **要点**：方差比检验；仓内实现含 m 修正与异方差稳健 z2（P-036 F-5/F-6）。
- **说明**：原文未直读；引用经 P-036 已验证文档转述，Step 2 需保持该标注。

#### S-4 SBAI 回测指南 §3（T2，访问 2026-12-04）

- **要点**：回测须披露「信号与成交是否同一时点」「延迟/滑点与成本假设」。
- **相关性**：支撑 P-041 对「因子可得时点 ≤ 成交时点」的显式裁决。

## 4. 综合分析

### 4.1 关键发现总结

1. **缺口不是路由决策，而是诊断标签与治理记录缺少统计证据**；执行管道由 `pipeline_mode` 唯一决定（F-3）。[置信度: ★★★★★（源码 + v3.4.0 ADR-042 文档）]
2. **生产标签默认来自 soft argmax，`_hard_classify` 只喂置信度**；设计不能把 `primary_type` 当作硬阈值函数的直接输出（F-2）。[置信度: ★★★★★]
3. **`StatisticalClassifier` 的检验已可用且标定通过，但只返回字符串，不暴露 τ_μ / z2**（F-5/F-6）。[置信度: ★★★★★]
4. **双判据的合理边界是 `(0.40, 0.80)` 开区间**；死代码 `_is_in_boundary_zone`（L193-L202，无调用方）定义的是**两阈值附近 ±0.10 窄带**（|ar1−0.80|<0.10 或 |ar1−0.40|<0.10），与整段开区间不是同一概念，设计须显式裁决复用/删除（F-1 + Step 2 复核）。[置信度: ★★★★☆]
5. **性能前提勘误（Step 2）**：N>80 超线性属 Little MCAR EM（P-043 范围）；`StatisticalClassifier` 本身为向量化 O(T×N)（docstring <5 ms，待实测）（F-7）。[置信度: ★★★★☆]
6. **因子可得时点必须复用 P-044 契约**；`factor_lag_days` 当前被显式禁为 0，是 P-041 的待裁决点（F-10/F-11）。[置信度: ★★★★★]

### 4.2 技术 landscape：四种接入强度

| 方案 | 做法 | 满足验收 | 风险 |
|---|---|---|---|
| A 读数出口 | `ClassificationResult` 加 `tau_mu` / `vr_z2` / `stat_test_status`；标签不变 | ②④ | 低；但不解决标签证据问题 |
| B 边界区双判据 | 仅 `0.40 < ar1 < 0.80` 内用 τ_μ（+z2 次级）改写 `primary_type`；区外保持先验阈值 | ①②③④ | 中；需 before/after 快照与逐项归因 |
| C 全量替换 | 用 `StatisticalClassifier.classify` 直接产出标签 | ②③ | 高；改变所有标签，N>80 不可用，且丢失先验信息 |
| D 接入路由 | 让诊断标签决定执行管道 | — | **拒绝**：与 v3.4.0 ADR-042 冲突（F-3） |

**倾向**：A + B 的组合——先保证读数出口（A），再在边界区启用双判据（B）；C/D 明确拒绝并留痕。

### 4.3 研究空白

- 无公开文献支持 `0.40 / 0.80` 作为因子三分类阈值（仓内文档已自认）。
- 仓内没有「先验阈值 + 形式检验」的组合规则先例；需要本批定义 zone / tie-break / 回退。
- 没有「因子可得时点」在分类层的表述；只能借用 P-044 的 `alignment` 契约。
- 没有针对 N>80 的分类降级策略（跳过检验 or 抽样）的先例。

## 5. 幻觉抑制审查（Step 2 预检）

### 5.1 文献验证

| 引用 | ID / URL | 验证方式 | 状态 |
|---|---|---|---|
| Dickey & Fuller (1979) | JASA 74(366): 427-431 | WebSearch 结果独立引用；原文未直读 | ⚠️ 元数据已验证 / 内容经 P-036 转述 |
| MacKinnon (2010) | QED WP 1227 | WebSearch（Wiley 参考文献）独立引用 | ⚠️ 元数据已验证 / 内容经 P-036 转述 |
| Lo & MacKinlay (1988) | RFS 1(1): 41-66 | 经 P-036 RESEARCH 已验证记录 | ⚠️ 原文未直读 |
| SBAI Backtesting Guide | `sbai.org/.../ARP-Backtesting.pdf` | WebSearch 摘要 §3 | ⚠️ 未直读（发布日未取证） |

### 5.2 技术声明验证

| 声明 | 来源 | 验证状态 |
|---|---|---|
| 生产分类器实例化于 L1057，阈值 0.80/0.40 | `pipelines_v2.py` L1057 + `classifier.py` L27-L28 | ✅ 直读 |
| 默认 `soft_boundary=True`，标签来自 sigmoid argmax | `classifier.py` L29 / L86-L122 / L133-L166 | ✅ 直读 |
| `_hard_classify` 只用于置信度 | `classifier.py` L96 / L174-L191 | ✅ 直读 |
| `_is_in_boundary_zone` 无调用方 | 全仓 Grep（仅定义 L193-L202） | ✅ 直读 |
| 执行管道由 `pipeline_mode` 唯一决定 | `pipelines_v2.py` L1239-L1248 | ✅ 直读 |
| `FactorRoutingRecord` 同时记录执行事实与诊断标签 | `pipelines_v2.py` L647-L658 / L1273-L1288 | ✅ 直读 |
| `StatisticalClassifier` 生产 0 调用 | 全仓 Grep + L1239-L1240 注释 | ✅ 直读 |
| DF/VR 标定读数 | P-036 CHECKLIST F-2/F-3/F-6 | ✅ 已 verified 文档 |
| StatisticalClassifier 向量化 <5 ms（231×100） | [statistical_classifier `__init__.py`](../../modules/statistical_classifier/__init__.py) L35 docstring | ⚠️ 文档声明，Step 9 计时实测 |
| Little MCAR EM N>80 爆炸（N=120 → 194.9 s） | [FOLLOWUP §2.3](../p036-statistical-caliber/FOLLOWUP_U6_U7.md) + `out/p036_u7_probe.md` | ✅ 已落档工件（属 P-043 范围，非本批路径） |
| `factor_lag_days>0` 抛 ValueError | `engine.py` L96 / L182-L184 | ✅ 直读 |

### 5.3 待修正项

- [x] REVIEW §2.1 的「决定变换/中性化路径」**已标为框架修正**（F-3：路由由 `pipeline_mode` 唯一决定）；§4.1 第 1 条与 §5.2 均按修正表述。
- [x] 「纯阈值三分支」**已限定为 `_hard_classify`**（F-2）；生产默认是 sigmoid argmax。
- [x] `_is_in_boundary_zone` 死代码**已补语义精度**（±0.10 窄带 ≠ 整段开区间，§4.1 第 4 条）；复用/删除裁决留 U-1。
- [x] 外部文献保持「未直读原文」标注；Lo & MacKinlay 元数据已由 WebSearch 独立解析（RFS 1(1): 41-66），其行升「ID 可解析」，内容仍经 P-036 转述。
- [x] **R-1（P2）**：U-1/§6.1 的「τ_μ 拒绝单位根 → static 侧」映射与 F-5 投票语义矛盾——已改为完整投票映射（见 §8）。

## 6. 对设计的输入

### 6.1 可用的技术方案

1. **读数出口**：`ClassificationResult` 增 `tau_mu: float | None`、`vr_z2: float | None`、`stat_test_status: str`（如 `not_run` / `run` / `skipped_n_gt_80`）；`FactorType` 词表不变。
2. **双判据规则（Step 2 修正映射）**：`0.40 < ar1 < 0.80` 为 boundary zone；区内复用 `StatisticalClassifier` 投票语义（F-5）——τ_μ 拒绝单位根 **且** VR z2 拒绝 → `static`；τ_μ 拒绝 **且** VR 不拒绝 → `dynamic`；τ_μ 不拒绝 → `mixed`。v1.0 的「拒绝 → static 侧 / 不拒绝 → dynamic 侧」为错误映射（漏 VR 维度、且把「不拒绝」错配到 dynamic），已修正；区外保持先验阈值。
3. **快照与归因**：对每个进入 zone 的因子记录 `{factor, ar1, tau_mu, vr_z2, before_type, after_type, reason}`，形成 before/after 工件。
4. **性能护栏**：N>80（或 `T < vr_q*2`）时跳过统计检验，`stat_test_status="skipped"` 并披露原因，标签退回先验阈值。
5. **PIT 联动**：分类层不定义成交时点；只在文档/报告中引用 `alignment.pit_status`，`factor_lag_days` 语义按 P-044 `validate_pit` 处理。

### 6.2 关键约束

- `FactorType` 四值（`static` / `dynamic` / `mixed` / `unknown`）不变（[fingerprint.py](../../modules/factor_fingerprint/core/fingerprint.py) L27-L32）。
- `ClassificationResult` 只做**加法**字段；既有构造点（`classifier.py` L80-L84、`pipelines_v2.py` L1535-L1538）不得破坏。
- **禁止看标签结果事后调 0.40 / 0.80 或 zone 宽度**；阈值来源只允许「先验 + 文献/仓内既有配置」。
- 默认路径（无 descriptions、N≤80、正常 AR(1)）的标签与既有测试必须逐项可复现；任何标签变化必须有 before/after 与归因。
- 与 P-044 的 `alignment` 契约不得重复定义；`factor_lag_days>0` 的语义必须由 `validate_pit` 统一承载。
- N>80 必须有护栏与披露，不得让生产在未告警的情况下跑分钟级/小时级检验。

### 6.3 风险

| 风险 | 说明 | 缓解 |
|---|---|---|
| 标签漂移面被低估 | `get_classification_summary` / 治理 hook / 规格日志都消费标签 | 全量 grep 消费面；快照逐因子归因 |
| 软分类与双判据冲突 | `primary_type` 是 sigmoid argmax，不是硬阈值 | zone 判定用 `ar1` 本身；改写时同时更新 `primary_prob` 口径并在报告中标注 `label_source` |
| 性能预算 | docstring <5 ms 未实测；真实面板规模待计时 | Step 9 计时探针（U-4）+ 早退契约测试 |
| 语义融合路径漏接 | `descriptions` 存在时走 `semantic_fusion`，同样依赖阈值 | U-5 明确定义该路径的处置 |
| 死代码误用 | `_is_in_boundary_zone` 从未被调用 | U-1 裁决复用/删除，并加测试 |

### 6.4 未决项登记（四元块）

- **U-1 boundary zone 定义与平票规则（Step 2 修正）**
  - **判据**：DESIGN 给出区间（建议 `0.40 < ar1 < 0.80` 开区间）、**完整投票映射**（τ_μ × VR z2 → 三标签）、平票/NaN 回退、`_is_in_boundary_zone` 复用/删除裁决，并有单测
  - **触发条件**：进入 Step 3 设计时
  - **当前倾向**：区内沿用 F-5 投票语义（stationary + VR 拒绝 → static；stationary + VR 不拒绝 → dynamic；非 stationary → mixed）；VR z2 同时作为读数出口；`tau_mu` 为 NaN → 保持先验标签并标 `stat_test_status="not_testable"`
  - **证据等级**：E2（F-5/F-6 + 源码直读；Step 2 修正错误映射）

- **U-2 双判据是否改写 `primary_type`**
  - **判据**：DESIGN 在 A（只加字段）与 B（边界区改写）之间裁决，并给出被拒方案代价；若选 B，必须定义 `primary_prob` / `confidence` 的新口径
  - **触发条件**：Step 3
  - **当前倾向**：A+B 组合——默认只加字段；边界区改写标签，并附 `label_source ∈ {"prior","stat_test"}` 供报告区分
  - **证据等级**：E2

- **U-3 因子可得时点 / `factor_lag_days` 裁决**
  - **判据**：DESIGN 明确本批是否仍禁 `factor_lag_days>0`；若放开，必须复用 P-044 `validate_pit` 并定义 `alignment` 输出
  - **触发条件**：Step 3；若放开则连带 Step 9 的 PIT 测试
  - **当前倾向**：本批维持 `factor_lag_days=0`，仅在报告中引用 `alignment.pit_status` 披露「因子 t 日收盘前可得」；lag>0 单独立项，避免与分类标签混批
  - **证据等级**：E2（engine L96 + P-044 DESIGN D3）

- **U-4 性能护栏与预算（Step 2 改写：原 N>80 护栏前提不成立）**
  - **判据**：Step 9 对真实规模面板（如 242×5589 或 231×500）实测 `classify` 计时且 ≤ 预算（建议 ≤1 s/因子）；早退契约 `T < vr_q*2 or N < 10 → 'static'` 有测试锁定
  - **触发条件**：Step 3（设计探针与预算行）/ Step 9（实测）
  - **当前倾向**：**不新增 N>80 拦截护栏**——向量化实现无超线性证据；Little EM 的 N>80 护栏属 P-043 范围；本批仅锁定早退 + 计时披露
  - **证据等级**：E2（docstring + U-6 快照）→ Step 9 后升 E5

- **U-5 语义-统计融合路径的处置**
  - **判据**：DESIGN 定义 `descriptions` 非空时是否同样进入双判据；若不进入，须在输出标注
  - **触发条件**：Step 3
  - **当前倾向**：先只覆盖纯统计路径（`batch_classify`）；融合路径标 `stat_test_status="not_applied"`，双判据作为独立后续项
  - **证据等级**：E3（`semantic_fusion.py` L201-L221 / L260-L267 经 Grep 定位，未直读全文、未跑融合样例）

## 7. 参考文献

| # | 来源 | Layer | 日期 | 版本 / 定位 |
|---|---|---|---|---|
| 1 | [PROGRESS.md](../../docs/PROGRESS.md) P-041 行 | T1 | 2026-12-04 | 登记时点版本（工作树） |
| 2 | [REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) | T2 | 2026-12-04 | v1.4（§2.1；框架修正见本文件 F-3） |
| 3 | [classifier.py](../../modules/factor_fingerprint/core/classifier.py) | T1 | 2026-12-04 | 包版本 3.12.1；L24-L220 |
| 4 | [statistical_classifier/__init__.py](../../modules/statistical_classifier/__init__.py) | T1 | 2026-12-04 | 包版本 3.12.1；L38-L225 |
| 5 | [pipelines_v2.py](../../pipelines_v2.py) | T1 | 2026-12-04 | 包版本 3.12.1；L647-L658 / L1051-L1301 / L1488-L1521 / L2297-L2334 |
| 6 | [semantic_fusion.py](../../modules/factor_fingerprint/core/semantic_fusion.py) | T1 | 2026-12-04 | 包版本 3.12.1；L201-L221 / L260-L267 |
| 7 | [fingerprint.py](../../modules/factor_fingerprint/core/fingerprint.py) | T1 | 2026-12-04 | `FactorType` L27-L32 |
| 8 | [p036 CHECKLIST](../p036-statistical-caliber/CHECKLIST.md) | T1 | 2026-12-04 | v1.3 done（67/67；T036 14 passed） |
| 9 | [FOLLOWUP_U6_U7.md](../p036-statistical-caliber/FOLLOWUP_U6_U7.md) | T1 | 2026-12-02（v1.1 recorded） | §2.3 读数 / §4 方案 A-C（属 Little MCAR，P-043 范围） |
| 10 | [p044 DESIGN](../p044-signal-return-alignment/DESIGN.md) | T1 | 2026-12-04 | v1.2 verified；D3 L119-L136 |
| 11 | [p044 IMPLEMENTATION](../p044-signal-return-alignment/IMPLEMENTATION.md) | T1 | 2026-12-04 | v1.1 verified；`validate_pit` / alignment |
| 12 | [engine.py](../../backtest/engine.py) | T1 | 2026-12-04 | 包版本 3.12.1；L76-L96 / L182-L184 |
| 13 | [alignment.py](../../backtest/alignment.py) | T1 | 2026-12-04 | P-044 落地版；L23-L65 / L231-L260 |
| 14 | [academic_literature_decision_criteria.md](../../docs/analysis/academic_literature_decision_criteria.md) | T1 | 工作树 | L18 / L198-L206（阈值无引文自认） |
| 15 | Dickey & Fuller (1979) | T2 | 1979（元数据经 WebSearch 核验，访问 2026-12-04） | JASA 74(366): 427-431；原文未直读 |
| 16 | MacKinnon (2010) | T2 | 2010（元数据经 WebSearch 核验，访问 2026-12-04） | QED WP 1227；原文未直读 |
| 17 | Lo & MacKinlay (1988) | T2 | 1988（RFS 1(1): 41-66；WebSearch 解析 + 访问 2026-12-04） | 原文未直读；实现经 P-036 验证 |
| 18 | SBAI, *Guide to Backtesting and Risk Assessment* | T2 | 访问 2026-12-04（发布日未取证） | PDF 摘要 §3 |

---

## 8. Step 2 异构复核记录（2026-12-04）

> **异构声明**：§1-§7 由 DeepSeek-V4.1-Flash 会话撰写；本复核由 GLM-5.3-Flash 会话执行 → 异构成立。
> **方式**：① 代码锚点逐个回读（classifier.py / statistical_classifier 全文 / pipelines_v2.py 六段 / engine.py L76-L96+L182-L184 / alignment.py L23-L65 / fingerprint.py L27-L32 / academic_literature L18+L198-L206 / test_engine L780-L797）；② 调用面复核（`StatisticalClassifier` 在 pipelines_v2.py 仅 L1239 注释；`_is_in_boundary_zone` 无调用方）；③ 依据文档回读（p036 CHECKLIST / **FOLLOWUP 全文** / p044 DESIGN D3）；④ 外部引用标识符解析（WebSearch 三次）。

**结论：PASS_WITH_FIXES**——0×P1 / 2×P2 / 3×P3，全部就地修复：

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P2 | U-1/§6.1 双判据映射错误：「τ_μ 拒绝单位根 → static 侧，不拒绝 → dynamic 侧」与 F-5 投票语义矛盾（漏 VR 维度；「不拒绝单位根」应映射 mixed 而非 dynamic） | 已修：改为完整投票映射（stationary × VR → 三标签），U-1 与 §6.1 同步 |
| R-2 | P2 | F-7/U-4/§4.1-5/§6.3 性能归因错误：N>80 爆炸读数（194.9 s@N=120）属 **Little MCAR EM**（`missing_diagnoser`，P-043 范围），非 `StatisticalClassifier`（向量化，docstring <5 ms） | 已修：F-7 改写为勘误 + 真实面板行为证据（U-6 快照 LT/UTR）；U-4 改写为「早退锁定 + 计时探针」，删除 N>80 拦截倾向 |
| R-3 | P3 | FOLLOWUP 引用行节号/日期不准（读数在 §2.3 非 §4；文档日期 2026-12-02 非 12-04） | 已修：§7 行 9 订正 |
| R-4 | P3 | `_is_in_boundary_zone`（±0.10 窄带）与「(0.40, 0.80) 开区间」是两个不同概念，原文并置易误读 | 已修：§4.1 第 4 条补语义精度 |
| R-5 | P3 | Lo & MacKinlay (1988) 元数据未独立解析 | 已修：WebSearch 三独立源解析（WashU/MIT/NBER），§5.1 升「ID 可解析」，内容标注不变 |

**复核确认的关键锚点**：engine L96 `factor_lag_days>0` 抛错注释「延后 P-041」——P-044 已为 P-041 预留接口，U-3 联动成立；p036 U-6 真实快照（LT mixed→mixed / UTR dynamic→mixed）为验收③ before/after 快照的既有先例；`StatisticalClassifier` 生产 0 调用（pipelines_v2.py 仅 L1239 注释）成立。

---

**Review 签字**: _________ 日期: _________
