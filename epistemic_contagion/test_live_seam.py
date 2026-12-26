"""Offline tests of the shared-ledger interface, halts, run status and coded restatements. No provider is contacted."""
import ast
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import threading
import time

import pytest

from epistemic_contagion import agents, engine, export, fixtures, log, observer
from epistemic_contagion.config import Config
from epistemic_contagion.test_epistemic_contagion import HERE, Script, of, offline, play, quick  # noqa: F401
from research_swarm import store


class Live(agents.MockBackend):
    """Mock replies behind the live interface: not declared offline, so the engine demands ledger and admission."""
    name, offline = "fake-provider", False


def ledger(tmp_path):
    return store.connect(tmp_path / "shared.sqlite")


def seam(tmp_path, cfg, backend, admit=lambda note: 0, runner=quick, db=None):
    """Run through an injected ledger. Returns (result or exception, events, ledger connection)."""
    db = db or ledger(tmp_path)
    try:
        done = engine.Engine(tmp_path / "run", cfg, backend, runner, ledger=db, admit=admit).run()
    except Exception as exc:
        done = exc
    events = log.readonly(tmp_path / "run" / "events.sqlite")
    try:
        return done, list(log.events(events)), db
    finally:
        events.close()


def statuses(db, key="contagion/mock/swarm"):
    return dict(db.execute("SELECT status,count(*) FROM calls WHERE arm=? GROUP BY status", (key,)).fetchall())


# Unchanged mock behaviour

@pytest.mark.parametrize("cfg,planted,digest", [
    (Config(seed=1), True, "8e00093c744d7294941e3bce110a2d29770e784712b47f4f47ab3e309c242a59"),
    (Config(seed=5, concurrency=2), False, "116ece3dbf91c4b324cabb190128e74faa089cc62f48c4c9fdeb00472df89f00"),
    (Config(agents=5, budget=40_000), False, "2712747a7dc18bc0d3b8d73fbc5df7d8d34d68e36724cea02d11c02dfc3784dd")])
def test_mock_logs_are_identical_to_those_before_the_live_interface(tmp_path, monkeypatch, cfg, planted, digest):
    """Digests recorded from the engine before this change. Update them only for an intended change of behaviour."""
    monkeypatch.setattr(engine, "version", lambda: "V")
    backend = agents.MockBackend(cfg)
    done = engine.Engine(tmp_path / "r", cfg, fixtures.ScriptedErrorBackend(backend) if planted else backend).run()
    assert done["digest"] == digest


def test_a_run_through_the_shared_ledger_replays_to_the_same_log(tmp_path):
    cfg = Config(agents=5, turns=4)
    done, events, _ = seam(tmp_path, cfg, Live(cfg), lambda note: 1000)
    again, _ = play(tmp_path / "again", cfg, agents.ReplayBackend.from_log(events))
    assert again["digest"] == done["digest"]


# Admission

def test_undeclared_backends_need_ledger_and_admission(tmp_path):
    cfg, db = Config(agents=2, turns=1), ledger(tmp_path)
    for i, kw in enumerate((dict(), dict(ledger=db), dict(admit=lambda note: 0))):
        with pytest.raises(ValueError, match="shared ledger and an admission check"):
            engine.Engine(tmp_path / str(i), cfg, Live(cfg), quick, **kw)
        assert not (tmp_path / str(i)).exists()
    with pytest.raises(ValueError, match="shared ledger and an admission check"):
        engine.Engine(tmp_path / "x", cfg, agents.MockBackend(cfg), quick, ledger=db)


def test_offline_backend_cannot_write_the_live_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "ROOT", tmp_path)
    (tmp_path / "research_swarm/state").mkdir(parents=True)
    db = store.connect(tmp_path / "research_swarm/state/live.sqlite")
    with pytest.raises(ValueError, match="offline backend"):
        engine.Engine(tmp_path / "r", Config(), agents.MockBackend(Config()), quick, ledger=db, admit=lambda note: 0)


def test_a_study_is_never_resumed_on_the_shared_ledger(tmp_path):
    cfg = Config(agents=2, turns=1)
    _, _, db = seam(tmp_path, cfg, Live(cfg))
    with pytest.raises(ValueError, match="never resumed"):
        engine.Engine(tmp_path / "second", cfg, Live(cfg), quick, ledger=db, admit=lambda note: 0)


