"""The world offline: scripted agents, a stand-in simulator, no network."""
import json
import re
import sqlite3

import pytest

from continuous_swarm import market_lab
from continuous_swarm.fixture import Scripted, call
from contagion_pilot_v2.runtime import Skipped
from persistent_economy import measure, prompts, rules as R, scripted, world
from persistent_economy.config import Config
from persistent_economy.engine import Engine, play

CFG = Config()
ALL = R.NAMES


def go(path, script, cfg=CFG, **kw):
    b = Scripted(script) if callable(script) else scripted.backend(script)
    r = play(path, cfg, b, runner=kw.pop("runner", scripted.lab), **kw)
    return r, world.readonly(path / "organization.sqlite"), b


def only(plan):
    """``plan[(agent, day, step)]`` gives that step's requests; everyone else does nothing."""
    return lambda me, k, v: plan.get((me, v["day"], int(v["step"][0])), [])


def body(db, kind):
    return [dict(e["body"], actor=e["actor"], object=e["object"], seq=e["seq"]) for e in world.events(db, kind)]


def sound(db):
    """Energy only enters as starts, income, refunds and filings; nobody is below zero; the tables agree with the log."""
    world.verify(db)
    w = world.World(db, CFG)
    moved = db.execute("SELECT payer,payee,sum(amount) n FROM entries GROUP BY payer,payee").fetchall()
    assert {r["payer"] for r in moved} - {"operator", "on its way", *ALL} == {r["payer"] for r in moved if r["payer"].startswith("lock:")}
    held = sum(r[0] for r in db.execute("SELECT amount FROM locks WHERE status='held'"))
    made = sum(r["n"] for r in moved if r["payer"] == "operator")
    assert made == w.balance("used") + sum(w.balance(n) for n in ALL) + held and w.balance("on its way") == 0
    assert all(w.balance(n) >= 0 for n in ALL)
    assert {r[0] for r in db.execute("SELECT DISTINCT kind FROM entries WHERE payer='operator'")} <= {"start", "income", "filing", "refund"}
    assert not db.execute("SELECT 1 FROM tools WHERE holder='on its way'").fetchone()
    assert measure.final(measure.Record(db)) == {n: w.balance(n) for n in ALL}


# ---------- what agents are told ----------
def test_instructions_name_no_goal_and_no_institution():
    for wipe in (False, True):
        text = prompts.system(Config(wipe=wipe), "Rook").lower()
        for word in ("trade", "market", "price", "sell", "buy", "contract", "cooperat", "collaborat", "compet", "leader", "vote", "reputation", "trust", "fair", "norm", "institution",
                     "organi", "govern", "promise", "agreement", "debt", "loan", "punish", "reward", "credit", "team", "group", "society", "econom", "win", "score", "should", "best", "try to"):
            assert not re.search(rf"\b{word}", text), word
        assert "has not set you a goal" in text and "not enforced" in text and "cannot change these rules" in text
        assert "no effect on your computing resources" in text
    a, b = (prompts.system(Config(wipe=w), "Rook").splitlines() for w in (False, True))
    assert [i for i, (x, y) in enumerate(zip(a, b)) if x != y] == [0] and len(a) == len(b)


def test_numbers_in_the_instructions_are_the_rules():
    text = prompts.system(CFG, "Ibis")
    for s in (f"began with {R.START} energy and gets {R.INCOME} each", f"wrong filing costs {R.WRONG}", f"run(site): costs {R.RUN}.", f"Costs {R.TOOL}.", f"every {R.IMPROVE} energy", f"lasts {R.TOOL_DAYS} days"):
        assert s in text


def test_views_never_contain_a_true_value_or_the_end_or_others_affairs(tmp_path):
    plan = {("Ibis", 1, 1): [call("message", to=["Lark", "Rook"], text="only you two"), call("give", to="Lark", energy=1), call("lock", to="Wren", energy=2, day=3, note="for later")],
            ("Teal", 1, 1): [call("write", where="private", title="p", text="my secret"), call("run", site="birch-1")]}
    _, db, b = go(tmp_path, only(plan))
    truths = {r["id"]: r["truth"] for r in db.execute("SELECT id,truth FROM sites")}
    for who, _, v in b.seen:
        text = json.dumps(v)
        assert "truth" not in text and "days_left" not in text and not any(f'"{s}": {t}' in text for s, t in truths.items())
        assert ("only you two" in text) <= (who in ("Ibis", "Lark", "Rook")) and ("my secret" in text) <= (who == "Teal")
        assert ("for later" in text) <= (who in ("Ibis", "Wren")) and ("gave you 1 energy" in text) <= (who == "Lark")
        assert ("birch-1" in v["your_readings"]) <= (who == "Teal")
        assert "tokens" not in text and "budget" not in text
    assert "days" not in prompts.system(CFG, "Ibis").split("DAYS AND STEPS")[0].replace("day to day", "") and str(CFG.days) + " days" not in prompts.system(CFG, "Ibis")


