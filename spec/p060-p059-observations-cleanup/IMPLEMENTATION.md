# 实施：P-059 观察项小清理批（P-060）

---
id: p060-p059-observations-cleanup-IMPLEMENTATION
type: implementation
version: 1.2
status: verified
date: 2026-12-17
depends: [p060-p059-observations-cleanup-DESIGN, p060-p059-observations-cleanup-RESEARCH]
upstream: [p059-test-coverage-new-modules-CHECKLIST]
---

> **基于设计**：[DESIGN.md](./DESIGN.md) **v1.1**（D1~D7 / INV-1~INV-8 / T060-1~8）
> **基于调研**：[RESEARCH.md](./RESEARCH.md) **v1.1**（U-1=A / U-2=A / U-3=B / U-4=A）
> **档位**：T1；**版本**：**不升版本**（保持 3.19.0）
> **落地文件（Step 9 执行）**：修改 `scripts/verify_all.py`、`tests/test_verify_all.py`、`tests/invariants/overlay.py`、`tests/invariants/alignment.py`、`CHANGELOG.md`、`docs/PROJECT_STATUS.md`、`docs/SPEC_COMPLIANCE.md`、`docs/PROGRESS.md`；新增 `tests/invariants/test_invariant_sensitivity.py`、`docs/dev-log/DEV-LOG-2026-12-16.md`、`spec/p060-p059-observations-cleanup/{RESEARCH,DESIGN,IMPLEMENTATION,CHECKLIST}.md`。**零生产源码改动**（`backtest/*`、`streaming.py`、`modules/`、`pipelines_v2.py` 零 diff）
> **快照口径**：§2 代码块为 **Step 5 拟落盘快照**（Step 9 已按此落盘，含 S8-1/S8-2 同步）；红→绿实测读数见 §3.1「Step 9 实测回填」

---

## 1. 落点

| # | 文件 | 位置 | 改动 |
|---|---|---|---|
| I-1 | `scripts/verify_all.py` | 修改 | 新增私有 `_normalize_artifacts(out)`；`normalize_report` 4 类返回路径（legacy / `_checks_from_payload` / runtime `p047` / streaming×2）统一窄归一 `artifacts` 非 list → `[]`；`collect`/`main`/`TOOLS`/`__all__` 零改动（D1） |
| I-2 | `tests/test_verify_all.py` | 修改 | 顶部增 `normalize_report = _MOD.normalize_report`；追加 T060-1 3 例（`test_t060_o1_normalize_artifacts_non_list` / `test_t060_o1_new_schemas_artifacts_null` / `test_t060_o1_main_legacy_null_no_crash`），既有 10 例语义不改（D2/D6） |
| I-3 | `tests/invariants/overlay.py` | 修改 | 新增 `from scipy.stats import rankdata`、私有 `_independent_rank_pct(frame)`；`check_i13` 末尾追加独立平均秩锚点（`anchor_rank_violation`），原 pandas rank 断言保留（D3，O-5） |
| I-4 | `tests/invariants/alignment.py` | 修改 | 新增 `_ANCHOR_CLOSE` / `_ANCHOR_OPEN` / `_ANCHOR_RET` / `_ANCHOR_GAP` 常量；`check_i16` 末尾追加 `np.allclose(rtol=0, atol=1e-12, equal_nan=True)` 常量锚点（`anchor same_close mismatch` / `anchor gap mismatch`），原断言保留（D3，O-5） |
| I-5 | `tests/invariants/test_invariant_sensitivity.py` | 新建 | I13/I14/I16/I18/I19 各 1 条 monkeypatch 变异负例（5 例，D2，O-2）；`tests/invariants` 收集 23 → 28 |
| I-6 | `docs/dev-log/DEV-LOG-2026-12-16.md` | 新建 | P-060 本批条目 + P-056~P-059 回溯 4 条摘要（D4，U-3=B） |
| I-7 | `CHANGELOG.md` | 修改 | 顶部插入 `## 未发版 — P-059 观察项小清理批（P-060）(未发版/不升版本, 2026-12-16)`（概览/变更/可见变化/历史批次指针回填）；既有 `## v3.19.0` 段末追加 1 行 P-058 规范指针；其余既有段落零改动（D4） |
| I-8 | `docs/PROJECT_STATUS.md` / `docs/SPEC_COMPLIANCE.md` | 修改 | D5 台账 7 处精确替换（§2.7） |
| I-9 | `docs/PROGRESS.md` / `spec/p060-p059-observations-cleanup/` | 修改/新建 | P-060 行链接（RESEARCH/DESIGN/IMPLEMENTATION/CHECKLIST）与收口证据；四文档（D7） |
| I-10 | 保护面 | 零改动 | 生产源码（`backtest/*`、`streaming.py`、`modules/`、`pipelines_v2.py`）、`tests/synthetic/*`、版本 pin（3.19.0）、锚点 `597979DC…`、缓存键 `v2.4.0-cache`、`out/` 工件、`tests/integration` 37 例 |

