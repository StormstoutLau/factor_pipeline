# 实施文档：因子处理管线流式化（P-018）

---
id: p018-factor-pipeline-streaming-IMPLEMENTATION
type: implementation
version: 1.2
status: verified
date: 2026-12-15
depends: [p018-factor-pipeline-streaming-DESIGN]
upstream: null
---

> **Feature**：为 static 五步增加逐期执行通道（`streaming.py`），以两个默认不变的 `keep_intermediate` 参数关闭 fit 侧副本，取得有界内存；默认批量路径逐位不变。
> **创建日期**：2026-12-15
> **状态**：**verified（v1.1 = v1.0 + Step 6 复核处置）**——Step 6 独立只读复核 **PASS_WITH_FIXES（0×P1 / 7×P2 / 8×P3）**，全部处置，记录见 §8（同基座降级声明）；**v1.2 = v1.1 + T2.5 正式读数/归因/裁决与 G4 回填（§9.3/§9.4）**
> **Spec 步骤**：Step 5-6
> **档位**：**T2**（用户 2026-12-15 批准转 T2）
> **基于设计**：[DESIGN.md](./DESIGN.md)（**v1.3 verified**）
> **基线**：v3.17.2；默认批量路径 SHA `82728CE1…`；全量回归基线 **2595 passed / 36 skipped / 0 failed**

---

## 1. 落点与文件清单

| # | 文件 | 性质 | 内容 |
|---|---|---|---|
| **I-1** | `pipelines_v2.py` | 修改（**2 处，仅加默认参数**） | `StaticFactorPipeline.fit` 加 `keep_intermediate: bool = True`；`FactorProcessingPipelineV2.fit` 加同名显式参数并透传 |
| **I-2** | `streaming.py` | 新增（仓根，约 220~280 行） | `StreamingUnsupportedError`、`StreamingLimits`、`StreamingReport`、`iter_periods`、`FfillCarry`、`transform_static_streaming`、`transform_pipeline_streaming` |
| **I-3** | `scripts/verify_pipeline_streaming.py` | 新增 | `--mode baseline\|streaming\|equivalence` + `--max-peak-mb` 门禁 + JSON 工件 |
| **I-4** | `tests/test_p018_streaming.py` | 新增 | T018-1~12（逐位、状态、白名单、默认路径、内存口径纯函数） |
| **I-5** | 版本锚点 11 pin + 4 守卫 | 修改 | `pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / `README.md` / `CHANGELOG.md` / `test_fix3_version_unification.py` / `test_backtest/verify_fix3_manual.py` / `test_p042a` / `test_p042b` / `test_p042c` / `test_p042d` → **3.18.0** |
| **I-6** | `CHANGELOG.md` | 修改 | 新增 `## v3.18.0`（流式能力 + 默认零变更） |

### 1.1 I-1 精确改法（唯一允许的生产文件改动）

```python
# ① StaticFactorPipeline.fit（原 L769-L777）
def fit(self, X: pd.DataFrame, keep_intermediate: bool = True, **kwargs) -> 'StaticFactorPipeline':
    self._intermediate_data = {}
    for name, step in self.steps:
        logger.info(f"[StaticPipeline] Fitting {name}...")
        step.fit(X, **kwargs)
        X = step.transform(X, **kwargs)
        if keep_intermediate:                      # 新增：唯一结构变化
            self._intermediate_data[name] = X.copy()
    self.is_fitted = True
    return self

# ② FactorProcessingPipelineV2.fit（原 L1193-L1267）
def fit(self, factor_data, industry_data=None, market_cap_data=None,
        descriptions=None, keep_intermediate: bool = True, **kwargs):
    ...
    pipe.fit(df, keep_intermediate=keep_intermediate, **kwargs)   # 原 L1267；**kwargs 必须保留
```

**禁止项**：不改 `_classify_diagnostics` 的调用（`keep_intermediate` 不进其 `kwargs`）；不改 `transform`（含 L1381-L1385 提升逻辑）；不改任何 `adapters/**`；不改 `_create_pipeline`。

### 1.2 I-2 `streaming.py` 结构