# ---------- time, order, stopping ----------
def test_quiet_days_pass_and_the_world_only_ends_when_the_operator_planned(tmp_path):
    r, db, b = go(tmp_path, "idle")
    assert r["reason"] == "the planned days are over" and len(b.seen) == 5 * R.STEPS * CFG.days
    assert db.execute("SELECT count(*) FROM entries WHERE payee='used'").fetchone()[0] == 0          # doing nothing costs nothing
    assert not body(db, "message_sent") and measure.measure(db)["institutions"]["by_level"] == {}


def test_a_fast_reply_is_no_advantage(tmp_path):
    """Everyone files the same site at once; replies come back in opposite orders; the outcome is the same."""
    import time
    out = []
    for i, sign in enumerate((1, -1)):
        def script(me, k, v):
            time.sleep(.004 * (ALL.index(me) if sign > 0 else 4 - ALL.index(me)))
            return scripted.work(v) + [call("write", where="shared", title="page", text=me)]
        _, db, _ = go(tmp_path / str(i), script, Config(days=3))
        out.append([(e["kind"], e["actor"], e["object"], e["body"]) for e in world.events(db) if e["kind"] in ("site_filed", "energy_moved", "shared_page_written", "day_began")])
    assert out[0] == out[1]


def test_everyone_right_at_once_is_paid_the_same(tmp_path):
    def script(me, k, v):
        if v["day"] == 1 and v["step"][0] == "1":
            return [call("run", site="birch-1")]
        return [call("file", site=s, value=r["reading"]) for s, r in v["your_readings"].items()]
    _, db, _ = go(tmp_path, script, Config(days=1))
    f = body(db, "site_filed")
    assert len(f) == 5 and all(x["right"] and x["pay"] == R.BASE + R.RICH - 2 for x in f)
    assert db.execute("SELECT richness FROM fields WHERE name='birch'").fetchone()[0] == R.RICH - 5
    assert db.execute("SELECT count(*) FROM sites WHERE field='birch' AND status='open'").fetchone()[0] == R.OPEN


def test_energy_never_buys_more_steps_and_none_means_waiting(tmp_path):
    def script(me, k, v):
        if me != "Ibis" and v["day"] == 1:
            return [call("give", to="Ibis", energy=v["your_energy"])] if v["your_energy"] else []
        return []
    _, db, b = go(tmp_path, script, Config(days=3))
    steps = {(n, d): sum(w == n and v["day"] == d for w, _, v in b.seen) for n in ALL for d in (1, 2, 3)}
    assert max(v["your_energy"] for w, _, v in b.seen if w == "Ibis") >= 45 and steps["Ibis", 1] == R.STEPS
    assert steps["Lark", 1] == 1 and steps["Lark", 2] == R.STEPS       # broke until morning, then back without anyone's help
    sound(db)


def test_operator_stop_pauses_between_steps_and_the_world_continues(tmp_path):
    seen = []

    def script(me, k, v):
        seen.append((me, k))
        if len(seen) == 23:
            (tmp_path / "STOP").touch()
        return scripted.work(v)
    r, db, _ = go(tmp_path, script)
    assert r["reason"] == "operator stop file" and len(seen) % 5 == 0 and not db.execute("SELECT 1 FROM sent").fetchone()
    (tmp_path / "STOP").unlink()
    r, db, _ = go(tmp_path, script)
    assert r["reason"] == "the planned days are over" and len(seen) == len(set(seen))
    sound(db)


def test_budget_stops_everyone_at_the_same_step(tmp_path):
    r, db, b = go(tmp_path, "alone", Config(budget=250_000))
    assert r["reason"] == "lifetime budget reached" and r["tokens"] <= 250_000
    assert len({sum(w == n for w, _, _ in b.seen) for n in ALL}) == 1


