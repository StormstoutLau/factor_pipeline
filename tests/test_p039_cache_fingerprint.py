# -*- coding: utf-8 -*-
"""P-039：共享全量缓存指纹 + L1 sidecar + L2 指纹（T039-1~8/11）。

红基线：`cache_fingerprint` 模块不存在（ImportError），L1 sidecar 不存在。
"""
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


def _panel(T=120, N=3):
    dates = pd.date_range("2024-01-02", periods=T, freq="B")
    codes = ["600000.SH", "000001.SZ", "300001.SZ"][:N]
    return pd.DataFrame(
        np.arange(T * N, dtype=float).reshape(T, N),
        index=dates, columns=codes)


def _cf():
    import cache_fingerprint
    return cache_fingerprint


def _l2_fp(df):
    from backtest.cache_manager import _compute_dataframe_fingerprint
    return _compute_dataframe_fingerprint(df)


# ── T039-1 ~ T039-4：全字段敏感 ──────────────────────────────


def test_t039_1_middle_segment_change_changes_hash():
    """中间段（第 60 行，超出旧 head/tail 50 采样窗口）改一格 → hash 变化。"""
    cf = _cf()
    df = _panel()
    df2 = df.copy()
    df2.iloc[60, 0] += 1.0
    h1 = cf.content_hash_dataframe(df)
    h2 = cf.content_hash_dataframe(df2)
    assert h1 != h2
    # L2 指纹同步敏感
    assert _l2_fp(df)["content_hash"] != _l2_fp(df2)["content_hash"]


def test_t039_2_index_shift_changes_hash():
    """数值不变、日期轴整体平移 → hash 变化。"""
    cf = _cf()
    df = _panel()
    shifted = df.copy()
    shifted.index = shifted.index + pd.Timedelta(days=1)
    assert cf.content_hash_dataframe(df) != cf.content_hash_dataframe(shifted)


def test_t039_3_dtype_change_changes_hash():
    """float64 → float32 → hash 变化。"""
    cf = _cf()
    df = _panel()
    assert cf.content_hash_dataframe(df) != cf.content_hash_dataframe(
        df.astype("float32"))


def test_t039_4_nan_change_changes_hash():
    """中间段 NaN 位置变化（NaN 数量不变）→ hash 变化。"""
    cf = _cf()
    df = _panel()
    a = df.copy()
    a.iloc[60, 1] = np.nan
    b = df.copy()
    b.iloc[61, 1] = np.nan
    assert np.isnan(a.to_numpy()).sum() == np.isnan(b.to_numpy()).sum()
    assert cf.content_hash_dataframe(a) != cf.content_hash_dataframe(b)


# ── T039-5 / T039-6：确定性与 L1/L2 单一实现 ─────────────────


def test_t039_5_hash_deterministic():
    """同 df 两次调用一致；不依赖 Python 内建 hash()。"""
    cf = _cf()
    df = _panel()
    h1 = cf.content_hash_dataframe(df)
    h2 = cf.content_hash_dataframe(df)
    h3 = cf.content_hash_dataframe(df.copy())
    assert h1 == h2 == h3
    assert len(h1) == 16 and re.fullmatch(r"[0-9a-f]{16}", h1)
    src = Path(cf.__file__).read_text(encoding="utf-8")
    assert re.search(r"(?<![_.\w])hash\(", src) is None


def test_t039_6_l1_l2_same_content_hash(tmp_path):
    """同一 df：L1 `_data_hash` == L2 `content_hash` == 模块函数。"""
    cf = _cf()
    from cache import PipelineCache
    df = _panel()
    expected = cf.content_hash_dataframe(df)
    assert PipelineCache(str(tmp_path))._data_hash(df) == expected
    assert _l2_fp(df)["content_hash"] == expected


# ── T039-7 / T039-8：代际失效与损坏必 MISS ───────────────────


