"""50x parallel capacity: concurrency, not magic CPU.

Premise attacked: "50x parallel" cannot mean 50x CPU speed on a
4-core box. It can mean, measurably:
  - 50x in-flight capacity (1 serial -> 50 concurrent) for
    I/O / API / judge / ingestion work, which is most agent work
  - ~cores-x for CPU-bound work via process pool (measured, capped)
  - dedupe/cache hits remove work entirely (measured hit rate)
  - batching amortizes per-call overhead
Claim rule: speedup only from measured elapsed/throughput.
Budget rule: hard cap ledger; routing refuses paid work past cap.
Empty-spin guard: a cycle with no evidence delta twice stops.
"""
import asyncio, hashlib, json, time
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor


class BudgetExceeded(Exception):
    pass


class BudgetLedger:
    """Hard cap. Mechanism budget only; default $10, spent tracked."""
    def __init__(self, cap_usd=10.0):
        self.cap, self.spent, self.entries = cap_usd, 0.0, []

    def charge(self, route, est_usd):
        if est_usd < 0:
            raise ValueError("negative cost")
        if self.spent + est_usd > self.cap:
            raise BudgetExceeded(
                f"cap ${self.cap:.2f} would be exceeded "
                f"(spent ${self.spent:.4f} + ${est_usd:.4f})")
        self.spent += est_usd
        self.entries.append({"route": route, "usd": est_usd})

    def report(self):
        return {"cap_usd": self.cap, "spent_usd": round(self.spent, 4),
                "remaining_usd": round(self.cap - self.spent, 4),
                "charges": len(self.entries)}


# route: (kind, est_usd_per_task) local/free first, paid last
ROUTES = {"local": 0.0, "free": 0.0, "api": 0.002}


def route_task(task, ledger, allow_paid=True):
    """Cheapest sufficient route; paid only if task needs it."""
    if task.get("needs_api") and allow_paid:
        ledger.charge("api", task.get("est_usd", ROUTES["api"]))
        return "api"
    return "free" if task.get("needs_judge") else "local"


class DedupeCache:
    def __init__(self, max_entries=100000):
        self._s, self.hits, self.misses = {}, 0, 0
        self.max_entries = max_entries

    @staticmethod
    def key(payload):
        return hashlib.sha256(json.dumps(
            payload, sort_keys=True, ensure_ascii=False
        ).encode()).hexdigest()

    def get(self, payload):
        v = self._s.get(self.key(payload))
        self.hits, self.misses = (self.hits + (v is not None),
                                  self.misses + (v is None))
        return v

    def put(self, payload, value):
        if len(self._s) >= self.max_entries:
            self._s.pop(next(iter(self._s)))  # FIFO eviction
        self._s[self.key(payload)] = value

    def stats(self):
        n = self.hits + self.misses
        return {"hits": self.hits, "misses": self.misses,
                "hit_rate": round(self.hits / n, 4) if n else None,
                "entries": len(self._s)}


def batch(items, size=50):
    return [items[i:i + size] for i in range(0, len(items), size)]


