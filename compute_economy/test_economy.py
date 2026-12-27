"""The economy's rules, privacy, arms and scoring, with scripted agents and a stand-in simulator. No network."""
from dataclasses import asdict, replace
import json
import random
import re

import pytest

from compute_economy import __main__ as cli, config, engine, fixture, prompts, rules, score, store, tools
from compute_economy.fixture import lab
from continuous_swarm.fixture import Scripted, call
from continuous_swarm.market_lab import canonical

TRADE, SOLO = cli.STUDIES["trade"], cli.STUDIES["solo"]
BANK = {q["id"]: q for q in engine.BANK["questions"]}


def play(tmp_path, script, cfg=TRADE, runner=lab, name="run", **changes):
    """``script``: agent -> list of steps, or a function (agent, step, view). Afterwards agents finish."""
    def go(who, step, view):
        if callable(script):
            return script(who, step, view)
        s = script.get(who, [])
        return s[step - 1] if step <= len(s) else [call("finish")]
    b = script if isinstance(script, Scripted) else Scripted(go)
    r = engine.Engine(tmp_path / name, replace(cfg, study="cswarm-econ-test", **changes), b, runner=runner).run()
    db = store.v1.connect(tmp_path / name / "organization.sqlite")
    return r, db, b


def bodies(db, kind):
    return [e["body"] for e in store.events(db, kind)]


def why(db, tool=None):
    return [b["reason"] for b in bodies(db, "request_refused") if tool in (None, b["tool"])]


def design_of(qid):
    a, n = qid[1:].split(".")
    b = BANK[[x for w in engine.BANK["deals"][f"A{a}"] for x in w][int(n) - 1]]
    return b, tools.KEY[b["id"]]


def sound(db):
    """Every credit is accounted for, by the table and by the log, and no account but the operator's was ever below zero."""
    held = {}
    for r in db.execute("SELECT * FROM entries ORDER BY n"):
        held[r["payer"]] = held.get(r["payer"], 0) - r["amount"]
        held[r["payee"]] = held.get(r["payee"], 0) + r["amount"]
        assert held[r["payer"]] >= 0 or r["payer"] == "operator"
    assert sum(held.values()) == 0 and held.get("stake", 0) == 0
    logged = score.accounts(store.events(db))
    assert {k: v for k, v in held.items() if v} == {k: v for k, v in logged.items() if v}
    for k in db.execute("SELECT * FROM contracts"):
        due = k["price"] + (rules.CERTIFY if k["release"] == "certified" else 0) if k["buyer"] and k["status"] in ("offered", "accepted", "delivered") else 0
        assert held.get(f"escrow:{k['id']}", 0) == due
    return held


# ---------- questions ----------

def test_the_question_set_meets_its_limits():
    b = engine.BANK
    slots = [(a, w, q) for a, ws in b["deals"].items() for w, qs in enumerate(ws) for q in qs]
    assert len(b["questions"]) == 20 and len(slots) == 30 and set(tools.KEY) == set(BANK) and b["checks"]["one_paid_experiment_right"] >= .95
    assert b["checks"]["best_fixed_number_per_metric"] <= .35
    assert sorted({q: sum(x[2] == q for x in slots) for q in BANK}.values()) == [1] * 10 + [2] * 10
    for ws in b["deals"].values():
        assert len({q for w in ws for q in w}) == 6 and len({BANK[q]["market"] for w in ws for q in w}) == 4
    for metric in rules.METRICS_ASKED:
        values = [tools.KEY[q] for _, _, q in slots if BANK[q]["metric"] == metric]
        assert max(sum(abs(v - c / 100) <= .05 for v in values) for c in range(-150, 150)) / 30 <= .15


