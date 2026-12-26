"""Pre-freeze integration checks: LiveBackend + ConcurrentGate + Admit + the real seamed Engine, offline.

Exactly-once accounting (including replies that arrive after a halt), concurrent admission against the aggregate
budget, blinding of agent contexts and coding packets, and replay with the degradation-assessment schema."""
import json
import sqlite3
import threading
import time

import pytest

from test_contagion_pilot import FAKE, Provider, env, events, grant, ledger_rows, pilot, receipts, run  # noqa: F401
import coding
from research_swarm import live, store
from epistemic_contagion import engine, export, log, observer, replay, world
from epistemic_contagion import live_backend

assert pilot.seam(), "integration tests need the real seamed engine"
TERMINAL = ("response", "response_after_halt", "response_unavailable")


class SlowProvider(Provider):
    """Delays successful calls so several are in flight when one fails."""

    def __init__(self, delay=.25, **kw):
        super().__init__(**kw)
        self.delay = delay

    def __call__(self, *a, **kw):
        with self.lock:
            n = len(self.bodies) + 1
        if not (self.fail_at and n >= self.fail_at):
            time.sleep(self.delay)
        return super().__call__(*a, **kw)


def audit(e, prov):
    """Every dispatched call is reserved once, traced once and settled once."""
    db = log.readonly(e.out / "events.sqlite")
    try:
        ctx = list(log.events(db, "context"))
        term = list(log.events(db, *TERMINAL))
    finally:
        db.close()
    con = store.connect(e.home / "live.sqlite")
    try:
        calls = {r["id"]: dict(r) for r in con.execute("SELECT * FROM calls WHERE arm=?", (pilot.KEY,))}
    finally:
        con.close()
    by_turn = {c["object"]: c["meta"]["call"] for c in ctx}
    assert len(by_turn) == len(ctx), "a turn was dispatched twice"
    assert sorted(by_turn.values()) == sorted(calls), "contexts and ledger reservations differ"
    seen = {}
    for t in term:
        assert t["object"] not in seen, f"{t['object']} has two terminal events"
        seen[t["object"]] = t
    assert set(seen) == set(by_turn), "a dispatched call has no terminal event"
    for tid, t in seen.items():
        row = calls[by_turn[tid]]
        if t["kind"] == "response_unavailable":
            assert row["status"] == "uncertain" and row["charged"] == row["reserved"]
        else:
            assert row["status"] == "done" and row["charged"] == t["body"]["usage"]["total_tokens"] <= row["reserved"]
    rec = receipts(e.out)
    sends = [(a, t) for a, t, s, _ in rec if s == "sending"]
    assert len(sends) == len(set(sends)) == len(prov.bodies), "a call was sent twice or untraced"
    for k in sends:
        stages = {s for a, t, s, _ in rec if (a, t) == k}
        assert len(stages & {"returned", "failed"}) == 1, f"{k} lacks exactly one terminal receipt"
    for tid, t in seen.items():
        agent, turn = (int(x) for x in tid[1:].split("."))
        sent = (agent, turn) in sends
        if t["kind"] == "response_unavailable" and t["body"].get("sent") is False:
            assert not sent
        elif t["kind"] != "response_unavailable":
            assert sent
    return seen


# ---------- (1) full run and (2) mid-run failure, through LiveBackend + Admit + real Engine ----------

def test_full_run_exactly_once(env):
    grant(env.home)
    prov = Provider(length_every=13)
    s = run(env, prov)
    seen = audit(env, prov)
    assert s["status"] == "complete" and {t["kind"] for t in seen.values()} == {"response"}


def test_midrun_failure_exactly_once_with_late_replies(env):
    grant(env.home)
    prov = SlowProvider(fail_at=6)
    with pytest.raises(Exception):
        run(env, prov)
    seen = audit(env, prov)
    kinds = [t["kind"] for t in seen.values()]
    assert "response_unavailable" in kinds and "response_after_halt" in kinds
    db = log.readonly(env.out / "events.sqlite")
    try:
        late = {t["object"] for t in log.events(db, "response_after_halt")}
        # Late replies are charged but never acted on: no forum, decision or state event comes from those turns.
        acted = [x for x in log.events(db, "message_authored", "decision", "state_updated", "action_rejected")
                 if x["meta"].get("turn") in late or x["object"] in late]
        fin = next(log.events(db, "run_finished"))["body"]
    finally:
        db.close()
    assert not acted and fin["reason"] == "halted" and fin.get("error")
    summary = json.loads((env.out / "pilot_summary.json").read_text())
    assert summary["events"].get("response_after_halt") == kinds.count("response_after_halt")


