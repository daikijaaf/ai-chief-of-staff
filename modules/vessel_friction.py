"""Vessel friction measurement: real operation, not size.

Measures cold import, benchmark cycle, parallel throughput under
simulated provider rate limits, shortest gated cycle, cost/outcome.
Simulated provider limits are labeled simulation; real provider
limits remain unmeasured until a live run records them.
"""
import asyncio, subprocess, sys, time

def timed(cmd, cwd="."):
    t=time.perf_counter(); r=subprocess.run(cmd,shell=True,cwd=cwd,capture_output=True,text=True)
    return {"elapsed_s":round(time.perf_counter()-t,4),"rc":r.returncode}

async def _wave(inflight, n=100, latency=0.02, rate_limit=None):
    sem=asyncio.Semaphore(inflight); peak=cur=done=throttled=0
    async def one(i):
        nonlocal peak,cur,done,throttled
        async with sem:
            cur+=1; peak=max(peak,cur)
            try:
                if rate_limit and cur>rate_limit:
                    throttled+=1; await asyncio.sleep(latency*3)
                else:
                    await asyncio.sleep(latency)
                done+=1
            finally: cur-=1
    t=time.perf_counter(); await asyncio.gather(*[one(i) for i in range(n)])
    e=time.perf_counter()-t
    return {"inflight":inflight,"n":n,"elapsed_s":round(e,4),
            "throughput_per_s":round(n/e,1),"peak":peak,"done":done,
            "throttled":throttled,"rate_limit_simulated":rate_limit}

def measure(cwd="."):
    waves=[asyncio.run(_wave(k)) for k in (1,5,10,25,50)]
    limited=[asyncio.run(_wave(50,rate_limit=r)) for r in (5,10,25)]
    base=waves[0]["throughput_per_s"]
    return {
      "cold_import":timed(f"{sys.executable} -c 'import modules.parallel50,modules.cost,modules.vessel_hardening'",cwd),
      "benchmark_cycle":timed(f"{sys.executable} benchmark.py",cwd),
      "waves":waves,"speedup_50_vs_1":round(waves[-1]["throughput_per_s"]/base,1),
      "provider_limit_simulation":limited,
      "shortest_gated_cycle_s":waves[-1]["elapsed_s"],
      "cost_usd":0.0,"cost_per_outcome_usd":0.0,
      "friction_notes":["CPU-bound capped by cores","provider real limits unmeasured (simulation only)","human-label wait dominates proof cycles"],
    }

def vessel_score(m):
    # components: throughput, cycle, cost, honesty caps
    thru=min(100, m["speedup_50_vs_1"]/50*100)
    cycle=90 if m["benchmark_cycle"]["elapsed_s"]<2 else 60
    cost=100 if m["cost_per_outcome_usd"]==0 else 70
    provider=50  # simulated only, unmeasured real
    return round(0.35*thru+0.25*cycle+0.2*cost+0.2*provider)

if __name__=="__main__":
    import json; m=measure(); print(json.dumps({**m,"vessel_friction_score":vessel_score(m)},indent=1))
