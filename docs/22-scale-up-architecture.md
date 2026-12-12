# Scale-up architecture

How one chief-of-staff instance grows into many nodes, many agents,
and many owners without changing its safety semantics. Code:
`modules/scale.py` (stdlib only, deterministic, time injected).
Tests: `modules/tests/test_scale.py` (31 tests).

This is the policy and simulation layer. It decides what must hold;
the operator's infrastructure (transport, consensus, object storage,
GPU fleet, PKI) enforces it. Where a mechanism is design-only, this
document says so plainly.

## Shape

```
owners --> gateway --> scheduler (CPU/GPU queue, aging, backpressure)
                          |
              agent population (autoscaled, budget-capped)
                          |
        +-----------------+------------------+
        |                                    |
  sharded ledger (AP, merge on heal)   CP store (quorum writes)
  hot/warm/cold data lake              money, permissions, deletions
        |
  skill registry federation      cross-owner learning (consent gate)
```

Nodes register in a node registry, heartbeat, and are marked alive,
suspect, or dead by heartbeat age. Shards (not keys) are placed on
nodes by a consistent hash ring, so adding a node remaps roughly
1/N of shards instead of nearly all of them.

## Federation and partitions

Quorum is computed against registered membership, never against the
currently-alive set. Counting only alive nodes is how both sides of
a partition convince themselves they hold a majority. A node that
stops heartbeating does not shrink the quorum denominator; planned
deregistration does, and is only for drained nodes.

Consistency is chosen per data class, not globally:

| Data class | Mode | Partition behaviour |
|---|---|---|
| Money, permissions, deletions, consent records | CP | Writes refused without quorum |
| Ledgers, thoughts, drafts, evidence | AP | Writes accepted locally, merge on heal, conflicts quarantine |
| Skill metadata | AP with quarantine | Same name+version, different digest: kept local, flagged |
| Heartbeats, load reports | Best effort | Stale data expires by age |

The AP half only works because the ledger is append-only with
content hashes, Lamport ordering, idempotent entry ids, and merge
as a union. A conflicting entry id is reported, never overwritten.
Two writers extending the same shard tip produce a fork that
`verify()` reports instead of hiding.

Design-only: no transport, no Raft/Paxos, no membership-change
protocol, no Byzantine tolerance. Quorum arithmetic here is the
decision rule a real consensus layer must implement, not a
substitute for one. Minimum viable federation is 3 nodes; 2 nodes
cannot distinguish a partition from a death.

## Sharded ledgers

Keys route to a fixed number of shards by hash; shards route to
nodes by the consistent hash ring (128 virtual nodes per node by
default). Replica placement walks the ring for distinct nodes.
Shard count is fixed at creation: resharding means a new ledger and
a replay, or enough shards up front that nodes, not shards, are the
unit of growth. 16 shards suit a pilot; plan shard count for the
largest expected ledger, since it is cheap to have empty shards and
expensive to reshard a live one.

## Agent population scaling

Desired agents come from three signals, taking the maximum: queue
depth per agent, utilisation against target, and p95 latency against
target. Scale up fast (one sample, 60s cooldown, at most 2x per
step). Scale down slow (3 consecutive low samples, 300s cooldown),
because flapping agents lose warm context. A monthly budget caps
the ceiling and the decision says so in its reasons; silent
under-provisioning is how a budget becomes an outage nobody chose.

## Data lake tiers

| Tier | Rule (defaults) | Retrieval | Illustrative rate |
|---|---|---|---|
| Hot | age <= 30d, or >= 20 reads/30d, or pinned | milliseconds | $0.023/GB-month |
| Warm | age <= 180d, or >= 2 reads/30d | seconds | $0.0125/GB-month |
| Cold | older and unread | minutes to hours | $0.0036/GB-month |

Rates are the shape of public object-storage list prices, not a
quote; replace them with the operator's provider prices. A legal
hold blocks deletion, not tiering. Deletion requires an explicit
retention expiry; age alone never deletes. Nothing user-facing may
depend on a synchronous cold read.

## Compute scheduling

One priority queue over CPU and GPU workers. Effective priority
grows with wait time (aging), so steady high-priority load cannot
starve low-priority work forever. CPU-only jobs prefer CPU-only
workers, keeping GPU capacity for GPU jobs. Per-owner running caps
stop one owner from occupying the fleet. The queue is bounded:
when full, submissions are rejected explicitly so callers shed,
defer, or scale. Accepted work is never silently dropped; deadline
misses are flagged on assignment, not hidden.

Design-only: no preemption, no gang scheduling, no GPU memory
model, no worker failure recovery beyond capacity freeing on
completion. A production scheduler (Kubernetes, Slurm, Ray) should
own placement; this module owns the policy it must follow.

## Skill marketplace and registry federation