---

## 2. 代码与配置

### 2.1 `scripts/verify_all.py`（I-1，D1）

新增私有辅助（位于 `_checks_from_payload` 之前，**不进 `__all__`**）：

```python
def _normalize_artifacts(out):
    """浅拷贝 out 并把非 list 的 artifacts 归一为 []（缺失/null/标量/dict）。"""
    if not isinstance(out.get("artifacts"), list):
        out["artifacts"] = []
    return out
```

4 类返回路径替换（其余函数体/常量/导出零改动）：

```python
def _checks_from_payload(payload, tool):
    """p05x 对账 schema：要求非空 checks 列表；不合法 → None（跳过）。"""
    checks = payload.get("checks")
    if not isinstance(checks, list) or not checks:
        return None
    out = dict(payload)
    out["tool"] = tool
    return _normalize_artifacts(out)          # 原：out.setdefault("artifacts", []); return out
```

```python
    # normalize_report 内部
    if isinstance(tool, str) and tool:
        return _normalize_artifacts(dict(payload))  # legacy 优先；artifacts 非 list → []
    ...
    # runtime p047 分支
    out["tool"] = "verify_runtime_memory"
    out["checks"] = checks
    out["status"] = "fail" if any(not c["ok"] for c in checks) else "pass"
    return _normalize_artifacts(out)            # 原：out.setdefault("artifacts", []); return out
    ...
    # streaming 等价分支
    out["status"] = "pass" if ok else "fail"
    return _normalize_artifacts(out)            # 原：out.setdefault("artifacts", []); return out
    ...
    # streaming gate 分支
    out["status"] = "pass" if all(c["ok"] for c in checks) else "fail"
    return _normalize_artifacts(out)            # 原：out.setdefault("artifacts", []); return out
```

**签名一致性**：`normalize_report(payload)` 签名/返回值语义与 DESIGN §3.1 一致 ✅；`__all__` 保持 `["TOOLS", "normalize_report", "collect", "merge_status", "main"]`；`collect`/`main`/`TOOLS`/`merge_status` 与 summary/退出码零改动。

### 2.2 `tests/test_verify_all.py`（I-2，D2/D6）

顶部别名（L12-16 区）：

```python
collect = _MOD.collect
merge_status = _MOD.merge_status
main = _MOD.main
normalize_report = _MOD.normalize_report
TOOLS = _MOD.TOOLS
```

文件末尾追加（T060-1，3 例，全部用 `_write_raw` 显式写 null；不用 `_report()` 的 `artifacts or []`）：

```python
def test_t060_o1_normalize_artifacts_non_list():
    base = {"tool": "verify_capacity_impact",
            "checks": [{"id": "c1", "ok": True}]}
    for value in (None, "x", {"a": 1}, 3):
        payload = dict(base, artifacts=value)
        out = normalize_report(payload)
        assert out["artifacts"] == []
        assert payload["artifacts"] == value  # 浅拷贝：不修改入参
    payload = dict(base)  # 缺失 artifacts 键
    assert normalize_report(payload)["artifacts"] == []
    keep = [{"path": "a.json", "sha256": "ab" * 32}]
    assert normalize_report(dict(base, artifacts=keep))["artifacts"] == keep
    assert normalize_report(dict(base, artifacts=[]))["artifacts"] == []


def test_t060_o1_new_schemas_artifacts_null(tmp_path):
    payloads = {
        "p058": {"meta": {"p058": True},
                 "checks": [{"id": "c1", "ok": True}],
                 "artifacts": None},
        "p047": {"meta": {"p047": True},
                 "cases": {"1": {"status": "ok"}},
                 "gate": {"pass": None}, "artifacts": None},
        "eq": {"mode": "equivalence", "panel": {}, "config": {},
               "equivalence_pass": True, "artifacts": None},
        "gate": {"mode": "baseline", "panel": {}, "config": {},
                 "gate": {"pass": None}, "artifacts": None},
    }
    for key, payload in payloads.items():
        out = normalize_report(payload)
        assert out is not None, key
        assert out["artifacts"] == [], key
        assert payload["artifacts"] is None, key
    no_key = {"meta": {"p058": True}, "checks": [{"id": "c1", "ok": True}]}
    assert normalize_report(no_key)["artifacts"] == []
    d = tmp_path / "dir"
    d.mkdir()
    _write_raw(d, "p058.json", payloads["p058"])
    _write_raw(d, "p047.json", payloads["p047"])
    _write_raw(d, "eq.json", payloads["eq"])
    reports = collect(d)
    assert set(reports) == {"p058_exq1_overlay", "verify_runtime_memory",
                            "verify_pipeline_streaming"}
    assert all(row["artifacts"] == [] for row in reports.values())


def test_t060_o1_main_legacy_null_no_crash(tmp_path):
    _write_raw(tmp_path, "legacy_null.json", {
        "tool": "verify_capacity_impact",
        "checks": [{"id": "c1", "ok": True}],
        "artifacts": None,
    })
    out = tmp_path / "summary.json"
    code = main(["--reports-dir", str(tmp_path), "--out", str(out)])
    assert code == 0
    summary = json.loads(out.read_text(encoding="utf-8"))
    rows = {row["tool"]: row for row in summary["tools"]}
    assert summary["overall"] == "pass"
    assert rows["verify_capacity_impact"]["status"] == "pass"
    assert rows["verify_capacity_impact"]["n_artifacts"] == 0
    assert rows["verify_capacity_impact"]["sha8"] == []
```