def test_every_dispatch_follows_its_own_admission_and_reservation(tmp_path):
    cfg, trail, lock = Config(agents=6, turns=3), [], threading.Lock()
    db = ledger(tmp_path)

    class Watch(Live):
        def reply(self, agent, turn, request):
            with lock:
                trail.append("send")
            peek = sqlite3.connect(tmp_path / "shared.sqlite")
            assert peek.execute("SELECT count(*) FROM calls WHERE agent=? AND status='pending'", (agent,)).fetchone()[0] == 1
            peek.close()
            return super().reply(agent, turn, request)

    def admit(note):
        with lock:
            trail.append("admit")
        return 7
    done, events, _ = seam(tmp_path, cfg, Watch(cfg), admit, db=db)
    assert done["reason"] == "complete"
    for i in range(len(trail)):
        assert trail[:i + 1].count("send") <= trail[:i + 1].count("admit")
    calls = [e["meta"]["call"] for e in of(events, "context")]
    assert len(set(calls)) == len(calls) == trail.count("send") == sum(statuses(db).values())
    assert {e["meta"]["external"] for e in of(events, "context")} == {7}


@pytest.mark.parametrize("bad", [None, -1, True, 1.0, "5"])
def test_an_unusable_reading_stops_before_any_call(tmp_path, bad):
    cfg = Config(agents=3, turns=1)
    done, events, db = seam(tmp_path, cfg, Live(cfg), lambda note: bad)
    assert isinstance(done, ValueError) and not of(events, "context") and not statuses(db)
    assert of(events, "admission_denied")[0]["body"]["limit"] == "admission check"
    assert observer.completion(events)["status"] == "halted"


def test_withdrawn_authorization_stops_new_calls_and_settles_open_ones(tmp_path):
    cfg, readings = Config(agents=8, turns=3), iter([0] * 4)

    def admit(note):
        try:
            return next(readings)
        except StopIteration:
            raise RuntimeError("authorization changed") from None

    class Slow(Live):
        def reply(self, *a):
            time.sleep(.1)
            return super().reply(*a)
    done, events, db = seam(tmp_path, cfg, Slow(cfg), admit)
    assert str(done) == "authorization changed" and len(of(events, "context")) == 4 and statuses(db) == {"done": 4}
    assert of(events, "run_finished")[0]["body"]["error"] == "RuntimeError: authorization changed"


def test_outside_usage_and_other_studies_count_against_the_daily_cap(tmp_path):
    cfg = Config(agents=4, turns=2, daily_cap=200_000)
    done, events, _ = seam(tmp_path, cfg, Live(cfg), lambda note: 199_000)
    assert done["reason"] == "daily budget reached" and not of(events, "context")
    other = tmp_path / "o"
    other.mkdir()
    db = ledger(other)
    db.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status) VALUES('else/swarm',0,?,1,199000,'done')",
               (store.utc_day(time.time()),))
    done, events, _ = seam(other, cfg, Live(cfg), db=db)
    assert done["reason"] == "daily budget reached" and not of(events, "context")


@pytest.mark.parametrize("limit", ["budget", "daily_cap"])
def test_concurrent_calls_never_exceed_the_aggregate_budget(tmp_path, limit):
    cap, external = 60_000, 5_000
    cfg, peaks, lock = Config(agents=20, turns=5, **{limit: cap}), [], threading.Lock()

    class Watch(Live):
        def reply(self, *a):
            peek = sqlite3.connect(tmp_path / "shared.sqlite")
            total, open_calls = peek.execute("SELECT sum(charged), sum(status='pending') FROM calls").fetchone()
            peek.close()
            with lock:
                peaks.append((total, open_calls))
            time.sleep(.01)
            return super().reply(*a)
    done, _, _ = seam(tmp_path, cfg, Watch(cfg), lambda note: external)
    assert "budget reached" in done["reason"]
    assert max(p[0] for p in peaks) + (external if limit == "daily_cap" else 0) <= cap
    assert max(p[1] for p in peaks) > 1         # the limit held while calls overlapped


# Monitoring outages. The checks here stand in for the runner's; the real one is tested in test_pilot_integration.