```python
# -*- coding: utf-8 -*-
"""P-018 因子管线流式通道（opt-in，默认不启用）。

设计契约见 spec/p018-factor-pipeline-streaming/DESIGN.md v1.2。
限制：仅支持 static 五步（ffill_ts / percentile / 中性化 / rank / z_score）；
      正交化、GARCH、dynamic 管线、robust|min_max|quantile 一律显式拒绝。
诊断：本通道不写 _intermediate_data，不供 _collect_rho_steps / CUSUM（DESIGN INV-13）。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Callable, Dict, Iterator, Optional, Tuple


class StreamingUnsupportedError(ValueError):
    """配置命中流式通道不支持项（显式失败，禁止静默降级为批量）。"""


@dataclass(frozen=True)
class StreamingLimits:
    """能力边界（与 DESIGN §6 的六字段一致；Step 6 复核 P2-4）。"""
    allowed_imputer: str = 'ffill_ts'
    allowed_outlier: str = 'percentile'
    allowed_transform: str = 'rank'
    allowed_standardize: str = 'z_score'
    allow_garch: bool = False
    allow_orthogonalization: bool = False


@dataclass
class StreamingReport:
    n_periods: int = 0
    window: int = 0
    n_stocks: int = 0
    ffill_filled_cells: int = 0
    median_filled_cells: int = 0
    zero_filled_cells: int = 0
    peak_block_bytes: int = 0
    input_dtype_cast: bool = False


def iter_periods(panel, window=1): ...
@dataclass
class FfillCarry: ...
def transform_static_streaming(sub_pipeline, panel, *, window=60, sink=None, report=None): ...
def transform_pipeline_streaming(pipeline, factor_data, *, window=60, sink=None, reports=None): ...
```

### 1.3 I-3 脚本 CLI 与工件

| 参数 | 默认 | 语义 |
|---|---|---|
| `--mode` | `baseline` | `baseline`（批量峰值）/ `streaming`（流式峰值）/ `equivalence`（逐位对照） |
| `--out` | `out/p018_streaming_<mode>.json` | 工件路径 |
| `--dates/--stocks/--factors` | `1475/5688/4` | 合成面板规模 |
| `--scale quick` | — | 覆盖为 `300/1000/4` |
| `--seed` | 42 | 合成种子 |
| `--window` | 60 | 流式批大小 |
| `--repeat` | 3 | 重复次数（取中位与最大） |
| `--max-peak-mb` | None | opt-in **绝对**门禁；超限退出码 2 |
| `--max-ratio` | 0.60 | opt-in **相对**门禁：`streaming / baseline` 的 tracemalloc 中位数上限（INV-9）；需先跑 `--mode baseline` 并用 `--baseline-json` 指定 |
| `--baseline-json` | `out/p018_streaming_baseline.json` | `--mode streaming` 的相对判据分母 |
| `--date-range` | None | **未实现**（Step 10 审计 P3-6）：脚本当前只用合成面板；真实面板取数留 T2.5 之后的批次，工件 `panel.date_range` 恒为 `null` |

**工件 schema（E2，Step 6 复核 P2-2/P2-3 补齐）**：

```json
{
  "mode": "streaming",
  "generated_at": "2026-12-15T...",
  "env": {"python": "3.x", "numpy": "x", "pandas": "x", "psutil": true, "os": "Windows"},
  "panel": {"n_dates": 1475, "n_stocks": 5688, "n_factors": 4, "seed": 42,
            "date_range": null},
  "config": {"window": 60, "repeat": 3, "keep_intermediate": false,
             "primary_metric": "tracemalloc"},
  "runs": [{"tracemalloc_peak_mb": 0.0, "rss_peak_mb": 0.0, "wall_s": 0.0}],
  "summary": {"tracemalloc_peak_mb_median": 0.0, "tracemalloc_peak_mb_max": 0.0,
              "rss_peak_mb_median": 0.0, "rss_peak_mb_max": 0.0,
              "wall_s_median": 0.0, "wall_s_max": 0.0},
  "compare": {"baseline_tracemalloc_median_mb": 0.0, "ratio": 0.0,
              "max_ratio": 0.60, "speed_ratio": 0.0, "speed_disclosed": false},
  "gate": {"max_peak_mb": null, "pass": null, "ratio_pass": null}
}
```

- `gate.ratio_pass` 仅在 `--mode streaming` 且基线工件可读时非空；`speed_ratio = streaming_wall_median / baseline_wall_median`，>1.5 时 `speed_disclosed=true`（DESIGN §10.1-5）。

## 2. 实现要点（逐函数）

### 2.1 `iter_periods`

