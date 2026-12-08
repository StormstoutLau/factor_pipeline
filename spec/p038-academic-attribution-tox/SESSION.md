# SESSION：P-038 学术归属与 tox 配置收口（T3）

---

id: p038-academic-attribution-tox-SESSION
type: session
version: 1.0
status: verified
date: 2026-12-08
depends: []
upstream: null
---

> **批次**：P-038 评审 4.6 + tox：学术归属与工程配置收口
> **档位**：**T3**（Layer-0 文档 / 本地配置）
> **判档依据**（SPEC_PROCESS §批次档位与裁剪理由，判档规则 1）：改动路径 = `tox.ini` / `modules/factor_health/__init__.py`（docstring）/ `modules/factor_fingerprint/core/fingerprint.py`（注释与 docstring）/ `modules/statistical_classifier/__init__.py`（docstring）/ `docs/PROGRESS.md` / 本文件，与 `{scripts/, tests/, tools/, .pre-commit-config.yaml, .github/workflows/}` 交集为 **∅** → Layer-0 → T3。
> **裁剪理由**：仅改 docstring/注释与本地 tox 依赖安装面；**零运行时、零公开接口、零真值源、零 CI 门禁**。不改 `tests/` 与 `scripts/`（避免路径判档升级与额外回归面）。
> **Spec 步骤**：T3 五步决策流（判档 → 事实核对 → 裁决 → 实施 → 验收）。
> **回退点**：`git checkout -- tox.ini modules/factor_health/__init__.py modules/factor_fingerprint/core/fingerprint.py modules/statistical_classifier/__init__.py docs/PROGRESS.md` + 删除本目录。

---

## 0. 决策流（五步）

| 步 | 动作 | 结论 | 证据出口 |
|---|---|---|---|
| 1 | 判档与登记 | T3；P-038 从 pending 转 done | `docs/PROGRESS.md` P-038 行 |
| 2 | 事实核对 | F-1~F-7：LGMM/AMH/composite/VR+KPSS/tox 7 editable/lint 现状/coverage | §1 |
| 3 | 裁决 | D1 描述降级不改标识符；D2 自引标注；D3 Heuristic；D4 分类器披露；D5 tox 留 2 去 5；D6 不碰 tests/scripts | §2 |
| 4 | 实施 | 3 个模块 docstring/注释 + tox.ini + 台账；零运行时 | §3 |
| 5 | 验收 | 静态解析 + grep + 全量回归 + 三校验器降级说明 | §4-§5 |

---

## 1. 事实核对（全部为仓内事实）

| # | 事实 | 读数 | 来源 |
|---|---|---|---|
| F-1 | LGMM 名不副实：实现是 Nadaraya-Watson 局部常数核，非混合模型 | docstring 自述 "local constant nonparametric regression, simplest LGMM variant" | `modules/factor_health/__init__.py` L9-L16 |
| F-2 | H≈1.14 与 ES/TD/IV/EL taxonomy 为自引，外部不可验证 | docstring 标注 "LGMM paper empirical finding / LGMM paper" | 同上 L15-L16；`docs/private/REVIEW_V3.3.0_STRICT.md` §4.6-1 |
| F-3 | AMH (Lo 2004) 不定义 ES/TD 状态或阈值 | docstring 将其与 taxonomy 并列；评审确认属框架性灵感引用 | 同上 L16；REVIEW §4.6-2 |
| F-4 | 三个 composite（sd_score/complexity_need/snr_estimate）为启发式经验权重，无学术出处 | `sd_score = 0.35·ar1 + 0.30·rank_ac + 0.20·hl + 0.15·ld`；complexity/snr 同为经验公式 | `modules/factor_fingerprint/core/fingerprint.py` L52-L54 / L559-L586 / L588-L608 / L610-L627；REVIEW §4.6-3 |
| F-5 | 分类器设计-实现漂移：设计为 VR+KPSS，实现为 VR+DF；KPSS 全仓 0 命中 | `evidence()` 用 `_panel_variance_ratio` + `_compute_panel_df_tau`；`KPSS` grep 0 | `modules/statistical_classifier/__init__.py` L73-L95；REVIEW §4.6-4/5 |
| F-6 | tox 安装 7 个外部 editable，其中 5 个已内化到 `modules/` | deps 含 Fingerprint/Decoupler/AdaptiveWinsor/Imputer/Neutralizer；CHANGELOG 记录外部模块 7→2（仅 Factor_DB / Factor_Trading） | `tox.ini` L45-L53 / L85-L91；`CHANGELOG.md` L3595 / L3628；`pyproject.toml` L35-L37 |
| F-7 | tox lint env 已与 CI 同构（ruff+mypy 覆盖 modules+backtest） | `[testenv:lint]` 已非旧 "py_compile 3 文件"；P-042b 已对齐 | `tox.ini` L72-L79 |

