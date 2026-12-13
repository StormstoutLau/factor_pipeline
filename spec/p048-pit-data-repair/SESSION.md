# 批次 Session：PIT 数据侧修复（P-048）

---
id: p048-pit-data-repair-SESSION
type: session
version: 1.4
status: draft
date: 2026-12-09
depends: [p029-reverse-causality-diagnostics-CHECKLIST, p044-signal-return-alignment-DESIGN, p026-external-data-refresh-SESSION]
upstream: null
---

> **批次**：P-048 PIT 数据侧修复（P-029 G-5 升格）
> **档位**：**T3**（调研 / 立项阶段：Layer-0 研究 / 文档，零代码）；若 Stage B 裁决进入实施 → 按 **T1** 扩档（`backtest/` loader + `tests/`）
> **判档依据**（SPEC_PROCESS 判档规则 1）：本阶段改动路径 = `docs/PROGRESS.md` / `docs/PROJECT_STATUS.md` / `spec/p048-pit-data-repair/`，与 `{scripts/, tests/, tools/, .pre-commit-config.yaml, .github/workflows/}` 交集为 **∅** → Layer-0 → T3。
> **裁剪理由**：本批先裁决「内部可修复面 / 外部依赖面 / 披露面」；不修源数据、不接生产、不改默认路径。任何 loader 或数据清洗实施另按 T1 执行。
> **Spec 步骤**：T3 五步决策流（判档 → 事实核对 → 裁决 → 实施 → 验收）；立项登记、Step 1 调研、Step 2 独立复核与 **Step 3-4 裁决（DESIGN v1.2 verified，2026-12-09）** 已完成；**Stage B（T1）实施已启动（2026-12-13）**——用户批准 D10（patch 3.17.2）与 §6 ③（`as_of` 不实施）两项。
> **回退点**：本阶段未产生代码改动；回退 = `git checkout -- docs/PROGRESS.md docs/PROJECT_STATUS.md spec/p029-reverse-causality-diagnostics/CHECKLIST.md spec/p030-ipca-dml-bayesian-research/RESEARCH.md` + 删除本目录。

---

## 0. 决策流（五步）

| 步 | 动作 | 结论 | 证据出口 |
|---|---|---|---|
| 1 | 判档与登记 | **已完成（2026-12-08）**：T3；PROGRESS 登记 P-048（P2 / pending） | `docs/PROGRESS.md` P-048 行 |
| 2 | 事实核对（Step 1） | **已完成（2026-12-08）**：消费面 C-1~C-5（E2 键 0 生产消费、G-5 触发未成立）+ 加载/契约面 L-1~L-6 + 执行层边界 X-1~X-2 + 数据面 D-1~D-6 + M-1~M-4 可修复面分级 + 方案 A1~A4/B/C/D；探针未执行（untrusted）已披露；**Step 2 独立复核完成（PASS_WITH_FIXES，0×P1/2×P2/2×P3，F-1~F-4 已订正）→ RESEARCH v1.1 verified** | [RESEARCH.md](RESEARCH.md) §3 / §7 / §10 |
| 3 | 裁决（Step 2-4） | **已完成（2026-12-09）**：A1 掩码 + A3 provenance **进入 Stage B**；A2 `as_of` 与 A4 契约激活 **不进入**；B 否决；C 为默认基线；D 归 DA-2 / P-026。**Step 4 独立复核 PASS_WITH_FIXES（0×P1/10×P2/5×P3，F-1~F-15 已订正；同基座降级已声明）** → DESIGN v1.1 verified | [DESIGN.md](DESIGN.md) §1 / §3 / §8 |
| 4 | 实施 | **已启动（2026-12-13）**：用户批准 **D10 = patch 3.17.2** 与 **§6 ③ 偏离（`as_of` 不实施，记「偏离已批准」）**；T1 白名单 `backtest/pit_mask.py`（新增）+ `factor_pivot.py`（仅 `get_loaded_at_max`）+ `cached_data_loader.py`（仅 `status()` 加法键 `provenance`）+ `tests/test_backtest/test_p048_pit_repair.py`（T048-1~11） | IMPLEMENTATION.md |
| 5 | 验收 | 待执行：PROGRESS ①~⑦ 映射 + E-TODO 出口 | SESSION §6 |

---

## 1. 立项信息与范围

