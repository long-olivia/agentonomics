"""The final pilot on the frozen live path: fake provider, scratch ledger, fake clock. Nothing here can reach the network."""
import json
import sqlite3
import time
from decimal import Decimal

import pytest

from continuous_swarm import models
from continuous_swarm.models import key
from knowledge_economy import live as economy, scripted, world
from knowledge_economy.__main__ import STUDIES
from knowledge_economy.test_boundary import FLAGS, LIVE, env  # noqa: F401
from knowledge_pilot import pilot, readout, v2
from knowledge_pilot.test_v2 import Provider
from research_swarm import store

CFG, busy = pilot.CFG, scripted.backend("narrow").script


def go(env, p, grant=True, reconciled=True):
    init = v2.Engine.__init__
    env.monkeypatch.setattr(LIVE.cs, "REFRESH", 0)
    env.monkeypatch.setattr(v2, "allowed", lambda cfg: None)
    if reconciled:
        env.monkeypatch.setattr(pilot, "reconcile", lambda *a, **k: None)
    if not getattr(init, "fake", False):
        def fake(self, *a, **k):
            init(self, *a, **{**k, "runner": scripted.lab})
        fake.fake = True
        env.monkeypatch.setattr(v2.Engine, "__init__", fake)
    if grant:
        env.clock[0] += 1
        pilot.grant(["--approved-version", pilot.version(), "--approved-config", CFG.digest(), *FLAGS], home=env.home, now=time.time())
        env.clock[0] += 1
    env.monkeypatch.setattr(LIVE.live, "request", p)
    env.monkeypatch.setattr(models, "request", lambda path, key, org, project=None, body=None, timeout=30: p(path, key, org, project, body))
    return pilot.run(env.home, env.out, clock=time.time)


def test_only_the_reply_size_wait_name_and_budget_differ_from_the_frozen_pilot():
    a, b = STUDIES["pilot"].public(), CFG.public()
    assert {k: b[k] for k in b if a[k] != b[k]} == dict(study="cswarm-knowledge-pilot-2", budget=1_600_000, output_tokens=25_000, timeout=600)


def test_it_finishes_over_free_days_and_meets_the_criteria(env):
    p, most = Provider(busy, cut={4, 20, 33}, wrote=11_000), 0
    for _ in range(3):
        r = go(env, p)
        most = max(most, p.used)
        if r["reason"] == "the planned days are over":
            break
        env.clock[0] += 86400
        p.used = 0
    assert r["reason"] == "the planned days are over" and len(p.bodies) == 60 and most <= economy.DAY
    assert {(b["max_completion_tokens"], b["reasoning_effort"]) for b in p.bodies} == {(25_000, "high")}
    c = pilot.read(env.out)["criteria"]
    assert len(c["checks"]) == 6 and c["checks"]["3. at most 5% of replies lost or unusable"]["ok"] and "6. at most 1,600,000 tokens" in c["checks"]


def test_the_fourth_bad_reply_ends_it_for_good(env):
    p = Provider(lambda *a: [], cut={1, 2}, lose={7, 11})
    assert go(env, p)["reason"].startswith("early stop: 4") and len(p.bodies) == 15
    held = LIVE.rows(env, "SELECT reserved,charged FROM calls WHERE arm=? AND status='uncertain'", key(CFG))
    assert len(held) == 2 and all(r == c for r, c in held)
    assert go(env, p)["reason"].startswith("early stop") and len(p.bodies) == 15


def test_any_charge_halts_it(env):
    p = Provider()

    def script(me, k, v):
        p.cost = "0.01"
        return []
    p.script = script
    with pytest.raises(RuntimeError, match="historical baseline"):
        go(env, p)
    assert len(p.bodies) == 5


def test_nothing_is_sent_if_billing_is_not_reconciled_or_the_smoke_test_did_not_pass(env, monkeypatch, tmp_path):
    p, allowed = Provider(), v2.allowed

    def no(*a, **k):
        raise RuntimeError("still arriving")
    monkeypatch.setattr(pilot, "reconcile", no)
    with pytest.raises(RuntimeError, match="still arriving"):
        go(env, p, reconciled=False)
    monkeypatch.setattr(v2, "allowed", allowed)
    monkeypatch.setattr(v2, "RUNS", tmp_path / "none")
    for act in (lambda: pilot.run(env.home, env.out), lambda: pilot.grant(["--approved-version", pilot.version(), "--approved-config", CFG.digest(), *FLAGS], home=env.home)):
        with pytest.raises(SystemExit, match="has not passed"):
            act()
    assert not p.bodies


