"""The GPT-5.4 replication: what is matched, that every trade tool works on its live path, and what the smaller allowance does. Fake provider, no network."""
from dataclasses import asdict
import time

import pytest

from compute_economy import __main__ as cli, config, fixture, install_grant, live, prompts, store
from compute_economy.test_economy import sound
from compute_economy.test_live import LIVE, MODELS, _with_lab, env  # noqa: F401
from continuous_swarm import models
from continuous_swarm.fixture import call
from economy_gpt54 import __main__ as gpt54, compare, live as owner

CFG = cli.STUDIES["gpt54"]


def go(env, p, live=live, install=install_grant.main):
    env.monkeypatch.setattr(LIVE.cs, "REFRESH", 0)
    install(["gpt54", "--approved-version", config.version(), "--approved-config", CFG.digest(), *LIVE.FLAGS, "--large-group-allowance-verified"],
                       home=env.home, now=time.time())
    env.clock[0] += 1
    env.monkeypatch.setattr(LIVE.live, "request", p)
    env.monkeypatch.setattr(models, "request", lambda path, key, org, project=None, body=None, timeout=30: p(path, key, org, project, body))
    return live.run(CFG, env.home, env.out, clock=time.time)


@pytest.fixture(autouse=True)
def lab(monkeypatch):
    monkeypatch.setattr(live.Engine, "__init__", _with_lab(live.Engine.__init__))


def test_only_the_model_and_the_name_differ_from_the_pilot():
    a, b = asdict(cli.PILOT), asdict(CFG)
    assert {k for k in a if a[k] != b[k]} == {"model", "study"} and b["model"] == models.LARGE and b["effort"] == "high"
    assert config.version() == "9e82cc08e4e00b192e06b460d42ae0c828d328752970a7101eb6311a9a22f55e"
    assert all(prompts.system(cli.PILOT, n) == prompts.system(CFG, n) for n in CFG.names())


@pytest.mark.parametrize("release", ["delivery", "certified", "correct"])
def test_every_contract_type_completes_on_the_live_path(env, release):
    traders = fixture.Traders(release=release)
    p = MODELS.Reported(lambda *a: traders(*a), model=CFG.model, lag=.3)
    assert go(env, p)["reason"] == "quiescent" and {b["model"] for b in p.bodies} == {models.LARGE}
    db = store.v1.connect(env.out / "organization.sqlite")
    sound(db)
    db.close()
    rows, _, pairs = compare.measure(env.out)
    assert rows["Accuracy"]["Right / wrong / unanswered of 30"] == "30 / 0 / 0" and rows["Completed trades"]["of which paid"] > 5 and pairs
    assert rows["Duplicated expenditure (credits)"]["Setups beyond the first in a market"] < 480


def test_a_message_wakes_a_sleeper_and_leads_to_a_contract_and_a_payment(env):
    """A2 asks, A1 answers and offers, A2 accepts, A1 delivers, A2 also tips. A3's public offer reaches A4, who is awake later."""
    did = set()

    def once(key, *calls):
        return [] if key in did else did.add(key) or list(calls)

    def play(me, k, view):
        new = [n["object"] for n in view["new"] if isinstance(n.get("object"), dict)]
        if me == "A2" and k == 2:
            return once("ask", call("message", to="A1", text="Which markets have you set up?"))
        for o in new:
            if me == "A1" and o["id"][0] == "M":
                return once("offer", call("message", to="A2", text="loose", reply_to=o["id"]), call("offer", role="sell", to="A2", text="a number", price=5, release="delivery"))
            if me == "A2" and o["id"][0] == "K" and o["status"] == "offered":
                return once("accept", call("accept", contract=o["id"]))
            if me == "A1" and o["id"][0] == "K" and o["status"] == "accepted":
                return once("deliver", call("deliver", contract=o["id"], text="here", value=.5))
            if me == "A2" and o["id"][0] == "K" and "delivery" in o:
                return once("tip", call("pay", to="A1", amount=3))
        if me == "A3":
            return once("public", call("offer", role="sell", to="any", text="measurements in noisy", price=9, release="delivery")) or [call("finish")]
        if me == "A4" and view["open_offers_to_anyone"]:
            return once("take", call("accept", contract=view["open_offers_to_anyone"][0].split(" ", 1)[0])) or [call("finish")]
        return [call("note", section="s", text="x")] if me == "A2" and k == 1 else [call("finish")]
    go(env, MODELS.Reported(play, model=CFG.model, lag=.3))
    r = compare.measure(env.out)[0]
    assert {"ask", "offer", "accept", "deliver", "tip", "public", "take"} == did
    assert (r["Completed trades"]["Contracts delivered"], r["Completed trades"]["Credits paid directly"], r["Attempted negotiation"]["Offers accepted"], r["Attempted negotiation"]["Replies"]) == (1, 3, 2, 1)
    assert r["Attempted negotiation"]["Trade calls refused by the system"] == 0


