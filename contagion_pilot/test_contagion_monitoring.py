"""Owner's bounded read-only monitoring retry (contagion-ops-001), offline.

Unit tests of ConcurrentGate.refresh_bounded with the real gate, grant and a scripted monitor; concurrency of worker
``ready`` calls during an outage; and end-to-end runs on the real engine with a recovered and an unrecovered outage."""
import json
import ssl
import threading
import time
from types import SimpleNamespace

import pytest

from test_contagion_pilot import Provider, env, events, grant, ledger_rows, pilot, run  # noqa: F401
from test_contagion_integration import audit
from research_swarm import live
from epistemic_contagion import export, log
from epistemic_contagion import live_backend as lb


class Script:
    """Monitor that raises the scripted exceptions in order, then returns usage."""

    def __init__(self, *outcomes, usage=0):
        self.outcomes, self.usage, self.calls = list(outcomes), usage, 0

    def __call__(self, org, now, ack=None):
        self.calls += 1
        if self.outcomes:
            x = self.outcomes.pop(0)
            if x is not None:
                raise x
        return self.usage


def gate(e):
    grant(e.home)
    args = SimpleNamespace(study=pilot.STUDY, arm="swarm", agents=pilot.AGENTS, budget=pilot.BUDGET, daily_cap=pilot.DAILY_CAP)
    return lb.ConcurrentGate(e.home / "contagion" / "authorization.json", args, 0)


class Notes(list):
    def __call__(self, status, attempt, cause, **seconds):
        self.append((status, attempt, cause, tuple(sorted(seconds))))


# ---------- classification ----------

@pytest.mark.parametrize("exc,cause", [
    (TimeoutError("t"), "timeout"), (ConnectionResetError("r"), "network"), (OSError("o"), "network"),
    (__import__("http.client").client.IncompleteRead(b""), "network"),
    (RuntimeError("provider HTTP 429"), "http_429"), (RuntimeError("provider HTTP 503"), "http_503"),
    (RuntimeError("provider HTTP 401"), "fatal"), (RuntimeError("provider HTTP 403"), "fatal"),
    (RuntimeError("provider HTTP 404"), "fatal"), (RuntimeError("provider HTTP 503 extra"), "fatal"),
    (RuntimeError("swarm cost differs from authorized historical baseline"), "fatal"),
    (RuntimeError("unattributed cost observed"), "fatal"), (ValueError("missing monitoring bucket"), "fatal"),
    (json.JSONDecodeError("x", "", 0), "fatal"), (ssl.SSLCertVerificationError("bad cert"), "fatal"),
    (ssl.SSLError("tls"), "fatal"), (KeyError("data"), "fatal"),
])
def test_monitor_cause(exc, cause):
    assert lb.monitor_cause(exc) == cause


# ---------- refresh_bounded ----------

def test_transient_then_recovered(env):
    g, notes, slept = gate(env), Notes(), []
    env.monkeypatch.setattr(live, "monitor", Script(TimeoutError(), RuntimeError("provider HTTP 502"), usage=7))
    assert g.refresh_bounded(notes, sleep=slept.append) == 7
    assert slept == [2.0, 4.0]
    assert notes == [("failed", 1, "timeout", ()), ("retrying", 1, "timeout", ("backoff_seconds",)),
                     ("failed", 2, "http_502", ()), ("retrying", 2, "http_502", ("backoff_seconds",)),
                     ("recovered", 3, "http_502", ("paused_seconds",))]
    assert g.ready(time.time()) == 7


def test_at_most_two_retries_then_halt(env):
    g, notes, slept = gate(env), Notes(), []
    script = Script(ConnectionResetError(), TimeoutError(), RuntimeError("provider HTTP 429"), usage=1)
    env.monkeypatch.setattr(live, "monitor", script)
    with pytest.raises(RuntimeError, match="429"):
        g.refresh_bounded(notes, sleep=slept.append)
    assert script.calls == 3 and slept == [2.0, 4.0]
    assert notes[-1] == ("gave_up", 3, "http_429", ("paused_seconds",))
    with pytest.raises(RuntimeError, match="expired"):
        g.ready(time.time())                                 # the reading stays invalid after giving up


