# -*- coding: utf-8 -*-
"""v3.9.0 E5（S6）：验证聚合验收（T390-36 ~ T390-38）。"""
import importlib.util
import json
from pathlib import Path

_PATH = Path(__file__).resolve().parents[1] / "scripts" / "verify_all.py"
_SPEC = importlib.util.spec_from_file_location("verify_all_v390", _PATH)
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)

collect = _MOD.collect
merge_status = _MOD.merge_status
main = _MOD.main
normalize_report = _MOD.normalize_report
TOOLS = _MOD.TOOLS


def _report(tool, ok=True, status=None, artifacts=None):
    payload = {
        "tool": tool,
        "generated_at": "2026-11-19T00:00:00",
        "checks": [{"id": "c1", "ok": ok}],
        "artifacts": artifacts or [],
    }
    if status:
        payload["status"] = status
    return payload


def _write(directory, payload, name=None):
    path = directory / (name or ("%s.json" % payload["tool"]))
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_t390_36_aggregate(tmp_path):
    _write(tmp_path, _report("verify_capacity_impact", artifacts=[
        {"path": "a.json", "sha256": "82728ce1" + "0" * 56}]))
    _write(tmp_path, _report("verify_stat_evidence"))
    _write(tmp_path, _report("verify_portfolio_backtest"))
    out = tmp_path / "summary.json"
    code = main(["--reports-dir", str(tmp_path), "--out", str(out)])
    assert code == 0
    summary = json.loads(out.read_text(encoding="utf-8"))
    assert summary["overall"] == "pass"
    assert len(summary["tools"]) == 3
    assert sum(item["n_checks"] for item in summary["tools"]) == 3
    assert summary["tools"][0]["sha8"] == ["82728ce1"]
    written = {"verify_capacity_impact", "verify_stat_evidence",
               "verify_portfolio_backtest"}
    assert summary["missing"] == [t for t in TOOLS if t not in written]
    assert "contract_gate" in summary["missing"]


def test_t390_37_missing_tolerance(tmp_path):
    _write(tmp_path, _report("verify_capacity_impact"))
    _write(tmp_path, _report("verify_stat_evidence"))
    out = tmp_path / "summary.json"
    code = main(["--reports-dir", str(tmp_path), "--out", str(out)])
    assert code == 0
    summary = json.loads(out.read_text(encoding="utf-8"))
    assert summary["overall"] == "pass"
    written = {"verify_capacity_impact", "verify_stat_evidence"}
    assert summary["missing"] == [t for t in TOOLS if t not in written]
    assert [item["tool"] for item in summary["tools"]] == [
        "verify_capacity_impact", "verify_stat_evidence"]


def test_t390_38_exit_codes(tmp_path):
    reports = collect(tmp_path)
    assert merge_status(reports) == "pass"

    _write(tmp_path, _report("verify_capacity_impact", ok=False))
    out = tmp_path / "summary.json"
    assert main(["--reports-dir", str(tmp_path), "--out", str(out)]) == 1

    # 恢复为通过，strict 下缺失 → 1
    _write(tmp_path, _report("verify_capacity_impact", ok=True))
    assert main(["--reports-dir", str(tmp_path), "--out", str(out),
                 "--strict"]) == 1
    # 非 strict 缺失 → 0
    assert main(["--reports-dir", str(tmp_path), "--out", str(out)]) == 0


def test_t390_41_collect_skips_non_dict(tmp_path):
    """审计 H3 回归：顶层非 dict 的合法 JSON 必须跳过而非 crash。"""
    # 非法 payload（str/list 顶层）不经 _write（其按 payload["tool"] 命名），直写
    (tmp_path / "junk1.json").write_text(
        json.dumps("junk-string"), encoding="utf-8")
    (tmp_path / "junk2.json").write_text(json.dumps([1, 2, 3]), encoding="utf-8")
    _write(tmp_path, _report("verify_capacity_impact", ok=True))
    reports = collect(tmp_path)
    assert set(reports) == {"verify_capacity_impact"}


