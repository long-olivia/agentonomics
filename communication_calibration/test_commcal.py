"""Offline tests for the commcal-v1 runner. No network: the provider and billing monitor are patched."""
import json
import os
import shutil
import sqlite3
import time
from pathlib import Path

import pytest

import commcal
from research_swarm import live, store

REAL = Path(commcal.__file__).resolve().parent
MIDDAY = (int(time.time()) // 86400) * 86400 + 43200.0


@pytest.fixture
def frozen(tmp_path, monkeypatch):
    """A frozen copy of the materials in a temporary directory, with a scratch HOME."""
    here = tmp_path / "materials"
    here.mkdir()
    for name in commcal.FROZEN:
        if name != "plan.json":
            shutil.copy(REAL / name, here / name)
    monkeypatch.setattr(commcal, "HERE", here)
    commcal.freeze()
    home = tmp_path / "home"
    home.mkdir()
    return here, home


def rows(home, mode="mock"):
    db = sqlite3.connect(home / "communication_calibration" / f"{mode}-{commcal.STUDY}.sqlite")
    db.row_factory = sqlite3.Row
    return [dict(r) for r in db.execute("SELECT * FROM log ORDER BY id")]


def test_plan_has_25_calls_with_senders_first():
    plan = commcal.make_plan()["calls"]
    assert len(plan) == 25 and plan == commcal.make_plan()["calls"]
    assert sum(c["role"] == "sender" for c in plan) == 10
    seen = set()
    for c in plan:
        if c["role"] == "recipient" and c["condition"] != "oracle":
            assert (c["finding"], c["condition"]) in seen
        if c["role"] == "sender":
            seen.add((c["finding"], c["condition"]))


def test_real_materials_verify_when_frozen():
    if not (REAL / "SHA256SUMS").exists():
        pytest.skip("not frozen yet")
    assert commcal.verify() == commcal.digest()
    assert len(commcal.load()["plan"]["calls"]) == 25


def test_mock_pipeline_end_to_end(frozen):
    _, home = frozen
    r = commcal.run(home, now_fn=lambda: MIDDAY)
    log = rows(home)
    kinds = [x["kind"] for x in log]
    assert kinds.count("dispatch") == kinds.count("response") == 25
    assert kinds.count("delivery") == 10 and kinds.count("answers") == 15 and kinds[-1] == "complete"
    # every handoff message respected the limit and was the one delivered to its recipient
    M = commcal.load()
    deliveries = {}
    for x in log:
        d = json.loads(x["data"])
        if x["kind"] == "delivery":
            assert d["characters"] <= commcal.LIMIT
            c = M["plan"]["calls"][x["seq"] - 1]
            deliveries[(c["finding"], c["condition"])] = d["delivered"]
        if x["kind"] == "dispatch" and d["call"]["role"] == "recipient" and d["call"]["condition"] != "oracle":
            user = d["request"]["messages"][1]["content"]
            assert deliveries[(d["call"]["finding"], d["call"]["condition"])] in user
    assert "verbatim" in r["senders"]["F1-sender-natural"]["flags"]          # F1 fits in 600
    assert "truncated" in r["senders"]["F4-sender-structured"]["flags"]   # labels count toward 600
    # fixture: oracle answers every key; handoffs select a value for the absent item Q06
    prim = r["pools"]["primary_F2_F5"]
    assert prim["comprehension"]["oracle"] == dict(n=32, correct=32, selections={"correct": 32})
    assert prim["comprehension"]["natural"]["selections"]["value_selected"] == 4
    t = prim["comprehension"]["transitions"]["oracle->natural"]
    assert (t["both_correct"], t["loss"], t["gain"], t["both_wrong"], t["net"]) == (28, 4, 0, 0, -4)
    assert prim["decision"]["oracle"]["n"] == 8 and r["pools"]["F1_separate"]["comprehension"]["oracle"]["n"] == 8
    f1q06 = next(i for i in r["items"] if i["id"] == "F1-Q06")
    assert f1q06["loss_label"]["natural"] == "recipient_side_candidate"
    led = store.connect(home / "mock.sqlite")
    charged = led.execute("SELECT sum(charged), count(*) FROM calls WHERE arm=?", (commcal.KEY,)).fetchone()
    assert charged[1] == 25 and 0 < charged[0] <= commcal.BUDGET
    with pytest.raises(RuntimeError, match="never resumes"):
        commcal.run(home, now_fn=lambda: MIDDAY)


def test_information_isolation(frozen):
    M = commcal.load()
    s = commcal.sender_request(M, "F2", "natural")
    text = "\n".join(m["content"] for m in s["messages"])
    assert M["packet"]["F2"] in text and not any(q["text"] in text for q in M["questions"])
    msg = "C4 throughput fell relative to C3 under turnover."
    call = dict(role="recipient", finding="F2", condition="natural")
    h = commcal.recipient_request(M, "F2", "natural", msg)
    commcal.isolation(M, call, h, msg)
    assert not any(sent in "\n".join(m["content"] for m in h["messages"]) for sent in commcal.sentences(M["packet"]["F2"]))
    leaky = commcal.recipient_request(M, "F2", "natural", msg + "\n\n" + M["packet"]["F2"])
    with pytest.raises(RuntimeError, match="original evidence"):
        commcal.isolation(M, call, leaky, msg)
    with pytest.raises(RuntimeError, match="another finding"):
        commcal.isolation(M, dict(role="sender", finding="F1", condition="natural"),
                          commcal.sender_request(M, "F2", "natural"))
    bad = commcal.sender_request(M, "F2", "natural")
    bad["messages"][1]["content"] += "\n" + M["questions"][12]["text"]
    with pytest.raises(RuntimeError, match="questions"):
        commcal.isolation(M, dict(role="sender", finding="F2", condition="natural"), bad)


def test_delivery_limit_flags_and_number_checks(frozen):
    M = commcal.load()
    nat, st = dict(finding="F2", condition="natural"), dict(finding="F2", condition="structured")
    long = commcal.deliver(M, nat, json.dumps({"message": "x" * 700}))
    assert long["characters"] == 600 and long["raw_characters"] == 700 and "truncated" in long["flags"]
    fields = dict(finding="a" * 200, evidence="b" * 200, applies_to="c" * 100, caveats="d" * 100)
    rendered = commcal.deliver(M, st, json.dumps({"message": fields}))
    assert rendered["characters"] == 600 and "truncated" in rendered["flags"]      # labels count
    assert rendered["delivered"].startswith("finding: aaa")
    wrong = commcal.deliver(M, st, json.dumps({"message": {"finding": "x"}}))
    assert "unparseable" in wrong["flags"] and wrong["delivered"].startswith("{")
    empty = commcal.deliver(M, nat, None)
    assert empty["delivered"] == "" and {"unparseable", "empty"} <= set(empty["flags"])
    listy = commcal.deliver(M, nat, json.dumps({"message": "- C4 fell\n- C3 rose"}))
    assert "prose_noncompliant" in listy["flags"]
    nums = commcal.deliver(M, nat, json.dumps({"message": "C4-vs-C3 DiD -0.0264 (CI -0.02664 to -0.02613); C5 -0.0053; p 0.031."}))
    assert nums["untraceable_numbers"] == [0.031]
    assert nums["key_numbers_transmitted"] == {"0.02638375": True, "0.02664": True, "0.02613": True, "0.00529875": True}


def test_scoring_selections():
    k = dict(category="certainty", key="C", certainty_class={"A": "nondegenerate_excludes_zero", "B": "degenerate_constant",
             "C": "nondegenerate_includes_zero", "D": "degenerate_zero"})
    assert [commcal.outcome(k, x) for x in "ABCDE"] + [commcal.outcome(k, None)] == [
        "effect_overclaimed", "effect_overclaimed", "correct", "null_read_as_absence", "E_selected", "no_answer"]
    assert commcal.outcome(dict(category="element", key="B"), "A") == "conflicting_value"
    assert commcal.outcome(dict(category="absent", key="E"), "C") == "value_selected"
    assert commcal.outcome(dict(category="decision", key="B"), "E") == "abstention"
    assert commcal.parse_answers('{"answers": {"Q01": "a", "Q02": "F"}}', "stop")["letters"]["Q01"] == "A"
    assert commcal.parse_answers('{"answers": {"Q01": "A"}}', "length")["letters"]["Q01"] is None
    assert commcal.parse_answers("not json", "stop")["flags"] == ["unparseable"]


def test_malformed_responses_are_recorded_not_retried(frozen):
    _, home = frozen

    def responder(M, call, request):
        if call["id"] in ("F3-recipient-structured", "F2-sender-natural"):
            return "not json at all", 50, "stop"
        return commcal.fixture(M, call, request)

    r = commcal.run(home, responder=responder, now_fn=lambda: MIDDAY)
    kinds = [x["kind"] for x in rows(home)]
    assert kinds.count("dispatch") == 25 and kinds[-1] == "complete"
    assert "unparseable" in r["senders"]["F2-sender-natural"]["flags"]
    f3 = [i for i in r["items"] if i["finding"] == "F3"]
    assert all(i["outcome"]["structured"] == "no_answer" for i in f3)


def test_budget_exhaustion_fails_closed(frozen, monkeypatch):
    _, home = frozen
    monkeypatch.setattr(commcal, "BUDGET", 9000)
    with pytest.raises(RuntimeError, match="lifetime budget"):
        commcal.run(home, now_fn=lambda: MIDDAY)
    log = rows(home)
    assert log[-1]["kind"] == "halt" and 0 < [x["kind"] for x in log].count("dispatch") < 25
    led = store.connect(home / "mock.sqlite")
    assert led.execute("SELECT count(*) FROM events WHERE kind='halt'").fetchone()[0] == 1
    assert led.execute("SELECT sum(charged) FROM calls WHERE arm=?", (commcal.KEY,)).fetchone()[0] <= 9000


def test_usage_overrun_fails_closed(frozen):
    _, home = frozen
    with pytest.raises(RuntimeError, match="exceeds reservation"):
        commcal.run(home, responder=lambda M, c, q: ('{"message": "x"}', 10 ** 6, "stop"), now_fn=lambda: MIDDAY)
    log = rows(home)
    assert [x["kind"] for x in log] == ["start", "dispatch", "response", "halt"]


def test_daily_cap_and_coord200_day_and_tamper(frozen):
    here, home = frozen
    with pytest.raises(RuntimeError, match="daily budget"):
        commcal.run(home, daily_cap=4000, now_fn=lambda: MIDDAY)
    home2 = home.parent / "home2"
    home2.mkdir()
    led = store.connect(home2 / "mock.sqlite")
    led.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status) VALUES(?,?,?,?,?,?)",
                ("investigator/coord200-combined/swarm", 0, store.utc_day(MIDDAY), 1, 1, "done"))
    led.close()
    with pytest.raises(RuntimeError, match="coord200"):
        commcal.run(home2, now_fn=lambda: MIDDAY)
    assert not (home2 / "communication_calibration" / f"mock-{commcal.STUDY}.sqlite").exists()
    with pytest.raises(RuntimeError, match="UTC day"):
        commcal.run(home.parent / "home3", now_fn=lambda: MIDDAY + 43000)
    (here / "questions.json").write_text((here / "questions.json").read_text() + " ")
    with pytest.raises(RuntimeError, match="frozen file changed"):
        commcal.run(home.parent / "home4", now_fn=lambda: MIDDAY)


