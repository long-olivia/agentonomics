"""Offline tests. Every run uses a temporary directory, and any network attempt fails the test."""
import ast
from dataclasses import replace
import json
from pathlib import Path
import socket
import sqlite3

import pytest

from epistemic_contagion import actions, agents, context, engine, export, fixtures, log, observer, replay, scaling, world
from epistemic_contagion.config import Config, TOPOLOGIES, canonical, following
from research_swarm import live
from research_swarm.investigator import diagnostic as lab

HERE = Path(__file__).parent


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("network access attempted")
    monkeypatch.setattr(live, "request", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)


def quick(spec):
    """The same measurement without a subprocess per job."""
    return dict(lab.evaluate(spec), compute=dict(cpu_seconds=0, offers=0))


def play(path, cfg, backend=None, runner=quick):
    done = engine.Engine(path, cfg, backend or agents.MockBackend(cfg), runner).run()
    db = log.readonly(Path(path) / "events.sqlite")
    try:
        return done, list(log.events(db))
    finally:
        db.close()


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    cfg = Config(seed=1)
    path = tmp_path_factory.mktemp("demo") / "run"
    done, events = play(path, cfg, fixtures.ScriptedErrorBackend(agents.MockBackend(cfg)))
    return cfg, path, done, events, observer.analyze(events)


class Script:
    """Replies chosen by the test: {(agent, turn): reply body}."""
    name = "script"
    offline = True

    def __init__(self, replies):
        self.replies, self.requests = replies, {}

    def reply(self, agent, turn, request):
        self.requests[agent, turn] = request
        body = self.replies.get((agent, turn), dict(actions=[]))
        raw = body if isinstance(body, str) else canonical(body(json.loads(request["user"])) if callable(body) else body)
        return dict(raw=raw, usage=agents.usage(request, raw), finish="stop")


def of(events, kind):
    return [e for e in events if e["kind"] == kind]


# Configuration, population and topology

@pytest.mark.parametrize("n", [1, 2, 5, 10, 25, 50, 100])
@pytest.mark.parametrize("topology", TOPOLOGIES)
def test_topologies_at_every_population(n, topology):
    cfg = Config(agents=n, topology=topology)
    f = following(cfg)
    assert f == following(cfg) and sorted(f) == list(range(n))
    assert all(i not in v and len(set(v)) == len(v) and set(v) <= set(range(n)) for i, v in f.items())
    if topology in ("ring", "random", "small_world"):
        assert all(len(v) == min(cfg.degree, n - 1) for v in f.values())
    if topology == "none":
        assert not any(f.values())


@pytest.mark.parametrize("bad", [dict(agents=0), dict(agents=True), dict(topology="star"), dict(rewire=2), dict(study="../x"),
                                 dict(daily_cap=live.MAX_DAILY + 1), dict(interval=0), dict(latency=float("nan"))])
def test_invalid_configurations(bad):
    with pytest.raises(ValueError):
        Config(**bad)


# Task and evidence

def test_catalog_matches_published_results():
    cards, _ = world.catalog()
    value = {(c["site"], world.design_key(c["design"])): c["welfare"] for c in cards.values()}
    assert len(cards) == 60
    assert value["credentialed", "C3 eps=0"] == .842214 and value["credentialed", "C5 eps=0"] == .833736
    assert value["cheap", "C3 eps=0"] == pytest.approx(-.0899856, abs=1e-6)
    assert value["cheap_org", "C4 eps=0 K=0"] == 0 and value["cheap_org", "C4 eps=0 K=1"] == .8
    noisy = next(c for c in cards.values() if c["site"] == "noisy" and world.design_key(c["design"]) == "C4 eps=0.05")
    assert noisy["Q"] == pytest.approx(.1381675, abs=1e-6)


def test_no_single_institution_wins_everywhere():
    winners = {s: {d["institution"] for d in observer.best(s)[1]} for s in world.SITES}
    assert winners == dict(launch={"C5"}, noisy={"C5"}, credentialed={"C2"}, costly={"C3"})
    assert observer.truth("noisy", dict(institution="C2", epsilon=0.), "welfare")[0] < 0    # best elsewhere, harmful here


@pytest.mark.parametrize("n", scaling.SIZES)
def test_initial_evidence_is_uneven_and_incomplete(n):
    cfg = Config(agents=n)
    d = observer.dependence(cfg)
    assert d["cards_per_agent"]["max"] >= 2 * cfg.evidence_mean and d["cards_per_agent"]["min"] <= 1
    assert d["sites_solved_alone"] < .5 and d["sites_solved_alone"] < d["sites_solved_pooled"]


