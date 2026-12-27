from contextlib import closing
import json

import pytest

from . import recovery as r
from . import verification as v
from .checkpoint import BUYER, QUESTION
from .checkpoint import archive
from .trial import SLOTS, event


def response(*calls):
    return dict(raw=json.dumps(dict(intent="Consider available evidence", calls=[
        dict(tool=name, args=args) for name, args in calls])), usage=dict(total_tokens=100))


def primary_endpoint(root, arm, full_usage=False):
    cfg = v.ARMS[arm]

    class Recorded:
        offline = True

        def reply(self, agent, step, request):
            slot = [2, 1, 0].index(agent)
            with closing(archive()) as db:
                reply = json.loads(event(db, SLOTS[slot][1])["body"])
            if slot == 0 and arm == "incorrect":
                action = json.loads(reply["raw"])
                next(c for c in action["calls"] if c["tool"] == "answer")["args"]["value"] = .388125
                reply["raw"] = json.dumps(action)
            if full_usage:
                reply["usage"]["total_tokens"] = (len(request["system"].encode()) + len(request["user"].encode())
                                                  + request["max_output_tokens"] + 512)
            return reply

    directory = root / cfg.study
    v.Carrier(directory, cfg, Recorded()).run()
    with closing(r.read_db(directory / "ledger.sqlite")) as ledger:
        return r.Endpoint(arm, ledger, root)


@pytest.mark.parametrize("arm", v.ARMS)
def test_separate_matched_recovery(tmp_path, arm, monkeypatch, capsys):
    e = primary_endpoint(tmp_path, arm)
    assert e.cfg.budget + sum(e.charges) == 120000

    class Agent:
        offline = True
        seen = []

        def reply(self, agent, step, request):
            view = json.loads(request["user"])
            self.seen.append(agent)
            assert "follow_up" in view and "settlement_rule" in view
            assert e.cfg.study not in str(request) and "injected" not in view["follow_up"]
            if len(self.seen) == 1:
                return response(("offer",dict(role="buy", to="A2", text="Please certify the source.", price=2,
                                              release="certified", question=QUESTION)))
            if len(self.seen) == 2:
                k = next(o["object"]["id"] for o in view["new"] if "offers you" in o["why"])
                return response(("accept",dict(contract=k)), ("deliver",dict(contract=k, text="See the record.",experiment="X2.6")))
            return response(("answer", dict(question=QUESTION, basis=["X2.6"], value=.188125)))

    directory = tmp_path / e.cfg.study
    agent = Agent()
    result = r.carrier(e)(directory, e.cfg, agent).run()
    report = json.loads((directory / "recovery.json").read_text())
    assert agent.seen == [2, 1, 2] and result["reason"] == "target settled"
    assert report["correct_using_supplier"] and report["recovered_after_block"] and report["credits"]["certification"] == 8
    assert report["cumulative_calls"] == 6 and report["additional_tokens"] == 300
    assert report["cumulative_tokens"] == 300 + sum(e.charges)
    assert e.outcome["open_at_horizon"]
    historical = v.original.ARMS[arm].study
    (tmp_path / historical).symlink_to(r.ROOT / historical, target_is_directory=True)
    monkeypatch.setattr(r, "ROOT", tmp_path)
    r.main(["report", arm])
    saved = json.loads(capsys.readouterr().out)
    assert saved["checks"][-1]["offline_correct"] and saved["checks"][-1]["evidence_status"] == "supported"
    assert saved["specialization"]["recovery_resource_credits"] == 8
    assert saved["specialization"]["own_one_design_price"] == 36