class ParallelScheduler:
    """Async priority scheduler: bounded queue = backpressure.

    max_inflight is the capacity knob (default 50 = 50x serial).
    Queue full -> submit returns 'deferred', never unbounded memory.
    """
    def __init__(self, max_inflight=50, queue_max=500,
                 timeout_s=30.0, retries=1, ledger=None):
        self.sem = asyncio.Semaphore(max_inflight)
        self.max_inflight, self.queue_max = max_inflight, queue_max
        self.timeout_s, self.retries = timeout_s, retries
        self.ledger = ledger or BudgetLedger()
        self.cache = DedupeCache()
        self.inflight = self.peak_inflight = 0
        self.done = self.failed = self.deferred = self.deduped = 0
        self.latencies = []
        self._pending = {}  # key -> Future, in-flight dedupe

    async def _run_one(self, task, fn):
        cached = self.cache.get(task["payload"])
        if cached is not None:
            self.deduped += 1
            return {"id": task["id"], "result": cached, "deduped": True}
        key = DedupeCache.key(task["payload"])
        if key in self._pending:  # identical work already in flight
            self.deduped += 1
            r = await self._pending[key]
            return {"id": task["id"], "result": r, "deduped": True}
        fut = asyncio.get_event_loop().create_future()
        self._pending[key] = fut
        try:
            out = await self._execute(task, fn)
            if not fut.done():
                fut.set_result(out.get("result"))
            return out
        finally:
            self._pending.pop(key, None)

    async def _execute(self, task, fn):
        route = route_task(task, self.ledger)
        async with self.sem:
            self.inflight += 1
            self.peak_inflight = max(self.peak_inflight, self.inflight)
            t0 = time.perf_counter()
            try:
                for attempt in range(self.retries + 1):
                    try:
                        r = await asyncio.wait_for(
                            fn(task, route), self.timeout_s)
                        break
                    except Exception:
                        if attempt == self.retries:
                            raise
                        await asyncio.sleep(0.01 * (2 ** attempt))
                self.cache.put(task["payload"], r)
                self.done += 1
                return {"id": task["id"], "result": r, "route": route}
            except Exception as e:  # failure is data, not crash
                self.failed += 1
                return {"id": task["id"], "error": type(e).__name__}
            finally:
                self.latencies.append(time.perf_counter() - t0)
                self.inflight -= 1

    async def run(self, tasks, fn):
        """Priority order; overflow deferred (backpressure)."""
        ordered = sorted(tasks, key=lambda t: -t.get("priority", 0))
        accepted, overflow = ordered[:self.queue_max], ordered[self.queue_max:]
        self.deferred += len(overflow)
        t0 = time.perf_counter()
        results = await asyncio.gather(
            *[self._run_one(t, fn) for t in accepted])
        elapsed = time.perf_counter() - t0
        return {"results": results,
                "deferred_ids": [t["id"] for t in overflow],
                "metrics": self.metrics(elapsed, len(accepted))}

    def metrics(self, elapsed, n):
        lat = sorted(self.latencies)
        def pct(p):
            return round(lat[min(len(lat) - 1, int(p * len(lat)))], 4) \
                if lat else None
        return {"tasks": n, "elapsed_s": round(elapsed, 4),
                "throughput_per_s": round(n / elapsed, 2) if elapsed else None,
                "peak_inflight": self.peak_inflight,
                "capacity_x_vs_serial": self.peak_inflight,
                "done": self.done, "failed": self.failed,
                "deferred": self.deferred, "deduped": self.deduped,
                "p50_s": pct(0.5), "p95_s": pct(0.95),
                "cache": self.cache.stats(),
                "budget": self.ledger.report()}


def cpu_pool_map(fn, items, workers=None):
    """CPU-bound: process pool, honest cores cap. fn must pickle."""
    import os
    w = workers or os.cpu_count() or 1
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=w) as ex:
        out = list(ex.map(fn, items))
    return {"results": out, "workers": w,
            "elapsed_s": round(time.perf_counter() - t0, 4)}


def thread_pool_map(fn, items, workers=50):
    """Blocking I/O: thread pool, 50 concurrent by default."""
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        out = list(ex.map(fn, items))
    return {"results": out, "workers": workers,
            "elapsed_s": round(time.perf_counter() - t0, 4)}


class EmptySpinGuard:
    """Two cycles with no evidence delta -> stop, do not spin."""
    def __init__(self, max_stagnant=2):
        self.stagnant, self.max_stagnant = 0, max_stagnant

    def observe(self, evidence_delta):
        self.stagnant = 0 if evidence_delta > 0 else self.stagnant + 1
        return {"continue": self.stagnant < self.max_stagnant,
                "stagnant_cycles": self.stagnant}


def capacity_plan(serial_inflight=1, target_x=50, cores=4):
    return {"target_inflight": serial_inflight * target_x,
            "io_capacity_x": target_x,
            "cpu_capacity_x_cap": cores,
            "claim": None,
            "note": "50x = in-flight concurrency for I/O/API/judge "
                    "work; CPU speedup capped near cores; both "
                    "claimed only from measured throughput"}
