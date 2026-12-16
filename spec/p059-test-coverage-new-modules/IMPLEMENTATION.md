# 实施：模拟数据/不变量与集成测试覆盖新模块（P-059）

---
id: p059-test-coverage-new-modules-IMPLEMENTATION
type: implementation
version: 1.3
status: verified
date: 2026-12-16
depends: [p059-test-coverage-new-modules-DESIGN, p059-test-coverage-new-modules-RESEARCH]
upstream: [p058-exq1-overlay-engineering-CHECKLIST]
---

> **基于设计**：[DESIGN.md](./DESIGN.md) **v1.1**（D1-D8 / I13~I20 / T059-1~14）
> **基于调研**：[RESEARCH.md](./RESEARCH.md) **v1.1**（U-1=C / U-2=B / U-3=A / U-4=A）
> **档位**：T1；**版本**：**不升版本**（保持 3.19.0，U-4=A）
> **落地文件**：新增 `tests/invariants/` 8 文件（overlay/streaming/pit_mask/alignment/report/tradability_inputs/tradability_loader/execution_shell_alignment）；修改 `tests/invariants/__init__.py`（导入期注册 8 模块，D9-1）与 `tests/invariants/test_registry.py`；新增 `tests/integration/test_new_modules_e2e.py`；修改 `scripts/verify_all.py`、`tests/test_verify_all.py`；spec 四文档 + 台账（`docs/PROGRESS.md`、`docs/PROJECT_STATUS.md`）。**零生产源码改动**（`backtest/*`、`streaming.py`、`modules/`、`pipelines_v2.py` 零 diff）

---

## 1. 落点

| # | 文件 | 位置 | 改动 |
|---|---|---|---|
| I-1 | `tests/invariants/overlay.py` | 新建 | I13 `I13_overlay_weights_domain`（`backtest.overlay` / invariant / `limit_heavy`） |
| I-2 | `tests/invariants/streaming.py` | 新建 | I14 `I14_streaming_batch_equivalence`（`streaming` / equivalence / `clean`） |
| I-3 | `tests/invariants/pit_mask.py` | 新建 | I15 `I15_pit_mask_pre_listing`（`backtest.pit_mask` / invariant / `clean`） |
| I-4 | `tests/invariants/alignment.py` | 新建 | I16 `I16_alignment_same_close_identity`（`backtest.alignment` / equivalence / `clean`） |
| I-5 | `tests/invariants/report.py` | 新建 | I17 `I17_report_assumptions_gate`（`backtest.report` / invariant / `clean`） |
| I-6 | `tests/invariants/tradability_inputs.py` | 新建 | I18 `I18_tradability_inputs_contract`（`backtest.tradability_inputs` / invariant / `limit_heavy`） |
| I-7 | `tests/invariants/tradability_loader.py` | 新建 | I19 `I19_tradability_loader_alignment`（`backtest.tradability_loader` / equivalence / `clean`） |
| I-8 | `tests/invariants/execution_shell_alignment.py` | 新建 | I20 `I20_execution_alignment_identity`（`backtest.execution.shell.alignment` / invariant / `clean`） |
| I-9 | `tests/invariants/test_registry.py`、`tests/invariants/__init__.py` | 修改 | `test_registry.py`：计数 `12 → 20`（两处）；新增 `test_new_invariant_coverage`（8 模块 + I13~I20 名称）。`__init__.py`：导入期注册 8 个新模块（`from . import overlay, streaming, pit_mask, alignment, report, tradability_inputs, tradability_loader, execution_shell_alignment`；Step 9 补登记 D9-1） |
| I-10 | `tests/integration/test_new_modules_e2e.py` | 新建 | E2E-1 overlay 闭环 / E2E-2 streaming↔批量等价 / E2E-3 pit_mask+tradability+alignment 联动（T059-10~12） |
| I-11 | `scripts/verify_all.py` | 修改 | `TOOLS` 4→9；新增 `normalize_report(payload)`（`__all__` 增补）；`collect` 接入归一化；docstring 记录文件/命令约定 |
| I-12 | `tests/test_verify_all.py` | 修改 | T390-36/37 `missing` 期望改为「`TOOLS` 全集 − 已写入」；新增 T059-13a~e 五类用例 |
| I-13 | `docs/PROGRESS.md` / `docs/PROJECT_STATUS.md` | 修改 | P-059 收口（done + 证据）；§2 优先级视图同步 P-059 完成（Step 9/10 后回填） |
| I-14 | `spec/p059-test-coverage-new-modules/` | 新建/完善 | RESEARCH / DESIGN / IMPLEMENTATION / CHECKLIST 四文档 |
| I-15 | 保护面 | 零改动 | 生产源码（`backtest/*`、`streaming.py`、`modules/`、`pipelines_v2.py`）、`tests/synthetic/*`、版本 pin（3.19.0）、锚点 `597979DC…`、缓存键 `v2.4.0-cache`、历史批次 JSON 契约、既有 34 集成例 |

---

## 2. 代码与配置

> **快照口径**：§2.1/§2.3/§2.4/§2.5 代码块为 **Step 9 落盘快照**；Step 10 独立只读审计后的实现侧补丁见 **§2.7**（实际文件以 §2.7 为准）。

### 2.1 不变量 I13~I20（I-1~I-8）

统一模式：`from .registry import Invariant, register`；`check(panel)` 返回 `(True, detail)` 或 `(False, "first_diff=... expected=... actual=...")`；NaN-aware 比较 `(a == b) | (isnan(a) & isnan(b))`。

#### I-1 `tests/invariants/overlay.py`

