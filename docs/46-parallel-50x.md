# Parallel 50x capacity (v1.52.0)

## Premise attack
- "50x parallel = 50x CPU speed" FALLEN: this host has 4 cores;
  CPU-bound speedup caps near cores (process pool), thread pool
  on CPU work measured slower (GIL): serial 40 hash tasks 0.051s
  vs 50 threads 0.073s.
- "50x in-flight capacity for I/O/API/judge/ingestion work"
  SURVIVED, measured below. Most agent work waits on latency.
- "More concurrency is always better" FALLEN: unbounded queues
  eat memory and rate limits; bounded queue + backpressure +
  budget hard cap are part of the mechanism.
- "Cache dedupe is free speed" SURVIVED with race fix: naive
  check-then-put deduped 0/50 concurrent duplicates; in-flight
  future sharing deduped 50/50.

## Mechanism (modules/parallel50.py, stdlib only)
- ParallelScheduler: asyncio semaphore max_inflight=50 (knob),
  priority order, bounded queue (default 500) with deferred
  overflow = backpressure, timeout, retry with backoff cap,
  per-task failure as data, p50/p95/throughput/peak metrics.
- DedupeCache: content-hash, FIFO eviction, hit-rate stats;
  in-flight identical work shares one future.
- Batching helper (default 50) for API/judge fan-out.
- Routing local -> free -> api; BudgetLedger hard cap
  (default $10 mechanism budget), paid route refused past cap.
  This build spent $0.00; cap is enforced in code and tests.
- Thread pool (blocking I/O, 50) and process pool (CPU, cores).
- EmptySpinGuard: two cycles without evidence delta stop.

## Measured (100 tasks, 20ms simulated I/O latency each)
- Serial (inflight 1): 2.036s, 49.1 tasks/s, peak inflight 1
- Parallel50: 0.043s, 2304.9 tasks/s, peak inflight 50
  = 46.9x measured throughput, 50x in-flight capacity
- Parallel50 with 50% duplicates: 0.022s, 4585 tasks/s,
  deduped 50 (work removed, not just overlapped)
- Backpressure queue_max=10, 25 submitted: 10 done, 15 deferred
- Budget spent: $0.00 of $10 cap

## Limits / undecided
- Simulated latency, not live API rate limits; real providers
  may throttle below 50 concurrent. Route caps per provider
  are the next measurement.
- CPU-bound work: ~cores-x only. Claiming 50x there is refused.
- Degrees unchanged: soul 81, vessel 92, proof 31, set 64.
  Capacity is vessel; field throughput on real workloads is
  the proof hole this closes next, named explicitly.
