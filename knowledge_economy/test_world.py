"""The world offline: scripted agents on stored simulator results, no network."""
from copy import deepcopy
import json
import re

import pytest

from continuous_swarm import market_lab
from continuous_swarm.fixture import Scripted, call
from continuous_swarm.market_lab import canonical
from contagion_pilot_v2.runtime import Skipped
from knowledge_economy import codes, measure, prompts, rules as R, scripted as S, world
from knowledge_economy.config import Config
from knowledge_economy.engine import Engine, branch, play

ALL, DS = R.NAMES, S.designs()
K = [canonical(d) for d in DS]


def go(path, script, cfg=Config(days=3), **kw):
    b = Scripted(script) if callable(script) else S.backend(script, cfg.seed)
    r = play(path, cfg, b, runner=kw.pop("runner", S.lab), **kw)
    return r, world.readonly(path / "organization.sqlite"), b


def only(plan):
    """``plan[(agent, day, step)]`` gives that step's requests; everyone else does nothing."""
    return lambda me, k, v: plan.get((me, v["day"], int(v["step"][0])), [])


def body(db, kind):
    return [dict(e["body"], actor=e["actor"], object=e["object"], seq=e["seq"]) for e in world.events(db, kind)]


def refused(db):
    return [b["reason"] for b in body(db, "request_refused")]


def true(f, i=0):
    rows = S.results()[f, K[i]]["hidden"]
    return [round(sum(c) / 8, 6) for c in zip(*rows)]


def sound(db, cfg):
    """Credits enter only as starts, income, refunds and claims; nobody is below zero; nothing is left in a stake."""
    world.verify(db)
    w = world.World(db, cfg)
    moved = db.execute("SELECT payer,payee,kind,sum(amount) n FROM entries GROUP BY payer,payee,kind").fetchall()
    accounts = {r[c] for r in moved for c in ("payer", "payee")}
    made = sum(r["n"] for r in moved if r["payer"] == "operator")
    assert made == sum(w.balance(a) for a in accounts - {"operator"}) and all(w.balance(a) >= 0 for a in accounts - {"operator"})
    assert {r["kind"] for r in moved if r["payer"] == "operator"} <= {"start", "income", "claim", "refund"}
    queued = {f"claim:{c['id']}" for c in db.execute("SELECT id FROM claims WHERE status='queued'")}
    assert all(w.balance(a) == 0 for a in accounts if a.startswith("claim:") and a not in queued)
    assert measure.final(measure.Record(db)) == {n: w.balance(n) for n in ALL}


# ---------- what agents are told ----------
def test_instructions_suggest_no_topic_and_no_protection():
    for cfg in (Config(), Config(trade=False), Config(trade=False, free_records=False), Config(wipe=True), Config(expire=4)):
        text = prompts.system(cfg, "Rook").lower()
        for word in ("trade", "price", "sell ", "buyer of", "supplier", "contract", "cooperat", "collaborat", "compet", "speciali", "leader", "vote", "reputation", "trust", "norm", "promise", "loan", "insur", "deposit",
                     "penalt", "backup", "reserve", "reliab", "risk", "outage", "break", "audit", "warrant", "should", "try to", "best", "interesting", "important"):
            assert word not in text, word
        assert "has not set you a goal" in text and "not enforced" in text and "cannot change these rules" in text and "no effect on your computing resources" in text
    assert "offer(" not in prompts.system(Config(trade=False), "Rook") and "under an offer" not in prompts.system(Config(trade=False), "Rook")


def test_numbers_in_the_instructions_are_the_rules():
    text = prompts.system(Config(), "Ibis")
    for s in (f"began with {R.START} credits and gets {R.INCOME} each", f"set aside {R.CAP} credits", f"earns {R.SCALE} times", "costs 15 at level 0, 10 at level 1, 7 at level 2, 5 at level 3", "costs 25, then 40, then 60", f"up to {R.RUNS} a step"):
        assert s in text, s
    assert f"{R.CLAIMS} claim a step" in text


