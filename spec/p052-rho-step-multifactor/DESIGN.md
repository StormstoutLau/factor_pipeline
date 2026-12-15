# 设计：ρ_step 多因子口径与落盘（P-052）

---
id: p052-rho-step-multifactor-DESIGN
type: design
version: 1.2
status: verified
date: 2026-12-15
depends: [p052-rho-step-multifactor-RESEARCH]
upstream: null
---

> **Feature**：把 ρ_step 从「首因子代表」改为「逐因子计算 + 因子近似等权均值」，保留逐因子明细，并把 ρ_step 落入两个消融 JSON 工件（NaN→null）。
> **基于调研**：[RESEARCH.md](./RESEARCH.md) **v1.2**（F-1~F-13 / D-1~D-6 / S1~S12；U-1=A / U-2=A / U-3=A / U-4=A 已裁决）
> **档位**：T1（Layer-1：`backtest/ablation_runner.py` + `scripts/run_ablation*.py` + `tests/`）
> **版本**：3.18.1 → **3.18.2**（patch）
> **约束**：`rho_step` 步骤键集合与报告列集合不变（异构管型见 D3）；生产 `fit/transform` 数值路径零变更

---

## 1. 目标与非目标

**目标**

1. 多因子消融时，ρ_step 反映**全部有中间数据的因子**，不再只取 `factor_pipelines` 首因子。
2. 主读数与 `_compute_metrics` 的 IC/Sharpe 口径一致：**因子近似等权均值（NaN 感知）**。
3. 保留逐因子明细 `rho_step_by_factor`（加法字段，默认 `None`），使「最坏链」可派生、异常可定位。
4. ρ_step 落入 `notebooks/ablation_results.json` 与 `notebooks/ablation_real_results.json`；**全 payload 递归 NaN→null**，`allow_nan=False` 守门。
5. 版本 patch 3.18.2（11 pin + 4 守卫 + P-051 `TestVersionAnchor`）。
6. **关闭 P-051 遗留 L-1（首因子代表）/ L-3（无 JSON 落盘）**；P-051 DESIGN INV-8 的「无 JSON 落盘入口」表述由本批取代（NaN→null 按 RFC 8259 执行）。

**非目标**

- 不改 `compute_rho_step` 的逐日截面口径（P-051 已定）。
- 不改 `rho_step` 的步骤键集合（同质管型）；不改报告表头/列。
- 不改 `_compute_metrics` 的 IC/Sharpe 聚合口径。
- 不修「`intermediate` 为空时无法判 `pipe_type`」的已知边界（P-051 T051-14 已覆盖语义）。
- 不引入新的第三方依赖。

---

## 2. 关键决策

| # | 决策 | 依据 |
|---|---|---|
| **D1** | 逐因子计算：每个因子使用**自己的** `(pipe_type, data)` 解析 before/after；`before=None → original_data[name]`、`__final__ → pre_hook_data[name]` / `processed_data[name]` 语义不变 | RESEARCH D-1/F-1 |
| **D2** | 聚合：每步取各因子**有限值**的算术均值；无有限值 → `NaN`；与 `_compute_metrics` 近似等权口径一致。各 step 的有效因子子集可能不同（横比须查明细） | RESEARCH F-3/U-1、S7~S12 |
| **D3** | 步骤键集合：同质管型不变（unified 5 / dynamic 6）；**异构管型 = 各因子键集合的并集**（含任一 dynamic 因子即含 `decoupler`）。生产 `fit` 对所有因子用同一 `pipe_type`，异构仅 mock/手工可达（防御性规则） | RESEARCH F-12、P-051 DESIGN §3.1 |
| **D4** | 明细：新增 `AblationResult.rho_step_by_factor: Optional[Dict[str, Dict[str, float]]]`（末尾默认 `None`）；B0 按因子填 `{step: 1.0}`；未知 `pipe_type` 因子记 `{}` 且不参与聚合 | RESEARCH U-2、F-11 |
| **D5** | 报告：表头/列不变；仅当**任一结果 `n_factors > 1`** 时在 §6 表尾追加一行注记（等权均值 + 有效因子数见明细） | RESEARCH F-6/U-2、S11/S12 |
| **D6** | 落盘：新增 `to_json_safe()`（递归 NaN/Inf → `None`）与 `build_rho_step_payload()`；两个脚本对**整份 summary** 清洗后 `json.dump(..., allow_nan=False)` | RESEARCH F-7/F-8/D-6、U-3 |

