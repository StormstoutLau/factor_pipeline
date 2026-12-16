# -*- coding: utf-8 -*-
"""v3.9.0 E2（S3）：不变量常驻 + 注册表自检（P-059 由 12 条扩至 20 条）。"""
import pytest

from tests.invariants import INVARIANTS, Invariant, register, run_all
from tests.synthetic import SCENARIOS


@pytest.mark.parametrize("inv", INVARIANTS, ids=[item.name for item in INVARIANTS])
def test_invariant(inv):
    results = {name: (ok, detail) for name, ok, detail in run_all()}
    ok, detail = results[inv.name]
    assert ok, "[%s] %s" % (inv.name, detail)


def test_registry_rejects_duplicate():
    dup = Invariant(
        name=INVARIANTS[0].name, module="x", kind="bound",
        scenario="clean", check=lambda panel: (True, ""))
    with pytest.raises(ValueError):
        register(dup)


def test_registry_unique_and_nonempty():
    assert len(INVARIANTS) == 20
    assert len({item.name for item in INVARIANTS}) == 20
    assert all(item.scenario in SCENARIOS for item in INVARIANTS)
    assert all(item.kind in ("bound", "monotonic", "invariant", "equivalence")
               for item in INVARIANTS)


NEW_INVARIANT_NAMES = (
    "I13_overlay_weights_domain",
    "I14_streaming_batch_equivalence",
    "I15_pit_mask_pre_listing",
    "I16_alignment_same_close_identity",
    "I17_report_assumptions_gate",
    "I18_tradability_inputs_contract",
    "I19_tradability_loader_alignment",
    "I20_execution_alignment_identity",
)
NEW_INVARIANT_MODULES = (
    "backtest.overlay", "streaming", "backtest.pit_mask", "backtest.alignment",
    "backtest.report", "backtest.tradability_inputs",
    "backtest.tradability_loader", "backtest.execution.shell.alignment",
)


def test_new_invariant_coverage():
    names = {item.name for item in INVARIANTS}
    modules = {item.module for item in INVARIANTS}
    assert set(NEW_INVARIANT_NAMES) <= names
    assert set(NEW_INVARIANT_MODULES) <= modules
