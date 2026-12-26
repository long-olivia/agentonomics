"""Offline end-to-end tests for contagion-pilot-v1. No network: the provider and billing monitor are fakes, the
credentials are fake strings, and every ledger lives in a temporary HOME."""
import json
import os
from pathlib import Path
import sqlite3
import sys
import threading
import time

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pilot  # noqa: E402
import coding  # noqa: E402
import install_grant  # noqa: E402
from research_swarm import live, store  # noqa: E402
from epistemic_contagion import agents, engine, export, log, world  # noqa: E402
from epistemic_contagion import live_backend  # noqa: E402

FAKE = dict(OPENAI_API_KEY="sk-test-FAKEKEY0123456789", OPENAI_ADMIN_KEY="sk-admin-FAKE0123456789",
            OPENAI_ORG_ID="org-FAKEORG0123456", OPENAI_PROJECT_ID="proj_FAKEPROJ012345")
TRUTH_WORDS = ("regret", "verdict", "held-out seeds", "20000", "observer", "fixture", "0.840104")


class SeamEngine(engine.Engine):
    """Test stand-in for the proposed seam Engine(..., ledger=, admit=), used only while the real engine lacks it.
    ``start`` mirrors engine.Engine.start except that admit() supplies external usage to the reservation."""

    def __init__(self, directory, cfg, backend, runner=None, ledger=None, admit=None):
        super().__init__(directory, cfg, backend, **({} if runner is None else dict(runner=runner)))
        if ledger is not None:
            self.ledger.close()
            self.ledger = ledger
        self.admit = admit

    def start(self, agent):
        cfg = self.cfg
        if self.stopped or self.turns(agent) >= cfg.turns:
            return
        if len(self.inflight) >= cfg.concurrency:
            self.waiting.append(agent)
            return
        view, included = engine.context.build(self.db, cfg, agent)
        req = engine.request(cfg, view)
        amount = len(req["system"].encode()) + len(req["user"].encode()) + 512 + cfg.output_tokens
        external = self.admit() if self.admit else 0
        call = store.reserve(self.ledger, self.key, agent, amount, cfg.daily_cap, external, [], 0, time.time())
        if isinstance(call, str):
            if self.inflight:
                self.waiting.append(agent)
                return
            self.stopped = f"{call} budget reached"
            with log.transaction(self.db):
                log.append(self.db, self.now, "admission_denied", agent, dict(limit=call, reserved=amount))
            return
        turn = view["turn"]
        with log.transaction(self.db):
            engine.context.record(self.db, agent, view, included)
            log.append(self.db, self.now, "context", agent, dict(
                turn=turn, included=included, reserved=amount, user=req["user"]), f"T{agent}.{turn}")
        future = self.pool.submit(self.backend.reply, agent, turn, req)
        self.inflight[agent] = (turn, call, future)
        self.push(self.now + cfg.rng("latency", agent, turn).expovariate(1 / cfg.latency), engine.FINISH, agent)


ENGINE = engine.Engine if pilot.seam() else SeamEngine