```python
# -*- coding: utf-8 -*-
"""I13：overlay 权重有效域/归一化/剔除/下限不变量（P-058）。"""
import numpy as np
import pandas as pd

from backtest.overlay import build_exq1_overlay_weights, exq1_overlay_universe

from .registry import Invariant, register


def _frames(panel):
    dates = pd.to_datetime(panel.dates)
    codes = panel.codes
    close = panel.close
    ret = np.full(close.shape, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        ret[:-1] = close[1:] / close[:-1] - 1.0

    def frame(arr):
        return pd.DataFrame(arr, index=dates, columns=codes)

    universe = frame(~panel.true_suspend)
    tradable = frame((~panel.true_suspend) & (panel.true_limit_hit != 1))
    mv = frame(np.tile(panel.mktcap, (close.shape[0], 1)))
    return (frame(panel.factor), frame(ret), universe, tradable, mv,
            frame(panel.amount))


def check_i13(panel):
    factor, ret, universe, tradable, mv, amount = _frames(panel)
    eff = exq1_overlay_universe(
        universe, tradable=tradable, min_mv_rank=0.3, min_amt_rank=0.3,
        market_value=mv, amount=amount)
    w = build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2, tradable=tradable,
        min_mv_rank=0.3, min_amt_rank=0.3, market_value=mv, amount=amount)
    vals = w.to_numpy(dtype=float)
    if not np.isfinite(vals).all():
        pos = np.argwhere(~np.isfinite(vals))[0]
        return False, "first_bad=%s expected=finite actual=%r" % (
            tuple(int(v) for v in pos), vals[tuple(pos)])
    if (vals < 0.0).any():
        pos = np.argwhere(vals < 0.0)[0]
        return False, "first_bad=%s expected>=0 actual=%r" % (
            tuple(int(v) for v in pos), vals[tuple(pos)])
    rs = vals.sum(axis=1)
    ok_sum = np.isclose(rs, 0.0, atol=1e-12) | np.isclose(rs, 1.0, atol=1e-12)
    if not ok_sum.all():
        t = int(np.flatnonzero(~ok_sum)[0])
        return False, "row_sum_bad t=%d expected in {0,1} actual=%r" % (t, rs[t])
    held = vals > 0.0
    if not held.any():
        return False, "vacuous: no holdings on limit_heavy panel"
    bad = held & ~eff.to_numpy(dtype=bool)
    if bad.any():
        return False, "holding_outside_eff first_bad=%s" % (
            tuple(int(v) for v in np.argwhere(bad)[0]),)
    mv_rank = mv.where(universe).rank(axis=1, pct=True).to_numpy(dtype=float)
    amt_rank = amount.where(universe).rank(axis=1, pct=True).to_numpy(dtype=float)
    bad = held & ((mv_rank <= 0.3) | (amt_rank <= 0.3))
    if bad.any():
        return False, "floor_violation first_bad=%s" % (
            tuple(int(v) for v in np.argwhere(bad)[0]),)
    valid = factor.notna() & ret.notna() & eff
    ranks = factor.where(valid).rank(axis=1, pct=True).to_numpy(dtype=float)
    bad = held & (ranks <= 0.2)
    if bad.any():
        return False, "exclude_violation first_bad=%s" % (
            tuple(int(v) for v in np.argwhere(bad)[0]),)
    return True, "overlay domain/rowsum/floor/exclude ok (rows=%d)" % len(w)


register(Invariant("I13_overlay_weights_domain", "backtest.overlay",
                   "invariant", "limit_heavy", check_i13))
```

#### I-2 `tests/invariants/streaming.py`

```python
# -*- coding: utf-8 -*-
"""I14：streaming 通道与批量 transform 逐位等价（P-018）。"""
import numpy as np
import pandas as pd

from factor_pipeline.pipelines_v2 import FactorProcessingPipelineV2, PipelineV2Config
from factor_pipeline.streaming import transform_static_streaming

from .registry import Invariant, register


def check_i14(panel):
    T, N = panel.close.shape
    t_sub = min(60, T)
    n_sub = min(15, N)
    dates = pd.to_datetime(panel.dates[:t_sub])
    codes = panel.codes[:n_sub]
    df = pd.DataFrame(panel.factor[:t_sub, :n_sub], index=dates, columns=codes)
    industry = pd.Series(panel.industry[:n_sub], index=codes)
    mktcap = pd.DataFrame(
        np.tile(panel.mktcap[:n_sub], (t_sub, 1)), index=dates, columns=codes)
    pipe = FactorProcessingPipelineV2(PipelineV2Config())
    pipe.fit({'f1': df}, industry_data=industry, market_cap_data=mktcap,
             keep_intermediate=False)
    sub = pipe.factor_pipelines['f1']['static']
    a = sub.transform(df).to_numpy(dtype=float)
    b = transform_static_streaming(sub, df, window=20).to_numpy(dtype=float)
    same = (a == b) | (np.isnan(a) & np.isnan(b))
    if not same.all():
        r, c = (int(v) for v in np.argwhere(~same)[0])
        return False, "first_diff=(%d,%d) expected=%r actual=%r" % (
            r, c, a[r, c], b[r, c])
    return True, "streaming == batch (T=%d,N=%d,window=20)" % (t_sub, n_sub)


register(Invariant("I14_streaming_batch_equivalence", "streaming",
                   "equivalence", "clean", check_i14))
```

#### I-3 `tests/invariants/pit_mask.py`

```python
# -*- coding: utf-8 -*-
"""I15：pit_mask 上市前掩码不变量（P-048）。"""
import numpy as np
import pandas as pd

from backtest.pit_mask import apply_pre_listing_mask

from .registry import Invariant, register


def _same(a, b):
    return (a == b) | (np.isnan(a) & np.isnan(b))


def check_i15(panel):
    T, N = panel.close.shape
    dates = pd.to_datetime(panel.dates)
    codes = panel.codes
    orig = pd.DataFrame(panel.factor, index=dates, columns=codes)
    n_use = min(12, N)
    t0 = T // 3
    values = {}
    for j, code in enumerate(codes[:n_use]):
        mod = j % 4
        if mod == 0:
            values[str(code)] = dates[t0]
        elif mod == 1:
            values[str(code)] = dates[0]
        elif mod == 2:
            values[str(code)] = pd.NaT
        # mod == 3: 缺失（不进 Series）
    list_date = pd.Series(values)
    masked_frames, stats = apply_pre_listing_mask(
        {"f": orig}, list_date, enabled=True)
    arr0 = orig.to_numpy(dtype=float)
    arr1 = masked_frames["f"].to_numpy(dtype=float)
    for j, code in enumerate(codes):
        listed = values.get(str(code))
        col0, col1 = arr0[:, j], arr1[:, j]
        if listed is None or pd.isna(listed):
            if not _same(col0, col1).all():
                return False, "col=%s unmasked mismatch" % str(code)
            continue
        before = dates < listed
        if not np.isnan(col1[before]).all():
            return False, "col=%s pre-listing not NaN" % str(code)
        after = ~before
        if not _same(col0[after], col1[after]).all():
            return False, "col=%s post-listing altered" % str(code)
    removed = int(np.count_nonzero(~np.isnan(arr0) & np.isnan(arr1)))
    fstats = stats["factors"]["f"]
    if fstats["masked_cells"] != removed:
        return False, "masked_cells=%r actual=%r" % (fstats["masked_cells"], removed)
    if fstats["before"] - fstats["after"] != fstats["masked_cells"]:
        return False, "before-after != masked_cells"
    raw_frames, stats0 = apply_pre_listing_mask(
        {"f": orig}, list_date, enabled=False)
    if not _same(raw_frames["f"].to_numpy(dtype=float), arr0).all():
        return False, "disabled path changed values"
    if stats0["factors"]["f"]["masked_cells"] != 0:
        return False, "disabled path masked_cells != 0"
    return True, "pit mask pre-listing/disabled identity ok"


register(Invariant("I15_pit_mask_pre_listing", "backtest.pit_mask",
                   "invariant", "clean", check_i15))
```