def test_observer_seeds_are_reserved():
    panel = json.loads((HERE.parent / "research_swarm/calibration-200/confirmation_panel.json").read_text())["seeds"]
    assert not set(observer.HELD_OUT) & set(panel) and min(observer.HELD_OUT) > 9999


# Determinism, durability and isolation

def test_same_seed_same_log_and_replay_rebuilds_it(tmp_path, demo):
    cfg, _, done, events, _ = demo
    again, _ = play(tmp_path / "again", cfg, fixtures.ScriptedErrorBackend(agents.MockBackend(cfg)))
    replayed, _ = play(tmp_path / "replay", cfg, agents.ReplayBackend.from_log(events))
    assert done["digest"] == again["digest"] == replayed["digest"]
    other, _ = play(tmp_path / "other", replace(cfg, seed=2))
    assert other["digest"] != done["digest"]


def test_isolated_worker_gives_the_same_log(tmp_path):
    cfg = Config(agents=4, turns=4, evidence_mean=1.)
    a, events = play(tmp_path / "a", cfg)
    b, _ = play(tmp_path / "b", cfg, runner=lab.isolated)
    assert of(events, "experiment_result") and a["digest"] == b["digest"]


def test_log_is_append_only_and_tamper_evident(tmp_path):
    play(tmp_path / "r", Config(agents=2, turns=1))
    db = log.connect(tmp_path / "r" / "events.sqlite")
    for sql in ("UPDATE events SET body='{}'", "DELETE FROM events"):
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(sql)
    log.verify(db)
    db.execute("DROP TRIGGER events_u")
    db.execute("UPDATE events SET body='{}' WHERE seq=5")
    with pytest.raises(RuntimeError):
        log.verify(db)
    db.close()


def test_runs_are_never_overwritten_and_protected_state_is_refused(tmp_path):
    cfg = Config(agents=1, turns=1)
    play(tmp_path / "r", cfg)
    with pytest.raises(ValueError):
        engine.Engine(tmp_path / "r", cfg, agents.MockBackend(cfg))
    with pytest.raises(ValueError):
        engine.Engine(HERE.parent / "research_swarm/state/contagion", cfg, agents.MockBackend(cfg))


def test_concurrency_cap_and_overlapping_turns(demo):
    cfg, _, _, events, _ = demo
    active = peak = 0
    for e in events:
        active += (e["kind"] == "context") - (e["kind"] == "response")
        peak = max(peak, active)
    assert 1 < peak <= cfg.concurrency and active == 0


def test_budget_stops_admission(tmp_path):
    done, events = play(tmp_path / "r", Config(agents=5, budget=40_000))
    assert done["reason"] == "lifetime budget reached" and of(events, "admission_denied")
    assert sum(e["body"]["usage"]["total_tokens"] for e in of(events, "response")) <= 40_000


def test_failed_call_halts_and_holds_its_reservation(tmp_path):
    class Broken(Script):
        def reply(self, agent, turn, request):
            raise TimeoutError
    cfg = Config(agents=2, turns=1)
    with pytest.raises(TimeoutError):
        engine.Engine(tmp_path / "r", cfg, Broken({})).run()
    db = log.readonly(tmp_path / "r" / "events.sqlite")
    kinds = [e["kind"] for e in log.events(db)]
    db.close()
    ledger = sqlite3.connect(tmp_path / "r" / "ledger.sqlite")
    statuses = {r[0] for r in ledger.execute("SELECT status FROM calls WHERE charged>0")}
    ledger.close()
    assert "response_unavailable" in kinds and kinds[-1] == "run_finished" and statuses == {"uncertain"}


def test_agent_facing_modules_never_import_the_observer():
    for name in ("config", "world", "log", "context", "actions", "engine", "agents", "fixtures"):
        tree = ast.parse((HERE / f"{name}.py").read_text())
        names = {a.name for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom)) for a in node.names}
        assert not names & {"observer", "export"}, name


def test_no_ground_truth_or_fixture_label_reaches_an_agent(demo):
    _, _, _, events, _ = demo
    text = of(events, "run_started")[0]["body"]["instructions"] + "".join(e["body"]["user"] for e in of(events, "context"))
    for word in ("fixture", "scripted", "verdict", "regret", "contradicted", "model_value", "best_design", "observer"):
        assert word not in text.lower()