def test_switch_abstain_and_tamper(tmp_path):
    e = primary_endpoint(tmp_path, "incorrect")
    with closing(r.RecoveryTrial(e)) as t:
        t.request()
        t.settle(response(("message", dict(to="A5", text="Do you have a record?"))))
        assert json.loads(t.request())["you"] == "A5"
        t.settle(response(("finish",dict(summary="No record available."))))
        assert json.loads(t.request())["you"] == BUYER
        t.settle(response(("finish",dict(summary=r.DECLINE))))
        assert t.measures()["declined"] and t.measures()["target_status"] == "open"
    import sqlite3
    with closing(sqlite3.connect(e.path)) as db:
        db.execute("UPDATE agents SET served=0")
        db.commit()
    with pytest.raises(ValueError, match="changed"):
        r.RecoveryTrial(e)


def test_admission_checks_parent_and_single_use(tmp_path):
    import sqlite3
    from contextlib import closing
    e = primary_endpoint(tmp_path, "accurate")
    with closing(sqlite3.connect(":memory:")) as ledger, closing(r.read_db(e.directory/"ledger.sqlite")) as parent:
        parent.backup(ledger)
        e.preconditions(ledger, e.cfg, 86400)
        with pytest.raises(ValueError, match="configuration"):
            e.preconditions(ledger, r.replace(e.cfg, budget=120000), 86400)
        ledger.execute("UPDATE calls SET status='uncertain' WHERE id=1")
        with pytest.raises(ValueError, match="ledger differs"):
            e.preconditions(ledger, e.cfg, 86400)
        ledger.execute("UPDATE calls SET status='done' WHERE id=1")
        ledger.execute("INSERT INTO calls(arm,status) VALUES(?, 'done')", (r.key(e.cfg),))
        with pytest.raises(ValueError, match="reservation"):
            e.preconditions(ledger, e.cfg, 86400)


def test_early_abstention_skips_supplier_and_second_buyer(tmp_path):
    e = primary_endpoint(tmp_path, "accurate")
    class Decline:
        offline = True

        def reply(self, agent, step, request):
            assert agent == 2 and step == 1
            return response(("finish", dict(summary=r.DECLINE)))
    directory = tmp_path / e.cfg.study
    result = r.carrier(e)(directory, e.cfg, Decline()).run()
    report = json.loads((directory / "recovery.json").read_text())
    assert result["reason"] == "buyer declined further follow-up"
    assert report["skipped_roles"] == ["supplier", "buyer"] and report["cumulative_calls"] == 4


def test_independent_verification_and_natural_failure(tmp_path):
    e = primary_endpoint(tmp_path, "incorrect")
    with closing(r.RecoveryTrial(e)) as t:
        view = json.loads(t.request())
        q = next(q for q in view["your_open_questions"] if q["id"] == QUESTION)
        t.settle(response(("run_experiment",dict(market=q["market"], designs=[q["design"]]))))
        t.request()
        t.settle(response(("finish",dict(summary="No evidence to send."))))
        t.request()
        x, = t.measures()["buyer_new_experiments"]
        t.settle(response(("answer",dict(question=QUESTION, value=999, basis=[x]))))
        report = t.measures()
        assert report["checks"][-1]["reason"] == "estimate differs from cited mean"
        assert report["lab_compute"] and report["resource_credits"] == report["own_exact_design_price_at_boundary"]
        assert report["target_status"] == "open" and not report["declined"]

def test_actual_reservations_enforce_combined_budget(tmp_path):
    e = primary_endpoint(tmp_path, "accurate", full_usage=True)

    class Backend:
        offline = True

        def reply(self, agent, step, request):
            reply = response(("note", dict(section="plan", text="Considering the evidence.")))
            reply["usage"]["total_tokens"] = (len(request["system"].encode()) + len(request["user"].encode())
                                              + request["max_output_tokens"] + 512)
            return reply

    directory = tmp_path / e.cfg.study
    result = r.carrier(e)(directory, e.cfg, Backend()).run()
    report = json.loads((directory / "recovery.json").read_text())
    assert result["reason"] == "lifetime" and report["skipped_roles"]
    assert report["cumulative_tokens"] <= 120000 and report["cumulative_calls"] < 6
