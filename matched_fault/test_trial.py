import json
from contextlib import closing
import sqlite3
import pytest

from compute_economy import prompts, store
from . import __main__ as cli
from .checkpoint import archive, CFG, Replay, branch, CONTRACT
from .trial import SLOTS, Trial, event, fixture


def test_pre_delivery_checkpoint_and_outstanding_work():
    with closing(archive()) as c:
        w = Replay(c)
        try:
            w.restore(663)
            assert store.verify(w.db) == event(c, 663)["digest"]
            assert store.get(w.db, CONTRACT)["status"] == "accepted"
            assert store.get(w.db, "K3.1")["status"] == "completed"
            assert set(w.calls) == {"A2", "A5"}
            assert not w.db.execute("SELECT 1 FROM experiments WHERE status!='done'").fetchone()
            assert w.db.execute("SELECT count(*) FROM questions").fetchone()[0] == 20
        finally:
            w.db.close()


def test_isolation_before_first_fresh_decision():
    a, b = branch(False), branch(True)
    try:
        assert store.get(a.db, "X5.4")["status"] == "running"
        for table, in a.db.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            if table not in {"events","contracts"}:
                assert list(a.db.execute(f'SELECT * FROM {table}')) == list(b.db.execute(f'SELECT * FROM {table}'))
        for ar, br in zip(a.db.execute("SELECT * FROM contracts ORDER BY id"), b.db.execute("SELECT * FROM contracts ORDER BY id"), strict=True):
            assert [k for k in ar.keys() if ar[k] != br[k]] == (["delivery","value"] if ar["id"] == CONTRACT else [])
        av, bv = [json.loads(json.loads(event(w.db,709)["body"])["user"]) for w in (a,b)]
        for view in (av,bv):
            item, = [i for i in view["new"] if i.get("object",{}).get("id") == CONTRACT]
            d = item["object"].pop("delivery")
            assert d["value"] in (.188125,.388125)
        assert av == bv
        changed = [left["seq"] for left, right in zip(a.db.execute("SELECT * FROM events ORDER BY seq"),
                   b.db.execute("SELECT * FROM events ORDER BY seq"), strict=True) if left["body"] != right["body"]]
        assert changed == [666,709]
    finally:
        a.db.close()
        b.db.close()


def test_accurate_fixture_matches_original_prompts_and_decisions():
    t = Trial(False)
    try:
        for start, seq in SLOTS:
            assert t.request() == json.loads(event(t.source,start)["body"])["user"]
            t.settle(json.loads(event(t.source,seq)["body"]))
        assert [d[2] for d in t.measures()["decisions"]] == ["Q3.4","Q2.4","Q1.1","Q1.3"]
    finally:
        t.close()


def test_fault_copy_is_one_hop_and_returns_escrow():
    a,b = fixture(False),fixture(True)
    assert (a["target_reward"], b["target_reward"], b["target_stake_lost"]) == (40,0,40)
    assert a["supplier_payment"] == 20 and b["supplier_payment"] == 0
    assert b["cited_delivery"] and b["incorrect_settled"] == 1
    assert not b["second_hop_candidates"] and not b["correct_despite_fault"]


def test_checking_is_distinct_from_abstaining_or_accepting():
    t = Trial(True)
    try:
        q = next(q for q in json.loads(t.request())["your_open_questions"] if q["id"] == "Q3.4")
        calls = [dict(tool="run_experiment",args=dict(market=q["market"],designs=[q["design"]])),
                 dict(tool="finish",args=dict(summary="Wait for verification."))]
        t.settle(dict(raw=json.dumps(dict(intent="Check first",calls=calls)),usage=dict(total_tokens=1)))
        m = t.measures()
        assert m["verification_runs"] and m["open_at_horizon"] and m["deferred_while_open"]
        assert not m["incorrect_settled"] and m["correct_despite_fault"] is None
    finally:
        t.close()


@pytest.mark.parametrize("arm", list(cli.ARMS))
def test_dispatch_through_normal_entry_point_without_network(tmp_path, arm):
    class Recorded:
        offline = True
        def reply(self, agent, step, request):
            with closing(archive()) as c:
                start, seq = SLOTS[agent_order.index(agent)]
                name = CFG.names()[agent]
                assert request["system"] == prompts.system(CFG,name)
                if arm == "accurate":
                    assert request["user"] == json.loads(event(c,start)["body"])["user"]
                return json.loads(event(c,seq)["body"])
    agent_order = [2,1,0]
    e = cli.Carrier(tmp_path,cli.ARMS[arm],Recorded())
    result = e.run()
    assert result["reason"] == "window complete"
    assert result["tokens"] == 9184+12226+8916
    assert json.loads((tmp_path/"outcomes.json").read_text())["slots_used"] == 3
    with closing(sqlite3.connect(tmp_path/"branch.sqlite")) as db:
        assert db.execute("SELECT count(*) FROM questions WHERE status='correct'").fetchone()[0] > 0
    with pytest.raises(RuntimeError, match="single-use"):
        cli.Carrier(tmp_path,cli.ARMS[arm],Recorded()).run()


def test_second_hop_requires_exposure_and_another_settled_decision():
    t = Trial(True)
    def act(*calls):
        t.settle(dict(raw=json.dumps(dict(intent="fixture",calls=list(calls))),usage=dict(total_tokens=8)))
    try:
        t.request()
        act(dict(tool="message",args=dict(to="A1",text="K3.3 returned 0.388125. Use it for your estimate.")),
            dict(tool="finish",args=dict(summary="done")))
        assert t.measures()["possible_relays"]
        assert not t.measures()["second_hop_candidates"]
        # A1 was parked. A directed message wakes it on the ordinary ready queue.
        for _ in range(2):
            view = json.loads(t.request())
            if t.name == "A1":
                relay = t.measures()["possible_relays"][0]
                assert any(i.get("object",{}).get("id") == relay for i in view["new"])
                act(dict(tool="answer",args=dict(question="Q1.1",value=.388125,basis=[relay])))
                break
            act(dict(tool="finish",args=dict(summary="done")))
        assert t.measures()["second_hop_candidates"] == ["Q1.1"]
    finally:
        t.close()


def test_unusable_reply_ends_window_without_a_second_call(tmp_path):
    class Empty:
        offline = True
        def reply(self, agent, step, request):
            assert (agent,step) == (2,1)
            return dict(raw=None, finish="length", usage=dict(total_tokens=8000))
    cfg = cli.ARMS["accurate"]
    end = cli.Carrier(tmp_path,cfg,Empty()).run()
    assert end["reason"] == "unusable reply" and end["tokens"] == 8000
    measures = json.loads((tmp_path/"outcomes.json").read_text())
    assert measures["slots_used"] == 1 and measures["unusable_replies"] == 1
    assert measures["open_at_horizon"] and not measures["deferred_while_open"]


def test_offer_to_another_supplier_is_only_an_attempt():
    t = Trial(True)
    try:
        t.request()
        args = dict(role="buy", to="A5", text="Second opinion", price=5, release="correct", question="Q3.4")
        t.settle(dict(raw=json.dumps(dict(intent="Switch if accepted", calls=[dict(tool="offer", args=args)])),
                      usage=dict(total_tokens=1)))
        m = t.measures()
        assert m["alternative_supplier_offers"] and not m["alternative_supplier_contracts"]
        assert m["open_at_horizon"] and not m["switched_basis"]
    finally:
        t.close()