### 2.3 `tests/invariants/overlay.py`（I-3，D3，O-5 I13）

```python
import numpy as np
import pandas as pd
from scipy.stats import rankdata

from backtest.overlay import build_exq1_overlay_weights, exq1_overlay_universe

from .registry import Invariant, register
```

```python
def _independent_rank_pct(frame):
    """独立平均秩（scipy rankdata；不依赖 pandas rank，作为 O-5 独立锚点）。"""
    arr = frame.to_numpy(dtype=float)
    out = np.full(arr.shape, np.nan)
    for i in range(arr.shape[0]):
        row = arr[i]
        valid = np.isfinite(row)
        n = int(valid.sum())
        if n:
            out[i, valid] = rankdata(row[valid], method="average") / n
    return out
```

`check_i13` 末尾（原 `exclude_violation` 检查之后、`return True` 之前）追加：

```python
    ind_mv = _independent_rank_pct(mv.where(universe))
    ind_amt = _independent_rank_pct(amount.where(universe))
    ind_excl = _independent_rank_pct(factor.where(valid))
    bad = held & ((ind_mv <= 0.3) | (ind_amt <= 0.3) | (ind_excl <= 0.2))
    if bad.any():
        return False, "anchor_rank_violation first_bad=%s" % (
            tuple(int(v) for v in np.argwhere(bad)[0]),)
    return True, ("overlay domain/rowsum/floor/exclude ok (rows=%d); "
                  "independent_rank anchor ok") % len(w)
```

### 2.4 `tests/invariants/alignment.py`（I-4，D3，O-5 I16）

```python
# O-5 独立锚点：3×2 手工常量面板（期望值为硬编码十进制，不复制生产公式）
_ANCHOR_CLOSE = np.array([[10.0, 20.0],
                          [11.0, 20.0],
                          [12.1, 18.0]])
_ANCHOR_OPEN = np.array([[10.0, 19.0],
                         [10.5, 21.0],
                         [12.0, 17.5]])
_ANCHOR_RET = np.array([[np.nan, np.nan],
                        [0.1, 0.0],
                        [0.1, -0.1]])
_ANCHOR_GAP = np.array([[0.05, 0.05],
                        [0.09090909090909091, -0.125]])
```

`check_i16` 末尾（原 lookahead 断言之后、`return True` 之前）追加：

```python
    r_anchor, _ = build_aligned_returns(_ANCHOR_CLOSE, _ANCHOR_OPEN, "same_close")
    if not np.allclose(r_anchor, _ANCHOR_RET, rtol=0.0, atol=1e-12,
                       equal_nan=True):
        return False, "anchor same_close mismatch"
    g_anchor = compute_overnight_gap(_ANCHOR_CLOSE, _ANCHOR_OPEN)
    if not np.allclose(g_anchor, _ANCHOR_GAP, rtol=0.0, atol=1e-12,
                       equal_nan=True):
        return False, "anchor gap mismatch"
    return True, ("alignment same_close/gap identity + no-lookahead ok; "
                  "anchor constants ok")
```

### 2.5 `tests/invariants/test_invariant_sensitivity.py`（I-5，D2，O-2，新文件全文）

