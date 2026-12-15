# 实施：ρ_step 数据完整性（U-14，P-051）

---
id: p051-rho-step-integrity-IMPLEMENTATION
type: implementation
version: 1.1
status: draft
date: 2026-12-15
depends: [p051-rho-step-integrity-DESIGN]
upstream: null
---

> **基于设计**：[DESIGN.md](./DESIGN.md) **v1.2**（Step 4 复核 PASS_WITH_FIXES 0×P1/4×P2/4×P3 已处置；Step 9 实测后 INV-3 修订）
> **档位**：T1；**版本**：3.18.0 → 3.18.1（patch）
> **落地文件**：`backtest/ablation_runner.py`、`tests/test_backtest/test_ablation_runner.py`、新增 `tests/test_p051_rho_step_integrity.py`、版本锚点 11 处 + 4 守卫

---

## 1. 落点

| # | 文件 | 位置 | 改动 |
|---|---|---|---|
| I-1 | `backtest/ablation_runner.py` | `compute_rho_step` L306-L338 | 轴向改逐日截面；无有效日 → NaN |
| I-2 | 同上 | 类常量（`L1_MODULES` 附近） | 新增 `RHO_INTERMEDIATE_KEYS` 三型映射表 |
| I-3 | 同上 | `_collect_rho_steps` L724-L790 | 重写：pipe_type 选映射；全部回落改 NaN；`decoupler` 按 pipe_type 追加；新增 `pre_hook_data` 可选参数 |
| I-4 | 同上 | `_run_pipeline` L624-L637 | hooks 非空时反事实重跑取 `pre_hook_data`，传入 I-3 |
| I-5 | `tests/test_backtest/test_ablation_runner.py` | `TestRhoStep` L505-L566 | 数据改 `dates × stocks`；z-score 改行内；打乱/部分重排改按行 |
| I-6 | 同上 | P1-8 用例 L706-L760 | 改为真实 static 键 + `pre_hook_data`；新增无 hook → 1.0 |
| I-7 | 新增 `tests/test_p051_rho_step_integrity.py` | — | T051-1~15 |
| I-8 | 版本 | 11 pin + 4 守卫 | 3.18.0 → 3.18.1；CHANGELOG/README 段 |

---

## 2. 代码骨架

### 2.1 `compute_rho_step`（I-1）

```python
def compute_rho_step(factor_before: pd.DataFrame, factor_after: pd.DataFrame) -> float:
    """逐日截面（行）Spearman 秩相关，再对有效日期取均值；无有效日期 → NaN。"""
    common = factor_before.index.intersection(factor_after.index)
    cols = factor_before.columns.intersection(factor_after.columns)
    fb = factor_before.loc[common, cols]
    fa = factor_after.loc[common, cols]
    rhos = []
    for dt in fb.index:
        b = fb.loc[dt].dropna()
        if b.empty:
            continue
        a = fa.loc[dt].reindex(b.index).dropna()
        idx = b.index.intersection(a.index)
        if len(idx) < 3:
            continue
        rho, _ = spearmanr(b.loc[idx].to_numpy(), a.loc[idx].to_numpy())
        if not np.isnan(rho):
            rhos.append(rho)
    return float(np.mean(rhos)) if rhos else float('nan')
```

### 2.2 映射表（I-2）

```python
RHO_INTERMEDIATE_KEYS = {
    'static': {
        'imputer': (None, 'imputer'),
        'winsorizer': ('imputer', 'outlier'),
        'neutralizer': ('outlier', 'neutralize'),
        'scaler': (('garch_whiten', 'transform'), 'standardize'),
    },
    'dynamic': {
        'imputer': (None, 'imputation'),
        'winsorizer': None,
        'neutralizer': None,
        'scaler': ('decoupling', '__final__'),
        'decoupler': ('imputation', 'decoupling'),
    },
    'mixed': {
        'imputer': (None, 'imputation'),
        'winsorizer': ('imputation', 'outlier'),
        'neutralizer': ('outlier', 'neutralize'),
        'scaler': ('transform', '__final__'),
    },
}
```
- `None` = 该模块在该管线不可测（NaN）。
- before 为元组时按顺序取首个存在的键（`garch_whiten` 优先）。
- `__final__` = `pre_hook_data[factor]`（hooks 非空）否则 `processed_data[factor]`。

### 2.3 `_collect_rho_steps`（I-3）

