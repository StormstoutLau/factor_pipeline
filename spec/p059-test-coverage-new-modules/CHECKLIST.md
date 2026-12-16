# 验收：模拟数据/不变量与集成测试覆盖新模块（P-059）

---
id: p059-test-coverage-new-modules-CHECKLIST
type: checklist
version: 1.3
status: accepted
date: 2026-12-16
depends: [p059-test-coverage-new-modules-IMPLEMENTATION, p059-test-coverage-new-modules-DESIGN]
upstream: [p058-exq1-overlay-engineering-CHECKLIST]
---

> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md) v1.3；**基于设计**：[DESIGN.md](./DESIGN.md) v1.1；**基于调研**：[RESEARCH.md](./RESEARCH.md) v1.1
> **档位**：T1（测试补齐 + 只读聚合脚本改动）；**版本**：**不升版本**（保持 3.19.0，U-4=A）
> **结论**：Step 1-10 完成；46 项验收 **46 通过 / 0 失败**（§9 逐行统计）；Step 10 独立只读审计 **PASS_WITH_FIXES**（0×P1 / 5×P2 / 12×P3，P2 全部修复并复验；**同基座降级声明**见 §11）；修复后全量单次回归 **2738 passed / 36 skipped / 0 failed**（1413.54 s；collect 2768 / 运行期 nodes 2774）；`ruff check .` 通过；保护面仅白名单，锚点 `597979DC…` / 缓存键 `v2.4.0-cache` / 版本 3.19.0 不变 → **accepted**。

---

## 1. 文档一致性验收（Step 8 完成）

### 1.1 RESEARCH.md ↔ DESIGN.md 对齐

| 检查项 | 状态 | 说明 |
|---|---|---|
| 裁决 U-1=C → DESIGN D1/D2 | ✅ | 全清单 8 模块各 ≥1 条不变量；注册表 12→20 条（+2 自检 +1 覆盖 = 23 收集） |
| 裁决 U-2=B → DESIGN D5 | ✅ | 3 组 E2E：overlay 闭环 / streaming↔批量等价 / pit_mask+tradability+alignment 联动 |
| 裁决 U-3=A → DESIGN D6/D7 | ✅ | `verify_all` 双 schema 适配、`TOOLS` 4→9、T390-36/37 更新并登记行为变更依据 |
| 裁决 U-4=A → DESIGN D8 | ✅ | 不升版本 3.19.0；零生产源码/版本 pin 改动；锚点/缓存键不变 |
| RESEARCH 候选 I13~I20 → DESIGN 定稿 | ✅ | 候选描述（按模块）定稿为 8 个精确名称（§3.1），无矛盾；I19 kind 由候选「bound/invariant」定稿为 `equivalence`（主断言为标签对齐等价），DESIGN 已声明 |
| RESEARCH R-1~R-7 处置落点 | ✅ | R-1/R-7→D4 子样本；R-2→D3 派生输入；R-3→D7 T390 更新；R-4→§3.4 识别/跳过规则；R-5→D5 仅合成面板；R-6→I17~I20 纯切面（§3.1/§7） |

### 1.2 DESIGN.md ↔ IMPLEMENTATION.md 对齐

| 检查项 | 状态 | 说明 |
|---|---|---|
| D1（8 模块 I13~I20）→ I-1~I-8 | ✅ | 脚本比对：DESIGN 与 IMPLEMENTATION 的 8 个不变量名集合**完全相等**；文件 `overlay.py`/`streaming.py`/`pit_mask.py`/`alignment.py`/`report.py`/`tradability_inputs.py`/`tradability_loader.py`/`execution_shell_alignment.py` 一一对应 |
| D2（test_registry 12→20 + 覆盖）→ I-9 | ✅ | §2.2 给出两处 `12→20` 及 `test_new_invariant_coverage`；收集数 14+9=23 与 DESIGN §1/§3.2 一致 |
| D3（派生输入/6 位代码）→ §2.1/§2.3 | ✅ | `_frames`/`_codes`（600/300/688/830 前缀）在 I13/I15/I18/E2E 中落地；`tests/synthetic` 零改动 |
| D4（预算/子样本）→ §2.1/§6 | ✅ | I14/E2E-2 `min(60,T)×min(15,N)`；I18/E2E-3 `min(40,T)×min(12,N)` |
| D5（3 组 E2E 名称）→ I-10 | ✅ | `test_overlay_e2e_from_synthetic_panel` / `test_streaming_matches_batch_e2e` / `test_pit_mask_tradability_alignment_e2e` 名称与 DESIGN §3.3 一致 |
| D6（`normalize_report` + TOOLS 9）→ I-11 | ✅ | 9 个工具名在 DESIGN/IMPLEMENTATION 均齐全；legacy `tool` 优先、p05x 非空 checks、runtime/streaming 合成 checks/status、未知/畸形跳过均落代码 |
| D7（T390 更新 + T059-13）→ I-12 | ✅ | T390-36/37 改为「`TOOLS` 全集 − 已写入」；5 类新增用例覆盖三族 schema/负例/legacy 优先/注册表 |
| D8（不升版本）→ I-13/I-15 | ✅ | 落点清单无版本 pin/生产源码改动；spec 四文档 + 台账 |
| INV-1~INV-6 → CHECKLIST | ✅ | §3 逐条对应，验证方法可执行 |

### 1.3 IMPLEMENTATION.md ↔ CHECKLIST.md 对齐

| 检查项 | 状态 | 说明 |
|---|---|---|
| I-1~I-15 均有验收项 | ✅ | I-1~I-8→T059-2~9 + §3 INV-1/2/4；I-9→T059-1；I-10→T059-10~12；I-11/I-12→T059-13 + §4/§5；I-13/I-14→§7 文档/台账；I-15→§7 保护面 |
| 本清单验收项可追溯至 IMPLEMENTATION | ✅ | 每条验收项标注 T059 编号 / I 编号 / INV 编号（§2~§7） |
| P-059 行验收 ①~⑤ 全覆盖 | ✅ | §9 映射表（①→T059-1~9；②→T059-10~12；③→T059-13；④⑤→T059-14 + INV-2~6） |

### 1.4 术语一致性

