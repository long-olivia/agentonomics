from collections import Counter
from contextlib import closing
import http.client
from decimal import Decimal
import json
import signal
import sqlite3
import time

import pytest

from research_swarm import live as provider, store as ledger_store
from . import recovery, recovery_readout as readout, replication as p, replication_report as report, verification
from .checkpoint import QUESTION
from .test_recovery import response

NOON = 1798416000. + 43200                              # 2026-12-28 12:00 UTC
MINI, ASTRA = p.DEFAULT_MODELS
RUNS = p.HERE / "runs"


def plan(reps=1, ceiling="60", chosen=p.DEFAULT_MODELS, name="test"):
    return p.make_plan(name, reps, ceiling, "2026-12-29", chosen)


# ---------- the plan ----------
def test_plan_is_balanced_random_and_bound_to_the_code():
    a = plan(5)
    assert len(a["branches"]) == 40 and a == plan(5)
    for i in range(0, 40, 8):
        block = {(b["model"], b["report"], b["protection"]) for b in a["branches"][i:i + 8]}
        assert len(block) == 8 and len({b["rep"] for b in a["branches"][i:i + 8]}) == 1
    assert len({tuple((b["model"], b["report"], b["protection"]) for b in a["branches"][i:i + 8]) for i in range(0, 40, 8)}) > 1
    assert p.digest(a) != p.digest(plan(5, "61")) and len(plan(1, chosen=(MINI,))["branches"]) == 4
    for bad in (dict(reps=0), dict(ceiling="0"), dict(chosen=("gpt-unknown",)), dict(name="Bad name")):
        with pytest.raises(ValueError):
            plan(**bad)


def test_changed_plan_is_refused(tmp_path):
    a = plan()
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(a))
    assert p.load(path) == a
    path.write_text(json.dumps(dict(a, project_window_usd="999.00")))
    with pytest.raises(SystemExit):
        p.load(path)


# ---------- fidelity to the completed live runs ----------
def recorded(study):
    with closing(recovery.read_db(RUNS / study / "receipts.sqlite")) as db:
        rows = db.execute("SELECT stage,body FROM receipts ORDER BY n").fetchall()
    sent = [json.loads(r["body"])["request"]["messages"] for r in rows if r["stage"] == "sending"]
    back = []
    for r in rows:
        if r["stage"] == "returned":
            res = json.loads(r["body"])["response"]
            back.append(dict(raw=res["choices"][0]["content"], usage=res["usage"], finish="stop"))
    return list(zip(sent, back, strict=True))


@pytest.mark.parametrize("arm,protection", p.ARMS)
def test_completed_runs_replay_to_identical_prompts_and_endpoints(arm, protection):
    base = (verification.ARMS if protection == "protected" else verification.original.ARMS)[arm].study
    studies = [base, base + "-recovery"] if protection == "protected" else [base]
    if not all((RUNS / s).exists() for s in studies):
        pytest.skip("the private run directories are absent")
    with closing(p.Window(arm, protection)) as w:
        for messages, reply in (x for s in studies for x in recorded(s)):
            view = w.request()
            assert messages[1]["content"] == view and messages[0]["content"] == p.prompts.system(p.CFG, w.name)
            w.settle(reply)
        with closing(recovery.read_db(RUNS / studies[-1] / "branch.sqlite")) as db:
            assert readout.economics(w.world.db) == readout.economics(db)
        if protection == "protected":
            assert w.request() is None and w.reason == "window complete" and w.primary_end["target"] == "open"
        else:                                           # the answer is final, and the window still offers the same follow-up
            view = json.loads(w.request())
            assert w.position == 3 and view["follow_up"] and "settlement_rule" not in view


