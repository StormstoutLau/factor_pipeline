# 实施：ρ_step 多因子口径与落盘（P-052）

---
id: p052-rho-step-multifactor-IMPLEMENTATION
type: implementation
version: 1.1
status: verified
date: 2026-12-15
depends: [p052-rho-step-multifactor-DESIGN]
upstream: null
---

> **基于设计**：[DESIGN.md](./DESIGN.md) **v1.2**（Step 10 审计处置后：static `imputer` 语义订正 / INV-6 口径限定 / 工件落盘状态）；Step 4 复核 PASS_WITH_FIXES 1×P1/6×P2/8×P3 已处置
> **档位**：T1；**版本**：3.18.1 → 3.18.2（patch）
> **落地文件**：`backtest/ablation_runner.py`、`scripts/run_ablation.py`、`scripts/run_ablation_real.py`、3 个测试文件解包更新、新增 `tests/test_p052_rho_step_multifactor.py`、版本锚点 11 + 4 守卫 + P-051 版本测试

---

## 1. 落点

| # | 文件 | 位置 | 改动 |
|---|---|---|---|
| I-1 | `backtest/ablation_runner.py` | `AblationRunner._collect_rho_steps`（L818-L913） | 逐因子计算 + 聚合 + 明细；返回二元组 |
| I-2 | 同上 | `AblationRunner._run_pipeline`（L650-L731） | 返回 4 元组（补 `rho_step_by_factor`） |
| I-3 | 同上 | `AblationRunner.run_single` B0/B1/B2/B3（L564-L648） | B0 构造明细；三处解包 4 元组；`AblationResult` 补字段 |
| I-4 | 同上 | `AblationResult` 末尾（L410） | 末尾追加 `rho_step_by_factor: Optional[Dict[str, Dict[str, float]]] = None` |
| I-5 | 同上 | 模块级 `to_json_safe` / `build_rho_step_payload`（L437-L470） | 新增两个纯函数 |
| I-6 | 同上 | `AblationRunner.generate_report` §6 注记（L1770-L1777） | 多因子注记行（不改列/表头） |
| I-7 | `scripts/run_ablation.py` | L125-L134 | `rho_step_by_config` + 整份 `to_json_safe` + `allow_nan=False` |
| I-8 | `scripts/run_ablation_real.py` | L249-L264、L288-L296 | 同上 + 对比打印 None 守卫 |
| I-9 | 测试 | 见 §3 | 新增 T052-1~14；旧调用点解包/stub 迁移 |
| I-10 | 版本 | 11 pin + 4 守卫 + P-051 版本测试 | 3.18.1 → 3.18.2；CHANGELOG/README 段 |

---

## 2. 代码骨架

### 2.1 `_collect_rho_steps`（I-1）

```python
def _collect_rho_steps(
    self,
    pipeline: Any,
    original_data: Dict[str, pd.DataFrame],
    processed_data: Dict[str, pd.DataFrame],
    pre_hook_data: Optional[Dict[str, pd.DataFrame]] = None,
) -> Tuple[Dict[str, float], Dict[str, Dict[str, float]]]:
    nan = float('nan')
    intermediate: Dict[str, Tuple[str, Dict[str, pd.DataFrame]]] = {}
    if hasattr(pipeline, 'factor_pipelines'):
        for name, pipes in pipeline.factor_pipelines.items():
            for pipe_type, pipe in pipes.items():
                if hasattr(pipe, 'get_intermediate_data'):
                    try:
                        data = pipe.get_intermediate_data()
                    except Exception as e:
                        logger.warning("rho_step 中间数据采集失败 %s: %s", name, e)
                        data = {}
                    intermediate[name] = (pipe_type, data)
                    break

    steps = list(self.L1_MODULES)
    if any(pt == 'dynamic' for pt, _ in intermediate.values()):
        steps += list(self.DYNAMIC_L1_MODULES)

    detail: Dict[str, Dict[str, float]] = {}
    per_step: Dict[str, List[float]] = {step: [] for step in steps}

    def _resolve(key: Any, name: str, data: Dict[str, pd.DataFrame]):
        if key is None:
            return original_data.get(name)
        if key == '__final__':
            src = pre_hook_data if pre_hook_data is not None else processed_data
            return src.get(name)
        if isinstance(key, tuple):
            for candidate in key:
                if candidate in data:
                    return data[candidate]
            return None
        return data.get(key)

    for name, (pipe_type, data) in intermediate.items():
        key_map = self.RHO_INTERMEDIATE_KEYS.get(pipe_type)
        if key_map is None:
            detail[name] = {}
            continue
        factor_rho: Dict[str, float] = {}
        for step in steps:
            rho = nan
            if step == 'orthogonalizer':
                hooks = getattr(pipeline, 'post_transform_hooks', None) or []
                if not hooks:
                    rho = 1.0
                else:
                    before = None if pre_hook_data is None else pre_hook_data.get(name)
                    after = processed_data.get(name)
                    if before is not None and after is not None:
                        try:
                            rho = compute_rho_step(before, after)
                        except Exception as e:
                            logger.warning("rho_step orthogonalizer 计算失败 %s: %s", name, e)
            else:
                spec = key_map.get(step)
                if spec is not None:
                    before = _resolve(spec[0], name, data)
                    after = _resolve(spec[1], name, data)
                    if before is not None and after is not None:
                        try:
                            rho = compute_rho_step(before, after)
                        except Exception as e:
                            logger.warning("rho_step %s/%s 计算失败: %s", name, step, e)
            factor_rho[step] = rho
            if np.isfinite(rho):
                per_step[step].append(rho)
        detail[name] = factor_rho

    rho_step = {
        step: (float(np.mean(vals)) if vals else nan)
        for step, vals in per_step.items()
    }
    return rho_step, detail
```