| 术语 | RESEARCH.md | DESIGN.md | IMPLEMENTATION.md | 一致 |
|---|---|---|---|---|
| 不变量 8 条 | 候选 I13~I20（按模块） | 定稿 I13~I20 精确名称 | 同 DESIGN（集合相等） | ✅ |
| 注册表规模 | 12→20 / 收集 14+新增 | 20 条 / 23 收集 | 20 条 / 23 收集（14+9） | ✅ |
| E2E 3 组 | 3 组 | 3 组（E2E-1~3） | 3 组同名测试函数 | ✅ |
| 聚合工具 | `TOOLS` 4→9 | 9 项（4 旧 + 5 新） | 9 项且顺序一致 | ✅ |
| 新 schema 族 | 三族（p05x / streaming / runtime） | 三族（优先级 1~8 规则） | 三族（`normalize_report` 实现） | ✅ |
| 版本裁决 | 不升版本（U-4=A） | 不升版本（D8） | 不升版本（I-13/I-15） | ✅ |
| 子样本预算 | `<5 s` | 60×15 / 40×12；单条 ≤300 ms | 同 DESIGN | ✅ |
| T059 编号 | T059-1~14 | T059-1~14 | 区间记法 T059-2~9 + 单列其余 | ✅（CHECKLIST 逐条展开） |

### 1.5 Step 8 复核记录（2026-12-16，文档一致性只读复核）

**结论：PASS_WITH_FIXES（0×P1 / 0×P2 / 2×P3，已处置）**。

| # | 级别 | 发现 | 证据 | 处置 |
|---|---|---|---|---|
| S8-1 | P3 | DESIGN §1 目标写「+2 自检 = 22 例」，与 §3.2 新增 `test_new_invariant_coverage`（1 例）及 IMPLEMENTATION §2.2（14+9=**23**）不一致 | DESIGN L23 初稿；IMPLEMENTATION §2.2 | 已改 DESIGN §1 为「+2 自检 + 1 覆盖断言 = **23 例**收集」；三文档统一 23 |
| S8-2 | P3 | DESIGN §3.3 E2E-1「`min_mv_rank=None` 与默认调用逐位一致」未写明 `tradable` 同参，易误读为与无 `tradable` 调用对比 | DESIGN L97 初稿；IMPLEMENTATION §7 R6-1 | 已改 DESIGN 为「`min_mv_rank=None`（同传 `tradable`）与缺省调用逐位一致」 |

**脚本核对通过**：DESIGN/IMPLEMENTATION 的 I13~I20 名称集合完全相等（8/8）；9 个 `TOOLS` 成员在两文档均齐全；RESEARCH 候选描述→DESIGN 定稿按模块一一对应（I19 kind 定稿理由已记录）；T059-1~14 在 CHECKLIST §2 逐条展开；`test_verify_all.py` 既有断言位置（T390-36/37/38/41）与 DESIGN §3.5 更新口径一致；子样本/收集数/预算三文档一致。

---

## 2. 用例验收（T059-1~14，Step 9 回填）