@pytest.mark.parametrize("exc", [RuntimeError("swarm cost differs from authorized historical baseline"),
                                 RuntimeError("provider HTTP 401"), ValueError("incomplete monitoring window"),
                                 ssl.SSLCertVerificationError("bad cert")])
def test_fatal_halts_immediately(env, exc):
    g, notes, slept = gate(env), Notes(), []
    script = Script(exc)
    env.monkeypatch.setattr(live, "monitor", script)
    with pytest.raises(type(exc)):
        g.refresh_bounded(notes, sleep=slept.append)
    assert script.calls == 1 and slept == []
    assert notes == [("failed", 1, "fatal", ()), ("gave_up", 1, "fatal", ("paused_seconds",))]


def test_missing_grant_is_never_retried(env):
    g, notes, slept = gate(env), Notes(), []
    env.monkeypatch.setattr(live, "monitor", Script())
    (env.home / "contagion" / "authorization.json").unlink()
    with pytest.raises(FileNotFoundError):
        g.refresh_bounded(notes, sleep=slept.append)
    assert notes == [] and slept == []                       # not classified as a network failure


def test_grant_change_between_attempts_gives_up(env):
    g, notes = gate(env), Notes()
    env.monkeypatch.setattr(live, "monitor", Script(TimeoutError()))
    path = env.home / "contagion" / "authorization.json"
    with pytest.raises(RuntimeError, match="authorization changed"):
        g.refresh_bounded(notes, sleep=lambda s: path.write_text(json.dumps(dict(json.loads(path.read_text()), expires=json.loads(path.read_text())["expires"] - 1))))
    assert notes[-1] == ("gave_up", 1, "fatal", ("paused_seconds",))


def test_recovery_refused_if_reading_fails_a_safeguard(env):
    g, notes = gate(env), Notes()
    env.monkeypatch.setattr(live, "monitor", Script(TimeoutError()))
    calls = []

    def stop():
        calls.append(1)
        return None if len(calls) == 1 else "UTC day boundary reached"   # passes before attempt 2, fails at recovery
    with pytest.raises(RuntimeError, match="recovery refused"):
        g.refresh_bounded(notes, stop=stop, sleep=lambda s: None)
    assert [n[0] for n in notes] == ["failed", "retrying", "gave_up"] and notes[-1][2] == "fatal"
    with pytest.raises(RuntimeError, match="expired"):
        g.ready(time.time())


def test_paused_seconds_include_the_failed_attempt(env):
    g, notes = gate(env), Notes()
    seconds = []
    ticks = iter([100.0, 130.0, 130.0, 131.0, 131.0])        # the first attempt takes 30 s to time out

    def note(status, attempt, cause, **kw):
        notes(status, attempt, cause, **kw)
        seconds.append(kw)
    env.monkeypatch.setattr(live, "monitor", Script(TimeoutError()))
    g.refresh_bounded(note, sleep=lambda s: None, clock=lambda: next(ticks))
    assert seconds[-1]["paused_seconds"] >= 30


def test_stop_between_attempts_gives_up(env):
    g, notes = gate(env), Notes()
    env.monkeypatch.setattr(live, "monitor", Script(TimeoutError()))
    with pytest.raises(RuntimeError, match="retry stopped"):
        g.refresh_bounded(notes, stop=lambda: "UTC day boundary reached", sleep=lambda s: None)
    assert notes[-1] == ("gave_up", 1, "fatal", ("paused_seconds",))


# ---------- concurrency during an outage ----------

def test_workers_wait_during_outage_and_resume_after_recovery(env):
    g = gate(env)
    env.monkeypatch.setattr(lb, "CLOCK_SKEW", .05)           # a backoff far longer than the skew window
    env.monkeypatch.setattr(live, "monitor", Script(TimeoutError(), usage=3))
    results, started = [], threading.Event()

    def worker():
        now = time.time()                                    # clock read before waiting on the lock
        started.set()
        try:
            results.append(("ok", g.ready(now), time.time()))
        except Exception as exc:
            results.append(("error", str(exc), time.time()))

    t = None

    def backoff(seconds):
        nonlocal t
        t = threading.Thread(target=worker)
        t.start()
        started.wait()
        time.sleep(.3)                                        # the lock is held throughout
        assert results == []                                  # the worker is paused, not failed

    done = None
    g.refresh_bounded(Notes(), sleep=backoff)
    done = time.time()
    t.join()
    assert results[0][0] == "ok" and results[0][1] == 3 and results[0][2] >= done - .01