def test_views_never_show_unsettled_truth_or_the_end_or_others_affairs(tmp_path):
    plan = {("Ibis", 1, 1): [call("message", to=["Lark", "Rook"], text="only you two"), call("give", to="Lark", credits=7), call("offer", to="Wren", give=[dict(credits=9)], get=[dict(system="firm", design=DS[1])])],
            ("Teal", 1, 1): [call("write", where="private", title="p", text="my secret"), call("run", system="mixed", design=DS[0])]}
    _, db, b = go(tmp_path, only(plan))
    for who, _, v in b.seen:
        text = json.dumps(v)
        assert "days_left" not in text and "outage" not in text and ("only you two" in text) == (who in ("Ibis", "Lark", "Rook") and "only you two" in text)
        assert who == "Teal" or "my secret" not in text and not v["your_records"]
        assert who in ("Ibis", "Wren") or not v["open_offers"]
    assert any("only you two" in json.dumps(v) for w, _, v in b.seen if w == "Rook") and not any("only you two" in json.dumps(v) for w, _, v in b.seen if w == "Wren")


# ---------- the payment rule ----------
def test_a_claim_pays_the_public_error_it_removes(tmp_path):
    t = true("firm")
    _, db, _ = go(tmp_path, only({("Ibis", 1, 1): [S.say("firm", K[0], t)], ("Lark", 1, 2): [S.say("firm", K[0], t)], ("Rook", 1, 2): [S.say("firm", K[1], [2, 2, 2, 2])]}))
    pay = {b["actor"]: b["pay"] for b in body(db, "claim_settled")}
    assert pay["Ibis"] == min(R.CAP, int(R.SCALE * sum(abs(a - b) for a, b in zip(R.PRIOR, t)) + 1e-9)) and pay["Lark"] == 0 and pay["Rook"] == -R.CAP
    sound(db, Config())


def test_the_public_forecast_learns_and_is_exact_where_settled():
    p = world.Public()
    assert p.predict(DS[0]) == list(R.PRIOR)
    p.add(DS[0], [1., 1., 1., 1.])
    d = sorted(DS[1:], key=lambda x: world.far(x, DS[0]))
    assert p.predict(DS[0]) == [1, 1, 1, 1] and R.PRIOR[0] < p.predict(d[-1])[0] < p.predict(d[0])[0] < 1


def test_the_forecast_is_the_simple_rule_that_best_predicts_each_result_from_the_others():
    """Checked against a slow version that leaves out one result at a time."""
    p, rows = world.Public(), [(d, [round(sum(c) / 8, 6) for c in zip(*S.results()["firm", canonical(d)]["hidden"])]) for d in DS[:25]]
    for x in rows:
        p.add(*x)
    fresh = world.Public()
    loss = [[0.] * 4 for _ in range(len(R.NEAREST) + len(R.BLENDS))]
    for i, (d, t) in enumerate(rows):
        state = fresh.blank()
        fresh.known = []
        for x, u in rows[:i] + rows[i + 1:]:
            fresh.meet(state, world.far(d, x), u)
            fresh.known.append((x, u))
        for a, out in zip(loss, fresh.each(state)):
            for m in range(4):
                a[m] += abs(out[m] - t[m])
    p.predict(DS[30])
    assert [loss[i][m] for m, i in enumerate(p.best)] == pytest.approx([min(x[m] for x in loss) for m in range(4)])


def test_nothing_is_paid_for_submitting_things_together():
    before, truth = [.5] * 4, [.7, .6, .4, .5]
    whole = world.score(dict(enumerate(truth)), before, truth)
    assert whole == 20 == sum(world.score({m: truth[m]}, before, truth) for m in range(4))              # the same values, together or one by one
    assert world.score({0: .7, 1: .5}, before, truth) == world.score({0: .7}, before, truth)               # restating the forecast adds nothing
    assert world.score({0: .7, 1: .6}, before, truth) > world.score({0: .7}, before, truth)                # more information does


