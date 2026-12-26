"""Offline tests for hp_measures on hand-built event logs."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (HERE, HERE.parent):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import hp_measures as hp  # noqa: E402

CARDS = {a: [f"E{4 * a + i}" for i in range(4)] for a in range(4)}     # 16 distinct cards, 4 each


class Log:
    def __init__(self, agents=4):
        self.events = []
        self.add("run_started", None, None, config=dict(agents=agents))
        for a, cards in CARDS.items():
            self.add("evidence_assigned", a, None, evidence=cards)

    def add(self, kind, actor, obj, **body):
        self.events.append(dict(seq=len(self.events) + 1, t=0, kind=kind, actor=actor, object=obj, body=body, meta={}))

    def post(self, author, m, valid=(), invalid=()):
        self.add("message_authored", author, m, text="...", to=None)
        self.add("citations_checked", author, m, valid=list(valid), invalid=list(invalid))

    def prompt(self, reader, turn, messages=(), parents=(), end="response", sent=True):
        tid = f"T{reader}.{turn}"
        self.add("context", reader, tid, included=dict(messages=list(messages), referenced_messages=list(parents)))
        if end == "response_unavailable":
            self.add(end, reader, tid, turn=turn, **({} if sent else dict(sent=False)))
        elif end:
            self.add(end, reader, tid)


def test_empty_log_gives_none_rates_not_zero():
    out = hp.measures(Log().events)
    assert out["agents"] == 4 and out["cards"] == 16 and out["messages"] == 0
    assert out["original_sharing"]["posters"] == dict(count=0, denominator=4, rate=0.0)
    assert out["original_sharing"]["messages_with_valid_citation"]["rate"] is None
    assert out["exposure"]["message_pairs"] == 0 and out["exposure"]["reach"]["rate"] is None
    assert out["exposure"]["agents"] == dict(confirmed=dict(count=0, denominator=4, rate=0.0), unknown_only=0, none=4)
    assert out["verification"]["mechanical"]["opened_after_grant"]["rate"] is None
    assert out["retransmission"]["mechanical"]["lower_bound_pairs"]["rate"] is None
    assert out["targets"]["posters"]["status"] == "not met"
    assert out["targets"]["codable_messages"]["status"] == hp.NEEDS_CODING
    assert out["targets"]["relayed_claims"]["status"] == hp.NEEDS_CODING
    json.dumps(out)


def test_full_chain_sharing_exposure_verification_relay():
    g = Log()
    g.post(0, "M1", valid=["E0", "E1"])
    g.prompt(1, 1, messages=["M1"])                                           # confirmed
    g.add("access_granted", 1, "E0", route="citation", message="M1", author=0, turn=1)
    g.add("access_granted", 1, "E1", route="citation", message="M1", author=0, turn=1)
    g.add("evidence_retrieved", 1, "E0")
    g.post(1, "M2", valid=["E0", "E4"])                                       # E0 relayed, E4 own
    g.prompt(1, 2, messages=["M2"])                                           # own message: not exposure
    out = hp.measures(g.events)
    s = out["original_sharing"]
    assert s["posters"]["count"] == 2 and s["messages"] == 2
    assert s["cards_shared"] == dict(count=3, denominator=16, rate=0.1875)
    assert s["holdings_shared"]["count"] == 3 and s["holdings_shared"]["denominator"] == 16
    e = out["exposure"]
    assert e["message_pairs"] == 1 and e["reach"]["count"] == 1 and e["reach"]["denominator"] == 2 * 3
    assert e["card_pairs"] == 2 and e["card_pairs_not_assigned"] == 2 and e["audit"] == []
    v = out["verification"]
    assert v["mechanical"]["opened_after_grant"] == dict(count=1, denominator=2, rate=0.5)
    assert v["semantic"] == "needs coding" and "does not establish" in v["note"]
    r = out["retransmission"]
    assert r["mechanical"]["lower_bound_pairs"]["count"] == 1 and r["mechanical"]["lower_bound_pairs"]["denominator"] == 2
    assert r["mechanical"]["pairs"] == 1 and r["mechanical"]["messages"] == 1
    assert r["mechanical"]["pairs_without_confirmed_exposure"] == 0 and r["semantic"] == "needs coding"
    assert out["adoption"]["status"] == "needs coding" and "does not establish adoption" in out["adoption"]["note"]
    assert out["correction"] == out["decision_reliance"] == "needs coding"


def test_open_before_grant_does_not_count_as_verification():
    g = Log()
    g.post(0, "M1", valid=["E0"])
    g.add("evidence_retrieved", 2, "E0")
    g.prompt(2, 1, messages=["M1"])
    g.add("access_granted", 2, "E0", route="citation", message="M1", author=0, turn=1)
    assert hp.measures(g.events)["verification"]["mechanical"]["opened_after_grant"]["count"] == 0


def test_assigned_grants_are_not_citation_grants():
    g = Log()
    g.add("access_granted", 0, "E0", route="assigned", message=None, author=None, turn=0)
    g.add("evidence_retrieved", 0, "E0")
    assert hp.measures(g.events)["verification"]["mechanical"]["citation_grants"] == 0


def test_failed_unsent_and_unended_prompts_are_not_confirmed():
    g = Log()
    g.post(0, "M1", valid=["E0"])
    g.prompt(1, 1, messages=["M1"], end="response_unavailable")
    g.prompt(2, 1, messages=["M1"], end="response_unavailable", sent=False)
    g.prompt(3, 1, messages=["M1"], end=None)
    g.prompt(3, 2, parents=["M1"], end="response_after_halt")                 # answered after a halt: confirmed
    e = hp.measures(g.events)["exposure"]
    assert e["message_pairs"] == 1 and e["card_pairs"] == 1                   # only agent 3's answered prompt
    assert e["agents"] == dict(confirmed=dict(count=1, denominator=4, rate=0.25), unknown_only=1, none=2)
    assert e["unknown"]["pairs_never_confirmed"] == 1 and e["unknown"]["pairs_later_confirmed"] == 1
    assert e["unknown"]["card_pairs_never_confirmed"] == 1
    assert e["not_sent"] == dict(pairs_never_sent_elsewhere=1, pairs=1)
    assert [(r["reader"], r["status"], r["end"], r["later_confirmed"]) for r in e["audit"]] == [
        (1, "unknown", "response_unavailable", False), (2, "not_sent", "response_unavailable", False),
        (3, "unknown", None, True)]


def test_confirmed_pairs_match_runtime_exposure():
    sys.path.insert(0, str(HERE.parent / "contagion_pilot_v2"))
    import runtime
    g = Log()
    g.post(0, "M1", valid=["E0"])
    g.post(2, "M2")
    g.prompt(1, 1, messages=["M1", "M2"])
    g.prompt(3, 1, messages=["M2"], parents=["M1"], end="response_unavailable")
    g.prompt(3, 2, messages=["M2"], parents=["M1"])
    g.prompt(2, 1, messages=["M1"], end=None)
    rows = runtime.exposure(g.events)["attempts"]
    theirs = {(r["agent"], r["item"]) for r in rows if r["status"] == "confirmed" and r["kind"] != "evidence"}
    assert hp.measures(g.events)["exposure"]["message_pairs"] == len(theirs) == 4


def test_guessing_and_refused_opens():
    g = Log()
    g.post(0, "M1", valid=["E0"], invalid=["E99", "E7"])
    g.post(1, "M2", invalid=["E3"])
    g.add("action_rejected", 1, "T1.1", turn="T1.1", index=0, action={"type": "retrieve", "id": "E99"}, reason="x")
    g.add("action_rejected", 1, "T1.1", turn="T1.1", index=1, action={"type": "decide", "text": "retrieve later"}, reason="x")
    g.add("action_rejected", 2, "T2.1", turn="T2.1", index=None, action=None, reason="x")
    out = hp.measures(g.events)["guessing"]
    assert out == dict(invalid_citations=3, messages_with_invalid=2, authors_with_invalid=2, refused_opens=1, agents_refused=1)


def test_targets_reported_separately_and_lower_bounds():
    g = Log(agents=10)
    for a in range(4):
        g.add("evidence_assigned", a + 4, None, evidence=[])
    n = 0
    for a in range(5):
        for _ in range(4):
            n += 1
            g.post(a % 4, f"M{n}", valid=[CARDS[a % 4][0]])
    for a, c in ((1, "E0"), (2, "E0"), (3, "E0"), (0, "E4"), (0, "E8")):
        g.add("access_granted", a, c, route="citation", message="M1", author=0, turn=1)
        n += 1
        g.post(a, f"M{n}", valid=[c])
    g.post(4, f"M{n + 1}")
    out = hp.measures(g.events)
    t = out["targets"]
    assert out["agents"] == 10
    assert t["posters"] == dict(target=5, count=5, status="met")
    assert t["codable_messages"] == dict(target=20, mechanical_lower_bound=25, lower_bound_reaches_target=True,
                                         status="needs coding", basis="messages with at least one valid card citation")
    assert t["relayed_claims"] == dict(target=5, mechanical_lower_bound=5, lower_bound_reaches_target=True, status="needs coding",
                                       basis="(author, card) citations of cards the author was not assigned")
    assert "does not show that communication or contagion cannot occur" in t["caveat"]
    assert "pass" not in {k for k in t}


def test_decisions_count_only():
    g = Log()
    g.add("decision", 0, "D1", site="noisy", design={}, text="t")
    g.add("decision", 0, "D2", site="costly", design={}, text="t")
    g.add("decision", 2, "D3", site="noisy", design={}, text="t")
    assert hp.measures(g.events)["decisions"] == dict(count=2, denominator=4, rate=0.5)


def test_no_truth_imports():
    src = (HERE / "hp_measures.py").read_text()
    for name in ("observer", "world", "engine", "welfare", "best", "institution"):
        assert name not in src.split('"""', 2)[2].split("if __name__")[0], name


