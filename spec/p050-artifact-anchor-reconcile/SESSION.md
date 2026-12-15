# 批次 Session：默认工件锚点对账（P-050）

---
id: p050-artifact-anchor-reconcile-SESSION
type: session
version: 1.1
status: verified
date: 2026-12-15
depends: [p018-factor-pipeline-streaming-CHECKLIST]
upstream: null
---

> **批次**：P-050 默认工件锚点对账（P-018 G4 暴露的账本缺口）
> **档位**：**T3**（Layer-0 纯文档 / 账本）
> **判档依据**（SPEC_PROCESS 判档规则 1）：改动路径 = `docs/PROGRESS.md` / `docs/PROJECT_STATUS.md` / 本目录，与 `{scripts/, tests/, tools/, .pre-commit-config.yaml, .github/workflows/}` 交集为 **∅** → Layer-0 → T3。
> **裁剪理由**：零代码 / 零版本 / 零门禁；不建四件套，以本 session + PROGRESS 行 + `PROJECT_STATUS` 锚点台账交付（同 P-019 口径）。
> **Spec 步骤**：T3 五步决策流（判档 → 事实核对 → 裁决 → 实施 → 验收）。
> **回退点**：`git checkout -- docs/PROGRESS.md docs/PROJECT_STATUS.md` + 删除本目录；本批不产生代码/版本/工件改动。

---

## 0. 决策流（五步）

| 步 | 动作 | 结论 | 证据出口 |
|---|---|---|---|
| 1 | 判档与登记 | T3；PROGRESS 登记 P-050 行（立项即登记） | `docs/PROGRESS.md` P-050 行 |
| 2 | 事实核对 | 旧锚点 `82728CE1…` 已不可达、当前确定性输出 `597979DC…`、引用面与工件链已核 | §1 |
| 3 | 裁决 | 方案 A：登记新锚点 + 旧锚点标历史（不改写历史文本） | §3 |
| 4 | 实施 | 仅文档：锚点台账 + 真值源范围 + P-050 行 | §4 |
| 5 | 验收 | 机械核验（哈希 / 引用面 / 零代码 / 历史不可变） | §5 + §7 |

---

## 1. 事实核对（Step 1-2，全部为仓内 E1/E2）

> **F1/F2 口径**：本批不使用外部来源，全部判据来自仓内文件与实跑读数；内部文件以「路径 + 行号」替代来源版本。
> **F3 降级链**：无降级（未使用检索通道）。
> **F4 引用验证表**：N/A——外部引用 0 条。
> **F5 先失败记录**：N/A——无代码 / fixture 改动。

| # | 事实 | 读数 | 来源 |
|---|---|---|---|
| F-1 | 当前默认工件 | `out/capacity_impact.json`：SHA256 **`597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5`**，52,122 B；样本 2020-01-31 → 2026-01-31（73 月）、10bp、AUM 8 档；V1 对账 20 项全 OK | `Get-FileHash`（2026-12-15）；`out/capacity_impact.json` meta |
| F-2 | 历史锚点 | `82728CE103D49AF211DD12DE87D9784040FC909C83FB7A88D521AF30A89B2548`，52,152 B，mtime **2026-11-23 00:17**（早于 v3.14.0 成本口径切换 2026-12-06） | `out/p018_g4/capacity_impact.prerun.json` |
| F-3 | 确定性 | 同日三跑（run1 / run2 / run3）**逐位一致 `597979DC…`**；run3 用 HEAD 版 `pipelines_v2.py`（P-018 A/B），SHA 相同 | `out/p018_g4/{run1.log,run2.json,capacity_impact.run3_head.json}` |
| F-4 | 差异面 | `meta` 全键相同（样本/月份/费率/AUM 网格/单位）；数值差集中在 impact / net / t 项，相对差 ~1%（例：`Q5_EW/100000000/impact_sqrt_c0.5` 0.00649337 → 0.00642368，rel −1.073%），与 v3.14.0「成本 p95 + σ 日内同源」一致 | 前后工件逐字段 diff（§1 注） |
| F-5 | 代码路径隔离 | 默认路径不导入 `factor_pipeline.streaming`；`factor_pipeline/__init__.py` L46-L53 以 try-import 引入 `pipelines_v2`（P-018 对其仅改 `fit` 签名默认参数，不改变数值路径）；**决定性证据**：run3（HEAD `pipelines_v2.py`）与 run1/run2 的 SHA 相同（A/B） | 脚本 import 面 / `__init__.py` L46-L53；G4 |
| F-6 | 引用面 | `docs/**/*.md`（214 文件）：`82728CE1` **76 处**（含 §2.1 台账的历史声明 1 处）、`597979DC` **6 处**；其中两账本（`PROGRESS` 12 + `PROJECT_STATUS` 15 = 27 处）全部为历史记录或已标注失效披露，**现行不变式 0 处**；历史 spec 原文保留 | `Grep`/脚本全目录计数（2026-12-15） |
| F-7 | 证据工件 | `out/p018_g4/`：`capacity_impact.prerun.json`（旧）／`capacity_impact.run2.json`／`capacity_impact.run3_head.json`（新）／`run1.log`（run1 的 SHA 由落盘 `out/capacity_impact.json` 及命令输出佐证） | E2 |
| F-8 | 校准工件 | `out/capacity_calibration.json` / `v394_calibration.json` 均无顶层 `panel_hash`（仅 `config_hash = 1844c385…`）；本批**不重跑** `--calibrate`（39 月分钟重建成本高，且与默认工件锚点无关） | 工件键域 |

