import asyncio, sys
sys.path.insert(0,'.')
from modules.vessel_friction import _wave, vessel_score
def test_wave_peak():
    r=asyncio.run(_wave(10,n=20,latency=0.001)); assert r['peak']<=10 and r['done']==20
def test_score_caps_provider():
    m={"speedup_50_vs_1":48,"benchmark_cycle":{"elapsed_s":0.4},"cost_per_outcome_usd":0}
    assert vessel_score(m)==86
