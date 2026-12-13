# -*- coding: utf-8 -*-
"""P-048 Stage B：PIT 数据侧修复验收测试（T048-1~11）。

覆盖：
  - ``apply_pre_listing_mask`` 掩码口径 / 计数 / 默认关 / 缺失策略 / 方向校验；
  - ``FactorPivotAdapter.get_loaded_at_max`` 健壮性；
  - ``CachedDataLoader.status()`` 的 ``provenance`` 六态与默认路径零变更；
  - 三态披露文案与零耦合守卫。
"""

from __future__ import annotations

import ast
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from factor_pipeline.backtest.cached_data_loader import CachedDataLoader
from factor_pipeline.backtest.pit_mask import (
    MASK_RULE,
    PIT_STATUS_MASKED_PRE_LISTING,
    PIT_STATUS_NOT_SUPPORTED,
    PIT_STATUS_UNKNOWN,
    apply_pre_listing_mask,
    disclosure_text,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATES = pd.date_range("2024-01-01", periods=10, freq="D")
STOCKS = ["A", "B", "C"]
LIST_DATE = pd.Series(
    {
        "A": pd.Timestamp("2024-01-05"),
        "B": pd.Timestamp("2024-01-08"),
        "C": pd.NaT,
    }
)


def _panel(value: float = 1.0) -> pd.DataFrame:
    return pd.DataFrame(value, index=DATES, columns=STOCKS, dtype="float64")


# =============================================================================
# T048-1 掩码正确性
# =============================================================================

def test_t048_1_mask_correctness():
    panel = _panel()
    original = panel.copy(deep=True)

    masked, stats = apply_pre_listing_mask({"X": panel}, LIST_DATE, enabled=True)

    out = masked["X"]
    # A: date < 2024-01-05 → 前 4 行 NaN；上市日及之后保留
    assert out.loc[DATES[:4], "A"].isna().all()
    assert (out.loc[DATES[4:], "A"] == 1.0).all()
    # B: date < 2024-01-08 → 前 7 行 NaN
    assert out.loc[DATES[:7], "B"].isna().all()
    assert (out.loc[DATES[7:], "B"] == 1.0).all()
    # C: list_date 为 NaT → 不掩码
    assert (out["C"] == 1.0).all()

    # 源 frame 不被修改
    pd.testing.assert_frame_equal(panel, original)
    assert stats["factors"]["X"]["masked_cells"] == 11


# =============================================================================
# T048-2 计数一致性
# =============================================================================

def test_t048_2_count_consistency():
    panel = _panel()
    panel.loc[DATES[0], "A"] = np.nan  # 掩码区内原本已是 NaN
    panel.loc[DATES[5], "B"] = np.nan  # 掩码区内原本已是 NaN

    _, stats = apply_pre_listing_mask({"X": panel}, LIST_DATE, enabled=True)
    factor = stats["factors"]["X"]

    assert factor["before"] == 28
    assert factor["after"] == 19
    assert factor["masked_cells"] == factor["before"] - factor["after"] == 9
    assert factor["unmasked_nat_list_date"] == 1


# =============================================================================
# T048-3 默认关闭
# =============================================================================

def test_t048_3_disabled_is_identity_and_skips_direction_check():
    panel = _panel()

    out, stats = apply_pre_listing_mask({"X": panel}, LIST_DATE, enabled=False)
    assert out["X"] is panel
    pd.testing.assert_frame_equal(out["X"], panel)
    assert stats["enabled"] is False
    assert stats["factors"]["X"]["masked_cells"] == 0

    # DuckDB pivoted 形态（index=stocks, columns=dates）在默认关闭时不得报错
    reversed_panel = panel.T
    out2, _ = apply_pre_listing_mask({"X": reversed_panel}, LIST_DATE, enabled=False)
    assert out2["X"] is reversed_panel


# =============================================================================
# T048-4 缺失策略（预注册唯一）
# =============================================================================

def test_t048_4_missing_list_date_policy():
    panel = _panel()

    with pytest.raises(ValueError, match="list_date 为 None"):
        apply_pre_listing_mask({"X": panel}, None, enabled=True)

    with pytest.raises(ValueError, match="list_date 为空"):
        apply_pre_listing_mask({"X": panel}, pd.Series(dtype="datetime64[ns]"), enabled=True)

    with pytest.raises(TypeError, match="pd.Series"):
        apply_pre_listing_mask({"X": panel}, ["2024-01-01"], enabled=True)

    # 股票不在 list_date.index → 不掩码 + 计数 + warning
    panel_with_d = panel.copy()
    panel_with_d["D"] = 1.0
    out, stats = apply_pre_listing_mask({"X": panel_with_d}, LIST_DATE, enabled=True)
    factor = stats["factors"]["X"]
    assert factor["unmasked_missing_list_date"] == 1
    assert factor["missing_list_date_stocks"] == ["D"]
    assert (out["X"]["D"] == 1.0).all()
    assert stats["warnings"]

    # list_date 为 NaT → 不掩码 + 计数 + warning
    factor_nat = stats["factors"]["X"]
    assert factor_nat["unmasked_nat_list_date"] == 1
    assert factor_nat["nat_list_date_stocks"] == ["C"]
    assert (out["X"]["C"] == 1.0).all()


# =============================================================================
# T048-5 口径标识
# =============================================================================

def test_t048_5_mask_rule_marker():
    _, stats = apply_pre_listing_mask({"X": _panel()}, LIST_DATE, enabled=True)
    assert stats["mask_rule"] == MASK_RULE == "date_lt_list_date"
    assert "365" not in json.dumps(stats, ensure_ascii=False)


# =============================================================================
# T048-6 provenance 六态
# =============================================================================

class FakeFactorAdapter:
    def __init__(self, data=None, loaded_at="2026-06-30T23:59:00"):
        self._data = data or {}
        self._loaded_at = loaded_at

    def get_pivoted(self, factor_names, stock_codes=None, start_date=None, end_date=None):
        return {fn: self._data[fn].copy() for fn in factor_names if fn in self._data}

    def get_loaded_at_max(self, factor_name=None):
        return self._loaded_at


class NoProbeFactorAdapter:
    def get_pivoted(self, factor_names, stock_codes=None, start_date=None, end_date=None):
        return {}


class FakePriceQuery:
    def __init__(self, matrix=None, loaded_at="2026-06-30T23:59:00"):
        self._matrix = matrix if matrix is not None else pd.DataFrame()
        self._loaded_at = loaded_at

    def get_price_matrix(self, field="close", stock_codes=None, start_date=None,
                         end_date=None, adjust="none", as_of=None):
        return self._matrix.copy()

    def get_loaded_at_max(self):
        return self._loaded_at


class NoProbePriceQuery:
    def get_price_matrix(self, field="close", stock_codes=None, start_date=None,
                         end_date=None, adjust="none", as_of=None):
        return pd.DataFrame()


def _make_loader(cache_dir, adapter=None, price=None) -> CachedDataLoader:
    return CachedDataLoader(
        db_path="dummy.duckdb",
        cache_dir=str(cache_dir),
        enabled=True,
        factor_adapter_factory=lambda db: adapter or FakeFactorAdapter(),
        price_query_factory=lambda db: price or FakePriceQuery(),
    )


def _write_meta(cache_dir: Path, filename: str, loaded_at: str) -> None:
    payload = {"source_signature": {"db_loaded_at_max": loaded_at}}
    (cache_dir / filename).write_text(json.dumps(payload), encoding="utf-8")


def test_t048_6_provenance_six_states(tmp_path):
    # value：实际写入缓存 meta
    value_dir = tmp_path / "value"
    value_dir.mkdir()
    factor_data = {"PE": _panel()}
    price_matrix = pd.DataFrame(1.0, index=DATES, columns=STOCKS)
    loader = _make_loader(
        value_dir,
        adapter=FakeFactorAdapter(factor_data),
        price=FakePriceQuery(price_matrix),
    )
    loader.get_pivoted_factors(["PE"], start_date=DATES[0].date(), end_date=DATES[-1].date())
    loader.get_price_matrix(field="close", start_date=DATES[0].date(), end_date=DATES[-1].date())
    provenance = loader.status()["provenance"]
    assert provenance["factor"] == {"status": "value", "loaded_at_max": "2026-06-30T23:59:00"}
    assert provenance["price"] == {"status": "value", "loaded_at_max": "2026-06-30T23:59:00"}

    # no_cache_meta：目录存在、无 meta、adapter 支持探测
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    provenance = _make_loader(empty_dir).status()["provenance"]
    assert provenance["factor"]["status"] == "no_cache_meta"
    assert provenance["price"]["status"] == "no_cache_meta"

    # unknown：adapter / query 均不支持 get_loaded_at_max
    unknown_dir = tmp_path / "unknown"
    unknown_dir.mkdir()
    provenance = _make_loader(
        unknown_dir, adapter=NoProbeFactorAdapter(), price=NoProbePriceQuery()
    ).status()["provenance"]
    assert provenance["factor"] == {"status": "unknown", "loaded_at_max": None}
    assert provenance["price"] == {"status": "unknown", "loaded_at_max": None}

    # no_cache_dir：loader 创建目录后删除
    missing_dir = tmp_path / "missing"
    missing_dir.mkdir()
    loader = _make_loader(missing_dir)
    shutil.rmtree(missing_dir)
    provenance = loader.status()["provenance"]
    assert provenance["factor"]["status"] == "no_cache_dir"
    assert provenance["price"]["status"] == "no_cache_dir"

    # unreadable：meta 非法 JSON
    bad_dir = tmp_path / "bad"
    bad_dir.mkdir()
    (bad_dir / "x_factor_matrix_PE.meta.json").write_text("not-json", encoding="utf-8")
    provenance = _make_loader(bad_dir).status()["provenance"]
    assert provenance["factor"] == {"status": "unreadable", "loaded_at_max": None}

    # mixed：多个 meta 取值不一致
    mixed_dir = tmp_path / "mixed"
    mixed_dir.mkdir()
    _write_meta(mixed_dir, "a_factor_matrix_PE.meta.json", "2024-01-01")
    _write_meta(mixed_dir, "b_factor_matrix_PE.meta.json", "2024-01-02")
    provenance = _make_loader(mixed_dir).status()["provenance"]
    assert provenance["factor"] == {"status": "mixed", "loaded_at_max": None}

    # unknown：meta 存在但签名缺字段 / 值为 null
    for name, payload in (
        ("missing_field", {"source_signature": {}}),
        ("null_value", {"source_signature": {"db_loaded_at_max": None}}),
    ):
        state_dir = tmp_path / name
        state_dir.mkdir()
        (state_dir / "x_factor_matrix_PE.meta.json").write_text(
            json.dumps(payload), encoding="utf-8"
        )
        provenance = _make_loader(state_dir).status()["provenance"]
        assert provenance["factor"] == {"status": "unknown", "loaded_at_max": None}

    # unreadable：meta 顶层不是 dict
    list_dir = tmp_path / "list_meta"
    list_dir.mkdir()
    (list_dir / "x_factor_matrix_PE.meta.json").write_text("[]", encoding="utf-8")
    provenance = _make_loader(list_dir).status()["provenance"]
    assert provenance["factor"] == {"status": "unreadable", "loaded_at_max": None}


# =============================================================================
# T048-7 get_loaded_at_max 健壮性
# =============================================================================

def test_t048_7_get_loaded_at_max_robust(tmp_path):
    import duckdb

    from factor_pipeline.backtest.factor_pivot import FactorPivotAdapter

    db_path = tmp_path / "factor.duckdb"
    conn = duckdb.connect(str(db_path))
    conn.execute(
        "CREATE TABLE factor_wide (trade_date DATE, stock_code VARCHAR, "
        "loaded_at TIMESTAMP, PE DOUBLE)"
    )
    conn.execute(
        "INSERT INTO factor_wide VALUES "
        "('2024-01-01', 'A', TIMESTAMP '2024-01-02 10:00:00', 1.0), "
        "('2024-01-02', 'A', TIMESTAMP '2024-01-03 10:00:00', 1.0)"
    )
    conn.execute(
        "CREATE TABLE factor_data (trade_date DATE, stock_code VARCHAR, "
        "factor_name VARCHAR, factor_value DOUBLE, loaded_at TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO factor_data VALUES "
        "('2024-01-02', 'A', 'PE', 1.0, TIMESTAMP '2024-01-04 09:00:00'), "
        "('2024-01-02', 'A', 'PB', 1.0, TIMESTAMP '2024-01-05 09:00:00')"
    )
    conn.close()

    adapter = FactorPivotAdapter(str(db_path))
    try:
        # 位置参数兼容 factor_cache 调用约定；None 取两侧最大值，PE 只过滤长表
        assert adapter.get_loaded_at_max(None) == "2024-01-05 09:00:00"
        assert adapter.get_loaded_at_max("PE") == "2024-01-04 09:00:00"
    finally:
        adapter.close()

    empty_db = tmp_path / "empty.duckdb"
    duckdb.connect(str(empty_db)).close()
    adapter = FactorPivotAdapter(str(empty_db))
    try:
        assert adapter.get_loaded_at_max() == "unknown"
    finally:
        adapter.close()

    # 表存在但缺 loaded_at 列 → 回退 unknown，不抛
    no_column_db = tmp_path / "no_column.duckdb"
    conn = duckdb.connect(str(no_column_db))
    conn.execute(
        "CREATE TABLE factor_wide (trade_date DATE, stock_code VARCHAR, PE DOUBLE)"
    )
    conn.execute("INSERT INTO factor_wide VALUES ('2024-01-01', 'A', 1.0)")
    conn.close()
    adapter = FactorPivotAdapter(str(no_column_db))
    try:
        assert adapter.get_loaded_at_max() == "unknown"
    finally:
        adapter.close()


# =============================================================================
# T048-8 默认路径零变更
# =============================================================================

def test_t048_8_default_path_unchanged(tmp_path):
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    factor_data = {"PE": _panel()}
    price_matrix = pd.DataFrame(1.0, index=DATES, columns=STOCKS)
    loader = _make_loader(
        cache_dir,
        adapter=FakeFactorAdapter(factor_data),
        price=FakePriceQuery(price_matrix),
    )

    result = loader.get_pivoted_factors(
        ["PE"], start_date=DATES[0].date(), end_date=DATES[-1].date()
    )
    pd.testing.assert_frame_equal(result["PE"], factor_data["PE"])

    price = loader.get_price_matrix(
        field="close", start_date=DATES[0].date(), end_date=DATES[-1].date()
    )
    pd.testing.assert_frame_equal(price, price_matrix)

    status = loader.status()
    assert set(status) == {"factor_cache", "price_cache", "provenance"}
    assert status["factor_cache"] == loader.factor_cache.status()
    assert status["price_cache"] == loader.price_cache.status()
    assert set(status["factor_cache"]) == {"total_entries", "total_size_bytes", "entries"}
    assert set(status["factor_cache"]["entries"][0]) == {
        "namespace", "identifier", "version", "created_at",
        "size_bytes", "shape", "data_type",
    }


# =============================================================================
# T048-9 零耦合守卫
# =============================================================================

def test_t048_9_zero_coupling_guard():
    source = (PROJECT_ROOT / "backtest" / "pit_mask.py").read_text(encoding="utf-8")
    tree = ast.parse(source)

    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module.split(".")[0])

    assert modules <= {"__future__", "logging", "typing", "numpy", "pandas"}
    for forbidden in ("fit_transform", "pipelines_v2", "cache_manager", "data_bridge", "Factor_DB"):
        assert forbidden not in source

    loader_source = (PROJECT_ROOT / "backtest" / "cached_data_loader.py").read_text(
        encoding="utf-8"
    )
    assert "from .cache_manager import CODE_VERSION" in loader_source
    assert "def _probe_provenance" in loader_source
    # 白名单文件的耦合锚点：本批不得把 provenance 逻辑写入 cache_manager，
    # 也不得让 data_bridge 依赖 pit_mask（历史未改动由 git status 验收）。
    assert "provenance" not in (PROJECT_ROOT / "backtest" / "cache_manager.py").read_text(
        encoding="utf-8"
    )
    assert "pit_mask" not in (PROJECT_ROOT / "backtest" / "data_bridge.py").read_text(
        encoding="utf-8"
    )