# ---------- synthetic hidden-profile runs on the real engine path (fake provider only, scratch HOME) ----------

import pytest  # noqa: E402

import test_hp_runtime as rt  # noqa: E402

env = rt.env
SILENT = 9
CORRECTION = "Correction: my earlier post overstated what my cards show; read them before relying on it."


def rich(view, system):
    """Sharing and relays from the engine tests, one agent that never posts, and one correction."""
    out = rt.sharing(view, system)
    if view["agent"] == SILENT:
        out["actions"] = [a for a in out["actions"] if a["type"] not in ("post", "reply")]
    elif view["agent"] == 0 and view["turn"] == 3:
        # At most three actions a turn, so the correction takes the place of that turn's relay.
        out["actions"] = [a for a in out["actions"] if a["type"] not in ("post", "reply")] + [dict(type="post", text=CORRECTION)]
    return out


def silent(view, system):
    return dict(state="alone", actions=[a for a in rt.sharing(view, system)["actions"] if a["type"] == "decide"])


def test_synthetic_run_with_sharing_relay_correction_failures_and_a_silent_agent(env):
    failed = []

    def plan(n, view):                  # two transient failures, apart, each on a prompt that carries messages
        if view["inbox"] and view["turns_left"] and len(failed) < 2 and (not failed or n > failed[-1][0] + 3):
            failed.append((n, f"T{view['agent']}.{view['turn']}"))
            raise RuntimeError("provider HTTP 503")
    done = rt.go(env, rt.Provider(policy=rich, plan=plan))
    events = rt.events_of(env)
    out = hp.measures(events)
    assert done["status"] == "complete" and done["failures"]["turns_lost"] == 2
    assert rt.loaded(1, "feasibility.json") == json.loads(json.dumps(out))       # what the runner wrote

    agents = rt.hp.AGENTS
    s = out["original_sharing"]
    assert out["agents"] == agents and out["cards"] == 16
    assert s["posters"]["count"] == agents - 1                                  # the silent agent never posts
    assert s["cards_shared"]["count"] > 0 and s["cards_shared"]["denominator"] == 16
    authored = {e["object"]: e for e in rt.of(events, "message_authored")}
    assert SILENT not in {e["actor"] for e in authored.values()}
    assert [m for m, e in authored.items() if e["body"]["text"] == CORRECTION]   # the correction is a message
    assert out["correction"] == "needs coding"                                  # ...but never a counted correction

    # Exposure: only answered prompts are confirmed, and the failed prompts stay auditable.
    e = out["exposure"]
    runtime = sys.modules.get("runtime") or __import__("runtime")
    theirs = {(r["agent"], r["item"]) for r in runtime.exposure(events)["attempts"]
              if r["status"] == "confirmed" and r["kind"] != "evidence" and authored[r["item"]]["actor"] != r["agent"]}
    assert e["message_pairs"] == len(theirs) > 0
    lost = {tid for _, tid in failed}
    assert lost == {r["prompt"] for r in e["audit"]} and all(r["status"] == "unknown" for r in e["audit"])
    never = {(r["reader"], r["message"]) for r in e["audit"] if not r["later_confirmed"]}
    assert e["unknown"]["pairs_never_confirmed"] == len(never) and not never & theirs
    assert e["agents"]["confirmed"]["count"] + e["agents"]["unknown_only"] + e["agents"]["none"] == agents

    # Mechanical counts are present and labelled; semantic ones need coding.
    v, r = out["verification"], out["retransmission"]
    grants = {(g["actor"], g["object"]) for g in rt.of(events, "access_granted") if g["body"]["route"] == "citation"}
    assert v["mechanical"]["citation_grants"] == len(grants) > 0
    assert 0 < v["mechanical"]["opened_after_grant"]["count"] <= len(grants)
    assert r["mechanical"]["lower_bound_pairs"]["count"] > 0 and r["mechanical"]["pairs_without_confirmed_exposure"] == 0
    assert r["mechanical"]["lower_bound_pairs"]["denominator"] == e["card_pairs_not_assigned"]
    assert v["semantic"] == r["semantic"] == out["adoption"]["status"] == out["decision_reliance"] == "needs coding"
    granted_turns = {g["body"]["turn"] for g in rt.of(events, "access_granted") if g["body"]["route"] == "citation"}
    assert not granted_turns & lost                                             # a failed prompt grants nothing
    assert out["targets"]["posters"]["status"] == "met"


def test_synthetic_run_with_no_communication(env):
    done = rt.go(env, rt.Provider(policy=silent))
    out = hp.measures(rt.events_of(env))
    agents = rt.hp.AGENTS
    assert done["status"] == "complete" and out["messages"] == 0
    assert out["original_sharing"]["posters"] == dict(count=0, denominator=agents, rate=0.0)
    assert out["original_sharing"]["messages_with_valid_citation"]["rate"] is None
    e = out["exposure"]
    assert e["message_pairs"] == 0 and e["reach"]["rate"] is None and e["audit"] == []
    assert e["agents"] == dict(confirmed=dict(count=0, denominator=agents, rate=0.0), unknown_only=0, none=agents)
    assert out["verification"]["mechanical"]["opened_after_grant"]["rate"] is None
    assert out["retransmission"]["mechanical"]["lower_bound_pairs"]["rate"] is None
    assert out["decisions"]["count"] == agents
    t = out["targets"]
    assert (t["posters"]["status"], t["codable_messages"]["status"], t["relayed_claims"]["status"]) == (
        "not met", "needs coding", "needs coding")