- 未知 `pipe_type` → `detail[name] = {}`，不参与聚合。
- `decoupler` 对非 dynamic 因子：`key_map.get('decoupler') is None` → `NaN`。
- `intermediate` 为空 → `steps = L1_MODULES`、`detail = {}`、5 键 NaN。

### 2.2 `_run_pipeline` / `run_single`（I-2/I-3）

```python
return processed_data, rho_step, rho_step_by_factor, ortho_diagnostics
```

- B0：
```python
rho_step = {step: 1.0 for step in self.L1_MODULES}
rho_step_by_factor = {
    name: {step: 1.0 for step in self.L1_MODULES} for name in factor_data
}
```
- B1/B2/B3：`processed_data, rho_step, rho_step_by_factor, ortho_diagnostics = self._run_pipeline(...)`
- `AblationResult(..., rho_step_by_factor=rho_step_by_factor)`

### 2.3 `to_json_safe` / `build_rho_step_payload`（I-5）

```python
def to_json_safe(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_json_safe(v) for v in obj]
    if obj is None or isinstance(obj, str):
        return obj
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        val = float(obj)
        return val if np.isfinite(val) else None
    if isinstance(obj, int):
        return obj
    if isinstance(obj, np.ndarray):
        return [to_json_safe(v) for v in obj.tolist()]
    return str(obj)


def build_rho_step_payload(results: List[AblationResult]) -> Dict[str, Dict[str, Any]]:
    return {
        r.config.name: {
            'rho_step': to_json_safe(r.rho_step),
            'rho_step_by_factor': to_json_safe(r.rho_step_by_factor),
        }
        for r in results
    }
```

### 2.4 报告注记（I-6）

在 §6 表与既有 `decoupler` 注记之后：

```python
if any(r.n_factors > 1 for r in results):
    lines.append(
        "> 注: 多因子 ρ_step 为因子近似等权均值（跳过不可测因子；"
        "有效因子数见逐因子明细）；明细见 `rho_step_by_factor` / JSON 工件，"
        "最坏链可由明细取 min。"
    )
    lines.append("")
```

### 2.5 脚本（I-7/I-8）

`scripts/run_ablation.py`：

```python
from factor_pipeline.backtest.ablation_runner import (
    AblationRunner, build_rho_step_payload, to_json_safe,
)
...
ablation_summary = {
    'b3_baseline': {...},
    'l1_contributions': [...],
    'rho_step_by_config': build_rho_step_payload(
        list(results['baselines']) + list(results['l1_results'])),
}
with open(path, 'w') as f:
    json.dump(to_json_safe(ablation_summary), f, indent=2, ensure_ascii=False,
              allow_nan=False)
```

`scripts/run_ablation_real.py`：同样加 `'rho_step_by_config'`，dump 前 `to_json_safe` + `allow_nan=False`；对比打印：

