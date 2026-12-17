# -*- coding: utf-8 -*-
"""v3.9.0 验证聚合（只读）：扫描各脚本 --report-json 产物，输出统一 summary。

依据：DESIGN_SYNTHETIC_VALIDATION_TRACEABILITY.md §8（v1.3）。
P-059 双 schema 适配：除旧 4 脚本的 ``tool``/``checks`` 契约外，按 schema 识别
三族新产物：
  - p056/p057/p058 对账：``meta.{p056,p057,p058}=True`` + 非空 ``checks`` 列表；
  - ``verify_pipeline_streaming``：``mode``/``panel``/``config`` + ``equivalence_pass``
    或 ``gate``（``pass``/``ratio_pass``）；
  - ``verify_runtime_memory``：``meta.p047=True`` + ``gate`` + ``cases``。
新脚本以 ``--out``/``--output-json`` 将产物写到 ``--reports-dir``（默认
``out/verification/``）即可被聚合；``collect`` 按 schema（非文件名）识别。
退出码：pass=0、warn=0、fail=1；--strict 时缺失=1。
"""
import argparse
import json
from datetime import datetime
from pathlib import Path

__all__ = ["TOOLS", "normalize_report", "collect", "merge_status", "main"]

TOOLS = (
    "verify_capacity_impact", "verify_stat_evidence",
    "verify_portfolio_backtest", "contract_gate",
    "verify_pipeline_streaming", "verify_runtime_memory",
    "p056_multiday_capacity", "p057_regime_capacity", "p058_exq1_overlay",
)


def _normalize_artifacts(out):
    """浅拷贝 out 并把非 list 的 artifacts 归一为 []（缺失/null/标量/dict）。"""
    if not isinstance(out.get("artifacts"), list):
        out["artifacts"] = []
    return out


def _checks_from_payload(payload, tool):
    """p05x 对账 schema：要求非空 checks 列表；不合法 → None（跳过）。"""
    checks = payload.get("checks")
    if not isinstance(checks, list) or not checks:
        return None
    out = dict(payload)
    out["tool"] = tool
    return _normalize_artifacts(out)


def normalize_report(payload):
    """多族报告 → 带 tool/checks(或 status) 的浅拷贝；未知/畸形 → None。"""
    if not isinstance(payload, dict):
        return None
    tool = payload.get("tool")
    if isinstance(tool, str) and tool:
        return _normalize_artifacts(dict(payload))  # legacy 优先；artifacts 非 list → []
    meta = payload.get("meta")
    meta = meta if isinstance(meta, dict) else {}
    if meta.get("p058") is True:
        return _checks_from_payload(payload, "p058_exq1_overlay")
    if meta.get("p056") is True:
        return _checks_from_payload(payload, "p056_multiday_capacity")
    if meta.get("p057") is True:
        return _checks_from_payload(payload, "p057_regime_capacity")
    if meta.get("p047") is True:
        gate = payload.get("gate")
        if not isinstance(gate, dict):
            return None
        checks = [{"id": "gate_pass", "ok": gate.get("pass") is not False}]
        cases = payload.get("cases")
        if isinstance(cases, dict):
            for w in sorted(cases, key=str):
                case = cases[w]
                status = case.get("status") if isinstance(case, dict) else None
                checks.append({"id": "case_%s" % w, "ok": status != "error"})
        out = dict(payload)
        out["tool"] = "verify_runtime_memory"
        out["checks"] = checks
        out["status"] = "fail" if any(not c["ok"] for c in checks) else "pass"
        return _normalize_artifacts(out)
    if all(k in payload for k in ("mode", "panel", "config")):
        if "equivalence_pass" in payload:
            ok = bool(payload.get("equivalence_pass"))
            out = dict(payload)
            out["tool"] = "verify_pipeline_streaming"
            out["checks"] = [{"id": "equivalence_pass", "ok": ok}]
            out["status"] = "pass" if ok else "fail"
            return _normalize_artifacts(out)
        gate = payload.get("gate")
        if isinstance(gate, dict) and ("pass" in gate or "ratio_pass" in gate):
            checks = []
            for key in ("pass", "ratio_pass"):
                if key in gate:
                    checks.append({"id": "gate_%s" % key,
                                   "ok": gate.get(key) is not False})
            out = dict(payload)
            out["tool"] = "verify_pipeline_streaming"
            out["checks"] = checks
            out["status"] = "pass" if all(c["ok"] for c in checks) else "fail"
            return _normalize_artifacts(out)
    return None


def collect(reports_dir):
    """按 tool 取最新报告；非法/畸形/未知 schema 的文件跳过。"""
    root = Path(reports_dir)
    found = {}
    if not root.exists():
        return found
    for path in sorted(root.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        normalized = normalize_report(payload)
        if normalized is None:
            continue
        tool = normalized.get("tool")
        if not tool:
            continue
        normalized["_path"] = str(path)
        normalized["_mtime"] = path.stat().st_mtime_ns
        if tool not in found or normalized["_mtime"] >= found[tool]["_mtime"]:
            found[tool] = normalized
    return found


def _status(payload):
    declared = payload.get("status")
    if declared in ("pass", "warn", "fail"):
        return declared
    checks = payload.get("checks", [])
    return "pass" if all(item.get("ok") for item in checks) else "fail"


def merge_status(reports):
    statuses = [_status(payload) for payload in reports.values()]
    if any(item == "fail" for item in statuses):
        return "fail"
    if any(item == "warn" for item in statuses):
        return "warn"
    return "pass"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="verify_all")
    parser.add_argument("--reports-dir", default="out/verification")
    parser.add_argument("--out", default=None)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.reports_dir)
    if not root.is_absolute():
        root = Path(__file__).resolve().parent.parent / root
    out = Path(args.out) if args.out else root / "summary.json"
    if not out.is_absolute():
        out = Path(__file__).resolve().parent.parent / out

    reports = collect(root)
    overall = merge_status(reports)
    missing = [tool for tool in TOOLS if tool not in reports]

    tools = []
    for tool in TOOLS:
        payload = reports.get(tool)
        if payload is None:
            continue
        artifacts = payload.get("artifacts", [])
        sha8 = []
        for item in artifacts:
            digest = item.get("sha256") if isinstance(item, dict) else None
            if digest:
                sha8.append(str(digest)[:8])
        tools.append({
            "tool": tool,
            "status": _status(payload),
            "n_checks": len(payload.get("checks", [])),
            "n_artifacts": len(artifacts),
            "sha8": sha8,
        })

    summary = {
        "generated_at": datetime.now().isoformat(),
        "overall": overall,
        "tools": tools,
        "missing": missing,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                   encoding="utf-8")

    for row in tools:
        print("%-28s %-5s checks=%-3d artifacts=%-2d %s" % (
            row["tool"], row["status"], row["n_checks"],
            row["n_artifacts"], ",".join(row["sha8"])))
    if missing:
        print("missing: %s" % ", ".join(missing))
    print("summary: %s" % out)

    if overall == "fail":
        return 1
    if args.strict and missing:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
