# -*- coding: utf-8 -*-
"""P-060 T060-2：I13/I14/I16/I18/I19 变异负例（断言敏感性验证）。"""
import numpy as np

from tests.invariants import (
    alignment as alignment_inv,
    get_panel,
    overlay as overlay_inv,
    streaming as streaming_inv,
    tradability_inputs as ti_inv,
    tradability_loader as tl_inv,
)


def test_i13_sensitivity(monkeypatch):
    panel = get_panel("limit_heavy")
    ok, _ = overlay_inv.check_i13(panel)
    assert ok is True
    orig = overlay_inv.build_exq1_overlay_weights

    def _mutated(*args, **kwargs):
        return orig(*args, **kwargs) * 2.0

    monkeypatch.setattr(overlay_inv, "build_exq1_overlay_weights", _mutated)
    ok, detail = overlay_inv.check_i13(panel)
    assert ok is False
    assert "row_sum_bad" in detail


def test_i14_sensitivity(monkeypatch):
    panel = get_panel("clean")
    ok, _ = streaming_inv.check_i14(panel)
    assert ok is True
    orig = streaming_inv.transform_static_streaming

    def _mutated(*args, **kwargs):
        return orig(*args, **kwargs) + 1.0

    monkeypatch.setattr(streaming_inv, "transform_static_streaming", _mutated)
    ok, detail = streaming_inv.check_i14(panel)
    assert ok is False
    assert "first_diff=" in detail


def test_i16_sensitivity(monkeypatch):
    panel = get_panel("clean")
    ok, _ = alignment_inv.check_i16(panel)
    assert ok is True
    orig = alignment_inv.build_aligned_returns

    def _mutated(*args, **kwargs):
        r, info = orig(*args, **kwargs)
        arr = np.asarray(r, dtype=float).copy()
        arr[1:] += 0.01
        return arr, info

    monkeypatch.setattr(alignment_inv, "build_aligned_returns", _mutated)
    ok, detail = alignment_inv.check_i16(panel)
    assert ok is False
    assert "same_close first_diff=" in detail


def test_i18_sensitivity(monkeypatch):
    panel = get_panel("limit_heavy")
    ok, _ = ti_inv.check_i18(panel)
    assert ok is True
    orig = ti_inv.build_tradability_inputs

    def _mutated(*args, **kwargs):
        inputs, meta = orig(*args, **kwargs)
        meta = dict(meta)
        meta["policy_defaulted"] = True
        return inputs, meta

    monkeypatch.setattr(ti_inv, "build_tradability_inputs", _mutated)
    ok, detail = ti_inv.check_i18(panel)
    assert ok is False
    assert "policy_defaulted=True" in detail


def test_i19_sensitivity(monkeypatch):
    panel = get_panel("clean")
    ok, _ = tl_inv.check_i19(panel)
    assert ok is True
    orig = tl_inv._take_codes

    def _mutated(*args, **kwargs):
        return orig(*args, **kwargs) + 1.0

    monkeypatch.setattr(tl_inv, "_take_codes", _mutated)
    ok, detail = tl_inv.check_i19(panel)
    assert ok is False
    assert "_take_codes first_diff=" in detail