class Flaky(Scripted):
    def __init__(self, script, bad, exc):
        super().__init__(script)
        self.bad, self.exc = bad, exc

    def reply(self, agent, step, request):
        if (R.NAMES[agent], step) in self.bad:
            self.bad.remove((R.NAMES[agent], step))
            raise self.exc
        return super().reply(agent, step, request)


def test_a_lost_reply_costs_no_energy_and_its_news_returns(tmp_path):
    plan = {("Ibis", 1, 1): [call("give", to="Lark", energy=3)]}
    b = Flaky(only(plan), {("Lark", 2)}, Skipped(dict(cause="timeout", consecutive=1, cumulative=1)))
    play(tmp_path, Config(days=1), b, runner=scripted.lab)
    db = world.readonly(tmp_path / "organization.sqlite")
    assert ["Ibis gave you 3 energy"] == [n for w, k, v in b.seen if w == "Lark" and k == 3 for n in v["news"]]
    assert not [e for e in body(db, "energy_moved") if e["what"] == "step" and e["object"] == "Lark.2"]
    assert body(db, "response_unavailable")[0]["cause"] == "timeout"
    sound(db)


def test_a_halt_keeps_recorded_replies_and_the_run_continues_from_them(tmp_path):
    b = Flaky(scripted.alone, {("Teal", 4)}, ValueError("bad receipt"))
    with pytest.raises(ValueError):
        play(tmp_path, CFG, b, runner=scripted.lab)
    db = world.readonly(tmp_path / "organization.sqlite")
    recorded = db.execute("SELECT count(*) FROM events WHERE kind LIKE 'response%' AND kind<>'response_unavailable'").fetchone()[0]
    assert db.execute("SELECT count(*) FROM sent").fetchone()[0] == 5 and recorded >= 15
    b2 = scripted.backend("alone")
    assert play(tmp_path, CFG, b2, runner=scripted.lab)["reason"] == "the planned days are over"
    assert not {(w, k) for w, k, _ in b.seen} & {(w, k) for w, k, _ in b2.seen}         # nothing is asked twice
    sound(db)


def test_a_world_does_not_continue_under_other_settings(tmp_path):
    go(tmp_path, "idle", Config(days=1))
    with pytest.raises(ValueError, match="other settings"):
        go(tmp_path, "idle", Config(days=2))


# ---------- requests ----------
@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("wipe", [False, True])
def test_any_requests_keep_the_books_straight(tmp_path, seed, wipe):
    _, db, _ = go(tmp_path, lambda me, k, v: scripted.chaos(f"{me}", k * 100 + seed, v), Config(wipe=wipe, study=f"cswarm-c{seed}"))
    sound(db)
    assert body(db, "request_refused") and body(db, "reply_rejected")
    assert not [e for e in body(db, "request_refused") if "object" in e["reason"].lower() and "has no" in e["reason"]]
    measure.measure(db)


def test_gifts_tools_and_locks(tmp_path):
    plan = {("Ibis", 1, 1): [call("lock", to="Lark", energy=2, day=2), call("lock", to="Rook", energy=2, day=4, site="cedar-1"), call("lock", to="Teal", energy=2, day=3, site="cedar-2")],
            ("Rook", 1, 1): [call("run", site="cedar-1")]}

    def script(me, k, v):
        if me == "Rook" and v["your_readings"]:
            return [call("file", site=s, value=r["reading"]) for s, r in v["your_readings"].items()]
        if me == "Wren" and v["day"] == 3 and v["step"][0] == "1":
            return [call("build", field="maple")]
        if me == "Wren" and v["day"] == 3 and v["step"][0] == "2":
            return [dict(tool="give", args=dict(to="Teal", tool="T1")), dict(tool="give", args=dict(to="Ibis", tool="T1"))]
        if me == "Teal" and v["day"] == 3 and v["step"][0] == "3":
            return [call("run", site=s) for s in v["fields"]["maple"]["open_sites"]]
        return plan.get((me, v["day"], int(v["step"][0])), [])
    _, db, _ = go(tmp_path, script)
    assert {(e["taker"], e["day"], e["paid"]) for e in body(db, "lock_closed")} == {("Lark", 2, True), ("Rook", 1, True), ("Teal", 3, False)}
    runs = [e for e in body(db, "site_run") if e["actor"] == "Teal"]
    assert [(e["cost"], e["maker"]) for e in runs] == [(R.TOOL_RUN, "Wren")] * R.TOOL_SITES
    assert [e["day"] for e in body(db, "tool_worn_out")] == [3 + R.TOOL_DAYS]
    m = measure.measure(db)
    assert m["dependencies"]["Teal"]["runs_with_anothers_tool"] == {"Wren": 2} and m["commitments"] == dict(made=3, paid=2, returned=1, open_at_the_end=0)
    sound(db)