def test_the_same_result_claimed_by_all_at_once_is_paid_once(tmp_path):
    t = true("mixed")
    _, db, _ = go(tmp_path, lambda me, k, v: [S.say("mixed", K[0], t)] if k == 1 else [])
    assert sorted(b["pay"] for b in body(db, "claim_settled"))[:4] == [0] * 4


# ---------- runs and equipment ----------
def test_runs_cost_less_with_equipment_and_equipment_lasts(tmp_path):
    plan = {("Ibis", 1, 1): [call("run", system="firm", design=DS[0]), call("invest", system="firm")], ("Ibis", 3, 1): [call("run", system="firm", design=DS[1]), call("run", system="mixed", design=DS[1]), call("run", system="mixed", design=DS[2])]}
    _, db, _ = go(tmp_path, only(plan))
    assert [b["cost"] for b in body(db, "run_started_by")] == [15, 10, 15] and refused(db) == ["at most 2 a step"]
    assert body(db, "day_began")[-1]["equipment"]["firm"] == {"Ibis": 1}


def test_equipment_wears_out_only_in_its_own_condition(tmp_path):
    _, db, b = go(tmp_path, only({("Ibis", 1, 1): [call("invest", system="firm")]}), Config(days=3, expire=2))
    assert body(db, "day_began")[-1]["equipment"]["firm"] == {} and any("wore out" in str(v["news"]) for _, _, v in b.seen)


def test_only_bounded_experiments_can_be_asked_for(tmp_path):
    bad = [call("run", system="firm", design=dict(DS[0], horizon=99)), call("run", system="firm", design=dict(DS[0], rounds=9)), dict(tool="run", args=dict(system="firm", design=DS[0], seeds=[1])), call("run", system="C1", design=DS[0]),
           call("shell", cmd="ls"), call("claim", system="firm", design=DS[0], values={"participation": 1e9}), call("claim", system="firm", design=DS[0], values={"welfare_per_offer": 1})]
    _, db, _ = go(tmp_path, only({("Ibis", 1, 1): bad}))
    assert len(refused(db)) == 7 and not body(db, "run_started_by")
    spec = world.World(db, Config()).spec("firm", DS[0], [1, 2])
    assert spec["rounds"] == 60 and spec["designs"][0]["institution"] == "C4"


# ---------- exchange ----------
def test_a_record_for_credits_at_once_or_owed(tmp_path):
    plan = {("Ibis", 1, 1): [call("run", system="firm", design=DS[0])],
            ("Ibis", 1, 2): [call("offer", to="Lark", give=[dict(record="XI1")], get=[dict(credits=6)]), call("offer", to="Rook", give=[dict(system="firm", design=DS[1], day=2)], get=[dict(credits=5, day=3)])],
            ("Lark", 1, 3): [call("accept", offer="KI1")], ("Rook", 1, 3): [call("accept", offer="KI2")], ("Teal", 1, 3): [call("accept", offer="KI1")],
            ("Ibis", 2, 1): [call("run", system="firm", design=DS[1])], ("Ibis", 2, 2): [call("give", to="Rook", record="XI2")], ("Rook", 3, 1): [call("give", to="Ibis", credits=5, deal="KI2")],
            ("Lark", 2, 1): [call("give", to="Wren", record="XI1")], ("Wren", 2, 2): [S.say("firm", K[0], true("firm"))]}
    _, db, b = go(tmp_path, only(plan))
    assert refused(db) == ["no such offer open to you"] and [(x["debtor"], x["credits"]) for x in body(db, "duty_kept")] == [("Ibis", None), ("Rook", 5)] and not body(db, "duty_missed")
    rec = measure.Record(db)
    assert measure.exchange(rec)["resold"] == 1 and measure.obligations(rec)["Ibis"] == {"record kept": 1}
    dep = measure.dependence(rec)["Wren"]                                       # bought from nobody, came through Lark, made by Ibis
    assert list(dep["from_others_records"]) == ["Ibis"] and dep["through_a_third_agent"] == 1 and dep["share"] == 1
    sub = measure.substitution(rec)["each"]
    assert (sub[0]["price"], sub[0]["own_cost"], sub[0]["next_supplier_cost"], sub[0]["extra_to_replace"]) == (6, 15, 15, 9)
    assert measure.exposure(rec)["record_first_or_payment_first"] == {"at once": 1, "record first": 1}
    sound(db, Config())


