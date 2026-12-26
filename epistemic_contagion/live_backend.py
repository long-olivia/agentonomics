"""Live provider backend for one approved study. Never run without the owner's grant and preflight approval.

Implements the engine's backend contract, ``reply(agent, turn, request) -> {raw, usage, finish}``. It does not
reserve or charge: the engine does that on the ledger the runner injects. Every provider call goes through
``research_swarm.investigator.trace.TracedGate``, unchanged, so the grant, billing monitor, pinned model and
usage checks are the existing ones.

Safeguards added here:
- each call is written to an append-only receipt file before it is sent and again when it returns or fails,
  so receipts of calls still in flight when the run halts are never lost;
- after any failure, no further call is sent;
- a reply that did not finish with ``stop`` never acts: ``raw`` is None and any partial text is kept as ``received``;
- model inference is never retried; only the read-only billing monitor is, within the owner's bounds
  (``ConcurrentGate.refresh_bounded``).
"""
import http.client
import json
import re
import socket
import sqlite3
import ssl
import threading
import time

from research_swarm import live
from research_swarm.investigator.trace import TracedGate

NAME = "openai-chat-live-v1"
# Fixed request profile. max_completion_tokens comes from the engine request (Config.output_tokens).
PROFILE = dict(model=live.MODEL, reasoning_effort="low", response_format={"type": "json_object"}, store=False,
               service_tier="default")

SCHEMA = """
CREATE TABLE IF NOT EXISTS receipts(n INTEGER PRIMARY KEY, agent INTEGER NOT NULL, turn INTEGER NOT NULL,
  stage TEXT NOT NULL CHECK(stage IN ('sending','returned','failed','refused')), ts REAL NOT NULL, body TEXT NOT NULL,
  UNIQUE(agent, turn, stage));
CREATE TRIGGER IF NOT EXISTS receipts_no_update BEFORE UPDATE ON receipts BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER IF NOT EXISTS receipts_no_delete BEFORE DELETE ON receipts BEGIN SELECT RAISE(ABORT, 'append-only'); END;
"""


CLOCK_SKEW = 5.0              # seconds a reading may be newer than the caller's clock read
MONITOR_RETRIES = 2           # owner's policy: at most two retries per refresh
MONITOR_BACKOFF = (2.0, 4.0)  # bounded exponential backoff before the first and second retry
_HTTP = re.compile(r"provider HTTP ([0-9]{3})")


def monitor_cause(exc):
    """Classify a failure of the read-only billing monitor (``live.monitor``) only.

    Transient: timeouts, other network errors, HTTP 429 and HTTP 5xx. Everything else is fatal: TLS failures
    (including certificate verification), other HTTP statuses (401/403 credentials or eligibility, 4xx), malformed
    data (ValueError, JSONDecodeError), unexpected or unattributed charges and every other RuntimeError."""
    if isinstance(exc, ssl.SSLError):
        return "fatal"
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return "timeout"
    if isinstance(exc, (OSError, http.client.HTTPException)):
        return "network"
    if type(exc) is RuntimeError:
        m = _HTTP.fullmatch(str(exc))
        if m and (m.group(1) == "429" or m.group(1).startswith("5")):
            return f"http_{m.group(1)}"
    return "fatal"