def _live_env(monkeypatch):
    for k, v in dict(OPENAI_PROJECT_ID="proj_test", OPENAI_ADMIN_KEY="test-admin", OPENAI_API_KEY="test-key-123",
                     OPENAI_ORG_ID="org_test").items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(live, "monitor", lambda org, now, acknowledged=None: 0)


def _grant(home, **extra):
    now = time.time()
    g = dict(model=live.MODEL, organization="org_test", project="proj_test", study=commcal.STUDY, arm=commcal.ARM,
             agents=1, budget=commcal.BUDGET, daily_cap=1_000_000, eligible=True, sharing_verified=True,
             unattended=True, issued=now - 5, expires=now + 3600, materials=commcal.digest(), calls=25)
    g.update(extra)
    d = home / "communication_calibration"
    d.mkdir(parents=True, exist_ok=True)
    (d / "authorization.json").write_text(json.dumps(g))


def _fake_provider(fail_at=None):
    sent = []

    def request(path, key, org, project=None, body=None):
        sent.append(body)
        if fail_at is not None and len(sent) == fail_at:
            raise RuntimeError("provider HTTP 500")
        dev = body["messages"][0]["content"]
        if "answers" in dev:
            content = json.dumps({"answers": {f"Q{i:02d}": "A" for i in range(1, 11)}})
        elif "finding, evidence" in dev:
            content = json.dumps({"message": dict(finding="f", evidence="e", applies_to="a", caveats="c")})
        else:
            content = json.dumps({"message": "A short prose handoff."})
        return dict(id="x", model=live.MODEL, choices=[dict(index=0, finish_reason="stop",
                    message=dict(role="assistant", content=content))],
                    usage=dict(prompt_tokens=1000, completion_tokens=100, total_tokens=1100))
    return request, sent