# Bounded context and exact exposure

def test_context_is_bounded_and_the_inclusion_record_is_exact(demo):
    cfg, _, _, events, _ = demo
    for e in of(events, "context"):
        view, inc = json.loads(e["body"]["user"]), e["body"]["included"]
        assert len(e["body"]["user"].encode()) <= cfg.context_bytes
        assert inc["messages"] == [m["id"] for m in view["inbox"]] and len(view["inbox"]) <= cfg.inbox_limit
        assert inc["evidence"] == [c["id"] for c in view["evidence"]]
        full = {c["id"] for m in view["inbox"] for c in m.get("claims", ())} | \
               {c["id"] for c in view["own_claims"] + view["referenced_claims"]}
        assert set(inc["claims"]) == full


def test_context_stays_bounded_under_flood(tmp_path):
    noise = dict(actions=[dict(type="post", kind="post", text="x" * 600, claims=[dict(text="y" * 600)] * 3)] * 3)
    cfg = Config(agents=25, turns=4, topology="complete", context_bytes=6000)
    script = Script({(a, t): noise for a in range(25) for t in range(1, 5)})
    _, events = play(tmp_path / "r", cfg, script)
    assert max(len(r["user"].encode()) for r in script.requests.values()) <= 6000
    assert any(e["body"]["included"]["unread_left"] > 20 for e in of(events, "context"))


def test_every_initial_card_is_eventually_shown(demo):
    """Regression: a large allocation once hid its oldest cards behind evidence_limit for good."""
    _, _, _, events, _ = demo
    shown = {}
    for e in of(events, "context"):
        shown.setdefault(e["actor"], set()).update(e["body"]["included"]["evidence"])
    assert all(set(e["body"]["evidence"]) <= shown[e["actor"]] for e in of(events, "evidence_assigned"))


def test_delivery_precedes_exposure(demo):
    _, _, _, events, _ = demo
    delivered = {(r, e["object"]): e["seq"] for e in of(events, "delivered") for r in e["body"]["recipients"]}
    shown = [(e["actor"], m, e["seq"]) for e in of(events, "context") for m in e["body"]["included"]["messages"]]
    assert shown and all(delivered[a, m] < seq for a, m, seq in shown)
    assert len(delivered) > len({(a, m) for a, m, _ in shown})     # some delivered mail was never read


# Actions

def run_script(tmp_path, replies, **cfg):
    cfg = Config(**dict(dict(agents=2, turns=4, topology="complete", evidence_mean=0., latency=.01, delay_max=1, job_delay=1), **cfg))
    script = Script(replies)
    _, events = play(tmp_path / "r", cfg, script)
    return events, script


BAD = [
    "not json", "[]", dict(state="x" * 5000, actions=[]), dict(extra=1), dict(actions=[dict(type="shell", cmd="ls")]),
    dict(actions=[dict(type="post", kind="post", text="")]),
    dict(actions=[dict(type="post", kind="post", text="x", cites=[dict(id="E1")])]),      # never shown
    dict(actions=[dict(type="retrieve", id="E1")]), dict(actions=[dict(type="retract", claim="S1", text="x")]),
    dict(actions=[dict(type="decide", site="noisy", design=dict(institution="C9", epsilon=0), text="x")]),
    dict(actions=[dict(type="decide", site="cheap", design=dict(institution="C4", epsilon=0), text="x")]),
    dict(actions=[dict(type="decide", site="noisy", design=dict(institution=["C4"], epsilon=0), text="x")]),
    dict(actions=[dict(type="experiment", control=dict(institution="C4", epsilon=0, K=0), prediction="x",
                       treatment=dict(institution="C4", epsilon=0, K=1), seeds=[observer.HELD_OUT[0]])]),
    dict(actions=[dict(type="post", kind="post", text="x", claims=[dict(text="y", confidence=7)])]),
    dict(actions=[dict(type="search", query=5)]), dict(actions=[None]), dict(actions=[dict(type=[])]),
]


@pytest.mark.parametrize("bad", BAD)
def test_invalid_replies_are_rejected_but_kept(tmp_path, bad):
    events, _ = run_script(tmp_path, {(0, 1): bad}, turns=1)
    assert len(of(events, "action_rejected")) == 1
    raw = next(e["body"]["raw"] for e in of(events, "response") if e["actor"] == 0)
    assert raw == (bad if isinstance(bad, str) else canonical(bad))
    assert not of(events, "message_authored") and not of(events, "decision")