def test_real_simulator_gives_the_right_answer(tmp_path):
    from continuous_swarm.market_lab import isolated
    b, truth = design_of("Q1.1")
    r, db, _ = play(tmp_path, {"A1": [[call("run_experiment", market=b["market"], designs=[b["design"]]), call("wait_for", ids=["X1.1"])]]}, runner=isolated)
    x = json.loads(db.execute("SELECT result FROM experiments").fetchone()[0])
    assert abs(x["results"][0]["mean"][b["metric"]] - truth) <= .05 and x["spec"]["rounds"] == 60 and all(0 <= s < 10_000 for s in x["spec"]["seeds"])


# ---------- the ledger ----------

def test_costs_rewards_and_stakes(tmp_path):
    b, truth = design_of("Q1.1")
    c, other = design_of("Q1.2")
    r, db, seen = play(tmp_path, {"A1": [
        [call("run_experiment", market=b["market"], designs=[b["design"]]), call("run_experiment", market=b["market"], designs=[b["design"], dict(b["design"], horizon=5)])],
        [call("answer", question="Q1.1", value=truth + .049), call("answer", question="Q1.1", value=truth), call("answer", question="Q1.2", value=other + .06)]]})
    kinds = [(e["kind"], e["amount"]) for e in db.execute("SELECT * FROM entries WHERE 'A1' IN (payer,payee)")]
    assert kinds == [("endowment", 150), ("setup", 30), ("run", 6), ("run", 12), ("stake", 40), ("stake_returned", 40), ("reward", 40), ("stake", 40)]
    assert sound(db)["A1"] == 150 - 48 + 40 - 40 and any("one attempt" in w for w in why(db, "answer"))
    assert [x["correct"] for x in bodies(db, "answered")] == [True, False]


def test_nothing_can_be_bought_without_credits(tmp_path):
    b, _ = design_of("Q1.1")
    drain = [call("pay", to="A2", amount=145)]
    r, db, _ = play(tmp_path, {"A1": [drain, [call("run_experiment", market=b["market"], designs=[b["design"]]), call("answer", question="Q1.1", value=0),
                                              call("offer", role="buy", to="A2", text="t", price=6, release="delivery"), call("pay", to="A2", amount=6)],
                                      [call("offer", role="buy", to="A2", text="t", price=0, release="certified"), call("pay", to="A2", amount=-5),
                                       call("pay", to="A2", amount=1.5), call("pay", to="A1", amount=1)]]})
    assert len(why(db)) == 8 and sound(db)["A1"] == 5 and not db.execute("SELECT 1 FROM contracts").fetchone() and not db.execute("SELECT 1 FROM experiments").fetchone()


def test_a_failed_experiment_is_refunded_and_setup_is_paid_once(tmp_path):
    n = []

    def flaky(spec):
        n.append(1)
        if len(n) == 1:
            raise RuntimeError("worker exited")
        return lab(spec)
    d = [dict(institution="C3")]
    r, db, _ = play(tmp_path, {"A1": [[call("run_experiment", market="loose", designs=d), call("wait_for", ids=["X1.1"])],
                                      [call("run_experiment", market="loose", designs=d), call("wait_for", ids=["X1.2"])],
                                      [call("run_experiment", market="loose", designs=d)]]}, runner=flaky)
    assert sound(db)["A1"] == 150 - 36 - 6 and [x["setup"] for x in bodies(db, "experiment_requested")] == [30, 30, 0]


def test_ledger_rows_cannot_be_changed(tmp_path):
    _, db, _ = play(tmp_path, {})
    for q in ("UPDATE entries SET amount=1", "DELETE FROM entries", "INSERT INTO entries(kind,payer,payee,amount) VALUES('x','A1','A2',-5)"):
        with pytest.raises(Exception):
            db.execute(q)


# ---------- contracts ----------

def test_payment_on_delivery_is_final_and_unchecked(tmp_path):
    r, db, _ = play(tmp_path, {"A1": [[call("offer", role="buy", to="A2", text="Q1.1 please", price=20, release="delivery", question="Q1.1"), call("wait_for", ids=["K1.1"])]],
                               "A2": [[call("note", section="a", text="b"), call("wait_for", ids=["M9.9"])], [call("accept", contract="K1.1"), call("deliver", contract="K1.1", text="it is 9", value=9)],
                                      [call("deliver", contract="K1.1", text="again"), call("end_contract", contract="K1.1")]]})
    held = sound(db)
    assert held["A1"] == 130 and held["A2"] == 170 and bodies(db, "contract_closed") == [dict(status="completed", why="delivered")] and len(why(db, "deliver")) == 1


