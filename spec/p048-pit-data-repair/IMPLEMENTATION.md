# 实施文档：PIT 数据侧修复（P-048 Stage B）

---
id: p048-pit-data-repair-IMPLEMENTATION
type: implementation
version: 1.1
status: verified
date: 2026-12-13
depends: [p048-pit-data-repair-DESIGN, p048-pit-data-repair-SESSION, p048-pit-data-repair-RESEARCH]
upstream: p048-pit-data-repair-DESIGN
---

> **Feature**：Stage B（T1）——① 新增 `backtest/pit_mask.py`（post-load 纯函数，`date < list_date`，opt-in 默认关）；② `FactorPivotAdapter` 加法实现 `get_loaded_at_max`；③ `CachedDataLoader.status()` 加法键 `provenance`（六态）；④ 新增 `tests/test_backtest/test_p048_pit_repair.py`（T048-1~11）。
> **版本**：3.17.1 → **3.17.2**（patch；用户批准 D10，2026-12-13）。
> **验收偏离**：§6 ③ `as_of` / 公告日契约**不实施**（D2），用户已批准该偏离；本批只交付 `unknown` 策略（D3/D6）。
> **基线**：v3.17.1，全量 2569 passed / 36 skipped / 0 failed（`out/p030_full_regression.log`）。

---

## 1. 实施项（I-1~I-5）

### I-1 `backtest/pit_mask.py`（新增）

**公开 API**

```python
apply_pre_listing_mask(
    frames: Mapping[str, pd.DataFrame],
    list_date: Optional[pd.Series],
    *,
    enabled: bool = False,
) -> tuple[dict[str, pd.DataFrame], dict]
```

**方向约定**：输入必须是 `index=交易日, columns=股票代码`（`_converted` / `data_contract` / `engine.factor_data` 形态）。
`enabled=True` 且非空 panel 时校验：`index` 必须为 `DatetimeIndex`，`columns` 不得为 datetime 类型；不满足即 `ValueError`（T048-11），不做「看起来像日期」的猜测。`enabled=False` 时不校验、不复制、原样返回（INV-2）。

**口径**：`date < list_date` 的格子置 `NaN`；`date >= list_date` 原值保留；不处理上市后成熟期（`build_eligible` 的 `+365` 为另一口径，N-10）。

**缺失策略（预注册唯一）**

| 情形 | 行为 | 计数键 |
|---|---|---|
| `list_date is None` / 空 Series | `ValueError` | — |
| `list_date` 非 `pd.Series` | `TypeError` | — |
| 股票不在 `list_date.index` | 不掩码 | `unmasked_missing_list_date` + warning |
| `list_date` 值为 `NaT` | 不掩码 | `unmasked_nat_list_date` + warning |

索引比较前统一 `str()` 归一化；任何情形均不得静默通过（INV-6）。

**返回统计**

```python
{
  "enabled": bool,
  "mask_rule": "date_lt_list_date",
  "factors": {
      factor_name: {
          "before": int, "after": int, "masked_cells": int,
          "unmasked_missing_list_date": int, "unmasked_nat_list_date": int,
          "missing_list_date_stocks": [...], "nat_list_date_stocks": [...],
      }, ...
  },
  "warnings": [...],
}
```

`before` / `after` 为非空单元格数，`masked_cells == before - after`（T048-2）。

**披露模板（D6 三态，`pit_status`）**：`not_supported` / `masked_pre_listing` / `unknown`，按状态分列，互不混用，禁止「PIT 已支持 / 已修复 PIT / 无前视」。

### I-2 `backtest/factor_pivot.py`（仅加法方法）

新增 `FactorPivotAdapter.get_loaded_at_max(self, factor_name: Optional[str] = None) -> str`：

- 分别探测 `factor_wide`（全表 `MAX(loaded_at)`）与 `factor_data`（可选按 `factor_name` 过滤）；
- 表/列缺失、查询异常、值为空 → 返回 `"unknown"`，**不抛异常**（T048-7）；
- 保留位置参数 `factor_name` 以兼容 `factor_cache._get_loaded_at_max` 的位置调用（`None` 时不过滤）。
- **代价披露**：`factor_cache` 每次缓存未命中写路径都会调用 `_get_loaded_at_max()`；本批后真实 adapter 会执行 2 次全表 `MAX(loaded_at)` 扫描（`factor_wide` + `factor_data`）。仅在未命中写缓存时发生，默认命中路径无额外查询；本批不引入结果缓存。

### I-3 `backtest/cached_data_loader.py`（仅 `status()` 加法键）

`status()` 返回增加 `"provenance"`，现有 `"factor_cache"` / `"price_cache"` 键与值逐位不变（T048-8）。

```python
{
  "factor_cache": {...},   # 原样
  "price_cache": {...},    # 原样
  "provenance": {
      "factor": {"status": "...", "loaded_at_max": str | None},
      "price":  {"status": "...", "loaded_at_max": str | None},
      "source": "meta_json",
  },
}
```