# ---------- reconciliation ----------
@pytest.fixture
def books(tmp_path, monkeypatch):
    """The trade run and one paid run of $1.50 + $0.25 on December 27."""
    db = store.connect(tmp_path / "live.sqlite")
    with store.transaction(db):
        for arm, n in (("continuous-large/cswarm-econ-trade-gpt54-1/swarm", 1_084_952), ("continuous-large/cswarm-x/swarm", 200_000), ("continuous/cswarm-mini/swarm", 5_000)):
            db.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status,seen,cursor) VALUES(?,0,'2026-12-27',?,?,'done','[]',0)", (arm, n, n))
    db.close()
    (tmp_path / "runs/cswarm-x").mkdir(parents=True)
    r = sqlite3.connect(tmp_path / "runs/cswarm-x/receipts.sqlite")
    r.execute("CREATE TABLE receipts(n,agent,turn,stage,ts,body)")
    r.execute("INSERT INTO receipts VALUES(1,0,1,'returned',0,?)", (json.dumps(dict(response=dict(usage=dict(prompt_tokens=100_000, completion_tokens=100_000, total_tokens=200_000)))),))
    r.commit()
    r.close()
    monkeypatch.setattr(pilot, "RECEIPTS", [tmp_path / "runs"])
    for k in ("OPENAI_ORG_ID", "OPENAI_PROJECT_ID", "OPENAI_ADMIN_KEY"):
        monkeypatch.setenv(k, "proj_mine")
    good = 1_289_952

    def go(costs, tokens=good, days=2):
        def request(path, key, org):
            n, cost = (days, True) if "/costs?" in path else (1, False)
            assert f"limit={n}" in path and f"start_time={pilot.START}" in path
            rows = lambda i: [dict(amount=dict(value=costs[i], currency="usd"), project_id="proj_mine"), dict(amount=dict(value="9", currency="usd"), project_id="proj_other")] if cost else [dict(input_tokens=tokens, output_tokens=0)]
            return dict(has_more=False, data=[dict(start_time=pilot.START + 86400 * i, results=rows(i)) for i in range(n)])
        monkeypatch.setattr(pilot.provider, "request", request)
        pilot.reconcile(tmp_path, lambda: pilot.START + 86400 * (days - 1) + 60, lambda s: None)
    return go


def test_the_day_constant_is_december_27():
    assert time.strftime("%Y-%m-%d %H:%M", time.gmtime(pilot.START)) == "2026-12-27 00:00"


def test_reconciliation_accepts_only_a_fully_reported_and_explained_day(books):
    books(["2.30", "0"])                                                            # 0.552 + 0.25 + 1.50
    for costs, tokens, why in ((["1.0", "0"], 1_289_952, "still arriving"), (["2.30", "0"], 1_289_000, "still arriving"), (["3.0", "0"], 1_289_952, "more than"),
                               (["2.30", "0"], 1_290_000, "more than"), (["2.30", "0.0001"], 1_289_952, "after December 27")):
        with pytest.raises(RuntimeError, match=why):
            books(costs, tokens)


def test_reconciliation_still_sees_december_27_days_later(books):
    books(["2.30", "0", "0", "0"], days=4)
    with pytest.raises(RuntimeError, match="after December 27"):
        books(["2.30", "0.01", "0", "0"], days=4)


def test_receipts_that_disagree_with_the_ledger_are_refused(books, monkeypatch):
    with pytest.raises(RuntimeError, match="do not add up"):
        pilot.priced("cswarm-x", 199_999)
    with pytest.raises(RuntimeError, match="no receipts"):
        pilot.priced("cswarm-unknown", 1)


def test_the_criterion_uses_the_budget(monkeypatch):
    old = dict(usable=False, checks={"1. x": dict(ok=True, value=0), "6. at most 900,000 tokens": dict(ok=False, value=1_100_000)})
    monkeypatch.setattr(readout, "criteria", lambda rec, days: json.loads(json.dumps(old)))
    assert pilot.criteria(None, 4)["usable"]