| ID | 用例 | 落点（node） | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| T059-1 | 注册表 20 条全绿/唯一/kind/scenario 合法/8 模块覆盖/`<5 s` | `tests/invariants/test_registry.py`（20 参数化 + 2 自检 + `test_new_invariant_coverage`） | `pytest -q tests/invariants` **23 passed**；实测耗时 `<5 s`；红证据：先改断言未加文件时 `2 failed` | ✅ | 红 `2 failed, 13 passed in 1.16 s`（collect 15 = 12+2+1；`test_registry_unique_and_nonempty` + `test_new_invariant_coverage` 失败）→ 加 8 文件后首绿仍 `2 failed`（D9-1：`__init__.py` 未 import）→ 补 8 行导入后 **23 passed in 1.21 s**（首绿 1.29 s）；collect-only **23**（20 参数化 + 2 自检 + 1 覆盖） |
| T059-2 | I13 overlay 不变量（域/行和/非负/下限/剔除/非退化） | `tests/invariants/test_registry.py::test_invariant[I13_overlay_weights_domain]` | passed + 首跑红/绿记录 | ✅ | passed（`23 passed` 集合内；`--durations=5` 新增 8 条均 `<0.005 s`）；红→绿：D9-1 补 `tests/invariants/__init__.py` 导入后注册；断言有限/非负/行和∈{0,1}/非退化/持仓⊆eff/下限 rank≤0.3 不持仓/剔除 rank≤0.2 不持仓（`limit_heavy`） |
| T059-3 | I14 streaming 等价不变量 | `...[I14_streaming_batch_equivalence]` | 同 I13 断言逐位一致；`<5 s` | ✅ | passed（新增单条 `<0.005 s`）；子样本 60×15、`window=20`：`transform_static_streaming(sub, df, window=20)` vs `sub.transform(df)` NaN-aware 逐位一致；红→绿同 T059-2（D9-1） |
| T059-4 | I15 pit_mask 不变量 | `...[I15_pit_mask_pre_listing]` | 掩码/identity/stats 计数一致 | ✅ | passed；掩码前 NaN/后不变/`NaT`+缺失列保持；stats `masked_cells`==实删格数且 `before-after==masked_cells`；`enabled=False` identity 且 `masked_cells==0` |
| T059-5 | I16 alignment 不变量 | `...[I16_alignment_same_close_identity]` | same_close/overnight gap 恒等 + 无前视 | ✅ | passed；`returns[0]` 全 NaN、`returns[1:]` 独立 `_safe_ratio` 恒等；gap 形状 `(T-1,N)` 且公式恒等；扰动未来 `close[t+1:]` 不影响 `r[:t+1]` |
| T059-6 | I17 report 不变量 | `...[I17_report_assumptions_gate]` | 5 必需键 + 缺键/非 bool 抛错 + markdown 列齐全 | ✅ | passed；`build_assumptions(None, alignment)` 含 `REQUIRED_ASSUMPTION_KEYS` 5 键非 None 且 `_validate_assumptions` 通过；逐键删除与 `short_leg_unmodeled='yes'` 均抛 `AssumptionDisclosureError`；`render_markdown` 含 `## 假设与限制` 与各键 |
| T059-7 | I18 tradability_inputs 不变量 | `...[I18_tradability_inputs_contract]` | 形状/停牌/价格/ref[1:]/meta/diagnostics 一致 | ✅ | passed；子样本 40×12（600/300/688/830 六位合法代码）：形状/codes/suspended/close·open·high·low·volume 逐位；`ref[1:]`≈prev close（atol 1e-9, equal_nan）；`meta.policy_execute_at=='next_open'`、`policy_defaulted is False`、`diagnostics.schema_version==2` |
| T059-8 | I19 tradability_loader 不变量 | `...[I19_tradability_loader_alignment]` | 默认字段 + `_take_codes`/`_take_bool` 对齐等价 | ✅ | passed；`TradabilitySpec()` 默认（execute_at=next_open / t_plus_1=True / mode=auto / min_coverage=0.99 / max_dates_per_chunk=60）；`_take_codes` 与独立 pandas reindex NaN-aware 一致；`_take_bool` fill False/True 均 `array_equal` |
| T059-9 | I20 execution.shell.alignment 不变量 | `...[I20_execution_alignment_identity]` | 恒等 0 通过、扰动注入 flag | ✅ | passed；totals 双恒等残差 0（`_identity_failed=False`）、`_apply_identity_guard` 成功路径不注入 flag；扰动 `A_matched`/`D` +1 均检出并注入 `alignment_identity_failed=True` |
| T059-10 | E2E-1 overlay 闭环 | `tests/integration/test_new_modules_e2e.py::test_overlay_e2e_from_synthetic_panel` | 默认/下限两口径约束成立；`min_*_rank=None`（同传 `tradable`）与缺省逐位一致 | ✅ | passed（`tests/integration` **37 passed in 8.80 s** 内）；`SCENARIOS['limit_heavy']` 合成面板：`min_mv_rank=None, min_amt_rank=None`（同传 `tradable`）与缺省 `assert_array_equal`；默认与 0.3 下限两口径均非负/行和∈{0,1}/有持仓/持仓⊆eff |
| T059-11 | E2E-2 streaming↔批量等价 | `...::test_streaming_matches_batch_e2e` | window=20/7 均 `assert_frame_equal(check_exact=True)` | ✅ | passed；`SCENARIOS['clean']` 60×15 子样本 `fit(..., keep_intermediate=False)`，`transform_pipeline_streaming` window 20/7 与 `sub.transform` 逐位一致；R6-2 尾部全 NaN 行未触发 fit 边界问题（未改 `t_sub`） |
| T059-12 | E2E-3 pit_mask+tradability+alignment 联动 | `...::test_pit_mask_tradability_alignment_e2e` | 四个环节断言全部通过 | ✅ | passed；`SCENARIOS['limit_heavy']` 40×12：`inputs.suspended==true_suspend` → `apply_pre_listing_mask` 掩码/右侧不变/`masked_cells>0` → `build_aligned_returns(inputs.close, inputs.open_, 'next_open')` 首末行 NaN、中段 `open_[2:]/open_[1:-1]-1`、`rmeta.price_basis=='open'` → `validate_pit('next_open','before_close',0)=='declared_ok'`、`same_close+close` 抛 `PITViolationError` |
| T059-13 | `verify_all` 双 schema 适配 + T390 更新 + 5 新用例 | `tests/test_verify_all.py`（`test_t390_36_aggregate`、`test_t390_37_missing_tolerance`、`test_t059_*` ×5） | 全绿；`TOOLS` 9 项；负例跳过/legacy 优先 | ✅ | 红 `4 failed, 5 passed in 0.83 s` → 绿 **9 passed in 0.11 s**（首绿 0.15 s）；T390-36/37 `missing` 改为 `TOOLS` 全集−已写入；T059-13 五例覆盖三族 schema 归一化（p058/p056/p057、streaming equivalence/gate、runtime cases/gate）、负例 `status='fail'`+p058 fail 时 `main`→1、未知/畸形跳过、legacy `tool` 优先、`TOOLS` 9 项顺序/无重复 |
| T059-14 | 守护与回归 | 台账守卫 + `test_version_3190_and_guards` + `test_synthetic_panel` + `tests/integration` + `ruff check .` + 全量回归 | 版本 3.19.0 不变；锚点/缓存键不变；既有 34 集成例全绿；ruff 绿；全量 0 新增失败 | ✅ | 定向 **28 passed in 3.77 s**（含 `test_version_3190_and_guards`、`test_legacy_leftovers_closed`）；`test_synthetic_panel` **6 passed in 0.47 s**；`tests/integration` **37 passed in 8.80 s**；`ruff check .` All checks passed；全量分段 **2737 passed / 36 skipped / 0 failed**（192 文件全覆盖，详见 §8）；版本 3.19.0 / 锚点 `597979DC…` / 缓存键 `v2.4.0-cache` 不变 |

> **Step 10 复验（修复后终态，2026-12-16）**：`tests/invariants` **23 passed / 1.25 s**；`tests/integration` **37 passed / 8.64 s**；`tests/test_verify_all.py` **10 passed / 0.20 s**（含新增 strict 全齐用例）；定向守卫 **29 passed / 4.25 s**；全量单次 `python -m pytest -q tests` **2738 passed / 36 skipped / 0 failed**（1413.54 s / 23:33，100 warnings，exit 0）；补丁 D9-2~D9-11 见 [IMPLEMENTATION.md](./IMPLEMENTATION.md) §2.7。§2 各行证据为 Step 9 读数（红→绿），以本行为修复后终态。

---

## 3. 不变式验收（INV-1~6，来自 DESIGN §5）

