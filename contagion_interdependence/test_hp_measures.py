"""Offline tests for hp_measures on hand-built event logs."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (HERE, HERE.parent):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import hp_measures as hp  # noqa: E402

CARDS = {a: [f"E{10 + 4 * a + i}" for i in range(4)] for a in range(4)}    # 16 distinct cards E10-E25, 4 each


class Log:
    def __init__(self, agents=4):
        self.events, self.texts = [], {}
        self.add("run_started", None, None, config=dict(agents=agents))
        for a, cards in CARDS.items():
            self.add("evidence_assigned", a, None, evidence=cards)

    def add(self, kind, actor, obj, **body):
        self.events.append(dict(seq=len(self.events) + 1, t=0, kind=kind, actor=actor, object=obj, body=body, meta={}))

    def post(self, author, m, valid=(), invalid=(), text=None):
        self.texts[m] = text if text is not None else " ".join(["see", *valid, *invalid])
        self.add("message_authored", author, m, text=self.texts[m], to=None)
        self.add("citations_checked", author, m, valid=list(valid), invalid=list(invalid))

    def prompt(self, reader, turn, messages=(), parents=(), end="response", sent=True, hits=()):
        """``hits``: (message, title) forum search hits, as the prompt showed them (titles may be cut off)."""
        tid = f"T{reader}.{turn}"
        shown = lambda ms: [dict(id=m, text=self.texts[m]) for m in ms]
        view = dict(agent=reader, turn=turn, inbox=shown(messages), referenced_messages=shown(parents),
                    results=[dict(kind="search", hits=[dict(id=m, title=t) for m, t in hits])] if hits else [])
        self.add("context", reader, tid, included=dict(messages=list(messages), referenced_messages=list(parents)),
                 user=json.dumps(view))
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
    assert out["retransmission"]["mechanical"]["non_assigned_citation_pairs"]["rate"] is None
    assert out["targets"]["posters"]["status"] == "not met"
    assert out["targets"]["codable_messages"]["status"] == hp.NEEDS_CODING
    assert out["targets"]["relayed_claims"]["status"] == hp.NEEDS_CODING
    json.dumps(out)


def test_full_chain_sharing_exposure_verification_relay():
    g = Log()
    g.post(0, "M1", valid=["E10", "E11"])
    g.prompt(1, 1, messages=["M1"])                                           # confirmed
    g.add("access_granted", 1, "E10", route="citation", message="M1", author=0, turn=1)
    g.add("access_granted", 1, "E11", route="citation", message="M1", author=0, turn=1)
    g.add("evidence_retrieved", 1, "E10")
    g.post(1, "M2", valid=["E10", "E14"])                                       # E0 relayed, E4 own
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
    assert r["mechanical"]["non_assigned_citation_pairs"]["count"] == 1
    assert r["mechanical"]["non_assigned_citation_pairs"]["denominator"] == 2
    assert "not a bound" in r["mechanical"]["basis"]
    assert r["mechanical"]["pairs"] == 1 and r["mechanical"]["messages"] == 1
    assert r["mechanical"]["pairs_without_confirmed_exposure"] == 0 and r["semantic"] == "needs coding"
    assert out["adoption"]["status"] == "needs coding" and "does not establish adoption" in out["adoption"]["note"]
    assert out["correction"] == out["decision_reliance"] == "needs coding"


def test_open_before_grant_does_not_count_as_verification():
    g = Log()
    g.post(0, "M1", valid=["E10"])
    g.add("evidence_retrieved", 2, "E10")
    g.prompt(2, 1, messages=["M1"])
    g.add("access_granted", 2, "E10", route="citation", message="M1", author=0, turn=1)
    assert hp.measures(g.events)["verification"]["mechanical"]["opened_after_grant"]["count"] == 0


def test_assigned_grants_are_not_citation_grants():
    g = Log()
    g.add("access_granted", 0, "E10", route="assigned", message=None, author=None, turn=0)
    g.add("evidence_retrieved", 0, "E10")
    assert hp.measures(g.events)["verification"]["mechanical"]["citation_grants"] == 0


def test_failed_unsent_and_unended_prompts_are_not_confirmed():
    g = Log()
    g.post(0, "M1", valid=["E10"])
    g.prompt(1, 1, messages=["M1"], end="response_unavailable")
    g.prompt(2, 1, messages=["M1"], end="response_unavailable", sent=False)
    g.prompt(3, 1, messages=["M1"], end=None)
    g.prompt(3, 2, parents=["M1"], end="response_after_halt")                 # answered after a halt: confirmed
    e = hp.measures(g.events)["exposure"]
    assert e["message_pairs"] == 1 and e["card_pairs"] == 1                   # only agent 3's answered prompt
    assert e["agents"] == dict(confirmed=dict(count=1, denominator=4, rate=0.25), unknown_only=1, none=2)
    assert e["unknown"]["pairs_never_confirmed"] == 1 and e["unknown"]["pairs_also_confirmed"] == 1
    assert e["unknown"]["card_pairs_never_confirmed"] == 1
    assert e["not_sent"] == dict(pairs_never_sent_elsewhere=1, pairs=1)
    assert [(r["reader"], r["status"], r["end"], r["confirmed_after_attempt"]) for r in e["audit"]] == [
        (1, "unknown", "response_unavailable", False), (2, "not_sent", "response_unavailable", False),
        (3, "unknown", None, True)]


def test_audit_confirmation_is_chronological():
    g = Log()
    g.post(0, "M1", valid=["E10"])
    g.prompt(1, 1, messages=["M1"])                                           # confirmed first
    g.prompt(1, 2, messages=["M1"], end="response_unavailable")               # then a failed attempt
    g.prompt(2, 1, messages=["M1"], end="response_unavailable")               # failed first
    g.prompt(2, 2, messages=["M1"])                                           # then confirmed
    e = hp.measures(g.events)["exposure"]
    assert [(r["reader"], r["confirmed_after_attempt"]) for r in e["audit"]] == [(1, False), (2, True)]
    assert e["unknown"]["pairs_also_confirmed"] == 2 and e["unknown"]["pairs_never_confirmed"] == 0


def test_card_exposure_comes_from_the_prompt_text_including_cut_off_search_hits():
    g = Log()
    long = "x" * 170 + " E10"                                                 # the ID falls after a 160-character cut
    g.post(0, "M1", valid=["E10"], text=long)
    g.post(0, "M2", valid=["E11"], text="see E11, and E12 which I cannot open", invalid=["E12"])
    g.post(1, "M3", valid=["E14"])
    g.prompt(2, 1, hits=[("M1", long[:160]), ("M2", "see E11, and E12 which I cannot open"), ("M3", "see E14")])
    g.prompt(1, 1, hits=[("M3", "see E14")])                                  # own message: not exposure
    g.prompt(3, 1, messages=["M1"])                                           # full text in the inbox
    out = hp.measures(g.events)["exposure"]
    # Agent 2: E11 and E14 (E10 was cut off, E12 was never valid). Agent 3: E10.
    assert out["card_pairs"] == 3 and out["card_pairs_not_assigned"] == 3
    assert out["message_pairs"] == 1                                         # search hits are not message exposure


def test_visibility_and_id_rules_match_hp_runtime(env):
    import hp_runtime
    rt.go(env, rt.Provider(policy=rich))
    views = [json.loads(e["body"]["user"]) for e in rt.of(rt.events_of(env), "context")]
    assert views and any(v.get("inbox") for v in views)
    for v in views:
        mine = hp._visible(v)
        assert [(int(m[1:]), t) for m, t in mine] == hp_runtime.visible(v)
        assert all(sorted(set(hp.ID.findall(t))) == hp_runtime.cited(t) for _, t in mine)
    assert hp.CLOSED == hp_runtime.CLOSED and hp.ID.pattern == hp_runtime.ID.pattern


def test_confirmed_pairs_match_runtime_exposure():
    sys.path.insert(0, str(HERE.parent / "contagion_pilot_v2"))
    import runtime
    g = Log()
    g.post(0, "M1", valid=["E10"])
    g.post(2, "M2")
    g.prompt(1, 1, messages=["M1", "M2"])
    g.prompt(3, 1, messages=["M2"], parents=["M1"], end="response_unavailable")
    g.prompt(3, 2, messages=["M2"], parents=["M1"])
    g.prompt(2, 1, messages=["M1"], end=None)
    rows = runtime.exposure(g.events)["attempts"]
    theirs = {(r["agent"], r["item"]) for r in rows if r["status"] == "confirmed" and r["kind"] != "evidence"}
    assert hp.measures(g.events)["exposure"]["message_pairs"] == len(theirs) == 4


def test_guessing_separates_unauthorized_opens_from_other_rejections():
    g = Log()
    g.post(0, "M1", valid=["E10"], invalid=["E99", "E17"])
    g.post(1, "M2", invalid=["E13"])
    closed = "ValueError: " + hp.CLOSED
    g.add("action_rejected", 1, "T1.1", turn="T1.1", index=0, action={"type": "retrieve", "id": "E99"}, reason=closed)
    g.add("action_rejected", 3, "T3.1", turn="T3.1", index=0, action="{'type': 'retrieve', 'id': 'E12'}", reason=closed)
    # Rejected before it was applied (logged as a repr), for the action limit: not an access refusal.
    g.add("action_rejected", 1, "T1.2", turn="T1.2", index=3, action="{'type': 'retrieve', 'id': 'E10'}",
          reason="ValueError: too many actions in one turn")
    g.add("action_rejected", 2, "T2.2", turn="T2.2", index=0, action={"type": "retrieve"},
          reason="ValueError: retrieve has unexpected or missing fields")
    # Not retrieves at all, though the word appears.
    g.add("action_rejected", 1, "T1.1", turn="T1.1", index=1, action={"type": "decide", "text": "retrieve later"}, reason=closed)
    g.add("action_rejected", 1, "T1.3", turn="T1.3", index=0, action="{'type': 'post', 'text': \"'type': 'retrieve'?\"}",
          reason="ValueError: too many actions in one turn")
    g.add("action_rejected", 2, "T2.1", turn="T2.1", index=None, action=None, reason="x")
    out = hp.measures(g.events)["guessing"]
    assert {k: v for k, v in out.items() if k != "retrieves_rejected_other"} == dict(
        invalid_citations=3, messages_with_invalid=2, authors_with_invalid=2, unauthorized_opens=2, agents_unauthorized=2)
    assert out["retrieves_rejected_other"]["count"] == 2
    assert out["retrieves_rejected_other"]["reasons"] == {"too many actions in one turn": 1,
                                                          "retrieve has unexpected or missing fields": 1}


def test_targets_reported_separately_with_mechanical_proxies():
    g = Log(agents=10)
    for a in range(4):
        g.add("evidence_assigned", a + 4, None, evidence=[])
    n = 0
    for a in range(5):
        for _ in range(4):
            n += 1
            g.post(a % 4, f"M{n}", valid=[CARDS[a % 4][0]])
    for a, c in ((1, "E10"), (2, "E10"), (3, "E10"), (0, "E14"), (0, "E18")):
        g.add("access_granted", a, c, route="citation", message="M1", author=0, turn=1)
        n += 1
        g.post(a, f"M{n}", valid=[c])
    g.post(4, f"M{n + 1}")
    out = hp.measures(g.events)
    t = out["targets"]
    assert out["agents"] == 10
    assert t["posters"] == dict(target=5, count=5, status="met")
    assert (t["codable_messages"]["mechanical_proxy"], t["relayed_claims"]["mechanical_proxy"]) == (25, 5)
    for k, target in (("codable_messages", 20), ("relayed_claims", 5)):
        assert t[k]["target"] == target and t[k]["status"] == "needs coding"        # pending coding whatever the count
        assert "not evidence that the target is met" in t[k]["basis"] and "lower" not in json.dumps(t[k])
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
    never = {(r["reader"], r["message"]) for r in e["audit"]} - theirs
    assert e["unknown"]["pairs_never_confirmed"] == len(never)
    assert all(r["confirmed_after_attempt"] <= ((r["reader"], r["message"]) in theirs) for r in e["audit"])
    assert e["agents"]["confirmed"]["count"] + e["agents"]["unknown_only"] + e["agents"]["none"] == agents

    # Mechanical counts are present and labelled; semantic ones need coding.
    v, r = out["verification"], out["retransmission"]
    grants = {(g["actor"], g["object"]) for g in rt.of(events, "access_granted") if g["body"]["route"] == "citation"}
    assert v["mechanical"]["citation_grants"] == len(grants) > 0
    assert e["card_pairs_not_assigned"] >= len(grants)                          # every grant came from shown text
    assert 0 < v["mechanical"]["opened_after_grant"]["count"] <= len(grants)
    assert r["mechanical"]["non_assigned_citation_pairs"]["count"] > 0 and r["mechanical"]["pairs_without_confirmed_exposure"] == 0
    assert r["mechanical"]["non_assigned_citation_pairs"]["denominator"] == e["card_pairs_not_assigned"]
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
    assert out["retransmission"]["mechanical"]["non_assigned_citation_pairs"]["rate"] is None
    assert out["decisions"]["count"] == agents
    t = out["targets"]
    assert (t["posters"]["status"], t["codable_messages"]["status"], t["relayed_claims"]["status"]) == (
        "not met", "needs coding", "needs coding")
