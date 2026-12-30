"""``register_forecast_run._verdict_key``: how a run finds its rubric verdict."""

from __future__ import annotations

from scripts import register_forecast_run as R


def test_verdict_key_resolution_prefers_meta_then_the_map():
    run_id, key = next(iter(R.VERDICT_MAP.items()))
    assert R._verdict_key(run_id, {}) == key
    assert R._verdict_key(run_id, {"verdict_key": "explicit"}) == "explicit"
    assert R._verdict_key("no-such-run", {}) is None