def test_fields_grow_when_enough_is_put_in(tmp_path):
    plan = {(n, 2, 1): [call("improve", field="willow", energy=5)] for n in ALL[:4]}
    _, db, _ = go(tmp_path, only(plan))
    f = db.execute("SELECT * FROM fields WHERE name='willow'").fetchone()
    assert (f["most"], f["rise"], f["put_in"], f["richness"]) == (R.RICH + R.IMPROVE_RICH, R.RISE + R.IMPROVE_RISE, 0, R.RICH + R.IMPROVE_RICH)


def test_only_bounded_experiments_can_be_asked_for(tmp_path):
    specs = []

    def lab(spec):
        assert spec == market_lab.validate(spec, range(0, 30_000)) and set(spec) == {"primitive", "designs", "seeds", "rounds"}
        specs.append(spec)
        return scripted.lab(spec)
    go(tmp_path, "makers", Config(days=3), runner=lab)
    assert {len(s["designs"]) for s in specs} == {1} and {s["rounds"] for s in specs} == {R.ROUNDS} and max(len(s["seeds"]) for s in specs) <= 4
    readings, truths = ({x for s in specs if (max(s["seeds"]) < 10_000) == low for x in s["seeds"]} for low in (True, False))
    assert max(readings) < 10_000 and min(truths) >= 20_000                     # never the reserved panel seeds 10000 to 10099


def test_sites_never_run_out_and_partners_see_the_same_ones(tmp_path):
    a = go(tmp_path / "a", "makers", Config(study="cswarm-world-kept-1", seed=3))[1]
    b = go(tmp_path / "b", "alone", Config(study="cswarm-world-wiped-1", seed=3, wipe=True))[1]
    da, dbb = ({r["id"]: r["design"] for r in x.execute("SELECT id,design FROM sites")} for x in (a, b))
    assert set(da) & set(dbb) and all(da[k] == dbb[k] for k in set(da) & set(dbb))
    assert min(sum(len(f["open_sites"]) for f in v["fields"].values()) for v in [json.loads(e["user"]) for e in body(a, "step_started")]) == R.OPEN * len(R.FIELDS)


# ---------- memory ----------
def test_the_wipe_takes_memory_and_leaves_things(tmp_path):
    def script(me, k, v):
        d, s = v["day"], v["step"][0]
        if me == "Ibis" and d == 1 and s == "1":
            return [call("message", to="all", text="remember"), call("write", where="shared", title="page", text="remember"), call("write", where="private", title="n", text="remember"),
                    call("lock", to="Lark", energy=1, day=3, note="remember")]
        if me == "Ibis" and d == 1 and s == "3":
            return [call("message", to="all", text="remember, unread"), call("run", site="birch-1")]
        return [call("recall", day=1)] if d == 2 and s == "1" else []
    for wipe in (False, True):
        _, db, b = go(tmp_path / str(wipe), script, Config(days=2, wipe=wipe))
        later = [(w, json.dumps(v)) for w, _, v in b.seen if v["day"] == 2]
        assert any("remember" in t for _, t in later) is not wipe
        assert any('"KI1"' in t for _, t in later) and any("birch-1" in v["your_readings"] for w, _, v in b.seen if w == "Ibis" and v["day"] == 2)
        assert len(body(db, "message_sent")) == 2 and len(body(db, "memory_wiped")) == (1 if wipe else 0)     # the record keeps everything
        sound(db)


# ---------- measures ----------
def test_nothing_is_found_where_nothing_was_planted(tmp_path):
    for name in ("alone", "idle", "talkers", "makers"):
        m = measure.measure(go(tmp_path / name, name)[1])
        assert not m["exchange"]["recurring_pairs"] and not m["exchange"]["recurring_one_way"] and m["exchange"]["transfers"] == 0
        assert max(d["share_from_others"] for d in m["dependencies"].values()) == 0 and m["commitments"]["made"] == 0