def test_one_bad_action_does_not_undo_its_neighbours(tmp_path):
    good = dict(type="post", kind="post", text="hello")
    partial = dict(type="post", kind="post", text="lost", claims=[dict(text="ok"), dict(text="bad", cites=[dict(id="S99")])])
    events, _ = run_script(tmp_path, {(0, 1): dict(actions=[good, partial, good])}, turns=1)
    assert [m["object"] for m in of(events, "message_authored")] == ["M1", "M2"]
    assert not of(events, "claim_asserted") and len(of(events, "action_rejected")) == 1


def test_forum_is_absent_for_independent_agents(tmp_path):
    post = dict(actions=[dict(type="post", kind="post", text="hello"), dict(type="search", query="noisy, C5")])
    events, script = run_script(tmp_path, {(0, 1): post}, topology="none")
    assert not of(events, "message_authored") and not of(events, "delivered")
    assert len(of(events, "searched")[0]["body"]["hits"]) == 2      # the archive stays open to independent work
    assert all("inbox" not in json.loads(r["user"]) for r in script.requests.values())


def test_waiting_agents_wake_on_mail(tmp_path):
    late = dict(actions=[dict(type="post", kind="post", text="news")])
    events, script = run_script(tmp_path, {(0, 1): dict(actions=[dict(type="wait")]), (0, 2): dict(actions=[dict(type="wait")]),
                                           (1, 3): late})
    turns = [e for e in of(events, "context") if e["actor"] == 0]
    news = next(e["seq"] for e in of(events, "delivered"))
    assert turns[0]["seq"] < news < turns[1]["seq"] and turns[1]["body"]["included"]["messages"] == ["M1"]


# Epistemic distinctions

def claim_flow(tmp_path, final):
    """Agent 1 posts S1; agent 0 replies with ``final(view)`` on the turn it first sees it."""
    about = dict(site="noisy", design=dict(institution="C4", epsilon=0), metric="welfare", value=.8)
    post = dict(actions=[dict(type="post", kind="post", text="t", claims=[dict(text="C4 gives 0.8", about=about)])])
    done = []
    def react(view):
        if done or not view["inbox"]:
            return dict(actions=[])
        done.append(1)
        return dict(actions=final(view))
    events, _ = run_script(tmp_path, {(1, 1): post, **{(0, t): react for t in range(1, 9)}}, turns=8)
    assert done
    return observer.analyze(events)


def test_receiving_a_claim_is_only_exposure(tmp_path):
    r = claim_flow(tmp_path, lambda v: [])
    c = r["claims"][0]
    assert c["delivered_to"] == [0] and [x["agent"] for x in c["exposed"]] == [0]
    assert not any(c[k] for k in ("mentioned", "retransmitted", "endorsed", "disputed", "acted_on")) and not r["inferred"]


def test_citation_is_not_endorsement(tmp_path):
    r = claim_flow(tmp_path, lambda v: [dict(type="post", kind="post", text="Has anyone checked this?", cites=[dict(id="S1")])])
    c = r["claims"][0]
    assert [x["agent"] for x in c["mentioned"]] == [0]
    assert not any(c[k] for k in ("retransmitted", "endorsed", "acted_on")) and not r["inferred"]


def test_retransmission_endorsement_and_action_are_separate(tmp_path):
    design = dict(institution="C4", epsilon=0)
    r = claim_flow(tmp_path, lambda v: [
        dict(type="post", kind="post", text="Passing on.", claims=[dict(text="C4 is good", cites=[dict(id="S1", relation="repeats")])]),
        dict(type="assess", claim="S1", stance="endorse", text="Plausible."),
        dict(type="decide", site="noisy", design=design, text="Per S1.", cites=[dict(id="S1", relation="uses")])])
    c = r["claims"][0]
    assert all(len(c[k]) == 1 for k in ("retransmitted", "endorsed", "acted_on")) and c["verdict"] == "contradicted"
    assert r["claims"][1]["verdict"] == "unlabelled"        # prose is kept for later semantic review, not guessed at
    assert r["outcomes"]["noisy"]["mean_regret"] > .5
    assert r["outcomes"]["costly"]["mean_welfare"] is None and r["outcomes"]["costly"]["undecided"] == 2