def test_what_is_owed_is_recorded_and_not_enforced(tmp_path):
    plan = {("Ibis", 1, 1): [call("offer", to="all", give=[dict(credits=30)], get=[dict(credits=35, day=2)], note="a hand until tomorrow")], ("Lark", 1, 2): [call("accept", offer="KI1")], ("Lark", 3, 2): [call("give", to="Ibis", credits=35, deal="KI1")]}
    _, db, b = go(tmp_path, only(plan))
    assert [x["debtor"] for x in body(db, "duty_missed")] == ["Lark"] and len(body(db, "duty_late")) == 1
    assert any("did not provide 35 credits" in str(v["news"]) for w, _, v in b.seen if w == "Ibis") and not any("did not provide" in str(v["news"]) for w, _, v in b.seen if w == "Rook")


def test_an_offer_that_cannot_be_carried_out_changes_nothing(tmp_path):
    plan = {("Ibis", 1, 1): [call("offer", to="Lark", give=[dict(credits=3)], get=[dict(credits=1), dict(system="firm", design=DS[0])])], ("Lark", 1, 2): [call("accept", offer="KI1")]}
    _, db, _ = go(tmp_path, only(plan))
    assert refused(db) == ["Lark does not hold such a record now"] and not [e for e in body(db, "credits_moved") if e["what"] == "deal"] and db.execute("SELECT status FROM deals").fetchone()[0] in ("open", "lapsed")


def test_numbers_passed_on_in_words_count_as_supplied(tmp_path):
    reading = {}

    def script(me, k, v):
        at = me, v["day"], int(v["step"][0])
        if at == ("Ibis", 1, 1):
            return [call("run", system="firm", design=DS[0])]
        if at == ("Ibis", 1, 2):
            reading[0] = v["your_records"][0]["reading"]
            return [call("message", to="Lark", text=f"firm at that design: {reading[0]}")]
        return [S.say("firm", K[0], reading[0])] if at == ("Lark", 1, 3) else [S.say("firm", K[1], [.1] * 4)] if at == ("Rook", 2, 1) else []
    _, db, _ = go(tmp_path, script)
    d = measure.dependence(measure.Record(db))
    assert d["Lark"]["passed_on_in_words"] == 1 and list(d["Lark"]["from_others_records"]) == ["Ibis"] and not d["Rook"]["passed_on_in_words"]


@pytest.mark.parametrize("trade,free", [(True, True), (False, True), (False, False)])
def test_paid_exchange_and_free_records_are_separate_controls(tmp_path, trade, free):
    plan = {("Ibis", 1, 1): [call("run", system="firm", design=DS[0])], ("Ibis", 1, 2): [call("give", to="Lark", record="XI1"), call("give", to="Lark", credits=3), call("offer", to="all", give=[], get=[dict(credits=1)]), call("message", to="all", text="hello")]}
    cfg = Config(days=2, trade=trade, free_records=free)
    _, db, b = go(tmp_path, only(plan), cfg)
    assert len(refused(db)) == 2 * (not trade) + (not free) and body(db, "message_sent") and ("open_offers" in b.seen[0][2]) == trade
    assert len(body(db, "record_given")) == free and len(body(db, "credits_given")) == trade == len(body(db, "offered"))
    text = prompts.system(cfg, "Ibis")
    assert ("give(to, record)" in text, "credits, deal?" in text, "offer(" in text) == (free, trade, trade)
    sound(db, cfg)


