"""v2 failure handling on the real path: v1's Admit, the v2 gate, backend and engine, and the shared ledger rules.
Only ``live.request``, the single network function, is faked."""
from collections import Counter
from dataclasses import replace
import http.client
import json
from pathlib import Path
import random
import ssl
import sys
import threading
import time
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "contagion_pilot")]
import coding  # noqa: E402
import pilot  # noqa: E402
import runtime  # noqa: E402
import test_contagion_pilot as fake  # noqa: E402
from test_contagion_pilot import env  # noqa: E402,F401
from epistemic_contagion import agents, engine as v1, log, observer, world  # noqa: E402
from research_swarm import live, store  # noqa: E402

VERIFY = pilot.verify                   # the fixture replaces it
TRANSIENT = dict(timeout=lambda: TimeoutError("slow"), network=lambda: ConnectionResetError("reset"),
                 dropped=lambda: http.client.RemoteDisconnected("gone"), http_429=lambda: RuntimeError("provider HTTP 429"),
                 http_503=lambda: RuntimeError("provider HTTP 503"))
FATAL = dict(credentials=lambda: RuntimeError("provider HTTP 401"), bad_request=lambda: RuntimeError("provider HTTP 400"),
             certificate=lambda: ssl.SSLCertVerificationError("bad certificate"),
             malformed=lambda: json.JSONDecodeError("x", "", 0), oversized=lambda: ValueError("oversized provider result"),
             lookalike=lambda: RuntimeError("provider HTTP 503 and more"))


class Network:
    """``plan(n, body)`` may raise or wait before the n-th request to arrive is answered."""

    def __init__(self, plan=None, change=None):
        self.answer, self.plan, self.change = fake.Provider(), plan or (lambda n, body: None), change
        self.lock, self.bodies = threading.Lock(), []

    def __call__(self, path, key, org, project=None, body=None):
        assert path == "chat/completions"
        with self.lock:
            self.bodies.append(body)
            n = len(self.bodies)
        self.plan(n, body)
        out = self.answer(path, key, org, project, body)
        return self.change(n, out) if self.change else out


def fail(*numbers, kind="http_503"):
    def plan(n, body):
        if n in numbers:
            raise {**TRANSIENT, **FATAL}[kind]()
    return plan


def go(env, network, budget=None, admit=None, **over):
    cfg = replace(pilot.pilot_config(), **{**dict(turns=3), **({} if budget is None else dict(budget=budget)), **over})
    if budget is not None:
        env.monkeypatch.setattr(pilot, "BUDGET", budget)
    fake.grant(env.home)
    env.monkeypatch.setattr(live, "request", network)
    env.out.mkdir()
    ledger = store.connect(env.home / "live.sqlite")
    args = SimpleNamespace(study=pilot.STUDY, arm="swarm", agents=pilot.AGENTS, budget=pilot.BUDGET, daily_cap=pilot.DAILY_CAP)
    gate = runtime.Gate(env.home / "contagion" / "authorization.json", args, 0)
    backend = runtime.Backend(gate, env.out / "receipts.sqlite")
    eng = runtime.Engine(env.out, cfg, backend, ledger=ledger, admit=(admit or (lambda a: a))(pilot.Admit(gate, backend, env.home)))
    try:
        done = eng.run()
    except Exception as exc:
        done = exc
    finally:
        backend.close()
        ledger.close()
    db = log.readonly(env.out / "events.sqlite")
    events = list(log.events(db))
    db.close()
    return done, events


def of(events, *kinds):
    return [e for e in events if e["kind"] in kinds]