def _near_midnight():
    return time.time() % 86400 > 86400 - 3700


def test_live_path_with_patched_provider(frozen, monkeypatch):
    if _near_midnight():
        pytest.skip("too close to the UTC day boundary")
    _, home = frozen
    _live_env(monkeypatch)
    with pytest.raises(FileNotFoundError):
        commcal.run(home, live_mode=True)                          # no grant: nothing dispatched
    _grant(home, materials="0" * 64)
    with pytest.raises(ValueError, match="grant scope"):
        commcal.run(home, live_mode=True)
    _grant(home)
    request, sent = _fake_provider()
    monkeypatch.setattr(live, "request", request)
    r = commcal.run(home, live_mode=True)
    assert len(sent) == 25 and r["calls_dispatched"] == 25
    assert r["usage_totals"]["total_tokens"] == 25 * 1100
    assert all(u["outcome"] == "valid_receipt" for u in r["usage"])
    dump = json.dumps(rows(home, "live"))
    assert "test-key-123" not in dump and "org_test" not in dump


def test_live_provider_failure_halts_without_retry(frozen, monkeypatch):
    if _near_midnight():
        pytest.skip("too close to the UTC day boundary")
    _, home = frozen
    _live_env(monkeypatch)
    _grant(home)
    request, sent = _fake_provider(fail_at=3)
    monkeypatch.setattr(live, "request", request)
    with pytest.raises(RuntimeError, match="HTTP 500"):
        commcal.run(home, live_mode=True)
    assert len(sent) == 3
    log = rows(home, "live")
    assert [x["kind"] for x in log].count("dispatch") == 3 and log[-1]["kind"] == "halt"
    assert json.loads(log[-2]["data"])["outcome"] == "unavailable"
    led = store.connect(home / "live.sqlite")
    store.recover(led)
    assert led.execute("SELECT status FROM calls WHERE arm=? ORDER BY id DESC LIMIT 1", (commcal.KEY,)).fetchone()[0] == "uncertain"
    with pytest.raises(RuntimeError):
        commcal.run(home, live_mode=True)                          # one-shot: no resume
    assert len(sent) == 3