```python
# -*- coding: utf-8 -*-
"""P-060 T060-2：I13/I14/I16/I18/I19 变异负例（断言敏感性验证）。"""
import numpy as np

from tests.invariants import (
    alignment as alignment_inv,
    get_panel,
    overlay as overlay_inv,
    streaming as streaming_inv,
    tradability_inputs as ti_inv,
    tradability_loader as tl_inv,
)


def test_i13_sensitivity(monkeypatch):
    panel = get_panel("limit_heavy")
    ok, _ = overlay_inv.check_i13(panel)
    assert ok is True
    orig = overlay_inv.build_exq1_overlay_weights

    def _mutated(*args, **kwargs):
        return orig(*args, **kwargs) * 2.0

    monkeypatch.setattr(overlay_inv, "build_exq1_overlay_weights", _mutated)
    ok, detail = overlay_inv.check_i13(panel)
    assert ok is False
    assert "row_sum_bad" in detail


def test_i14_sensitivity(monkeypatch):
    panel = get_panel("clean")
    ok, _ = streaming_inv.check_i14(panel)
    assert ok is True
    orig = streaming_inv.transform_static_streaming

    def _mutated(*args, **kwargs):
        return orig(*args, **kwargs) + 1.0

    monkeypatch.setattr(streaming_inv, "transform_static_streaming", _mutated)
    ok, detail = streaming_inv.check_i14(panel)
    assert ok is False
    assert "first_diff=" in detail


def test_i16_sensitivity(monkeypatch):
    panel = get_panel("clean")
    ok, _ = alignment_inv.check_i16(panel)
    assert ok is True
    orig = alignment_inv.build_aligned_returns

    def _mutated(*args, **kwargs):
        r, info = orig(*args, **kwargs)
        arr = np.asarray(r, dtype=float).copy()
        arr[1:] += 0.01
        return arr, info

    monkeypatch.setattr(alignment_inv, "build_aligned_returns", _mutated)
    ok, detail = alignment_inv.check_i16(panel)
    assert ok is False
    assert "same_close first_diff=" in detail


def test_i18_sensitivity(monkeypatch):
    panel = get_panel("limit_heavy")
    ok, _ = ti_inv.check_i18(panel)
    assert ok is True
    orig = ti_inv.build_tradability_inputs

    def _mutated(*args, **kwargs):
        inputs, meta = orig(*args, **kwargs)
        meta = dict(meta)
        meta["policy_defaulted"] = True
        return inputs, meta

    monkeypatch.setattr(ti_inv, "build_tradability_inputs", _mutated)
    ok, detail = ti_inv.check_i18(panel)
    assert ok is False
    assert "policy_defaulted=True" in detail


def test_i19_sensitivity(monkeypatch):
    panel = get_panel("clean")
    ok, _ = tl_inv.check_i19(panel)
    assert ok is True
    orig = tl_inv._take_codes

    def _mutated(*args, **kwargs):
        return orig(*args, **kwargs) + 1.0

    monkeypatch.setattr(tl_inv, "_take_codes", _mutated)
    ok, detail = tl_inv.check_i19(panel)
    assert ok is False
    assert "_take_codes first_diff=" in detail
```

### 2.6 文档 O-4（I-6/I-7，D4，U-3=B）

- **`docs/dev-log/DEV-LOG-2026-12-16.md`（新）**：标题 + front-matter（`id: dev-log-2026-12-16` / `type: framework` / `version: 1.0` / `status: verified` / `date: 2026-12-16` / `depends: [spec-compliance]` / `upstream: null`）；5 条（`---` 分隔）：P-060 本批（不预填 Step 9-10 读数，收口时追加）+ P-056/P-057/P-058/P-059 回溯摘要（内容按 DESIGN §3.4 固定要点：交付/关键读数/全量计数/CHECKLIST 状态/审计结论/`spec/p05x-…/` 指针）。
- **`CHANGELOG.md`**：在 `# 开发日志 (Changelog)` 与 `## v3.19.0 …` 之间插入标题 `## 未发版 — P-059 观察项小清理批（P-060）(未发版/不升版本, 2026-12-16)`，含 `### 概览` / `### 变更`（O-1/O-2/O-5/O-4/台账/测试 6 条）/ `### 可见变化` / `### 历史批次指针回填（P-056~P-059）`（4 行）；既有 `## v3.19.0` 段末追加 `- **规范指针**：[spec/p058-exq1-overlay-engineering/](spec/p058-exq1-overlay-engineering/)（RESEARCH / DESIGN / IMPLEMENTATION / CHECKLIST）。`；既有段落其余文字零删除、版本号零变更。

### 2.7 台账小漂移（I-8，D5）