Trust tiers: unverified, community, verified, official. A manifest
claims a tier; the claim counts only when its signature verifies
against a secret the registry trusts for that publisher. Unsigned
or badly signed manifests are downgraded to unverified, so discovery
works while installation stays gated. High-risk permissions
(spending, external sending, credentials, filesystem write, network
egress, shell) require verified tier or above, whatever the
installer granted. Federation merges peer metadata: duplicates
deduplicate, digest conflicts quarantine, yanks propagate.

Honest limit: signing here is an HMAC placeholder with a shared
secret. It proves the metadata shape and the verification gate. A
shared secret cannot identify a publisher to third parties, so this
must not ship as "signed skills". Production needs asymmetric
signatures (for example Ed25519), publisher keys pinned in a trust
store, key rotation and revocation, and a transparency log.

## Cross-owner anonymised learning

Aggregate only, behind explicit per-owner, per-scope, expiring
consent. The rules, all enforced before any number leaves:

- Contributions are allowlisted aggregates (metric, value, count).
  A record carrying raw fields is rejected, not scrubbed.
- Release requires at least k distinct consenting owners (default
  k=25) and no single owner above 50% of the total, which would let
  others back out that owner's value.
- Revocation removes an owner's contributions from future releases.
- Output contains no per-owner values, ever.
- Optional Laplace noise over per-owner-clipped sums gives a
  differential-privacy guarantee for the released sum, if epsilon
  is budgeted across releases. Without noise this is k-anonymity
  only, which does not stop differencing attacks across overlapping
  releases; every release is logged for audit.

Honest limit: contributions are stored per owner inside the process
so revocation can work, which means the operator can see them.
Secure aggregation, where owners submit shares no single party can
read, is design-only here and required before real cross-owner
deployment. Consent records themselves are CP data (see above).

## Capacity planning, with numbers

`capacity_plan()` sizes from first principles: Little's law for
peak concurrency (arrival rate x duration, peak factor 3x), agents
per node with 30% headroom, retained ledger bytes split across
tiers by age band and multiplied by replication (3x). Defaults:
5 agents per owner, 40 tasks per agent per day, 120s per task,
8,000 tokens per task, 6 ledger entries per task at 512 bytes,
365-day retention, 50 agents per node. Node cost $200/month and
tokens $3 per million are illustrative inputs, not quotes.

| | Pilot | Growth | Scale |
|---|---:|---:|---:|
| Owners | 100 | 10,000 | 1,000,000 |
| Agents | 500 | 50,000 | 5,000,000 |
| Tasks/day | 20,000 | 2,000,000 | 200,000,000 |
| Peak tasks/sec | 0.69 | 69.4 | 6,944 |
| Concurrent tasks at peak | 83 | 8,333 | 833,333 |
| Nodes needed | 13 | 1,300 | 130,000 |
| Ledger growth | 0.06 GB/day | 6.1 GB/day | 614 GB/day |
| Retained, replicated | 67 GB | 6.7 TB | 673 TB |
| Hot / warm / cold | 6 / 28 / 34 GB | 0.55 / 2.8 / 3.4 TB | 55 / 276 / 341 TB |
| Storage $/month | $0.60 | $60 | $5,955 |
| Nodes $/month | $2,600 | $260,000 | $26,000,000 |
| Tokens/month | 4.8B | 480B | 48T |
| Tokens $/month | $14,400 | $1,440,000 | $144,000,000 |
| Total $/month | $17,001 | $1,700,060 | $170,005,955 |
| Cost per owner/month | $170 | $170 | $170 |

Readings, stated plainly:

- Tokens are about 85% of cost at every scale under these
  assumptions. Model routing, caching, and tokens per task move
  unit economics more than any infrastructure optimisation.
- Storage is a rounding error. Tiering still matters for retrieval
  latency and compliance, not for the bill.
- Node count is driven by resident agents per node, not by peak
  concurrency. If agents are logical and only wake per task, nodes
  drop sharply; measure residency before buying hardware.
- Cost per owner is flat because every input is linear. Real
  economies (batching, shared caches, negotiated token prices) and
  diseconomies (coordination, support, abuse) are outside the
  formula. It is a planning estimate, not a load test.

Sensitivity to check before committing: tasks per agent per day and
tokens per task (both multiply the dominant cost), peak factor
(sizes concurrency), and agents per node (sizes the fleet).

## Rollout order

1. Single node, many agents: scheduler, autoscaler, tiers. No
   federation until one node is actually saturated.
2. Three nodes, one owner: registry, quorum, AP ledger merge.
   Prove partition behaviour with fault injection before trusting it.
3. Many owners, one region: per-owner caps, consent gate in
   shadow mode (releases computed, not published), skill registry
   with real asymmetric signatures.
4. Multi-region: shard placement by region, CP data pinned to a
   quorum region, AP ledgers merging across regions, secure
   aggregation before any cross-owner release goes live.

Each step keeps the same policy code; only the enforcing
infrastructure changes. Skipping to step 4 first is how a system
gets distributed-systems failure modes before it has users.