def audit(env, events, network):
    """Every call is reserved once, sent at most once, ends once, and is either charged as billed or held in full."""
    con = store.connect(env.home / "live.sqlite")
    calls = {r["id"]: dict(r) for r in con.execute("SELECT * FROM calls WHERE arm=?", (pilot.KEY,))}
    con.close()
    link = {e["object"]: e["meta"]["call"] for e in of(events, "context")}
    assert sorted(link.values()) == sorted(calls) and len(link) == len(of(events, "context"))
    ends = of(events, "response", "response_after_halt", "response_unavailable")
    assert sorted(e["object"] for e in ends) == sorted(link)
    for e in ends:
        row = calls[link[e["object"]]]
        if e["kind"] == "response_unavailable":
            assert row["status"] == "uncertain" and row["charged"] == row["reserved"]
        else:
            assert row["status"] == "done" and row["charged"] == e["body"]["usage"]["total_tokens"]
    receipts = fake.receipts(env.out)
    sent = [(a, t) for a, t, stage, _ in receipts if stage == "sending"]
    ended = [(a, t) for a, t, stage, _ in receipts if stage in ("returned", "failed")]
    assert len(sent) == len(set(sent)) and sorted(sent) == sorted(ended)
    unsent = sum(e["body"].get("sent") is False for e in ends)
    assert len(network.bodies) == len(link) - unsent
    return calls


# ---------- one lost turn ----------

@pytest.mark.parametrize("kind", TRANSIENT)
def test_a_transient_failure_costs_one_turn_and_the_run_goes_on(env, kind):
    net = Network(fail(4, kind=kind))
    done, events = go(env, net)
    calls = audit(env, events, net)
    lost = runtime.failures(events)
    assert done["reason"] == "complete" and lost["turns_lost"] == 1 and lost["unavailable"] == 1
    assert Counter(r["status"] for r in calls.values())["uncertain"] == 1
    body = of(events, "response_unavailable")[0]["body"]
    assert body["skipped"] and body["cumulative"] == 1 and body["cause"] == (kind if kind != "dropped" else "network")
    # The turn is spent: each agent still gets at most its three turns, and the lost one is not offered again.
    turns = Counter(e["actor"] for e in of(events, "context"))
    assert max(turns.values()) == 3 and turns[lost["lost"][0]["agent"]] == 3
    assert observer.completion(events)["calls"]["unavailable"] == 1


def test_an_unanswered_prompt_leaves_its_contents_unread(env):
    """Fail the first prompt that carries mail; that agent must be shown the same mail again and nothing twice more."""
    hit = []

    def plan(n, body):
        view = json.loads(body["messages"][1]["content"])
        if not hit and view["inbox"] and view["turns_left"]:
            hit.append(view)
            raise TRANSIENT["http_503"]()
    net = Network(plan)
    done, events = go(env, net, turns=8)
    audit(env, events, net)
    first = hit[0]
    again = [v for b in net.bodies if (v := json.loads(b["messages"][1]["content"]))["agent"] == first["agent"]
             and v["turn"] == first["turn"] + 1]
    assert done["reason"] == "complete" and len(again) == 1
    ids = {m["id"] for m in first["inbox"]}
    after = [m["id"] for b in net.bodies if (v := json.loads(b["messages"][1]["content"]))["agent"] == first["agent"]
             and v["turn"] > first["turn"] for m in v["inbox"]]
    assert ids <= set(after) and all(after.count(i) == 1 for i in ids)
    assert again[0]["state"] == first["state"]
    rows = [r for r in runtime.exposure(events)["attempts"] if r["agent"] == first["agent"] and r["item"] in ids
            and r["kind"] == "message"]
    assert [sorted(r["status"] for r in rows if r["item"] == i) for i in ids] == [["confirmed", "unknown"]] * len(ids)