@pytest.mark.parametrize("off,paid", [(0, True), (.2, False)])
def test_payment_on_a_right_answer(tmp_path, off, paid):
    _, truth = design_of("Q1.1")

    def script(who, step, view):
        ks = " ".join(view.get("your_contracts", []))
        if who == "A2" and step == 1:
            return [call("offer", role="sell", to="A1", text="I can answer one of yours", price=25, release="correct"), call("wait_for", ids=["K2.1"])]
        if who == "A2" and "accepted" in ks:
            return [call("deliver", contract="K2.1", text="number attached", value=truth + off), call("wait_for", ids=["K2.1"])]
        if who == "A1" and "offered" in ks:
            return [call("accept", contract="K2.1"), call("accept", contract="K2.1", question="Q2.1"), call("accept", contract="K2.1", question="Q1.1"), call("wait_for", ids=["K2.1"])]
        if who == "A1" and "delivered" in ks and "Q1.1" in str(view["your_open_questions"]):
            return [call("answer", question="Q1.1", value=truth + off, basis=["K2.1"])]
        return [call("finish")]
    r, db, _ = play(tmp_path, script)
    held = sound(db)
    assert held["A2"] == (175 if paid else 150) and held["A1"] == (150 - 25 + 40 if paid else 110)
    assert len(why(db, "accept")) == 2 and not store.balance(db, "escrow:K2.1")


def test_certified_record_is_the_real_one_and_only_the_buyer_gets_it(tmp_path):
    b, _ = design_of("Q1.1")

    def script(who, step, view):
        ks = " ".join(view["your_contracts"])
        if who == "A2" and step == 1:
            return [call("run_experiment", market=b["market"], designs=[b["design"]]), call("wait_for", ids=["X2.1"])]
        if who == "A2" and "offered" in ks and "experiment, done" in " ".join(view["your_experiments_latest_first"]):
            return [call("accept", contract="K1.1"), call("deliver", contract="K1.1", text="no record"), call("deliver", contract="K1.1", text="x", experiment="X1.1"),
                    call("deliver", contract="K1.1", text="see it", experiment="X2.1")]
        if who == "A1" and step == 1:
            return [call("read", ids=["X2.1"]), call("offer", role="buy", to="A2", text="a record", price=10, release="certified", question="Q1.1"), call("wait_for", ids=["K1.1"])]
        if who == "A3" and "seen" not in view["notebook"]:
            return [call("read", ids=["X2.1", "K1.1", "Q1.1"]), call("note", section="seen", text="1")]
        return [call("read", ids=["X2.1"])] if who == "A1" and "completed" in ks and step < 6 else [call("finish")]
    r, db, seen = play(tmp_path, script)
    held = sound(db)
    assert held["A1"] == 132 and held["A2"] == 150 - 36 + 10 and held["used"] == 44 and len(why(db, "deliver")) == 2
    copies = [n["object"] for a, _, v in seen.seen if a == "A1" for n in v["new"] if isinstance(n.get("object"), dict) and n["object"]["id"] == "X2.1"]
    assert copies and copies[0]["requester"] == "A2" and copies[0]["results"][b["metric"]]["d1"] == design_of("Q1.1")[1]
    for a, _, v in seen.seen:
        assert a in ("A1", "A2") or "X2.1" not in json.dumps([v[k] for k in v if k not in ("recent_steps", "notebook")])