---

## 3. 接口与数据契约

### 3.1 计算流程（D1/D3）

`_collect_rho_steps` 签名与返回值：

```python
def _collect_rho_steps(
    self,
    pipeline: Any,
    original_data: Dict[str, pd.DataFrame],
    processed_data: Dict[str, pd.DataFrame],
    pre_hook_data: Optional[Dict[str, pd.DataFrame]] = None,
) -> Tuple[Dict[str, float], Dict[str, Dict[str, float]]]:
    """返回 (聚合 rho_step, 逐因子明细)。"""
```

1. 收集 `intermediate: name -> (pipe_type, data)`（现状保留；`data` 为该因子**自身**的中间字典）。
2. 对每个因子 `name`：
   - `pipe_type` 无映射（未知）→ 明细 `{}`，不参与聚合；
   - 否则用**该因子自身**的 `data` 解析 before/after：`None → original_data[name]`、`'__final__' → pre_hook_data[name]`（无则 `processed_data[name]`）、元组键优先命中、其余 `data[key]`；逐 step 计算 ρ；缺失/异常 → 该因子该 step `NaN`。
3. 聚合：对每个 step，取各因子有限值的 `float(np.mean(...))`；无有限值 → `NaN`。

**键集合**：`steps = L1_MODULES ∪ {decoupler | 任一因子为 dynamic}`；未知类型因子不扩键。`intermediate` 为空 → 5 键全 NaN + 明细 `{}`（与 P-051 T051-14 一致）。

### 3.2 聚合规则（D2）

- 仅对**有限值**求均值（`np.isfinite`）；`NaN` 视为「该因子该步不可测」并跳过。
- 全因子对该 step 不可测 → `NaN`（不伪 1.0）。
- **因子被 `transform` 跳过（不在 `processed_data`）**：仅 `__final__` 取数步（如 dynamic / mixed 的 `scaler`）为 `NaN`；static 的 `imputer`（`before=None` → 原始面板）、`scaler`（`transform → standardize`）及 `winsorizer/neutralizer` 均取中间数据，**照常计算**——明细仍收录该因子（Step 10 订正：原文误把 static `imputer` 列为 NaN）。
- 恒等（模块关闭）读 `1.0`，属有效测量，参与均值。
- 各 step 的有效因子数可能不同（D2），报告注记提示查明细。

### 3.3 明细字段（D4）

```python
@dataclass
class AblationResult:
    ...
    runtime_sec: float
    rho_step_by_factor: Optional[Dict[str, Dict[str, float]]] = None
```

- 结构：`factor_name -> {step: float}`；**明细键集合 = 中间数据可采集的因子**（与 `processed_data` 是否含该因子无关，见 §3.2）。
- 两种「不可测」表示需区分：
  - `{}`：`pipe_type` 未知（无法映射）；
  - 键存在但逐 step `NaN`：类型已知，但中间数据为空（`keep_intermediate=False` / 采集异常）。
- 消费口径统一为 `detail.get(name, {}).get(step, float('nan'))`；有效因子数由 `np.isfinite` 计数派生。
- B0：`{name: {step: 1.0 for step in L1_MODULES} for name in factor_data}`。
- `rho_step` 仍为 `Dict[str, float]`（键 = 步骤），既有消费方零改动。

### 3.4 调用链接线（D1/D4）