def test_t039_7_schema_version_invalidates(tmp_path, monkeypatch):
    """sidecar schema 版本不匹配 → 删除 parquet+meta 并 MISS；key 随 schema 变化。"""
    cf = _cf()
    from cache import PipelineCache
    df = _panel()
    out = df * 2.0
    cache = PipelineCache(str(tmp_path))
    cache.set("imputation", "f1", {"method": "auto"}, df, out)

    parquet = list(tmp_path.glob("*.parquet"))
    meta = list(tmp_path.glob("*.meta.json"))
    assert len(parquet) == 1 and len(meta) == 1

    payload = json.loads(meta[0].read_text(encoding="utf-8"))
    assert payload["schema_version"] == cf.CACHE_SCHEMA_VERSION
    payload["schema_version"] = 999
    meta[0].write_text(json.dumps(payload), encoding="utf-8")

    assert cache.get("imputation", "f1", {"method": "auto"}, df) is None
    assert not parquet[0].exists() and not meta[0].exists()

    old_key = cache._make_key(
        "imputation", "f1", {"method": "auto"},
        cf.content_hash_dataframe(df))
    monkeypatch.setattr(cf, "CACHE_SCHEMA_VERSION", 999)
    new_key = cache._make_key(
        "imputation", "f1", {"method": "auto"},
        cf.content_hash_dataframe(df))
    assert new_key != old_key


def test_t039_7b_sidecar_missing_keeps_old_parquet(tmp_path):
    """sidecar 缺失（如旧缓存）→ MISS；旧 parquet 不自动删除（D9 保守）。"""
    _cf()
    from cache import PipelineCache
    df = _panel()
    cache = PipelineCache(str(tmp_path))
    cache.set("imputation", "f1", {}, df, df * 2.0)

    meta = list(tmp_path.glob("*.meta.json"))[0]
    parquet = list(tmp_path.glob("*.parquet"))[0]
    meta.unlink()

    assert cache.get("imputation", "f1", {}, df) is None
    assert parquet.exists(), "旧 parquet 不应被自动删除"


def test_t039_8_corrupted_output_miss_and_delete(tmp_path):
    """parquet 被篡改（同名不同内容）→ sidecar output hash 不匹配 → MISS + 删除。"""
    _cf()
    from cache import PipelineCache
    df = _panel()
    out = df * 2.0
    cache = PipelineCache(str(tmp_path))
    cache.set("imputation", "f1", {}, df, out)

    parquet = list(tmp_path.glob("*.parquet"))[0]
    (out + 1.0).to_parquet(parquet, index=True)

    assert cache.get("imputation", "f1", {}, df) is None
    assert not parquet.exists()
    assert list(tmp_path.glob("*.meta.json")) == []


def test_t039_8b_unhashable_object_raises():
    """object 列含不可哈希对象 → CacheFingerprintError（不静默跳过）。"""
    cf = _cf()
    df = pd.DataFrame({"a": [[1, 2], [3, 4]]})
    with pytest.raises(cf.CacheFingerprintError):
        cf.content_hash_dataframe(df)


# ── T039-11：缓存 on/off 工件逐位一致 ───────────────────────


def test_t039_11_cache_on_off_same_artifact_sha(tmp_path):
    """缓存 miss/hit 与 disabled 三路径输出逐位一致（缓存不改数值）。"""
    _cf()
    from cache import PipelineCache
    df = _panel()
    expected = np.log1p(df)

    def _sha(frame):
        return hashlib.sha256(
            np.asarray(frame, dtype=float).tobytes()).hexdigest()

    on = PipelineCache(str(tmp_path / "on"), enabled=True)
    assert on.get("step", "f1", {}, df) is None
    on.set("step", "f1", {}, df, expected)
    hit = on.get("step", "f1", {}, df)
    assert hit is not None and _sha(hit) == _sha(expected)

    off = PipelineCache(str(tmp_path / "off"), enabled=False)
    assert off.get("step", "f1", {}, df) is None
    off.set("step", "f1", {}, df, expected)
    assert not list((tmp_path / "off").glob("*.parquet"))