def test_a_lost_prompt_is_unknown_exposure_and_stays_in_the_log(env):
    def plan(n, body):
        view = json.loads(body["messages"][1]["content"])
        if view["inbox"] and view["turns_left"] == 0 and not seen:
            seen.append(view)
            raise TRANSIENT["timeout"]()
    seen = []
    done, events = go(env, Network(plan), turns=6)
    lost = of(events, "response_unavailable")[0]["object"]
    kept = runtime.answered(events)
    assert done["reason"] == "complete" and len(kept) == len(events) - 1
    assert lost not in [e["object"] for e in of(kept, "context")]
    who, ids = seen[0]["agent"], {m["id"] for m in seen[0]["inbox"]}
    exposed = lambda rows: {p["id"] for p in posts(rows) if any(x["agent"] == who for x in p["exposed"])}
    assert ids <= exposed(events) and not ids & exposed(kept)
    seen_by = runtime.exposure(events)
    mine = {r["item"]: r["status"] for r in seen_by["attempts"] if r["turn"] == lost and r["kind"] == "message"}
    assert set(mine) == ids and set(mine.values()) == {"unknown"} and lost in [e["object"] for e in of(events, "context")]
    # This agent had no turn left, so its messages were never shown again and stay unknown.
    assert not [r for r in seen_by["attempts"] if r["agent"] == who and r["item"] in ids and r["status"] == "confirmed"]
    t = seen_by["totals"]
    assert t["attempted"] == t["confirmed"] + t["unknown"] and t["unknown"] and t["not_sent"] == 0
    assert coding.leaks(coding.build(kept)) == []
    db = log.readonly(env.out / "events.sqlite")
    export = runtime.exporter()
    doc = export.build(db)
    db.close()
    assert export.validate(doc) and doc["completion"]["calls"]["unavailable"] == 1


def posts(events):
    rows = observer.analyze(events)["messages"]
    return rows if isinstance(rows, list) else [dict(v, id=k) for k, v in rows.items()]


# ---------- limits, counted in arrival order (one call at a time, so the order is fixed) ----------

@pytest.mark.parametrize("numbers,sent,why", [
    ((4, 5, 6), 6, "3 consecutive, 3 in all"),
    ((2, 3, 5, 6, 8), 8, "1 consecutive, 5 in all"),
    ((2, 3, 5, 6, 7), 7, "3 consecutive, 5 in all"),
])
def test_limits_halt_the_run(env, numbers, sent, why):
    net = Network(fail(*numbers))
    done, events = go(env, net, concurrency=1)
    calls = audit(env, events, net)
    assert isinstance(done, runtime.FailureLimit) and why in str(done) and len(net.bodies) == sent
    assert Counter(r["status"] for r in calls.values())["uncertain"] == len(numbers)
    assert of(events, "run_finished")[0]["body"]["reason"] == "halted" and why in json.dumps(of(events, "run_finished")[0]["body"])
    assert [e["body"]["skipped"] for e in of(events, "response_unavailable")] == [True] * (len(numbers) - 1) + [False]


def test_a_success_resets_only_the_consecutive_count(env):
    net = Network(fail(2, 3, 5, 6))
    done, events = go(env, net, concurrency=1)
    audit(env, events, net)
    counts = [(e["body"]["consecutive"], e["body"]["cumulative"]) for e in of(events, "response_unavailable")]
    assert done["reason"] == "complete" and counts == [(1, 1), (2, 2), (1, 3), (2, 4)]


@pytest.mark.parametrize("kind", FATAL)
def test_other_failures_halt_at_once(env, kind):
    net = Network(fail(4, kind=kind))
    done, events = go(env, net, concurrency=1)
    audit(env, events, net)
    assert isinstance(done, Exception) and not isinstance(done, runtime.FailureLimit) and len(net.bodies) == 4
    assert runtime.failures(events)["transient"] == 0


def test_a_bad_receipt_halts_at_once(env):
    def change(n, out):
        if n == 4:
            out["usage"]["total_tokens"] += 1
        return out
    net = Network(change=change)
    done, events = go(env, net, concurrency=1)
    audit(env, events, net)
    assert "incomplete token receipt" in str(done) and len(net.bodies) == 4