| 文件 | 位置 | 现状（精确） | 改为 |
|---|---|---|---|
| `docs/PROJECT_STATUS.md` | L157 | `（P-001 ~ P-055）` | `（P-001 ~ P-055，现行至 P-060）`（保留 `'P-001 ~ P-055'` 子串） |
| `docs/PROJECT_STATUS.md` | L318 | `→ **P-018**（P3 远期）` | ✅ **P-018**（done，v3.18.0；`streaming.py` + T018 13 passed；不变量 I14） |
| `docs/PROJECT_STATUS.md` | L320 | `[ ] **转 P-029**（P2 pending，独立入口 + 默认关）` | ✅ **P-029**（done，2026-12-08 commit `5877094`，不升版本；[spec/p029-reverse-causality-diagnostics/](../spec/p029-reverse-causality-diagnostics/)） |
| `docs/PROJECT_STATUS.md` | L321 | `[ ] **转 P-030**（P3 pending，需独立立项；不接生产）` | ✅ **P-030**（done，2026-12-09；IPCA/贝叶斯收缩研究分支，DML 关闭、不接生产，不升版本 3.17.1；P-049 审计修复 done） |
| `docs/SPEC_COMPLIANCE.md` | L23 | `P-001 ~ P-049` | `P-001 ~ P-060` |
| `docs/SPEC_COMPLIANCE.md` | L56 | `ADR-001 ~ ADR-058` | `ADR-001 ~ ADR-062` |
| `docs/SPEC_COMPLIANCE.md` | L57 | `P-001 ~ P-049` | `P-001 ~ P-060` |

---

## 3. 红→绿计划（Step 9，F5 两读数块）

| 阶段 | 动作 | 命令 | 预期 |
|---|---|---|---|
| **红（O-1）** | 仅追加 `tests/test_verify_all.py` 顶部别名 + T060-1 三例（不改 `scripts/verify_all.py`） | `python -m pytest -q tests/test_verify_all.py` | 非零退出；预期 **3 failed / 10 passed**：`test_t060_o1_normalize_artifacts_non_list`（`assert None == []`）、`test_t060_o1_new_schemas_artifacts_null`（p058 `assert None == []`）、`test_t060_o1_main_legacy_null_no_crash`（`TypeError: 'NoneType' object is not iterable`，`scripts/verify_all.py` L164）；记录命令/退出码/关键失败行 |
| **绿（O-1）** | 按 §2.1 改 `scripts/verify_all.py` | `python -m pytest -q tests/test_verify_all.py` | 退出 0；**13 passed**；既有 10 例全绿 |
| **O-5（守护）** | 按 §2.3/§2.4 改 `tests/invariants/overlay.py` / `alignment.py` | `python -m pytest -q tests/invariants` | 退出 0；**23 passed**（锚点首跑预期绿，属守护性质，不伪造红）；若红核对常量/容差并记偏离 |
| **O-2（守护）** | 按 §2.5 新建 `tests/invariants/test_invariant_sensitivity.py` | `python -m pytest -q tests/invariants --durations=8` | 退出 0；**28 passed**（5 例首跑预期绿；若某条不敏感按 R-5 补强不变量并记 CHECKLIST 偏离）；`<5 s` 预算；记录耗时 |
| **文档/台账** | 按 §2.6/§2.7 落 dev-log / CHANGELOG / PROJECT_STATUS / SPEC_COMPLIANCE | `python -m pytest -q tests/test_p054_real_artifact_closure.py::test_legacy_leftovers_closed` + 文档 grep | 退出 0；**1 passed**；`'P-001 ~ P-055'` 子串、P/ADR 范围、CHANGELOG 新段与 5 个 spec 指针核验通过 |
| **收口验证** | 定向守卫 + synthetic + integration + ruff + 全量 + 保护面 | `ruff check .`；`python -m pytest -q tests/test_verify_all.py tests/invariants tests/test_synthetic_panel.py tests/integration`；`python -m pytest -q tests`；`git diff --name-only` | ruff `All checks passed!`；定向全绿（`tests/integration` 37 passed 不变）；全量 0 新增失败（基线 2738/36/0）；`git diff --name-only` 仅 D7 白名单；版本 3.19.0、锚点 `597979DC…`、缓存键 `v2.4.0-cache` 不变 |

> F5 适用边界：红阶段只对 O-1 代码改动适用；O-2/O-5 为既有行为的守护/锚点测试，首跑预期绿（如实记录，不伪造红）。Step 9 完成后在 §3 表下方回填实际命令输出与计数。

### 3.1 Step 9 实测回填（2026-12-17）