- `_run_pipeline` 返回 4 元组 `(processed_data, rho_step, rho_step_by_factor, ortho_diagnostics)`；B1/B2/B3 分支同步解包。
- `run_single` 的 B0 分支直接构造 `rho_step`（5×1.0）与 `rho_step_by_factor`（全因子×5×1.0）。
- `AblationResult` 构造补 `rho_step_by_factor=...`（全部关键字参数，F-11）。
- **测试/替身调用点**（返回值变更）：
  - `_collect_rho_steps`：`test_ablation_runner.py` 2 处、`test_ablation_decoupler_arm.py` 2 处、`test_p051_rho_step_integrity.py` 2 处 → 二元组解包；
  - `_run_pipeline`：`tests/test_backtest/test_ablation_runner.py` 的 `_capture_pipeline_configs` stub **必须返回 4 元组**（`rho_step_by_factor` 给 `None`），否则 10 个用例解包失败；`test_run_pipeline_injects_mode` / `test_task1_l2_routing_fix` 不解包返回值，无需改。

### 3.5 报告（D5）

- 列与表头不变（`L1_MODULES` [+ `decoupler`]）。
- 若 `any(r.n_factors > 1 for r in results)`，在 §6 ρ 表尾（若有 `decoupler` 注记，则其后）追加：
  `> 注: 多因子 ρ_step 为因子近似等权均值（跳过不可测因子；有效因子数见逐因子明细）；明细见 `rho_step_by_factor` / JSON 工件，最坏链可由明细取 min。`
- 单因子报告不新增注记行；既有 `decoupler` 注记属今日行为，不属本批新增。

### 3.6 JSON 落盘（D6）

新增两个模块级纯函数（`backtest/ablation_runner.py`，可单测）：

```python
def to_json_safe(obj: Any) -> Any:
    """递归把 NaN/±Inf/np 标量转为 JSON 安全值（非有限浮点 → None）。"""

def build_rho_step_payload(results: List[AblationResult]) -> Dict[str, Dict[str, Any]]:
    """config_name -> {"rho_step": {...}, "rho_step_by_factor": {...}|None}（已 to_json_safe）。"""
```

- `to_json_safe` 覆盖：`dict`（键统一 `str(k)`）/ `list` / `tuple`（转 list）/ `float` / `int` / `bool` / `str` / `None` / `np.floating` / `np.integer` / `np.bool_` / `np.str_`；未识别类型按 `str(obj)` 兜底（debug 日志）；非有限浮点（`nan/±inf`）→ `None`。
- `build_rho_step_payload` 以 `config.name` 为键；同批结果名唯一（B0~B3 / L1_* / L2_*），重复则后者覆盖（已知识别边界）。
- `scripts/run_ablation.py`：`ablation_summary` 增 `"rho_step_by_config": build_rho_step_payload(list(results['baselines']) + list(results['l1_results']))`；**整份 summary** 先过 `to_json_safe`，再 `json.dump(..., allow_nan=False)`。
- `scripts/run_ablation_real.py`：同一 helper（`baselines + l1_results`；该脚本无 `l2_results`）；**整份 summary** 同样先 `to_json_safe` 再 `allow_nan=False`（`b3_baseline` 虽已过滤 NaN，其余键仍需清洗）。
- 既有键（合成脚本 `b3_baseline` / `l1_contributions`；真实脚本 `data_info` / `b3_baseline` / `l1_contributions` / `l1_n_significant` / `l2_n_comparisons`）**键名逐字保留**；新增键为加法。
- 值域变化：既有键中的 NaN 由 `NaN` 字面量变为 `null`（回读 `None`）；两份当前工件实测无 NaN，属潜在行为变化（R-3）。
- NaN → `null`（RFC 8259）；`json.loads` 回读为 `None`。

---

## 4. 不变式（INV）

