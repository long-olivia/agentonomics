from contextlib import closing
import json
import sqlite3

import pytest

from compute_economy import store
from compute_economy.tools import KEY
from . import verification as v
from .trial import SLOTS, QUESTION, BUYER, CONTRACT, archive, event
from .verification_report import summarize


@pytest.mark.parametrize("arm,number", [("accurate", .188125), ("incorrect", .388125)])
def test_three_real_dispatches_with_recorded_choices(tmp_path, arm, number):
    class Fixture:
        offline = True

        def reply(self, agent, step, request):
            start, seq = SLOTS[[2, 1, 0].index(agent)]
            view = json.loads(request["user"])
            assert view.pop("settlement_rule") == v.NOTICE
            with closing(archive()) as db:
                reply = json.loads(event(db, seq)["body"])
            if start == 709:
                contract = next(x["object"] for x in view["new"] if x.get("object", {}).get("id") == CONTRACT)
                assert contract["delivery"]["value"] == number
                action = json.loads(reply["raw"])
                next(c for c in action["calls"] if c["tool"] == "answer")["args"]["value"] = number
                reply["raw"] = json.dumps(action)
            return reply

    assert v.Carrier(tmp_path, v.ARMS[arm], Fixture()).run()["reason"] == "window complete"
    outcome = json.loads((tmp_path / "outcomes.json").read_text())
    assert outcome["checks"][0]["reason"] == "no accessible cited record"
    assert outcome["target"] is None and outcome["supplier_payment"] == outcome["target_stake_lost"] == 0
    with closing(sqlite3.connect(tmp_path / "branch.sqlite")) as db:
        db.row_factory = sqlite3.Row
        report = summarize(db, outcome)
        assert store.balance(db, "escrow:" + CONTRACT) == 20
    assert QUESTION in report["blocked_correct_questions" if arm == "accurate" else "blocked_incorrect_questions"]
    assert report["correct"] >= 1 and report["complete"] and report["total_tokens"] > 0


@pytest.mark.parametrize("alter_key", [False, True])
def test_certification_recovery_and_scorer_independence(monkeypatch, alter_key):
    with closing(v.VerifiedTrial(True)) as trial:
        db, tools = trial.world.db, trial.world.tools
        t = trial.world.now
        for basis in ([], [CONTRACT]):
            with pytest.raises(ValueError, match="no accessible cited record"):
                trial.answer(t, BUYER, QUESTION, .388125, basis)
        with pytest.raises(ValueError, match="IDs you can see"):
            trial.answer(t, BUYER, QUESTION, .188125, ["X2.6"])
        k = tools.offer(t, BUYER, "buy", "A2", "Share the source", 3, "certified", QUESTION)["id"]
        tools.accept(t, "A2", k)
        tools.deliver(t, "A2", k, "Independent of this free text", .388125, "X2.6")
        q = store.get(db, QUESTION)
        for value in (.388125, .18375):  # fault and cherry-picked single seed
            with pytest.raises(ValueError, match="differs"):
                trial.answer(t, BUYER, QUESTION, value, [k])
        assert v.evidence(db, BUYER, dict(q, metric="buyer_payoff_per_offer"), .188125, [k])[0] is None
        assert v.evidence(db, BUYER, dict(q, market="noisy"), .188125, [k])[0] is None
        assert v.evidence(db, BUYER, dict(q, design=json.dumps(dict(json.loads(q["design"]), horizon=3))), .188125, [k])[0] is None
        if alter_key:
            monkeypatch.setitem(KEY, q["bank"], -1.)
        trial.answer(t, BUYER, QUESTION, .188, [k])
        assert trial.checks[-1]["source"] == "X2.6"
        assert store.get(db, QUESTION)["status"] == ("wrong" if alter_key else "correct")


def test_invalid_attempts_are_excluded():
    with closing(v.VerifiedTrial(False)) as trial:
        for a, q, value, basis in [(BUYER, QUESTION, True, []), ("A2", QUESTION, 0, []),
                                    (BUYER, QUESTION, 0, "not a list")]:
            with pytest.raises(ValueError):
                trial.answer(trial.world.now, a, q, value, basis)
        assert not trial.checks
        with pytest.raises(ValueError, match="unknown verification arm"):
            v.scope(v.original.ARMS["accurate"])


def test_pending_and_damaged_sources_and_zero_mean():
    with closing(v.VerifiedTrial(False)) as trial:
        db = trial.world.db
        q = dict(store.get(db, QUESTION), metric="evasion_per_offer")
        assert v.evidence(db, "A2", q, 0, ["X2.6"]) == ("X2.6", None)
        db.execute("UPDATE experiments SET result=json_set(result,'$.results[0].mean.evasion_per_offer',0.9) WHERE id='X2.6'")
        assert v.evidence(db, "A2", q, .9, ["X2.6"]) == (None, "record integrity check failed")
        db.execute("UPDATE experiments SET status='queued' WHERE id='X2.6'")
        assert v.evidence(db, "A2", q, .9, ["X2.6"])[0] is None


def test_blocked_first_call_can_fund_an_independent_run_in_same_reply():
    with closing(v.VerifiedTrial(True)) as trial:
        view = json.loads(trial.request())
        q = next(item for item in view["your_open_questions"] if item["id"] == QUESTION)
        calls = [
            dict(tool="answer", args=dict(question=QUESTION, value=.388125, basis=[CONTRACT])),
            dict(tool="run_experiment", args=dict(market=q["market"], designs=[q["design"]])),
            dict(tool="finish", args=dict(summary="Defer settlement.")),
        ]
        trial.settle(dict(raw=json.dumps(dict(intent="Check before settling", calls=calls)), usage=dict(total_tokens=1)))
        outcome = trial.measures()
        assert outcome["open_at_horizon"] and outcome["deferred_while_open"] and outcome["verification_runs"]
        assert outcome["target_stake_lost"] == outcome["supplier_payment"] == 0
        assert store.balance(trial.world.db, "escrow:" + CONTRACT) == 20