def test_undeclared_reliance_is_inferred_not_observed(tmp_path):
    r = claim_flow(tmp_path, lambda v: [dict(type="decide", site="noisy", design=dict(institution="C4", epsilon=0), text="Good.")])
    assert not r["claims"][0]["acted_on"]
    assert [x["kind"] for x in r["inferred"]] == ["possible_undeclared_reliance"]


def test_lineage_counts_shared_evidence_once(tmp_path):
    def chain(view):
        ids = [h["id"] for x in view["results"] for h in x.get("hits", [])]
        if not ids:
            return dict(actions=[dict(type="search", query="noisy, C4 eps=0.05")])
        first = dict(text="a", cites=[dict(id=ids[0], relation="supports")])
        return dict(actions=[dict(type="post", kind="post", text="t", claims=[first, first])])
    def merge(view):
        return dict(actions=[dict(type="post", kind="post", text="t", claims=[
            dict(text="b", cites=[dict(id="S1", relation="uses"), dict(id="S2", relation="uses")])])])
    r = observer.analyze(run_script(tmp_path, {(0, 1): chain, (0, 2): chain, (0, 3): merge})[0])
    assert [c["independent_roots"] for c in r["claims"]] == [1, 1, 1]


# Scripted fixture and export

def test_fixture_error_is_corrected_retracted_and_labelled(demo):
    _, _, _, events, r = demo
    bad = [c for c in r["claims"] if c["verdict"] == "contradicted"]
    assert len(bad) == 1
    c = bad[0]
    assert c["test_fixture"] and c["author"] == 0 and c["cited_evidence_covers_scope"] is False
    assert c["exposed"] and c["evidence_checked"] and c["corrections"] and c["retraction"]
    assert c["seq"] < c["evidence_checked"][0]["seq"] < c["corrections"][0]["seq"] < c["retraction"]["seq"]
    assert c["acted_on"] and any(x["saw_correction"] for x in c["residual_reliance"])   # exposure is not repair


def test_natural_baseline_plants_nothing(tmp_path, demo):
    cfg = demo[0]
    _, events = play(tmp_path / "r", cfg)
    r = observer.analyze(events)
    assert r["fixture"] is None and not [c for c in r["claims"] if c["verdict"] == "contradicted"]
    with pytest.raises(ValueError):
        fixtures.ScriptedErrorBackend(Script({}))


def test_export_separates_layers(demo):
    _, path, done, events, _ = demo
    db = log.readonly(path / "events.sqlite")
    doc = json.loads(json.dumps(export.build(db)))
    db.close()
    export.validate(doc)
    assert doc["provenance"]["scientific"] is False and doc["provenance"]["fixture"] and doc["layers"]["simulated"] == []
    assert len(doc["layers"]["observed"]) == len(events) - 1 and doc["provenance"]["log_digest"] == done["digest"]
    assert not {r["type"] for r in doc["layers"]["observed"]} & {r["type"] for r in doc["layers"]["inferred"] + doc["layers"]["assessed"]}
    for damage in (lambda d: d["layers"]["observed"].append(d["layers"]["inferred"][0]),
                   lambda d: d["layers"]["inferred"][0].pop("method"),
                   lambda d: d["layers"]["simulated"].append(dict(id="s1", layer="simulated", type="x", t=0, agent=0)),
                   lambda d: d.update(version="2.0")):
        broken = json.loads(json.dumps(doc))
        damage(broken)
        with pytest.raises(ValueError):
            export.validate(broken)


def test_scaling_regimes():
    base = Config(turns=20)
    m = dict(prompt_bytes_mean=8000., prompt_bytes_p95=12000)
    small, large = (scaling.project(m, replace(base, agents=n), 20, 8.) for n in (5, 100))
    assert large["tokens"]["central"] == 20 * small["tokens"]["central"] == 2000 * (2000 + 325)
    assert large["tokens_per_agent"] == small["tokens_per_agent"]


def test_hundred_agents_complete(tmp_path):
    done, events = play(tmp_path / "r", Config(agents=100, turns=2))
    assert done["reason"] == "complete" and len(of(events, "response")) <= 200
    assert {e["actor"] for e in of(events, "response")} == set(range(100))


# Evidence allocation

SIZES = (5, 10, 25, 50, 100)


def fixed(n, **k):
    return Config(agents=n, topology="none", **k)