# =============================================================================
# T048-10 披露文案分态
# =============================================================================

def test_t048_10_disclosure_texts_are_distinct():
    texts = {
        status: disclosure_text(status)
        for status in (
            PIT_STATUS_NOT_SUPPORTED,
            PIT_STATUS_MASKED_PRE_LISTING,
            PIT_STATUS_UNKNOWN,
        )
    }
    assert len(set(texts.values())) == 3
    assert "未做上市前记录掩码" in texts[PIT_STATUS_NOT_SUPPORTED]
    assert "已按 list_date 掩码" in texts[PIT_STATUS_MASKED_PRE_LISTING]
    assert "不可得" in texts[PIT_STATUS_UNKNOWN]
    assert "不含上市后成熟期" in texts[PIT_STATUS_MASKED_PRE_LISTING]

    for text in texts.values():
        for forbidden in ("PIT 已支持", "已修复 PIT"):
            assert forbidden not in text
        # 「无前视」仅允许出现在 unknown 的否定句「不得据此推断无前视」
        assert "无前视" not in text.replace("不得据此推断无前视", "")

    with pytest.raises(ValueError, match="未知 pit_status"):
        disclosure_text("supported")


# =============================================================================
# T048-11 方向校验
# =============================================================================

def test_t048_11_reversed_panel_raises():
    reversed_panel = _panel().T
    with pytest.raises(ValueError, match="方向不符"):
        apply_pre_listing_mask({"X": reversed_panel}, LIST_DATE, enabled=True)

    # 转置后（index=dates）可正常处理
    panel = _panel()
    masked, _ = apply_pre_listing_mask({"X": panel}, LIST_DATE, enabled=True)
    assert masked["X"].shape == panel.shape