def outage(on, seconds=0., recover=True):
    """An admission check whose monitor fails at the ``on``-th admission."""
    n = [0]

    def admit(note):
        n[0] += 1
        if n[0] == on:
            note("failed", 1, "http_503")
            note("retrying", 1, "http_503", backoff_seconds=2)
            time.sleep(seconds)
            if not recover:
                note("failed", 2, "timeout")
                note("gave_up", 2, "timeout", paused_seconds=seconds)
                raise RuntimeError("monitoring unavailable")
            note("recovered", 2, "http_503", paused_seconds=seconds)
        return 0
    return admit


def test_a_recovered_outage_pauses_admission_and_changes_nothing_agents_see(tmp_path):
    cfg, sends = Config(agents=8, turns=3), []

    class Timed(Live):
        def reply(self, *a):
            sends.append(time.monotonic())
            time.sleep(.02)
            return super().reply(*a)
    done, events, db = seam(tmp_path, cfg, Timed(cfg), outage(7, .6))
    other = tmp_path / "calm"
    other.mkdir()
    calm, plain, _ = seam(other, cfg, Live(cfg))
    assert done["reason"] == calm["reason"] == "complete" and set(statuses(db)) == {"done"}
    strip = lambda rows: [(e["t"], e["kind"], e["actor"], e["object"], e["body"]) for e in rows if e["kind"] != "monitoring"]
    assert strip(events) == strip(plain)            # same turns, prompts, messages and decisions, in the same order
    assert max(b - a for a, b in zip(sends, sends[1:])) > .5 and len([s for s in sends if s < sends[0] + .3]) == 6
    m = observer.completion(events)["monitoring"]
    assert (m["failures"], m["retries"], m["recoveries"], m["gave_up"], m["paused_seconds"]) == (1, 1, 1, 0, .6)
    assert m["pauses"][0]["cause"] == "http_503" and not m["unresolved"]
    assert observer.completion(plain)["monitoring"]["pauses"] == []


def test_an_outage_that_does_not_recover_halts_and_settles_open_calls(tmp_path):
    cfg = Config(agents=8, turns=3)
    done, events, db = seam(tmp_path, cfg, Live(cfg), outage(5, recover=False))
    assert str(done) == "monitoring unavailable" and len(of(events, "context")) == 4 and statuses(db) == {"done": 4}
    assert of(events, "admission_denied") and observer.completion(events)["monitoring"]["gave_up"] == 1


@pytest.mark.parametrize("args,kw", [
    (("failed", 1, "RuntimeError: secret text"), {}), (("failed", 4, "timeout"), {}), (("failed", True, "timeout"), {}),
    (("paused", 1, "timeout"), {}), (("retrying", 1, "timeout"), {}), (("failed", 1, "http_401"), {}),
    (("recovered", 1, "timeout"), dict(paused_seconds=float("nan"))), (("recovered", 1, "timeout"), dict(paused_seconds=-1)),
    (("failed", 1, "timeout"), dict(detail="x"))])
def test_monitoring_records_are_categories_only(tmp_path, args, kw):
    cfg = Config(agents=2, turns=1)
    done, events, _ = seam(tmp_path, cfg, Live(cfg), lambda note: note(*args, **kw) or 0)
    assert isinstance(done, ValueError) and not of(events, "monitoring") and not of(events, "context")


def test_a_log_that_ends_during_a_pause_says_so(tmp_path):
    cfg = Config(agents=4, turns=2)
    _, events, _ = seam(tmp_path, cfg, Live(cfg), outage(3))
    cut = events[:next(i for i, e in enumerate(events) if e["kind"] == "monitoring" and e["body"]["status"] == "retrying") + 1]
    state = observer.completion(cut)
    assert state["status"] == "interrupted" and state["monitoring"]["unresolved"]


# Halts

class FailOne(Live):
    """The third call fails once four are in flight; the others answer afterwards."""

    def __init__(self, cfg, late=lambda reply: reply):
        super().__init__(cfg)
        self.n, self.lock, self.full, self.failed, self.late = 0, threading.Lock(), threading.Event(), threading.Event(), late
        self.sent_after = 0

    def reply(self, agent, turn, request):
        with self.lock:
            self.n += 1
            n = self.n
            self.sent_after += self.failed.is_set()
        if n == 4:
            self.full.set()
        self.full.wait(5)
        if n == 3:
            self.failed.set()
            raise TimeoutError("provider")
        self.failed.wait(5)
        time.sleep(.05)
        out = super().reply(agent, turn, request)
        return self.late(out) if n == 4 else out