MALFORMED = [None, "", "x" * 5000, "not json " * 400, "\U0001F9EA" * 2000, json.dumps({"message": "y" * 3000}),
             json.dumps({"message": {k: "z" * 1000 for k in commcal.FIELDS}}),
             json.dumps({"message": {**{k: "z" * 1000 for k in commcal.FIELDS}, "extra": "w" * 1000}}),
             json.dumps({"message": {"finding": ["a"] * 900}}), json.dumps({"message": 12345}), json.dumps(["m"] * 2000),
             "[" * 100000, json.dumps({"message": "{finding}" * 500}), "e\u0301" * 1000, "\x00" * 3000]


@pytest.mark.parametrize("content", MALFORMED, ids=range(len(MALFORMED)))
@pytest.mark.parametrize("condition", ["natural", "structured"])
def test_malformed_sender_output_cannot_exceed_limit(frozen, content, condition):
    M = commcal.load()
    d = commcal.deliver(M, dict(finding="F4", condition=condition), content)
    assert d["characters"] == len(d["delivered"]) <= commcal.LIMIT


def test_malformed_senders_end_to_end_deliver_at_most_limit(frozen):
    _, home = frozen
    cycle = iter(MALFORMED * 2)

    def responder(M, call, request):
        if call["role"] == "sender":
            return next(cycle), 100, "length"
        return commcal.fixture(M, call, request)

    r = commcal.run(home, responder=responder, now_fn=lambda: MIDDAY)
    assert r["calls_dispatched"] == 25
    M = commcal.load()
    for x in rows(home):
        d = json.loads(x["data"])
        if x["kind"] == "dispatch" and d["call"]["role"] == "recipient" and d["call"]["condition"] != "oracle":
            user = d["request"]["messages"][1]["content"]
            header = M["prompts"]["recipient_handoff_header"] + "\n\n"
            message = user.split(header, 1)[1].rsplit("\n\nQuestions:\n\n", 1)[0]
            assert len(message) <= commcal.LIMIT