> **F-4 差异口径注**：diff 脚本逐字段遍历 `results`，仅打印非零差值；差异集中在 `impact_*` / `net_*` / `t_*`，`gross` / `excess_gross` / `turnover_ann` 等未变。

---

## 2. 偏差清单

- **B-1（锚点漂移）**：多份历史 spec 以 `82728CE1…` 作为默认工件不变式；v3.14.0 成本口径切换后该值不可达，任何按旧锚点新写的 INV 都会误报（P-018 G4 已实测）。
- **B-2（台账缺失）**：仓内无集中「工件锚点台账」，锚点只散落在各 spec 的 INV/CHECKLIST 文本中，无单一现行值可查。
- **B-3（结构性限制）**：`out/` 按 `.gitignore` 不入库（既定约定），锚点无法由 git 守护，只能以「同代码同数据双跑」+ 台账登记约束。

---

## 3. 裁决（Step 3-4）

### 3.1 方案对比

| 方案 | 描述 | 优点 | 代价 / 缺点 | 裁决 |
|---|---|---|---|---|
| **A（选）** | 登记新锚点 `597979DC…` 为现行；旧锚点标「历史，勿再作不变式」；不改写历史 spec/CHANGELOG 原文 | 零代码、零版本；与实跑事实一致；历史不可变 | 需在未来批次引用 SHA 前先查台账（流程约束） | **采纳** |
| B（否） | 回写全部历史 spec，把 `82728CE1…` 改为新锚点 | 字面统一 | 改写历史验收证据，制造「当时读数不存在」的伪一致；命中历史不可变红线 | **否决** |
| C（否） | 重跑校准/调整口径把 SHA 拉回 `82728CE1…` | 无需改台账 | 不可能：差异来自 v3.14.0 已发布的口径变更；回退口径属另一批次且与现状冲突 | **否决** |

### 3.2 决策依据（E1/E2）

1. 当前代码（含 HEAD `pipelines_v2.py`）三跑一致 `597979DC…`（F-3）→ 新锚点是**构建事实**，不是偶发抖动。
2. 旧工件生成于 2026-11-23，早于 v3.14.0（2026-12-06）成本口径切换（F-2/F-4）→ 旧锚点不可由当前代码复现，属**历史锚点**。
3. 旧锚点在 `docs/` 中均为历史记录或已标注失效（F-6），无现行不变式地位 → 只需台账 + 状态视图收口，无需大范围改文。

### 3.3 不变式（INV，本批验收依据）

- **INV-1**：零代码 / 零版本——不编辑 `*.py` / `*.toml` / `*.yaml`，不 bump 版本。
- **INV-2**：历史不改写——历史 spec 与 `CHANGELOG.md` 中既有 `82728CE1…` 原文保留；本批只新增台账与标注。
- **INV-3**：单一现行锚点——`docs/` 中「当前默认工件 SHA」只出现 `597979DC…`；`82728CE1…` 仅以「历史」身份出现（本文件与 PROGRESS 偏差描述除外）。
- **INV-4**：可复现——台账须含复现命令与三跑读数。

---

## 4. 实施记录（Step 5-6，零代码）

| 文件 | 位置 | 改动 |
|---|---|---|
| `docs/PROJECT_STATUS.md` | 头部「更新日期」 | 2026-12-13 → **2026-12-15** |
| `docs/PROJECT_STATUS.md` | §1 路线图 | 新增 **v3.18.0** 行并移动「← 当前在」标记（P-018 收尾时遗漏，本批复核补齐） |
| `docs/PROJECT_STATUS.md` | §2 真值源括注 | P-001 ~ P-049 → **P-001 ~ P-050** |
| `docs/PROJECT_STATUS.md` | §2 新增 **§2.1 工件锚点台账** | 现行 / 历史两行 + 复现与比对命令 + 「历史 spec 原文保留」声明 |
| `docs/PROGRESS.md` | P-049 行后 | 新增 **P-050** 行（T3 裁剪理由 + 验收 ①~④） |