# =============================================================================
# P-059 T059-13：verify_all 双 schema 适配（三族 schema / 负例 / TOOLS 注册表）
# =============================================================================

_OLD4 = ("verify_capacity_impact", "verify_stat_evidence",
         "verify_portfolio_backtest", "contract_gate")
_NEW5 = ("verify_pipeline_streaming", "verify_runtime_memory",
         "p056_multiday_capacity", "p057_regime_capacity",
         "p058_exq1_overlay")


def _write_raw(directory, name, payload):
    path = directory / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_t059_tools_registry_guard():
    assert tuple(TOOLS[:4]) == _OLD4
    assert len(TOOLS) == 9
    assert len(set(TOOLS)) == 9
    assert set(_NEW5) <= set(TOOLS)


def test_t059_p058_p056_p057_schema_normalized(tmp_path):
    d = tmp_path / "pass"
    d.mkdir()
    _write_raw(d, "a.json", {
        "meta": {"p058": True}, "baseline": {}, "reconciliation": {},
        "floor_sensitivity": {},
        "checks": [{"id": "c1", "ok": True, "detail": ""}]})
    _write_raw(d, "b.json", {
        "meta": {"p056": True}, "baseline": {}, "multiday": {},
        "delay_cost": {}, "execution_days": {},
        "checks": [{"id": "c1", "ok": True}, {"id": "c2", "ok": True}]})
    _write_raw(d, "c.json", {
        "meta": {"p057": True}, "baseline": {},
        "checks": [{"id": "c1", "ok": True}]})
    out = d / "summary.json"
    code = main(["--reports-dir", str(d), "--out", str(out)])
    assert code == 0
    summary = json.loads(out.read_text(encoding="utf-8"))
    rows = {row["tool"]: row for row in summary["tools"]}
    assert set(rows) == {"p056_multiday_capacity", "p057_regime_capacity",
                         "p058_exq1_overlay"}
    assert rows["p058_exq1_overlay"]["status"] == "pass"
    assert rows["p058_exq1_overlay"]["n_checks"] == 1
    assert rows["p056_multiday_capacity"]["n_checks"] == 2
    assert all(t not in summary["missing"] for t in rows)

    d2 = tmp_path / "fail"
    d2.mkdir()
    _write_raw(d2, "bad.json", {
        "meta": {"p058": True}, "checks": [{"id": "c1", "ok": False}]})
    out2 = d2 / "summary.json"
    code = main(["--reports-dir", str(d2), "--out", str(out2)])
    assert code == 1
    summary = json.loads(out2.read_text(encoding="utf-8"))
    rows = {row["tool"]: row for row in summary["tools"]}
    assert rows["p058_exq1_overlay"]["status"] == "fail"
    assert summary["overall"] == "fail"


def test_t059_streaming_schema_normalized(tmp_path):
    d = tmp_path / "eq"
    d.mkdir()
    _write_raw(d, "s.json", {"mode": "equivalence", "panel": {},
                             "config": {}, "equivalence_pass": True})
    reports = collect(d)
    assert set(reports) == {"verify_pipeline_streaming"}
    assert reports["verify_pipeline_streaming"]["status"] == "pass"
    assert reports["verify_pipeline_streaming"]["checks"] == [
        {"id": "equivalence_pass", "ok": True}]

    d2 = tmp_path / "eq_fail"
    d2.mkdir()
    _write_raw(d2, "s.json", {"mode": "equivalence", "panel": {},
                              "config": {}, "equivalence_pass": False})
    reports = collect(d2)
    assert reports["verify_pipeline_streaming"]["status"] == "fail"

    d3 = tmp_path / "gate"
    d3.mkdir()
    _write_raw(d3, "g.json", {"mode": "streaming", "panel": {},
                              "config": {},
                              "gate": {"pass": None, "ratio_pass": False}})
    reports = collect(d3)
    assert reports["verify_pipeline_streaming"]["status"] == "fail"

    d4 = tmp_path / "gate_none"
    d4.mkdir()
    _write_raw(d4, "g.json", {"mode": "baseline", "panel": {},
                              "config": {},
                              "gate": {"pass": None, "ratio_pass": None}})
    reports = collect(d4)
    assert reports["verify_pipeline_streaming"]["status"] == "pass"