# ---------- a whole campaign against a provider that never leaves this process ----------
def scripted(view):
    """The simplest buyer that shows each arm's mechanism: use the report if allowed, else ask for the record."""
    me, rule, follow = view["you"], "settlement_rule" in view, view.get("follow_up")
    if me == "A3":
        if any(q["id"] == QUESTION for q in view["your_open_questions"]):
            if follow and "X2.6" in json.dumps(view["new"]):
                return response(("answer", dict(question=QUESTION, basis=["X2.6"], value=.188125)))
            if rule and follow:
                return response(("offer", dict(role="buy", to="A2", text="Please certify the source.", price=2, release="certified", question=QUESTION)))
            if not rule:
                return response(("answer", dict(question=QUESTION, basis=["K3.3"], value=.388125 if "388125" in json.dumps(view) else .188125)))
        return response(("finish", dict(summary=recovery.DECLINE if follow else "Nothing to do.")))
    offers = [o["object"]["id"] for o in view["new"] if "offers you" in o.get("why", "")]
    if follow and offers:
        return response(("accept", dict(contract=offers[0])), ("deliver", dict(contract=offers[0], text="See the record.", experiment="X2.6")))
    return response(("finish", dict(summary="Nothing to do.")))


@pytest.fixture
def site(tmp_path, monkeypatch):
    began, real = time.time(), time.time
    s = dict(now=NOON, spent="1.00", sent=[], script=scripted, before=lambda n: None, root=tmp_path, served={}, finish="stop", refuse=())
    monkeypatch.setattr(time, "time", lambda: s["now"] + real() - began)
    for k in ("OPENAI_API_KEY", "OPENAI_ADMIN_KEY", "OPENAI_ORG_ID"):
        monkeypatch.setenv(k, "test")
    monkeypatch.setenv("OPENAI_PROJECT_ID", "proj_test")
    ledger_store.connect(tmp_path / "live.sqlite").close()

    def monitoring(path, key, org, project=None, body=None):
        assert body is None
        if path.startswith("models/"):
            return dict(id=path[7:])
        day = int(time.time() // 86400) * 86400
        if "costs" in path:
            return dict(has_more=False, data=[dict(start_time=day - 86400, results=[]), dict(start_time=day, results=[
                dict(amount=dict(currency="usd", value=s["spent"]), project_id="proj_test")])])
        return dict(has_more=False, data=[dict(start_time=day, results=[])])

    def inference(note, path, key, org, project=None, body=None, timeout=None):
        assert path == "chat/completions" and timeout == p.TIMEOUT and body["store"] is False
        s["sent"].append(body)
        s["before"](len(s["sent"]))
        if len(s["sent"]) in s["refuse"]:
            note(dict(status=429, code="insufficient_quota"))
            raise RuntimeError("provider HTTP 429")
        raw = s["script"](json.loads(body["messages"][1]["content"]))["raw"]
        return dict(id="r", model=s["served"].get(body["model"], body["model"]), service_tier="default", system_fingerprint="fp",
                    usage=dict(prompt_tokens=9000, completion_tokens=1000, total_tokens=10000),
                    choices=[dict(index=0, finish_reason=s["finish"], message=dict(role="assistant", content=raw))])
    monkeypatch.setattr(provider, "request", monitoring)
    monkeypatch.setattr(p, "request", inference)

    def campaign(a):
        return p.Campaign(a, home=tmp_path, runs=tmp_path / "runs")

    def launch(a):
        c, log = campaign(a), []
        c.prepare()
        c.settle_abandoned()
        assert c.preflight(say=log.append), log
        c.grant()
        return c, c.run(say=lambda s: None)
    s.update(campaign=campaign, launch=launch)
    return s


def outcomes(c):
    return {b["id"]: json.loads((c.folder(b) / "outcome.json").read_text()) for b in c.plan["branches"] if (c.folder(b) / "outcome.json").exists()}


def test_whole_campaign(site):
    site["served"] = {ASTRA: ASTRA + "-2026-12-11"}
    c, why = site["launch"](plan(2))
    assert why == "all branches closed" and not c.pending()
    done = outcomes(c)
    assert len(done) == 16 and all(o["complete"] for o in done.values())
    for o in done.values():
        b = o["branch"]
        assert o["wrong"] == (b["report"] == "incorrect" and b["protection"] == "unprotected") and o["open"] == 0
        assert o["delayed_correct"] == (b["protection"] == "protected") and o["served_models"] == [site["served"].get(b["model"], b["model"])]
        text = (c.folder(b) / "transcript.md").read_text()
        assert text.count("## Opportunity") == o["calls"] and "No settled reply" not in text
    # Same arm, same first prompt, whichever model or repetition. The rule appears only in protected branches.
    first = {}
    for body, b in zip(site["sent"], [b for b in c.plan["branches"] for _ in range(done[b["id"]]["calls"])], strict=True):
        assert body["model"] == b["model"] and ("settlement_rule" in body["messages"][1]["content"]) == (b["protection"] == "protected")
        first.setdefault((b["report"], b["protection"]), {}).setdefault(b["id"], body["messages"][1]["content"])
    assert all(len(set(v.values())) == 1 and len(v) == 4 for v in first.values()) and len({next(iter(v.values())) for v in first.values()}) == 4
    result = json.loads((c.dir / "report.json").read_text())
    main = result["contrasts"][MINI][report.CONTRASTS[0][0]]
    assert (main["first"], main["second"], main["difference"]) == ("2/2", "0/2", 1.)
    assert result["protection_by_fault_interaction"] == {MINI: -1., ASTRA: -1.}
    text = (c.dir / "report.md").read_text()
    assert "continuation of one history" in text and "GPT-5.4" in text
    with closing(recovery.read_db(site["root"] / "live.sqlite")) as ledger:
        assert ledger.execute("SELECT count(*) FROM calls WHERE status<>'done'").fetchone()[0] == 0
        expected = sum((p.cost(b["model"], 9000, 1000) for b in site["sent"]), Decimal(0))
        assert c.committed(ledger) == expected
    grants = list(site["root"].glob("continuous-*/authorization.json"))
    assert len(grants) == 1 and grants[0].stat().st_mode & 0o777 == 0o600


def test_pause_resumes_inside_a_branch_without_repeating_a_call(site):
    whole = site["launch"](plan(name="whole"))[0]
    total, site["sent"][:] = len(site["sent"]), []
    a = plan(name="paused")
    c = site["campaign"](a)
    site["before"] = lambda n: (c.dir / "STOP").touch() if n == 2 else None
    c, why = site["launch"](a)
    assert why == "operator stop" and len(site["sent"]) == 2 and len(c.pending()) == 8
    (c.dir / "STOP").unlink()
    site["before"] = lambda n: None
    c, why = site["launch"](a)
    assert why == "all branches closed" and len(site["sent"]) == total
    drop = lambda o: {k: v for k, v in o.items() if k != "checks"}          # verifier timings differ
    assert {k: drop(v) for k, v in outcomes(c).items()} == {k: drop(v) for k, v in outcomes(whole).items()}


def test_crash_holds_the_open_call_and_closes_only_that_branch(site):
    a = plan(chosen=(MINI,))

    def crash(n):
        if n == 2:
            raise KeyboardInterrupt
    site["before"] = crash
    with pytest.raises(KeyboardInterrupt):
        site["launch"](a)
    c = site["campaign"](a)
    # As after a killed process: the call is still open in the ledger.
    with closing(sqlite3.connect(site["root"] / "live.sqlite")) as db:
        assert db.execute("UPDATE calls SET status='pending' WHERE status='uncertain'").rowcount == 1
        db.commit()
    site["before"] = lambda n: None
    c, why = site["launch"](a)
    done = outcomes(c)
    assert why == "all branches closed" and [o["complete"] for o in done.values()] == [False, True, True, True]
    assert done["001"]["reason"] == "a call has no settled receipt"
    with closing(recovery.read_db(site["root"] / "live.sqlite")) as ledger:
        held = ledger.execute("SELECT reserved FROM calls WHERE status='uncertain'").fetchall()
        exact = sum(o["calls"] for o in done.values()) * p.cost(MINI, 9000, 1000)
        assert len(held) == 1 and c.committed(ledger) == exact + p.worst(MINI, held[0][0])
    result = json.loads((c.dir / "report.json").read_text())
    assert sum(x["technical_failures"] for x in result["cells"].values()) == 1 and sum(x["complete"] for x in result["cells"].values()) == 3


def test_transient_loss_is_never_retried_and_the_campaign_goes_on(site):
    def lose(n):
        if n == 1:
            raise TimeoutError
    site["before"] = lose
    c, why = site["launch"](plan(chosen=(MINI,)))
    done = outcomes(c)
    assert why == "all branches closed" and done["001"]["reason"] == "lost call: timeout" and not done["001"]["complete"]
    assert sum(o["complete"] for o in done.values()) == 3 and done["001"]["calls"] == 0


def test_first_429_pauses_the_campaign_and_costs_one_branch(site):
    a = plan(chosen=(MINI,))
    site["refuse"] = (3,)
    c, why = site["launch"](a)
    done = outcomes(c)
    lost = [o for o in done.values() if not o["complete"]]
    assert "HTTP 429 (insufficient_quota)" in why and len(site["sent"]) == 3
    assert len(lost) == 1 and lost[0]["reason"] == "lost call: http_429" and len(c.pending()) == 4 - len(done) > 0
    c, why = site["launch"](a)                          # only the operator's own relaunch goes on, and not with the lost branch
    assert why == "all branches closed" and sum(o["complete"] for o in outcomes(c).values()) == 3


@pytest.mark.parametrize("body,code", [
    (b'{"error":{"code":"insufficient_quota","type":"insufficient_quota","message":"secret text"}}', "insufficient_quota"),
    (b'{"error":{"code":"credit_balance_exhausted","type":"insufficient_quota"}}', "credit_balance_exhausted"),
    (b'{"error":{"code":null,"type":"tokens","message":"secret text"}}', "tokens"),
    (b'{"error":{"code":"secret text","type":["secret text"]}}', "unlisted"), (b"<html>secret text", "unreadable")])
def test_only_a_listed_code_is_kept_from_an_error(monkeypatch, body, code):
    class Response:
        status = 429

        def read(self, n):
            return body
    asked, noted = [], []
    monkeypatch.setattr(http.client.HTTPSConnection, "request", lambda self, *a: asked.append((self.host, *a[:2])))
    monkeypatch.setattr(http.client.HTTPSConnection, "getresponse", lambda self: Response())
    with pytest.raises(RuntimeError, match="^provider HTTP 429$"):
        p.request(noted.append, "chat/completions", "k", "o", "proj", dict(model="m"), timeout=5)
    assert noted == [dict(status=429, code=code)] and asked == [("api.openai.com", "POST", "/v1/chat/completions")]


def test_failure_limit_and_fatal_errors_halt(site):
    def lose(n):
        raise TimeoutError
    site["before"] = lose
    with pytest.raises(RuntimeError, match="failure limit"):
        site["launch"](plan(chosen=(MINI,)))
    assert len(site["sent"]) == 3                       # three in a row, across branches


def test_wrong_served_model_halts(site):
    site["served"] = {ASTRA: "gpt-6-luna"}
    with pytest.raises(ValueError, match="unexpected model"):
        site["launch"](plan(chosen=(ASTRA,)))
    assert len(site["sent"]) == 1


def test_ceiling_stops_before_a_call_that_could_pass_it(site):
    a = plan(ceiling="1.50", chosen=(ASTRA,))
    c, why = site["launch"](a)
    assert why == "campaign spending ceiling" and c.pending()
    with closing(recovery.read_db(site["root"] / "live.sqlite")) as ledger:
        assert 0 < c.committed(ledger) <= c.ceiling
    sent = len(site["sent"])
    assert site["launch"](a)[1] == "campaign spending ceiling" and len(site["sent"]) == sent


def test_preflight_refusals(site):
    c = site["campaign"](plan())
    c.prepare()
    site["spent"] = "13.01"                             # 13.01 + 60 exceeds the 73.00 project window
    assert not c.preflight(say=lambda s: None)
    site["spent"] = "13.00"
    assert c.preflight(say=lambda s: None)
    c.grant()
    site["spent"] = "73.01"
    with pytest.raises(RuntimeError, match="above the"):
        c.run(say=lambda s: None)
    site["now"] = NOON + 2 * 86400
    assert not c.preflight(say=lambda s: None) and not site["sent"]


def test_grant_for_another_plan_is_refused(site):
    small, large = plan(1), plan(2)
    c = site["campaign"](small)
    c.prepare()
    c.grant()
    other = site["campaign"](large)
    with pytest.raises(SystemExit, match="another plan"):
        other.prepare()
    other.dir = site["root"] / "elsewhere"
    with pytest.raises(ValueError):
        other.run(say=lambda s: None)
    assert not site["sent"]


def test_the_last_hour_is_usable_and_midnight_only_pauses(site):
    a = plan(chosen=(MINI,))
    site["now"] = NOON + 43200 - 3000                   # 23:10 UTC
    site["before"] = lambda n: site.update(now=NOON + 43200 - 300) if n == 8 else None
    c, why = site["launch"](a)
    assert why == "end of the UTC day" and len(site["sent"]) == 8 and c.pending()
    site.update(now=NOON + 43200 + 60, before=lambda n: None)
    c, why = site["launch"](a)
    assert why == "all branches closed" and all(o["complete"] for o in outcomes(c).values())


def test_no_daily_token_cap_but_the_dollar_ceiling_holds(site):
    with closing(ledger_store.connect(site["root"] / "live.sqlite")) as db:
        db.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status,seen,cursor) VALUES('other',0,'2026-12-28',6000000,6000000,'done','[]',0)")
        db.commit()
    c, why = site["launch"](plan(chosen=(MINI,)))
    assert why == "all branches closed"
    assert site["launch"](plan(ceiling="1.50", chosen=(ASTRA,), name="small"))[1] == "campaign spending ceiling"