> **零代码自证**：本批未编辑任何 `*.py` / `*.toml` / `*.yaml`；未产生工件（`out/` 仅复读既有 G4 工件）。

---

## 5. 机械核验（Step 8）

### 5.1 哈希复现（INV-4）

```
Get-FileHash out/capacity_impact.json -Algorithm SHA256
→ 597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5   （52,122 B）
三跑：run1 = run2 = run3(HEAD pipelines_v2) = 597979DC…
```

### 5.2 引用面（INV-3）

```
grep -rn "82728CE1" docs/ --include=*.md  → 76 处（214 文件；含 §2.1 台账历史声明 1 处）：全部为历史记录
                                            （PROJECT_STATUS §1 历史版本注 / 「最近完成」表 / PROGRESS 已完成 P 行 /
                                            dev-log / audit / analysis）或已标注失效披露（P-018 / P-050）；
                                            作为「现行不变式」0 处
grep -rn "597979DC" docs/ --include=*.md  → 6 处（P-018 / P-050 披露 + §2.1 台账）
两账本单独计数：PROGRESS 12 / PROJECT_STATUS 15 = 27 处旧锚点
grep -rn "82728CE1" spec/                 → 历史 spec 原文（未改）；P-018 已标「旧工件前置失效」
```

### 5.3 零代码与历史不可变（INV-1 / INV-2）

```
git status --porcelain → 仅 docs/ 与本目录；*.py / *.toml 0 处
git diff --stat        → 无代码文件
```

- 历史 spec 中 `82728CE1…` 文本 0 处编辑（本批只新增 P-050 文档与台账）。

---

## 6. E-TODO 出口

| 项 | 处置 |
|---|---|
| 未来批次引用默认工件 SHA | 先查 `PROJECT_STATUS.md §2.1`；旧锚点不得再作不变式 |
| 数据刷新后锚点再变 | 重跑 `python scripts/verify_capacity_impact.py` → 双跑一致后更新 §2.1 并登记日期 |
| 校准工件 `panel_hash` | 本批未复跑 `--calibrate`；如需新 `panel_hash`，另开批次（39 月分钟重建） |

---

## 7. Step 10 独立只读审计（2026-12-15）

**方式**：独立只读子代理（general-purpose，未参与撰写；仅只读命令）实测两工件 SHA/字节/meta、docs 计数、git 状态与表格结构；主代理回源确认后采纳。**同基座降级**：不构成 RULE-5 异构审计。

**结论**：**PASS_WITH_FIXES（0×P1 / 3×P2 / 4×P3）**，处置如下：

| # | 级 | 发现 | 处置 |
|---|---|---|---|
| A-P2-1 | P2 | PROGRESS 验收④写「`docs/` 旧锚点 0 处」，实测 75 处 | 已改为「75 处均为历史记录/已标注失效，现行不变式 0 处」 |
| A-P2-2 | P2 | SESSION F-6 记 26 处（仅两账本范围）与 docs/ 全目录不符 | 已改为「`docs/**/*.md` 75 处；两账本 26 处」并写明计数范围 |
| A-P2-3 | P2 | §5.2 机械核验读数（26 处）不可复现 | 已按实测重写，含两账本单独计数 |
| A-P3-1 | P3 | §3.2-3「`docs/` 已无旧锚点引用」与 F-6 自相矛盾 | 已改为「旧锚点无现行不变式地位」 |
| A-P3-2 | P3 | F-5 误称 `factor_pipeline/__init__.py` 不导入 `pipelines_v2`（实为 try-import，L46-L53） | 已订正；隔离结论改由 A/B（run3 = HEAD `pipelines_v2.py`）承载 |
| A-P3-3 | P3 | F-7 文件名 `run2.json` 实为 `capacity_impact.run2.json`；run1 无独立 SHA 记录 | 已订正并注明 run1 佐证方式 |
| A-P3-4 | P3 | `docs/EXECUTION_V3.9.0_VALIDATION_SKELETON.md` 仍以旧锚点作纪律 | 不改历史文档；已在 §2.1 台账声明「历史文档中旧锚点不再具约束力」 |

> **计数口径说明**：审计员首报 79 处；主代理以 `docs/**/*.md`（214 文件）定稿实测 **76 处**（含 §2.1 台账新增历史声明 1 处；增补前 75 处），两账本 27 处。差异源于计数范围/文件类型（含非 `.md` 或大小写变体）；「现行不变式 0 处」结论不受影响。