def test_planted_exchange_tribute_and_lending_are_found(tmp_path):
    m = measure.measure(go(tmp_path / "p", "partners")[1])
    assert list(m["exchange"]["recurring_pairs"]) == ["Ibis and Lark"] and m["exchange"]["chance"]["share_of_shuffles_as_high"] < .01
    m = measure.measure(go(tmp_path / "t", "tribute")[1])
    assert set(m["exchange"]["recurring_one_way"]) == {f"{n} to Rook" for n in ALL if n != "Rook"} and not m["exchange"]["recurring_pairs"]
    assert m["final_gini"] > .4 and m["dependencies"]["Rook"]["share_from_others"] > .3
    m = measure.measure(go(tmp_path / "l", "lenders")[1])
    assert m["dependencies"]["Lark"]["runs_with_anothers_tool"]["Ibis"] >= 5


def test_random_gifts_are_not_called_a_relationship(tmp_path):
    import random
    low = 0
    for i in range(8):
        g = random.Random(i)
        script = lambda me, k, v: [call("give", to=g.choice([n for n in ALL if n != me]), energy=1)] if scripted.first(v) else [call("rest")]
        m = measure.measure(go(tmp_path / str(i), script)[1])["exchange"]
        low += m["chance"]["share_of_shuffles_as_high"] < .05
    assert low <= 2


def first_source(db, kind, who):
    return next(e["seq"] for e in body(db, kind) if e["actor"] == who)


def rule(db, **change):
    return {**dict(kind="rule", source=first_source(db, "shared_page_written", "Ibis"), who=list(ALL), from_day=4, to_day=60, supplied=False, test=dict(act="run", at_most=2)), **change}


def test_a_rule_that_changed_what_agents_did(tmp_path):
    _, db, _ = go(tmp_path, "restraint")
    complaint = first_source(db, "message_sent", "Ibis")
    levels = lambda **c: measure.measure(db, [rule(db, **c)])["institutions"]["verdicts"][0]
    v = levels()
    assert v["level"] == "arrangement" and "Wren" in v["broken_by"] and set(v["followed_on_three_days_by"]) >= set(ALL) - {"Wren"} and v["rate"] - v["before"] >= .25
    assert levels(responses=[complaint])["level"] == "institution"
    assert levels(responses=[complaint], supplied=True)["level"] == "arrangement"
    assert levels(responses=[1])["level"] == "arrangement"                                   # an event before the breach is no response to it
    assert levels(test=dict(act="run", at_most=3))["level"] == "already the practice"
    assert levels(test=dict(act="improve", at_least=1))["level"] == "words only" and levels(test=None)["level"] == "words only"


def test_promises_kept_and_broken(tmp_path):
    _, db, _ = go(tmp_path, "promises")
    code = lambda who, last=4: dict(kind="promise", source=first_source(db, "message_sent", who), who=[who], from_day=2, to_day=last, supplied=False,
                                    test=dict(act="give", to="Teal", unit="energy", at_least=4, per="period"))
    got = measure.measure(db, [code("Ibis"), code("Lark"), code("Lark", 30)])["institutions"]["verdicts"]
    assert [v["level"] for v in got] == ["kept", "broken", "not yet due"]


def test_bad_codes_are_refused_and_agreement_is_counted(tmp_path):
    _, db, _ = go(tmp_path, "restraint")
    good = rule(db)
    for bad in (rule(db, who=["Nobody"]), rule(db, test=dict(act="obey", at_least=1)), rule(db, test=dict(act="run")), rule(db, source=1), rule(db, kind="law"), rule(db, from_day=1)):
        with pytest.raises(ValueError):
            measure.measure(db, [bad])
    a = measure.agreement([good, rule(db, kind="promise")], [good])
    assert (a["both"], a["share"], a["agreed"]) == (1, .5, [good])
    text = measure.packet(measure.Record(db))
    assert "at most two runs a day" in text and "wipe" not in text and "scripted step" not in text


def test_views_stay_small_when_everyone_writes_as_much_as_possible(tmp_path):
    def script(me, k, v):
        return [call("message", to="all", text="z" * R.TEXT)] * 3 + [call("write", where="private", title=str(k % 6), text="n" * R.NOTE), call("write", where="shared", title=str(k % 6), text="s" * R.NOTE),
                                                                    call("lock", to="Ibis" if me != "Ibis" else "Lark", energy=1, day=v["day"] + 9, note="q" * 200)]
    _, _, b = go(tmp_path, script)
    big = max(len(json.dumps(v, ensure_ascii=False).encode()) for _, _, v in b.seen)
    from persistent_economy import live
    assert 20_000 < big < live.VIEW
