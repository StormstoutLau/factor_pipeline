# -*- coding: utf-8 -*-
"""P-039：L1/L2 共享的全量内容指纹（单一实现，无缓存/IO 依赖）。

语义：
- DataFrame：逐行 `pd.util.hash_pandas_object`（index 可选参与）+ canonical
  metadata（shape / columns / dtypes / index_dtype / columns_dtype / schema）。
- ndarray：连续内存字节 + shape / dtype + schema。
- 不依赖 Python 内建哈希（与 PYTHONHASHSEED 无关），跨进程/跨实例确定。
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict

import numpy as np
import pandas as pd

CACHE_SCHEMA_VERSION = 2
CACHE_CODE_VERSION = 1


class CacheFingerprintError(TypeError):
    """内容指纹不可计算（object 列不可哈希 / 非 DataFrame 输入等）。"""


def canonical_json(payload: Dict[str, Any]) -> str:
    """确定性 JSON：键排序 + 紧凑分隔符 + 非原生类型转 str。"""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      default=str)


def _unhashable_columns(df: pd.DataFrame):
    """仅在错误路径调用：逐列定位不可哈希 object 列（含 dtype）。"""
    bad = []
    for col in df.columns:
        try:
            pd.util.hash_pandas_object(df[col], index=False)
        except TypeError:
            bad.append("%s (%s)" % (col, df[col].dtype))
    return bad


def _numeric_panel(df: pd.DataFrame) -> bool:
    """判断是否全数值面板（可走连续字节快路径）。"""
    return all(dtype.kind in "biufc" for dtype in df.dtypes)


def _index_hash_bytes(index) -> bytes:
    """索引逐元素 uint64 hash 字节（长度 T，成本可忽略）。"""
    rows = pd.util.hash_pandas_object(index, index=False).to_numpy(
        dtype="uint64")
    return rows.tobytes()


def content_hash_dataframe(df: pd.DataFrame, *, index: bool = True) -> str:
    """DataFrame 全量内容指纹（16 hex）。

    数值面板走连续字节快路径（Step 9 U-4 性能实测：1000×5000 约 33 ms，
    低于 `hash_pandas_object` 逐列路径约 84 ms）；非数值列（object /
    category / string）回退 `hash_pandas_object` 逐行路径。两条路径均覆盖
    全量内容 + canonical metadata。

    Raises:
        CacheFingerprintError: 非 DataFrame 或含不可哈希对象。
    """
    if not isinstance(df, pd.DataFrame):
        raise CacheFingerprintError(
            "content_hash_dataframe 需要 pandas.DataFrame，实际 %r"
            % (type(df).__name__,))
    dtypes = df.dtypes
    # 面板通常单 dtype；统一时只记录一次（5000 列逐列 str 约 11 ms）
    if len(dtypes) > 0 and dtypes.nunique() == 1:
        dtype_meta = str(dtypes.iloc[0])
    else:
        dtype_meta = [str(t) for t in dtypes]
    meta = canonical_json({
        "kind": "dataframe",
        "shape": list(df.shape),
        "columns": [str(c) for c in df.columns],
        "dtypes": dtype_meta,
        "index_name": None if df.index.name is None else str(df.index.name),
        "index_dtype": str(df.index.dtype),
        "columns_dtype": str(df.columns.dtype),
        "schema_version": CACHE_SCHEMA_VERSION,
    })
    digest = hashlib.sha256()
    try:
        if _numeric_panel(df):
            digest.update(memoryview(np.ascontiguousarray(df.to_numpy())))
            if index:
                digest.update(_index_hash_bytes(df.index))
        else:
            digest.update(pd.util.hash_pandas_object(
                df, index=index).to_numpy(dtype="uint64").tobytes())
    except TypeError as exc:
        bad = _unhashable_columns(df)
        detail = ("不可哈希列: %s" % bad) if bad else "含不可哈希对象"
        raise CacheFingerprintError(
            "DataFrame 内容指纹失败（%s）" % detail) from exc
    digest.update(meta.encode("utf-8"))
    return digest.hexdigest()[:16]


def content_hash_array(arr: np.ndarray) -> str:
    """ndarray 全量内容指纹（16 hex）。"""
    a = np.ascontiguousarray(arr)
    if a.dtype == object:
        raise CacheFingerprintError(
            "content_hash_array 不支持 object dtype（指针字节不稳定）")
    meta = canonical_json({
        "kind": "ndarray",
        "shape": list(a.shape),
        "dtype": str(a.dtype),
        "schema_version": CACHE_SCHEMA_VERSION,
    })
    digest = hashlib.sha256()
    digest.update(memoryview(a))
    digest.update(meta.encode("utf-8"))
    return digest.hexdigest()[:16]


def make_cache_key(
    namespace: str,
    identifier: str,
    params: Dict[str, Any],
    content_hash: str,
    code_version: str = str(CACHE_CODE_VERSION),
) -> str:
    """缓存键：namespace + identifier + 内容 hash + params + code/schema 版本。"""
    params_json = json.dumps(params, sort_keys=True, default=str)
    raw = (f"{namespace}:{identifier}:{content_hash}:{params_json}:"
           f"{code_version}:{CACHE_SCHEMA_VERSION}")
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