| # | 判据 |
|---|---|
| INV-1 | 同质管型步骤键集合不变：unified/B0 = 5 键；dynamic = 6 键；异构 = 并集（含任一 dynamic 即 6 键）。异构仅 mock/手工可达 |
| INV-2 | B0：`rho_step` 5×1.0；`rho_step_by_factor` 覆盖全部输入因子且每步 1.0 |
| INV-3 | 对每个 step：`rho_step[step]` 等于明细有限值的 `float(np.mean(...))`（`pytest.approx(abs=1e-12)`）；无有限值 → `np.isnan`；不得以 1.0/0.0 冒充 |
| INV-4 | 明细键集合 = 中间数据可采集的因子；未知 `pipe_type` 因子记 `{}` 且不参与聚合；不得静默计入 1.0 |
| INV-5 | 报告表头/列集合不变；单因子不新增注记行；多因子仅加一行注记（不改列） |
| INV-6 | JSON 工件不含 `NaN`/`Infinity` 字面量；`allow_nan=False` 可成功落盘；NaN → `null` | 脚本输出层（两脚本整份 `to_json_safe`）+ 合成工件重跑验证；真实工件因数据 pickle 与 pandas 不兼容未重跑，既有 6 处 NaN 登记 L-6 |
| INV-7 | 生产 `fit/transform` 数值路径与缓存键零影响；`rho_step` 仍不进入生产 |
| INV-8 | 版本 3.18.2：11 pin + 4 守卫 + P-051 `TestVersionAnchor`（7 断言）一致 |

---

## 5. 用例（T052）

| ID | 用例 | 断言 |
|---|---|---|
| T052-1 | 多因子等权均值 | 2 因子（ρ=−1 与 ρ=1）→ 聚合 `approx(0)`；明细两项正确 |
| T052-2 | NaN 感知 | 因子 A 的 imputer 可测、因子 B 缺键 → 聚合 `approx(A 值)`（非 NaN） |
| T052-3 | 全无效 → NaN | 所有因子缺该 step 键 → `np.isnan` |
| T052-4 | 异构管型（mock） | static + dynamic → 键 = 5+decoupler；decoupler 仅 dynamic 因子贡献；winsorizer 仅 static 贡献（`approx`） |
| T052-5 | 未知 pipe_type | 该因子明细 `{}` 且不影响其他因子聚合 |
| T052-6 | B0 明细 | `run_single(B0)`：5 键全 1.0；明细覆盖全部因子 × 5 步 × 1.0 |
| T052-7 | 单因子回归 | 明细 1 项且与 `rho_step` 逐键 `approx` 相等 |
| T052-8 | 报告 | 多因子 → 注记存在、表头/列不变；单因子 → 无注记 |
| T052-9 | `to_json_safe` | NaN/±Inf/np 标量 → `None`；嵌套 dict/list/tuple；键 `str` 化；`json.dumps(..., allow_nan=False)` 成功且回读 `null→None` |
| T052-10 | `build_rho_step_payload` | 配置名 → rho + 明细；无明细 → `None`；产物 JSON 安全 |
| T052-11 | 版本守卫 | 3.18.2：11 pin + 4 守卫 + P-051 `TestVersionAnchor`（7 断言）+ CHANGELOG 顺序 |
| T052-12 | 旧测试迁移 | `TestRhoStep` / `test_p051_rho_step_integrity.py` / `test_ablation_decoupler_arm.py` 解包更新；`_capture_pipeline_configs` stub 返回 4 元组；全部旧用例绿 |
| T052-13 | 多因子正交化 | 2 因子 + hooks + pre_hook（一因子秩反转、一因子恒等）→ `orthogonalizer ≈ 0`（−1 与 1 的均值）；无 hook → 1.0 |
| T052-14 | `transform` 跳过因子 | static 因子：`imputer`/`scaler`/`winsorizer` 按原始面板与中间数据仍可测；dynamic 因子被跳过：`__final__` 步（`scaler`）为 NaN、`imputer`/`decoupler` 仍可测；明细含该因子 |

---

## 6. 版本与文档