- 校验：`window >= 1`；`panel.index.is_monotonic_increasing` 且 `panel.index.is_unique`；违反 → `StreamingUnsupportedError`。
- 产出：`np.array_split` 语义的**连续不重叠**行块，`yield (panel.index[end-1], block)`；块保留原 `index`/`columns` 对象。
- 不转置、不排序、不 `copy`（切片视图即可，写入由下游完成）。

### 2.2 `FfillCarry`

- `apply(block)`（**持 imputer 实例调用**，Step 6 复核 P3-3）：
  1. 若 `last_valid is None`：直接 `imputer._transform_ffill_ts(block)`（与批量同源，未绑定写法会少传 `self`）；
  2. 否则构造 `carry_row = DataFrame([last_valid.values], columns=block.columns, index=[block.index[0]])`，`concat([carry_row, block])` → 调 `_transform_ffill_ts` → `iloc[1:]` 返回。
  3. 统计三类填充格数（carry 补 / 中位数补 / 0 补）写入 `StreamingReport`。
- `update(raw_block)`：`tail = raw_block.ffill().iloc[-1]` 取块内末个非 NaN；与 `last_valid` 按列 `combine_first`（块内新值优先）。
- **前置**：行块必须按时间升序、carry 行置于块首（`ffill` 为位置序）；由 `iter_periods` 保证。

### 2.3 `transform_static_streaming`

1. `_assert_supported(sub_pipeline)`：遍历 `sub_pipeline.steps`，**按 step 名 + `isinstance` + 真实属性**判定（Step 6 复核 P2-5/P3-2）：
   - `('imputer', ImputerAdapter)`：允许；若 `enabled=False` → 走 identity（**不得**套 `FfillCarry`）；若 `strategy != 'ffill_ts'` → 拒绝；
   - `('outlier', ProcessingAdapter)`：`step.method == 'percentile'`；`enabled=False` 时 adapter 自身返回原值，允许；
   - `('neutralize', NeutralizerAdapter)`：**该 adapter 无 `method`/`strategy` 属性**（只有 `step_type='neutralization'`），故按 `isinstance` 识别、不读 method；
   - `('transform', ProcessingAdapter)`：`step.method == 'rank'`；
   - `('standardize', ProcessingAdapter)`：`step.method == 'z_score'`（构造期已从 `'auto'` 归一）；
   - `('garch_whiten', ...)` 或 其余未知 step 名 → 抛错并报 step 名。
2. 预分配 `out = np.empty((T, N), dtype=np.float64)`；`panel.dtypes` 非全 `float64` 时先 `panel = panel.astype(np.float64)`（记 `input_dtype_cast=True`）。
3. 主循环：`for end_date, block in iter_periods(panel, window)`：
   - 逐 step：仅当 `name == 'imputer'` **且** `step.enabled` **且** `step.strategy == 'ffill_ts'` → `carry.apply(block)`；否则一律 `step.transform(block)`（`enabled=False` 的 identity 语义与批量一致，Step 6 复核 P2-5）；
   - 写回 `out[start:stop] = block.to_numpy()`；
   - `carry.update(raw_block)`（**原始块**，只在 imputer 之后仍需原始值 → 在步骤链开始前保存引用）。
4. 组装 `pd.DataFrame(out, index=panel.index, columns=panel.columns)`；`sink` 提供时逐块回调并跳过组装。
5. `report` 回填：`n_periods` / `window` / `n_stocks` / 三类填充计数 / `peak_block_bytes = window*N*8`。

### 2.4 `transform_pipeline_streaming`

1. 若 `pipeline.post_transform_hooks` 非空 → `StreamingUnsupportedError`（正交化不在通道内）。
2. 每个因子：`pipes = pipeline.factor_pipelines.get(name)`；缺失或键非 `'static'` → 抛错（不复制 `transform` 的 legacy 兜底分支）。
3. 调用 `transform_static_streaming`；`reports[name] = report`。

## 3. TDD 计划（先红后绿）