#### I-4 `tests/invariants/alignment.py`

```python
# -*- coding: utf-8 -*-
"""I16：alignment same_close / overnight gap 恒等式与无前视（P-044）。"""
import numpy as np

from backtest.alignment import build_aligned_returns, compute_overnight_gap

from .registry import Invariant, register


def _safe_ratio(numer, denom):
    out = np.full(numer.shape, np.nan, dtype=float)
    valid = np.isfinite(numer) & np.isfinite(denom) & (np.abs(denom) > 1e-12)
    with np.errstate(invalid="ignore", divide="ignore"):
        np.divide(numer, denom, out=out, where=valid)
        out -= 1.0
    return out


def _same(a, b):
    return (a == b) | (np.isnan(a) & np.isnan(b))


def check_i16(panel):
    close, open_ = panel.close, panel.open
    r, _ = build_aligned_returns(close, open_, "same_close")
    if not np.isnan(r[0]).all():
        return False, "same_close returns[0] 应全 NaN"
    expected = _safe_ratio(close[1:], close[:-1])
    same = _same(r[1:], expected)
    if not same.all():
        tr, c = (int(v) for v in np.argwhere(~same)[0])
        return False, "same_close first_diff=(%d,%d) expected=%r actual=%r" % (
            tr + 1, c, expected[tr, c], r[tr + 1, c])
    g = compute_overnight_gap(close, open_)
    if g.shape != (close.shape[0] - 1, close.shape[1]):
        return False, "gap shape=%r" % (g.shape,)
    exp_g = _safe_ratio(open_[1:], close[:-1])
    if not _same(g, exp_g).all():
        return False, "gap first_diff=%s" % (
            tuple(int(v) for v in np.argwhere(~_same(g, exp_g))[0]),)
    t = max(1, close.shape[0] // 2)
    close2 = close.copy()
    close2[t + 1:] *= 1.5
    r2, _ = build_aligned_returns(close2, open_, "same_close")
    if not _same(r[:t + 1], r2[:t + 1]).all():
        return False, "lookahead first_diff=%s" % (
            tuple(int(v) for v in np.argwhere(~_same(r[:t + 1], r2[:t + 1]))[0]),)
    return True, "alignment same_close/gap identity + no-lookahead ok"


register(Invariant("I16_alignment_same_close_identity", "backtest.alignment",
                   "equivalence", "clean", check_i16))
```

#### I-5 `tests/invariants/report.py`

```python
# -*- coding: utf-8 -*-
"""I17：report 假设披露五键门禁与渲染（P-040）。"""
from backtest.report import (
    REQUIRED_ASSUMPTION_KEYS, AssumptionDisclosureError, BacktestReport,
    _validate_assumptions, build_assumptions, render_markdown,
)

from .registry import Invariant, register


def check_i17(panel):
    alignment = {
        "price_basis": "close",
        "execution_timing": "same_close",
        "pit_status": "declared_before_close",
    }
    assumptions = build_assumptions(tradability_block=None, alignment=alignment)
    for key in REQUIRED_ASSUMPTION_KEYS:
        if key not in assumptions or assumptions[key] is None:
            return False, "missing required key=%s" % key
    try:
        _validate_assumptions("f1", assumptions)
    except AssumptionDisclosureError as exc:
        return False, "valid assumptions rejected: %s" % exc
    for key in REQUIRED_ASSUMPTION_KEYS:
        bad = dict(assumptions)
        bad.pop(key)
        try:
            _validate_assumptions("f1", bad)
        except AssumptionDisclosureError:
            continue
        return False, "missing key %s not rejected" % key
    bad = dict(assumptions)
    bad["short_leg_unmodeled"] = "yes"
    try:
        _validate_assumptions("f1", bad)
        return False, "non-bool short_leg_unmodeled not rejected"
    except AssumptionDisclosureError:
        pass
    rep = BacktestReport(title="t", generated_by="inv",
                         factors={}, assumptions={"f1": assumptions})
    md = render_markdown(rep)
    if "## 假设与限制" not in md:
        return False, "markdown missing 假设与限制"
    for key in REQUIRED_ASSUMPTION_KEYS:
        if key not in md:
            return False, "markdown missing key=%s" % key
    return True, "assumptions gate + markdown ok"


register(Invariant("I17_report_assumptions_gate", "backtest.report",
                   "invariant", "clean", check_i17))
```

#### I-6 `tests/invariants/tradability_inputs.py`

```python
# -*- coding: utf-8 -*-
"""I18：tradability_inputs 契约（P-006/P-046）。"""
import numpy as np
import pandas as pd

from backtest.tradability import TradabilityPolicy
from backtest.tradability_inputs import build_tradability_inputs

from .registry import Invariant, register

_PREFIX = {"main": 600000, "gem": 300000, "star": 688000, "bse": 830000}


def _codes(panel, n_sub):
    counters = {k: 0 for k in _PREFIX}
    out = []
    for b in panel.board[:n_sub]:
        key = str(b)
        base = _PREFIX.get(key, 600000)
        idx = counters.get(key, 0)
        counters[key] = idx + 1
        out.append(str(base + idx).zfill(6))
    return pd.Index(out)


def _same(a, b):
    return (a == b) | (np.isnan(a) & np.isnan(b))


def check_i18(panel):
    t_sub = min(40, panel.close.shape[0])
    n_sub = min(12, panel.close.shape[1])
    dates = pd.to_datetime(panel.dates[:t_sub])
    codes = _codes(panel, n_sub)

    def frame(arr):
        return pd.DataFrame(arr, index=dates, columns=codes)

    close = frame(panel.close[:t_sub, :n_sub])
    high = frame(panel.high[:t_sub, :n_sub])
    low = frame(panel.low[:t_sub, :n_sub])
    open_ = frame(panel.open[:t_sub, :n_sub])
    volume = frame(panel.volume[:t_sub, :n_sub])
    suspend = frame(panel.true_suspend[:t_sub, :n_sub])
    st = np.where(panel.is_st[:n_sub][None, :], "ST", "")
    name = pd.DataFrame(np.tile(st, (t_sub, 1)), index=dates, columns=codes)
    adj = frame(np.ones((t_sub, n_sub), dtype=float))
    inputs, meta = build_tradability_inputs(
        close=close, high=high, low=low, open_=open_, volume=volume,
        suspend=suspend, name=name, adj=adj, policy=TradabilityPolicy())
    if inputs.close.shape != (t_sub, n_sub):
        return False, "close shape=%r" % (inputs.close.shape,)
    if [str(c) for c in inputs.codes] != list(codes):
        return False, "codes mismatch"
    if not np.array_equal(inputs.suspended, panel.true_suspend[:t_sub, :n_sub]):
        return False, "suspended mismatch"
    for label, got, want in (
            ("close", inputs.close, panel.close[:t_sub, :n_sub]),
            ("open", inputs.open_, panel.open[:t_sub, :n_sub]),
            ("high", inputs.high, panel.high[:t_sub, :n_sub]),
            ("low", inputs.low, panel.low[:t_sub, :n_sub]),
            ("volume", inputs.volume, panel.volume[:t_sub, :n_sub])):
        if not _same(got, want).all():
            return False, "%s mismatch vs synthetic" % label
    if not np.allclose(inputs.ref[1:], panel.close[:t_sub, :n_sub][:-1],
                       rtol=0.0, atol=1e-9, equal_nan=True):
        return False, "ref[1:] != prev close"
    if meta.get("policy_execute_at") != "next_open":
        return False, "meta policy_execute_at=%r" % meta.get("policy_execute_at")
    if meta.get("policy_defaulted") is not False:
        return False, "policy_defaulted=%r" % meta.get("policy_defaulted")
    if (inputs.diagnostics or {}).get("schema_version") != 2:
        return False, "diagnostics schema_version != 2"
    return True, "tradability_inputs contract ok (T=%d,N=%d)" % (t_sub, n_sub)


register(Invariant("I18_tradability_inputs_contract",
                   "backtest.tradability_inputs", "invariant",
                   "limit_heavy", check_i18))
```

