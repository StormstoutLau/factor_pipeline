# 验收：P-059 观察项小清理批（P-060）

---
id: p060-p059-observations-cleanup-CHECKLIST
type: checklist
version: 1.2
status: accepted
date: 2026-12-17
depends: [p060-p059-observations-cleanup-IMPLEMENTATION, p060-p059-observations-cleanup-DESIGN]
upstream: [p059-test-coverage-new-modules-CHECKLIST]
---

> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md) v1.1；**基于设计**：[DESIGN.md](./DESIGN.md) v1.1；**基于调研**：[RESEARCH.md](./RESEARCH.md) v1.1
> **档位**：T1（测试补齐 + 只读聚合脚本小改 + 文档台账清理）；**版本**：**不升版本**（保持 3.19.0）
> **结论**：Step 1-10 完成；39 项验收 **39 通过 / 0 失败**（§9 逐行统计）；Step 10 审计 **PASS_WITH_FIXES → 全部处置**（0×P1 / 0×P2 / 1×P3：A-1 detail 文案无测试断言 → 登记观察项不修复；**独立性降级声明**见 §11——视角 B 为独立只读子代理完整交付，视角 A 深度核对由主会话只读探针完成取证）；修复后复验 **54 passed**（verify_all 13 + invariants 28 + 台账守卫 1 + P-058 组合 12，5.59 s）+ `ruff check .` 绿；全量单次 **2746 passed / 36 skipped / 0 failed**（1174.49 s，Step 9）；保护面仅白名单，锚点 `597979DC…` / 缓存键 `v2.4.0-cache` / 版本 3.19.0 不变 → **accepted**。

---

## 1. 文档一致性验收（Step 8 完成）

### 1.1 RESEARCH.md ↔ DESIGN.md 对齐

| 检查项 | 状态 | 说明 |
|---|---|---|
| 裁决 U-1=A → DESIGN D1/§3.1 | ✅ | `normalize_report` 四类返回路径（legacy / p05x / runtime / streaming×2）把非 list `artifacts` 归一 `[]`，`collect`/`main` 不改 |
| 裁决 U-2=A → DESIGN D2/§3.2 | ✅ | I13/I14/I16/I18/I19 各 1 条 monkeypatch 变异负例，新文件 `tests/invariants/test_invariant_sensitivity.py`，收集 23→28 |
| 裁决 U-3=B → DESIGN D4/§3.4 | ✅ | 本批 dev-log + CHANGELOG 未发版 P-060 段；P-056~P-059 回溯：dev-log 4 条摘要 + `spec/` 指针。形式细化：P-056/P-057/P-059 在 CHANGELOG 无既有独立段（RESEARCH F-4），指针统一落新段「历史批次指针回填」块，P-058 既有段末追加 1 行——4 个 P 号均有指针行，语义一致 |
| 裁决 U-4=A → DESIGN D3/§3.3 | ✅ | I13 独立平均秩（scipy `rankdata`）+ I16 3×2 手工常量面板；原同构断言保留；R-6 共模残余风险披露（DESIGN §7/§8、本清单 §10） |
| RESEARCH F-1~F-8 → DESIGN | ✅ | F-1→§1 范围；F-2→D1/§3.1；F-3→D2/§3.2；F-4→D4/§3.4；F-5→D3/§3.3；F-6→D5/§3.5；F-7/F-8→D6/D7 |
| RESEARCH R-1~R-6 / L-1 → DESIGN 处置落点 | ✅ | R-1→§6 预算+风险应对；R-2→D2 patch 目标约定；R-3→D4 标题「未发版/不升版本」；R-4→D5 守卫子串；R-5→§3.2/R-5 不敏感处置；R-6→D3/§7/§8 披露；L-1→§5 白名单 |

### 1.2 DESIGN.md ↔ IMPLEMENTATION.md 对齐

| 检查项 | 状态 | 说明 |
|---|---|---|
| D1（O-1 归一）→ I-1（§2.1） | ✅ | `_normalize_artifacts` 私有辅助 + 4 类返回路径替换；`collect`/`main`/`TOOLS`/`__all__` 零改动；`_normalize_artifacts` 位置/导出约束与 DESIGN §3.1 一致 |
| D2（O-2 变异负例）→ I-2/I-5（§2.2/§2.5） | ✅ | 新文件 5 例（I13/I14/I16/I18/I19）patch 目标/变异/定位子串与 DESIGN §3.2 表逐项一致；每例先断言基线 `ok is True` 且变异包装返回新对象 |
| D3（O-5 锚点）→ I-3/I-4（§2.3/§2.4） | ✅ | I13 `_independent_rank_pct`（scipy `rankdata(method="average")/n`，空行 NaN、不除零）；I16 `_ANCHOR_*` 常量与 `np.allclose(rtol=0, atol=1e-12, equal_nan=True)`；原断言保留（Step 8 S8-1 已同步 detail 文案） |
| D4（O-4 文档）→ I-6/I-7（§2.6） | ✅ | dev-log 标题/front-matter 7 字段/5 条；CHANGELOG 插入位置（L1 与 `## v3.19.0` 之间）、新段标题、6 条变更、4 行历史指针、P-058 段末 1 行指针均与 DESIGN §3.4 一致 |
| D5（台账小漂移）→ I-8（§2.7） | ✅ | 7 处精确替换（PROJECT_STATUS L157/L318/L320/L321 + SPEC_COMPLIANCE L23/L56/L57）原文与目标逐字与 DESIGN §3.5 一致 |
| D6（测试落点）→ I-2/I-5 | ✅ | T060-1 3 例落点 `tests/test_verify_all.py`；T060-2 5 例落点新文件（§2.2/§2.5 快照为 Step 5 拟落盘，Step 9 落盘以 IMPLEMENTATION 为准） |
| D7（保护面/版本）→ I-9/I-10（§5） | ✅ | 白名单 11 路径与 DESIGN D7 一致；不升版本 3.19.0；零新增依赖（`scipy>=1.7.0` 既有） |
| DESIGN §4 T060-1~8 → IMPLEMENTATION §4 映射 | ✅ | 8 个 T 编号在两文档一一对应（T060-1→3 例；T060-2→5 例；T060-3→dev-log/CHANGELOG；T060-4→I13/I16；T060-5→守卫+grep；T060-6~8→定向/ruff/全量/保护面） |
| DESIGN §7 INV-1~8 → 本清单 §3 | ✅ | 8 条不变式逐条对应，验证方式可执行 |
| T060 验收项覆盖 IMPLEMENTATION I-1~I-10 | ✅ | 见 §4/§5/§7 追溯列；I-9 收口项（PROGRESS/四文档/提交）随 Step 9 回填四文档与 PROGRESS，`done` 收口与提交待 Step 10 |