```python
syn_di = s.get('delta_ic', 0)
syn_p = s.get('p_hac', 1)
syn_di = 0.0 if syn_di is None else syn_di
syn_p = 1.0 if syn_p is None else syn_p
```

---

## 3. 测试计划（TDD）

**红阶段预期（改动前）**：

- 新增 `tests/test_p052_rho_step_multifactor.py`：T052-1/2/4/5/8/9/10/13/14 红（现行只取首因子 / 无明细 / 无 helper / 无注记）；T052-6/7 部分红（无明细字段）。
- 旧调用点：`_collect_rho_steps` 二元组与 `_run_pipeline` 四元组未改前，相关用例红（解包错误）。

**绿阶段**：T052-1~14 全绿；`test_ablation_runner.py`、`test_ablation_decoupler_arm.py`、`test_p051_rho_step_integrity.py`、`tests/unit/test_task1_l2_routing_fix.py` 全绿；定向回归 + 全量回归 0 新增失败。

**旧调用点迁移清单（I-9）**：

| 文件 | 位置 | 改动 |
|---|---|---|
| `tests/test_backtest/test_ablation_runner.py` | L723、L750 | `rho_step, _ = runner._collect_rho_steps(...)` |
| 同上 | L1046-L1057 `_capture_pipeline_configs` | stub 返回 `(processed, rho_step, None, ortho_diag)` |
| `tests/test_backtest/test_ablation_decoupler_arm.py` | L279、L305 | 二元组解包 |
| `tests/test_p051_rho_step_integrity.py` | L71 helper、L436 | 二元组解包（helper 可返回聚合） |
| `tests/unit/test_task1_l2_routing_fix.py` | L57 | 不解包，无需改 |

**读数登记**：新增 `TestP052EndToEnd`：2 因子 B3 的聚合值与明细逐键校验（`rho == mean(detail finite)`）。

---

## 4. 版本与文档

- 3.18.1 → **3.18.2**（11 pin + 4 守卫 + `tests/test_p051_rho_step_integrity.py::TestVersionAnchor`）。
- `CHANGELOG.md` 新增 v3.18.2 段（多因子等权均值 + 明细字段 + JSON NaN→null；生产零变更）；`README.md` 版本块补一行。
- `docs/PROGRESS.md` P-052 行、`docs/PROJECT_STATUS.md` §1 路线图同批回填。

---

## 5. 回退

见 DESIGN §7：代码 3 文件 + 3 个测试文件 + 新增测试删除 + 两个 tracked JSON 复原 + 版本锚点 12 文件回退。

---

## 6. 未决/遗留

| # | 项 | 处置 |
|---|---|---|
| L-1 | 异构管型生产不可达（`fit` 单管型） | 规则保留（防御性并集），T052-4 手工验证 |
| L-2 | `intermediate` 为空时无法判 `pipe_type` | 维持 5 键 NaN（P-051 T051-14 语义） |
| L-3 | 既有键 NaN→null 的潜在消费方（`notebooks/demo_v3_1_0.py`） | 本批不改；CHANGELOG 披露，必要时另立批次 |
| L-4 | mixed 管型仅手工可达 | 映射保留（P-051 L-2） |
| L-5 | `build_rho_step_payload` 以 `config.name` 为键，同名后者覆盖 | 同批配置名唯一（B0~B3 / L1_* / L2_*），已知识别边界 |
| L-6 | 真实工件 `notebooks/ablation_real_results.json` 未重跑：`pd.read_pickle('UTR_turnover.pkl')` 触发 `StringDtype.__init__() takes from 1 to 2 positional arguments but 3 were given`（data pickle 由更新版 pandas 写出，与当前 pandas 不兼容） | 既有 6 处 `"p_value_hac": NaN` 原样保留；待兼容环境重跑后按 `to_json_safe` 转 `null`；INV-6 验证口径限定为「脚本输出 + 可重跑工件」 |
| L-7 | 合成工件 `notebooks/ablation_results.json` 重跑刷新了旧指标（旧工件为 2026-07 v3.1.0：`ic_mean` −0.00760→−0.00424，`L1_scaler_off` ΔIC 0.00214→0.0） | 非 P-052 引起（ρ_step 不参与 IC/Sharpe）；重跑目的为落 `rho_step_by_config`，CHANGELOG/CHECKLIST 已披露 |