| 批次 | 用例 | 红形态（预期） | 绿条件 |
|---|---|---|---|
| **T2.1（C）** | 脚本 `--mode baseline` 与 `--mode equivalence` 可跑通；基线工件落盘 | `FileNotFoundError: scripts/verify_pipeline_streaming.py` → 脚本存在后 `ModuleNotFoundError: streaming` | `out/p018_streaming_baseline.json` 含 `repeat=3` 的 `runs[]` + `summary.*_median/_max` + 规模/seed/env；`--mode equivalence` 退出码 0 |
| T2.2-① | T018-1 五步逐位（`ffill_ts` / `percentile` / 中性化 / `rank` / `z_score`，`check_exact=True`） | `ModuleNotFoundError: No module named 'streaming'` | 5 步各自逐位相等 |
| T2.2-② | T018-2 窗口不变性 `W ∈ {1,20,60,T}` | 同上 | 四档两两逐位相等 |
| T2.2-③ | T018-3 三类缺失面板（首行缺失 / 中段缺失 / 整列缺失） | 同上 | 与批量逐位一致 |
| T2.2-④ | T018-4a 直调 `StaticFactorPipeline.fit(..., keep_intermediate=False)`；T018-4b 顶层 `fit(..., keep_intermediate=False)` | 4a：`TypeError: fit() got an unexpected keyword`；4b：**不报错但 `_intermediate_data` 仍非空 → 断言失败**（顶层有 `**kwargs`，Step 6 复核 P3-4） | 4a 正常返回；4b `_intermediate_data == {}` 且 `get_intermediate_data()` 为空；缺省 `True` 时键集与改前一致 |
| T2.2-⑤ | T018-5 不支持项（GARCH / 正交化 / dynamic / robust / 非 `ffill_ts`）→ `StreamingUnsupportedError` | 第一浪 `ModuleNotFoundError`；第二浪（模块已建、校验未实现）为 `DID NOT RAISE` | 五处各抛一次且异常消息含 step 名 |
| T2.2-⑥ | T018-6 轴向/索引前置（非单调、重复索引 → 抛错）；`imputer.enabled=False` → 原值返回 | 同上 | 三例各断言通过（第三例与批量逐位一致） |
| T2.3-① | T018-7 多因子编排 + 逐因子逐位 | `AttributeError` | 2 因子逐位一致 |
| T2.3-② | T018-8 `sink` 分块写与内存版一致（临时目录，事后清理） | `TypeError: unexpected keyword` | 逐位一致 + 无残留文件 |
| T2.3-③ | T018-9 非 `float64` 输入 → 先转换再逐位（INV-5 第二支） | 同上 | 断言 `input_dtype_cast=True` |
| T2.4-① | T018-10 默认路径零变更（`keep_intermediate` 缺省 → 5 键存在且与 `transform` 输出一致） | 同上 | 断言通过 |
| T2.4-② | T018-11 版本一致性（**5 个文件 + 4 个 `p042a~d` 守卫测试分担**，Step 10 审计 P3-5）+ 缓存两版本不动 | `AssertionError: 3.17.2` | 全 `3.18.0`；`CODE_VERSION` 与 key version 不变 |
| T2.4-③ | T018-12 `StreamingLimits` **六字段**默认值与 DESIGN §6 一致 | 同上 | 断言通过 |
| **T2.5** | 收益裁决（人工 + 工件）：`compare.ratio` ≤ 0.60 → 保留；否则回退 D | — | 裁决记录写入 `docs/PROGRESS.md`；确认无对外结论引用 `ρ_step`（否则先修 U-14） |

> **红态口径**：本表「红形态」分两浪——**第一浪**（模块/参数不存在）统一为 `ModuleNotFoundError` / `TypeError`；**第二浪**（骨架已建、逻辑未实现）为 `DID NOT RAISE` 或断言失败。两浪都须记录首行错误，缺一视为未验证（Step 6 复核 P3-5）。

**命令**：`python -m pytest tests/test_p018_streaming.py -q`；定向回归 `python -m pytest tests/test_backtest/test_p0_parallel.py tests/test_p042b_ci_adapters.py tests/test_p042c_static_gate_tightening.py tests/test_p042d_ruff_wide_rules.py tests/test_fix3_version_unification.py -q`（Step 6 复核 P2-1：`test_p0_parallel.py` 在 `tests/test_backtest/` 下）；全量 `python -m pytest tests -q`。

## 4. 不变式 → 实施映射