### 1.3 IMPLEMENTATION.md ↔ CHECKLIST.md 对齐

| 检查项 | 状态 | 说明 |
|---|---|---|
| I-1~I-5 均有验收项 | ✅ | I-1→T060-1 + §4 #1/#2/#3 + §5 #1/#2/#3；I-2→T060-1 + §4 #8；I-3→T060-4 + §4 #4/#5；I-4→T060-4 + §4 #6；I-5→T060-2 + §4 #7 + §5 #4 |
| I-6~I-10 均有验收项 | ✅ | I-6/I-7→T060-3 + §7 #6；I-8→T060-5 + §7 #7；I-9→§8 回归矩阵 + §11（Step 9-10 回填）；I-10→§7 #1~#5/#8 + INV-1~7 |
| 本清单验收项可追溯至 IMPLEMENTATION | ✅ | 每行标注 T060 编号 / I 编号 / INV 编号（§2~§7） |
| PROGRESS P-060 验收 ①~⑥ 全覆盖 | ✅ | §9 映射表：①→T060-1；②→T060-2；③→T060-3；④→T060-4；⑤→T060-5；⑥→T060-6~8 + INV-1/7/8 |

### 1.4 术语一致性

| 术语 | RESEARCH.md | DESIGN.md | IMPLEMENTATION.md | 一致 |
|---|---|---|---|---|
| artifacts 窄归一 | U-1=A 选项（各返回分支非 list→`[]`） | D1/§3.1（`_normalize_artifacts`，4 路径） | I-1/§2.1 同（4 路径） | ✅ |
| 变异负例与收集数 | F-3 / U-2=A（23→28） | D2/§3.2/§3.7（23→28） | I-5/§3/§4（28 passed 预期） | ✅ |
| O-5 独立锚点 | §2.1.2 锚点结论 A（独立平均秩、手工常量面板） | D3/§3.3（scipy `rankdata` / `_ANCHOR_*`） | I-3/I-4/§2.3/§2.4 同 | ✅ |
| 文档回溯 | U-3=B（本批 + 回溯 P-056~P-059） | D4/§3.4（dev-log 5 条 + 新段 + P-058 指针 + 历史块） | I-6/I-7/§2.6 同 | ✅ |
| 台账漂移 | F-6（P 范围、ADR 范围、P2 表 stale、L157 守卫子串） | D5/§3.5（7 处精确替换） | I-8/§2.7 同 | ✅ |
| 版本与保护面 | INV-1~INV-6（不升版本 3.19.0） | D7/§7 INV-1~8 | I-9/I-10/§5（不升版本/白名单） | ✅ |
| 共模残余风险 | R-6（独立锚点非免疫） | D3/§7 R-6/§8 | §7 幻觉核验保留披露 | ✅ |
| T060 编号 | T060-1~8 草案 | T060-1~8（§4） | §3/§4 对应 | ✅ |

### 1.5 Step 8 复核记录（2026-12-17，同基座只读文档一致性复核）

**结论：PASS_WITH_FIXES（0×P1 / 0×P2 / 2×P3，已处置）**。

| # | 级别 | 发现 | 证据 | 处置 |
|---|---|---|---|---|
| S8-1 | P3 | DESIGN §3.3 要求 I13 成功 detail「原前缀保留 + 追加 `"; independent_rank anchor ok"`」；IMPLEMENTATION §2.3 v1.0 快照返回 `"overlay domain/rowsum/floor/exclude ok; independent_rank anchor ok (rows=%d)"`，把原 `(rows=%d)` 移入后缀，原成功 detail 串未逐字保留 | DESIGN §3.3 vs IMPLEMENTATION §2.3 v1.0 | 已改 IMPLEMENTATION §2.3 快照为 `("overlay domain/rowsum/floor/exclude ok (rows=%d); independent_rank anchor ok") % len(w)`，与 DESIGN 逐字一致（Step 9 按此落盘） |
| S8-2 | P3 | DESIGN §3.6 称 T060-1 第二例经 `collect` 端到端覆盖四族（含 streaming gate）且「无 artifacts 键时同样 `[]`」；IMPLEMENTATION §2.2 v1.0 快照仅把 p058/p047/equivalence 写入 collect 目录（gate 仅直测 `normalize_report`），且未含新 schema 缺失键断言 | DESIGN §3.6 vs IMPLEMENTATION §2.2 v1.0 | 已改 DESIGN §3.6 为「`normalize_report` 直测四分支 + `collect` 端到端覆盖三族 + 缺失键 p05x 归一 `[]`」；IMPLEMENTATION §2.2 快照补 `no_key` 断言（Step 9 按此落盘） |