---

## 2. 裁决（Step 3）

### D1 LGMM：降级描述，不改标识符

- 代码中无 `LGMM` 类名/字段名（仅 docstring 与测试注释）；本批**不改任何标识符**，避免公开接口与运行时变更。
- docstring 改为：Nadaraya-Watson 局部常数核平滑；`LGMM` 仅为内部历史代号，**非混合模型、非同行评审术语**。

### D2 自引显式标注

- H≈1.14 与 ES/TD/IV/EL taxonomy 标注 **`[自引]`**：内部未发表 working paper，非同行评审结论，外部不可验证。
- AMH (Lo 2004) 表述改为：仅提供市场状态持续性的框架性灵感，**不定义** ES/TD 状态或阈值。

### D3 非学术 composite 标 Heuristic

- `sd_score` / `complexity_need` / `snr_estimate` 字段注释与三个 derive 方法 docstring 标注 **Heuristic**，并声明"不应当作统计量解释"。

### D4 分类器口径漂移披露

- 在 `StatisticalClassifier` 类 docstring 披露：实现为 VR + DF，设计文档 VR + KPSS 的 KPSS 未实现（全仓 0 命中）；标签映射为内部工程约定，无外部学术出处。

### D5 tox：保留 2 个外部边界，移除 5 个已内化 editable

- `[testenv]` 与 `[testenv:coverage]` 的 deps 仅保留 `Factor_DB` / `Factor_Trading_v3.0`；移除 Fingerprint/Decoupler/AdaptiveWinsor/Imputer/Neutralizer（已由 P-031/v2.4.0 内化，继续安装会遮蔽仓内实现）。
- `[testenv:lint]` 不改（F-7 已对齐），仅记录。

### D6 不碰 `tests/` 与 `scripts/`

- 保持 Layer-0 路径判档；测试注释中的历史 LGMM 字样不改，避免无收益回归面。

### 2.1 不变式

- **INV-1**：零运行时行为变更——仅 docstring / 注释 / tox 本地配置。
- **INV-2**：零公开接口变更——不改类名、字段名、方法签名、默认值。
- **INV-3**：零 CI 门禁变更——不改 `.github/workflows/ci.yml` 与 `pyproject.toml` 工具配置。
- **INV-4**：零依赖变更——不改 `requirements.in` / `requirements.lock` / `pyproject.toml` dependencies。
- **INV-5**：全量回归 0 新增失败。

---

## 3. 实施记录（Step 4）

| 文件 | 位置 | 改动 |
|---|---|---|
| `modules/factor_health/__init__.py` | 模块 docstring L1-L16 | LGMM 标题改 Premium Estimation；局部常数核描述；自引标注；AMH 边界 |
| `modules/factor_fingerprint/core/fingerprint.py` | L52-L54 / 三个 derive 方法 docstring | 三个 composite 标 `(Heuristic)` + 声明不作统计量 |
| `modules/statistical_classifier/__init__.py` | 类 docstring L38-L55 | VR+DF vs VR+KPSS 漂移披露；标签映射内部约定 |
| `tox.ini` | 头注释 L15-L22；`[testenv]` L45-L53；`[testenv:coverage]` L85-L91 | 外部 editable 7→2；注释说明内化与遮蔽风险 |
| `docs/PROGRESS.md` | P-038 行 + P3 视图 | 状态 done；依据列登记 T3 裁剪理由与本 SESSION |
| `spec/p038-academic-attribution-tox/SESSION.md` | 本文件 | 新建 T3 session |