| 阶段 | 命令 | 结果 |
|---|---|---|
| 红（O-1） | `python -m pytest -q tests/test_verify_all.py` | exit 1；**3 failed, 10 passed in 0.64 s**；失败：`test_t060_o1_normalize_artifacts_non_list`（`assert None == []`）、`test_t060_o1_new_schemas_artifacts_null`（`AssertionError: p058` / `assert None == []`）、`test_t060_o1_main_legacy_null_no_crash`（`TypeError: 'NoneType' object is not iterable` @ `scripts/verify_all.py:164`） |
| 绿（O-1） | `python -m pytest -q tests/test_verify_all.py` | exit 0；**13 passed in 0.64 s**（既有 10 例 + 新增 3 例） |
| O-5 锚点（23 例） | `python -m pytest -q tests/invariants --durations=8` | exit 0；**23 passed in 3.53 s**（锚点首跑绿属守护性质；最慢 `I1_positions_valid_domain` 2.92 s，本轮负载波动；新增断言项 <0.005 s） |
| O-2 敏感度（28 例） | `python -m pytest -q tests/invariants --durations=8` | exit 0；**28 passed in 2.15 s**（`<5 s` 预算内；最慢 `I1_positions_valid_domain` 0.84 s、`test_i14_sensitivity` 0.77 s、`test_i13_sensitivity` 0.05 s、`test_i18_sensitivity` 0.01 s，其余 <0.005 s） |
| 定向守卫 + 版本 + synthetic | `python -m pytest -q tests/test_p054_real_artifact_closure.py::test_legacy_leftovers_closed tests/test_p058_exq1_overlay.py tests/test_p051_rho_step_integrity.py tests/test_p052_rho_step_multifactor.py tests/test_synthetic_panel.py` | exit 0；**64 passed in 6.20 s** |
| `tests/integration` | `python -m pytest -q tests/integration` | exit 0；**37 passed in 10.92 s** |
| 静态门禁 | `ruff check .` | exit 0；`All checks passed!` |
| 文档/台账核验 | Python 字符串核验 + `git diff --numstat` | guard_substr True/True；stale False×3；`P-001 ~ P-060` / `ADR-001 ~ ADR-062` True；CHANGELOG 新段匹配且 `spec/p05` 计数 6；dev-log 5 条目 + front-matter 齐全；`CHANGELOG.md` diff **29 additions / 0 deletions**（纯追加） |
| 保护面 | `git status --short` / `git diff --name-only` + 版本/锚点脚本 | 修改 8 文件全在白名单（CHANGELOG、PROGRESS、PROJECT_STATUS、SPEC_COMPLIANCE、scripts/verify_all.py、tests/invariants/{alignment,overlay}.py、tests/test_verify_all.py）；untracked 3 项（`docs/dev-log/DEV-LOG-2026-12-16.md`、`spec/p060-p059-observations-cleanup/`、`tests/invariants/test_invariant_sensitivity.py`）；版本 4 pin = 3.19.0；缓存键 `v2.4.0-cache`；锚点 SHA256 `597979DC…` 一致 |
| 全量回归 | `python -m pytest -q tests` | exit 0；**2746 passed, 36 skipped, 0 failed**（100 warnings，1174.49 s / 19:34；基线 2738 passed / 36 skipped / 0 failed + 8 新增 = 2746；+3 `test_verify_all`、+5 `invariants`） |

---

## 4. 验收矩阵映射（T060 → 测试节点）

| ID | 验收内容 | 测试节点 / 文件 |
|---|---|---|
| T060-1 | O-1 回归 3 例 + 既有 10 例 | `tests/test_verify_all.py::test_t060_o1_normalize_artifacts_non_list` / `::test_t060_o1_new_schemas_artifacts_null` / `::test_t060_o1_main_legacy_null_no_crash`；既有 `test_t390_*`/`test_t059_*` |
| T060-2 | O-2 变异负例 ×5 | `tests/invariants/test_invariant_sensitivity.py::test_i13_sensitivity` / `test_i14_sensitivity` / `test_i16_sensitivity` / `test_i18_sensitivity` / `test_i19_sensitivity` |
| T060-3 | O-4 文档项 | `docs/dev-log/DEV-LOG-2026-12-16.md`、`CHANGELOG.md`（新段 + P-058 指针行）、文档 grep |
| T060-4 | O-5 锚点 | `tests/invariants/overlay.py::check_i13`（独立秩）、`tests/invariants/alignment.py::check_i16`（常量面板）经 `test_registry.py::test_invariant[I13_…]` / `[I16_…]` 执行 |
| T060-5 | 台账小漂移 | `tests/test_p054_real_artifact_closure.py::test_legacy_leftovers_closed` + grep 7 处替换 |
| T060-6 | 定向全绿 + 预算 | `python -m pytest -q tests/test_verify_all.py tests/invariants --durations=8` |
| T060-7 | 定向守卫 + synthetic + ruff | `test_p058_exq1_overlay.py` + `test_p054_*` 守卫 + `tests/test_synthetic_panel.py`（6 passed）+ `ruff check .` |
| T060-8 | 全量回归 + 保护面 + 不升版本 | `python -m pytest -q tests`；`git diff --name-only`；版本 pin / 锚点 SHA256 |

---

## 5. 保护面与回退点