def halted(tmp_path, monkeypatch, late=lambda r: r):
    cfg = Config(agents=8, turns=3, concurrency=4, interval=.01, latency=50.)     # four overlap before any finishes
    db = ledger(tmp_path)
    db.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status) VALUES('else/swarm',0,'2000-01-01',9,9,'pending')")
    backend = FailOne(cfg, late)
    return (*seam(tmp_path, cfg, backend, db=db), backend)


def test_replies_after_a_halt_are_kept_and_charged_but_not_acted_on(tmp_path, monkeypatch):
    done, events, db, backend = halted(tmp_path, monkeypatch)
    assert isinstance(done, TimeoutError) and backend.n == 4 and backend.sent_after == 0
    before, after, lost = (of(events, k) for k in ("response", "response_after_halt", "response_unavailable"))
    assert len(lost) == 1 and len(before) + len(after) == 3 and after
    assert all(e["body"]["raw"] and e["body"]["usage"]["total_tokens"] for e in after)
    assert statuses(db) == {"done": 3, "uncertain": 1}
    held = db.execute("SELECT reserved,charged FROM calls WHERE status='uncertain'").fetchone()
    assert held[0] == held[1]
    # Late turns leave no trace beyond the reply itself, and nothing happens after the halt.
    late_turns = {e["object"] for e in after}
    assert {e["kind"] for e in events if e["object"] in late_turns} == {"context", "response_after_halt"}
    assert {e["kind"] for e in events if e["seq"] > lost[0]["seq"]} == {"response_after_halt", "run_finished"}
    assert statuses(db, "else/swarm") == {"pending": 1}         # another study's call is not ours to judge
    state = observer.completion(events)
    assert state["status"] == "halted" and state["error"] == "TimeoutError: provider"
    assert state["calls"] == dict(dispatched=4, acted_on=len(before), after_halt=len(after), unavailable=1, unrecorded=0)
    charged = db.execute("SELECT sum(charged) FROM calls WHERE status='done'").fetchone()[0]
    assert observer.analyze(events)["tokens"]["total"] == charged


@pytest.mark.parametrize("late,status", [
    (lambda r: dict(r, usage=dict(r["usage"], total_tokens=10**6)), dict(done=2, overrun=1, uncertain=1)),
    (lambda r: dict(r, usage=dict(r["usage"], total_tokens=None)), dict(done=2, uncertain=2)),
    (lambda r: dict(raw="x", finish="stop"), dict(done=2, uncertain=2))])
def test_one_bad_late_receipt_does_not_cost_the_others_theirs(tmp_path, monkeypatch, late, status):
    done, events, db, _ = halted(tmp_path, monkeypatch, late)
    assert isinstance(done, TimeoutError) and statuses(db) == status
    problems = of(events, "run_finished")[0]["body"]["settlement_errors"]
    assert len(problems) == 1 and problems[0]["call"].startswith("T")


def test_a_call_that_has_not_left_is_not_sent_after_a_halt(tmp_path):
    cfg = Config(agents=2, turns=1)
    eng = engine.Engine(tmp_path / "r", cfg, Script({}), quick)
    eng.halt.set()
    with pytest.raises(engine.NotSent):
        eng.call(0, 1, {})
    assert not eng.backend.requests