def test_a_grant_removed_before_sending_is_not_a_network_failure(env):
    """The missing file raises FileNotFoundError, an OSError; it must halt, not cost a turn."""
    path = env.home / "contagion" / "authorization.json"

    def then_remove(admit):
        n = [0]

        def check(note):
            value = admit(note)
            n[0] += 1
            if n[0] == 4:
                path.unlink()
            return value
        check.gate = admit.gate
        return check
    net = Network()
    done, events = go(env, net, admit=then_remove, concurrency=1)
    assert isinstance(done, FileNotFoundError) and len(net.bodies) == 3
    lost = of(events, "response_unavailable")
    assert len(lost) == 1 and not lost[0]["body"]["skipped"] and lost[0]["body"]["sent"] is False
    mine = [r["status"] for r in runtime.exposure(events)["attempts"] if r["turn"] == lost[0]["object"]]
    assert set(mine) == {"not_sent"}
    audit(env, events, net)


# ---------- concurrency ----------

def burst(failing, then=lambda n: None):
    """Hold the first eight calls until all are in flight, then fail some at once and answer the rest later."""
    gate = threading.Barrier(8)
    done = threading.Semaphore(0)

    def plan(n, body):
        if n > 8:
            return then(n)
        gate.wait(10)
        if n in failing:
            done.release()
            raise TRANSIENT["http_503"]()
        for _ in failing:
            done.acquire(timeout=10)
            done.release()
        time.sleep(.2)
    return plan


@pytest.fixture
def crowded(env):
    """Start everyone together and answer slowly, so eight calls are open before the first one settles."""
    return lambda net, **kw: go(env, net, interval=.001, latency=50., **kw)


def test_simultaneous_failures_halt_once_and_in_flight_replies_are_settled(env, crowded):
    net = Network(burst({2, 5, 7}))
    done, events = crowded(net)
    calls = audit(env, events, net)
    assert isinstance(done, runtime.FailureLimit) and len(net.bodies) == 8 == len(calls)      # nothing after the burst
    status = Counter(r["status"] for r in calls.values())
    assert status == {"uncertain": 3, "done": 5}
    counts = sorted(e["body"]["cumulative"] for e in of(events, "response_unavailable"))
    assert counts == [1, 2, 3]
    late = {e["object"] for e in of(events, "response_after_halt")}
    assert not [e for e in of(events, "state_updated", "decision", "message_authored") if e["meta"].get("turn") in late]


def test_simultaneous_failures_below_the_limit_do_not_halt(env, crowded):
    net = Network(burst({3, 6}))
    done, events = crowded(net)
    calls = audit(env, events, net)
    assert done["reason"] == "complete" and runtime.failures(events)["turns_lost"] == 2
    assert Counter(r["status"] for r in calls.values())["uncertain"] == 2 and len(calls) == 30


def test_an_admitted_call_waiting_at_the_gate_is_not_sent_after_a_halt(env):
    """Drive the backend directly: three calls fail while a fourth, already admitted, waits for the monitor lock."""
    fake.grant(env.home)
    args = SimpleNamespace(study=pilot.STUDY, arm="swarm", agents=pilot.AGENTS, budget=pilot.BUDGET, daily_cap=pilot.DAILY_CAP)
    gate = runtime.Gate(env.home / "contagion" / "authorization.json", args, 0)
    gate.refresh()
    backend = runtime.Backend(gate, env.home / "receipts.sqlite")
    ready, go_on, sent = threading.Barrier(4), threading.Event(), []

    def request(path, key, org, project=None, body=None):
        sent.append(body)
        if len(sent) <= 3:                      # a fourth request would be the bug; let it fail at once
            ready.wait(10)
            go_on.wait(10)
        raise TRANSIENT["http_503"]()
    env.monkeypatch.setattr(live, "request", request)
    errors = {}

    def call(a):
        try:
            backend.reply(a, 1, dict(system="s", user="u", max_output_tokens=16))
        except Exception as exc:
            errors[a] = exc
    three = [threading.Thread(target=call, args=(a,)) for a in range(3)]
    [t.start() for t in three]
    ready.wait(10)
    gate._readings.acquire()                    # a monitor refresh is under way
    fourth = threading.Thread(target=call, args=(3,))
    fourth.start()
    time.sleep(.1)
    go_on.set()
    [t.join(10) for t in three]
    gate._readings.release()
    fourth.join(10)
    backend.close()
    assert len(sent) == 3 and isinstance(errors[3], v1.NotSent)
    assert Counter(type(e).__name__ for a, e in errors.items() if a < 3) == {"Skipped": 2, "FailureLimit": 1}