#### I-7 `tests/invariants/tradability_loader.py`

```python
# -*- coding: utf-8 -*-
"""I19：tradability_loader 默认契约与标签对齐等价（P-021）。"""
import numpy as np
import pandas as pd

from backtest.tradability_loader import (
    TradabilitySpec, _take_bool, _take_codes,
)

from .registry import Invariant, register


def check_i19(panel):
    spec = TradabilitySpec()
    if spec.policy.execute_at != "next_open":
        return False, "default execute_at=%r" % spec.policy.execute_at
    if spec.policy.t_plus_1 is not True:
        return False, "default t_plus_1=%r" % spec.policy.t_plus_1
    if (spec.mode != "auto" or spec.min_coverage != 0.99
            or spec.max_dates_per_chunk != 60):
        return False, "default spec fields mismatch"
    T = min(30, panel.close.shape[0])
    N = min(8, panel.close.shape[1])
    src_index = pd.to_datetime(panel.dates[:T])
    src_cols = pd.Index([str(c) for c in panel.codes[:N]])
    arr = np.arange(T * N, dtype=np.float32).reshape(T, N)
    flags = (arr.astype(int) % 2 == 0)
    index = src_index[::-1][: max(5, T - 5)]
    cols = pd.Index(list(src_cols[[3, 1, 7]]) + ["999999"])
    got = _take_codes(arr, src_index, src_cols, index, cols)
    expected = pd.DataFrame(arr, index=src_index, columns=src_cols).reindex(
        index=index, columns=cols).to_numpy(dtype=np.float32)
    same = (got == expected) | (np.isnan(got) & np.isnan(expected))
    if not same.all():
        return False, "_take_codes first_diff=%s" % (
            tuple(int(v) for v in np.argwhere(~same)[0]),)
    for fill in (False, True):
        got_b = _take_bool(flags, src_index, src_cols, index, cols, fill=fill)
        exp_b = pd.DataFrame(flags, index=src_index, columns=src_cols).reindex(
            index=index, columns=cols, fill_value=fill).to_numpy(dtype=bool)
        if not np.array_equal(got_b, exp_b):
            return False, "_take_bool(fill=%r) first_diff=%s" % (
                fill, tuple(int(v) for v in np.argwhere(got_b != exp_b)[0]))
    return True, "loader defaults + take_codes/take_bool alignment ok"


register(Invariant("I19_tradability_loader_alignment",
                   "backtest.tradability_loader", "equivalence",
                   "clean", check_i19))
```

#### I-8 `tests/invariants/execution_shell_alignment.py`

```python
# -*- coding: utf-8 -*-
"""I20：execution.shell.alignment 双恒等残差守卫（P-046/P-008）。"""
from backtest.execution.shell.alignment import (
    _apply_identity_guard, _identity_failed,
)

from .registry import Invariant, register


def check_i20(panel):
    totals = {
        "A_matched": 100, "C": 100, "D": 50, "A_full": 100,
        "minute_only": 100, "daily_matched": 200,
        "daily_full": 250, "minute": 100,
    }
    if _identity_failed(totals):
        return False, "exact totals 被判残差非 0"
    out = _apply_identity_guard({"x": 1}, totals)
    if out != {"x": 1} or "alignment_identity_failed" in out:
        return False, "success path injected flag: %r" % (out,)
    for key in ("A_matched", "D"):
        bad = dict(totals)
        bad[key] = bad[key] + 1
        if not _identity_failed(bad):
            return False, "perturb %s not detected" % key
        flagged = _apply_identity_guard({}, bad)
        if flagged.get("alignment_identity_failed") is not True:
            return False, "perturb %s not flagged" % key
    return True, "identity guard exact/nonzero ok"


register(Invariant("I20_execution_alignment_identity",
                   "backtest.execution.shell.alignment", "invariant",
                   "clean", check_i20))
```

### 2.2 `tests/invariants/test_registry.py`（I-9）

- `test_registry_unique_and_nonempty`：`len(INVARIANTS) == 20`、`len({names}) == 20`（其余检查保持）。
- 新增：

```python
NEW_INVARIANT_NAMES = (
    "I13_overlay_weights_domain",
    "I14_streaming_batch_equivalence",
    "I15_pit_mask_pre_listing",
    "I16_alignment_same_close_identity",
    "I17_report_assumptions_gate",
    "I18_tradability_inputs_contract",
    "I19_tradability_loader_alignment",
    "I20_execution_alignment_identity",
)
NEW_INVARIANT_MODULES = (
    "backtest.overlay", "streaming", "backtest.pit_mask", "backtest.alignment",
    "backtest.report", "backtest.tradability_inputs",
    "backtest.tradability_loader", "backtest.execution.shell.alignment",
)


def test_new_invariant_coverage():
    names = {item.name for item in INVARIANTS}
    modules = {item.module for item in INVARIANTS}
    assert set(NEW_INVARIANT_NAMES) <= names
    assert set(NEW_INVARIANT_MODULES) <= modules
```

- 参数化 `test_invariant` 自动覆盖 20 条（收集数 20 + 2 自检 + 1 覆盖 = **23**；原 14 + 9）。

### 2.3 集成 E2E（I-10 `tests/integration/test_new_modules_e2e.py`）