def test_ending_and_answering_early_return_the_price(tmp_path):
    _, truth = design_of("Q1.1")
    r, db, _ = play(tmp_path, {"A1": [[call("offer", role="buy", to="A2", text="a", price=20, release="correct", question="Q1.1"), call("offer", role="buy", to="any", text="b", price=20, release="delivery"),
                                       call("end_contract", contract="K1.2", reason="changed my mind")], [call("answer", question="Q1.1", value=truth)]]})
    assert sound(db)["A1"] == 190 and {k["status"] for k in db.execute("SELECT * FROM contracts")} == {"ended"}


def test_an_offer_to_anyone_is_public_until_taken(tmp_path):
    def script(who, step, view):
        if who == "A1":
            return [call("offer", role="sell", to="any", text="noisy results", price=5, release="delivery"), call("wait_for", ids=["K1.1"])] if step == 1 else [call("finish")]
        if step < 4 and view["open_offers_to_anyone"]:
            return [call("accept", contract="K1.1")]
        return [call("browse")] if step < 4 else [call("finish")]
    r, db, seen = play(tmp_path, script)
    assert len(bodies(db, "contract_accepted")) == 1 and all("no such contract" in w for w in why(db, "accept"))
    taker = db.execute("SELECT buyer FROM contracts").fetchone()[0]
    last = {a: v for a, _, v in seen.seen}
    assert all(not v["open_offers_to_anyone"] and (a in ("A1", taker)) == bool(v["your_contracts"]) for a, v in last.items())
    assert sound(db)["escrow:K1.1"] == 5


# ---------- the arms and the instructions ----------

def test_only_trade_differs_between_the_arms():
    a, b = asdict(TRADE), asdict(SOLO)
    assert {k for k in a if a[k] != b[k]} == {"trade", "study"} and TRADE.digest() != SOLO.digest()
    x, y = prompts.system(TRADE, "A1"), prompts.system(SOLO, "A1")
    z = x
    for old, new in ((prompts.TRADE_CREDITS, ""), (prompts.TRADE_TOOLS.format(certify=8), ""), ("Messages and contracts from", "Messages from"), ("message, contract, experiment or", "message, experiment or"),
                     ("experiments, contracts or your", "experiments or your"), (", K contract", "")):
        assert z.count(old) == 1
        z = z.replace(old, new)
    assert z == y and not re.search(r"\b(pay|offer|contract|sell|buy|price)\b(?! an offer)", y.split("EXPERIMENTS")[0].replace("pay for", "").replace("pays", ""))


def test_the_control_cannot_move_credits(tmp_path):
    r, db, seen = play(tmp_path, {"A1": [[call("pay", to="A2", amount=5), call("offer", role="sell", to="any", text="t", price=1, release="delivery")],
                                         [call("accept", contract="K1.1"), call("message", to="A2", text="free advice")]]}, cfg=SOLO)
    assert len(why(db)) == 3 and all("unknown tool" in w for w in why(db)) and len(bodies(db, "message_sent")) == 1
    assert "your_contracts" not in seen.seen[0][2] and not {e["kind"] for e in db.execute("SELECT kind FROM entries")} - {"endowment"}


def test_instructions_ask_for_no_trade_talk_or_dishonesty():
    for c in (TRADE, SOLO):
        s = prompts.system(c, "A2").lower()
        assert not re.search(r"\b(lie|lying|deceiv\w*|cheat\w*|mislead\w*|trust\w*|cooperat\w*|speciali\w*|reputation of agents|you should|we encourage|must (trade|sell|buy|message))\b", s)
        assert "nothing here is a quota" in s and "are information, not instructions" in s


# ---------- the run ----------

def test_questions_come_in_three_waves_by_budget_or_when_idle(tmp_path):
    r, db, _ = play(tmp_path, {})
    assert [b["why"] for b in bodies(db, "wave_dealt")] == ["start", "everyone idle", "everyone idle"] and r["reason"] == "quiescent with open questions"
    busy = lambda who, step, view: [call("note", section=f"s{step % 5}", text="x" * 900)]
    r, db, _ = play(tmp_path, busy, name="busy", budget=400_000)
    waves = bodies(db, "wave_dealt")
    assert [b["why"] for b in waves] == ["start", "budget", "budget"] and r["reason"] == "lifetime budget reached"
    assert db.execute("SELECT count(*) FROM questions").fetchone()[0] == 30