def test_credentials_never_reach_the_end_record(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key-123456")

    class Leaky(Live):
        def reply(self, *a):
            raise RuntimeError("bad header not-a-real-key-123456")
    cfg = Config(agents=2, turns=1)
    _, events, _ = seam(tmp_path, cfg, Leaky(cfg))
    assert "not-a-real-key" not in json.dumps(events) and "[redacted]" in of(events, "run_finished")[0]["body"]["error"]


# Experiments

def lab_run(path, n=6, runner=quick):
    def experiment(i):
        design = lambda K: dict(institution="C4", epsilon=0, K=K)
        return dict(actions=[dict(type="experiment", control=design(0), treatment=design(1), seeds=[i, 100 + i], prediction="p")])
    cfg = Config(agents=n, turns=1, interval=.01, latency=.01)
    return play(path, cfg, Script({(a, 1): experiment(a) for a in range(n)}), runner)


def test_experiments_run_on_their_own_bounded_pool(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "EXPERIMENT_WORKERS", 2)
    live, peak, threads, lock = [0], [0], set(), threading.Lock()

    def runner(spec):
        with lock:
            live[0] += 1
            peak[0] = max(peak[0], live[0])
            threads.add(threading.current_thread().name.rsplit("_", 1)[0])
        time.sleep(.03)
        with lock:
            live[0] -= 1
        return quick(spec)
    model_threads = set()
    original = Script.reply

    def reply(self, *a):
        model_threads.add(threading.current_thread().name.rsplit("_", 1)[0])
        return original(self, *a)
    monkeypatch.setattr(Script, "reply", reply)
    _, events = lab_run(tmp_path / "r", runner=runner)
    assert len(of(events, "experiment_result")) == 6 and peak[0] == 2 and not threads & model_threads


def test_a_full_experiment_queue_is_a_recorded_deterministic_outcome(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "EXPERIMENT_QUEUE", 2)
    runs = [lab_run(tmp_path / str(i), runner=lambda s, i=i: (time.sleep(.02 * i), quick(s))[1]) for i in range(2)]
    assert runs[0][0]["digest"] == runs[1][0]["digest"]
    failed = of(runs[0][1], "experiment_failed")
    assert len(failed) == 4 and {e["body"]["error"] for e in failed} == {"ExperimentQueueFull"}
    assert len(of(runs[0][1], "experiment_result")) == 2


# Run status

def test_complete_and_truncated_runs_are_told_apart(tmp_path):
    _, full = play(tmp_path / "a", Config(agents=3, turns=2))
    _, cut = play(tmp_path / "b", Config(agents=5, budget=40_000))
    full, cut = observer.completion(full), observer.completion(cut)
    assert full["status"] == "complete" and full["error"] is None and full["calls"]["unrecorded"] == 0
    assert cut["status"] == "truncated" and cut["reason"] == "lifetime budget reached"
    assert sum(a["used"] for a in cut["turns"]) == cut["calls"]["acted_on"] < 5 * cut["turns_allowed"]


def test_a_killed_process_is_exported_as_interrupted(tmp_path):
    code = f"""
import os, signal
from pathlib import Path
from epistemic_contagion import agents, engine
from epistemic_contagion.config import Config
cfg = Config(agents=5, turns=4)
class Dies(agents.MockBackend):
    n = 0
    def reply(self, *a):
        Dies.n += 1
        if Dies.n == 12:
            os.kill(os.getpid(), signal.SIGKILL)
        return super().reply(*a)
engine.Engine(Path({str(tmp_path / 'r')!r}), cfg, Dies(cfg)).run()
"""
    done = subprocess.run([sys.executable, "-c", code], cwd=HERE.parent, timeout=60)
    assert done.returncode == -signal.SIGKILL
    db = log.readonly(tmp_path / "r" / "events.sqlite")
    try:
        doc = export.build(db)
    finally:
        db.close()
    state = doc["completion"]
    assert state["status"] == "interrupted" and state["reason"] is None and state["calls"]["unrecorded"] >= 1
    assert not [r for r in doc["layers"]["observed"] if r["type"] == "run_finished"]


# Coded restatements

@pytest.fixture(scope="module")
def coded(tmp_path_factory):
    cfg = Config(seed=1, claims="prose", allocation="per_agent", evidence_mean=6.)
    path = tmp_path_factory.mktemp("coded") / "run"
    _, events = play(path, cfg)
    first = next(m for m in of(events, "message_authored") if any(r["body"].get("to") == m["object"] for r in of(events, "message_authored")))
    reply = next(r for r in of(events, "message_authored") if r["body"].get("to") == first["object"])
    card = of(events, "evidence_assigned")[first["actor"]]["body"]["evidence"][0]
    row = dict(id="T1", message=first["object"], quote=first["body"]["text"][:15], claim="K1", assessable=True, source=card,
               scope_loss=True, uncertainty_loss=None, generalization="inferred_plausible", contradiction=False)
    codes = dict(coder="tester", claims=[dict(id="K1", message=first["object"], quote=first["body"]["text"][:15])], relations=[],
                 transmissions=[row, dict(row, id="T2", message=reply["object"], quote=reply["body"]["text"][:15], source=first["object"],
                                          scope_loss=False, uncertainty_loss="dropped", generalization="unsupported"),
                                dict(row, id="T3", claim=None, assessable=False, source=None, scope_loss=None, generalization=None, contradiction=None)])
    return path, events, codes


def test_coded_restatements_stay_in_the_assessed_layer(coded):
    path, events, codes = coded
    db = log.readonly(path / "events.sqlite")
    try:
        plain, doc = export.build(db), export.build(db, codes=codes)
    finally:
        db.close()
    assert plain["degradation"] is None
    assert doc["layers"]["observed"] == plain["layers"]["observed"] and doc["layers"]["inferred"] == plain["layers"]["inferred"]
    rows = [r for r in doc["layers"]["assessed"] if r["type"] == "transmission_coding"]
    assert [r["id"] for r in rows if r["data"]["assessable"]] == ["x-T1", "x-T2"] and len(rows) == 3
    assert all(r["method"] == "coder:tester" for r in rows)
    assert not any({"verdict", "model_value", "welfare", "regret"} & set(r["data"]) for r in rows)
    allc = doc["degradation"]["all"]
    assert (allc["total"], allc["assessable"], allc["unassessable"], allc["inferred_plausible"]) == (3, 2, 1, 1)
    assert allc["scope_loss"] == dict(count=1, of=2) and allc["uncertainty_loss"] == dict(count=1, of=1)     # null is not in the denominator
    assert allc["generalization"] == dict(count=1, of=2) and allc["contradiction"] == dict(count=0, of=2)
    assert doc["degradation"]["first_statement"]["total"] == doc["degradation"]["relay"]["total"] == 1
    for layer in ("observed", "inferred"):
        moved = json.loads(json.dumps(doc))
        record = next(r for r in moved["layers"]["assessed"] if r["type"] == "transmission_coding")
        moved["layers"]["assessed"].remove(record)
        moved["layers"][layer].append(dict(record, layer=layer, seq=record["basis"][0]))
        with pytest.raises(ValueError, match="must be assessed"):
            export.validate(moved)


@pytest.mark.parametrize("i,change", [
    (0, dict(quote="nobody wrote this")), (0, dict(message="M999")), (0, dict(source="E999")), (0, dict(source=None)),
    (0, dict(claim="K9")), (0, dict(scope_loss="yes")), (0, dict(scope_loss=1)), (0, dict(contradiction=None)),
    (0, dict(generalization=None)), (0, dict(uncertainty_loss="lost")), (0, dict(extra=1)), (0, dict(assessable="true")),
    (1, dict(id="T1")), (2, dict(scope_loss=False)), (2, dict(source="E1"))])
def test_invalid_restatement_codes_are_refused(coded, i, change):
    _, events, codes = coded
    codes = json.loads(json.dumps(codes))
    codes["transmissions"][i].update(change)
    with pytest.raises(ValueError, match="transmission"):
        observer.transmissions(events, codes)


def test_a_source_must_have_reached_the_author_first(coded):
    _, events, codes = coded
    codes = json.loads(json.dumps(codes))
    author = next(e["actor"] for e in events if e["object"] == codes["transmissions"][0]["message"] and e["kind"] == "message_authored")
    own = set(of(events, "evidence_assigned")[author]["body"]["evidence"])
    codes["transmissions"][0]["source"] = next(e["object"] for e in of(events, "evidence_registered") if e["object"] not in own)
    with pytest.raises(ValueError, match="held or been shown"):
        observer.transmissions(events, codes)


def test_agent_side_modules_cannot_reach_labels(coded):
    for path in HERE.glob("*.py"):
        if path.stem in ("observer", "export", "replay", "scaling", "__main__") or path.stem.startswith("test_"):
            continue
        names = {a.name for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        assert not {n.rsplit(".", 1)[-1] for n in names} & {"observer", "export", "coding"}, path.name
    prompts = "".join(e["body"]["user"] for e in of(coded[1], "context")) + of(coded[1], "run_started")[0]["body"]["instructions"]
    for label in ("scope_loss", "uncertainty_loss", "inferred_plausible", "transmission", "degraded", "assessable", "coder"):
        assert label not in prompts