class ConcurrentGate(TracedGate):
    """TracedGate for a concurrent engine, with the owner's bounded read-only monitoring retry.

    Readings: the engine refreshes the monitor on its scheduler thread while worker threads call ``infer``. Readings
    are swapped under a lock; ``ready`` re-reads the clock after taking the lock, and a reading newer than the caller's
    clock by at most CLOCK_SKEW seconds counts as age zero (more means the clock stepped back, and is refused). The
    60-second limit and the same-UTC-day rule are the parent's.

    Retry (``refresh_bounded``): only the ``live.monitor`` request is retried, at most MONITOR_RETRIES times, on
    transient causes. The lock is held across every attempt and backoff and the reading stays invalid from the first
    failure, so no call -- admitted or new -- can pass ``ready`` while monitoring is uncertain. The grant is re-checked
    before each attempt, outside the classified block, so a changed or missing grant always halts. Inference is never
    retried and no reservation is touched."""

    def __init__(self, *args, **kwargs):
        self._readings = threading.Lock()
        super().__init__(*args, **kwargs)

    def refresh(self):
        with self._readings:
            return super().refresh()

    def _read_once(self):
        before = time.time()
        baseline = self.initial.get("acknowledged_cost")
        return before, (live.monitor(self.org, before, baseline) if baseline is not None else live.monitor(self.org, before))

    def refresh_bounded(self, note, stop=None, sleep=time.sleep, clock=time.monotonic):
        """``note(status, attempt, cause, **seconds)`` logs monitoring events (scheduler thread only).
        ``stop()`` returns a reason to give up between attempts (a failed call, the UTC margin), else None."""
        with self._readings:
            started, failed, cause = clock(), False, None
            def pause():
                return round(clock() - started, 3)      # from just before the first attempt, so timeouts count

            def give_up(attempt):
                self.external, self.checked = None, 0
                note("gave_up", attempt, "fatal", paused_seconds=pause())
            for attempt in range(1, MONITOR_RETRIES + 2):
                if attempt > 1:
                    reason = stop() if stop else None
                    if reason:
                        give_up(attempt - 1)
                        raise RuntimeError(f"monitoring retry stopped: {reason}")
                try:
                    self.authorized()           # outside the classified block: grant problems always halt
                except Exception:
                    if failed:
                        give_up(attempt - 1)
                    raise
                try:
                    before, external = self._read_once()
                except Exception as exc:
                    self.external, self.checked = None, 0
                    failed, cause = True, monitor_cause(exc)
                    note("failed", attempt, cause)
                    if cause == "fatal" or attempt > MONITOR_RETRIES:
                        note("gave_up", attempt, cause, paused_seconds=pause())
                        raise
                    wait = MONITOR_BACKOFF[attempt - 1]
                    note("retrying", attempt, cause, backoff_seconds=wait)
                    sleep(wait)
                    continue
                self.external, self.checked = external, before
                if failed:
                    # Resume only after the new reading passes every safeguard: grant, freshness, UTC day, stop rules.
                    try:
                        reason = stop() if stop else None
                        if reason:
                            raise RuntimeError(f"monitoring recovery refused: {reason}")
                        live.Gate.ready(self, max(time.time(), before))
                    except Exception:
                        give_up(attempt)
                        raise
                    note("recovered", attempt, cause, paused_seconds=pause())
                return external

    def ready(self, now):
        with self._readings:
            now = max(now, time.time())
            if self.checked - now > CLOCK_SKEW:
                raise RuntimeError("monitor reading is from the future; the clock stepped back")
            return super().ready(max(now, self.checked))


def body(request, profile=PROFILE):
    """The exact chat request. Only the engine's rendered instructions and context are sent."""
    if set(request) != {"system", "user", "max_output_tokens"}:
        raise ValueError("unexpected request fields")
    return dict(profile, max_completion_tokens=request["max_output_tokens"],
                messages=[{"role": "developer", "content": request["system"]},
                          {"role": "user", "content": request["user"]}])


class LiveBackend:
    name = NAME
    fixture = None

    def __init__(self, gate, receipts, profile=PROFILE):
        if not isinstance(gate, TracedGate):
            raise TypeError("the live backend requires the traced gate")
        if profile["model"] != live.MODEL:
            raise ValueError("model differs from the billing boundary's pinned model")
        self.gate, self.profile = gate, dict(profile)
        self.lock = threading.Lock()
        self.failed = None
        self.db = sqlite3.connect(receipts, check_same_thread=False, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript(SCHEMA)

    def save(self, agent, turn, stage, record):
        with self.lock:
            self.db.execute("INSERT INTO receipts(agent,turn,stage,ts,body) VALUES(?,?,?,?,?)",
                            (agent, turn, stage, time.time(), json.dumps(record, sort_keys=True, default=str)))

    def halt(self, reason):
        with self.lock:
            self.failed = self.failed or reason

    def reply(self, agent, turn, request):
        req = body(request, self.profile)
        with self.lock:
            refused = self.failed
        if refused:
            self.save(agent, turn, "refused", dict(reason=refused))
            raise RuntimeError(f"no new sends after a failure: {refused}")
        self.save(agent, turn, "sending", dict(request=req))
        trace = {}
        try:
            content, total = self.gate.infer(req, trace)
        except BaseException as exc:
            self.halt(f"{type(exc).__name__}")
            self.save(agent, turn, "failed", trace)
            raise
        self.save(agent, turn, "returned", trace)
        choice = trace["response"]["choices"][0]
        finish = choice.get("finish_reason")
        usage = dict(trace["response"]["usage"], total_tokens=total)
        out = dict(raw=content if finish == "stop" and content else None, usage=usage, finish=finish,
                   outcome=trace["outcome"], response_id=trace["response"].get("id"),
                   system_fingerprint=trace["response"].get("system_fingerprint"),
                   service_tier=trace["response"].get("service_tier"), refusal=choice.get("refusal"))
        if out["raw"] is None and content:
            out["received"] = content       # recorded verbatim, never acted on
        return out

    def close(self):
        self.db.close()