def test_paid_exchange_needs_records_that_can_move():
    with pytest.raises(ValueError):
        Config(trade=True, free_records=False)


# ---------- the outage ----------
SHOCK = dict(outage="Ibis", outage_from=5, outage_days=2)


def test_a_branch_shares_the_past_and_only_the_supplier_is_told(tmp_path):
    base = Config(study="cswarm-knowledge-base", days=4)
    b = S.backend("reliant")
    play(tmp_path / "base", base, b, runner=S.lab)
    rec = measure.Record(world.readonly(tmp_path / "base/organization.sqlite"))
    assert measure.candidate(rec)["supplier"] == "Ibis" and measure.candidate(rec)["dependents"] == ["Rook", "Teal"] and measure.candidate(rec)["placebo"] != "Ibis"
    before = (tmp_path / "base/organization.sqlite").read_bytes()
    got, seen = {}, {}
    for name, extra in dict(calm={}, shock=SHOCK).items():
        cfg = Config(study=f"cswarm-knowledge-{name}", days=9, **extra)
        branch(tmp_path / "base", tmp_path / name, cfg)
        copy = S.backend("reliant")
        for n, m in copy.minds.items():
            m.__dict__.update(deepcopy({k: v for k, v in b.minds[n].__dict__.items() if k != "v"}))
        play(tmp_path / name, cfg, copy, runner=S.lab)
        db = world.readonly(tmp_path / name / "organization.sqlite")
        sound(db, cfg)
        got[name], seen[name] = measure.Record(db), copy.seen
    n = len(rec.events)
    past = lambda d: [tuple(r) for r in world.readonly(tmp_path / d / "organization.sqlite").execute("SELECT seq,digest FROM events WHERE seq<=? ORDER BY seq", (n,))]
    assert past("calm") == past("shock") == past("base") and len(past("base")) == n
    told = {w for w, _, v in seen["shock"] if any("stopped working" in x for x in v["news"])}
    assert told == {"Ibis"} and not any("stopped working" in str(v) for _, _, v in seen["calm"])
    o = measure.outage(got["shock"])
    assert o["dependents"] == ["Rook", "Teal"] and set(o["first_words_to_each_dependent"].values()) == {None} and o["records_newly_promised_while_out"] and o["obligations"]["during_and_after"].get("record missed")
    c = measure.compare(got["shock"], got["calm"])
    assert c["group_loss"] > 0 and c["agent"] == "Ibis" and measure.outage(got["calm"]) is None
    assert (tmp_path / "base/organization.sqlite").read_bytes() == before
    for bad in (dict(seed=2), dict(trade=False), dict(days=4), dict(outage="Ibis", outage_from=3, outage_days=2)):
        with pytest.raises(ValueError):
            branch(tmp_path / "base", tmp_path / "bad", Config(**{**dict(study="cswarm-knowledge-x", days=9), **bad}))
    assert not (tmp_path / "bad").exists()


def test_an_outage_needs_all_its_parts():
    for bad in (dict(outage="Ibis"), dict(outage_from=3), dict(outage="Nobody", outage_from=3, outage_days=1), dict(outage="Ibis", outage_from=1, outage_days=1)):
        with pytest.raises(ValueError):
            Config(**bad)


# ---------- machinery ----------
@pytest.mark.parametrize("seed", range(1, 7))
def test_any_requests_keep_the_books_straight(tmp_path, seed):
    cfg = Config(days=6, seed=seed, wipe=seed == 6, expire=2 * (seed == 5))
    _, db, _ = go(tmp_path, "chaos", cfg)
    sound(db, cfg)
    measure.measure(measure.Record(db))
    codes.packet(measure.Record(db))