def test_random_failures_under_load_never_break_the_accounting(env, tmp_path):
    for seed in range(6):
        env.out, env.home = tmp_path / f"run{seed}", tmp_path / f"home{seed}"
        env.home.mkdir()
        rng, lock = random.Random(seed), threading.Lock()

        def plan(n, body):
            with lock:
                bad, wait = rng.random() < .12, rng.random() * .02
            time.sleep(wait)
            if bad:
                raise TRANSIENT["network"]()
        net = Network(plan)
        done, events = go(env, net)
        audit(env, events, net)
        lost = runtime.failures(events)
        stages = [(s, json.loads(b) if isinstance(b, str) else b) for _, _, s, b in fake.receipts(env.out)
                  if s in ("returned", "failed")]
        run = total = 0
        for stage, body in stages:              # recount from the receipts, in the order they were written
            run, total = (0, total) if stage == "returned" else (run + 1, total + 1)
            if stage == "failed":
                assert (body["transient"]["consecutive"], body["transient"]["cumulative"]) == (run, total)
        halted = isinstance(done, runtime.FailureLimit)
        assert halted or done["reason"] == "complete"
        assert halted == (lost["transient"] > lost["turns_lost"]) and (halted or total < runtime.MAX_TRANSIENT)


def test_held_reservations_keep_counting_against_the_budget(env):
    net = Network(fail(1, 3))
    done, events = go(env, net, budget=60_000, concurrency=2)
    calls = audit(env, events, net)
    held = sum(r["charged"] for r in calls.values() if r["status"] == "uncertain")
    assert done["reason"] == "lifetime budget reached" and held > 0 and sum(r["charged"] for r in calls.values()) <= 60_000


# ---------- v1 is unchanged, and v2 differs from it only where approved ----------

def test_v1_still_verifies():
    assert VERIFY() == "8db91896eab4481cfc53e93fb26ec3b62c258a70935c0c8474ab6b1447db58b7"
    assert v1.Engine is not runtime.engine.Engine and v1.world.instructions is world.instructions
    assert runtime.engine.version() == v1.version() != runtime.version()


def test_without_failures_v2_differs_from_v1_only_in_its_instructions(tmp_path):
    cfg = replace(pilot.pilot_config(), turns=4, daily_cap=5_000_000)
    logs = []
    for name, cls in (("v1", v1.Engine), ("v2", runtime.Engine)):
        cls(tmp_path / name, cfg, agents.MockBackend(cfg)).run()
        db = log.readonly(tmp_path / name / "events.sqlite")
        logs.append([(e["t"], e["kind"], e["actor"], e["object"],
                      {k: v for k, v in e["body"].items() if k not in ("instructions", "reserved", "usage", "version")}) for e in log.events(db)])
        db.close()
    assert logs[0] == logs[1]


def test_instructions_change_only_the_decision_passages():
    cfg = pilot.pilot_config()
    old, new = world.instructions(cfg), runtime.instructions(cfg)
    for before, after in runtime.EDITS:
        assert new.count(after) == 1
        new = new.replace(after, before)
    assert new == old
    added = " ".join(after for _, after in runtime.EDITS).lower()
    assert not [w for w in ("forum", "post", "reply", "message", "share", "other researchers", "discuss", "welfare") if w in added]
    shown = [a.split('"site":"')[1].split('"')[0] for _, a in runtime.EDITS if '"site":"' in a]
    assert shown == ["<decision site>"]         # a placeholder, so the example favours no site or design
