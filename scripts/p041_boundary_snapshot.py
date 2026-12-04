# -*- coding: utf-8 -*-
"""P-041 仲裁区 before/after 快照：3 个确定性合成因子（seed=20261204）。

产物：``out/p041_boundary_before_after.json`` / ``.md``。
只依赖 numpy/pandas 与分类两模块，不加载真实数据，可复跑。
"""

import json
import os
import sys

import numpy as np
import pandas as pd

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (os.path.dirname(_ROOT), _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from factor_pipeline.modules.factor_fingerprint import (  # noqa: E402
    AdaptiveFactorClassifier,
    FactorFingerprinter,
)
from factor_pipeline.modules.statistical_classifier import (  # noqa: E402
    StatisticalClassifier,
)

SEED = 20261204
T, N = 120, 30
TARGETS = (("synth_ar1_042", 0.45), ("synth_ar1_062", 0.62),
           ("synth_ar1_095", 0.95))


def _ar1_panel(rng, phi):
    x = np.zeros((T, N))
    eps = rng.normal(0.0, 1.0, (T, N))
    for t in range(1, T):
        x[t] = phi * x[t - 1] + eps[t]
    index = pd.date_range("2022-01-03", periods=T, freq="B")
    return pd.DataFrame(x, index=index,
                        columns=[f"s{i:03d}" for i in range(N)])


def _reason(in_zone, ev, res):
    if not in_zone:
        return "outside_zone_prior"
    if not ev.eligible:
        return ev.reason
    if res.label_source == "stat_test":
        return "in_zone_stat_decision"
    return "in_zone_not_testable"


def main():
    rng = np.random.default_rng(SEED)
    fingerprinter = FactorFingerprinter()
    sc = StatisticalClassifier()
    clf = AdaptiveFactorClassifier()
    d_thr = clf.config.dynamic_ar1_threshold
    s_thr = clf.config.static_ar1_threshold

    rows = []
    for name, phi in TARGETS:
        df = _ar1_panel(rng, phi)
        fp = fingerprinter.extract_fingerprint(df)
        ev = sc.evidence(df)
        res = clf.classify(fp, ev)
        ar1 = float(fp.ar1_median)
        in_zone = bool(d_thr < ar1 < s_thr)
        rows.append({
            "factor": name,
            "ar1_median": ar1,
            "in_zone": in_zone,
            "tau_mu": float(np.nanmedian(ev.tau_mu)) if ev.eligible else None,
            "vr_z2": float(np.nanmedian(ev.vr_z2)) if ev.eligible else None,
            "tau_crit": float(ev.tau_crit) if ev.eligible else None,
            "is_stationary": bool(np.mean(ev.is_stationary) >= 0.5)
            if ev.eligible else False,
            "vr_rejects": bool(np.mean(ev.vr_rejects) >= 0.5)
            if ev.eligible else False,
            "prior_type": (res.prior_type or res.primary_type).value,
            "prior_prob": float(res.prior_prob),
            "after_type": res.primary_type.value,
            "label_source": res.label_source,
            "reason": _reason(in_zone, ev, res),
        })

    out_dir = os.path.join(_ROOT, "out")
    os.makedirs(out_dir, exist_ok=True)
    payload = {
        "generated_by": "scripts/p041_boundary_snapshot.py",
        "seed": SEED,
        "targets": {name: phi for name, phi in TARGETS},
        "rows": rows,
    }
    with open(os.path.join(out_dir, "p041_boundary_before_after.json"), "w",
              encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    cols = ["factor", "ar1_median", "in_zone", "tau_mu", "vr_z2", "tau_crit",
            "is_stationary", "vr_rejects", "prior_type", "prior_prob",
            "after_type", "label_source", "reason"]
    lines = ["| " + " | ".join(cols) + " |",
             "| " + " | ".join(["---"] * len(cols)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(row[c]) for c in cols) + " |")
    with open(os.path.join(out_dir, "p041_boundary_before_after.md"), "w",
              encoding="utf-8") as f:
        f.write("# P-041 仲裁区 before/after（seed=%d）\n\n" % SEED)
        f.write("\n".join(lines) + "\n")
    print("wrote out/p041_boundary_before_after.{json,md}")


if __name__ == "__main__":
    main()