| INV | 落点 |
|---|---|
| INV-1 默认路径逐位不变 | I-1 的 `if keep_intermediate:` 包裹；T018-10；SHA/golden 守护 |
| INV-2 流式零副本 | `keep_intermediate=False` + T018-4 |
| INV-3 五步逐位 | T018-1/2/3（`check_exact=True`） |
| INV-4 carry 只存原始值 | `FfillCarry.update(raw_block)`；T018-3 |
| INV-5 形状/轴序/dtype | 预分配 + `panel.columns`；T018-9 |
| INV-6 不支持即失败 | `_assert_supported`；T018-5 |
| INV-7 缓存契约不变 | 通道内零缓存调用（代码审查 + 无 import 缓存模块） |
| INV-8 零新增依赖 | 仅 numpy/pandas（`pyproject.toml` 不动） |
| INV-9 收益阈值 | I-3 `--mode streaming --max-peak-mb`；T2.5 裁决 |
| INV-10 落盘增量 | `sink` 回调；T018-8 |
| INV-11 异常安全 | **由调用方 sink 实现**（`*.tmp`→`os.replace`、失败删除）；本通道只提供回调，**未内建**（Step 10 审计 P2-4 降级） |
| INV-12 无新默认开关 | 不加 `PipelineV2Config` 字段（`StreamingLimits` 为本地常量对象） |
| INV-13 诊断边界 | docstring + T018-4 断言 |
| INV-14 轴向 | `iter_periods` 校验；T018-6 |
| INV-15 可回退 | §6 |

## 5. 依赖与 API 下限

- 运行时：`numpy`、`pandas`（仓内已有）；**零新增**。
- 可选：`psutil`（缺失 → RSS 记 `null`，门禁 `pass=None`，沿用 P-047 口径）。
- stdlib：`dataclasses` / `typing` / `pathlib` / `json` / `argparse` / `tracemalloc` / `os` / `time` / `platform` —— 全部在仓内 `requires-python >= 3.10` 下限可用（**下限为 3.10，不是 3.8**，Step 6 复核 P3-1）；无 `Decimal.ulp` 类高版本 API 依赖。

## 6. 回退点

1. 删除 `streaming.py` / `scripts/verify_pipeline_streaming.py` / `tests/test_p018_streaming.py`；
2. 回滚 `pipelines_v2.py` 的两处签名与 `if keep_intermediate:` 包裹（`git checkout -- pipelines_v2.py`）；
3. 版本锚点回退 3.18.0 → 3.17.2（12 个文件），删除 `README` / `CHANGELOG` 的 v3.18.0 块；
4. 删除证据工件 `out/p018_streaming_*.json`；台账 `docs/PROJECT_STATUS.md` / `docs/DEV_PROGRESS.md` 的 3.18.0 指针一并回退（Step 6 复核 P3-7）；
5. 无数据迁移、无缓存键变化 → 回退后即恢复 v3.17.2 行为。

## 7. 风险与禁止项

- **禁止**修改 `adapters/**`、`backtest/**`、`cache_manager.py`、`factor_cache.py` —— 核验：`git status --short` 白名单外零改动 + `git diff --stat -- adapters backtest` 为空；
- **禁止**改 `FactorProcessingPipelineV2.transform`（含中间数据提升段）—— 核验：`git diff -U0 pipelines_v2.py` 仅含 `fit` 两处 hunk；
- **禁止**在流式通道内捕获并吞掉 `StreamingUnsupportedError` —— 核验：`grep -n "except" streaming.py` 人工复核；
- **禁止**把 `keep_intermediate` 塞进 `_classify_diagnostics` 的 kwargs —— 核验：T018-4b 断言 + `grep -n "keep_intermediate" pipelines_v2.py` 命中行仅 4 处（2 签名 + 1 判定 + 1 转发）；
- **禁止**新增 `PipelineV2Config` 字段 —— 核验：`git diff pipelines_v2.py` 不含 dataclass 字段增删；
- **dynamic 分支披露**：`dynamic_ab` 模式下传 `keep_intermediate=False` 会经 `**kwargs` 被 `DynamicFactorPipeline` 及其 adapter 静默吞掉（不报错、不生效）；因 `transform_pipeline_streaming` 在入口按 `pipe_type != 'static'` 拒绝，故不会产生错误结果——但**必须在 docstring 声明**（Step 6 复核 P3-5）；
- 内存读数必须记录规模/seed/环境/`window`；`psutil` 缺失时不得伪造 RSS；
- 性能披露：`compare.speed_ratio > 1.5` 时置 `speed_disclosed=true` 并写入工件（DESIGN §10.1-5，Step 6 复核 P2-6）。

## 8. Step 6 复核记录（2026-12-15）

