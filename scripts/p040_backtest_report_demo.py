# -*- coding: utf-8 -*-
"""P-040 示例入口：用合成结果演示 assumptions 披露与报告渲染。

只依赖 ``backtest.report``（不加载数据层 / engine 计算路径），可离线复跑。
产物：``out/p040_report_sample.json`` / ``out/p040_report_sample.md``。
"""

import json
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (os.path.dirname(_ROOT), _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from backtest.report import build_assumptions, build_report, render_markdown  # noqa: E402

_OUT_DIR = os.path.join(_ROOT, "out")


def _sample_results():
    alignment_on = {"price_basis": "close", "execution_timing": "same_close",
                    "pit_status": "ok"}
    off = {
        "rank_icir": 0.081,
        "pearson_icir": 0.073,
        "hit_rate": 0.512,
        "turnover": 0.341,
        "spread": 0.019,
        "assumptions": build_assumptions(
            tradability_block=None, alignment=alignment_on,
            cost_model="none"),
    }
    on = {
        "rank_icir": 0.094,
        "pearson_icir": 0.088,
        "hit_rate": 0.527,
        "turnover": 0.208,
        "spread": 0.024,
        "assumptions": build_assumptions(
            tradability_block={
                "price_basis": "raw_adj_ref",
                "turnover_basis": "effective_long_only",
                "short_leg_unmodeled": True,
                "leg_scope": "long_only",
            },
            alignment=alignment_on,
            cost_model="tradability_detailed"),
    }
    return {"demo_factor_raw": off, "demo_factor_tradable": on}


def main():
    report = build_report(_sample_results(), title="P-040 Backtest Report")
    os.makedirs(_OUT_DIR, exist_ok=True)
    with open(os.path.join(_OUT_DIR, "p040_report_sample.json"), "w",
              encoding="utf-8") as f:
        json.dump(report.to_dict(), f, indent=2, ensure_ascii=False)
    with open(os.path.join(_OUT_DIR, "p040_report_sample.md"), "w",
              encoding="utf-8") as f:
        f.write(render_markdown(report))
    print("wrote out/p040_report_sample.{json,md}")


if __name__ == "__main__":
    main()