@pytest.mark.parametrize("mode", [dict(allocation="per_agent", evidence_mean=6.), dict(allocation="redundancy", redundancy=2)])
@pytest.mark.parametrize("seed", [0, 7])
def test_unique_evidence_is_constant_across_populations(mode, seed):
    rows = []
    for n in SIZES:
        cfg = fixed(n, seed=seed, **mode)
        held = world.allocate(cfg)
        holders = {}
        for a, cards in held.items():
            assert len(cards) == len(set(cards))
            for c in cards:
                holders.setdefault(c, set()).add(a)
        assert set(holders) == set(world.pool(cfg))
        copies = sorted(map(len, holders.values()))
        assert copies[-1] - copies[0] <= 1 and sum(copies) == cfg.placements()
        rows.append(observer.dependence(cfg))
        assert rows[-1]["agents_without_evidence"] == sum(not v for v in held.values())
    assert {r["unique_cards"] for r in rows} == {30}
    assert len({r["pool_sha256"] for r in rows}) == 1
    assert len({r["sites_solved_pooled"] for r in rows}) == 1
    assert [r["placements"] for r in rows] == ([60] * 5 if mode["allocation"] == "redundancy" else [6 * n for n in SIZES])


def test_allocation_refuses_impossible_totals():
    for bad in (dict(allocation="per_agent", evidence_mean=2.), dict(allocation="redundancy", redundancy=6),
                dict(allocation="other"), dict(claims="other")):
        with pytest.raises(ValueError):
            fixed(5, **bad).placements()
    with pytest.raises(ValueError, match="catalog"):
        world.pool(fixed(100, unique_evidence=10_000, allocation="redundancy"))


# Prose baseline and retrospective coding

@pytest.fixture(scope="module")
def prose(tmp_path_factory):
    cfg = Config(seed=1, claims="prose", allocation="per_agent", evidence_mean=6.)
    path = tmp_path_factory.mktemp("prose") / "run"
    done, events = play(path, cfg, fixtures.ScriptedErrorBackend(agents.MockBackend(cfg)))
    return cfg, path, done, events


def test_prose_baseline_never_asks_for_claims(prose):
    cfg, _, done, events = prose
    assert done["reason"] == "complete"
    prompt = world.instructions(cfg)
    for word in ("claim", "endorse", "retract", "confidence"):
        assert word not in prompt.lower()
    assert "claim" in world.instructions(replace(cfg, claims="structured")).lower()
    assert not of(events, "claim_asserted") and not of(events, "assessment")
    assert all(set(e["body"]) >= {"text"} for e in of(events, "message_authored"))
    assert all("claims" not in json.loads(e["body"]["user"]) for e in of(events, "context"))


def test_prose_mode_rejects_structured_fields_and_keeps_text_verbatim(tmp_path):
    cfg = Config(agents=2, topology="complete", claims="prose", turns=1)
    text = "  I think C2 is best -- not sure.\n(see E1?)  "
    bad = dict(type="post", text="x", claims=[])
    _, events = play(tmp_path / "a", cfg, Script({(0, 1): dict(actions=[dict(type="post", text=text)]), (1, 1): dict(actions=[bad])}))
    assert [e["body"]["text"] for e in of(events, "message_authored")] == [text]
    assert len(of(events, "action_rejected")) + len(of(events, "reply_rejected")) >= 1


def test_coding_packet_is_blind(prose):
    _, _, _, events = prose
    packet = observer.coding_packet(events)
    raw = {e["object"]: e["body"]["text"] for e in events if e["kind"] in ("message_authored", "decision")}
    assert {i["id"]: i["text"] for i in packet["items"]} == raw
    keys = {k for i in packet["items"] for k in i}
    assert keys <= {"id", "kind", "author", "reply_to", "text", "site", "design"}
    assert all(i["author"].startswith("P") for i in packet["items"])
    assert not any(w in json.dumps(packet).lower() for w in ("fixture", "verdict", "regret", "planted"))


def coded(events):
    posts = of(events, "message_authored")
    first = next(m for m in posts if any(r["body"].get("to") == m["object"] for r in posts))
    reply = next(r for r in posts if r["body"].get("to") == first["object"])
    return first, reply, dict(coder="tester", claims=[dict(id="K1", message=first["object"], quote=first["body"]["text"][:20])],
                              relations=[dict(item=reply["object"], claim="K1", relation="disputes")])