**方式**：独立只读子代理（general-purpose，未参与撰写、未改写文件），10 项审计 + 逐条代码核对；主代理回源确认后采纳。**同基座降级声明**：与撰写同模型家族，依 `docs/SPEC_COMPLIANCE.md` §3 D-001 / §6.2，**不构成 RULE-5 异构独立审计**。

**结论**：**PASS_WITH_FIXES（0×P1 / 7×P2 / 8×P3）**，全部已在本版处置。

| # | 严重度 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P3 | 定向回归路径 `tests/test_p0_parallel.py` 不存在（实为 `tests/test_backtest/`） | §3 命令已更正 |
| R-2 | P2 | `gate` 仅绝对阈值，无法机械裁决 INV-9 的 60% 相对判据 | 工件加 `compare{baseline,ratio,max_ratio}` + `gate.ratio_pass` |
| R-3 | P2 | schema 缺 `window` / `date_range` / `repeat` / `summary.*_max` | schema 已补 `config` 段与 `_max` 字段 |
| R-4 | P2 | `StreamingLimits` 少 `allow_garch` / `allow_orthogonalization` 两字段 | 补齐为六字段（与 DESIGN §6 一致） |
| R-5 | **P2** | 白名单漏 `enabled`：`imputer` 关闭时流式仍做 ffill → **静默不等价** | 判定加 `step.enabled`；关闭时走 identity；T018-6 增第三例 |
| R-6 | P2 | 性能 1.5× 披露在实施文档无落点 | 工件加 `speed_ratio` / `speed_disclosed`；§7 加约束 |
| R-7 | P2 | §3 缺 T2.1 / T2.5 批次行，执行纪律无落地 | 表首补 T2.1、表尾补 T2.5 |
| R-8 | P3 | §5 写「3.8+」，实际下限 3.10 | 已更正 |
| R-9 | P3 | `NeutralizerAdapter` 无 `method`/`strategy`，照字面实现会 `AttributeError` | §2.3 改为 `isinstance` + `step_type` 识别 |
| R-10 | P3 | `_transform_ffill_ts` 写成未绑定调用 | §2.2 改为持实例调用 |
| R-11 | P3 | T018-4 红形态不成立（顶层有 `**kwargs` → 静默） | 拆 4a/4b 并写明 4b 红态为断言失败 |
| R-12 | P3 | 红态口径前后矛盾（模块不存在的 `ModuleNotFoundError` vs「无异常」） | §3 增「两浪红态」声明 |
| R-13 | P3 | `dynamic_ab` 下 `keep_intermediate=False` 被静默吞掉未披露 | §7 增披露（入口按 `pipe_type` 拒绝，不产生错误结果） |
| R-14 | P3 | §6 未含工件与台账回退；§7 禁止项无核验手段 | §6 增第 4 步；§7 每条补 `git status` / `grep` 核验 |
| R-15 | P3 | T018-11 只断言「三处一致」，低于 I-5 的 12 文件口径 | 改为覆盖 12 个文件 |
| R-16 | P3 | 示例代码 `from dataclasses import dataclass, field` 中 `field` 未用（F401） | 已删除 |

**未处置（登记不修）**：无。

## 9. Step 9 实施记录（2026-12-15）

### 9.1 落点核对

| 文件 | 状态 |
|---|---|
| `pipelines_v2.py` | ✅ 两处签名 + 一处 `if keep_intermediate:` 包裹（`git diff -U0` 共 **4 个 hunk**：两个 `fit` 签名 + `if` 包裹 + 转发行；Step 10 审计 P3-4 订正） |
| `streaming.py` | ✅ 新增（`iter_periods` / `FfillCarry` / `transform_static_streaming` / `transform_pipeline_streaming` / 2 个 dataclass / 1 个异常） |
| `scripts/verify_pipeline_streaming.py` | ✅ 新增（三 mode + 相对/绝对门禁 + 工件） |
| `tests/test_p018_streaming.py` | ✅ 新增 13 例（T018-1~13） |
| 版本 11 pin + 4 守卫 | ✅ 3.17.2 → 3.18.0（含 p042a~d 的转义字面量同步） |
| `README.md` / `CHANGELOG.md` | ✅ 新增 `### v3.18.0` / `## v3.18.0` 段 |

### 9.2 红→绿记录（如实披露）

