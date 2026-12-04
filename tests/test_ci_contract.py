# -*- coding: utf-8 -*-
"""P-039 T039-10：CI 安装链静态契约（hash 安装 / refs / pip check）。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CI = ROOT / ".github" / "workflows" / "ci.yml"


def _text():
    return CI.read_text(encoding="utf-8")


def test_t039_10_lock_hash_install():
    text = _text()
    assert "requirements.lock" in text
    assert "--require-hashes" in text
    assert "pip install --require-hashes -r requirements.lock" in text


def test_t039_10_external_refs_pinned():
    text = _text()
    for token in ("UV_VERSION", "FACTOR_DB_REF", "FACTOR_TRADING_REF"):
        assert token in text, token
    assert "git fetch --depth 1" in text
    assert "git checkout" in text


def test_t039_10_no_deps_and_pip_check():
    text = _text()
    assert "--no-deps" in text
    assert "pip check" in text


def test_t039_10_no_all_extra_resolution():
    """禁止 `pip install -e ".[all]"` 触发的依赖解析路径。"""
    text = _text()
    assert '-e ".[all]"' not in text
    assert "pip install -e \".[all]\" || pip install -e \".[dev]\"" not in text
