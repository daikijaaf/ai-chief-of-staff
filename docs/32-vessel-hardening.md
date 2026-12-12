# Vessel hardening: the docs/28 gaps, executed

v1.37.0. Runnable stdlib-first in `modules/vessel_hardening.py`
(16 tests), dashboard auth wired into `starter/chief/dashboard.py`.

| Gap (docs/28) | Now | Honest limit |
|---|---|---|
| No sandbox | `run_sandboxed`: argv allowlist, no shell, rlimits (CPU/memory/file-size/fds/procs), timeout, scrubbed env, temp cwd, output cap | Resource isolation, not a container: no network namespace, seccomp, or fs jail. Hostile code still needs operator container/VM |
| No distributed transport/consensus | Signed loopback transport with partitions + Raft-lite: terms, majority votes, log replication, quorum commit; minority partition cannot commit (tested) | Protocol state machine is real; sockets/TLS/discovery are operator infra |
| Key escrow design only | Shamir k-of-n over GF(256) + `Escrow` with expiry and distinct-approver quorum before reconstruction | Shares must be stored separately by operator; nothing persists keys here |
| Dashboard local only | `auth_token` bearer auth (constant-time, per-source failure rate limit, HMAC sessions); non-loopback now requires token or explicit unauthenticated opt-in | TLS still operator reverse proxy |
| Skill signing placeholder | Real Ed25519 (RFC 8032 vector verified) manifest sign/verify, trusted-signer pinning, tamper fails | Pure Python: slow, not side-channel hardened; manifest-scale only |
| Installer simplicity | `install_plan` + `verify_install` (python>=3.11, required files); source run needs no install, no network | No published package index release |
| Operating cost unmeasured | `CostMeter`: measured tokens/seconds/outcomes, cost per outcome, estimate calibration error, per-role split | Only as real as the actuals callers record |

## Degree

Vessel self-score moves from ~90 toward ~95: every named vessel gap
now has a runnable mechanism with tests. What remains vessel-side is
operator infrastructure (container runtime, real network transport,
TLS, package publishing), not missing design. Overall perfection
degree stays proof-bound: this release adds no field evidence, so
the proof-inclusive score does not move on vessel work alone.