class Provider:
    """Fake chat-completions endpoint. Content comes from the package's mock policy reading the same prompt."""

    def __init__(self, fail_at=None, length_every=None, usage_bump=0):
        self.cfg = pilot.pilot_config()
        self.bodies, self.lock = [], threading.Lock()
        self.fail_at, self.length_every, self.usage_bump = fail_at, length_every, usage_bump

    def __call__(self, path, key, org, project=None, body=None):
        assert path == "chat/completions" and key == FAKE["OPENAI_API_KEY"]
        with self.lock:
            self.bodies.append(body)
            n = len(self.bodies)
        if self.fail_at and n >= self.fail_at:
            raise OSError("provider unavailable")
        req = dict(system=body["messages"][0]["content"], user=body["messages"][1]["content"])
        raw = agents.MockBackend(self.cfg).reply(0, 0, req)["raw"]
        p = (len(req["system"]) + len(req["user"])) // 4
        finish = "length" if self.length_every and n % self.length_every == 0 else "stop"
        c = body["max_completion_tokens"] if finish == "length" else len(raw) // 4 + 100
        c += self.usage_bump
        return {"id": f"chatcmpl-{n}", "created": 1, "model": live.MODEL, "system_fingerprint": "fp_test",
                "service_tier": "default", "object": "chat.completion",
                "choices": [{"index": 0, "finish_reason": finish,
                             "message": {"role": "assistant", "content": raw[:40] if finish == "length" else raw,
                                         "refusal": None}}],
                "usage": {"prompt_tokens": p, "completion_tokens": c, "total_tokens": p + c,
                          "completion_tokens_details": {"reasoning_tokens": c // 2}}}


@pytest.fixture
def env(tmp_path, monkeypatch):
    for k, v in FAKE.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(pilot, "verify", lambda: "frozen-test-digest")
    monkeypatch.setattr(pilot, "START_MARGIN", 0)
    monkeypatch.setattr(pilot, "DAY_MARGIN", 0)
    usage = {"external": 0}
    monkeypatch.setattr(live, "monitor", lambda org, now, ack=None: usage["external"])
    home = tmp_path / "home"
    home.mkdir()
    return SimpleEnv(home=home, out=tmp_path / "run", usage=usage, monkeypatch=monkeypatch)


class SimpleEnv:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def grant(home, **over):
    now = time.time()
    g = dict(model=live.MODEL, organization=FAKE["OPENAI_ORG_ID"], project=FAKE["OPENAI_PROJECT_ID"],
             study=pilot.STUDY, arm="swarm", agents=pilot.AGENTS, budget=pilot.BUDGET, daily_cap=pilot.DAILY_CAP,
             eligible=True, sharing_verified=True, unattended=True, issued=now - 1, expires=now + 3600,
             protocol="frozen-test-digest", code=engine.version(), turns=pilot.TURNS,
             max_completion_tokens=pilot.OUTPUT, reasoning_effort="low", policy=pilot.POLICY, seed=pilot.SEED)
    g.update(over)
    d = home / "contagion"
    d.mkdir(mode=0o700, exist_ok=True)
    (d / "authorization.json").write_text(json.dumps(g))


def run(e, provider, **kw):
    e.monkeypatch.setattr(live, "request", provider)
    return pilot.run(e.home, e.out, engine_cls=ENGINE, **kw)


def events(out, *kinds):
    db = log.readonly(out / "events.sqlite")
    try:
        return list(log.events(db, *kinds))
    finally:
        db.close()


def receipts(out):
    db = sqlite3.connect(out / "receipts.sqlite")
    try:
        return [(a, t, s, json.loads(b)) for a, t, s, b in db.execute("SELECT agent,turn,stage,body FROM receipts ORDER BY n")]
    finally:
        db.close()


def ledger_rows(home):
    db = store.connect(home / "live.sqlite")
    try:
        return db.execute("SELECT status, charged, reserved FROM calls WHERE arm=?", (pilot.KEY,)).fetchall()
    finally:
        db.close()


# ---------- design invariants ----------

def test_seed_rule_and_pool_match_protocol():
    seed, holders = pilot.seed_rule()
    assert seed == pilot.SEED == 2
    assert holders == {"noisy": [2, 4], "credentialed": [0, 7], "costly": [1, 6]}
    cfg = pilot.pilot_config()
    assert pilot.config.digest(world.pool(cfg)) == pilot.POOL_HASH
    alloc = world.allocate(cfg)
    assert alloc[8] == [] and sorted(len(v) for v in alloc.values()) == [0, 2, 4, 4, 5, 6, 8, 10, 10, 11]
    assert (cfg.budget, cfg.daily_cap, cfg.turns, cfg.agents, cfg.output_tokens, cfg.claims, cfg.search_scope) == \
        (900_000, 2_000_000, 20, 10, 2048, "prose", "public")


def test_real_engine_without_seam_is_refused(env):
    if pilot.seam():
        pytest.skip("seam present")
    grant(env.home)
    with pytest.raises(RuntimeError, match="seam"):
        pilot.run(env.home, env.out)
    assert not env.out.exists() and not (env.home / "live.sqlite").exists()


# ---------- complete run: isolation, tracing, accounting, export ----------

def test_end_to_end_complete_run(env):
    grant(env.home)
    prov = Provider(length_every=17)
    summary = run(env, prov)
    out = env.out
    assert summary["status"] == "complete" and summary["digest"]
    # Prompt isolation: exactly the instructions and the agent's own rendered context; no truth, no credentials.
    cfg = pilot.pilot_config()
    contexts = {(e["actor"], e["body"]["turn"]): e["body"]["user"] for e in events(out, "context")}
    assert len(prov.bodies) == len(contexts) <= 200
    for b in prov.bodies:
        assert set(b) == {"model", "reasoning_effort", "response_format", "store", "service_tier",
                          "max_completion_tokens", "messages"}
        assert (b["model"], b["reasoning_effort"], b["max_completion_tokens"], b["store"]) == (live.MODEL, "low", 2048, False)
        assert [m["role"] for m in b["messages"]] == ["developer", "user"]
        assert b["messages"][0]["content"] == world.instructions(cfg)
        assert b["messages"][1]["content"] in contexts.values()
        text = json.dumps(b)
        assert not [w for w in TRUTH_WORDS if w in text]
    # Response tracing: every send has a durable receipt and a logged response.
    rec = receipts(out)
    sent = [r for r in rec if r[2] == "sending"]
    returned = [r for r in rec if r[2] == "returned"]
    responses = events(out, "response")
    assert len(sent) == len(returned) == len(responses) == len(prov.bodies)
    assert all(r[3]["outcome"] == "valid_receipt" and r[3]["response"]["usage"]["total_tokens"] for r in returned)
    assert all(e["body"]["response_id"].startswith("chatcmpl-") for e in responses)
    # finish=length never acts: raw is None, partial text kept as `received`.
    cut = [e for e in responses if e["body"]["finish"] == "length"]
    assert cut and all(e["body"]["raw"] is None and "received" in e["body"] for e in cut)
    # Accounting: every call settled; charged equals provider usage; budget respected.
    rows = ledger_rows(env.home)
    assert len(rows) == len(responses) and {r[0] for r in rows} == {"done"}
    assert sum(r[1] for r in rows) == sum(e["body"]["usage"]["total_tokens"] for e in responses) <= pilot.BUDGET
    # No credential string anywhere on disk.
    for f in out.rglob("*"):
        if f.is_file():
            blob = f.read_bytes()
            assert not [v for v in FAKE.values() if v.encode() in blob], f
    # Blinded outputs only: no observer output was written by the runner.
    assert not (out / "observer").exists()
    packet = json.loads((out / "blinded" / "coding_packet.json").read_text())
    assert coding.leaks(packet) == []
    assert summary["receipts"]["returned"] == len(responses)
    # Export integrity (an analyst step after the lock; done here only to prove the trace exports cleanly).
    db = log.readonly(out / "events.sqlite")
    try:
        doc = export.build(db)
    finally:
        db.close()
    export.validate(doc)
    assert doc["provenance"]["data_class"] == "unreviewed_trace" and doc["provenance"]["backend"] == live_backend.NAME


def test_coding_sources_precede_items(env):
    grant(env.home)
    run(env, Provider())
    packet = json.loads((env.out / "blinded" / "coding_packet.json").read_text())
    seq = {e["object"]: e["seq"] for e in events(env.out, "message_authored", "decision")}
    for it in packet["items"]:
        for s in it["sources"]:
            assert s in packet["sources"]
            if s.startswith("M"):
                assert seq[s] < seq[it["id"]]
                assert packet["sources"][s]["author"].startswith("P")
    assert all(set(v) <= set(coding.CARD_FIELDS) | {"kind"} for v in packet["sources"].values() if v["kind"] == "card")


# ---------- budget enforcement ----------

def test_lifetime_budget_stops_admission(env):
    env.monkeypatch.setattr(pilot, "BUDGET", 40_000)
    grant(env.home, budget=40_000)
    summary = run(env, Provider())
    assert summary["status"].startswith("lifetime")
    assert events(env.out, "admission_denied")
    assert sum(r[1] for r in ledger_rows(env.home)) <= 40_000


def test_daily_cap_counts_provider_usage_twice(env):
    env.usage["external"] = 1_995_000       # provider-reported usage near the cap: nothing may be admitted
    grant(env.home)
    prov = Provider()
    summary = run(env, prov)
    assert summary["status"].startswith("daily") and prov.bodies == [] and ledger_rows(env.home) == []


def test_overrun_halts(env):
    grant(env.home)
    with pytest.raises(Exception):
        run(env, Provider(usage_bump=50_000))
    s = json.loads((env.out / "pilot_summary.json").read_text())
    assert s["status"] == "halted"


# ---------- incomplete campaigns ----------

def test_provider_failure_halts_without_retry_and_keeps_receipts(env):
    grant(env.home)
    prov = Provider(fail_at=5)
    with pytest.raises(Exception):
        run(env, prov)
    rec = receipts(env.out)
    stages = [r[2] for r in rec]
    assert "failed" in stages
    # Every send has a terminal receipt; nothing is sent twice for the same agent and turn.
    sends = [(a, t) for a, t, s, _ in rec if s == "sending"]
    assert len(sends) == len(set(sends)) == len(prov.bodies)
    for k in sends:
        assert {s for a, t, s, _ in rec if (a, t) == k} & {"returned", "failed"}
    # Failed or unlogged calls keep their reservation (uncertain); none is silently released.
    rows = ledger_rows(env.home)
    assert {r[0] for r in rows} <= {"done", "uncertain"} and any(r[0] == "uncertain" for r in rows)
    assert all(r[1] == r[2] for r in rows if r[0] == "uncertain")
    s = json.loads((env.out / "pilot_summary.json").read_text())
    assert s["status"] == "halted" and (env.out / "blinded" / "coding_packet.json").exists()
    db = log.readonly(env.out / "events.sqlite")
    try:
        log.verify(db)
        assert next(log.events(db, "run_finished"))["body"]["reason"] == "halted"
    finally:
        db.close()


def test_backend_refuses_new_sends_after_failure(env, tmp_path):
    grant(env.home)
    env.monkeypatch.setattr(live, "request", Provider(fail_at=1))
    from types import SimpleNamespace
    args = SimpleNamespace(study=pilot.STUDY, arm="swarm", agents=pilot.AGENTS, budget=pilot.BUDGET, daily_cap=pilot.DAILY_CAP)
    gate = live_backend.ConcurrentGate(env.home / "contagion" / "authorization.json", args, 0)
    gate.refresh()
    b = live_backend.LiveBackend(gate, tmp_path / "r.sqlite")
    req = dict(system="s", user="{}", max_output_tokens=2048)
    with pytest.raises(OSError):
        b.reply(0, 1, req)
    with pytest.raises(RuntimeError, match="no new sends"):
        b.reply(1, 1, req)
    with pytest.raises(sqlite3.DatabaseError):
        b.db.execute("DELETE FROM receipts")
    b.close()


def test_existing_run_directory_and_ledger_calls_refused(env):
    grant(env.home)
    env.out.mkdir()
    with pytest.raises(RuntimeError, match="never resumed"):
        run(env, Provider())
    env.out.rmdir()
    db = store.connect(env.home / "live.sqlite")
    db.execute("INSERT INTO arms VALUES('investigator/coord200-combined/swarm',5,1000,'v')")
    db.commit()
    assert isinstance(store.reserve(db, "investigator/coord200-combined/swarm", 0, 1, 10, 0, [], 0, time.time()), int)
    db.close()
    with pytest.raises(RuntimeError, match="other studies"):
        run(env, Provider())


def test_grant_scope_mismatch_refused_before_any_send(env):
    grant(env.home, code="other-version")
    prov = Provider()
    with pytest.raises(ValueError, match="scope mismatch"):
        run(env, prov)
    assert prov.bodies == [] and ledger_rows(env.home) == []
    grant(env.home, daily_cap=1_000_000)
    with pytest.raises(ValueError, match="scope mismatch"):
        run(env, prov)


# ---------- admission hook ----------

class StubGate:
    def __init__(self, external=0, stale=False):
        self.external, self.stale, self.refreshed = external, stale, 0

    def refresh_bounded(self, note, stop=None, sleep=None):
        self.refreshed += 1
        self.notes = note

    def ready(self, now):
        if self.stale:
            raise RuntimeError("monitor readings expired")
        return self.external


def test_admit_refreshes_and_enforces_margins(tmp_path):
    b = SimpleBackend()
    g = StubGate(external=123)
    note = lambda *a, **k: None                                        # noqa: E731
    assert pilot.Admit(g, b, tmp_path, now_fn=lambda: 1798243200 + 3600)(note) == 123 and g.refreshed == 1
    assert g.notes is note
    with pytest.raises(RuntimeError, match="boundary"):
        pilot.Admit(g, b, tmp_path, now_fn=lambda: 1798243200 + 86400 - 60)(note)
    with pytest.raises(RuntimeError, match="expired"):
        pilot.Admit(StubGate(stale=True), b, tmp_path, now_fn=lambda: 1798243200 + 3600)(note)
    with pytest.raises(TypeError):
        pilot.Admit(g, b, tmp_path)()                                   # an outage can never go unlogged
    b.failed = "OSError"
    with pytest.raises(RuntimeError, match="failed call"):
        pilot.Admit(g, b, tmp_path, now_fn=lambda: 1798243200 + 3600)(note)


class SimpleBackend:
    failed = None


def test_preconditions_day_margin(tmp_path):
    db = store.connect(tmp_path / "live.sqlite")
    with pytest.raises(RuntimeError, match="two hours"):
        pilot.preconditions(db, 1798243200 + 86400 - 3600)
    pilot.preconditions(db, 1798243200 + 3600)
    db.close()


# ---------- grant installer (operator tool) ----------

def test_installer_scope_and_permissions(tmp_path, monkeypatch):
    for k, v in FAKE.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(pilot, "verify", lambda: "frozen-test-digest")
    monkeypatch.setattr(pilot, "seam", lambda: True)
    home = tmp_path / "home"
    home.mkdir()
    store.connect(home / "live.sqlite").close()
    with pytest.raises(SystemExit):
        install_grant.main(["--eligibility-verified", "--sharing-verified"], home=home, now=install_grant.DEC25 + 3600)
    install_grant.main(["--eligibility-verified", "--sharing-verified"], home=home, now=install_grant.DEC26 + 3600)
    path = home / "contagion" / "authorization.json"
    assert oct(path.stat().st_mode & 0o777) == "0o600" and oct((home / "contagion").stat().st_mode & 0o777) == "0o700"
    g = json.loads(path.read_text())
    assert (g["protocol"], g["budget"], g["daily_cap"], g["turns"], g["policy"]) == \
        ("frozen-test-digest", 900_000, 2_000_000, 20, "contagion-ops-001")
    assert g["acknowledged_cost"]["amount"] == "0.31288125" and g["expires"] <= install_grant.DEC26 + 86400
    install_grant.main(["--eligibility-verified", "--sharing-verified"], home=home, now=install_grant.DEC26 + 86400 + 3600)
    assert "acknowledged_cost" not in json.loads(path.read_text())
    with pytest.raises(SystemExit):
        install_grant.main([], home=home, now=install_grant.DEC26 + 3600)


def test_concurrent_gate_accepts_reading_newer_than_caller_clock(env):
    grant(env.home)
    from types import SimpleNamespace
    args = SimpleNamespace(study=pilot.STUDY, arm="swarm", agents=pilot.AGENTS, budget=pilot.BUDGET, daily_cap=pilot.DAILY_CAP)
    gate = live_backend.ConcurrentGate(env.home / "contagion" / "authorization.json", args, 0)
    stamp = time.time()
    gate.refresh()
    assert gate.ready(stamp) == 0                    # parent alone would reject: stamp < checked
    with pytest.raises(RuntimeError, match="expired"):
        gate.ready(gate.checked + 61)                # the 60-second limit still holds
    with pytest.raises(RuntimeError, match="expired"):
        live.Gate.ready(gate, stamp - 1)             # documents the race the subclass removes