| # | 判据 | 验证方法 | 状态 |
|---|---|---|---|
| INV-1 | 注册表 20 条全绿、唯一、kind/scenario 合法、8 新模块覆盖、`<5 s` | `pytest -q tests/invariants`（23 passed）+ 计时 | ✅ |
| INV-2 | 生产默认路径零变更：生产源码零 diff；版本 3.19.0；锚点 `597979DC…`、缓存键 `v2.4.0-cache` 不变 | `git diff --name-only` 白名单核对 + `test_version_3190_and_guards` + 锚点 SHA256 | ✅ |
| INV-3 | `tests/synthetic` 6 场景生成逻辑零变更 | `git diff -- tests/synthetic` 空 + `tests/test_synthetic_panel.py`（6 passed） | ✅ |
| INV-4 | 既有 `tests/integration/` 34 例全绿 + 新增 3 组 E2E 通过，不依赖 `E:\`/外部包 | `pytest -q tests/integration`（37 passed） | ✅ |
| INV-5 | `verify_all` 旧 4 工具路径与 summary/退出码语义不变；三族 schema 归一化正确；未知/畸形跳过；`TOOLS` 9 项 | `pytest -q tests/test_verify_all.py` 全绿（含 T390-38/41 未改通过） | ✅ |
| INV-6 | `ruff check .` 通过；无新增依赖；全量回归 0 新增失败 | ruff + 全量回归（分段覆盖） | ✅ |

---

## 4. 接口验收（I-1~I-12）

| 验收项 | 通过条件 | 追溯 | 状态 |
|---|---|---|---|
| overlay 公开 API 契约 | `build_exq1_overlay_weights` / `exq1_overlay_universe` 行为满足 I13 + E2E-1 | I-1/I-10 | ✅ |
| streaming 公开 API 契约 | `transform_static_streaming`/`transform_pipeline_streaming` 与批量等价（I14/E2E-2） | I-2/I-10 | ✅ |
| pit_mask 接口契约 | `apply_pre_listing_mask(frames, list_date, enabled=)` 语义/返回 stats（I15/E2E-3） | I-3/I-10 | ✅ |
| alignment 接口契约 | `build_aligned_returns`/`compute_overnight_gap`/`validate_pit`（I16/E2E-3） | I-4/I-10 | ✅ |
| report 接口契约 | `build_assumptions`/`_validate_assumptions`/`render_markdown`（I17） | I-5 | ✅ |
| tradability_inputs 接口契约 | `build_tradability_inputs` 输出 `TradabilityInputs`/meta/diagnostics（I18/E2E-3） | I-6/I-10 | ✅ |
| tradability_loader 接口契约 | `TradabilitySpec` 默认 + `_take_codes`/`_take_bool` 对齐（I19） | I-7 | ✅ |
| execution.shell.alignment 接口契约 | `_identity_failed`/`_apply_identity_guard`（I20） | I-8 | ✅ |
| `verify_all.normalize_report` 接口 | 传入 dict 返回浅拷贝含 `tool`（或 None）；不改原 dict | I-11 | ✅ |
| `verify_all.TOOLS` 注册表 | 9 项；前 4 项顺序不变；5 新工具齐全无重复 | I-11/I-12 | ✅ |

> §4 证据：I13~I20 参数化用例全 passed（T059-2~9）；E2E-1~3 passed（T059-10~12）；`normalize_report` 由 T059-13 五例 + strict 全齐用例验证（非 dict→None；未知/畸形→None；legacy 非空 str `tool` 按内容原样返回**浅拷贝** `dict(payload)`（Step 10 D9-9 修复：不再返回原对象，`collect` 附加 `_path`/`_mtime` 不污染原 dict，满足 DESIGN §3.4「浅拷贝、不修改原 dict」）；p05x/runtime/streaming 返回 `dict(payload)` 浅拷贝含 `tool`/`checks`/`status`）；`TOOLS` 由 `test_t059_tools_registry_guard` 断言 9 项、前 4 顺序不变、5 新无重复。

---

## 5. 错误处理验收

| 错误场景 | 触发方式 | 预期行为 | 追溯 | 状态 |
|---|---|---|---|---|
| 未知 schema JSON | 写入 `{"foo": 1}` 到 reports-dir | `normalize_report` 返回 None；`collect` 跳过；不崩溃 | T059-13 | ✅ |
| p05x 畸形 payload | `meta.p058=True` 且 `checks` 缺失/空/非 list | 跳过（不因 `all([])=True` 误判 pass） | T059-13 | ✅ |
| legacy `tool` 优先 | 同时含 `tool="contract_gate"` 与 `meta.p058=True` | 仍识别为 `contract_gate` | T059-13 | ✅ |
| streaming/runtime 门禁失败 | gate/ratio_pass=False 或 case status='error' | 归一化 `status='fail'`；`main` 返回 1 | T059-13 | ✅ |
| I17 缺键/非法值 | 删除任一必需键 / `short_leg_unmodeled='yes'` | 抛 `AssumptionDisclosureError` | I17 | ✅ |
| I20 残差非零 | 扰动 `A_matched` / `D` +1 | `_identity_failed=True`；`_apply_identity_guard` 注入 `alignment_identity_failed=True` | I20 | ✅ |

> §5 证据：`test_t059_unknown_schema_skipped_and_legacy_priority`（未知 `{"foo":1}` 与畸形 `checks` 缺失/`[]`/`"x"` 均跳过，仅 `contract_gate` 入集）、`test_t059_streaming_schema_normalized`（`equivalence_pass=False` / `gate.ratio_pass=False` → `status='fail'`；`gate` 全 None → `pass`）、`test_t059_runtime_memory_schema_normalized`（`case status='error'` / `gate.pass=False` → `status='fail'`）、`test_t059_p058_p056_p057_schema_normalized`（`ok=False` → `overall='fail'` 且 `main` 返回 1）；I17/I20 负例内嵌于对应不变量用例并通过。

---

## 6. 性能验收

| 性能指标 | 目标 | 实测 | 状态 |
|---|---|---|---|
| `pytest -q tests/invariants` 总耗时（20 条 + 3 测试） | `<5 s`（基线 14 例 0.42 s）；单条 ≤300 ms | **23 passed in 1.21 s**（红阶段 1.16 s / 首绿 1.29 s / 复测 1.21 s）；`--durations=5`：最慢 `I1_positions_valid_domain` 0.81 s（存量 120×60 面板），新增 8 条均 `<0.005 s`（满足单条 ≤300 ms） | ✅ |
| E2E 3 组 + `tests/integration` 34 例总耗时 | 记录实测；无超时/无 `E:\` I/O | **37 passed in 8.80 s**（首测 10.37 s，后台负荷下）；E2E-2 fit 60×15 + 流式 window=20/7 无超时；仅 `tests/synthetic` 面板，无 `E:\` I/O | ✅ |

> §6 Step 10 修复后复测：invariants **23 passed in 1.25 s**（最慢存量 `I1_positions_valid_domain` 0.88 s，新增 8 条仍 `<0.005 s`）；`tests/integration` **37 passed in 8.64 s**；仍远低于 `<5 s` 预算。

---

## 7. 兼容性、保护面与台账验收

| 验收项 | 通过条件 | 状态 |
|---|---|---|
| 生产源码零改动 | `git diff --name-only` 不含 `backtest/*`、`streaming.py`、`modules/*`、`pipelines_v2.py` 等（白名单见 IMPLEMENTATION §5） | ✅ |
| `tests/synthetic` 零改动 | `git diff -- tests/synthetic` 空；`tests/test_synthetic_panel.py` 6 passed | ✅ |
| 版本 pin 零改动（不升版本） | 6 pin 仍为 `3.19.0`；`test_version_3190_and_guards` passed；版本守卫测试 passed | ✅ |
| 锚点与缓存键不变 | `out/capacity_impact.json` SHA `597979DC…`（若本地存在）；`backtest/cache_manager.py` `CODE_VERSION = "v2.4.0-cache"` | ✅ |
| 既有集成用例回归 | `tests/integration/` 既有 3 文件 34 例全绿 + 新增 3 例 = 37 passed | ✅ |
| 既有不变量零回归 | 原 I1~I12 参数化用例全绿（含 P-044 `_execution_timing` 兼容） | ✅ |
| 台账收口 | `docs/PROGRESS.md` P-059 → `done` + 证据；`docs/PROJECT_STATUS.md` §2 同步；保留 `P-001 ~ P-055` 守卫字样；台账守卫测试 passed | ✅（Step 10 收口） |
| 静态门禁与依赖 | `ruff check .` 绿；无新增依赖（`pyproject.toml` 零 diff） | ✅ |

> §7 证据（2026-12-16 实测）：`git diff --name-only` 仅 6 文件且全在白名单（`docs/PROGRESS.md`、`docs/PROJECT_STATUS.md`、`scripts/verify_all.py`、`tests/invariants/__init__.py`、`tests/invariants/test_registry.py`、`tests/test_verify_all.py`）；untracked 仅白名单（`spec/p059-test-coverage-new-modules/` 四文档、`tests/integration/test_new_modules_e2e.py`、8 个 `tests/invariants/*.py`）；生产源码 / `tests/synthetic` / 版本 pin 零 diff；pin 实测仍为 3.19.0（`__init__.py`、`config_v2.py`、`pyproject.toml`、`reporting.py` 等）；锚点 `out/capacity_impact.json` SHA256 = `597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5`；`backtest/cache_manager.py` `CODE_VERSION = "v2.4.0-cache"`；`test_synthetic_panel.py` 6 passed / 0.47 s；定向守卫 28 passed / 3.77 s（含 `test_version_3190_and_guards`、`test_legacy_leftovers_closed`）；台账守卫 passed；Step 10 收口：`docs/PROGRESS.md` P-059 → `done` + 四文档链接 + 实测证据；`docs/PROJECT_STATUS.md` §2 同步为已完成（保留 `P-001 ~ P-055` 字样）；台账守卫 `test_legacy_leftovers_closed` 收口后复跑 passed。

---

## 8. 回归矩阵（Step 9 执行并回填）

| 命令 | 预期 | 结果 |
|---|---|---|
| `python -m pytest tests/invariants -q`（红阶段：先改 `test_registry.py` 未加 8 文件） | 2 failed（计数/覆盖）；收集 15（12+2+1） | **2 failed, 13 passed in 1.16 s**（collect 15；失败：`test_registry_unique_and_nonempty`、`test_new_invariant_coverage`） |
| `python -m pytest tests/invariants -q`（绿阶段） | **23 passed**；耗时 `<5 s` | **23 passed in 1.21 s**（首绿 1.29 s；中途经 D9-1 补 `tests/invariants/__init__.py` 导入 8 模块后转绿） |
| `python -m pytest tests/test_verify_all.py -q`（红阶段：先写新用例） | 新用例失败（缺 `normalize_report`/新工具不识别/missing 不符） | **4 failed, 5 passed in 0.83 s**（失败：`test_t059_tools_registry_guard`、`test_t059_p058_p056_p057_schema_normalized`、`test_t059_streaming_schema_normalized`、`test_t059_runtime_memory_schema_normalized`；`test_t059_unknown_schema_skipped_and_legacy_priority` 因旧 `collect` 未识别新 schema 而通过） |
| `python -m pytest tests/test_verify_all.py -q`（绿阶段） | 全绿（T390 更新 + T059-13 ×5） | **9 passed in 0.11 s**（首绿 0.15 s） |
| `python -m pytest tests/integration -q` | **37 passed**（既有 34 + 新增 3） | **37 passed in 8.80 s**（首测 10.37 s） |
| `python -m pytest tests/test_synthetic_panel.py -q` | **6 passed** | **6 passed in 0.47 s** |
| `python -m pytest tests/test_p054_real_artifact_closure.py::test_legacy_leftovers_closed tests/test_p058_exq1_overlay.py -q` | 台账/版本守卫全绿 | 并入定向守卫 **28 passed in 3.77 s**（命令：`tests/test_verify_all.py tests/test_synthetic_panel.py tests/test_p054_real_artifact_closure.py::test_legacy_leftovers_closed tests/test_p058_exq1_overlay.py`；首测 5.71 s） |
| `ruff check .` | All checks passed | **All checks passed!** |
| `git diff --name-only` / 保护面核对 | 仅白名单文件（IMPLEMENTATION §5） | 通过：6 个 modified 文件 + 白名单 untracked（见 §7 证据）；生产源码/synthetic/版本 pin 零 diff |
| 全量回归 `python -m pytest tests -q`（Step 9 分段覆盖 + Step 10 单次终验） | 0 新增失败（基线 2725 passed / 36 skipped / 0 failed；收集数按实际新增记录） | **Step 9 分段**（192 个测试文件全覆盖）：**2737 passed / 36 skipped / 0 failed**（单独 `test_p3_phase4_integration.py` **6 passed / 426.00 s**；seg1 **542P / 23S / 135.16 s**；seg2 **518P / 6S / 48.26 s**；seg3 **546P / 2S / 741.82 s**；seg4 **545P / 4S / 113.35 s**；seg5 **580P / 1S / 260.61 s**；全部 exit 0）。**Step 10 修复后单次终验**：`python -m pytest -q tests` **2738 passed / 36 skipped / 0 failed**（1413.54 s / 23:33，100 warnings，exit 0）；collect-only **2768**、运行期 nodes **2774**（= 2738+36，+6 为采集期 skip 模块），与「分段 2773 + Step 10 新增 1 例」一致。**可复算基线**：T-1 静态收集 = 2768 − 18（invariants +9 / E2E +3 / verify_all +6）= **2750**；T-1 运行期 = 2738 − 18 = **2720 passed** + 36 skipped = 2756 nodes。P-058 台账记录 2725/36/0（2761 nodes、2755 收集）较 T-1 树高 5 例，**根因已定位（E1）**：P-058 提交 `54c86a8`（18:33）之后的独立清理提交 `ac8280e`（19:27，chore：清理 Claude 评审遗留死代码）删除 5 个测试函数——`tests/test_p0_fixes.py` 3 个（`test_10_calibrator_class_output`、`test_11_calibrator_edge_cases`、`test_12_market_presets`）+ `tests/test_p1_fixes.py` 2 个（`test_17_pipeline_merges_transition_weights`、`test_18_transition_disabled_uses_classification_only`），两文件定义数 6→3 / 14→12、当前收集 15 = 20−5；对账：2755 收集 / 2725 passed（54c86a8）− 5 = 2750 / 2720（HEAD `ac8280e`，本批 T-1 基线）+ 本批 18 = 2768 / 2738（终验）；P-057 2749 nodes + P-058 12 = 2761 亦自洽（见 §10 O-3）；本批 `git status` 仅白名单文件、未改其它测试文件，结论：**0 新增失败** |

> §8 注：分段由 `tests/` 下 192 个 `test_*.py` 按 `def test_` 权重均分 5 段（seg1~5 共 191 文件，无重复/无遗漏；`pyproject.toml` `python_files = ["test_*.py"]`，故 `tests/` 下 `verify_*.py` 手动脚本不参与收集），慢文件 `tests/test_p3_phase4_integration.py` 单独运行；collect-only 与运行期 nodes 的 6 例差为采集阶段 skip 模块。Step 10 单次终验节点数 2774 = 分段 2773 + 1（新增 strict 全齐用例），证明分段无遗漏。

---

## 9. P-059 验收项映射（E-TODO 出口门禁）

| PROGRESS P-059 验收 | 对应本清单 |
|---|---|
| ① 至少 `overlay`/`streaming`/`pit_mask`/`alignment` 各登记 ≥1 条不变量（扩至 8 模块） | T059-1~9；INV-1 |
| ② 新增 ≥1 组 `tests/integration/` 端到端用例（扩至 3 组） | T059-10~12；INV-4 |
| ③ `verify_all.py` 纳入新增 verify 脚本（双 schema 适配） | T059-13；INV-5 |
| ④ 默认路径零变更（锚点不变）、`ruff check .` 通过 | T059-14；INV-2/3/6；§7 |
| ⑤ 全量回归 0 新增失败 | T059-14；INV-6；§8 |

**计数**：§2 用例 14 + §3 不变式 6 + §4 接口 10 + §5 错误 6 + §6 性能 2 + §7 兼容/保护/台账 8 = **46 项验收**（另 §1 文档一致性 4 组对齐检查（6+9+3+8 行，均 ✅）与 §11 审计 1 项收口记录）。**Step 10 收口统计**：**46 通过 / 0 失败 / 0 待办**（§7「台账收口」行已在本步置 ✅）；偏离 **D9-1~D9-11**（IMPLEMENTATION §2.7）+ §10 观察项 O-1~O-5。

---

## 10. 遗留与偏离

- **D9-1（Step 9 实现补丁，已回填 IMPLEMENTATION v1.2）**：`tests/invariants` 的不变量注册依赖包导入副作用；IMPLEMENTATION v1.0 I-9 初稿仅列 `test_registry.py`，Step 9 绿阶段首跑仍 `2 failed / 13 passed`（`len(INVARIANTS)==12` 未变）。已按白名单在 `tests/invariants/__init__.py` 追加 8 个新模块显式 import（`overlay`/`streaming`/`pit_mask`/`alignment`/`report`/`tradability_inputs`/`tradability_loader`/`execution_shell_alignment`），随后 `23 passed`；无契约/生产行为变更，IMPLEMENTATION I-9 与 §5 白名单已同步。
- R6-2（已关闭）：Step 9 实测未触发——`SCENARIOS['clean']` 60×15 子样本尾部全 NaN 行 `fit` 正常，未改 `t_sub`，E2E-2 通过。
- R4-6/7：`verify_all` 识别按 schema（非文件名）；新脚本产物需通过 `--out`/`--output-json` 写到 `--reports-dir` 才被聚合（不改脚本默认路径）。
- T059-2~9 中 I13/I14/I16/I18/I19 为正向守护（无单独变异负例）；I15/I17/I20 与 verify_all 族含负例/扰动断言；若后续需增强负例敏感性，登记为观察项不阻塞本批。
- `verify_all` 的 `status` 归一化对 runtime/streaming 为启发式（基于 gate/cases/equivalence_pass），不改变脚本自身退出码逻辑。
- **Step 10 偏离（已回源核验）**：
  - E2E-3 `list_date` 用 `dates[t_sub//3]`（DESIGN §3.3 写 `dates[T//3]`）：40 行子样本下 `T//3` 越界，属必要偏离。
  - legacy 分支返回浅拷贝（内容原样）：DESIGN §3.4 优先级 2「原样返回」按内容口径成立，同时满足同节「浅拷贝、不修改原 dict」。
  - DESIGN §3.5 T390-37 描述「`--strict` 仍 exit 1」：HEAD 原用例无此断言（strict 语义由 T390-38 覆盖），本批未改其语义；另新增 strict 全齐用例 `test_t059_all_tools_present_strict_pass`。
  - RESEARCH §8 v1.0 变更记录写 `L-1~L-2`，而 §7 现行清单仅 L-1：历史记录原文保留，不回改。
- **观察项（不阻塞，不修复裁决）**：
  - **O-1**：legacy payload `"artifacts": null` 时 `setdefault` 不生效、`main` 遍历 `None` 崩溃（既有 legacy 行为；真实工件 `artifacts` 均为 list，见 §11.1 探针）。
  - **O-2**：I13/I14/I16/I18/I19 无变异负例，断言敏感性未做变异验证（正向守护性质）。
  - **O-3（已定位并关闭，2026-12-16，E1）**：P-058 台账（2725/36/0、2761 nodes、2755 收集）较 T-1 树（可复算 2720/36、2756 nodes、2750 收集）高 5 例——根因是 P-058 提交 `54c86a8`（18:33）之后的独立清理提交 **`ac8280e`**（19:27，`chore: 清理 Claude 评审遗留死代码 + 补全评审总索引 — 删 _merge_transition_weights/ThresholdCalibrator/_manual_ljungbox`）删除了 5 个测试函数：`tests/test_p0_fixes.py` 3 个（`test_10_calibrator_class_output` / `test_11_calibrator_edge_cases` / `test_12_market_presets`）+ `tests/test_p1_fixes.py` 2 个（`test_17_pipeline_merges_transition_weights` / `test_18_transition_disabled_uses_classification_only`）；证据：`git log --oneline 54c86a8..HEAD` 仅 `ac8280e` 一项、`git show ac8280e -- tests/` 删除的 `def test_` 恰为上述 5 个（均为普通方法、无参数化）、两文件定义数 6→3 / 14→12、当前 `pytest --collect-only -q tests/test_p0_fixes.py tests/test_p1_fixes.py` = **15**（= 20−5）。全链对账：P-057（2749 nodes = 2713+36）→ P-058 +12 → 2761 / 2725 passed（54c86a8）→ `ac8280e` −5 → 2756 / 2720（HEAD 基线）→ P-059 +18 → 2774 / 2738 passed（终验，collect 2768）。P-058 台账在其提交时点**无误**；本批 0 新增失败结论不受影响。
  - **O-4**：SPEC_COMPLIANCE §6.4 的 `docs/dev-log/` 条目与 CHANGELOG `spec/<feature>/` 指针未补（与 P-056~P-058 实践一致；本批白名单不含 `docs/dev-log/`、`CHANGELOG.md`）。
  - **O-5**：I13 rank 与 I16 `_safe_ratio` 期望为生产实现的同构转写（可检出边界/切片错误，不能检出共模口径错误）。

---

## 11. Step 10 独立审计

| 项 | 结果 |
|---|---|
| 审计方式 | **独立只读审计**：两个独立上下文子代理（**视角 A** = 代码忠实度与断言有效性 / ADD Phase 1~4；**视角 B** = 文档一致性、统计溯源、门禁与台账 / ADD Phase 0 + RULE-2 + E-TODO）。子代理仅使用 Read/Grep/Glob/LS，**不修改文件、不运行任何命令/脚本**；**审计者不修复**（ADD 单向权限）——发现由主会话逐条回源核验后，由实现侧执行补丁（IMPLEMENTATION §2.7 D9-2~D9-11）并复验 |
| 同基座降级声明 | 两个子代理与实施会话同模型基座（本机无第二基座）。依 `docs/SPEC_COMPLIANCE.md` §3 D-001 / §6.2，本记录**不构成 RULE-5 异构独立审计**，仅为「独立上下文 + 证据复核」；结论全部由回源证据重建，E5 推测未进入任何判定 |
| 发现 | 视角 A：10 项（2×P2 + 8×P3）；视角 B：9 项（3×P2 + 6×P3）；合计 19 项报告，**去重后 17 项 = 5×P2 + 12×P3**（0×P1；合并项：A-8≡B-2、A-3≡B-6、A-7b≡B-5、A-10b≡B-8）。主会话逐条回源核验：**全部属实** |
| 处置 | **P2 全部修复（5/5）**：D9-2（pit_mask 独立 before/after 计数）、D9-8（E2E-1 双口径非负/行和/剔除 + E2E-3 三阶段索引一致）、D9-9（verify_all legacy 浅拷贝）、D9-10（strict 全齐用例）、§8 口径改为可复算表述。**P3 修复 11/12**：D9-3（overlay `rtol=0.0`）、D9-4（I14 非退化守卫）、D9-5（I17 表头/行断言）、D9-6（I18 `dates` 对齐）、D9-7（I19 `[:20]`）、D9-11（docstring）、IMPLEMENTATION 头部落地文件补 `__init__.py`、R4 收集数 `+10`→`+18`、§10/§11.2 E-TODO 映射补齐、PROGRESS 四文档链接与证据；余 1 项（legacy `artifacts: null`）登记为观察项 O-1；另由「未覆盖项」登记 O-2~O-5 |
| 修复后复验（E1） | `tests/invariants` **23 passed / 1.25 s**（最慢存量 I1 0.88 s）；`tests/integration` **37 passed / 8.64 s**；`tests/test_verify_all.py` **10 passed / 0.20 s**；定向守卫 **29 passed / 4.25 s**；`ruff check .` All checks passed；全量单次 **2738 passed / 36 skipped / 0 failed**（1413.54 s） |
| 总评 | **PASS_WITH_FIXES**（0×P1 / 5×P2 / 12×P3；P2 全部修复并复验，P3 修复 11 项、其余登记观察项；无生产代码/口径/保护面实质缺陷） |

### 11.1 取证矩阵（RULE-6）

| 取证手段（等级） | 覆盖项 | 结果 |
|---|---|---|
| 静态读码（E3；两个只读子代理，范围：8 个不变量文件 + `test_registry.py` + `__init__.py` + E2E 文件 + `scripts/verify_all.py` 全文 + `tests/test_verify_all.py` 全文 + 四文档逐行） | A-1~A-10、B-1~B-9 | 发现 19 项（视角 A 10 + 视角 B 9），主会话逐条回源复核全部属实 |
| 盲区扫描（E4；范围：恒真/空断言/自证循环、NaN-aware 比较、容差声明、文档不可判词、统计复算） | 全部断言与四文档 | 发现：恒真 1（pit_mask stats）、弱断言 1（report markdown）、非退化缺失 1（I14）、容差不符 1（overlay `rtol`）、文档漂移 3、统计口径 2；不可判词 **0 命中** |
| 可重放命令（E1）：`python -m pytest -q tests/invariants --durations=5` | T059-1~9 / INV-1 | ✅ 23 passed in 1.25 s |
| 可重放命令（E1）：`python -m pytest -q tests/integration` | T059-10~12 / INV-4 | ✅ 37 passed in 8.64 s |
| 可重放命令（E1）：`python -m pytest -q tests/test_verify_all.py` | T059-13 / INV-5 / B-3 | ✅ 10 passed in 0.20 s（含 strict 全齐） |
| 可重放命令（E1）：定向守卫 + `ruff check .` | T059-14 / INV-2/3/6 | ✅ 29 passed in 4.25 s；All checks passed! |
| 可重放命令（E1）：`git status --short` / `git diff --name-only` / 锚点 SHA256 / pin grep | INV-2 / §7 保护面 | ✅ 仅白名单；锚点 `597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5`；pin 3.19.0；缓存键 `v2.4.0-cache` |
| 运行时脚本取证（E2；场景=真实工件 6 份，只读探针调用 `normalize_report`） | B-3 / PROGRESS 验收③ | ✅ p056（8 checks）/ p057（11）/ p058（7）/ `p018_streaming_equivalence`（pass,1）/ `p018_streaming_baseline`（pass,2）/ `p047_memory_bench`（pass,3）全部识别为对应 tool，`artifacts` 均为 list |
| 可重放命令（E1）：全量单次 `python -m pytest -q tests` | INV-6 / T059-14 | ✅ 2738 passed / 36 skipped / 0 failed（1413.54 s，exit 0） |
| 未覆盖项（E5，不作结论） | 变异负例敏感性（O-2）；真实工件 `--strict` 全齐（需 9 份报告写入 `out/verification`，现仅 2 份 legacy，属运维步骤，本批不跑真实数据脚本） | 仅登记，不支撑任何判定（注：原列此处的 O-3 已于审计后以 E1 定位关闭：`ac8280e` 删除 5 个测试函数，见 §10 O-3） |

### 11.2 E-TODO 出口门禁（SPEC_COMPLIANCE §7）

| 步 | 判据 | 结果 |
|---|---|---|
| E1 | 扫描 RESEARCH 的 `U*/R*/L*`、DESIGN 的「不做/遗留」、CHECKLIST §10 观察项/偏离，去重生成候选清单 | 候选 **34 项**：U-1~U-4（4）、R-1~R-7（7）、L-1（1）、DESIGN 非目标 6 项（不改生产源码 / 不改 `tests/synthetic` / 不改历史 JSON 契约 / 不引入依赖且不跑真实数据 / 不处理 DL-1·DL-2 / 不改 `verify_all` summary 字段语义）、D9-1~D9-11（11）、O-1~O-5（5） |
| E2 | 每项映射到 ① P 行 ② 已闭环证据 ③ 不修复裁决 | 映射率 100%：U-1~U-4 → ②（DESIGN D1~D8 + §4 裁决表）；R-1~R-7 → ②（DESIGN §3/§6 + IMPLEMENTATION §7 + 本清单 §8 实测）；L-1 → ②（本批收口随台账一并提交）；DESIGN 非目标 6 项 → ②（§7 保护面核对 + §11.1 真实工件探针 + `git diff` 白名单）；D9-1~D9-11 → ②（本清单 §10 + IMPLEMENTATION §2.7 + §11 复验）；O-1~O-5 → ③ 不修复裁决（理由见 §10） |
| E3 | CHECKLIST 逐行状态非「待」；汇总数由逐行统计（RULE-2） | 46 行逐行 ✅（§2 14 / §3 6 / §4 10 / §5 6 / §6 2 / §7 8），与 §9 汇总「46 通过 / 0 失败」一致 |
| E4 | `done` 项带证据链接；`blocked` 项写触发条件 | `docs/PROGRESS.md` P-059 行含四文档链接 + 实测证据；本批无 `blocked` |
| E5 | 结果同时写入 CHECKLIST 与 `PROGRESS.md` | 两处一致（本 §11 结论 ↔ PROGRESS P-059 行验收 ①~⑤ + ⑥ 审计） |

---

## 12. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 7-8 完成：登记 T059-1~14、INV-1~6、接口/错误/性能/兼容与台账验收共 46 项；§1 文档一致性复核 PASS_WITH_FIXES（0×P1/0×P2/2×P3 已处置：DESIGN 收集数 22→23、E2E-1 `tradable` 同参措辞）；Step 9/10 待执行（状态 pending） |
| 1.1 | 2026-12-16 | Step 9 回填（TDD 红→绿 / 回归实测）：invariants 红 **2F/13P** → 绿 **23P/1.21 s**；verify_all 红 **4F/5P** → 绿 **9P/0.11 s**；integration **37P/8.80 s**；定向守卫 **28P/3.77 s**；synthetic **6P/0.47 s**；`ruff check .` 绿；全量分段 **2737 passed / 36 skipped / 0 failed**（192 文件全覆盖；collect 2767 / nodes 2773）；§2~§8 证据回填，46 项验收 **45 通过 / 0 失败 / 1 待 Step 10**（§7 台账收口）；§10 登记 D9-1（`tests/invariants/__init__.py` 导入 8 模块）与 R6-2 关闭；§11 待 Step 10；状态 pending |
| 1.2 | 2026-12-16 | Step 10 收口：**独立只读审计**（双视角子代理，同基座降级声明）**PASS_WITH_FIXES**（0×P1 / 5×P2 / 12×P3；19 项报告去重后 17 项）→ §11 回填（审计方式/发现/处置/取证矩阵 §11.1/E-TODO 门禁 §11.2）；P2 全修复并复验（D9-2/8/9/10 + §8 可复算口径），P3 修复 11/12（D9-3~D9-7、D9-11 及 IMPLEMENTATION/CHECKLIST/PROGRESS 文档订正），O-1~O-5 登记为不修复观察项；修复后复验：invariants **23P/1.25 s**、integration **37P/8.64 s**、verify_all **10P/0.20 s**、定向 **29P/4.25 s**、ruff 绿、全量单次 **2738 passed / 36 skipped / 0 failed**（1413.54 s；collect 2768 / nodes 2774）；§7 台账收口 ✅、PROGRESS/PROJECT_STATUS 同步；46 项验收 **46 通过 / 0 失败**；状态 **accepted** |
| 1.3 | 2026-12-16 | **O-3 根因定位并关闭**（post-Step-10 只读追查，无代码/测试改动）：P-058 后独立提交 `ac8280e`（chore 清理死代码）删除 5 个测试函数（`test_p0_fixes.py` 3 + `test_p1_fixes.py` 2），5 例差精确闭合（2755→2750 收集、2725→2720 passed）；P-058 台账在其提交时点无误；§8 注、§10 O-3、§11.1 未覆盖项同步；状态保持 accepted |