### 1.1 立项依据

- **直接来源**：[P-029 CHECKLIST §11 G-5](../p029-reverse-causality-diagnostics/CHECKLIST.md#L264-L272)「PIT 数据侧修复（上市前记录清除 / `as_of` 接入）」，原触发条件「若 F-23/E2 读数被下游消费」。
- **继承披露**：[P-030 RESEARCH F-9](../p030-ipca-dml-bayesian-research/RESEARCH.md#L73) 将 PIT 缺陷列为 IPCA / 贝叶斯研究的前置约束。
- **数据治理上位项**：[PROJECT_STATUS P1-B DA-2](../../docs/PROJECT_STATUS.md#L261)（历史成分 / 公告日 / 退市覆盖，外部采购）与 [P-026](../../docs/PROGRESS.md#L39)（barra / 行业 / 市值刷新，blocked）。
- **用户指令**：2026-12-08「起草立项登记」。

### 1.2 问题定义

P-029 的 PIT 审计给出四项阻断（`out/p029_reverse_causality.json`）：

| # | 缺陷 | 读数 | 性质 |
|---|---|---|---|
| P-1 | **上市前记录**：因子面板含 `date < list_date` 的取值 | 违例 **1682 / 5569**（30.2%） | 内部可掩码；源数据清洗需外部 |
| P-2 | **构造输入无 `as_of`**：因子加载不按决策时点截断 | `factor_has_as_of=false`；`price_has_as_of=true` | 内部可加 API；真实公告日需外部 |
| P-3 | **provenance unknown**：因子库 `loaded_at` 不可得 | `db_loaded_at_max="unknown"` | 内部可落库 / 标注 |
| P-4 | **早变更**：≤5 日变更占比超阈值 | **1.05%**（>1%） | 仅能披露 + 可疑清单；无公告日不可定罪 |

> **关键约束**：P-029 已明确「不做上市前过滤」（[DESIGN L294](../p029-reverse-causality-diagnostics/DESIGN.md#L294)）。本批若实施清除 / 掩码，**不得回写源数据**，只能在加载 / 对齐层 opt-in，并保留 before/after 计数。

### 1.3 范围

1. **上市前记录修复**：规则定义（按 `list_date` 掩码 / 剔除）、before/after 计数、opt-in 开关、默认路径零变更。
2. **`as_of` / 公告日契约**：因子加载 API 支持决策时点截断；真实公告日 / 修订日缺失时显式 `unknown`，禁止用「最新修订」冒充 PIT。
3. **provenance 落库**：因子 / 价格加载记录 source、`loaded_at`、版本；缺失时 `unknown` 而非静默。
4. **下游消费面审计**：E3 / E5 / E6 / Layer 3 / P-027 / P-030 是否消费 P-029 E2 读数；确定修复优先级与触发条件。
5. **外部依赖登记**：公告日 / 历史成分 / 退市覆盖归入 DA-2 / P-026，不在本批伪造。

### 1.4 非目标

- 不修 `E:\Ashare_data` 源文件；不伪造公告日 / 修订日。
- 不替代 P-026（barra / 行业 / 市值）与 DA-2（外部采购）。
- 不覆盖 P-044 执行层 PIT 契约（`signal t → 执行 t+1 → 收益 t+1`）。
- 不接 `fit/transform`、不加 pipeline 默认开关、不新增 τ 消费者。
- 不新增运行时依赖。

---

## 2. 事实核对计划（Step 1，F 类）

| # | 待核事实 | 预期来源 |
|---|---|---|
| F-1 | P-029 E2 四项阻断读数与样本口径 | `out/p029_reverse_causality.json` L296-L381 |
| F-2 | 因子加载无 `as_of`、长表取 `MAX(loaded_at)`、宽表忽略 `loaded_at` | `backtest/factor_pivot.py` L50-L76 / L178-L219；`backtest/cached_data_loader.py` L128-L151 |
| F-3 | 价格加载有 `as_of` | `backtest/cached_data_loader.py` L153-L181 |
| F-4 | 原始财务 120 文件无公告日 / 修订日字段 | `out/p029_raw_scan.json`；`E:\Ashare_data\raw_fundamentals\**` |
| F-5 | 数据面板规模与 `list_date` 覆盖 | `E:\Ashare_data\_converted\manifest.json`；`list_date_df.pkl` 5797×1 |
| F-6 | P-044 只覆盖执行层 PIT 契约 | `backtest/alignment.py` L197-L222；`backtest/data_contract.py` L591-L624 |
| F-7 | P-026 / DA-2 覆盖范围不含 `list_date` / `as_of` | PROGRESS P-026 行；PROJECT_STATUS DA-2 |
| F-8 | 下游对 E2 读数 0 消费（触发条件未成立） | Grep E2 键；P-030 研究只读 |
| F-9 | `construction_id` / `premium_stage` 仅文档概念 | P-030 F-7；EIV 敏感性报告 |

---

## 3. 候选方案（Step 3-4 裁决）

| 方案 | 内容 | 优点 | 代价 / 风险 | 倾向 |
|---|---|---|---|---|
| **A. 内部掩码 + provenance + `as_of` API** | 加载 / 对齐层按 `list_date` 掩码；记录 source / `loaded_at`；因子加载增加 `as_of` 参数；默认关 | 零源数据改动；可测试；可 before/after | 不能证明真实公告日；掩码会改变历史样本 | **推荐 Stage B** |
| B. 源数据清洗 | 直接清除上市前记录、回填公告日 | 一次性干净 | 改外部数据；不可回退；公告日需采购 | 否决（越权） |
| C. 仅披露 + 可疑清单 | 保持数据不变，报告标注 PIT not_supported | 零风险 | 不解决 30.2% 违例 | **作为默认基线** |
| D. 外部采购（DA-2 / P-026） | 公告日 / 修订日 / 历史成分 / 退市覆盖 | 唯一能「证明 PIT」的路径 | 外部依赖，周期不可控 | 并行登记，不阻塞 A/C |

**倾向**：A + C 先行，D 归入 DA-2；B 否决。

---

## 4. 分阶段计划

| 阶段 | 内容 | 档位 | 出口 |
|---|---|---|---|
| **Stage A 调研** | Step 1：消费面审计 + 内部可修复面 + 外部依赖面 + 读数复算 | T3 | RESEARCH.md v1.0 |
| **Stage A 裁决** | Step 2-4：方案 A/C/D 取舍；确定是否进入 T1 | T3 | SESSION §裁决 或 DESIGN.md |
| **Stage B 实施**（仅裁决通过项） | loader 掩码 + provenance + `as_of` 接口 + 单测；默认零变更 | T1 | IMPLEMENTATION / CHECKLIST |
| **Stage C 外部数据** | 公告日 / 历史成分 / 退市覆盖 | — | DA-2 / P-026 交付后另立 |

---

## 5. U 未决项（与 [RESEARCH §6](RESEARCH.md) 同步，Step 2 F-1）

| # | 未决项 | 判据 | 当前倾向 |
|---|---|---|---|
| U-1 | 上市前记录：掩码 / 剔除 / 仅披露 | before/after 计数 + premium 漂移；默认路径是否零变更 | **掩码 + 披露**（不改源数据） |
| U-2 | `as_of` 在宽表路径是否可实现 | 宽表是否多行修订（`loaded_at` 已在 schema，需对外部 DB 实测） | 长表先行；宽表待实测 |
| U-3 | provenance 粒度 | 文件级 `loaded_at` 是否足够 | 文件级 + `unknown` 回退 |
| U-4 | 是否激活 `pit_required` | 因子字段能否进入契约 | 随 A1 可选 |
| U-5 | 默认路径 / 缓存键策略 | 现有 SHA / 缓存是否可保持 | 默认关；`as_of` 开启才换键 |
| U-6 | 优先级升级条件 | P-030 Stage B / 生产消费 E2 | 当前 P2；消费即升 P1 |
| U-7 | before/after 读数 | 受信环境补跑探针 | `LT_debt_ratio` 先行 + 6 因子复算 |
| U-8 | 验收因子范围 | 单因子 or 6 因子 | `LT_debt_ratio` + P-032 六因子 |
| U-9 | 版本策略 | T1 代码实施是否 patch | 代码实施则 patch；T3 不升版本 |

---

## 6. 验收标准（PROGRESS P-048 ①~⑦ 映射）

| # | 验收标准 | 落点 |
|---|---|---|
| ① | 独立 spec 批次：Step 1 消费面 / 可修复面 / 外部依赖面调研 | Stage A RESEARCH.md |
| ② | 上市前记录规则 + before/after 计数（1682/5569 → 修复后计数） | Stage B（T1）或 Stage A 裁决 |
| ③ | `as_of` / 公告日契约：内部 API + 缺失 `unknown` 策略 | Stage B（T1） |
| ④ | provenance 落库 / 标注：source + `loaded_at` 可追溯 | Stage B（T1） |
| ⑤ | 下游消费面审计：E3/E5/E6/Layer3/P-027/P-030 对 E2 读数 0 消费 | Stage A |
| ⑥ | 默认路径零变更、零新增依赖、不新增 τ 消费者 | Stage B 守护测试 |
| ⑦ | 结论 + 重访条件 + 与 P-026 / DA-2 / P-044 边界落文档 | Stage A §裁决 |

---

## 7. 风险与重访条件

| # | 风险 | 缓解 | 重访条件 |
|---|---|---|---|
| R-1 | 掩码改变历史样本 → premium 读数漂移 | opt-in + before/after 对照 + 默认关 | 若生产路径需消费 → 另立批次 |
| R-2 | 无公告日 → 仍不能证明 PIT | 显式 `unknown` + 可疑清单；不宣称支持 | DA-2 交付公告日 |
| R-3 | 退市覆盖 / 幸存者偏差不可内部修复 | 披露；归 DA-2 | 外部数据交付 |
| R-4 | 越权修改外部源数据 | 只在加载层处理；源文件只读 | 若获授权清洗 → 另立数据批 |
| R-5 | 范围蔓延到生产接线 | 独立 loader 参数 + 默认关；T1 白名单 | 用户明确要求接线 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-08 | 立项登记：P-029 G-5 升格为 P-048；T3 调研阶段；问题定义 P-1~P-4 / 范围 / 非目标 / 候选方案 A-D / 分阶段 / U-1~U-8 / 验收①~⑦ 落档 |
| 1.1 | 2026-12-08 | Step 1 调研完成：新增 [RESEARCH.md](RESEARCH.md) v1.0 draft——消费面 C-1~C-5（E2 键 0 生产消费、G-5 触发未成立）/ 加载面 L-1~L-6（因子无 `as_of`、宽表无 PIT、长表 `MAX(loaded_at)`、`pit_required` 默认 0 处）/ 数据面 D-1~D-6 / M-1~M-4 分级 / A1~A4+B/C/D 方案 / U-1~U-9；探针未执行（untrusted）已披露；Step 2 待启动 |
| 1.2 | 2026-12-08 | Step 2 独立复核完成（PASS_WITH_FIXES，0×P1/2×P2/2×P3）：RESEARCH 升 **v1.1 verified**——F-1 本文件 §5 同步 U-1~U-9（P2）/ F-2 宽表 as-of 可实现性改判「未定需实测」（P2：`loaded_at` 已在 schema，写入侧仓外）/ F-3 引言与账本残留订正 / F-4 pit_required 范围限定（tests L118 用例）；§0 决策流同步；下一步 Step 3-4 裁决 |
| 1.3 | 2026-12-09 | Step 3-4 裁决完成：新增 [DESIGN.md](DESIGN.md) **v1.1 verified**——D1 掩码进入（post-load 纯函数 + 方向约定 + 预注册唯一缺失策略）/ D2 `as_of` 不进入（宽表与长表分别否决）/ D3 provenance 进入（六态对齐 P-029 + `status()` 加法键）/ D4 契约激活不进入 / D5 T1 白名单 / D6 分态文案 / D7 四方边界 / D8 T048-1~11 / D9 维持 P2 / D10 版本策略待批准 / D11 验收因子范围；新增事实 N-1~N-11；INV-1~11；Step 4 独立复核 PASS_WITH_FIXES（0×P1/10×P2/5×P3，F-1~F-15 已订正；同基座降级声明）；§0 决策流同步；Stage B 待启动 |
| 1.4 | 2026-12-13 | **用户批准两项待批决策**：D10 版本策略 = **patch 升 3.17.2**（同步版本锚点）；§6 ③ `as_of` / 公告日契约 = **偏离已批准**（D2 裁决不实施，验收③记「偏离已批准」不阻塞）；§0 决策流第 4 步改「已启动」；DESIGN 升 v1.2 记录批准 |