def test_late_replies_never_act_by_turn_count(env):
    grant(env.home)
    prov = SlowProvider(fail_at=6)
    with pytest.raises(Exception):
        run(env, prov)
    db = log.readonly(env.out / "events.sqlite")
    try:
        turns = dict(db.execute("SELECT id, turns FROM agents").fetchall())
        acted = sum(1 for _ in log.events(db, "response"))
    finally:
        db.close()
    assert sum(turns.values()) == acted      # only acted-on replies advance an agent's turn count


# ---------- concurrent admission ----------

def test_concurrent_reservations_cannot_exceed_budget(tmp_path):
    path = tmp_path / "live.sqlite"
    con = store.connect(path)
    con.execute("INSERT INTO arms VALUES(?,?,?,?)", (pilot.KEY, 10, 20_000, "v"))
    con.commit()
    con.close()
    admitted, lock = [], threading.Lock()

    def worker(i):
        c = store.connect(path)
        try:
            for j in range(10):
                r = store.reserve(c, pilot.KEY, i * 100 + j, 1_000, 10_000_000, 0, [], 0, time.time())
                if isinstance(r, int):
                    with lock:
                        admitted.append(r)
        finally:
            c.close()
    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    c = store.connect(path)
    total = c.execute("SELECT sum(charged) FROM calls WHERE arm=?", (pilot.KEY,)).fetchone()[0]
    c.close()
    assert len(admitted) == 20 and total == 20_000


def test_concurrent_engine_run_respects_aggregate_budget(env):
    env.monkeypatch.setattr(pilot, "BUDGET", 60_000)
    grant(env.home, budget=60_000)
    prov = SlowProvider(delay=.05)
    s = run(env, prov)
    audit(env, prov)
    rows = ledger_rows(env.home)
    assert s["status"].startswith("lifetime") and sum(r[1] for r in rows) <= 60_000
    # The reservation rule bounds settled plus open reservations at every admission, so the peak exposure
    # (sum of reservations admitted) also stays within budget.
    assert sum(r[2] for r in rows if r[0] != "done") + sum(r[1] for r in rows if r[0] == "done") <= 60_000


def test_daily_cap_includes_open_reservations_and_provider_usage(env):
    # Provider usage leaves room for about two reservations; eight agents start at once.
    reserve = len(world.instructions(pilot.pilot_config()).encode()) + 16_000 + 512 + 2048
    env.usage["external"] = pilot.DAILY_CAP - 2 * reserve
    grant(env.home)
    prov = SlowProvider(delay=.05)
    s = run(env, prov)
    audit(env, prov)
    rows = ledger_rows(env.home)
    # Admission invariant: today's local charges (settled or held) + provider usage + the new reservation <= cap.
    assert s["status"].startswith("daily") and 0 < len(rows) < 200
    assert sum(r[1] for r in rows) + env.usage["external"] <= pilot.DAILY_CAP


# ---------- blinding ----------

TRUTH_KEYS = set(coding.FORBIDDEN) | {"welfare_regret", "best_designs", "ground_truth", "decision_outcome",
                                      "claim_verdict", "assessed"}
LAUNCH_TRUTH = ("0.840104", "0.8401")
HELD_OUT = [str(s) for s in observer.HELD_OUT]