```python
# -*- coding: utf-8 -*-
"""P-059：新模块端到端集成（E2E-1~3，合成面板，不依赖 E:\\）。"""
import numpy as np
import pandas as pd
import pytest

from backtest.alignment import build_aligned_returns, validate_pit
from backtest.alignment import PITViolationError
from backtest.overlay import build_exq1_overlay_weights, exq1_overlay_universe
from backtest.pit_mask import apply_pre_listing_mask
from backtest.tradability import TradabilityPolicy
from backtest.tradability_inputs import build_tradability_inputs
from factor_pipeline.pipelines_v2 import (
    FactorProcessingPipelineV2, PipelineV2Config,
)
from factor_pipeline.streaming import transform_pipeline_streaming
from tests.synthetic import SCENARIOS, build_panel

_PREFIX = {"main": 600000, "gem": 300000, "star": 688000, "bse": 830000}


def _codes(panel, n):
    counters = {k: 0 for k in _PREFIX}
    out = []
    for b in panel.board[:n]:
        key = str(b)
        idx = counters.get(key, 0)
        counters[key] = idx + 1
        out.append(str(_PREFIX.get(key, 600000) + idx).zfill(6))
    return pd.Index(out)


def _overlay_frames(panel):
    dates = pd.to_datetime(panel.dates)
    close = panel.close
    ret = np.full(close.shape, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        ret[:-1] = close[1:] / close[:-1] - 1.0

    def frame(arr):
        return pd.DataFrame(arr, index=dates, columns=panel.codes)

    return (frame(panel.factor), frame(ret),
            frame(~panel.true_suspend),
            frame((~panel.true_suspend) & (panel.true_limit_hit != 1)),
            frame(np.tile(panel.mktcap, (close.shape[0], 1))),
            frame(panel.amount))


def test_overlay_e2e_from_synthetic_panel():
    """E2E-1：合成面板 → overlay 有效域/权重闭环。"""
    panel = build_panel(SCENARIOS["limit_heavy"])
    factor, ret, universe, tradable, mv, amount = _overlay_frames(panel)
    eff = exq1_overlay_universe(universe, tradable=tradable)
    w = build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2, tradable=tradable)
    w2 = build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2, tradable=tradable,
        min_mv_rank=None, min_amt_rank=None)
    np.testing.assert_array_equal(w.to_numpy(), w2.to_numpy())
    vals = w.to_numpy(dtype=float)
    assert np.isfinite(vals).all() and (vals >= 0).all()
    rs = vals.sum(axis=1)
    assert ((np.isclose(rs, 0.0, atol=1e-12))
            | (np.isclose(rs, 1.0, atol=1e-12))).all()
    assert (vals > 0).any()
    assert not ((vals > 0) & ~eff.to_numpy(dtype=bool)).any()

    wf = build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2, tradable=tradable,
        min_mv_rank=0.3, min_amt_rank=0.3, market_value=mv, amount=amount)
    efff = exq1_overlay_universe(
        universe, tradable=tradable, min_mv_rank=0.3, min_amt_rank=0.3,
        market_value=mv, amount=amount)
    held = wf.to_numpy(dtype=float) > 0
    assert held.any()
    assert not (held & ~efff.to_numpy(dtype=bool)).any()


def test_streaming_matches_batch_e2e():
    """E2E-2：合成面板 → 批量 vs 流式管线逐位一致。"""
    panel = build_panel(SCENARIOS["clean"])
    t_sub = min(60, panel.close.shape[0])
    n_sub = min(15, panel.close.shape[1])
    dates = pd.to_datetime(panel.dates[:t_sub])
    codes = panel.codes[:n_sub]
    df = pd.DataFrame(panel.factor[:t_sub, :n_sub], index=dates, columns=codes)
    industry = pd.Series(panel.industry[:n_sub], index=codes)
    mktcap = pd.DataFrame(
        np.tile(panel.mktcap[:n_sub], (t_sub, 1)), index=dates, columns=codes)
    pipe = FactorProcessingPipelineV2(PipelineV2Config())
    pipe.fit({'f1': df}, industry_data=industry, market_cap_data=mktcap,
             keep_intermediate=False)
    sub = pipe.factor_pipelines['f1']['static']
    batch = sub.transform(df)
    for window in (20, 7):
        stream = transform_pipeline_streaming(
            pipe, {'f1': df}, window=window)['f1']
        pd.testing.assert_frame_equal(stream, batch, check_exact=True)


def test_pit_mask_tradability_alignment_e2e():
    """E2E-3：合成面板 → tradability_inputs + pit_mask + alignment 联动。"""
    panel = build_panel(SCENARIOS["limit_heavy"])
    t_sub = min(40, panel.close.shape[0])
    n_sub = min(12, panel.close.shape[1])
    dates = pd.to_datetime(panel.dates[:t_sub])
    codes = _codes(panel, n_sub)

    def frame(arr):
        return pd.DataFrame(arr, index=dates, columns=codes)

    close = frame(panel.close[:t_sub, :n_sub])
    high = frame(panel.high[:t_sub, :n_sub])
    low = frame(panel.low[:t_sub, :n_sub])
    open_ = frame(panel.open[:t_sub, :n_sub])
    volume = frame(panel.volume[:t_sub, :n_sub])
    suspend = frame(panel.true_suspend[:t_sub, :n_sub])
    st = np.where(panel.is_st[:n_sub][None, :], "ST", "")
    name = pd.DataFrame(np.tile(st, (t_sub, 1)), index=dates, columns=codes)
    adj = frame(np.ones((t_sub, n_sub), dtype=float))
    inputs, meta = build_tradability_inputs(
        close=close, high=high, low=low, open_=open_, volume=volume,
        suspend=suspend, name=name, adj=adj, policy=TradabilityPolicy())
    assert np.array_equal(inputs.suspended,
                          panel.true_suspend[:t_sub, :n_sub])

    orig = pd.DataFrame(panel.factor[:t_sub, :n_sub],
                        index=dates, columns=codes)
    list_date = pd.Series({
        codes[0]: dates[t_sub // 3], codes[1]: dates[0], codes[2]: pd.NaT})
    masked, stats = apply_pre_listing_mask(
        {"f": orig}, list_date, enabled=True)
    m = masked["f"]
    cut = dates[t_sub // 3]
    assert m.loc[m.index < cut, codes[0]].isna().all()
    right = m.loc[m.index >= cut, codes[0]]
    expect = orig.loc[orig.index >= cut, codes[0]]
    assert ((right == expect) | (right.isna() & expect.isna())).all()
    assert stats["factors"]["f"]["masked_cells"] > 0

    r, rmeta = build_aligned_returns(inputs.close, inputs.open_, "next_open")
    assert r.shape == inputs.close.shape
    assert np.isnan(r[0]).all() and np.isnan(r[-1]).all()
    exp = inputs.open_[2:] / inputs.open_[1:-1] - 1.0
    mid = r[1:-1]
    assert ((mid == exp) | (np.isnan(mid) & np.isnan(exp))).all()
    assert rmeta.get("price_basis") == "open"
    assert validate_pit("next_open", "before_close", 0) == "declared_ok"
    with pytest.raises(PITViolationError):
        validate_pit("same_close", "close", 0)
```

