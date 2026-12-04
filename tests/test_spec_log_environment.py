# -*- coding: utf-8 -*-
"""P-039 T039-9：规格日志 environment 指纹（兼容旧记录 + 可复算）。"""
import hashlib
import json
from pathlib import Path

import pytest


def _logger(tmp_path):
    from backtest.specification_logger.spec_log import SpecificationLogger
    return SpecificationLogger(str(tmp_path))


def _records(path):
    return [json.loads(line) for line in
            Path(path).read_text(encoding="utf-8").splitlines() if line]


def test_t039_9_legacy_record_fields_unchanged(tmp_path):
    """environment=None → 旧记录字段集合逐字段一致。"""
    lg = _logger(tmp_path)
    h = lg.log_run({"lag": 3}, {"ic": 0.1}, factor_name="f1")
    rec = _records(lg.log_path)[0]
    assert set(rec) == {"timestamp", "run_type", "factor_name", "config",
                        "result", "commit_hash"}
    payload = {k: v for k, v in rec.items()
               if k not in ("timestamp", "commit_hash")}
    assert hashlib.sha1(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:8] == h


def test_t039_9_environment_written_and_recomputable(tmp_path):
    """environment 非 None → 写入 record 并参与 commit_hash（可复算）。"""
    lg = _logger(tmp_path)
    env = {"lock_hash": "abcd1234", "python": "3.13.5", "resolver": "uv"}
    h = lg.log_run({"lag": 3}, {"ic": 0.1}, factor_name="f1",
                   environment=env)
    rec = _records(lg.log_path)[0]
    assert rec["environment"] == env
    payload = {k: v for k, v in rec.items()
               if k not in ("timestamp", "commit_hash")}
    assert hashlib.sha1(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:8] == h


def test_t039_9_v2_environment_not_in_content_hash(tmp_path):
    """v2：environment 不进入 content_hash（同一 spec 跨环境同 content_hash），
    但参与 commit_hash（可追溯）。"""
    lg = _logger(tmp_path)
    kwargs = dict(
        config={"lag": 3}, result={"ic": 0.1}, factor_name="f1",
        spec_id="spec-1", values=[0.1, 0.2, 0.3], value_type="returns",
        spec={"lag": 3, "neutralize": ["industry"]})
    lg.log_run(environment={"lock_hash": "aaaa"}, **kwargs)
    lg.log_run(environment={"lock_hash": "bbbb"}, **kwargs)
    rec_a, rec_b = _records(lg.log_path)
    assert rec_a["content_hash"] == rec_b["content_hash"]
    assert rec_a["commit_hash"] != rec_b["commit_hash"]
    for rec in (rec_a, rec_b):
        payload = {k: v for k, v in rec.items()
                   if k not in ("timestamp", "content_hash", "commit_hash")}
        assert hashlib.sha1(
            json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()[:8] == rec["commit_hash"]


def test_t039_9_build_environment_fingerprint(tmp_path):
    """environment.py：lock hash 可复算；缺失 → unknown；resolver 参数化。"""
    from backtest.specification_logger.environment import (
        build_environment_fingerprint)
    lock = tmp_path / "requirements.lock"
    lock.write_bytes(b"numpy==1.26.0\n")
    env = build_environment_fingerprint(
        lock_path=str(lock), resolver="pip-tools")
    assert env["lock_hash"] == hashlib.sha256(
        b"numpy==1.26.0\n").hexdigest()[:16]
    assert env["lock_file"] == str(lock)
    assert env["resolver"] == "pip-tools"
    assert env["python"] and env["implementation"] and env["platform"]
    assert set(env["repo_commits"]) == {
        "factor_pipeline", "factor_db", "factor_trading"}

    missing = build_environment_fingerprint(
        lock_path=str(tmp_path / "nope.lock"))
    assert missing["lock_hash"] == "unknown"
    assert missing["resolver"] == "uv"


def test_t039_9_environment_absent_key_not_written(tmp_path):
    """旧记录读取路径不依赖 environment 键（向后兼容）。"""
    lg = _logger(tmp_path)
    lg.log_run({"a": 1}, {"ic": 0.0})
    assert "environment" not in _records(lg.log_path)[0]