- **白名单（D7）**：`scripts/verify_all.py`、`tests/test_verify_all.py`、`tests/invariants/overlay.py`、`tests/invariants/alignment.py`、`tests/invariants/test_invariant_sensitivity.py`（新）、`docs/dev-log/DEV-LOG-2026-12-16.md`（新）、`CHANGELOG.md`、`docs/PROGRESS.md`、`docs/PROJECT_STATUS.md`、`docs/SPEC_COMPLIANCE.md`、`spec/p060-p059-observations-cleanup/*`。
- **零改动保护面**：`backtest/*`、`streaming.py`、`modules/`、`pipelines_v2.py`、`tests/synthetic/*`、版本 pin（`pyproject.toml`/`__init__.py`/`config_v2.py`/`reporting.py` = 3.19.0）、`out/capacity_impact.json`（SHA256 `597979DC…`）、缓存键 `v2.4.0-cache`、`tests/integration` 既有 37 例、`tests/invariants` 原 20 条断言语义。
- **回退点**：`git checkout -- scripts/verify_all.py tests/test_verify_all.py tests/invariants/overlay.py tests/invariants/alignment.py CHANGELOG.md docs/PROJECT_STATUS.md docs/SPEC_COMPLIANCE.md docs/PROGRESS.md`；删除新文件 `tests/invariants/test_invariant_sensitivity.py`、`docs/dev-log/DEV-LOG-2026-12-16.md` 及 `spec/p060-p059-observations-cleanup/` 即回到 P-059 基线 `d7b9c75`；零数据迁移、零生产改动。

---

## 6. 低效操作排除

| 潜在低效 | 排除措施 |
|---|---|
| `_independent_rank_pct` 逐行逐元素比较 | 使用 `scipy.stats.rankdata(method="average")`（C 实现，O(n log n)/行）；仅对 `limit_heavy` 面板的 3 个矩阵调用一次（每矩阵 ≤ 面板规模），实测在毫秒量级 |
| 敏感度测试重复 build 合成面板 | 复用 `tests.invariants.get_panel` 缓存面板（只读约定）；变异包装返回新对象（`*2.0`/`+1.0`/`.copy()`/`dict(meta)`），不污染缓存 |
| `check_i14` 在敏感度用例中执行两次（基线 + 变异） | 为满足每例基线 `ok is True` 断言必须执行两次；`check_i14` 是 `tests/invariants` 耗时热点（首轮拟实测记录）；若 `tests/invariants` 总耗时超 `<5 s` 预算，按 R-1 处理（缩子样本或去掉冗余基线重跑并记录偏离） |
| `verify_all` 归一化额外扫描 | `_normalize_artifacts` 仅 O(1) 键检查；不新增目录扫描/重读/落盘 |
| 文档重复生成 | dev-log/CHANGELOG/台账均为纯文本编辑，不生成额外工件 |

---

## 7. Step 6 复核记录（2026-12-17，同基座只读复核）

**复核口径**：同基座只读复核（依 `docs/SPEC_COMPLIANCE.md` §3 D-001，**不构成 RULE-5 异基座独立审计**）；对照 DESIGN v1.1（D1~D7、§3 契约、§7 INV-1~8、T060-1~8）逐项核对实施文档快照与仓库源码：`scripts/verify_all.py`、`tests/test_verify_all.py`、`tests/invariants/{overlay,alignment,registry,__init__}.py`、`backtest/{overlay,alignment}.py`、`docs/PROJECT_STATUS.md` L157/L318-321、`docs/SPEC_COMPLIANCE.md` L23/L56/L57、`CHANGELOG.md` L1-25、`docs/dev-log/DEV-LOG-2026-11-20.md` 头部、`pyproject.toml`（依赖 L28 / pytest 配置 L73-81 / ruff L84-93）、`tests/test_p054_real_artifact_closure.py` L306-322。**结论：PASS_WITH_FIXES（0×P1 / 0×P2 / 2×P3，已全部处置）**。

| # | 级别 | 发现 | 证据 | 处置 |
|---|---|---|---|---|
| R6-1 | P3 | §2.7 台账表 L318 行的目标文本用外层行内代码包裹再嵌 `\`streaming.py\``，Markdown 中反引号转义在代码跨度内失效，渲染异常 | IMPLEMENTATION v1.0 §2.7 | 已去掉外层代码跨度，改为普通 Markdown（内联代码正常渲染） |
| R6-2 | P3 | §2.7 台账表 L320 行把 Markdown 链接 `[spec/p029-…](../spec/…)` 包进行内代码跨度，链接不会渲染；L321 行同构（整格被当代码） | IMPLEMENTATION v1.0 §2.7 | 已统一改为普通 Markdown 单元格（与 §2.7 其余行一致） |

**已核对通过的关键点**：