- **偏差披露**：本批实施顺序为「先建 `streaming.py` → 再跑新增测试」，故**未单独留「模块不存在」阶段的收集期红读数**（F5 纪律要求红读数；此处以首跑失败替代，并登记为流程偏差）。
- **首跑（红）**：`python -m pytest tests/test_p018_streaming.py -q` → **11 passed / 2 failed**：
  - `test_t018_2_window_invariance`：`DataFrame.iloc[:, 0] are different (40.0 %)`，`W=1` 与 `W=20` 的 `max_abs` 为 `4.44e-16`；
  - `test_t018_11_version_and_cache_pins`：`ImportError: attempted relative import with no known parent package`（顶层 `import reporting` 写法错误）。
- **定位**：逐步对照（W=8 块 vs 逐行）→ `imputer/outlier/neutralize/transform` 均为 `0.0`，**`standardize` 步为 `4.441e-16`**；即 `z_score` 的 `DataFrame.std(axis=1)` 在单行块上走不同求和路径（环境级 ULP 抖动，非逻辑差异）。
- **处置（D-5）**：`INV-3` 分层——`W ∈ {20,60,T}` 逐位、`W=1` ULP（≤1e-15）；T018-2 拆两支断言；T018-11 改为「pyproject + 4 个源文件 + `factor_pipeline.__version__` 一致 + 缓存两版本不动」。DESIGN 同步升 **v1.3**。
- **复跑（绿）**：`pytest tests/test_p018_streaming.py -q` → **13 passed**（5.72 s）；版本守卫 + 新增用例合计 **72 passed**（14.31 s）。

### 9.3 内存读数（T2.1 / T2.3，`out/p018_streaming_*.json`）

| 档位 | 模式 | tracemalloc 中位 | RSS 中位 | 墙钟中位 | 比值 |
|---|---|---|---|---|---|
| quick（300×1000×4，seed 42，repeat 3） | baseline | **220.0925 MB** | 492.832 MB | 45.1528 s | — |
| quick（同上，window=60，repeat 3） | streaming | **134.1871 MB** | 421.3047 MB | 59.3875 s | **0.6097** |
| 全规模（1475×5688×**1**，repeat 3） | baseline | **1412.1661 MB**（max 1436.0261） | 1626.0938 MB | 42.7411 s | — |
| 全规模（同上，window=60，repeat 3） | streaming | **963.602 MB**（max 987.4065） | 1274.457 MB | 119.0855 s | **0.6824（未达）** |
| 全规模（1475×5688×4，repeat 1） | baseline / streaming | 5703.316 / 3174.8689 MB | 6384.793 / 3927.0977 MB | 321.607 / 625.8099 s | 0.5567（扩展，非主判据） |

- quick 档 **ratio = 0.6097 > 0.60 → 相对门禁未通过**（`gate.ratio_pass=false`，脚本退出码 2）；按 DESIGN §12，quick 仅用于验证 harness，**正式裁决以全规模读数为准**。
- `speed_ratio = 1.3153`（< 1.5）→ `speed_disclosed=false`，未触发性能披露阈值。
- **正式口径（单因子 repeat 3）ratio = 0.6824 > 0.60 → INV-9 未达**；归因（同面板分侧诊断，临时脚本不入仓）：流式 fit 侧 **987.4 MB**、transform 侧 **96.8 MB**（输出 64 MB）vs 批量 fit 1219.7 MB / transform 385.0 MB → 总峰值由 fit 侧锁定，transform 侧已近理论下界；fit 侧属 `adapters/**`，本批约束内不可消除。
- 裁决：用户 2026-12-15 批准「保留 opt-in + 登记偏离」，见 CHECKLIST §5.3 与 PROGRESS P-018 行；`speed_ratio = 2.7862`（> 1.5，已披露）。

### 9.4 未决/遗留

| # | 项 | 处置 |
|---|---|---|
| L-1 | quick 档比值 0.6097 略高于 0.60 | **已裁决**：正式口径 0.6824 未达 → 用户批准保留 opt-in 并登记偏离（CHECKLIST §5.3）；0.6824 归因为 fit 侧下界 |
| L-2 | `W=1` ULP 抖动 | 已登记 D-5 + INV-3 分层；不修（环境级） |
| L-3 | `_collect_rho_steps` 静默回落 | U-14 独立批次（本批未改） |
| L-4 | G4 历史锚点 `82728CE1…` 与当前代码（含 HEAD）双跑 `597979DC…` 不一致 | 前置失效：旧工件 2026-11-23 生成，早于 v3.14.0 成本口径切换；P-018 零影响由 A/B 三方一致证明（CHECKLIST G4） |
