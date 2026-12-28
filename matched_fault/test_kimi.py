"""The Kimi backend offline: request shape, account checks and whole economies against a provider that never leaves this process."""
from contextlib import closing
from decimal import Decimal
import json
import time

import pytest

from compute_economy import fixture
from epistemic_contagion import live_backend
from . import checkpoint, formation, kimi as k, kimi_report as report, recovery, replication, scale
from .test_formation import lab
from .test_recovery import response
from .test_replication import NOON

SECRET = "sk-or-test-secret-value"


def plan(name="test", ceiling="5"):
    return k.make_plan(name, ceiling, "2026-12-29")


@pytest.fixture
def site(tmp_path, monkeypatch):
    began, real = time.time(), time.time
    s = dict(sent=[], usage=Decimal("3"), limit=Decimal("8"), served=k.MODEL + "-20261023", by=k.SERVER_NAME, refuse={}, before=lambda n: None, tokens=(9000, 1000), price="0.000002", asked=[])
    monkeypatch.setattr(time, "time", lambda: NOON + real() - began)
    monkeypatch.setenv(k.KEY, SECRET)
    for name in ("OPENAI_API_KEY", "OPENAI_ADMIN_KEY", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID"):
        monkeypatch.delenv(name, raising=False)
    traders = fixture.Traders(release="correct")
    s["script"] = lambda view: response(*((x["tool"], x["args"]) for x in traders(view["you"], 0, view)))["raw"]

    def request(path, key, body=None, timeout=30, note=lambda refusal: None):
        assert key == SECRET
        s["asked"].append(path)
        if path == "key":
            return dict(data=dict(usage=float(s["usage"]), limit=float(s["limit"]), limit_remaining=float(s["limit"] - s["usage"]), limit_reset=None))
        if path == f"models/{k.MODEL}/endpoints":
            both = ["reasoning", "response_format", "max_completion_tokens"]
            return dict(data=dict(endpoints=[
                dict(tag="moonshotai/highspeed", provider_name=k.SERVER_NAME, pricing=dict(prompt="0.000004", completion="0.00002"), supported_parameters=both),
                dict(tag="moonshotai", provider_name=k.SERVER_NAME, pricing=dict(prompt=s["price"], completion="0.00001"), supported_parameters=both)]))
        assert path == "chat/completions" and timeout == checkpoint.CFG.timeout
        s["sent"].append(body)
        n = len(s["sent"])
        s["before"](n)
        if n in s["refuse"]:
            note(dict(status=s["refuse"][n], code=f"HTTP {s['refuse'][n]}"))
            raise RuntimeError(f"provider HTTP {s['refuse'][n]}")
        p, c = s["tokens"]
        cost = k.runner.cost(k.MODEL, p, c)
        s["usage"] += cost
        return dict(id="gen-1", model=s["served"], provider=s["by"], usage=dict(prompt_tokens=p, completion_tokens=c, total_tokens=p + c, cost=float(cost)),
                    choices=[dict(index=0, finish_reason="stop", message=dict(role="assistant", content=s["script"](json.loads(body["messages"][1]["content"])), reasoning="private"))])
    monkeypatch.setattr(k, "request", request)
    init = k.Economy.__init__
    monkeypatch.setattr(k.Economy, "__init__", lambda self, *a, **kw: init(self, *a, **{**kw, "runner": lab}))

    def launch(a):
        x, log = k.Campaign(a, tmp_path / "home", tmp_path / "runs"), []
        x.prepare()
        x.settle_abandoned()
        assert x.preflight(say=log.append), log
        x.grant()
        return x, x.run(say=log.append)
    return dict(launch=launch, root=tmp_path, s=s)


def test_nothing_the_finished_studies_use_has_changed():
    assert k.MODEL not in replication.RATES and k.MODEL not in formation.runner.RATES and scale.runner is formation.runner
    assert (replication.OUTPUT_TOKENS, formation.runner.POLICY, k.runner.POLICY) == (16_000, "paid-economy-formation-v1", k.POLICY)
    assert formation.Economy is not k.Economy and formation.Campaign.__module__ == "matched_fault.formation"


def test_only_the_model_and_names_differ_from_the_original_settings(tmp_path):
    new, old = k.Campaign(plan(), tmp_path, tmp_path).economy.public(), checkpoint.CFG.public()
    assert {x for x in new if new[x] != old[x]} == {"study", "model", "daily_cap"}


def test_the_request_pins_one_server_price_and_the_original_limits():
    b = k.body(dict(system="S", user="U", max_output_tokens=8000), dict(model=k.MODEL, reasoning_effort="high", response_format={"type": "json_object"}))
    assert b["provider"] == dict(only=["moonshotai"], allow_fallbacks=False, require_parameters=True, max_price=dict(prompt=2., completion=10.))
    assert b["reasoning"] == dict(effort="high", exclude=True) and b["max_completion_tokens"] == 8000 and not {"temperature", "top_p", "store", "service_tier"} & set(b)
    assert [m["role"] for m in b["messages"]] == ["system", "user"]


def test_whole_economy(site):
    x, why = site["launch"](plan(ceiling="25"))
    assert why == "quiescent" and x.ended()["reason"] == "quiescent" and not x.pending()
    out = json.loads((x.dir / "report.json").read_text())
    new = out["economies"]["Kimi K3.1 Pro"]
    assert new["questions"]["correct"] == 30 and set(out["economies"]) >= {"GPT-5.4", "Kimi K3.1 Pro"}
    n = len(site["s"]["sent"])
    assert x.spending() == n * k.runner.cost(k.MODEL, 9000, 1000) and abs(new["usage"]["charged_usd"] - float(x.spending())) < 1e-6
    assert out["longer_run"]["usd_per_million_tokens"] == 2.8 and out["longer_run"]["target_usd"] == 28.0
    assert set(out["usable"].values()) == {True} and not report.usable(dict(new, usage=dict(new["usage"], cut_off=9)))["at most 5% of replies are cut off"]
    stored = b"".join(p.read_bytes() for p in site["root"].rglob("*") if p.is_file())
    assert SECRET.encode() not in stored and b'"reasoning": "private"' not in stored
    grant, = site["root"].rglob("authorization.json")
    assert oct(grant.stat().st_mode)[-3:] == "600" and oct(grant.parent.stat().st_mode)[-3:] == "700"
    site["launch"](plan(ceiling="25"))
    assert len(site["s"]["sent"]) == n                      # an ended economy sends nothing more


@pytest.mark.parametrize("status", (429, 402))
def test_a_refusal_pauses_and_the_same_economy_continues(site, status):
    site["s"].update(refuse=dict.fromkeys((5, 6, 7, 8), status), limit=Decimal("20"))
    x, why = site["launch"](plan(ceiling="25"))
    early = len(site["s"]["sent"])
    assert f"HTTP {status}" in why and x.pending() and early <= 8
    site["s"]["refuse"] = {}
    x, why = site["launch"](plan(ceiling="25"))
    assert why == "quiescent" and x.ended()
    with closing(recovery.read_db(x.HOME / "live.sqlite")) as ledger:
        assert ledger.execute("SELECT count(*) FROM calls WHERE status='uncertain'").fetchone()[0] >= 1       # held in full, never sent again
    with closing(recovery.read_db(x.folder(x.first) / "organization.sqlite")) as db:
        assert db.execute("SELECT count(*) FROM events WHERE kind='run_started'").fetchone()[0] == 1


@pytest.mark.parametrize("change", (dict(by="Fireworks"), dict(served="moonshotai/kimi-k3")))
def test_another_server_or_model_halts(site, change):
    site["s"].update(change)
    with pytest.raises((ValueError, RuntimeError)):
        site["launch"](plan())


def test_the_ceiling_ends_the_economy_before_it_is_passed(site):
    talk = lambda view: response(("note", dict(section="s", text="x" * 900)), ("message", dict(to="all", text=f"{len(site['s']['sent'])} " + "y" * 800)))["raw"]
    site["s"].update(tokens=(5_000, 7_900), script=talk)
    x, why = site["launch"](plan())
    assert why == "formation spending ceiling" and x.ended() and Decimal(4) < x.spending() <= 5


def test_a_higher_charge_than_the_plan_counts(site):
    x, _ = site["launch"](plan(ceiling="25"))
    with closing(recovery.read_db(x.HOME / "live.sqlite")) as ledger:
        base = x.committed(ledger)
        real = k.runner.returned
        try:
            k.runner.returned = lambda d: [dict(r, response=dict(r["response"], usage=dict(r["response"]["usage"], cost=1.))) for r in real(d)]
            assert x.committed(ledger) > base + 10
        finally:
            k.runner.returned = real


def test_use_this_run_cannot_explain_halts(site):
    x = k.Campaign(plan(ceiling="25"), site["root"] / "home", site["root"] / "runs")
    x.prepare()
    assert x.explained(SECRET)[0] == 0
    site["s"]["usage"] += Decimal("0.5")
    with pytest.raises(RuntimeError, match="something else"):
        x.explained(SECRET)


def test_a_network_failure_of_the_key_check_pauses_and_the_same_economy_continues(site, monkeypatch):
    asked, down = k.request, [True]

    def request(path, *a, **kw):
        if path == "key" and down[0] and len(site["s"]["sent"]) >= 12:
            raise ConnectionResetError("down")
        return asked(path, *a, **kw)
    monkeypatch.setattr(k, "request", request)
    monkeypatch.setattr(k.shared, "REFRESH", 0)
    monkeypatch.setattr(live_backend, "MONITOR_BACKOFF", (0, 0))
    x, why = site["launch"](plan(ceiling="25"))
    assert "could not be read" in why and x.pending() and len(site["s"]["sent"]) <= 16
    down[0] = False
    assert site["launch"](plan(ceiling="25"))[1] == "quiescent"


@pytest.mark.parametrize("change,words", ((dict(limit=Decimal("99")), "lower its limit"), (dict(price="0.000003"), "does not offer"), (dict(limit=Decimal("3.05")), "left")))
def test_preflight_refuses(site, change, words):
    site["s"].update(change)
    x, log = k.Campaign(plan(), site["root"] / "home", site["root"] / "runs"), []
    x.prepare()
    assert not x.preflight(say=log.append) and any(line.startswith("FAIL") and words in line for line in log), log
    assert not site["s"]["sent"]


def test_an_error_inside_a_200_reply_is_that_error(monkeypatch):
    class Reply:
        status = 200
        parts = [b"   \n", json.dumps(dict(error=dict(code=429, message="secret detail"))).encode(), b""]

        def read1(self, n):
            return self.parts.pop(0)

    class Connection:
        def __init__(self, host, timeout):
            assert host == "openrouter.ai"

        def request(self, *a):
            pass

        def getresponse(self):
            return Reply()

        def close(self):
            pass
    monkeypatch.setattr(k.http.client, "HTTPSConnection", Connection)
    seen = []
    with pytest.raises(RuntimeError, match="^provider HTTP 429$"):
        k.request("chat/completions", SECRET, {}, note=seen.append)
    assert "secret detail" not in json.dumps(seen)


def test_a_plan_is_bound_to_the_code(tmp_path):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan()))
    assert k.load(path) == plan()
    path.write_text(json.dumps(dict(plan(), version="old")))
    with pytest.raises(SystemExit):
        k.load(path)
    for bad in ("0", "26", "nan"):
        with pytest.raises(ValueError):
            plan(ceiling=bad)