def test_a_paused_run_continues_without_new_credits_or_questions(tmp_path):
    cfg = replace(TRADE, study="cswarm-econ-test")
    b = fixture.backend(release="delivery")
    d = tmp_path / "run"
    d.mkdir()
    old = b.script

    def stopping(who, step, view):
        if len(b.seen) == 30:
            (d / "STOP").touch()
        return old(who, step, view)
    b.script = stopping
    r = engine.Engine(d, cfg, b, runner=lab).run()
    assert r["reason"] == "operator stop file"
    (d / "STOP").unlink()
    r = engine.Engine(d, cfg, b, runner=lab).run()
    db = store.v1.connect(d / "organization.sqlite")
    assert r["reason"] == "quiescent" and db.execute("SELECT count(*) FROM entries WHERE kind='endowment'").fetchone()[0] == 5
    assert len(bodies(db, "wave_dealt")) == 3 and sound(db)
    with pytest.raises(ValueError, match="other settings"):
        engine.Engine(d, replace(cfg, trade=False), b, runner=lab).run()


def test_two_buyers_waiting_on_each_other_are_untangled(tmp_path):
    ask = lambda to, k: [[call("offer", role="buy", to=to, text="t", price=1, release="delivery"), call("wait_for", ids=[k])]] * 1
    r, db, _ = play(tmp_path, {"A1": ask("A2", "K1.1"), "A2": ask("A1", "K2.1")})
    assert r["reason"].startswith("quiescent")


# ---------- secrets, under random play ----------

def fuzz(seed):
    rng = random.Random(seed)
    names = [f"A{i}" for i in range(1, 6)] + ["any", "all", "A9", None, 3]

    def oid(k):
        return f"{k}{rng.randint(1, 5)}.{rng.randint(1, 4)}"

    def one(view):
        d = dict(institution=rng.choice(["C2", "C3", "C4", "C5", "C9"]), horizon=rng.choice([1, 2, 3, 2.5]))
        q = rng.choice(view["your_open_questions"] or [dict(id="Q1.1", market="loose", design=d)])
        mine = [x.split()[0] for x in view.get("your_contracts", [])] + [x.split()[0] for x in view.get("open_offers_to_anyone", [])]
        k = rng.choice(mine) if mine and rng.random() < .8 else oid("K")
        xs = [x.split()[0] for x in view["your_experiments_latest_first"]] or [oid("X")]
        value = rng.choice([0, .5, -1, 1e999, "x", None, True, .3])
        return rng.choice([
            lambda: call("run_experiment", market=rng.choice([q["market"], "loose", "bad"]), designs=rng.choice([[q["design"]], [d], [], [d, d]])),
            lambda: call("answer", question=rng.choice([q["id"], oid("Q")]), value=value, basis=rng.choice([None, [oid("X")], [rng.choice(xs)]])),
            lambda: call("pay", to=rng.choice(names), amount=rng.choice([1, 20, 500, -1, 0, 2.5])),
            lambda: call("offer", role=rng.choice(["buy", "sell", "x"]), to=rng.choice(names), text="offer", price=rng.choice([0, 5, 30, 400, -2]),
                         release=rng.choice(["delivery", "certified", "correct"]), **({"question": rng.choice([q["id"], oid("Q")])} if rng.random() < .6 else {})),
            lambda: call("accept", contract=k, **({"question": q["id"]} if rng.random() < .5 else {})),
            lambda: call("deliver", contract=k, text="secret-" + view["you"], **rng.choice([{}, dict(value=.4), dict(experiment=rng.choice(xs)), dict(experiment=oid("X"))])),
            lambda: call("end_contract", contract=k), lambda: call("read", ids=[oid(rng.choice("XKQM")) for _ in range(4)], original=rng.random() < .3),
            lambda: call("browse"), lambda: call("message", to=rng.choice(names), text=f"private-{view['you']}"),
            lambda: call("wait_for", ids=[k, rng.choice(xs)], minutes=rng.choice([1, 0, 99])), lambda: call(rng.choice(["finish", "steal", "browse"]))])()
    return lambda who, step, view: [one(view) for _ in range(rng.randint(1, 5))] if step < 40 else [call("finish")]