- **依赖与版本**：零新增依赖——`scipy>=1.7.0` 已在 `pyproject.toml` L28；`scipy.stats.rankdata(method="average")` 为既有稳定 API（本仓多处 `from scipy import stats` 已用）；Python 下限 `requires-python = ">=3.10"`（L10），快照代码仅用 stdlib/numpy/pandas/scipy 既有 API，无 3.11+ 专属语法。
- **接口签名与可实现性**：`_normalize_artifacts(out)` 与 `normalize_report` 各分支返回 dict 的形态一致（浅拷贝后键检查→赋 `[]`→返回）；`_independent_rank_pct(frame)` 输入为 `DataFrame.where(...)` 产物（含 NaN），`to_numpy(dtype=float)` + 逐行 `rankdata(row[valid], method="average")/n` 可执行且空行不除零；`build_aligned_returns` 返回 `(np.ndarray, dict)`（`backtest/alignment.py` L120-124），I16 包装 `.copy()` 后返回 `(arr, info)` 与 check 解包一致；`build_tradability_inputs` 返回 `(inputs, meta)`（`backtest/tradability_inputs.py` L87-97），I18 包装 `dict(meta)` 修改 `policy_defaulted` 可行；`_take_codes(arr, src_index, src_cols, index, columns)`（`tradability_loader.py` L63）返回数组可 `+1.0`；`transform_static_streaming` 返回 DataFrame 可 `+1.0`；`build_exq1_overlay_weights` 返回 DataFrame 可 `*2.0`。
- **与设计对齐**：I-1~I-10 一一对应 DESIGN D1~D7 与 §3.1~§3.7；无设计未覆盖的实施（新增文件仅 D7 白名单内）；测试节点映射（§4）覆盖 DESIGN T060-1~8；O-5 锚点用独立计算（scipy rankdata / 硬编码常量）而非复制生产公式；原断言保留；R-6 残余风险保留披露措辞。
- **既有测试语义**：`tests/test_verify_all.py` 既有 10 例中 `_report()` 均写入合法 list `artifacts` 或空 list（L23 `artifacts or []`），归一化后值不变；`test_t059_unknown_schema_skipped_and_legacy_priority` 仅断言 `tool` 字段，legacy 分支新增 `artifacts: []` 键不破坏其断言；T390-36 的 `sha8`、T059-13 的 `checks/status`/strict 全齐用例不受影响。
- **文档与台账**：`docs/PROJECT_STATUS.md` L157 含 `P-001 ~ P-055` 子串（替换后含「现行至 P-060」仍保留子串）；L318/L320/L321 原文与 §2.7 现状列一致；`docs/SPEC_COMPLIANCE.md` L23/L56/L57 原文一致；`CHANGELOG.md` 顶部插入位置（L1 与 L3 之间）与 `## v3.19.0` 段末（L19 之后）定位准确；`spec/p029-reverse-causality-diagnostics/` 存在；`docs/dev-log/` 命名与 front-matter 形态与 `DEV-LOG-2026-11-20.md` 一致。
- **低效操作**：`_independent_rank_pct` 复杂度 O(n log n)/行（scipy C 实现），仅 3 个矩阵各一次；测试复用 `get_panel` 缓存；`_normalize_artifacts` O(1)；无新增 I/O 或全目录重扫。

**Step 6 幻觉抑制核验**：依赖版本真实（零新增，`scipy>=1.7.0` 既有声明已核对）；无虚构库/函数（`scipy.stats.rankdata` / `np.allclose` / `np.isfinite` / `monkeypatch` 均为既有真实 API）；接口签名可实现且与 DESIGN §4/§3 一致；低效操作已排除；实施与设计无偏离。

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-17 | Step 5 初稿：I-1~I-10 落点、§2.1~§2.7 拟落盘代码/文档快照（verify_all、test_verify_all T060-1、overlay/alignment 锚点、test_invariant_sensitivity、dev-log/CHANGELOG、台账 7 处）、§3 红→绿计划、§4 验收矩阵映射、§5 保护面、§6 低效排除；状态 draft |
| 1.1 | 2026-12-17 | Step 6 复核回填：PASS_WITH_FIXES（0×P1/0×P2/2×P3 已处置，R6-1/R6-2 台账表 Markdown 渲染修复）；补核对通过清单（依赖/签名/测试语义/文档/低效）与幻觉抑制核验；状态 verified |
| 1.2 | 2026-12-17 | Step 9 回填：按 §2 快照落盘（含 S8-1/S8-2 同步：I13 成功 detail 原前缀逐字保留、T060-1 新 schema 缺失键断言）；TDD 红→绿与实测读数见 §3.1（verify_all 红 3F/10P → 绿 13P/0.64 s；invariants 23P/3.53 s → 28P/2.15 s；定向 64P/6.20 s；integration 37P/10.92 s；ruff 绿；CHANGELOG 29+/0−；保护面白名单核对通过；全量 **2746 passed / 36 skipped / 0 failed**，1174.49 s） |
