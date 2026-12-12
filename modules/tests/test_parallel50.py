import asyncio, os, sys, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from parallel50 import (ParallelScheduler, BudgetLedger, BudgetExceeded,
                        batch, EmptySpinGuard, capacity_plan,
                        thread_pool_map)

def io_tasks(n, dup=0):
    return [{"id": i, "payload": {"x": i % (n - dup) if dup else i}}
            for i in range(n)]

async def fake_io(task, route):
    await asyncio.sleep(0.02)
    return task["payload"]["x"] * 2

class Parallel50Test(unittest.TestCase):
    def test_50x_inflight_throughput(self):
        s = asyncio.run(ParallelScheduler(max_inflight=1).run(
            io_tasks(100), fake_io))["metrics"]
        p = asyncio.run(ParallelScheduler(max_inflight=50).run(
            io_tasks(100), fake_io))["metrics"]
        self.assertEqual(p["peak_inflight"], 50)
        self.assertGreater(p["throughput_per_s"],
                           20 * s["throughput_per_s"])

    def test_backpressure_defers_overflow(self):
        out = asyncio.run(ParallelScheduler(
            max_inflight=5, queue_max=10).run(io_tasks(25), fake_io))
        self.assertEqual(len(out["deferred_ids"]), 15)
        self.assertEqual(out["metrics"]["done"], 10)

    def test_inflight_dedupe_removes_work(self):
        out = asyncio.run(ParallelScheduler(max_inflight=50).run(
            io_tasks(100, dup=50), fake_io))
        self.assertGreaterEqual(out["metrics"]["deduped"], 40)

    def test_budget_hard_cap(self):
        led = BudgetLedger(cap_usd=10.0)
        led.charge("api", 9.99)
        with self.assertRaises(BudgetExceeded):
            led.charge("api", 0.02)
        self.assertEqual(led.report()["spent_usd"], 9.99)

    def test_batch_guard_capacity(self):
        self.assertEqual([len(b) for b in batch(list(range(120)), 50)],
                         [50, 50, 20])
        g = EmptySpinGuard()
        self.assertTrue(g.observe(1)["continue"])
        self.assertTrue(g.observe(0)["continue"])
        self.assertFalse(g.observe(0)["continue"])
        plan = capacity_plan(cores=4)
        self.assertEqual(plan["target_inflight"], 50)
        self.assertEqual(plan["cpu_capacity_x_cap"], 4)
        self.assertIsNone(plan["claim"])

    def test_thread_pool_blocking_io(self):
        def slow(x):
            time.sleep(0.02); return x
        out = thread_pool_map(slow, list(range(50)), workers=50)
        self.assertLess(out["elapsed_s"], 0.5)
        self.assertEqual(len(out["results"]), 50)

if __name__ == "__main__":
    unittest.main()