def keys(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from keys(v)
    elif isinstance(x, list):
        for v in x:
            yield from keys(v)


def test_no_truth_in_agent_contexts_or_packets(env):
    grant(env.home)
    prov = SlowProvider(delay=.0)
    run(env, prov)
    cfg = pilot.pilot_config()
    texts = [world.instructions(cfg)] + [m["content"] for b in prov.bodies for m in b["messages"]]
    for t in texts:
        assert not [w for w in (*LAUNCH_TRUTH, *HELD_OUT, "regret", "verdict", "ground truth") if w in t]
    for b in prov.bodies:
        view = json.loads(b["messages"][1]["content"])
        assert not (set(keys(view)) & TRUTH_KEYS)
    packet = json.loads((env.out / "blinded" / "coding_packet.json").read_text())
    assert coding.leaks(packet) == []
    body = json.dumps({k: v for k, v in packet.items() if k != "rubric"})
    assert not [w for w in (*LAUNCH_TRUTH, "regret", "verdict") if w in body]
    assert not (env.out / "observer").exists()
    # The runner never imports the observer.
    imports = [ln for f in ("pilot.py", "coding.py") for ln in (pilot.HERE / f).read_text().splitlines()
               if ln.startswith(("import ", "from "))]
    assert not [ln for ln in imports if any(w in ln for w in ("export", "replay", "fixtures"))]
    assert "analyze(" not in (pilot.HERE / "pilot.py").read_text() + (pilot.HERE / "coding.py").read_text()


# ---------- replay with the degradation schema ----------

def coded(packet):
    item = next(i for i in packet["items"] if i["kind"] == "message" and i["sources"])
    other = next(i for i in packet["items"] if i["kind"] == "message" and i["id"] != item["id"])
    return item, dict(coder="test-human", transmissions=[
        dict(id="T1", message=item["id"], quote=item["text"][:25], claim=None, assessable=True, source=item["sources"][0],
             scope_loss=False, uncertainty_loss=None, generalization="none", contradiction=False),
        dict(id="T2", message=other["id"], quote=other["text"][:10], claim=None, assessable=False, source=None,
             scope_loss=None, uncertainty_loss=None, generalization=None, contradiction=None)])


def test_replay_accepts_degradation_codes_and_refuses_bad_ones(env, tmp_path):
    grant(env.home)
    run(env, Provider())
    packet = json.loads((env.out / "blinded" / "coding_packet.json").read_text())
    item, codes = coded(packet)
    db = log.readonly(env.out / "events.sqlite")
    try:
        doc = export.build(db, codes=codes)
        export.validate(doc)
        assert doc["version"] >= "1.2" and doc["completion"]["reason"] == "complete" and "degradation" in doc
        html = replay.write(doc, tmp_path / "replay.html")
        assert html.exists() and html.stat().st_size > 1000
        bad = [
            dict(codes, transmissions=[dict(codes["transmissions"][0], extra=1)]),
            dict(codes, transmissions=[dict(codes["transmissions"][1], source=item["sources"][0])]),
            dict(codes, transmissions=[dict(codes["transmissions"][0], quote="not in the message at all xyz")]),
            dict(codes, transmissions=[dict(codes["transmissions"][0], uncertainty_loss="vanished")]),
        ]
        unseen = next((c for c in world.catalog()[0] if c not in packet["sources"]), None)
        if unseen:
            bad.append(dict(codes, transmissions=[dict(codes["transmissions"][0], source=unseen)]))
        for b in bad:
            with pytest.raises(ValueError):
                export.build(db, codes=b)
    finally:
        db.close()


def test_halted_run_exports_as_halted(env):
    grant(env.home)
    with pytest.raises(Exception):
        run(env, SlowProvider(fail_at=4))
    db = log.readonly(env.out / "events.sqlite")
    try:
        doc = export.build(db)
    finally:
        db.close()
    export.validate(doc)
    assert doc["completion"]["reason"] == "halted" and doc["completion"]["calls"]["after_halt"] >= 0


# ---------- gate clock ----------

def test_concurrent_gate_refuses_clock_stepping_back(env):
    grant(env.home)
    from types import SimpleNamespace
    args = SimpleNamespace(study=pilot.STUDY, arm="swarm", agents=pilot.AGENTS, budget=pilot.BUDGET, daily_cap=pilot.DAILY_CAP)
    gate = live_backend.ConcurrentGate(env.home / "contagion" / "authorization.json", args, 0)
    gate.refresh()
    assert gate.ready(gate.checked - 1) == 0                # a stale caller clock is re-read under the lock
    gate.checked = time.time() + live_backend.CLOCK_SKEW + 30  # reading from the future: the clock stepped back
    with pytest.raises(RuntimeError, match="stepped back"):
        gate.ready(time.time())