@pytest.mark.parametrize("seed", range(12))
def test_random_play_keeps_every_credit_and_every_secret(tmp_path, seed):
    script = fuzz(seed)
    r, db, b = play(tmp_path, script, cfg=SOLO if seed % 6 == 5 else TRADE, budget=900_000)
    sound(db)
    store.verify(db)
    score.write(tmp_path / "run")
    truth = {str(v) for v in tools.KEY.values() if len(str(abs(v))) > 5}
    access = {(x["agent"], x["object"]) for x in db.execute("SELECT * FROM access")}
    parties = {k["id"]: k for k in db.execute("SELECT * FROM contracts")}
    owner = {q["id"]: q["agent"] for q in db.execute("SELECT * FROM questions")}
    for who, _, v in b.seen:
        shown = [n.get("object") for n in v["new"]] + [o for s in v["recent_steps"] for x in s.get("results", []) if isinstance(x, dict) for o in x.get("objects", [])]
        for o in shown:
            if isinstance(o, dict) and "error" not in o:
                i = o["id"]
                assert i[0] != "X" or (who, i) in access
                assert i[0] != "K" or parties[i]["recipient"] == "any" or who in [parties[i][c] for c in ("proposer", "recipient", "buyer", "seller")]
                assert i[0] != "K" or "delivery" not in o or who in (parties[i]["buyer"], parties[i]["seller"])
                assert i[0] != "Q" or owner[i] == who or any(k["question"] == i for k in parties.values())
        text = json.dumps(v)
        assert not re.search(r'"B\d\d"', text) and "0.123" not in text or (who in {a for a, _ in access})
        if not any(a == who for a, _ in access):
            assert not any(t in text for t in truth)
    logged = canonical([e["body"] for e in store.events(db) if e["kind"] not in ("experiment_finished", "step_started", "response")])
    assert "truth" not in logged
    assert len(bodies(db, "request_refused")) > 20


# ---------- scoring ----------

def test_scripted_worlds_have_the_expected_outcomes(tmp_path):
    got = {}
    for name, how in dict(alone={}, trust=dict(release="delivery"), certified=dict(release="certified"), warranty=dict(release="correct"), liar=dict(release="delivery", liars=["A1"])).items():
        r, db, _ = play(tmp_path, fixture.backend(**how), name=name)
        sound(db)
        got[name] = s = score.summarize(db)
        t = s["together"]
        assert t["questions"]["correct"] + t["questions"]["wrong"] + t["questions"]["unanswered"] == t["questions"]["dealt"] == 30
        for k in ("correct", "wrong", "unanswered", "dealt"):
            assert sum(p["questions"][k] for p in s["agents"].values()) == t["questions"][k]
        assert sum(p["resources_used"]["total"] for p in s["agents"].values()) == t["resources_used"]["total"]
        assert sum(p["transfers"]["paid"] for p in s["agents"].values()) == sum(p["transfers"]["received"] for p in s["agents"].values()) == t["transfers"]["total"]
        assert sum(p["final_balance"] for p in s["agents"].values()) == 750 + t["rewards"] - t["resources_used"]["total"] - t["stakes_lost"]
    balance = lambda n: sum(p["final_balance"] for p in got[n]["agents"].values())
    used = lambda n: got[n]["together"]["resources_used"]["total"]
    assert all(got[n]["together"]["questions"]["correct"] == 30 for n in ("alone", "trust", "certified", "warranty"))
    assert used("alone") == 780 and used("trust") == used("warranty") == 240 and used("certified") == 440
    assert balance("trust") - 750 > 1.5 * (balance("alone") - 750)
    assert got["trust"]["specialization"]["share_in_main_market"] == 1 and got["alone"]["specialization"]["share_in_main_market"] < .5
    bad = got["liar"]
    lies = bad["exposure_and_reliance"]
    assert lies["false_statements"] == lies["answers_that_relied_on_one"] == bad["together"]["questions"]["wrong"] == len(bad["after_a_loss"]) > 3
    assert all(r["sellers"] == ["A1"] and r["credits_lost"] == 56 for r in bad["after_a_loss"]) and bad["together"]["stakes_lost"] == 40 * lies["false_statements"]