- 3.18.1 → **3.18.2**：`pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / `README.md` / `CHANGELOG.md` / `tests/test_fix3_version_unification.py` / `tests/test_backtest/verify_fix3_manual.py` / `tests/test_p042a~d` / `tests/test_p051_rho_step_integrity.py::TestVersionAnchor`。
- `CHANGELOG.md` 新增 v3.18.2 段；`README.md` 版本块补一行。
- 台账：`docs/PROGRESS.md` P-052 行、`docs/PROJECT_STATUS.md` §1 路线图（v3.18.2 行 + 当前指针）。
- 不改缓存键（`v2.4.0-cache`）、不改 `CODE_VERSION`。

---

## 7. 回退

- 代码：`git checkout -- backtest/ablation_runner.py scripts/run_ablation.py scripts/run_ablation_real.py tests/test_backtest/test_ablation_runner.py tests/test_backtest/test_ablation_decoupler_arm.py tests/test_p051_rho_step_integrity.py notebooks/ablation_results.json notebooks/ablation_real_results.json`；删除 `tests/test_p052_rho_step_multifactor.py`。
- 版本锚点 3.18.2 → 3.18.1（11 pin + 4 守卫 + P-051 版本测试）；`README` / `CHANGELOG` 段删除；`docs/PROGRESS.md` / `PROJECT_STATUS.md` 登记回退。
- 无数据迁移、无缓存失效。

---

## 8. 风险与局限

| # | 风险 | 处置 |
|---|---|---|
| R-1 | 多因子读数变化（首因子 → 均值） | CHANGELOG/报告注记明示口径；单因子读数不变 |
| R-2 | 异构管型键集合扩为并集 | 生产 `fit` 单管型，异构仅 mock；规则为防御性并集，报告列本就条件追加 |
| R-3 | JSON 既有键的 NaN 由 `NaN` 字面量变 `null`（None），消费方可能未容忍 | 仓库现状：合成工件无 NaN（重跑后仅新增 `rho_step_by_config`，指标因旧工件为 2026-07 v3.1.0 而刷新）；真实工件现有 **6 处 `"p_value_hac": NaN`**（L28/38/48/58/68/78），因 `UTR_turnover.pkl` 与当前 pandas 不兼容**未能重跑**，登记 L-6；CHANGELOG 披露；`run_ablation_real.py` 对比打印加 None 守卫；`notebooks/demo_v3_1_0.py` 属潜在消费方，登记为已知项 |
| R-4 | `_collect_rho_steps` 返回值改为二元组 / `_run_pipeline` 改四元组 | 私有调用点 + stub 全部列明（§3.4），T052-12 守护 |
| R-5 | 明细字段使结果对象变大 | 每因子 5~6 个 float，`O(n_factors)`，可忽略 |
| R-6 | 各 step 的有效因子子集不同，横比易误读 | 报告注记 + 明细可查有效因子数 |

---

## 9. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | Step 3-4 初稿：D1-D6、INV-1~8、T052-1~12；U-1~U-4 按用户裁决落定 |
| 1.1 | 2026-12-15 | **Step 4 独立只读复核 PASS_WITH_FIXES（1×P1 / 6×P2 / 8×P3）处置**：P1 补 `_capture_pipeline_configs` stub 4 元组；真实脚本补整份 summary 清洗；修正 transform 跳过语义与两种「不可测」表示；INV-3 加 approx；T052-11 版本锚点改为 11 pin + 4 守卫 + P-051；新增 T052-13（多因子正交化）/ T052-14（transform 跳过）；明确异构仅 mock、既有键 NaN→null 风险与消费方；回退补两个 tracked JSON |
| 1.2 | 2026-12-15 | **Step 10 独立只读审计 PASS_WITH_FIXES（0×P1 / 1×P2 / 5×P3）处置**：P2-1 合成工件重跑（`rho_step_by_config` 已落盘），真实工件因 `UTR_turnover.pkl` 与当前 pandas 不兼容未重跑并登记 L-6；P3-1 订正「工件无 NaN」表述（真实工件 6 处 `p_value_hac=NaN`）；P3-3 订正 §3.2 / T052-14 的 static `imputer` 语义（实际可测）并补 dynamic `__final__` 分支；INV-6 限定为「脚本输出 + 可重跑工件」；R-3 与 §8 同步 |