**六态判定（对齐 P-029 `_audit_provenance`）**：`value` / `unknown` / `no_cache_meta` / `no_cache_dir` / `unreadable` / `mixed`。

- 缓存目录不存在 → `no_cache_dir`；
- 直接读 `*factor_matrix*.meta.json` / `*price_matrix*.meta.json`（**不扩 `cache_manager.py`**，N-11）；
- 无 meta 文件：adapter / query 无 `get_loaded_at_max` → `unknown`；有该方法 → `no_cache_meta`；
- 全部 meta 解析失败 → `unreadable`；取值不一致 → `mixed`；一致且为 `unknown` → `unknown`；一致且为具体值 → `value`。

**不做**：不改默认加载、不改缓存键、不改 `factor_cache.py` / `price_cache.py` / `cache_manager.py` / `data_bridge.py` / 外部包 `Factor_DB`。

### I-4 `tests/test_backtest/test_p048_pit_repair.py`（新增）

覆盖 T048-1~11：掩码正确性、计数一致性、默认关、缺失策略三情形、口径标识、provenance 六态、`get_loaded_at_max` 健壮性、默认路径零变更、零耦合守卫、披露分态、方向校验。

### I-5 版本 3.17.2 锚点（11 pin + 守卫）

| # | 文件 | 锚点 |
|---|---|---|
| 1 | `pyproject.toml` | `version = "3.17.2"` |
| 2 | `__init__.py` | `__version__ = "3.17.2"` |
| 3 | `config_v2.py` | `default="3.17.2"` |
| 4 | `reporting.py` | `pipeline_version: str = "3.17.2"` |
| 5 | `tests/test_fix3_version_unification.py` | `EXPECTED_VERSION = "3.17.2"` |
| 6 | `tests/test_backtest/verify_fix3_manual.py` | `EXPECTED_VERSION = "3.17.2"` |
| 7 | `README.md` | 新增 `### v3.17.2` |
| 8 | `CHANGELOG.md` | 新增 `## v3.17.2` |
| 9 | `tests/test_p042b_ci_adapters.py` | 8 锚点 + 交叉断言 → 3.17.2 |
| 10 | `tests/test_p042a_types_config_cleanup.py` | 6 正则 + README/CHANGELOG + 文案 → 3.17.2 |
| 11 | `tests/test_p042c_static_gate_tightening.py` | 10 锚点 + 正则 → 3.17.2 |
| 12 | `tests/test_p042d_ruff_wide_rules.py` | test_07 / test_09 锚点与正则 → 3.17.2 |

CHANGELOG 顺序守卫保持 `v3.17.2` 在 `v3.17.1` 与 `v3.17.0` 之前（P-042d test_09 显式断言 `v3.17.2 < v3.17.1 < v3.17.0`）。

---

## 2. TDD 计划

1. **红**：先落测试文件，运行 `-k T048`，记录失败（预期：`pit_mask` 不存在、`get_loaded_at_max` 缺失、`status()` 无 `provenance`）。
2. **绿**：实现 I-1~I-3 后复跑，T048 全绿。
3. **定向回归**：`tests/test_backtest/test_cached_data_loader.py` / `test_factor_cache.py` / `test_price_cache.py` / `test_factor_pivot.py`（若存在）+ 版本守卫 4 文件。
4. **全量回归**：`pytest tests -q`，要求 0 新增失败。

---

## 3. 不变式与禁止项

- INV-1 源数据只读；掩码仅在内存副本。
- INV-2 默认路径零变更（`enabled=False` 不校验、不复制、原值返回）。
- INV-3 零新增运行时依赖。
- INV-5 缓存键不变（掩码 post-load；`as_of` 不实施）。
- INV-6 缺失策略预注册唯一，无静默通过。
- INV-8 不宣称「PIT 已支持」。
- INV-9 provenance 六态如实，`unknown` 不得呈现为已知。
- INV-11 不改外部包 `Factor_DB` / `cache_manager.py` / `data_bridge.py`。

---

## 4. 回退点

- 删除 `backtest/pit_mask.py`、`tests/test_backtest/test_p048_pit_repair.py`；
- `git checkout -- backtest/factor_pivot.py backtest/cached_data_loader.py`；
- 版本锚点回退 3.17.2 → 3.17.1，删除 README / CHANGELOG 的 v3.17.2 块。

---

## 5. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-13 | Stage B 实施计划：I-1~I-5 + T048-1~11 + TDD/回退；版本 3.17.2；§6 ③ 偏离已批准 |
| 1.1 | 2026-12-13 | Step 10 ADD 审计后订正（A-04/A-09/A-10/A-13）：provenance null → unknown、2 次 MAX 扫描代价披露、顺序守卫措辞、非 Series → TypeError；**Step 6 复核并入 Step 10 独立只读审计（同基座降级已声明）**；状态 draft → verified |