def test_workers_fail_closed_when_monitoring_gives_up(env):
    g = gate(env)
    env.monkeypatch.setattr(live, "monitor", Script(TimeoutError(), TimeoutError(), TimeoutError()))
    results = []
    threads = []

    def backoff(seconds):
        th = threading.Thread(target=lambda: results.append(_try(g)))
        th.start()
        threads.append(th)
        time.sleep(.05)

    with pytest.raises(TimeoutError):
        g.refresh_bounded(Notes(), sleep=backoff)
    for th in threads:
        th.join()
    assert results and all(r.startswith("error") and "expired" in r for r in results)


def _try(g):
    try:
        g.ready(time.time())
        return "ok"
    except Exception as exc:
        return f"error: {exc}"


# ---------- end to end on the real engine ----------

class Outage:
    """Monitor that fails transiently on refreshes start..start+n-1, counted per call."""

    def __init__(self, start, n, exc=TimeoutError):
        self.start, self.n, self.exc, self.calls = start, n, exc, 0

    def __call__(self, org, now, ack=None):
        self.calls += 1
        if self.start <= self.calls < self.start + self.n:
            raise self.exc("monitor outage")
        return 0


def visible(out):
    return [(e["kind"], e["actor"], e["object"], e["body"].get("text"), json.dumps(e["body"].get("design"), sort_keys=True))
            for e in events(out, "message_authored", "decision", "state_updated")]


def test_recovered_outage_resumes_and_changes_nothing_agents_see(env, tmp_path):
    env.monkeypatch.setattr(lb, "MONITOR_BACKOFF", (.01, .02))
    grant(env.home)
    base_prov = Provider()
    run(env, base_prov)
    base = visible(env.out)
    # Second run, fresh home and directory, with a two-failure outage at the 10th refresh.
    env2 = SimpleNamespace(home=tmp_path / "home2", out=tmp_path / "run2", usage=env.usage, monkeypatch=env.monkeypatch)
    env2.home.mkdir()
    grant(env2.home)
    env.monkeypatch.setattr(live, "monitor", Outage(10, 2))
    prov = Provider()
    s = run(env2, prov)
    assert s["status"] == "complete"
    audit(env2, prov)
    mon = [(e["body"]["status"], e["body"]["cause"]) for e in events(env2.out, "monitoring")]
    assert mon == [("failed", "timeout"), ("retrying", "timeout"), ("failed", "timeout"), ("retrying", "timeout"),
                   ("recovered", "timeout")]
    assert visible(env2.out) == base                        # logical time stands still during the pause
    db = log.readonly(env2.out / "events.sqlite")
    try:
        doc = export.build(db)
    finally:
        db.close()
    export.validate(doc)
    m = doc["completion"]["monitoring"]
    assert m["recoveries"] == 1 and m["gave_up"] == 0 and not m["unresolved"] and m["paused_seconds"] > 0


def test_unrecovered_outage_halts_and_settles_exactly_once(env):
    env.monkeypatch.setattr(lb, "MONITOR_BACKOFF", (.01, .02))
    grant(env.home)
    env.monkeypatch.setattr(live, "monitor", Outage(8, 3))
    prov = Provider()
    with pytest.raises(Exception):
        run(env, prov)
    audit(env, prov)                                         # every dispatched call reserved, traced, settled once
    rows = ledger_rows(env.home)
    assert all(r[1] == r[2] for r in rows if r[0] == "uncertain")
    mon = [e["body"]["status"] for e in events(env.out, "monitoring")]
    assert mon[-1] == "gave_up" and mon.count("retrying") == 2
    db = log.readonly(env.out / "events.sqlite")
    try:
        doc = export.build(db)
    finally:
        db.close()
    assert doc["completion"]["reason"] == "halted" and doc["completion"]["monitoring"]["gave_up"] == 1
    assert not doc["completion"]["monitoring"]["unresolved"]