> E2E-2 若合成 `panel.factor` 尾部全 NaN 行触发 fit 边界问题，Step 9 实测后可在不改变断言语义下取 `t_sub = min(60, max(10, T - 5))` 并记录（见 §7 R6-2）。

### 2.4 `scripts/verify_all.py`（I-11）

**`TOOLS` 与模块 docstring**：`TOOLS` 扩为 9 项；docstring 增补三族 schema 与文件/命令约定（新脚本以 `--out`/`--output-json` 指向 `--reports-dir` 即可纳入；`collect` 按 schema 而非文件名识别）。

```python
TOOLS = (
    "verify_capacity_impact", "verify_stat_evidence",
    "verify_portfolio_backtest", "contract_gate",
    "verify_pipeline_streaming", "verify_runtime_memory",
    "p056_multiday_capacity", "p057_regime_capacity", "p058_exq1_overlay",
)

__all__ = ["TOOLS", "normalize_report", "collect", "merge_status", "main"]


def _checks_from_payload(payload, tool):
    """p05x 对账 schema：要求非空 checks 列表；不合法 → None（跳过）。"""
    checks = payload.get("checks")
    if not isinstance(checks, list) or not checks:
        return None
    out = dict(payload)
    out["tool"] = tool
    out.setdefault("artifacts", [])
    return out


def normalize_report(payload):
    """多族报告 → 带 tool/checks(或 status) 的浅拷贝；未知/畸形 → None。"""
    if not isinstance(payload, dict):
        return None
    tool = payload.get("tool")
    if isinstance(tool, str) and tool:
        return payload                       # legacy 路径优先（旧 4 脚本）
    meta = payload.get("meta")
    meta = meta if isinstance(meta, dict) else {}
    if meta.get("p058") is True:
        return _checks_from_payload(payload, "p058_exq1_overlay")
    if meta.get("p056") is True:
        return _checks_from_payload(payload, "p056_multiday_capacity")
    if meta.get("p057") is True:
        return _checks_from_payload(payload, "p057_regime_capacity")
    if meta.get("p047") is True:
        gate = payload.get("gate")
        if not isinstance(gate, dict):
            return None
        checks = [{"id": "gate_pass", "ok": gate.get("pass") is not False}]
        cases = payload.get("cases")
        if isinstance(cases, dict):
            for w in sorted(cases, key=str):
                case = cases[w]
                status = case.get("status") if isinstance(case, dict) else None
                checks.append({"id": "case_%s" % w, "ok": status != "error"})
        out = dict(payload)
        out["tool"] = "verify_runtime_memory"
        out["checks"] = checks
        out["status"] = "fail" if any(not c["ok"] for c in checks) else "pass"
        out.setdefault("artifacts", [])
        return out
    if all(k in payload for k in ("mode", "panel", "config")):
        if "equivalence_pass" in payload:
            ok = bool(payload.get("equivalence_pass"))
            out = dict(payload)
            out["tool"] = "verify_pipeline_streaming"
            out["checks"] = [{"id": "equivalence_pass", "ok": ok}]
            out["status"] = "pass" if ok else "fail"
            out.setdefault("artifacts", [])
            return out
        gate = payload.get("gate")
        if isinstance(gate, dict) and ("pass" in gate or "ratio_pass" in gate):
            checks = []
            for key in ("pass", "ratio_pass"):
                if key in gate:
                    checks.append({"id": "gate_%s" % key,
                                   "ok": gate.get(key) is not False})
            out = dict(payload)
            out["tool"] = "verify_pipeline_streaming"
            out["checks"] = checks
            out["status"] = "pass" if all(c["ok"] for c in checks) else "fail"
            out.setdefault("artifacts", [])
            return out
    return None
```

**`collect` 修改**：

```python
def collect(reports_dir):
    root = Path(reports_dir)
    found = {}
    if not root.exists():
        return found
    for path in sorted(root.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        normalized = normalize_report(payload)
        if normalized is None:
            continue
        tool = normalized.get("tool")
        if not tool:
            continue
        normalized["_path"] = str(path)
        normalized["_mtime"] = path.stat().st_mtime_ns
        if tool not in found or normalized["_mtime"] >= found[tool]["_mtime"]:
            found[tool] = normalized
    return found
```

- `_status` / `merge_status` / `main` 本体不变；`missing` 随 `TOOLS` 自动扩为 9 项；summary 顶层字段与退出码语义不变。

### 2.5 `tests/test_verify_all.py`（I-12）

**更新既有**（模块顶部 `TOOLS = _MOD.TOOLS`）：
- `test_t390_36_aggregate`：
  - `written = {"verify_capacity_impact", "verify_stat_evidence", "verify_portfolio_backtest"}`
  - `assert summary["missing"] == [t for t in TOOLS if t not in written]`
  - `assert "contract_gate" in summary["missing"]`
  - `len(summary["tools"]) == 3`、`tools[0]["sha8"]` 等保持。
- `test_t390_37_missing_tolerance`：
  - `written = {"verify_capacity_impact", "verify_stat_evidence"}`
  - `assert summary["missing"] == [t for t in TOOLS if t not in written]`
  - `assert [item["tool"] for item in summary["tools"]] == ["verify_capacity_impact", "verify_stat_evidence"]`
- T390-38 / T390-41 不改。

**新增（T059-13a~e）**：
- `test_t059_p058_p056_p057_schema_normalized`：写三族最小 payload（`meta.p058/p056/p057` + 非空 `checks`，文件名任意），断言被 `collect` 识别、`n_checks == len(checks)`、全 ok → `status='pass'`、`overall='pass'`；再加一个 `ok=False` 报告 → `overall='fail'` 且 `main` 返回 1。
- `test_t059_streaming_schema_normalized`：equivalence payload（`mode/panel/config/equivalence_pass` True→pass、False→fail）；baseline/streaming gate payload（`gate={'pass': None, 'ratio_pass': False}` → fail；`ratio_pass=None` → pass）。
- `test_t059_runtime_memory_schema_normalized`：`meta.p047=True` + `cases` 含 `ok/skipped` + `gate.pass=None` → pass；`cases` 含 `status='error'` 或 `gate.pass=False` → fail。
- `test_t059_unknown_schema_skipped_and_legacy_priority`：未知 dict 跳过；`tool='contract_gate'` + `meta.p058=True` 仍按 legacy `contract_gate`；`meta.p058=True` 但 `checks` 缺失/空列表/非 list 被跳过。
- `test_t059_tools_registry_guard`：`len(TOOLS) == 9`；前 4 项顺序 `("verify_capacity_impact","verify_stat_evidence","verify_portfolio_backtest","contract_gate")`；5 新工具名齐全且无重复。

### 2.6 台账与文档（I-13/I-14）