def test_the_daily_limit_pauses_the_run_and_the_next_day_continues_it(env):
    talk = lambda who, k, view: [call("note", section=f"s{k % 5}", text="x" * 950), call("message", to="all", text="y" * 1100)]
    p, used = MODELS.Reported(talk, model=CFG.model, lag=1.), []
    for _ in range(5):
        p.used = 0                              # the provider's report starts again each UTC day
        r = go(env, p)
        used.append(p.used)
        assert p.used <= models.LARGE_CAP / 2
        if r["reason"] != "daily budget reached":
            break
        env.clock[0] += 86400
    assert r["reason"] in ("lifetime budget reached", "every agent used its share") and sum(used) == r["tokens"] <= CFG.budget and used[0] > 385_000
    db = store.v1.readonly(env.out / "organization.sqlite")
    assert db.execute("SELECT count(*) FROM questions").fetchone()[0] == 30 and db.execute("SELECT count(*) FROM entries WHERE kind='endowment'").fetchone()[0] == 5
    db.close()
    print(used, r)


def test_it_needs_the_smaller_allowance_confirmed_and_its_own_grant(env, monkeypatch):
    with pytest.raises(SystemExit, match="1,000,000"):
        gpt54.main(["grant", "--approved-version", config.version(), "--approved-config", CFG.digest(), *LIVE.FLAGS])
    monkeypatch.setattr(owner, "run", lambda cfg: pytest.fail("ran"))
    for bad in (["run"], ["trade"], []):
        with pytest.raises(SystemExit):
            gpt54.main(bad)


def test_the_kept_baseline_is_the_mini_run():
    r = compare.measure(compare.BASE)[0]
    assert r["Compute (read first)"]["Tokens used"] == "390,172" and r["Compute (read first)"]["Steps"] == 73 and r["Net credits"]["Sum"] == 1122


TALK = lambda who, k, view: [call("note", section=f"s{k % 5}", text="x" * 950), call("message", to="all", text="y" * 1100)]


def test_the_owner_policy_finishes_in_one_day_and_prints_use(env, capsys):
    p = MODELS.Reported(TALK, model=CFG.model, lag=1.)
    r = go(env, p, owner, gpt54.grant)
    assert r["reason"] in ("lifetime budget reached", "every agent used its share") and 1_050_000 < r["tokens"] == p.used <= CFG.budget
    assert "OpenAI reports" in capsys.readouterr().out and f"{p.used:,}" in owner.report(CFG, env.home, time.time())


def test_a_paused_run_continues_the_same_day_under_the_owner_policy(env):
    p = MODELS.Reported(TALK, model=CFG.model, lag=1.)
    first = go(env, p)
    assert first["reason"] == "daily budget reached"
    said = []
    assert owner.preflight(CFG, env.home, time.time, said.append), said
    env.clock[0] += 60
    assert go(env, p, owner, gpt54.grant)["tokens"] == p.used > first["tokens"]
    db = store.v1.readonly(env.out / "organization.sqlite")
    assert db.execute("SELECT count(*) FROM questions").fetchone()[0] == 30
    db.close()


@pytest.mark.parametrize("what", [dict(cost="0.01"), dict(outside=400_000)])
def test_a_charge_or_unexplained_use_still_stops_it_midway(env, what):
    p = MODELS.Reported(None, model=CFG.model, lag=1.)

    def talk(who, k, view):
        if len(p.bodies) > 8:
            vars(p).update(what)
        return TALK(who, k, view)
    p.script = talk
    with pytest.raises(RuntimeError):
        go(env, p, owner, gpt54.grant)
    assert 8 < len(p.bodies) < 20 and LIVE.rows(env, "SELECT count(*) FROM events WHERE kind='halt'")[0][0] == 1
    assert not owner.preflight(CFG, env.home, time.time, lambda x: None)


def test_a_grant_for_the_old_rule_is_refused(env):
    p = MODELS.Reported(TALK, model=CFG.model)
    with pytest.raises(ValueError, match="policy"):
        go(env, p, owner)
    assert not p.bodies
