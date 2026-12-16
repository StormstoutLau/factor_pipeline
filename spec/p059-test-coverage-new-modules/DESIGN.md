# 设计：模拟数据/不变量与集成测试覆盖新模块（P-059）

---
id: p059-test-coverage-new-modules-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-16
depends: [p059-test-coverage-new-modules-RESEARCH]
upstream: [p058-exq1-overlay-engineering-CHECKLIST]
---

> **基于调研**：[RESEARCH.md](./RESEARCH.md) **v1.1**（RQ-1~RQ-4 / F-1~F-12 / U-1=C / U-2=B / U-3=A / U-4=A）
> **档位**：T1（测试补齐 + 只读聚合脚本 `scripts/verify_all.py` 改动）；**版本**：**不升版本**（保持 3.19.0，U-4=A）
> **约束**：不改任何生产模块（`backtest/*`、`streaming.py`、`modules/`）；不改 `tests/synthetic` 既有 6 场景生成逻辑；零新增依赖；测试不依赖 `E:\` 或外部包；锚点 `597979DC…`、缓存键 `v2.4.0-cache`、版本 3.19.0 不变

---

## 1. 目标与非目标

**目标**

1. 在 `tests/invariants/` 新增 8 个模块文件，登记 **I13~I20**（每模块 ≥1 条性质断言），复用 `tests/synthetic` 场景（派生输入在 invariant 内部构造）；注册表由 12 条扩为 **20 条**（+2 自检 + 1 覆盖断言 = **23 例**收集），总耗时保持 `<5 s` 预算。
2. 新增 `tests/integration/test_new_modules_e2e.py`，用 `tests/synthetic` 面板补齐 **3 组 E2E**（overlay 闭环 / streaming↔批量等价 / pit_mask+tradability+alignment 联动）；既有 `tests/integration/` 34 例全绿。
3. 扩展 `scripts/verify_all.py` 为**双 schema 适配**：识别 p056/p057/p058、`verify_pipeline_streaming`、`verify_runtime_memory` 三族新产物 schema，`TOOLS` 由 4 扩为 9；同步更新 `tests/test_verify_all.py` T390-36/37 期望并登记行为变更依据；不改新脚本历史 JSON 契约。
4. 守护：不升版本 3.19.0；不改生产默认路径/锚点/缓存键；`ruff check .` 通过；全量回归 0 新增失败。

**非目标**

- 不改任何生产源码（`backtest/*.py`、`streaming.py`、`modules/`、`pipelines_v2.py`）。
- 不改 `tests/synthetic/{panel,scenarios}.py` 的生成逻辑与 6 场景语义（`T390-02~06/40` 不变）。
- 不改 p056/p057/p058/`verify_pipeline_streaming`/`verify_runtime_memory` 脚本及其历史工件 JSON schema。
- 不引入 Hypothesis/pytest-benchmark 等依赖；不把真实数据对账纳入 pytest；不处理 DL-1/DL-2 台账陈旧项。
- 不改 `verify_all.py` 既有 summary 顶层字段（`generated_at/overall/tools/missing`）与 `pass/warn/fail`、退出码语义。

---

## 2. 关键决策

| # | 决策 | 依据 |
|---|---|---|
| **D1** | 新增 8 个不变量文件与 8 条不变量（I13~I20，名称/模块/kind/场景见 §3.1）：`overlay.py`、`streaming.py`、`pit_mask.py`、`alignment.py`、`report.py`、`tradability_inputs.py`、`tradability_loader.py`、`execution_shell_alignment.py`；均用既有 `register(Invariant(...))` 模式，`check(panel)` 返回 `(bool, detail)`，失败消息含首个坏位置/期望/实际 | RESEARCH F-3/F-4/F-8；U-1=C |
| **D2** | 不变量既有测试同步：`tests/invariants/test_registry.py::test_registry_unique_and_nonempty` 的 `len(INVARIANTS) == 12` → **20**；新增覆盖矩阵断言（8 个新模块各至少 1 条、name 唯一、kind/scenario 合法）。其余 12 条定义与语义零改动 | U-1=C；F-4 |
| **D3** | 派生输入不改合成库：`tests/synthetic` 0 改动；在 invariant/测试内部由 `SyntheticPanel` 的 `dates/codes/board/is_st/open/high/low/close/volume/amount/factor/mktcap/industry/true_limit_hit/true_suspend` 构造 DataFrame 输入；涉及板块的模块按 `panel.board` 生成合法 6 位代码（main `600xxx` / gem `300xxx` / star `688xxx` / bse `830xxx`） | RESEARCH F-2/F-8；R-2 |
| **D4** | 性能预算：新增不变量取子样本/轻量切面，单条目标准 ≤300 ms、全集 `<5 s`（v3.9.0 基线 0.42 s）；streaming 不变量子样本 ≤ `min(60, T) × min(15, N)`，`tradability_inputs` 子样本 ≤ `min(40, T) × min(12, N)`，默认场景已由 `registry.get_panel` 缓存 | RESEARCH F-12；R-1/R-7 |
| **D5** | 新增 `tests/integration/test_new_modules_e2e.py` 含 3 组 E2E（§3.3），仅使用 `tests/synthetic` 面板（`limit_heavy`/`suspend_gap`/`clean`）与生产公开 API；`tests/integration/` 既有 3 文件 34 例不改 | U-2=B；RESEARCH F-7 |
| **D6** | `scripts/verify_all.py` 双 schema 适配（§3.4）：新增 `normalize_report(payload)` 纯函数；`TOOLS = (4 旧 + 5 新)` 共 9 项；`collect` 先 `normalize_report` 再按 `tool` 取最新 mtime；旧 `tool` 键路径优先且行为不变；未知/畸形 schema 跳过（不误报、不崩溃）；`--reports-dir` 语义不变（新脚本以 `--out/--output-json` 指向该目录即可纳入，文件名校验不限） | U-3=A；RESEARCH F-9/F-10 |
| **D7** | 测试同步（U-3=A 行为变更）：更新 `tests/test_verify_all.py` T390-36/37 的 `missing` 断言为「`TOOLS` 全集 − 已写入工具」并保留 `contract_gate` 缺失检查；新增 T059-13 系列用例覆盖三族 schema 归一化/状态推导/未知 schema 跳过/legacy 优先/TOOLS 注册表。T390-38/41 语义不变 | RESEARCH F-11；U-3=A |
| **D8** | 不升版本（保持 3.19.0）：不触碰 6 版本 pin 与全部版本守卫；交付物仅：`tests/invariants/` 8 新文件 + `tests/invariants/test_registry.py` 更新 + `tests/integration/test_new_modules_e2e.py` + `scripts/verify_all.py` + `tests/test_verify_all.py` + 四文档/台账（`spec/p059-…/`、`docs/PROGRESS.md`、`docs/PROJECT_STATUS.md`）；锚点/缓存键/生产文件零改动 | U-4=A；RESEARCH F-12 |

**已否决**

| 方案 | 否决理由 |
|---|---|
| 仅 4 模块 / 6 模块（U-1=A/B） | 用户裁决 U-1=C：全清单 8 模块 |
| 不变量仅测 `iter_periods`/`FfillCarry` 纯函数（不测等价性） | `streaming` 的核心性质是流式↔批量逐位等价；仅测分块不足以覆盖计算准确性（D1 保留等价性为主断言） |
| 改 `tests/synthetic` 增加 `list_date`/`ret`/`universe`/`tradable` 字段 | 会触及 T390-02~06/40 合成场景断言（R-2）；派生在 invariant 内部完成即可 |
| 集成只加 1-2 组（U-2=A/C） | 用户裁决 U-2=B：3 组 E2E |
| `verify_all` 仅豁免登记（U-3=B） | 用户裁决 U-3=A：双 schema 适配并真实聚合 |
| 给 5 个新脚本加 `--report-json` 统一输出（U-3=C） | 触及历史 JSON 契约与既有批次测试，成本最高 |
| 升 patch 3.19.1（U-4=B） | 用户裁决 U-4=A：纯测试 + 只读聚合改动不升版本 |
| 新增依赖（Hypothesis）/ pytest 跑真实数据对账 | 零新增依赖与 RULE-3 环境确定性约束 |

---

## 3. 接口与行为契约

### 3.1 新增不变量（I13~I20，`tests/invariants/`）

统一约定：`check(panel)` 返回 `(True, detail)` 或 `(False, "first_bad=... expected=... actual=...")`；NaN 比较用 `(a == b) | (isnan(a) & isnan(b))`；所有派生 DataFrame `index=pd.to_datetime(panel.dates)`、`columns=panel.codes`。

| ID / name | 文件 | `module` | kind | scenario | 断言与构造 |
|---|---|---|---|---|---|
| **I13** `I13_overlay_weights_domain` | `tests/invariants/overlay.py` | `backtest.overlay` | `invariant` | `limit_heavy` | 由面板构造：`factor=panel.factor`；`ret[t]=close[t+1]/close[t]-1`（末行 NaN）；`universe=~true_suspend`；`tradable=~true_suspend & (true_limit_hit != 1)`；`market_value=tile(panel.mktcap)`；`amount=panel.amount`（全部 DataFrame T×N）。`eff=exq1_overlay_universe(universe, tradable=tradable, min_mv_rank=0.3, min_amt_rank=0.3, market_value=mv, amount=amount)`；`w=build_exq1_overlay_weights(..., exclude_frac=0.2, 同上参数)`。断言：① `w` 全有限且非负；② 行和 ∈ {0,1}（atol 1e-12）且非全空（至少一行 sum>0）；③ 持仓（`w>0`）⊆ `eff`；④ 独立重算 `mv_rank=mv.where(universe).rank(axis=1,pct=True)`、`amt_rank=amount.where(universe).rank(axis=1,pct=True)`，持仓中不得有 `rank <= 0.3`；⑤ 独立重算 `ranks=factor.where(factor.notna() & ret.notna() & eff).rank(axis=1,pct=True)`，持仓中不得有 `ranks <= 0.2` |
| **I14** `I14_streaming_batch_equivalence` | `tests/invariants/streaming.py` | `streaming` | `equivalence` | `clean` | 取子样本 `t_sub=min(60,T)`、`n_sub=min(15,N)`：`df=pd.DataFrame(panel.factor[:t_sub,:n_sub], index=dates, columns=codes)`；`industry=pd.Series(panel.industry[:n_sub], index=codes)`；`mktcap=pd.DataFrame(tile(panel.mktcap[:n_sub]))`。`pipe=FactorProcessingPipelineV2(PipelineV2Config()); pipe.fit({'f1': df}, industry_data=industry, market_cap_data=mktcap, keep_intermediate=False)`；`sub=pipe.factor_pipelines['f1']['static']`；比较 `transform_static_streaming(sub, df, window=20)` 与 `sub.transform(df)`：逐元素 NaN-aware 相等（`check_exact` 语义），首个不等位置定位；若 fit 产物缺失/不支持则以 `StreamingUnsupportedError` 详情失败（不静默跳过） |
| **I15** `I15_pit_mask_pre_listing` | `tests/invariants/pit_mask.py` | `backtest.pit_mask` | `invariant` | `clean` | `frame=pd.DataFrame(panel.factor, index=dates, columns=codes)`；对前 `n_use=min(12,N)` 列构造 `list_date` Series：按 `j % 4` 分布为 `dates[T//3]` / `dates[0]` / `pd.NaT` / 不出现在 Series（缺失）。`masked, stats=apply_pre_listing_mask({'f': frame}, list_date, enabled=True)`。断言：① 有效 `list_date` 列：`date < list_date` 处全为 NaN、`date >= list_date` 处与原值 NaN-aware 相等；② NaT/缺失列保持原值；③ `stats['factors']['f']['masked_cells']` == 实际被置 NaN 的原本非 NaN 单元数，且 `before - after == masked_cells`；④ `enabled=False` 返回与原 frame 值相等、`masked_cells == 0` |
| **I16** `I16_alignment_same_close_identity` | `tests/invariants/alignment.py` | `backtest.alignment` | `equivalence` | `clean` | `close=panel.close`、`open_=panel.open`（(T,N)）。① `r,_=build_aligned_returns(close, open_, 'same_close')`：`r[0]` 全 NaN；`r[1:]` 与独立实现 `safe_ratio(close[1:], close[:-1])`（`isfinite` 且 `|denom|>1e-12` 才 `num/denom-1`，否则 NaN）逐元素 NaN-aware 相等；② `g=compute_overnight_gap(close, open_)` 形状 `(T-1,N)` 且与独立实现 `safe_ratio(open_[1:], close[:-1])` 相等；③ 无前视：`t=max(1,T//2)`，复制 `close2=close.copy(); close2[t+1:]*=1.5`，`r2,_=build_aligned_returns(close2, open_, 'same_close')`，`r[:t+1]` 与 `r2[:t+1]` 相等 |
| **I17** `I17_report_assumptions_gate` | `tests/invariants/report.py` | `backtest.report` | `invariant` | `clean` | `alignment={'price_basis':'close','execution_timing':'same_close','pit_status':'declared_before_close'}`；`a=build_assumptions(tradability_block=None, alignment=alignment)`：① `REQUIRED_ASSUMPTION_KEYS` 全部存在且非 None；② `_validate_assumptions('f1', a)` 不抛；③ 复制后逐一删除必需键 → 每次 `AssumptionDisclosureError`；`short_leg_unmodeled='yes'` → 抛错；④ `rep=BacktestReport(title='t', generated_by='inv', factors={}, assumptions={'f1': a})`，`md=render_markdown(rep)` 含全部必需键列名与 `'## 假设与限制'` |
| **I18** `I18_tradability_inputs_contract` | `tests/invariants/tradability_inputs.py` | `backtest.tradability_inputs` | `invariant` | `limit_heavy` | 子样本 `t_sub=min(40,T)`、`n_sub=min(12,N)`；代码按 `panel.board` 生成 `_synth_codes`（main→`600000+i`、gem→`300000+i`、star→`688000+i`、bse→`830000+i`，`zfill(6)`）；构造 `close/high/low/open/volume` DataFrame、`suspend=pd.DataFrame(panel.true_suspend[:t_sub,:n_sub])`（`columns=codes`）、`name` DataFrame（`is_st` 列为 `'ST'`，其余 `''`）、`adj` 全 1.0 DataFrame；`policy=TradabilityPolicy()` 显式传入。`inputs, meta=build_tradability_inputs(close=..., high=..., low=..., open_=..., volume=..., suspend=..., name=..., adj=..., policy=policy)`。断言：① 形状 (T,N) 与 `codes/dates` 长度对齐；`inputs.suspended` 与真值 `true_suspend` 逐位一致；`close/high/low/open/volume` 与输入逐位 NaN-aware 一致；② `inputs.ref[1:]` 与 `close[:-1]` 在均值（adj 全 1、close 两位小数）处 NaN-aware 相等（atol 1e-9）；③ `meta['policy_execute_at']=='next_open'`、`meta['policy_defaulted'] is False`、`inputs.diagnostics['schema_version']==2` |
| **I19** `I19_tradability_loader_alignment` | `tests/invariants/tradability_loader.py` | `backtest.tradability_loader` | `equivalence` | `clean` | ① `TradabilitySpec()` 默认字段：`policy.execute_at=='next_open'`、`policy.t_plus_1 is True`、`mode=='auto'`、`min_coverage==0.99`、`max_dates_per_chunk==60`；② 纯函数 `_take_codes` / `_take_bool`：`src_index=pd.to_datetime(panel.dates[:30])`、`src_cols=pd.Index([str(c) for c in panel.codes[:8]])`、`arr=arange(T*N).reshape(T,N).astype(np.float32)`（bool 数组用 `(arr%2==0)`）；目标 `index=src_index[::-1][:20]`（倒序子集，含乱序）、`columns=pd.Index(list(src_cols[[3,1,7]]) + ['999999'])`（含缺失列 `'999999'`）；输出与独立 pandas `reindex` 结果 NaN-aware 相等（`_take_bool` 缺失填 `fill=False/True` 两态分别核对） |
| **I20** `I20_execution_alignment_identity` | `tests/invariants/execution_shell_alignment.py` | `backtest.execution.shell.alignment` | `invariant` | `clean` | `totals` 满足双恒等：`{'A_matched':100,'C':100,'D':50,'A_full':100,'minute_only':100,'daily_matched':200,'daily_full':250,'minute':100}`；断言：① `_identity_failed(totals) is False`；② `_apply_identity_guard({'x':1}, totals) == {'x':1}`（不注入键）；③ 扰动 `A_matched=101` → `_identity_failed` True；`_apply_identity_guard({}, bad) == {'alignment_identity_failed': True}`；只扰动 full 侧（`D=51`）同样 True |

**预算与集成**：8 文件 import 期完成注册；`tests/invariants/test_registry.py` 参数化自动执行全部 20 条（结果缓存）；新增 `test_new_invariant_coverage` 断言 `{inv.module for inv in INVARIANTS}` 覆盖 8 个新模块且 `len(INVARIANTS)==20`。

### 3.2 不变量测试更新（`tests/invariants/test_registry.py`）

- `test_registry_unique_and_nonempty`：`assert len(INVARIANTS) == 20`（其余唯一性/kind/scenario 校验保持）。
- 新增 `test_new_invariant_coverage`（T059-1）：断言 8 个新 `module` 字符串均出现且 I13~I20 名称存在。
- 原有 12 条与参数化逻辑不改；不变量执行耗时由 IMPLEMENTATION 实测记录（不写 flaky 计时断言）。

### 3.3 集成 E2E（`tests/integration/test_new_modules_e2e.py`，3 组）

公共辅助（文件内私有）：`_frames(panel)` 按 D3 从 `SyntheticPanel` 派生日期/代码/DataFrame；`_synth_codes(panel)` 按板块生成合法 6 位代码；所有用例只用 `tests/synthetic` 场景，不读 `E:\`。

| 用例 | 场景 | 链路与断言 |
|---|---|---|
| `test_overlay_e2e_from_synthetic_panel`（E2E-1） | `SCENARIOS['limit_heavy']` | 面板→派生 factor/ret/universe/tradable/mv/amount→`exq1_overlay_universe` + `build_exq1_overlay_weights`（`exclude_frac=0.2`，下限 None 与 0.3 两口径）→断言：权重非负、行和∈{0,1}、持仓⊆eff、下限/剔除约束成立；`min_mv_rank=None`（同传 `tradable`）与缺省调用逐位一致 |
| `test_streaming_matches_batch_e2e`（E2E-2） | `SCENARIOS['clean']` | 取 `min(60,T) × min(15,N)` 子样本 DataFrame；`FactorProcessingPipelineV2(PipelineV2Config()).fit({'f1': df}, industry_data=..., market_cap_data=..., keep_intermediate=False)`；`batch=pipe.factor_pipelines['f1']['static'].transform(df)`；`stream=transform_pipeline_streaming(pipe, {'f1': df}, window=20)['f1']`；`pd.testing.assert_frame_equal(stream, batch, check_exact=True)`；再验证 window=7 与 20 逐位一致 |
| `test_pit_mask_tradability_alignment_e2e`（E2E-3） | `SCENARIOS['limit_heavy']`（子样本 `min(40,T) × min(12,N)`） | 合成面板→`build_tradability_inputs`（同 I18 输入）→`inputs.suspended` 与 `true_suspend` 一致；`apply_pre_listing_mask`（部分股票 `list_date=dates[T//3]`，部分 NaT/缺失）掩码后上市前因子全 NaN、上市后不变；`r,_=build_aligned_returns(inputs.close, inputs.open_, 'next_open')`：形状 (T,N)、首末行 NaN、中间行等于独立实现 `open_[2:]/open_[1:-1]-1`；`validate_pit('next_open','before_close',0)=='declared_ok'`、`validate_pit('same_close','close',0)` 抛 `PITViolationError`；三阶段日期/代码索引一致 |

> E2E-3 的 `build_aligned_returns(..., 'next_open')` 断言：`open_` 形状与 close 一致；输出首行与末行 NaN，中间行等于 `open_[2:]/open_[1:-1]-1`（与实现契约一致）。

### 3.4 `scripts/verify_all.py` 双 schema 适配

**工具注册表（`TOOLS`）**

```python
TOOLS = (
    "verify_capacity_impact", "verify_stat_evidence",
    "verify_portfolio_backtest", "contract_gate",
    "verify_pipeline_streaming", "verify_runtime_memory",
    "p056_multiday_capacity", "p057_regime_capacity", "p058_exq1_overlay",
)
```

**新增纯函数 `normalize_report(payload)`**（`__all__` 增补 `normalize_report`）：

| 优先级 | 识别条件 | `tool` | `checks` / `status` 归一化 |
|---|---|---|---|
| 1 | `payload` 非 dict | — | 返回 `None`（跳过；保持 T390-41） |
| 2 | `isinstance(payload.get("tool"), str) and payload["tool"]` | 原 `tool` | 原样返回（旧 4 脚本路径，零变更） |
| 3 | `meta=payload.get("meta")` 为 dict 且 `meta.get("p058") is True` | `p058_exq1_overlay` | 保留原 `checks`（必须为非空 list，否则跳过）；`status` 缺省由 `_status` 按 `checks` 全部 ok 推导 |
| 4 | 同上 `meta.get("p056") is True` | `p056_multiday_capacity` | 同 p058 |
| 5 | 同上 `meta.get("p057") is True` | `p057_regime_capacity` | 同 p058 |
| 6 | 同上 `meta.get("p047") is True` | `verify_runtime_memory` | 要求 `gate` 为 dict；合成 `checks=[{'id':'gate_pass','ok':gate.get('pass') is not False}]` + 每个 `cases[w]` 一项 `{'id':f'case_{w}','ok':case.get('status') != 'error'}`；`status = 'fail' if any(not ok) else 'pass'` |
| 7 | `all(k in payload for k in ('mode','panel','config'))` 且（`'equivalence_pass' in payload` 或 `isinstance(payload.get('gate'), dict)`） | `verify_pipeline_streaming` | 若含 `equivalence_pass`：`checks=[{'id':'equivalence_pass','ok':bool(payload['equivalence_pass'])}]`；否则要求 `gate` 含 `pass` 或 `ratio_pass` 至少一项：对存在的每项生成 `{'id':'gate_'+k,'ok':v is not False}`；`status` 同上 |
| 8 | 其他 | — | 返回 `None`（跳过） |

- 归一化返回**浅拷贝**（不修改原 dict），至少含 `tool`、可推导 `status` 的 `checks`（或显式 `status`），缺失 `artifacts` 时按 `[]` 处理；`collect` 附加 `_path`/`_mtime` 逻辑与「同 tool 取最新 mtime（`>=`）」保持原样。
- `collect(reports_dir)`：解析失败（`ValueError/OSError`）跳过；`normalize_report` 返回 `None` 跳过；其余按 `tool` 归一化后入 `found`。
- `main()` 契约不变：默认 `--reports-dir out/verification`；`missing = [tool for tool in TOOLS if tool not in reports]`；summary 顶层字段与 `tools` 行结构（`tool/status/n_checks/n_artifacts/sha8`）不变；`overall` 与退出码语义不变（任意 fail → 1；`--strict` 且有 missing → 1；否则 0）。
- **文件约定**（写入 docstring）：新脚本产物通过 `--out`/`--output-json` 写到 `--reports-dir`（默认 `out/verification/`）即可被聚合；`collect` 按 schema（非文件名）识别，例如：`python scripts/p058_exq1_overlay.py --output-json out/verification/p058_exq1_overlay.json`、`python scripts/verify_pipeline_streaming.py --mode equivalence --out out/verification/verify_pipeline_streaming.json`、`python scripts/verify_runtime_memory.py --out out/verification/verify_runtime_memory.json`；`p056/p057` 同理写 `out/verification/<tool>.json`。不改脚本默认输出路径。

### 3.5 `tests/test_verify_all.py` 更新与新增（T059-13）

**既有更新（U-3=A 行为变更依据：`TOOLS` 由 4 扩为 9，仅清单扩展；`pass/warn/fail` 与退出码语义不变）**
- 模块加载后取 `TOOLS = _MOD.TOOLS`。
- T390-36：`assert len(summary["tools"]) == 3`；`missing` 改为等于 `[t for t in TOOLS if t not in {"verify_capacity_impact","verify_stat_evidence","verify_portfolio_backtest"}]`，并显式 `assert "contract_gate" in summary["missing"]`；`tools[0].sha8` 断言保持。
- T390-37：`missing` 改为 `[t for t in TOOLS if t not in {"verify_capacity_impact","verify_stat_evidence"}]`；`[item["tool"] for item in summary["tools"]]` 仍为前两项；`--strict` 仍 exit 1。
- T390-38 / T390-41：不改（`collect` 对非 dict 跳过保持）。

**新增用例（T059-13a~e）**
- `test_t059_p058_p056_p057_schema_normalized`：分别写 `{'meta':{'p058':True}, 'baseline':{}, 'reconciliation':{}, 'floor_sensitivity':{}, 'checks':[...]}`、p056/p057 同类最小 payload（文件名任意如 `artifact_a.json`），断言 `collect`/`main` 识别为对应 tool、`n_checks == len(checks)`、全 ok → `status='pass'`、`overall='pass'`；任一 check `ok=False` → 该 tool `fail`、`main` 返回 1。
- `test_t059_streaming_schema_normalized`：equivalence payload（`mode='equivalence', panel={}, config={}, equivalence_pass=True/False`）→ pass/fail；baseline/streaming payload（`gate={'pass':None,'ratio_pass':False}`）→ fail；`ratio_pass=None` → pass。
- `test_t059_runtime_memory_schema_normalized`：`{'meta':{'p047':True},'payload':{},'cases':{'1':{'status':'ok'},'4':{'status':'skipped'}},'gate':{'pass':None}}` → pass；`cases` 含 `status='error'` 或 `gate={'pass':False}` → fail。
- `test_t059_unknown_schema_skipped_and_legacy_priority`：未知 dict（`{'foo':1}`）被跳过；带 `tool='contract_gate'` 的旧 payload 仍按 legacy 识别（即使同时含 `meta` 标志也不被改判）；`meta` 标志但 `checks` 缺失/非 list 的畸形 payload 被跳过。
- `test_t059_tools_registry_guard`：`len(TOOLS) == 9`；前 4 项顺序不变；5 个新工具名齐全且无重复。

---

## 4. 验收测试矩阵（T059-1~14）

| ID | 内容 | 落点 |
|---|---|---|
| T059-1 | 注册表 20 条全绿、唯一、kind/scenario 合法、8 新模块覆盖、`<5 s`（实测记录） | `tests/invariants/test_registry.py` |
| T059-2 | I13 overlay 不变量 | `tests/invariants/overlay.py`（参数化执行） |
| T059-3 | I14 streaming 不变量 | `tests/invariants/streaming.py` |
| T059-4 | I15 pit_mask 不变量 | `tests/invariants/pit_mask.py` |
| T059-5 | I16 alignment 不变量 | `tests/invariants/alignment.py` |
| T059-6 | I17 report 不变量 | `tests/invariants/report.py` |
| T059-7 | I18 tradability_inputs 不变量 | `tests/invariants/tradability_inputs.py` |
| T059-8 | I19 tradability_loader 不变量 | `tests/invariants/tradability_loader.py` |
| T059-9 | I20 execution.shell.alignment 不变量 | `tests/invariants/execution_shell_alignment.py` |
| T059-10 | E2E-1 overlay 闭环 | `tests/integration/test_new_modules_e2e.py` |
| T059-11 | E2E-2 streaming↔批量等价 | 同上 |
| T059-12 | E2E-3 pit_mask+tradability+alignment 联动 | 同上 |
| T059-13 | `verify_all` 双 schema 适配 + T390-36/37 更新 + 新增 5 类用例 | `tests/test_verify_all.py` |
| T059-14 | 守护：不升版本 3.19.0 / 锚点/缓存键不变 / 既有 34 集成例全绿 / `ruff check .` / 全量回归 0 新增失败 | 版本与锚点守卫 + 定向 + 全量 |

---

## 5. 不变式与约束（INV）

| # | 不变式 | 验证方式 |
|---|---|---|
| INV-1 | 注册表 20 条全绿、唯一、kind∈{bound,monotonic,invariant,equivalence}、scenario∈SCENARIOS；8 新模块全覆盖；`<5 s` | `pytest -q tests/invariants` + 计时 |
| INV-2 | 生产默认路径零变更：`backtest/*`、`streaming.py`、`modules/`、`pipelines_v2.py` 等生产文件 `git diff` 为空；版本保持 3.19.0；锚点 `597979DC…`、缓存键 `v2.4.0-cache` 不变 | 文件白名单/版本守卫/锚点检查 |
| INV-3 | `tests/synthetic` 6 场景生成逻辑零变更（`T390-02~06/40` 全绿） | `tests/test_synthetic_panel.py` |
| INV-4 | `tests/integration/` 既有 34 例全绿 + 新增 3 组 E2E 通过；不依赖 `E:\` 与外部包 | 定向收集/执行 |
| INV-5 | `verify_all` 旧 4 工具路径与 summary 字段/退出码语义不变；三族新 schema 归一化正确；未知/畸形跳过；`TOOLS` 9 项 | `tests/test_verify_all.py` |
| INV-6 | `ruff check .` 通过；无新增依赖；全量回归 0 新增失败 | ruff + 全量回归 |

---

## 6. 实施顺序与回退点（Step 5 参考）

1. `tests/invariants/` 8 新文件（I13~I20）+ `tests/invariants/test_registry.py` 同步（先红→绿：更新 12→20 后未注册前预期红）。
2. `tests/integration/test_new_modules_e2e.py` 3 组 E2E。
3. `scripts/verify_all.py` 双 schema 适配 + `tests/test_verify_all.py` 更新/新增。
4. 台账收口（PROGRESS/ PROJECT_STATUS / 四文档）。
- **回退点**：删除 8 新不变量文件 + 还原 `test_registry.py`；删除 E2E 文件；`git checkout` 还原 `verify_all.py` 与 `test_verify_all.py`。零数据迁移、零生产改动。
- **风险应对**：streaming/I18 若单条超 300 ms，按 D4 缩子样本或改用更轻切面并在 IMPLEMENTATION 登记；`verify_all` 归一化若与旧测试冲突，以 D7 口径为准并记录依据。

---

## 7. Step 4 复核记录（2026-12-16，同基座只读复核）

**复核口径**：对照 RESEARCH v1.1 裁决（U-1=C / U-2=B / U-3=A / U-4=A）与仓库源码逐一核对：8 个不变量对应模块的公开签名/字段/返回值（`overlay.py`、`streaming.py`、`pit_mask.py`、`alignment.py`、`report.py`、`tradability_inputs.py`、`tradability_loader.py`、`execution/shell/alignment.py`、`tests/synthetic/panel.py`）、`verify_all.py` 与 `tests/test_verify_all.py` 既有断言、`tests/invariants/test_registry.py` 计数守卫、真实工件 schema（`out/p05{6,7,8}_*.json`、`verify_pipeline_streaming.py`、`verify_runtime_memory.py`）。**结论：PASS_WITH_FIXES（0×P1 / 2×P2 / 4×P3，已全部处置）**。

| # | 级别 | 发现 | 证据 | 处置 |
|---|---|---|---|---|
| R4-1 | P2 | §3.3 E2E-3 误留占位文本 `inputs._next_open?→ 'next_open'`，不可执行 | DESIGN L99 初稿 | 已修正为 `build_aligned_returns(inputs.close, inputs.open_, 'next_open')` + 独立断言公式 |
| R4-2 | P2 | §3.1 I19 示例 `src_cols[[3,1,7,99]]` 越界（`src_cols` 仅 8 列） | `tradability_loader.py` L63-83 `get_indexer` 语义 | 已改为 `pd.Index(list(src_cols[[3,1,7]]) + ['999999'])` 缺失列 |
| R4-3 | P3 | I18 合成 `codes=1..N` 在 `board_of` 下为 `unknown`（规则缺档） | `tradability.py` L106-129 | D3/§3.1 已明确按 `panel.board` 生成 `600xxx/300xxx/688xxx/830xxx` 代码 |
| R4-4 | P3 | I18 `inputs.ref[1:]` 依赖 adj=1 与两位小数 close；无 `prev_close0` 时 `ref[0]=NaN` | `tradability_inputs.py` L286-305 | 断言限定 `[1:]` + atol 1e-9，t=0 不比较 |
| R4-5 | P3 | `test_registry_unique_and_nonempty` 两处 `== 12` 必须同步为 20 | `tests/invariants/test_registry.py` L25-26 | D2/T059-1 已覆盖 |
| R4-6 | P3 | 新 schema 畸形/空 `checks`、legacy `tool` 优先与真实工件 `meta` 标志需明确 | `scripts/verify_all.py` L18-39；三份 `out/*.json` meta；`verify_pipeline_streaming.py` L225-278；`verify_runtime_memory.py` L298-325 | §3.4 已写明识别优先级/跳过条件，T059-13 覆盖负例 |

**已核对通过的关键点**：`build_assumptions(None, alignment)` 产出 5 必需键且在 `ASSUMPTION_KEY_VALUES` 词表内（`report.py` L20-35、L54-88）；`apply_pre_listing_mask` stats 含 `before/after/masked_cells`（`pit_mask.py` L186-212）；`build_aligned_returns`/`compute_overnight_gap` 公式与 `_safe_ratio` 口径（`alignment.py` L80-95、L145-173、L265-278）；`_identity_failed` totals 键集（`execution/shell/alignment.py` L78-96）；`FactorProcessingPipelineV2.fit(..., keep_intermediate=False)` 与 `transform_pipeline_streaming` 用法（`test_p018_streaming.py` L69-141、L239-243）；`verify_all` 既有 summary/退出码语义与 T390-38/41 不受影响（`tests/test_verify_all.py` L64-87）。

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 3 初稿：D1-D8、I13~I20 契约、3 组 E2E、`verify_all` 双 schema 适配、T059-1~14、INV-1~INV-6、实施顺序与回退点 |
| 1.1 | 2026-12-16 | Step 4 复核回填：PASS_WITH_FIXES（0×P1 / 2×P2 / 4×P3，全部处置）；修正 E2E-3 占位文本与 I19 目标列构造；补 D3 代码生成/I18 ref 口径/schema 负例说明；状态 verified |
