# -*- coding: utf-8 -*-
"""
管道中间结果缓存

使用 parquet 格式存储中间步骤结果，避免重复计算。
缓存 key 基于输入数据全量内容指纹 + 步骤参数 + schema/code 版本。

Usage:
    cache = PipelineCache("./cache")

    # 写入缓存
    cache.set("imputation", "momentum_6m", {"method": "auto"}, input_df, result_df)

    # 读取缓存（miss 时返回 None）
    cached = cache.get("imputation", "momentum_6m", {"method": "auto"}, input_df)
    if cached is not None:
        result_df = cached
"""

import json
import logging
import os
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any
import pandas as pd

try:  # 包内导入
    from . import cache_fingerprint as _cf
except ImportError:  # 直接脚本导入（仓库根在 sys.path）
    import cache_fingerprint as _cf

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CacheEntryMeta:
    """L1 缓存条目的 sidecar 元数据（DESIGN §6.1）。"""
    schema_version: int
    code_version: str
    input_hash: str
    output_hash: str
    step_name: str
    factor_name: str
    params: Dict[str, Any]
    created_at: str


class PipelineCache:
    """
    管道中间结果缓存

    使用 parquet 格式存储中间步骤结果。
    缓存 key = make_cache_key(step_name/factor_name, params, content_hash)（16 hex）

    缓存策略:
    - 输入数据全量内容指纹（逐行 hash + metadata），中间段变更也会失效
    - sidecar `.meta.json` 校验 schema/code 版本与输出内容 hash
    - 参数变化自动失效（JSON 序列化对比）
    - 启用/禁用开关

    Parameters
    ----------
    cache_dir : str
        缓存目录路径
    enabled : bool
        是否启用缓存（默认 True）
    """

    def __init__(self, cache_dir: str = "./cache", enabled: bool = True):
        self.cache_dir = Path(cache_dir)
        self.enabled = enabled
        if enabled:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # 公开接口
    # ------------------------------------------------------------------

    def get(
        self, step_name: str, factor_name: str,
        params: Dict[str, Any], input_data: pd.DataFrame
    ) -> Optional[pd.DataFrame]:
        """
        尝试从缓存读取中间结果

        Parameters
        ----------
        step_name : str
            步骤名称（如 "imputation", "outlier"）
        factor_name : str
            因子名称
        params : Dict[str, Any]
            步骤参数
        input_data : pd.DataFrame
            输入数据（用于计算 hash）

        Returns
        -------
        pd.DataFrame or None
            缓存命中时返回 DataFrame，miss 时返回 None
        """
        if not self.enabled:
            return None

        data_hash = self._data_hash(input_data)
        key = self._make_key(step_name, factor_name, params, data_hash)
        cache_path = self.cache_dir / f"{key}.parquet"
        meta_path = self.cache_dir / f"{key}.meta.json"

        # sidecar 缺失（含旧缓存）→ MISS；旧 parquet 不删除（D9 保守）
        if not cache_path.exists() or not meta_path.exists():
            logger.debug(f"[Cache MISS] {step_name}/{factor_name}")
            return None

        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning(
                f"[Cache MISS] {step_name}/{factor_name} (meta corrupted: {exc})")
            self._safe_remove(cache_path, meta_path)
            return None

        schema_ok = meta.get("schema_version") == _cf.CACHE_SCHEMA_VERSION
        code_ok = meta.get("code_version") == str(_cf.CACHE_CODE_VERSION)
        if not schema_ok or not code_ok:
            logger.warning(
                f"[Cache MISS] {step_name}/{factor_name} "
                f"(version mismatch: schema={meta.get('schema_version')}/"
                f"{_cf.CACHE_SCHEMA_VERSION}, code={meta.get('code_version')}/"
                f"{_cf.CACHE_CODE_VERSION})")
            self._safe_remove(cache_path, meta_path)
            return None

        if meta.get("input_hash") != data_hash:
            logger.warning(
                f"[Cache MISS] {step_name}/{factor_name} (input_hash mismatch)")
            self._safe_remove(cache_path, meta_path)
            return None

        try:
            result = pd.read_parquet(cache_path)
        except Exception as exc:
            logger.warning(
                f"[Cache MISS] {step_name}/{factor_name} (data corrupted: {exc})")
            self._safe_remove(cache_path, meta_path)
            return None

        if _cf.content_hash_dataframe(result) != meta.get("output_hash"):
            logger.warning(
                f"[Cache MISS] {step_name}/{factor_name} (output_hash mismatch)")
            self._safe_remove(cache_path, meta_path)
            return None

        logger.info(f"[Cache HIT] {step_name}/{factor_name} -> {cache_path.name}")
        return result

    def set(
        self, step_name: str, factor_name: str,
        params: Dict[str, Any], input_data: pd.DataFrame,
        result: pd.DataFrame
    ):
        """
        写入缓存

        Parameters
        ----------
        step_name : str
            步骤名称（如 "imputation", "outlier"）
        factor_name : str
            因子名称
        params : Dict[str, Any]
            步骤参数
        input_data : pd.DataFrame
            输入数据（用于计算 hash）
        result : pd.DataFrame
            要缓存的结果数据
        """
        if not self.enabled:
            return

        data_hash = self._data_hash(input_data)
        key = self._make_key(step_name, factor_name, params, data_hash)
        cache_path = self.cache_dir / f"{key}.parquet"
        meta_path = self.cache_dir / f"{key}.meta.json"

        result.to_parquet(cache_path, index=True)

        meta = CacheEntryMeta(
            schema_version=_cf.CACHE_SCHEMA_VERSION,
            code_version=str(_cf.CACHE_CODE_VERSION),
            input_hash=data_hash,
            output_hash=_cf.content_hash_dataframe(result),
            step_name=step_name,
            factor_name=factor_name,
            params=params,
            created_at=datetime.now().isoformat(),
        )
        tmp_path = meta_path.with_suffix(".json.tmp")
        tmp_path.write_text(
            json.dumps(asdict(meta), sort_keys=True, default=str,
                       ensure_ascii=False),
            encoding="utf-8")
        os.replace(tmp_path, meta_path)
        logger.debug(f"[Cache SET] {step_name}/{factor_name} -> {cache_path.name}")

    def clear(self):
        """清空所有缓存文件（parquet + meta sidecar）"""
        if not self.cache_dir.exists():
            return
        removed = 0
        for pattern in ("*.parquet", "*.meta.json"):
            for f in self.cache_dir.glob(pattern):
                f.unlink()
                removed += 1
        if removed > 0:
            logger.info(f"Cache cleared: {removed} files removed")

    # ------------------------------------------------------------------
    # 内部方法
    # ------------------------------------------------------------------

    def _make_key(
        self, step_name: str, factor_name: str,
        params: Dict[str, Any], data_hash: str
    ) -> str:
        """生成缓存 key（含 schema/code 版本，旧代自然失效）。"""
        return _cf.make_cache_key(
            "pipeline", f"{step_name}/{factor_name}", params, data_hash)

    def _data_hash(self, df: pd.DataFrame) -> str:
        """DataFrame 全量内容指纹（兼容别名，见 DESIGN §D6）。"""
        return _cf.content_hash_dataframe(df)

    def _safe_remove(self, *paths: Path) -> None:
        """删除 sidecar/数据文件；失败不阻断 MISS 返回。"""
        for path in paths:
            try:
                if path.exists():
                    path.unlink()
            except OSError as exc:
                logger.warning(f"[Cache] failed to remove {path}: {exc}")