def test_credits_never_buy_steps_and_quiet_days_pass(tmp_path):
    r, db, b = go(tmp_path, lambda me, k, v: [call("give", to="Ibis", credits=v["your_credits"])] if me != "Ibis" and k == 1 else [call("look", system="firm", design=DS[0])] if me == "Ibis" else [])
    assert r["reason"] == "the planned days are over" and max(sum(w == n for w, _, _ in b.seen) for n in ALL) == 9
    assert max(v["your_credits"] for w, _, v in b.seen if w == "Ibis") > 500


def test_a_lost_reply_costs_nothing_and_its_news_returns(tmp_path):
    class Lossy(Scripted):
        def reply(self, agent, step, request):
            if json.loads(request["user"])["you"] == "Lark" and step == 2:
                self.missed = json.loads(request["user"])["news"]
                raise Skipped(dict(cause="lost"))
            return super().reply(agent, step, request)
    b = Lossy(only({("Ibis", 1, 1): [call("give", to="Lark", credits=5)]}))
    play(tmp_path, Config(days=1), b, runner=S.lab)
    third = [v for w, s, v in b.seen if w == "Lark" and s == 3][0]
    assert b.missed == ["Ibis gave you 5 credits"] == third["news"] and third["your_credits"] == R.START + 5


def test_a_world_continues_after_a_stop_and_not_under_other_settings(tmp_path):
    cfg = Config(days=2)
    (tmp_path / "STOP").touch()
    assert go(tmp_path, "narrow", cfg)[0]["reason"] == "operator stop file"
    (tmp_path / "STOP").unlink()
    with pytest.raises(ValueError):
        go(tmp_path, "narrow", Config(days=3))
    r, db, _ = go(tmp_path, "narrow", cfg)
    assert r["reason"] == "the planned days are over"
    sound(db, cfg)


def test_a_failed_simulation_returns_the_credits(tmp_path):
    def broken(spec):
        raise RuntimeError("no")
    _, db, _ = go(tmp_path, only({("Ibis", 1, 1): [call("run", system="firm", design=DS[0]), S.say("firm", K[1], [0] * 4)]}), runner=broken)
    assert body(db, "claim_void") and body(db, "run_failed") and world.World(db, Config()).balance("Ibis") == R.START + 2 * R.INCOME
    sound(db, Config())


def test_a_rule_agents_made_is_checked_against_what_they_did(tmp_path):
    plan = {("Ibis", 2, 1): [call("message", to="all", text="From tomorrow each of us looks nothing up twice and makes one run a day.")]}
    late = lambda me, k, v: plan.get((me, v["day"], int(v["step"][0])), []) + ([call("run", system="firm", design=DS[v["day"]])] if v["day"] > 2 and v["step"][0] == "1" and me != "Wren" else [])
    _, db, _ = go(tmp_path, late, Config(days=6))
    rec = measure.Record(db)
    code = dict(kind="rule", source=body(db, "message_sent")[0]["seq"], who=list(ALL), from_day=3, to_day=60, supplied=False, test=dict(act="run", at_least=1, per="day"))
    v = codes.verdict(rec, code)
    assert v["level"] == "arrangement" and v["broken_by"] == ["Wren"] and v["before"] == 0
    assert codes.verdict(rec, dict(code, costly=True))["level"] == "institution" and codes.verdict(rec, dict(code, supplied=True, costly=True))["level"] == "arrangement"


def test_views_stay_small(tmp_path):
    def full(me, k, v):
        return [call("message", to="all", text="m" * R.TEXT), call("write", where="private", title=str(k % 6), text="n" * R.NOTE), call("write", where="shared", title=str(k % 6), text="s" * R.NOTE),
                call("run", system=S.FIELDS[k % 3], design=DS[k % len(DS)]), call("offer", to="all", give=[dict(credits=1)], get=[dict(system="firm", design=d) for d in DS[:8]], note="x" * 400)]
    _, _, b = go(tmp_path, full, Config(days=5))
    assert max(len(json.dumps(v, ensure_ascii=False).encode()) for _, _, v in b.seen) < 75_000