**脚本/文档核对通过**：DESIGN 与 IMPLEMENTATION 的 T060-1~8 编号集合完全一致；I-1~I-10 与 D1~D7 一一对应；`tests/invariants` 收集 23→28、`tests/test_verify_all.py` 10→13 在 DESIGN §3.7 / IMPLEMENTATION §4 / 本清单 §2/§6 一致；台账 7 处原文与仓库精确匹配（含 `'P-001 ~ P-055'` 子串仍保留）；CHANGELOG 新段标题、插入位置（L1 与 `## v3.19.0` 之间）与 P-058 段末指针位置核对无误；dev-log 5 条（P-060 + P-056~P-059）关键读数与 `docs/PROGRESS.md` P-056~P-059 行一致；R-6 披露同时出现在 DESIGN §7/§8 与本清单 §10；所有验收项可追溯至 IMPLEMENTATION I 编号。

---

## 2. 用例验收（T060-1~8，Step 9 回填）

| ID | 用例 | 落点（node） | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| T060-1 | O-1 回归：`normalize_report` 非 list `artifacts` 归一 + legacy null `main` 不崩溃 | `tests/test_verify_all.py::test_t060_o1_normalize_artifacts_non_list` / `::test_t060_o1_new_schemas_artifacts_null` / `::test_t060_o1_main_legacy_null_no_crash` + 既有 10 例 | 红：3 failed / 10 passed（`assert None == []` ×2、`TypeError: 'NoneType' object is not iterable` @ `scripts/verify_all.py` L164）→ 绿 **13 passed**；既有 10 例语义不改全绿 | ✅ | 红 exit 1：**3 failed, 10 passed in 0.64 s**（`assert None == []` ×2；`TypeError: 'NoneType' object is not iterable` @ `scripts/verify_all.py:164`）→ 绿 exit 0：**13 passed in 0.64 s**；`normalize_report` 直测四分支 + `no_key` 缺失键 + `collect` 三族 + `main` legacy null 返回 0/`n_artifacts=0`/`sha8=[]` |
| T060-2 | O-2 变异负例 ×5（I13/I14/I16/I18/I19） | `tests/invariants/test_invariant_sensitivity.py::test_i13_sensitivity` / `test_i14_sensitivity` / `test_i16_sensitivity` / `test_i18_sensitivity` / `test_i19_sensitivity` | 每例先 `ok is True`（基线）→ monkeypatch 后 `ok is False` 且 `detail` 含定位子串；`tests/invariants` 收集 23→**28**；首跑预期绿（守护性质；若某条不敏感按 R-5 补强并记偏离） | ✅ | **28 passed in 2.15 s**（§8）；5 例均基线 `ok is True` → 变异后 `(False, detail)` 含定位子串（`row_sum_bad` / `first_diff=` / `same_close first_diff=` / `policy_defaulted=True` / `_take_codes first_diff=`）；首跑即绿（守护性质，未暴露不敏感）；`tests/invariants` 收集 23→28 |
| T060-3 | O-4 文档项：dev-log + CHANGELOG 未发版段 + P-056~P-059 指针 | `docs/dev-log/DEV-LOG-2026-12-16.md`、`CHANGELOG.md` | dev-log 新文件 front-matter 7 字段 + 5 条（P-060 本批 + P-056~P-059 回溯）；CHANGELOG 新段标题含「未发版/不升版本」、5 个 `spec/` 指针（p056~p060）可达、既有 `## v3.19.0` 段仅追加 1 行 P-058 指针、既有段落零删除 | ✅ | dev-log 5 条目（`# DEV-LOG` 计数 5）+ front-matter 齐全；CHANGELOG 新段标题匹配、`spec/p05` 计数 6（p056~p060 + P-058 指针行）、`CHANGELOG.md` diff **29 additions / 0 deletions**；5 个 `spec/` 目录存在 |
| T060-4 | O-5 独立锚点：I13 独立平均秩 + I16 3×2 手工常量 | `tests/invariants/test_registry.py::test_invariant[I13_overlay_weights_domain]` / `[I16_alignment_same_close_identity]`（含锚点断言） | 锚点断言生效（成功 detail 含 `independent_rank anchor ok` / `anchor constants ok`）；I16 常量期望在 `atol=1e-12` 下通过；原同构断言全绿；锚点失败路径可定位（`anchor_rank_violation` / `anchor same_close mismatch` / `anchor gap mismatch`）；23 passed（锚点首跑预期绿） | ✅ | 锚点随 23 例首跑绿通过（**23 passed in 3.53 s**）；I13 独立平均秩 + I16 常量面板（`rtol=0, atol=1e-12`）生效；原同构断言保留；成功 detail 含 `independent_rank anchor ok`（按 S8-1 原前缀逐字保留）/ `anchor constants ok`；失败路径 `anchor_rank_violation` / `anchor same_close mismatch` / `anchor gap mismatch` 可定位 |
| T060-5 | 台账小漂移 7 处替换 + 守卫 | `docs/PROJECT_STATUS.md` L157/L318/L320/L321；`docs/SPEC_COMPLIANCE.md` L23/L56/L57；`tests/test_p054_real_artifact_closure.py::test_legacy_leftovers_closed` | 7 处替换精确生效；`'P-001 ~ P-055'` 子串仍在；`test_legacy_leftovers_closed` **passed**；`P-001 ~ P-060` / `ADR-001 ~ ADR-062` 与 PROGRESS 最高 P-060 / DECISIONS 最高 ADR-062 一致 | ✅ | 7 处替换核验通过（`guard_substr True/True`、stale False×3、`P-001 ~ P-060` / `ADR-001 ~ ADR-062` True）；`test_legacy_leftovers_closed` 在定向 64 passed 集合内通过 |
| T060-6 | 定向全绿 + `tests/invariants` 预算 | `python -m pytest -q tests/test_verify_all.py tests/invariants --durations=8` | `tests/test_verify_all.py` **13 passed**；`tests/invariants` **28 passed**；耗时 `<5 s`；`--durations` 记录最慢项 | ✅ | `tests/test_verify_all.py` **13 passed in 0.64 s**；`tests/invariants` **28 passed in 2.15 s**（`<5 s`；最慢 `I1_positions_valid_domain` 0.84 s、`test_i14_sensitivity` 0.77 s） |
| T060-7 | 定向守卫 + synthetic + ruff | `test_p058_exq1_overlay.py` + P-054 守卫 + `tests/test_synthetic_panel.py` + `ruff check .` | 定向守卫全绿；synthetic **6 passed**；`ruff check .` → `All checks passed!` | ✅ | 定向守卫+版本+synthetic（`test_p054::test_legacy_leftovers_closed` + `test_p058_exq1_overlay.py` + `test_p051` + `test_p052` + `test_synthetic_panel.py`）**64 passed in 6.20 s**；`ruff check .` → `All checks passed!` |
| T060-8 | 全量回归 + 保护面 + 不升版本 | `python -m pytest -q tests`；`git diff --name-only`；版本 pin / 锚点 SHA256 / 缓存键 | 全量 0 新增失败（基线 2738 passed / 36 skipped / 0 failed；预期 +8 → 2746/36/0，以 Step 9 实测为准）；`git diff --name-only` 仅 D7 白名单；版本 3.19.0；锚点 `597979DC…`、缓存键 `v2.4.0-cache` 不变 | ✅ | 全量 exit 0：**2746 passed, 36 skipped, 0 failed**（100 warnings，1174.49 s / 19:34；基线 2738/36/0 + 8 新增 = 2746）；保护面/版本/锚点已核（§3.1 保护面行）；`git diff --name-only` 仅白名单 8 文件 |