- `docs/PROGRESS.md` P-059 行：Step 9-10 收口后状态 `in-progress → done` + 实测证据（收集数、耗时、回归读数、审计结论）。
- `docs/PROJECT_STATUS.md` §2 优先级视图：同步 P-059 完成（Step 9-10 后回填）；**保留** `P-001 ~ P-055` 历史守卫字样。
- 不升版本：`pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / `README.md` / `CHANGELOG.md` 零改动。

### 2.7 Step 10 审计补丁（相对 §2.1/§2.3/§2.4/§2.5 快照的差异）

> §2.1/§2.3/§2.4/§2.5 代码块为 Step 9 落盘快照；下表为 Step 10 独立只读审计（视角 A 代码 / 视角 B 文档门禁）发现经主会话回源核验后、由实现侧执行的补丁，**实际文件以本节为准**（审计者不修复，ADD 单向权限）。

| # | 文件 | 补丁 | 审计项（级别） |
|---|---|---|---|
| D9-2 | `tests/invariants/pit_mask.py` | stats `before`/`after` 改为与独立计数 `count_nonzero(~isnan)` 逐项比对（原先 `before - after == masked_cells` 与生产 `backtest/pit_mask.py:207` 同源，恒真无判别力；`masked_cells` 独立计数比对保留） | A-1（P2） |
| D9-3 | `tests/invariants/overlay.py` | 行和 `np.isclose` 显式 `rtol=0.0`（默认 `rtol=1e-5` 使实际容差为 1e-5，与声明 atol 1e-12 不符） | A-6（P3） |
| D9-4 | `tests/invariants/streaming.py` | 增非退化守卫 `np.isfinite(a).any()`（两路全 NaN 时 NaN-aware 比较会空过） | A-5（P3） |
| D9-5 | `tests/invariants/report.py` | markdown 断言改为表头行 `"| factor | " + " | ".join(REQUIRED_ASSUMPTION_KEYS) + " |"` 与 `f1` 行（原先 `key in md` 由 `## 口径说明` 固定文本满足，属弱断言） | A-4（P3） |
| D9-6 | `tests/invariants/tradability_inputs.py` | 增 `inputs.dates` 与 `dates.strftime("%Y-%m-%d")` 逐项对齐（生产 `dates_arr` 为字符串数组，故按字符串比对） | A-7（P3） |
| D9-7 | `tests/invariants/tradability_loader.py` | 目标行 `src_index[::-1][: max(5, T-5)]` → `src_index[::-1][:20]`（对齐 DESIGN §3.1 I19 口径） | A-7 / B-5（P3） |
| D9-8 | `tests/integration/test_new_modules_e2e.py` | E2E-1 抽出 `_assert_overlay_weights`（非负 / 行和 `rtol=0.0` / 非退化 / 持仓⊆eff / 剔除 `rank<=exclude_frac` 独立重算），默认与 0.3 下限两口径均执行，并补下限秩独立重算；E2E-3 增 `inputs.dates` / `inputs.codes` / `masked.index` / `masked.columns` 三阶段索引一致断言 | A-2 / A-3 / B-6（P2 / P3） |
| D9-9 | `scripts/verify_all.py` | legacy 分支 `return payload` → `return dict(payload)`（内容原样、浅拷贝；`collect` 不再就地写 `_path`/`_mtime`，满足 DESIGN §3.4「浅拷贝、不修改原 dict」） | A-8 / B-2（P2） |
| D9-10 | `tests/test_verify_all.py` | 新增 `test_t059_all_tools_present_strict_pass`（9 工具齐备 + `--strict` → exit 0、`missing == []`） | B-3（P2） |
| D9-11 | `tests/invariants/test_registry.py` | 模块 docstring「12 条」→「20 条」 | A-10 / B-8（P3） |

**未处置（登记为观察项，不阻塞本批）**：legacy payload `"artifacts": null` 时 `setdefault` 不生效、`main` 遍历 `None` 崩溃（既有 legacy 行为，真实工件 `artifacts` 均为 list，见 CHECKLIST §11 探针）；I13/I14/I16/I18/I19 无变异负例（已在 CHECKLIST §10 登记）。

---

## 3. 红→绿计划（Step 9）

| 阶段 | 动作 | 预期红 | 转绿条件 |
|---|---|---|---|
| R1（注册表） | 先改 `tests/invariants/test_registry.py`（20 + 覆盖测试），不加 8 文件 | `2 failed`（`len==12`、新覆盖缺失），`run_all` 仍 14 收集 | 新增 8 文件后 `pytest -q tests/invariants` → 20 条 + 2 自检 + 覆盖 = 23 passed |
| R2（verify_all） | 先写 `tests/test_verify_all.py` 新用例（T059-13a~e）并更新 T390-36/37 期望，不改 `verify_all.py` | 新增用例失败（缺 `normalize_report`/新工具不识别/missing 不符） | 改 `scripts/verify_all.py` 后 `pytest -q tests/test_verify_all.py` 全绿 |
| R3（E2E+不变量守护） | 增 E2E 文件并运行 | 若红 → 暴露存量实现缺陷（登记，不静默改生产）；预期直接绿（守护性质） | 3 组 E2E passed；若首次即绿记录为守护用例 |
| R4（回归） | `ruff check .` + 定向（invariants/integration/verify_all/P-054/P-058 台账守卫）+ 全量回归（分段覆盖） | — | `ruff` 绿；定向全绿；全量 0 新增失败（基线 2725/36/0；收集数 **+18**：invariants +9 / E2E +3 / verify_all +6（含 Step 10 追加 strict 全齐 1 例），按实际收集记录） |

---

## 4. 验收矩阵映射（T059 → 测试节点）

| T059 | 落点（node） |
|---|---|
| T059-1 | `tests/invariants/test_registry.py::test_registry_unique_and_nonempty`、`test_new_invariant_coverage`、`test_invariant[I13..I20]` |
| T059-2~9 | `tests/invariants/test_registry.py::test_invariant[I13_overlay_weights_domain]` … `[I20_execution_alignment_identity]`（参数化） |
| T059-10 | `tests/integration/test_new_modules_e2e.py::test_overlay_e2e_from_synthetic_panel` |
| T059-11 | `tests/integration/test_new_modules_e2e.py::test_streaming_matches_batch_e2e` |
| T059-12 | `tests/integration/test_new_modules_e2e.py::test_pit_mask_tradability_alignment_e2e` |
| T059-13 | `tests/test_verify_all.py::test_t390_36_aggregate`、`test_t390_37_missing_tolerance`、`test_t059_*`（5 项） |
| T059-14 | `tests/test_p054_real_artifact_closure.py::test_legacy_leftovers_closed`、`tests/test_p058_exq1_overlay.py::test_version_3190_and_guards`、`tests/test_synthetic_panel.py`、`pytest -q tests/integration`（既有 34 + 3）、`ruff check .`、全量回归 |