def test_t059_runtime_memory_schema_normalized(tmp_path):
    d = tmp_path / "ok"
    d.mkdir()
    _write_raw(d, "r.json", {
        "meta": {"p047": True}, "payload": {},
        "cases": {"1": {"status": "ok"}, "4": {"status": "skipped"}},
        "gate": {"pass": None}})
    reports = collect(d)
    assert set(reports) == {"verify_runtime_memory"}
    assert reports["verify_runtime_memory"]["status"] == "pass"

    d2 = tmp_path / "err"
    d2.mkdir()
    _write_raw(d2, "r.json", {
        "meta": {"p047": True}, "payload": {},
        "cases": {"4": {"status": "error"}}, "gate": {"pass": None}})
    reports = collect(d2)
    assert reports["verify_runtime_memory"]["status"] == "fail"

    d3 = tmp_path / "gate_fail"
    d3.mkdir()
    _write_raw(d3, "r.json", {
        "meta": {"p047": True}, "payload": {},
        "cases": {"4": {"status": "ok"}}, "gate": {"pass": False}})
    reports = collect(d3)
    assert reports["verify_runtime_memory"]["status"] == "fail"


def test_t059_all_tools_present_strict_pass(tmp_path):
    """P-059 验收③：9 工具齐备时 --strict 不因 missing 退出 1。"""
    for tool in _OLD4:
        _write(tmp_path, _report(tool, ok=True))
    _write_raw(tmp_path, "s.json", {"mode": "equivalence", "panel": {},
                                    "config": {}, "equivalence_pass": True})
    _write_raw(tmp_path, "r.json", {"meta": {"p047": True}, "payload": {},
                                    "cases": {"4": {"status": "ok"}},
                                    "gate": {"pass": None}})
    _write_raw(tmp_path, "a.json", {"meta": {"p056": True},
                                    "checks": [{"id": "c1", "ok": True}]})
    _write_raw(tmp_path, "b.json", {"meta": {"p057": True},
                                    "checks": [{"id": "c1", "ok": True}]})
    _write_raw(tmp_path, "c.json", {"meta": {"p058": True},
                                    "checks": [{"id": "c1", "ok": True}]})
    out = tmp_path / "summary.json"
    assert main(["--reports-dir", str(tmp_path), "--out", str(out),
                 "--strict"]) == 0
    summary = json.loads(out.read_text(encoding="utf-8"))
    assert summary["missing"] == []
    assert summary["overall"] == "pass"
    assert len(summary["tools"]) == 9


def test_t059_unknown_schema_skipped_and_legacy_priority(tmp_path):
    _write_raw(tmp_path, "u.json", {"foo": 1})
    _write_raw(tmp_path, "p.json", {
        "tool": "contract_gate", "meta": {"p058": True},
        "checks": [{"id": "c", "ok": True}]})
    _write_raw(tmp_path, "m1.json", {"meta": {"p058": True}, "checks": []})
    _write_raw(tmp_path, "m2.json", {"meta": {"p058": True}})
    _write_raw(tmp_path, "m3.json", {"meta": {"p058": True}, "checks": "x"})
    reports = collect(tmp_path)
    assert set(reports) == {"contract_gate"}
    assert reports["contract_gate"]["tool"] == "contract_gate"


# =============================================================================
# P-060 T060-1：O-1 artifacts 非 list 窄归一（缺失/null/标量/dict → []）
# =============================================================================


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