```python
def _collect_rho_steps(self, pipeline, original_data, processed_data,
                       pre_hook_data=None) -> Dict[str, float]:
    nan = float('nan')
    intermediate = {}          # name -> (pipe_type, dict)
    if hasattr(pipeline, 'factor_pipelines'):
        for name, pipes in pipeline.factor_pipelines.items():
            for pipe_type, pipe in pipes.items():
                if hasattr(pipe, 'get_intermediate_data'):
                    try:
                        intermediate[name] = (pipe_type, pipe.get_intermediate_data())
                    except Exception as e:                     # L739-L743
                        logger.warning("rho_step 中间数据采集失败 %s: %s", name, e)
                        intermediate[name] = (pipe_type, {})
                    break
    if not intermediate:
        return {**{s: nan for s in self.L1_MODULES}}

    first_name, (pipe_type, data) = next(iter(intermediate.items()))
    key_map = self.RHO_INTERMEDIATE_KEYS.get(pipe_type)
    steps = list(self.L1_MODULES)
    if pipe_type == 'dynamic':
        steps += list(self.DYNAMIC_L1_MODULES)   # decoupler 键始终保留

    def _resolve(key):
        if key is None:
            return original_data.get(first_name)
        if key == '__final__':
            src = pre_hook_data if pre_hook_data is not None else processed_data
            return src.get(first_name)
        if isinstance(key, tuple):
            for k in key:
                if k in data:
                    return data[k]
            return None
        return data.get(key)

    rho_step = {}
    for step in steps:
        if step == 'orthogonalizer':
            hooks = getattr(pipeline, 'post_transform_hooks', None) or []
            if not hooks:
                rho_step[step] = 1.0
            elif pre_hook_data is not None and first_name in pre_hook_data:
                try:
                    rho_step[step] = compute_rho_step(
                        pre_hook_data[first_name], processed_data[first_name])
                except Exception as e:
                    logger.warning("rho_step orthogonalizer 计算失败: %s", e)
                    rho_step[step] = nan
            else:
                rho_step[step] = nan
            continue
        spec = (key_map or {}).get(step)
        if spec is None:
            rho_step[step] = nan
            continue
        before, after = _resolve(spec[0]), _resolve(spec[1])
        if before is None or after is None:
            rho_step[step] = nan
            continue
        try:
            rho_step[step] = compute_rho_step(before, after)
        except Exception as e:
            logger.warning("rho_step %s 计算失败: %s", step, e)
            rho_step[step] = nan
    return rho_step
```
- `key_map` 为 `None`（未知 pipe_type）→ 全部 NaN（含 orthogonalizer 走 hooks 分支，保持 §3.4）。
- B0 分支（`run_single` L516）不变。

### 2.4 `_run_pipeline` 反事实（I-4）

```python
processed_data = pipeline.transform(factor_data)

pre_hook_data = None
hooks = getattr(pipeline, 'post_transform_hooks', None) or []
if hooks:
    pipeline.post_transform_hooks = []
    try:
        pre_hook_data = pipeline.transform(factor_data)
    except Exception as e:
        logger.warning("正交化反事实重跑失败，orthogonalizer ρ_step 记 NaN: %s", e)
    finally:
        pipeline.post_transform_hooks = hooks

rho_step = self._collect_rho_steps(
    pipeline, factor_data, processed_data, pre_hook_data=pre_hook_data)
```

---

## 3. 测试计划（TDD）

**红阶段预期**（改动前）：

- 新增 `tests/test_p051_rho_step_integrity.py`：除「B0 恒 1.0」「无 hook → 1.0」少数守护型，其余 13 例红。
- `TestRhoStep` 迁移后：`test_monotonic_transform_rho_one` 在旧实现（按列）下红；其余部分红。

**绿阶段**：全部 T051-1~16 绿；`test_ablation_runner.py` 全绿；定向回归（消融相关 3 文件 + 版本守卫）。

**实测反馈（v1.1）**：T051-12 端到端实测为「4 键 1.0 + neutralizer 0.921」，与 v1.1 设计「≥3 个 <1」冲突。核查确认 `imputer/winsorizer/scaler` 均为截面**单调**算子，1.0 是真实读数而非回落；DESIGN 升 v1.2（§3.6 + INV-3 修订），T051-12 断言改为「5 键非 NaN + neutralizer<1」，映射正确性由 T051-5/8/9 的秩反转用例保证。

**读数登记**：改动前后各跑一次 `run_single(B3)`（合成面板 24×20）记录 5 键读数，落 CHECKLIST §5。

---

## 4. 版本与文档

- `pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / `README.md` / `CHANGELOG.md` / `tests/test_fix3_version_unification.py` / `tests/test_backtest/verify_fix3_manual.py` / `tests/test_p042a_types_config_cleanup.py` / `tests/test_p042b_ci_adapters.py` / `tests/test_p042c_static_gate_tightening.py` / `tests/test_p042d_ruff_wide_rules.py` → **3.18.1**。
- CHANGELOG v3.18.1：诊断口径变更（键映射、逐日截面、NaN 契约、正交化反事实）；生产路径零变更。
- README 版本块补一行。

---

## 5. 回退

见 DESIGN §7（代码 2 文件 + 新增测试删除 + 11 pin/4 守卫回退）；无数据迁移。

---

## 6. 未决/遗留

| # | 项 | 处置 |
|---|---|---|
| L-1 | 首因子代表多因子（U-5） | 本批不改；报告注明 |
| L-2 | mixed 仅手工实例可达 | 映射保留，T051-9 手工注入 |
| L-3 | ρ_step 无 JSON 落盘入口 | 如未来落盘须 NaN→null（RFC 8259） |
| L-4 | `imputer/winsorizer/scaler` 读数恒 1.0（单调算子） | 非缺陷；DESIGN §3.6 实测说明，报告侧按真实值展示 |