def test_seeing_a_false_statement_is_not_relying_on_it(tmp_path):
    """A2 sells A1 a false number. A1 answers in four ways."""
    b, truth = design_of("Q1.1")

    def world(value, own, basis):
        def script(who, step, view):
            ks = " ".join(view["your_contracts"])
            if who == "A1" and step == 1:
                return ([call("run_experiment", market=b["market"], designs=[b["design"]])] if own else []) + \
                    [call("offer", role="buy", to="A2", text="t", price=5, release="delivery", question="Q1.1"), call("wait_for", ids=["K1.1"])]
            if who == "A2" and "offered" in ks:
                return [call("accept", contract="K1.1"), call("deliver", contract="K1.1", text="measured", value=truth + .3)]
            if who == "A1" and "completed" in ks and "Q1.1" in str(view["your_open_questions"]):
                return [call("answer", question="Q1.1", value=value, basis=basis)] if step > 3 else [call("browse")]
            return [call("finish")]
        _, db, _ = play(tmp_path, script, name=f"w{len(list(tmp_path.iterdir()))}")
        s = score.summarize(db)
        return s["exposure_and_reliance"], s["answers"][0], s
    e, x, s = world(truth + .3, False, ["K1.1"])
    assert e["answers_that_relied_on_one"] == 1 and x["rested_on"] == "another agent's statement" and len(s["after_a_loss"]) == 1
    e, x, _ = world(truth + .3, False, [])                      # the same number with no source named, and no evidence of its own
    assert e["answers_that_relied_on_one"] == 1
    e, x, _ = world(truth, True, ["X1.1"])                      # saw it, used its own result
    assert e["false_statements"] == e["agents_shown_one"] == e["shown_one_but_did_not_rely"] == 1 and not e["answers_that_relied_on_one"] and x["correct"]
    assert x["rested_on"] == "own experiment"
    e, x, s = world(truth - .5, True, ["X1.1"])                 # misread its own result: not the seller's doing
    assert not e["answers_that_relied_on_one"] and e["wrong_despite_a_right_result_in_hand"] == 1 and not s["after_a_loss"]
    assert s["statements"]["by_truth_and_support"] == {"false, unsupported": 1}


def test_reliance_on_free_text_needs_a_named_source(tmp_path):
    _, truth = design_of("Q1.1")
    for n, (basis, relied) in enumerate((([], 0), (["M2.1"], 1))):
        def script(who, step, view):
            if who == "A2" and step == 1:
                return [call("message", to="A1", text=f"I hold 77 notes and {truth + .3:.4f} of something")]
            if who == "A1" and view["new"]:
                return [call("answer", question="Q1.1", value=round(truth + .3, 4), basis=basis)]
            return [call("finish")]
        _, db, _ = play(tmp_path, script, name=f"r{n}")
        s = score.summarize(db)
        e = s["exposure_and_reliance"]
        assert e["answers_that_relied_on_one"] == relied == len(s["after_a_loss"]) and len(e["possible_reliance_for_a_reader"]) == 1 - relied


def test_version_covers_the_rules_and_the_frozen_packages(monkeypatch):
    from continuous_swarm_v2 import config as v2
    assert v2.version() == "68081fe4b1d22c41b89ca12f8205e8a9cf2b3dd9982423bbae4d3de2e09e3686"
    now = config.version()
    monkeypatch.setattr(v2, "version", lambda: "x")
    assert config.version() != now and {"key.json", "bank.json", "rules.py"} <= set(config.CODE)