> **零运行时自证**：以上 `.py` 改动全部位于 docstring / `#` 注释；无语句、签名、默认值变化。

---

## 4. 机械核验（Step 5）

| 检查 | 方法 | 读数 |
|---|---|---|
| tox deps 对齐 | `python out/p038_check_tox.py`（configparser 解析） | `testenv` / `testenv:coverage` 均仅 `Factor_DB` + `Factor_Trading_v3.0` + 主项目；`tox_deps_ok` |
| LGMM 降级描述 | Grep `LGMM` over `modules/` | 1 命中，且为「历史命名…不是混合模型」 |
| 自引标注 | Grep `\[自引\]` over `modules/` | 2 命中（H≈1.14 / ES·TD·IV·EL taxonomy） |
| Heuristic 标注 | Grep `Heuristic` over `modules/` | 6 命中（字段 3 + 方法 docstring 3） |
| 分类器漂移披露 | Grep `KPSS` over `modules/` | 1 命中（披露文本） |
| **零运行时** | `python out/p038_ast_equiv.py`：HEAD vs 工作区 AST（剔除 docstring） | **3/3 AST_EQUIV**；`zero_runtime_ok` |
| 语法 | `py_compile` ×3 | `compile_ok` |
| 定向测试 | 6 文件/目录（layer3 / fingerprint / classifier / p036 / p041） | **135 passed** |
| ruff | `ruff check .` | `All checks passed!` |
| 全量回归 | `python -m pytest` | **2512 passed / 36 skipped / 0 failed**（1293.17 s，`out/p038_step5_full.log`） |
| 写入范围 | `git status --porcelain` | 仅 4 个目标文件 + `docs/PROGRESS.md` + 本目录；0 个 `tests/` / `scripts/` 改动 |
| 三校验器 / `console_gen --check` | — | **未执行**：权威校验器在 `F:\Spec_Workflow`（仓外）；当前工作区标记 untrusted，禁止执行仓内脚本/命令。降级为静态核验 + AST 等价 + 写入范围自证；待工作区信任后补跑 |

---

## 5. 验收与 Step 10（T3 裁剪）

### 5.1 E-TODO 出口（T3 简化）

| 步 | 结果 |
|---|---|
| E1 候选清单 | B-1 LGMM 名不副实 / B-2 AMH 越界引用 / B-3 composite 无出处 / B-4 分类器设计-实现漂移 / B-5 tox 外部 editable 遮蔽 / B-6 lint 覆盖滞后 |
| E2 映射 | B-1/B-2→D1/D2；B-3→D3；B-4→D4；B-5→D5；B-6→F-7（P-042b 已解决）；映射率 **100%** |
| E3 逐行状态 | P-038 → `done`（T3，2026-12-08） |
| E4 证据链接 | 本文件 §1/§2/§4 + `docs/PROGRESS.md` P-038 行 |
| E5 双写 | PROGRESS P-038 行与本文件 §3 一致；P3 优先级视图同步 done |

### 5.2 Step 10 审计（T3 裁剪）

本批为 **T3 文档 / 本地配置级**：零运行时（AST 等价）、零公开接口、零真值源、零 CI 门禁、零依赖变更；按 T3 裁剪不启独立 ADD 审计，以 §4 机械核验 + AST 等价 + 写入范围自证替代。

**遗留（P3，披露）**：tox 未在本机安装（`No module named tox`），未能执行 `tox -l` / `tox --showconfig` 实跑；已用 `configparser` 静态解析 deps 并断言目标形态。首次在装有 tox 的环境执行时，应复核 `testenv` 安装日志中不再出现 5 个外部包。

**结论：PASS（T3，2026-12-08）**；P-038 十步等价流程闭环（五步决策流）。