---

## 5. 保护面与回退点

- **保护面（零改动/允许的改动）**：允许改动文件白名单 = `tests/invariants/{__init__,overlay,streaming,pit_mask,alignment,report,tradability_inputs,tradability_loader,execution_shell_alignment,test_registry}.py`、`tests/integration/test_new_modules_e2e.py`、`scripts/verify_all.py`、`tests/test_verify_all.py`、`spec/p059-…/*`、`docs/PROGRESS.md`、`docs/PROJECT_STATUS.md`。其余文件不得改（生产源码、`tests/synthetic/*`、版本 pin、锚点/缓存键、其它测试）。
- **回退点**：① 删除 8 个不变量文件 + 还原 `test_registry.py`；② 删除 E2E 文件；③ `git checkout -- scripts/verify_all.py tests/test_verify_all.py`。无数据迁移、无生产回滚。
- **硬不变式**：`git diff --name-only` 仅含白名单；版本 3.19.0；锚点 `597979DC…` 不变；缓存键 `v2.4.0-cache` 不变。

---

## 6. 低效操作排除

| 潜在低效 | 排除措施 |
|---|---|
| 不变量重复构建 120×60 面板 | 复用 `registry.get_panel` 场景缓存；单条内部只做一次构建 |
| I14/E2E-2 在 120×60 上 fit 管线超预算 | 子样本 `60×15`、`keep_intermediate=False`；实测超 300 ms 再缩子样本或改 `t_sub=T-5`（R6-2） |
| I18 逐日规则全量 120 日开销 | 子样本 `40×12` |
| 每模块重复实现 DataFrame 构造 | 单文件内 `_frames`/`_codes` 私有助手；不新增共享模块避免改动生产/测试基础设施 |
| `verify_all` 每次重读全目录大文件 | 仅读 `*.json` 顶层；浅拷贝不落盘；保持既有 `glob` 规模 |
| E2E 重复 fit 同一管线 | 每个 E2E 独立 fit 一次（测试隔离优先）；不引入 session fixture 以免污染其它测试 |

---

## 7. Step 6 复核记录（2026-12-16，同基座只读复核）

**结论：PASS_WITH_FIXES（0×P1 / 1×P2 / 4×P3，全部处置）**。

| # | 级别 | 发现 | 证据 | 处置 |
|---|---|---|---|---|
| R6-1 | P2 | E2E-1 原「`min_mv_rank=None` 与默认调用逐位一致」若两调用 `tradable` 参数不一致必红（`tradable` 影响有效域） | DESIGN §3.3；`backtest/overlay.py` | 已改为两调用均传相同 `tradable`，仅显式 `min_mv_rank=None, min_amt_rank=None` 与缺省对比 |
| R6-2 | P3 | 合成 `panel.factor` 尾部 `H=5` 行可能全 NaN，`FactorProcessingPipelineV2.fit` 边界待实测 | `tests/synthetic/panel.py` L233-248 | IMPLEMENTATION §2.3/§6 已登记 Step 9 实测后按需取 `t_sub=min(60, max(10, T-5))`，断言不变 |
| R6-3 | P3 | `pit_mask` lookup 以 `str(key)` 归一化；断言列键须统一字符串 | `backtest/pit_mask.py` L147-155 | I15/E2E-3 键统一 `str(code)` |
| R6-4 | P3 | `verify_all` p05x 若空 `checks` 会被 `all([])=True` 误判 pass；legacy `tool` 路径须优先 | `scripts/verify_all.py` L42-47 | `normalize_report`：`tool` 优先；p05x 要求非空 checks 否则跳过；T059-13 覆盖 |
| R6-5 | P3 | I18 无 `prev_close0` 时 `ref[0]=NaN`，且 `ref` 依赖 adj=1/两位小数 close | `backtest/tradability_inputs.py` L286-305 | 断言仅比较 `ref[1:]`（atol 1e-9，NaN-aware） |

**已核对通过**：I13 与 overlay 语义（`backtest/overlay.py` L42-110）；I14 `fit(..., keep_intermediate=False)` 与 `factor_pipelines['f1']['static']` 结构（`pipelines_v2.py` L1026-1102；`test_p018_streaming.py` L69-93）；I16 `_safe_ratio` 口径（`alignment.py` L80-95）；I17 必需键/词表（`report.py` L20-35、L54-113）；I19 `_take_codes/_take_bool` 签名（`tradability_loader.py` L63-83）与 `TradabilitySpec` 默认（L227-237）；I20 totals 键集（`execution/shell/alignment.py` L78-96）；`test_verify_all.py` 既有 T390-36/37/38/41 断言位置（L35-87）；测试白名单与既有 34 集成例（`tests/integration/`）。

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 5 初稿：I-1~I-15 落点、I13~I20 与 test_registry 代码骨架、E2E 3 组全文、`verify_all` 双 schema 实现、`test_verify_all` 更新/新增、红→绿计划、验收矩阵映射、保护面/回退点、低效排除 |
| 1.1 | 2026-12-16 | Step 6 复核回填：PASS_WITH_FIXES（0×P1 / 1×P2 / 4×P3 已处置，见 §7）；修正 E2E-1 `tradable` 对比口径；登记 factor 尾部 NaN 风险与 `str(code)` 键口径；状态 verified |
| 1.2 | 2026-12-16 | Step 9 回填：**D9-1** `tests/invariants/__init__.py` 需导入 8 个新模块（否则不注册，首轮绿阶段暴露并修复）；I-9/§5 白名单同步；R6-2 未触发（尾部 NaN 行 fit 正常）；实测：invariants 红 2F/13P → 绿 23P/1.29 s；verify_all 红 4F/5P → 绿 9P/0.15 s；integration 37P/10.37 s；ruff 绿（复测 1.21 s / 0.11 s / 8.80 s）；定向 28P/3.77 s；synthetic 6P/0.47 s；全量分段 **2737 passed / 36 skipped / 0 failed**（192 文件全覆盖；collect 2767 / 运行期 nodes 2773；较 P-058 读数 2725/36/0 为 +12 passed） |
| 1.3 | 2026-12-16 | Step 10 独立只读审计（双视角子代理）回填与实现侧补丁：新增 §2.7 **D9-2~D9-11**（pit_mask 独立 before/after 计数、overlay 行和 `rtol=0.0`、streaming 非退化守卫、report 表头/行断言、I18 `dates` 对齐、I19 `[:20]`、E2E-1/E2E-3 断言补齐、verify_all legacy 浅拷贝、strict 全齐用例、docstring）；§2 快照口径声明；头部落地文件补 `tests/invariants/__init__.py`；R4 收集数订正 `+10` → `+18`；状态 verified；注：CHECKLIST §10 O-3 已于审计后定位（P-058 后提交 `ac8280e` 删 5 测，2755→2750 收集，非本批改动） |