# ---- Operational amendment 001: 2,000,000 internal daily cap (materials and runner unchanged) ----
CAP2 = 2_000_000


def test_amendment_keeps_frozen_default_and_ceiling(frozen):
    import inspect
    assert inspect.signature(commcal.run).parameters["daily_cap"].default == 1_000_000
    with pytest.raises(ValueError, match="invalid daily cap"):
        commcal.run(frozen[1], daily_cap=live.MAX_DAILY + 1, now_fn=lambda: MIDDAY)


def test_amendment_mock_run_at_2m_cap(frozen):
    _, home = frozen
    r = commcal.run(home, daily_cap=CAP2, now_fn=lambda: MIDDAY)
    assert r["calls_dispatched"] == 25 and json.loads(rows(home)[0]["data"])["daily_cap"] == CAP2


def test_amendment_double_counting_still_blocks_near_2m(frozen):
    """Local charges today plus provider-reported usage plus the reservation must fit under the cap."""
    _, home = frozen
    led = store.connect(home / "mock.sqlite")
    led.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status) VALUES(?,?,?,?,?,?)",
                ("pilot2/swarm", 0, store.utc_day(MIDDAY), 1, CAP2 - 3000, "done"))
    led.close()
    with pytest.raises(RuntimeError, match="daily budget"):
        commcal.run(home, daily_cap=CAP2, now_fn=lambda: MIDDAY)


def _external(monkeypatch, value):
    monkeypatch.setattr(live, "monitor", lambda org, now, acknowledged=None: value)


def test_amendment_live_grant_must_name_2m_cap(frozen, monkeypatch):
    if _near_midnight():
        pytest.skip("too close to the UTC day boundary")
    _, home = frozen
    _live_env(monkeypatch)
    _grant(home)                                   # grant still says 1,000,000
    request, sent = _fake_provider()
    monkeypatch.setattr(live, "request", request)
    with pytest.raises(ValueError, match="authorization scope mismatch"):
        commcal.run(home, live_mode=True, daily_cap=CAP2)
    assert sent == []


def test_amendment_live_2m_admits_with_current_usage_and_blocks_near_cap(frozen, monkeypatch):
    if _near_midnight():
        pytest.skip("too close to the UTC day boundary")
    _, home = frozen
    _live_env(monkeypatch)
    _external(monkeypatch, 1_995_000)              # 5,000 left: less than the first reservation (7,615)
    _grant(home, daily_cap=CAP2)
    request, sent = _fake_provider()
    monkeypatch.setattr(live, "request", request)
    with pytest.raises(RuntimeError, match="daily budget"):
        commcal.run(home, live_mode=True, daily_cap=CAP2)
    assert sent == []
    home2 = home.parent / "home-cap2"
    _grant(home2, daily_cap=CAP2)
    _external(monkeypatch, 800_000)                # about today's observed level
    r = commcal.run(home2, live_mode=True, daily_cap=CAP2)
    assert len(sent) == 25 and r["calls_dispatched"] == 25


def test_amendment_cost_acknowledgment_still_enforced(frozen, monkeypatch):
    if _near_midnight():
        pytest.skip("too close to the UTC day boundary")
    _, home = frozen
    _live_env(monkeypatch)

    def monitor(org, now, acknowledged=None):
        raise RuntimeError("swarm cost differs from authorized historical baseline")
    monkeypatch.setattr(live, "monitor", monitor)
    _grant(home, daily_cap=CAP2)
    request, sent = _fake_provider()
    monkeypatch.setattr(live, "request", request)
    with pytest.raises(RuntimeError, match="historical baseline"):
        commcal.run(home, live_mode=True, daily_cap=CAP2)
    assert sent == []