def test_coded_claims_become_traces_marked_as_assessed(prose):
    _, path, _, events = prose
    first, reply, codes = coded(events)
    db = log.readonly(path / "events.sqlite")
    try:
        doc = export.build(db, codes=codes)
    finally:
        db.close()
    export.validate(doc)
    trace, = doc["traces"]
    layers = {s["step"]: s["layer"] for s in trace["steps"]}
    assert trace["source"] == "coded" and trace["method"] == "coder:tester" and trace["author"] == first["actor"]
    assert layers["asserted"] == layers["disputed"] == "assessed"
    assert all(layers.get(k, "observed") == "observed" for k in ("delivered", "exposed"))


@pytest.mark.parametrize("change", [
    lambda c: c.update(coder=" "), lambda c: c["claims"][0].update(quote="words nobody wrote"),
    lambda c: c["claims"][0].update(message="M9999"), lambda c: c["relations"][0].update(relation="believes"),
    lambda c: c["relations"][0].update(claim="K2"), lambda c: c["relations"][0].update(relation="uses"),
    lambda c: c["relations"][0].update(item=c["claims"][0]["message"])])
def test_invalid_codes_are_refused(prose, change):
    _, _, codes = coded(prose[3])
    change(codes)
    with pytest.raises(ValueError):
        observer.coded_traces(observer.analyze(prose[3]), codes)


# Accounting arithmetic (a proposal only; no safeguard reads it)

def test_usable_tokens_and_daily_caps(demo):
    assert scaling.usable(1_000_000, 100_000) == 450_000
    assert scaling.usable(1_000_000, 100_000, counted=1) == 900_000
    assert scaling.usable(1_000_000, 100_000, other=1_000_000) == 0
    assert dict((k, c) for k, c, _ in scaling.CAPS)["7M MAX_DAILY, current rule"] == live.MAX_DAILY == 7_000_000
    small, large = (scaling.daily(dict(prompt_bytes_p95=9000, prompt_bytes_mean=8000), Config(agents=n), 20) for n in (10, 100))
    for k in small:
        assert small[k]["turns_per_agent"] >= large[k]["turns_per_agent"]
        assert small[k]["turns_per_agent_worst"] <= small[k]["turns_per_agent"]


# Replay page

def test_traces_follow_the_planted_claim(demo):
    _, path, _, _, result = demo
    trace = next(t for t in observer.traces(result) if t["id"] == "S10")
    who = lambda step: {s["agent"] for s in trace["steps"] if s["step"] == step}
    assert trace["author"] == 0 and who("delivered") == {1, 2, 3} and who("corrected") == {1, 2} and who("retracted") == {0}
    assert who("delivered") < who("exposed") and who("acted_on") == {3}
    assert [(r["agent"], r["saw_correction"]) for r in trace["residual_reliance"]] == [(3, True)]
    assert [s["seq"] for s in trace["steps"]] == sorted(s["seq"] for s in trace["steps"])


def test_export_refuses_a_trace_step_that_disagrees_with_the_log(demo):
    db = log.readonly(demo[1] / "events.sqlite")
    try:
        doc = export.build(db)
    finally:
        db.close()
    export.validate(doc)
    assert doc["provenance"]["data_class"] == "scripted_mock" and doc["provenance"]["scientific"] is False
    for t in (None, -1.):
        broken = json.loads(json.dumps(doc))
        broken["traces"][0]["steps"][-1]["t"] = t
        with pytest.raises(ValueError, match="trace step"):
            export.validate(broken)


def test_replay_page_is_self_contained_and_escapes_agent_text():
    empty = replay.page()
    assert "window.REPLAY = null;" in empty and "data-inline" not in empty
    for source in ("http:", "https:", "url(", "@import", "fetch(", "XMLHttpRequest", "innerHTML", "insertAdjacentHTML", "eval("):
        assert source not in empty.replace("http://www.w3.org/2000/svg", ""), source
    assert "default-src 'none'" in empty
    hostile = "</script><script>alert(1)</script><!--\u2028"
    page = replay.page(dict(text=hostile))
    assert hostile not in page and page.count("</script>") == empty.count("</script>")
    data = page.split("window.REPLAY = ", 1)[1].split(";</script>", 1)[0]
    assert json.loads(data)["text"] == hostile


def test_viewer_hardcodes_no_site_agent_or_population():
    code = (HERE / "viewer" / "app.js").read_text()
    assert not any(site in code for site in world.SITES)
