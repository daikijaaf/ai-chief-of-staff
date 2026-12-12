import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from proof_remaining import (claim_allowed, short_prediction_ok, calibration_bins,
                             link_hit_rate, queue_completeness, happiness_proxy)

def test_proxy_forbidden():
    assert not claim_allowed("human_labels", "proxy", 1000)["allowed"]
    assert claim_allowed("human_labels", "human_gold", 100)["allowed"]
    assert not claim_allowed("calibration", "synthetic", 100000)["allowed"]

def test_short_prediction():
    assert short_prediction_ok(7, True) and not short_prediction_ok(30, True)
    assert not short_prediction_ok(3, False)

def test_calibration_empty_is_none():
    assert calibration_bins([])["brier"] is None
    r = calibration_bins([(0.9, 1), (0.1, 0)])
    assert r["n"] == 2 and r["brier"] == 0.01

def test_link_unidentifiable():
    assert link_hit_rate(0, 11) is None
    assert link_hit_rate(8, 2) == 0.8

def test_queue_and_happiness():
    assert queue_completeness(83, 68, 65) == {"due_complete": 0.1807, "source_complete": 0.2169}
    assert happiness_proxy(0) is None