---

## 3. 不变式验收（INV-1~8，来自 DESIGN §7）

| # | 判据 | 验证方法 | 追溯 | 状态 |
|---|---|---|---|---|
| INV-1 | 生产默认路径零变更：不改 `backtest/*`、`streaming.py`、`modules/`、`pipelines_v2.py`；版本 3.19.0；锚点 `597979DC…`、缓存键 `v2.4.0-cache` 不变 | `git diff --name-only` 白名单 + 版本守卫 + SHA256 | T060-8 | ✅ |
| INV-2 | `normalize_report` 契约：已识别 payload 的 `artifacts` 恒为 `list`（非 list→`[]`、合法 list 保留）；不改入参原 dict；未识别/畸形仍返回 `None`；`collect`/`merge_status`/`main`/`TOOLS`/summary/退出码零改动；非 null 行为逐位不变 | T060-1 3 例 + 既有 10 例全绿 | T060-1 | ✅ |
| INV-3 | 不变量注册表 20 条与名称/顺序/kind/scenario 不变；`tests/invariants` 23→28 且 `<5 s`；5 条变异负例均 `(False, detail)` 含定位子串；基线/变异前 `ok is True` | `pytest -q tests/invariants --durations=8` | T060-2/T060-6 | ✅ |
| INV-4 | I13/I16 原同构性质断言与成功路径语义保留（I13 仅追加锚点/后缀、I16 仅追加常量锚点）；锚点使用独立计算（scipy `rankdata` / 硬编码常量）而非复制生产公式；R-6 共模残余风险已披露 | T060-4 + diff 审查 + §10 R-6 | T060-4 | ✅ |
| INV-5 | O-4 文档：dev-log front-matter 齐全、5 条；CHANGELOG 新段标题含「未发版/不升版本」、5 个 `spec/` 指针可达、`v3.19.0` 既有段落仅追加 1 行；不升版本、不改历史读数 | `git diff CHANGELOG.md`（仅新增）+ 文档 grep | T060-3 | ✅ |
| INV-6 | 台账守卫不破：`'P-001 ~ P-055' in status` 仍成立、`test_legacy_leftovers_closed` passed；SPEC_COMPLIANCE 范围与 DECISIONS 最高 ADR-062 / PROGRESS 最高 P-060 一致 | 定向守卫 + grep | T060-5 | ✅ |
| INV-7 | 零新增依赖（`scipy` 既有）；测试不依赖 `E:\`；`tests/synthetic` 6 passed；`tests/integration` 37 passed 不变 | `pyproject.toml` diff 空 + 定向 pytest + grep `E:\` | T060-7 | ✅ |
| INV-8 | `ruff check .` 通过；全量回归 0 新增失败（基线 2738/36/0） | ruff + 全量 pytest | T060-6~8 | ✅ |

---

## 4. 接口验收（I-1~I-6）

| 验收项 | 通过条件 | 追溯 | 状态 |
|---|---|---|---|
| `verify_all._normalize_artifacts(out)` 私有辅助 | 非 list（缺失/null/标量/dict）→ `out["artifacts"]=[]`；合法 list（含空 list/非 dict 元素）原样保留；不进 `__all__` | I-1 | ✅ |
| `verify_all.normalize_report` 四分支 artifacts 契约 | legacy / p05x / runtime / streaming×2 返回 dict 的 `artifacts` 恒为 list；浅拷贝不改入参；未识别/畸形仍 `None` | I-1 | ✅ |
| `verify_all.collect`/`main`/`TOOLS`/summary/退出码零改动 | 与 P-059 终态一致：`TOOLS` 9 项；summary 字段/`tools` 行结构/退出码语义不变；T390-36/37/38/41 与 T059-13 全绿 | I-1 | ✅ |
| I13 `_independent_rank_pct(frame)` | `scipy.stats.rankdata(method="average")/n` 逐行有限值；全 NaN 行保持 NaN；等值并列取平均秩；不依赖 pandas `rank` | I-3 | ✅ |
| I13 `check_i13` 锚点断言 | 持仓对独立 mv/amt 秩 `<=0.3` 或因子秩 `<=0.2` → `(False, "anchor_rank_violation first_bad=...")`；成功 detail 保留原串 + 后缀 `"; independent_rank anchor ok"` | I-3 | ✅ |
| I16 `check_i16` 常量锚点 | `_ANCHOR_CLOSE`/`_ANCHOR_OPEN` 3×2 手工常量，`_ANCHOR_RET`/`_ANCHOR_GAP` 硬编码期望；`np.allclose(rtol=0, atol=1e-12, equal_nan=True)`；失配 → `anchor same_close mismatch` / `anchor gap mismatch`；成功 detail 保留原串 + 后缀 `"; anchor constants ok"` | I-4 | ✅ |
| `tests/invariants/test_invariant_sensitivity.py` 5 例 | patch 目标为 invariant 模块命名空间符号；基线 `ok is True`；变异后 `(False, detail)` 含预期子串（`row_sum_bad` / `first_diff=` / `same_close first_diff=` / `policy_defaulted=True` / `_take_codes first_diff=`）；变异包装返回新对象 | I-5 | ✅ |
| `tests/test_verify_all.py` T060-1 3 例 | 用 `_write_raw` 显式构造 null；`normalize_report` 直测四分支 + 缺失键；`collect` 端到端三族；`main` 返回 0 且 `n_artifacts=0`/`sha8=[]` | I-2 | ✅ |

---

## 5. 错误处理验收

| 错误场景 | 触发方式 | 预期行为 | 追溯 | 状态 |
|---|---|---|---|---|
| legacy `artifacts: null` | `{"tool": "verify_capacity_impact", "checks": [...], "artifacts": null}` | `normalize_report` 归一 `artifacts=[]`；`main` 退出 0、该行 `n_artifacts=0`、`sha8=[]`（不再 `TypeError`） | T060-1/I-1 | ✅ |
| `artifacts` 标量 / dict / 缺失 / 原 dict 不被修改 | `"x"` / `{"a": 1}` / `3` / 无键；缺失键 p05x schema | 归一 `[]`；原 `payload["artifacts"]` 保持原值（含缺失键情形/`None`） | T060-1/I-1 | ✅ |
| 未知 schema / 畸形 payload | 顶层非 dict、无有效 `tool` 且不匹配 schema、p05x 空/非 list `checks`、`p047` 缺 `gate` dict、streaming 缺有效 `gate` | 仍返回 `None` / `collect` 跳过，不崩溃、不误判 pass | 既有 T390-41/T059-13 | ✅ |
| 不变量被篡改（5 条变异负例） | monkeypatch invariant 模块符号注入扰动 | `check_iN` 返回 `(False, detail)` 且 detail 含定位子串（不抛异常、不静默通过） | T060-2/I-5 | ✅ |
| 锚点被破坏 | 篡改系数/期望破坏 I13 独立秩或 I16 常量关系 | 锚点断言返回 `False` 与定位消息（`anchor_rank_violation` / `anchor same_close mismatch` / `anchor gap mismatch`）；原断言失败路径保留（`row_sum_bad` 等） | T060-4/I-3/I-4 | ✅ |

---

## 6. 性能验收

| 性能指标 | 目标 | 实测 | 状态 |
|---|---|---|---|
| `pytest -q tests/invariants` 总耗时（20 条不变量 + 2 自检 + 1 覆盖 + 5 敏感度 = 28 例） | `<5 s`（P-059 基线 23 例 1.25 s）；最慢项记录 | **28 passed in 2.15 s**（O-5 锚点阶段 23 例 `3.53 s`，机器负载波动；`--durations=8`：`I1_positions_valid_domain` 0.84 s、`test_i14_sensitivity` 0.77 s、`test_i13_sensitivity` 0.05 s、`test_i18_sensitivity` 0.01 s，其余 `<0.005 s`；满足 `<5 s`） | ✅ |
| `tests/test_verify_all.py` 耗时 | 记录实测；无新增 I/O | **13 passed in 0.64 s**（红阶段亦 0.64 s；基线 10 例 0.20 s） | ✅ |

---

## 7. 兼容性、保护面与台账验收

| 验收项 | 通过条件 | 状态 |
|---|---|---|
| 生产源码零改动 | `git diff --name-only` 不含 `backtest/*`、`streaming.py`、`modules/*`、`pipelines_v2.py` 等（白名单见 IMPLEMENTATION §5） | ✅ |
| `tests/synthetic` 零改动 | `git diff -- tests/synthetic` 空；`tests/test_synthetic_panel.py` **6 passed** | ✅ |
| 版本 pin 零改动（不升版本） | 版本锚点仍为 `3.19.0`；`test_version_3190_and_guards`/P-058 版本守卫等 passed | ✅ |
| 锚点与缓存键不变 | `out/capacity_impact.json` SHA256 `597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5`（本地存在时）；缓存键 `v2.4.0-cache` | ✅ |
| 既有集成/不变量零回归 | `tests/integration` **37 passed** 不变；原 I1~I20 参数化语义不变（20 条 + 新增 5 = 28 passed） | ✅ |
| O-4 文档落盘 | `docs/dev-log/DEV-LOG-2026-12-16.md` 5 条 + `CHANGELOG.md` 新段（含「历史批次指针回填」4 行）+ P-058 段末 1 行指针；`git diff CHANGELOG.md` 无删除行；`spec/p056~p060` 目录存在 | ✅ |
| 台账小漂移 + 守卫 | 7 处替换生效（PROJECT_STATUS L157/L318/L320/L321 + SPEC_COMPLIANCE L23/L56/L57）；`test_legacy_leftovers_closed` passed；`'P-001 ~ P-055'` 子串保留 | ✅ |
| 静态门禁与依赖 | `ruff check .` → `All checks passed!`；`pyproject.toml` 零 diff（零新增依赖）；全量回归 0 新增失败 | ✅ |

---

## 8. 回归矩阵（Step 9 执行并回填）

| 命令 | 预期 | 结果 |
|---|---|---|
| `python -m pytest -q tests/test_verify_all.py`（红阶段：仅加 T060-1 未改 `verify_all.py`） | 非零退出；**3 failed / 10 passed**（`assert None == []` ×2、`TypeError: 'NoneType' object is not iterable` @ L164） | **exit 1；3 failed, 10 passed in 0.64 s**（`test_t060_o1_normalize_artifacts_non_list`、`test_t060_o1_new_schemas_artifacts_null`、`test_t060_o1_main_legacy_null_no_crash`；`TypeError` @ `scripts/verify_all.py:164`） |
| `python -m pytest -q tests/test_verify_all.py`（绿阶段：改 `verify_all.py`） | 退出 0；**13 passed** | **exit 0；13 passed in 0.64 s** |
| `python -m pytest -q tests/invariants`（O-5 锚点后，23 例） | 退出 0；**23 passed**（锚点首跑预期绿） | **exit 0；23 passed in 3.53 s**（最慢 `I1_positions_valid_domain` 2.92 s，本轮负载波动） |
| `python -m pytest -q tests/invariants --durations=8`（O-2 后，28 例） | 退出 0；**28 passed**；`<5 s` | **exit 0；28 passed in 2.15 s**（`I1` 0.84 s、`test_i14_sensitivity` 0.77 s、`test_i13_sensitivity` 0.05 s、`test_i18_sensitivity` 0.01 s） |
| `python -m pytest -q tests/test_p054_real_artifact_closure.py::test_legacy_leftovers_closed tests/test_p058_exq1_overlay.py` | 守卫 + P-058 版本/台账测试全绿 | 含于定向 64 passed（**64 passed in 6.20 s** = guard 1 + p058 12 + p051/p052 版本 45 + synthetic 6） |
| `python -m pytest -q tests/test_synthetic_panel.py` | **6 passed** | 含于 64 passed 集合（6 passed） |
| `python -m pytest -q tests/integration` | **37 passed** | **exit 0；37 passed in 10.92 s** |
| `ruff check .` | `All checks passed!` | **exit 0；All checks passed!** |
| `python -m pytest -q tests`（全量） | 0 新增失败；预期 **2746 passed / 36 skipped / 0 failed**（基线 2738 + 8 新增，以实测为准） | **exit 0；2746 passed, 36 skipped, 0 failed**（100 warnings，1174.49 s / 19:34） |
| `git status --short` / `git diff --name-only` | 仅 D7 白名单 + 新文件白名单；保护面零 diff | 修改 8 文件全在白名单（`CHANGELOG.md`、`docs/PROGRESS.md`、`docs/PROJECT_STATUS.md`、`docs/SPEC_COMPLIANCE.md`、`scripts/verify_all.py`、`tests/invariants/alignment.py`、`tests/invariants/overlay.py`、`tests/test_verify_all.py`）；untracked 3 项（`docs/dev-log/DEV-LOG-2026-12-16.md`、`spec/p060-p059-observations-cleanup/`、`tests/invariants/test_invariant_sensitivity.py`）；保护面零 diff |
| 版本 pin / 锚点 SHA256 / 缓存键核验 | 3.19.0 / `597979DC…` / `v2.4.0-cache` 不变 | 4 pin 含 3.19.0（True×4）；`v2.4.0-cache` True；`out/capacity_impact.json` SHA256 = `597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5` 一致 |

---

## 9. P-060 验收项映射（E-TODO 出口门禁）

| PROGRESS P-060 验收 | 对应本清单 |
|---|---|
| ① O-1 修复 + 回归测试（先红后绿） | T060-1；INV-2；§4（#1~#3、#8）；§5（#1~#3） |
| ② O-2 5 条变异负例（先红后绿） | T060-2；INV-3；§4 #7；§5 #4 |
| ③ O-4 dev-log + CHANGELOG 指针 | T060-3；INV-5；§7 #6 |
| ④ O-5 结论落 DESIGN/CHECKLIST | T060-4；INV-4；§4 #4~#6；§10 R-6 披露 |
| ⑤ 台账小漂移清理（`P-001 ~ P-055` 子串保留、守卫不破） | T060-5；INV-6；§7 #7 |
| ⑥ `ruff check .` 通过、全量回归 0 新增失败、默认路径零变更（锚点不变） | T060-6~8；INV-1/7/8；§6；§7；§8 |

**计数**：§2 用例 8 + §3 不变式 8 + §4 接口 8 + §5 错误 5 + §6 性能 2 + §7 兼容/保护/台账 8 = **39 项验收**（另 §1 文档一致性 4 组对齐检查（6+9+4+8 行，均 ✅）与 §11 审计 1 项收口记录）。**Step 10 收口统计**：**39 通过 / 0 失败 / 0 待办**（§2~§7 逐行 ✅，RULE-2 逐行核对）；偏离/观察项仅 §10 A-1（不修复裁决）。

---

## 10. 遗留与偏离

- **R-6 共模残余风险（披露，不阻塞）**：U-4=A 的独立锚点（I13 scipy `rankdata`、I16 手工常量面板）降低但不免疫共模错误（Knight & Leveson 1986 独立性假设不成立）；原同构性质断言保留为第二层；本批不宣称「彻底消除 O-5」。
- **F5 边界（O-2/O-5）**：O-2 变异负例与 O-5 锚点针对既有行为作守护/锚点测试，首跑预期绿（不伪造红）；若 Step 9 暴露某条检查不敏感或锚点失配，按 R-5 / DESIGN §3.2 处置并在此登记偏离。
- **R-1 预算**：`tests/invariants` 目标 `<5 s`（基线 23 例 1.25 s）；`test_i14_sensitivity` 因基线+变异各跑一次 `check_i14` 为耗时热点；若超预算则按 R-1 缩子样本/优化并登记。
- **L-1 文档批次**：本批触及 `docs/dev-log/`、`CHANGELOG.md`、`docs/PROJECT_STATUS.md`、`docs/SPEC_COMPLIANCE.md`、`docs/PROGRESS.md`（均在 D7 白名单内），收口时随批次一并提交。
- **Step 8 文档同步**：S8-1/S8-2 的 DESIGN/IMPLEMENTATION 修订已在本步完成；DESIGN 保持 v1.1、IMPLEMENTATION 保持 v1.1（Step 9 落盘后按实测回填 IMPLEMENTATION v1.2）。
- **Step 9 实测与偏离**：无新偏离——O-2 5 例与 O-5 锚点首跑均绿（R-5 未触发）；`test_i14_sensitivity` 0.77 s 为新增热点但 `tests/invariants` 总耗时 2.15 s 仍 `<5 s`；S8-1/S8-2 修订已按 IMPLEMENTATION §2 快照落盘。
- **观察项**：
  - **A-1（Step 10，P3，不修复裁决）**：I13/I16 的**成功 detail 文案**（含 S8-1 约定的原前缀保留 + 后缀 `"; independent_rank anchor ok"` / `"; anchor constants ok"`）属设计约束但无专门测试断言；detail 仅为失败定位的调试信息、非对外契约（成功路径的 `ok=True` 已被参数化用例覆盖），文案一致性由 Step 8 S8-1 人工逐字核对与 `git diff` 审查覆盖。不修复：为文案加断言属过度约束（文案演进会被无关失败阻塞）。
  - 本批无其他新增观察项（P-059 的 O-1/O-2/O-4/O-5 均在本批闭环；O-3 已由 P-059 定位关闭）。

---

## 11. Step 10 审计（2026-12-17）

| 项 | 结果 |
|---|---|
| 审计方式 | **双视角只读审计**：**视角 B**（独立上下文只读子代理：文档一致性 / 台账 / 统计溯源 / 门禁）完整交付，输出发现表 + E-TODO 预扫 + 结论；**视角 A**（断言有效性 / 代码忠实度）独立只读子代理**三次尝试均仅返回代码定位摘要、未能交付完整报告**（Explore 型子代理输出形态限制，非内容性问题）→ 其深度核对项 A1~A8 由主会话以**只读探针**完成取证（§11.1）。子代理与主会话均未修改文件、未执行写操作；审计者不修复 |
| 独立性降级声明 | 视角 B 为独立上下文；**视角 A 深度核对为实施会话同会话取证**（自证），依 `docs/SPEC_COMPLIANCE.md` §3 D-001 / §6.2，视角 A 部分**不构成独立审计**，仅为「可回源证据复核」；所有结论绑定 E1/E3 证据（行号 + 探针输出），E5 推测未进入任何判定 |
| 发现（去重） | **0×P1 / 0×P2 / 1×P3**：A-1（I13/I16 成功 detail 文案无测试断言 → §10 观察项，不修复裁决）。视角 B 的 8 项发现（F1~F8）经主会话逐条回源核验全部为「核对通过」性质（计数算术 / S8-1·S8-2 落盘 / 数值一致 / 台账 / CHANGELOG / dev-log / E-TODO 预扫 / PROGRESS 状态），无实质缺陷，不计入缺陷计数 |
| 处置 | A-1 登记为 §10 观察项（不修复裁决：detail 非对外契约，为文案加断言属过度约束）；无代码修复 → 无需修复后复验新跑全量（终态读数沿用 Step 9 全量 2746/36/0） |
| 修复后复验（E1） | 收口复验：`tests/test_verify_all.py` + `tests/invariants` + `test_legacy_leftovers_closed` + `tests/test_p058_exq1_overlay.py` = **54 passed in 5.59 s**；`ruff check .` → `All checks passed!`；全量单次（Step 9）**2746 passed / 36 skipped / 0 failed**（1174.49 s） |

### 11.1 取证矩阵（RULE-6）

| 通道 | 范围 | 覆盖断言 | 结果 / 未覆盖项 |
|---|---|---|---|
| 运行期证据（E1，实施会话 Shell，可复算） | TDD 红→绿；定向/集成/全量/ruff | 红 **3 failed / 10 passed in 0.64 s**（`assert None == []` ×2、`TypeError` @ `verify_all.py:164`）→ 绿 **13 passed / 0.64 s**；invariants **23P / 3.53 s** → **28P / 2.15 s**；定向守卫+版本+synthetic **64P / 6.20 s**；integration **37P / 10.92 s**；全量 **2746/36/0**（1174.49 s）；ruff 绿；收口复验 **54P / 5.59 s** | 未覆盖：全量回归未由审计方独立复跑（用 Step 9 单次读数 + 收口定向复验替代，属 E5 声明） |
| 数值探针（E1，主会话只读 python -c，可复算） | A1 浮点精度 / A5 秩语义 | A1：`12.1/11-1=0.09999999999999987` vs `0.1` 差 **1.39e-16**；`12.0/11-1` vs `0.09090909090909091` 差 **8.3e-17**；gap 最大差 **8.3e-17**；`allclose(rtol=0, atol=1e-12, equal_nan=True)` = **True/True** → I16 常量锚点有效且非恒真（差异比 atol 小 4 个数量级，容差选型合理）。A5：含并列（3,3）与整行 NaN 的 3×5 探针，`rankdata(average)/n` == `pandas rank(axis=1, pct=True)` **逐位 True**（并列平均、分母=行有效数） | 无未覆盖 |
| 静态读码（E3，主会话 Read + 视角 B 子代理） | 生产语义同源性 / patch 生效路径 / T060-1 断言有效性 / 文档契约 | A6：`backtest/overlay.py` L45-48 docstring「分位下限秩在输入 universe（未叠加 tradable/下限前）内计算」+ L53-54（`base = universe`；tradable 仅叠加进 `eff`）→ I13/锚点 `mv.where(universe)` 与生产 `where(base)` **完全同源**（A6 疑虑解除）。A3：`check_iN` 经模块级全局名引用被 patch 符号 → setattr 生效（28P 实证）。A7：T060-1 浅拷贝断言可捕捉原地修改（`payload["artifacts"]==value`）；`no_key` 分支可达；`main` 例断言 `n_artifacts=0`/`sha8=[]`。视角 B：四文档 front-matter / 裁决追溯 / §9 计数 39=8+8+8+5+2+8 / S8-1·S8-2 落盘 / 台账 7 处 / CHANGELOG 位置与版本守卫 / dev-log 读数 | 未覆盖：视角 A 独立报告缺失（降级声明，见 §11 表） |
| Iron Law 四类盲区 | 断言恒真式 / 单文件盲区 / 设计独有约束无测试 / 修正阻断项无测试 | 恒真式：无（T060-1 红阶段实证可失败；变异负例断言 `(False, detail)` 非平凡）。单文件盲区：I15/I17/I20 已有负例（P-059）+ 本批 I13/I14/I16/I18/I19 五条 → 全部 I13~I20 均有负例/扰动，无虚报。设计独有约束无测试：**A-1**（detail 文案，§10 处置）。修正阻断项：本批无审计修复项 | 无 |

### 11.2 E-TODO 出口门禁（SPEC_COMPLIANCE §7）

| 步 | 判据 | 结果 |
|---|---|---|
| E1 | 扫描 RESEARCH 的 `U*/R*/L*`、DESIGN 的「不做/遗留」、CHECKLIST §10 观察项/偏离，去重生成候选清单 | 候选 **23 项**：U-1~U-4（4）、R-1~R-6（6）、L-1（1）、DESIGN 非目标 7 项（不改生产源码 / 不改 `verify_all` `collect`·`main`·`TOOLS`·summary·退出码语义 / 不改 `tests/synthetic` / 不改历史 JSON 契约 / 不升版本 / 不改 P-056~P-059 验收结论与读数 / 不处理清单外历史漂移）、Step 4 R4-1~R4-3（3）、Step 6 R6-1~R6-2（2）、Step 8 S8-1~S8-2（2）、Step 10 A-1（1）；实施会话无 D9 系新增 |
| E2 | 每项映射到 ① P 行 ② 已闭环证据 ③ 不修复裁决 | 映射率 **100%**：U-1~U-4 → ②（DESIGN D1~D7 + RESEARCH §4 + §2.1 锚点表）；R-1~R-6 → ②（DESIGN §6 风险应对 / §3 契约 + CHECKLIST §6/§10 实测）；L-1 → ②（收口随批次提交，D7 白名单）；DESIGN 非目标 7 项 → ②（CHECKLIST §7 保护面核对 + `git diff --name-only` 白名单 8 文件）；R4/R6/S8 → ②（各步 Review 记录 + 落盘核对）；A-1 → ③ 不修复裁决（§10） |
| E3 | CHECKLIST 逐行状态非「待」；汇总数由逐行统计（RULE-2） | §2~§7 共 **39 行逐行 ✅**（8+8+8+5+2+8），与 §9「39 通过 / 0 失败 / 0 待办」一致；无 ⬜/待回填 残留（§11 本步已回填） |
| E4 | `done` 项带证据链接；`blocked` 项写触发条件 | `docs/PROGRESS.md` P-060 → **done** + 四文档链接 + 实测证据（本步回填）；本批无 `blocked` |
| E5 | 结果同时写入 CHECKLIST 与 `PROGRESS.md` | 两处一致（本 §11 结论 ↔ PROGRESS P-060 行验收 ①~⑥ + ⑦ Step 10 审计；`docs/dev-log/DEV-LOG-2026-12-16.md` 追加 Step 10 条目） |

---

## 12. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-17 | Step 7-8 完成：登记 T060-1~8、INV-1~8、接口/错误/性能/兼容与台账验收共 39 项；§1 文档一致性复核 PASS_WITH_FIXES（0×P1/0×P2/2×P3 已处置：S8-1 I13 成功 detail 前缀逐字保留、S8-2 T060-1 新 schema 覆盖范围与缺失键断言）；Step 9/10 待执行（状态 pending） |
| 1.1 | 2026-12-17 | Step 9 回填（TDD 红→绿 / 回归实测）：verify_all 红 **3 failed, 10 passed in 0.64 s** → 绿 **13 passed in 0.64 s**；invariants O-5 锚点 **23 passed in 3.53 s** → O-2 敏感度 **28 passed in 2.15 s**（`<5 s`）；定向守卫+版本+synthetic **64 passed in 6.20 s**；`tests/integration` **37 passed in 10.92 s**；`ruff check .` 绿；全量单次 **2746 passed / 36 skipped / 0 failed**（1174.49 s；基线 2738/36/0 +8）；CHANGELOG 29+/0−；保护面/版本/锚点核对通过；§2~§8 证据回填，39 项验收 **39 通过 / 0 失败 / 0 待办**；无新偏离（O-2/O-5 首跑绿，R-5 未触发）；§11 待 Step 10；状态保持 pending |
| 1.2 | 2026-12-17 | Step 10 收口：**双视角只读审计**——视角 B（独立子代理）完整交付：8 项核对全部通过、无实质缺陷；视角 A 子代理三次仅返回定位摘要 → 深度核对（A1~A8）由主会话只读探针完成（**独立性降级声明**：同会话取证，不构成独立审计）；发现去重 **0×P1 / 0×P2 / 1×P3**（A-1 detail 文案无测试断言 → §10 观察项不修复）；§11 回填（审计方式/取证矩阵 §11.1/E-TODO §11.2 全 23 项映射 100%）；收口复验 **54 passed / 5.59 s** + ruff 绿；PROGRESS P-060 → done + 证据；39 项验收 **39 通过 / 0 失败 / 0 待办**；状态 **accepted** |