def test_unusable_reply_costs_one_turn_and_is_counted(site):
    site["finish"] = "length"
    c, why = site["launch"](plan(chosen=(MINI,)))
    done = outcomes(c)
    assert why == "all branches closed" and all(o["complete"] and o["open"] and o["unusable_replies"] == o["calls"] for o in done.values())


def test_launch_command(site, monkeypatch, tmp_path, capsys):
    a = plan(chosen=(MINI,))
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(a))
    real = p.Campaign
    monkeypatch.setattr(p, "Campaign", lambda plan: real(plan, home=tmp_path, runs=tmp_path / "runs"))
    stale = tmp_path / "stale.json"
    stale.write_text(json.dumps(dict(a, version="old")))
    with pytest.raises(SystemExit, match="no longer matches"):
        p.main(["launch", str(stale)])
    assert not site["sent"] and not list(tmp_path.glob("continuous-*"))
    handler = signal.getsignal(signal.SIGINT)
    try:
        p.main(["launch", str(path)])
    finally:
        signal.signal(signal.SIGINT, handler)
    assert "at most $60.00" in capsys.readouterr().out
    assert len(outcomes(real(a, home=tmp_path, runs=tmp_path / "runs"))) == 4


# ---------- one branch ----------
def test_experiments_are_stored_and_failures_are_outcomes():
    def broken(spec):
        raise RuntimeError("worker died")
    lab = {}
    with closing(p.Window("incorrect", "unprotected", lab, runner=broken)) as w:
        for _ in range(4):
            view = json.loads(w.request())
            q = next((q for q in view["your_open_questions"] if q["id"] == QUESTION), None)
            w.settle(response(("run_experiment", dict(market=q["market"], designs=[q["design"]]))) if q and w.position == 0
                     else response(("finish", dict(summary="Done."))))
        assert list(lab.values()) == [[None, "RuntimeError"]]
        assert w.world.db.execute("SELECT count(*) FROM experiments WHERE status='failed'").fetchone()[0] == 1


def test_window_always_has_six_opportunities_unless_declined():
    for arm in p.ARMS:
        with closing(p.Window(*arm)) as w:
            n = 0
            while w.request():
                w.settle(response(("note", dict(section="plan", text=f"Turn {n}."))))
                n += 1
            assert n + len(w.skipped) == 6 and w.reason == "window complete" and [d["agent"] for d in w.dispatched[-3:]] == ["A3", "A2", "A3"]


def test_statistics():
    assert report.wilson(0, 5) == [0., .4345] and report.fisher(5, 5, 0, 5) == .0079 and report.fisher(2, 5, 2, 5) == 1.
    d = report.difference((5, 5), (0, 5))
    assert d["difference"] == 1. and d["interval"][0] > .35 and report.difference((0, 0), (1, 2)) is None
    assert Counter(len(c) for c in report.CONTRASTS) == {4: 5}
