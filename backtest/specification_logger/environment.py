# -*- coding: utf-8 -*-
"""P-039：运行环境指纹（lock hash / 解析器 / Python / 外部仓库 commit）。

纯记录：不执行 git、不安装依赖；lock 读取失败降级为 ``unknown``。
"""
from __future__ import annotations

import hashlib
import logging
import os
import platform
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


def build_environment_fingerprint(
    lock_path: str = "requirements.lock",
    repo_commits: Optional[Dict[str, str]] = None,
    resolver: str = "uv",
) -> Dict[str, Any]:
    """构造 environment 记录块（JSON 可序列化）。

    Args:
        lock_path: 依赖锁定文件路径（相对当前工作目录）。
        repo_commits: 外部仓库 commit 映射；None → 从 CI 环境变量读取。
        resolver: 实际依赖解析器（``"uv"`` / ``"pip-tools"`` / ...）。
    """
    lock_hash = "unknown"
    try:
        with open(lock_path, "rb") as f:
            lock_hash = hashlib.sha256(f.read()).hexdigest()[:16]
    except OSError:
        logger.warning(
            "环境指纹：lock 文件不可读 %s；lock_hash=unknown", lock_path)

    return {
        "lock_hash": lock_hash,
        "lock_file": lock_path,
        "resolver": resolver,
        "resolver_version": os.environ.get("UV_VERSION", "unknown"),
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "repo_commits": repo_commits or {
            "factor_pipeline": os.environ.get("GITHUB_SHA", "unknown"),
            "factor_db": os.environ.get("FACTOR_DB_REF", "unknown"),
            "factor_trading": os.environ.get("FACTOR_TRADING_REF", "unknown"),
        },
    }
