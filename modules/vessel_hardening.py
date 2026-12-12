"""Vessel hardening: the gaps named in docs/28, closed runnable-first.

Stdlib only. Each piece states its honest limit inline:

1. Sandbox isolation -- subprocess with rlimits (CPU, address space,
   file size, open files), timeout, scrubbed environment, temp cwd,
   argv allowlist. This is resource isolation, NOT kernel/container
   isolation: no network namespace, no seccomp, no filesystem jail
   beyond cwd. For hostile code, run this inside a container/VM the
   operator provides; this layer bounds accidents and runaway cost.
2. Distributed transport/consensus -- signed message bus over a
   loopback transport with partitions, plus Raft-lite: terms, votes,
   log replication, quorum commit. Deterministic, single-process
   simulation of the protocol; real sockets/TLS are operator infra,
   but the protocol state machine and its safety checks are real.
3. Key escrow -- Shamir secret sharing over GF(256), k-of-n, with
   expiry and quorum approval before reconstruction. Shares are
   bytes the operator stores separately; nothing here persists keys.
4. Dashboard remote auth -- bearer token (constant-time compare),
   HMAC session tokens with expiry, per-source rate limiting.
   Wired into starter/chief/dashboard.py (auth_token parameter).
5. Skill signing -- real Ed25519 (RFC 8032, pure Python) sign/verify
   of skill manifests; tampering or wrong key fails verification.
   Pure Python is slow (ms-scale) and not side-channel hardened;
   fine for manifest signing, not for bulk data.
6. Installer/distribution -- one-command install plan + verification
   (python version, required files, entry point) with no network.
7. Operating cost measurement -- CostMeter records actual tokens,
   seconds, and outcomes; reports cost per outcome and estimate-vs-
   actual calibration error. Measurement, not estimation.

    from vessel_hardening import run_sandboxed, SandboxPolicy
    r = run_sandboxed(["python3", "-c", "print(1)"], SandboxPolicy())
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field

# --------------------------------------------------------------------------
# 1. Sandbox isolation (resource bounds, honest limits above)
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class SandboxPolicy:
    allowed_programs: tuple = ("python3", "python")
    timeout_seconds: float = 10.0
    cpu_seconds: int = 5
    memory_mb: int = 512
    file_size_mb: int = 16
    max_output_bytes: int = 65536
    env_allowlist: tuple = ("PATH", "LANG", "LC_ALL", "TZ")


def _rlimit_preexec(policy: SandboxPolicy):
    def apply():
        try:
            import resource
            resource.setrlimit(resource.RLIMIT_CPU,
                               (policy.cpu_seconds, policy.cpu_seconds + 1))
            mem = policy.memory_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
            fs = policy.file_size_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_FSIZE, (fs, fs))
            resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
            resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
        except Exception:
            pass  # platform without rlimits: timeout+env still apply
    return apply


def run_sandboxed(argv, policy: SandboxPolicy = SandboxPolicy()) -> dict:
    """Run argv under policy. Never shell. Returns result dict; refusal
    is a result, not an exception, so callers must check ``ok``."""
    if not argv or not isinstance(argv[0], str):
        return {"ok": False, "refused": "empty argv"}
    prog = os.path.basename(argv[0])
    if prog not in policy.allowed_programs:
        return {"ok": False, "refused": f"program {prog!r} not allowlisted"}
    env = {k: os.environ[k] for k in policy.env_allowlist if k in os.environ}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="chief-sandbox-") as cwd:
        try:
            proc = subprocess.run(
                list(argv), cwd=cwd, env=env, shell=False,
                capture_output=True, timeout=policy.timeout_seconds,
                preexec_fn=_rlimit_preexec(policy) if os.name == "posix" else None)
        except subprocess.TimeoutExpired:
            return {"ok": False, "refused": "timeout",
                    "seconds": round(time.monotonic() - started, 3)}
    out = proc.stdout[:policy.max_output_bytes]
    err = proc.stderr[:policy.max_output_bytes]
    return {"ok": proc.returncode == 0, "returncode": proc.returncode,
            "stdout": out.decode("utf-8", "replace"),
            "stderr": err.decode("utf-8", "replace"),
            "truncated": len(proc.stdout) > policy.max_output_bytes,
            "seconds": round(time.monotonic() - started, 3),
            "isolation": "rlimits+timeout+env-scrub+temp-cwd; "
                         "not a container/network jail"}


# --------------------------------------------------------------------------
# 2. Distributed transport + Raft-lite consensus
# --------------------------------------------------------------------------

def _sign(key: bytes, payload: bytes) -> str:
    return hmac.new(key, payload, hashlib.sha256).hexdigest()


class LoopbackTransport:
    """Signed in-process transport with partition simulation."""

    def __init__(self, key: bytes):
        self.key = key
        self.inboxes: dict[str, list] = {}
        self.partitions: list[set] = []  # groups that can talk internally

    def register(self, node: str):
        self.inboxes.setdefault(node, [])

    def partition(self, groups):
        self.partitions = [set(g) for g in groups]

    def heal(self):
        self.partitions = []

    def _reachable(self, src, dst) -> bool:
        if not self.partitions:
            return True
        return any(src in g and dst in g for g in self.partitions)

    def send(self, src, dst, msg: dict) -> bool:
        if dst not in self.inboxes or not self._reachable(src, dst):
            return False
        body = json.dumps(msg, sort_keys=True).encode()
        self.inboxes[dst].append(
            {"from": src, "msg": msg, "sig": _sign(self.key, body)})
        return True

    def drain(self, node) -> list:
        out, self.inboxes[node] = self.inboxes[node], []
        verified = []
        for env in out:
            body = json.dumps(env["msg"], sort_keys=True).encode()
            if hmac.compare_digest(env["sig"], _sign(self.key, body)):
                verified.append(env)
        return verified


class RaftLite:
    """Leader election + log replication + quorum commit, deterministic.

    Safety: an entry commits only when a majority hold it; a leader
    needs a majority of votes in its term; stale-term messages are
    rejected. Liveness under partition: minority side cannot commit.
    """

    def __init__(self, node_ids, transport: LoopbackTransport):
        self.nodes = {n: {"term": 0, "voted_for": None, "log": [],
                          "commit_index": -1, "role": "follower"}
                      for n in node_ids}
        self.transport = transport
        for n in node_ids:
            transport.register(n)
        self.leader = None

    @property
    def quorum(self) -> int:
        return len(self.nodes) // 2 + 1

    def elect(self, candidate) -> bool:
        st = self.nodes[candidate]
        st["term"] += 1
        st["voted_for"] = candidate
        votes = 1
        for n, s in self.nodes.items():
            if n == candidate:
                continue
            if not self.transport.send(candidate, n,
                                       {"type": "vote", "term": st["term"]}):
                continue
            if s["term"] < st["term"]:
                s["term"] = st["term"]
                s["voted_for"] = candidate
                s["role"] = "follower"
                votes += 1
        if votes >= self.quorum:
            st["role"] = "leader"
            self.leader = candidate
            return True
        st["role"] = "follower"
        return False

    def append(self, entry: str) -> dict:
        if self.leader is None:
            return {"ok": False, "refused": "no leader"}
        lead = self.nodes[self.leader]
        lead["log"].append(entry)
        idx = len(lead["log"]) - 1
        holders = 1
        for n, s in self.nodes.items():
            if n == self.leader:
                continue
            if not self.transport.send(self.leader, n,
                                       {"type": "append", "term": lead["term"],
                                        "index": idx, "entry": entry}):
                continue
            if s["term"] <= lead["term"]:
                s["term"] = lead["term"]
                while len(s["log"]) <= idx:
                    s["log"].append(None)
                s["log"][idx] = entry
                holders += 1
        committed = holders >= self.quorum
        if committed:
            for s in self.nodes.values():
                if len(s["log"]) > idx and s["log"][idx] == entry:
                    s["commit_index"] = max(s["commit_index"], idx)
        return {"ok": committed, "index": idx, "holders": holders,
                "quorum": self.quorum,
                "refused": None if committed else "no quorum (partition?)"}


# --------------------------------------------------------------------------
# 3. Key escrow: Shamir secret sharing over GF(256)
# --------------------------------------------------------------------------

_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x2 = _x << 1
    if _x2 & 0x100:
        _x2 ^= 0x11B
    _x = _x2 ^ _x  # generator 3 (2 is not primitive for 0x11B)
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _mul(a, b):
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _div(a, b):
    if b == 0:
        raise ZeroDivisionError("gf256 div by zero")
    return 0 if a == 0 else _EXP[(_LOG[a] - _LOG[b]) % 255]


def shamir_split(secret: bytes, k: int, n: int) -> list:
    """k-of-n shares. Each share: bytes([x]) + y-values per secret byte."""
    if not (1 <= k <= n <= 255):
        raise ValueError("need 1 <= k <= n <= 255")
    shares = [bytearray([x]) for x in range(1, n + 1)]
    for byte in secret:
        coeffs = [byte] + [secrets.randbelow(256) for _ in range(k - 1)]
        for share in shares:
            x = share[0]
            y = 0
            for c in reversed(coeffs):
                y = _mul(y, x) ^ c
            share.append(y)
    return [bytes(s) for s in shares]


def shamir_reconstruct(shares) -> bytes:
    if not shares:
        raise ValueError("no shares")
    xs = [s[0] for s in shares]
    if len(set(xs)) != len(xs):
        raise ValueError("duplicate share x")
    length = len(shares[0]) - 1
    out = bytearray()
    for i in range(length):
        total = 0
        for j, share in enumerate(shares):
            num, den = 1, 1
            for m, xm in enumerate(xs):
                if m == j:
                    continue
                num = _mul(num, xm)
                den = _mul(den, xs[j] ^ xm)
            total ^= _mul(share[1 + i], _div(num, den))
        out.append(total)
    return bytes(out)


class Escrow:
    """k-of-n escrow with expiry and distinct-approver quorum."""

    def __init__(self, secret: bytes, k: int, holders, expires_at: float):
        self.k = k
        self.holders = list(holders)
        self.expires_at = expires_at
        self._shares = dict(zip(self.holders,
                                shamir_split(secret, k, len(self.holders))))
        self._approvals: set = set()

    def share_for(self, holder) -> bytes:
        return self._shares[holder]

    def approve(self, holder):
        if holder not in self.holders:
            raise ValueError("unknown holder")
        self._approvals.add(holder)

    def reconstruct(self, shares_by_holder: dict, now: float) -> dict:
        if now > self.expires_at:
            return {"ok": False, "refused": "escrow expired"}
        if len(self._approvals) < self.k:
            return {"ok": False,
                    "refused": f"approvals {len(self._approvals)}/{self.k}"}
        usable = [s for h, s in shares_by_holder.items()
                  if h in self._approvals]
        if len(usable) < self.k:
            return {"ok": False, "refused": "fewer than k approved shares"}
        return {"ok": True, "secret": shamir_reconstruct(usable[:self.k])}


# --------------------------------------------------------------------------
# 4. Dashboard remote auth
# --------------------------------------------------------------------------

class AuthGate:
    """Bearer token + HMAC session tokens + per-source rate limit."""

    def __init__(self, token: str, session_ttl: float = 3600,
                 max_failures: int = 10, window: float = 300):
        if not token or len(token) < 16:
            raise ValueError("token must be at least 16 characters")
        self._token = token
        self._key = hashlib.sha256(token.encode()).digest()
        self.session_ttl = session_ttl
        self.max_failures = max_failures
        self.window = window
        self._failures: dict[str, list] = {}

    def check_bearer(self, header_value, source="?", now=None) -> bool:
        now = time.time() if now is None else now
        fails = [t for t in self._failures.get(source, [])
                 if now - t < self.window]
        self._failures[source] = fails
        if len(fails) >= self.max_failures:
            return False
        presented = ""
        if header_value:
            presented = (header_value[7:] if header_value.startswith("Bearer ")
                         else header_value)
        ok = bool(presented) and hmac.compare_digest(presented, self._token)
        if not ok:
            fails.append(now)
        return ok

    def issue_session(self, now=None) -> str:
        now = int(time.time() if now is None else now)
        payload = f"{now + int(self.session_ttl)}"
        sig = _sign(self._key, payload.encode())
        return f"{payload}.{sig}"

    def check_session(self, session, now=None) -> bool:
        now = time.time() if now is None else now
        try:
            payload, sig = session.rsplit(".", 1)
            if not hmac.compare_digest(sig, _sign(self._key, payload.encode())):
                return False
            return float(payload) > now
        except (ValueError, AttributeError):
            return False


# --------------------------------------------------------------------------
# 5. Skill signing: Ed25519 (RFC 8032, pure Python)
# --------------------------------------------------------------------------

_Q = 2 ** 255 - 19
_L = 2 ** 252 + 27742317777372353535851937790883648493
_D = (-121665 * pow(121666, _Q - 2, _Q)) % _Q
_I = pow(2, (_Q - 1) // 4, _Q)


def _ed_hash(data: bytes) -> bytes:
    return hashlib.sha512(data).digest()


def _ed_point_add(P, Q):
    x1, y1 = P
    x2, y2 = Q
    t = _D * x1 * x2 * y1 * y2 % _Q
    x3 = (x1 * y2 + x2 * y1) * pow(1 + t, _Q - 2, _Q) % _Q
    y3 = (y1 * y2 + x1 * x2) * pow(1 - t, _Q - 2, _Q) % _Q
    return x3, y3


def _ed_scalarmult(P, e):
    Q = (0, 1)
    while e > 0:
        if e & 1:
            Q = _ed_point_add(Q, P)
        P = _ed_point_add(P, P)
        e >>= 1
    return Q


def _ed_base():
    y = 4 * pow(5, _Q - 2, _Q) % _Q
    x = pow((y * y - 1) * pow(_D * y * y + 1, _Q - 2, _Q) % _Q,
            (_Q + 3) // 8, _Q)
    if (x * x - (y * y - 1) * pow(_D * y * y + 1, _Q - 2, _Q)) % _Q != 0:
        x = x * _I % _Q
    if x % 2 != 0:
        x = _Q - x
    return x, y


_B = _ed_base()


def _ed_encode_point(P) -> bytes:
    x, y = P
    bits = [(y >> i) & 1 for i in range(255)] + [x & 1]
    return bytes(sum(bits[i * 8 + j] << j for j in range(8))
                 for i in range(32))


def _ed_decode_point(data: bytes):
    if len(data) != 32:
        raise ValueError("bad point length")
    y = int.from_bytes(data, "little") & ((1 << 255) - 1)
    sign = data[31] >> 7
    x = pow((y * y - 1) * pow(_D * y * y + 1, _Q - 2, _Q) % _Q,
            (_Q + 3) // 8, _Q)
    if (x * x - (y * y - 1) * pow(_D * y * y + 1, _Q - 2, _Q)) % _Q != 0:
        x = x * _I % _Q
    if x % 2 != sign:
        x = _Q - x
    return x, y


def ed25519_keypair(seed: bytes = None):
    seed = seed or secrets.token_bytes(32)
    h = _ed_hash(seed)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    public = _ed_encode_point(_ed_scalarmult(_B, a))
    return seed, public  # seed is the private key material; guard it


def ed25519_sign(seed: bytes, message: bytes) -> bytes:
    h = _ed_hash(seed)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    public = _ed_encode_point(_ed_scalarmult(_B, a))
    r = int.from_bytes(_ed_hash(h[32:] + message), "little") % _L
    R = _ed_encode_point(_ed_scalarmult(_B, r))
    k = int.from_bytes(_ed_hash(R + public + message), "little") % _L
    S = (r + k * a) % _L
    return R + S.to_bytes(32, "little")


def ed25519_verify(public: bytes, message: bytes, signature: bytes) -> bool:
    try:
        if len(signature) != 64:
            return False
        R = _ed_decode_point(signature[:32])
        A = _ed_decode_point(public)
        S = int.from_bytes(signature[32:], "little")
        if S >= _L:
            return False
        k = int.from_bytes(
            _ed_hash(signature[:32] + public + message), "little") % _L
        return _ed_scalarmult(_B, S) == _ed_point_add(
            R, _ed_scalarmult(A, k))
    except Exception:
        return False


def sign_skill_manifest(seed: bytes, manifest: dict) -> dict:
    body = json.dumps(manifest, sort_keys=True).encode()
    _, public = ed25519_keypair(seed)
    return {"manifest": manifest, "public_key": public.hex(),
            "signature": ed25519_sign(seed, body).hex(),
            "algorithm": "ed25519"}


def verify_skill_manifest(signed: dict, trusted_public_hex=None) -> dict:
    try:
        body = json.dumps(signed["manifest"], sort_keys=True).encode()
        public = bytes.fromhex(signed["public_key"])
        sig = bytes.fromhex(signed["signature"])
    except Exception:
        return {"ok": False, "refused": "malformed signed manifest"}
    if trusted_public_hex and not hmac.compare_digest(
            signed["public_key"], trusted_public_hex):
        return {"ok": False, "refused": "untrusted signer"}
    ok = ed25519_verify(public, body, sig)
    return {"ok": ok, "refused": None if ok else "bad signature"}


# --------------------------------------------------------------------------
# 6. Installer / distribution simplicity
# --------------------------------------------------------------------------

REQUIRED_FILES = ("README.md", "VERSION", "starter/chief/cli.py",
                  "modules/credibility.py", "modules/chain.py")


def install_plan(root: str) -> dict:
    return {"steps": [
        f"python3 -m venv {root}/.venv",
        f"{root}/.venv/bin/pip install -e .  # or run from source, stdlib only",
        "python3 -m chief doctor  # verify",
        "python3 benchmark.py     # one-command evidence"],
        "network_required": False,
        "note": "stdlib-first: source run needs no install at all"}


def verify_install(root: str, python_version=None) -> dict:
    version = python_version or sys.version_info[:2]
    checks = [{"name": "python>=3.11", "ok": tuple(version) >= (3, 11),
               "detail": ".".join(map(str, version))}]
    for rel in REQUIRED_FILES:
        checks.append({"name": f"file:{rel}",
                       "ok": os.path.isfile(os.path.join(root, rel)),
                       "detail": rel})
    return {"ok": all(c["ok"] for c in checks), "checks": checks}


# --------------------------------------------------------------------------
# 7. Operating cost measurement (actuals, not estimates)
# --------------------------------------------------------------------------

@dataclass
class CostMeter:
    records: list = field(default_factory=list)

    def record(self, role: str, tokens_in: int, tokens_out: int,
               seconds: float, outcome: bool, est_tokens: int = None,
               price_per_1k: float = 0.0):
        self.records.append({
            "role": role, "tokens": tokens_in + tokens_out,
            "seconds": seconds, "outcome": bool(outcome),
            "est_tokens": est_tokens,
            "cost": (tokens_in + tokens_out) / 1000.0 * price_per_1k})

    def report(self) -> dict:
        n = len(self.records)
        outcomes = sum(1 for r in self.records if r["outcome"])
        tokens = sum(r["tokens"] for r in self.records)
        seconds = sum(r["seconds"] for r in self.records)
        cost = sum(r["cost"] for r in self.records)
        est = [(r["est_tokens"], r["tokens"]) for r in self.records
               if r["est_tokens"]]
        calib = None
        if est:
            calib = round(sum(abs(e - a) / max(a, 1) for e, a in est)
                          / len(est), 4)
        by_role = {}
        for r in self.records:
            b = by_role.setdefault(r["role"], {"n": 0, "tokens": 0,
                                               "outcomes": 0})
            b["n"] += 1
            b["tokens"] += r["tokens"]
            b["outcomes"] += int(r["outcome"])
        return {"records": n, "outcomes": outcomes, "tokens": tokens,
                "seconds": round(seconds, 3), "cost": round(cost, 6),
                "tokens_per_outcome": (round(tokens / outcomes, 1)
                                       if outcomes else None),
                "seconds_per_outcome": (round(seconds / outcomes, 3)
                                        if outcomes else None),
                "cost_per_outcome": (round(cost / outcomes, 6)
                                     if outcomes else None),
                "estimate_calibration_error": calib,
                "by_role": by_role,
                "basis": "measured actuals; unmeasured if records=0"}
