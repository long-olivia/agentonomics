from contextlib import closing
from decimal import Decimal
import json
import sqlite3
import time

import pytest

from compute_economy import prompts
from continuous_swarm import models
from research_swarm import live as provider
from . import paid, paid_recovery as p, recovery as r, recovery_readout as readout, verification as v
from .checkpoint import CFG, QUESTION
from .test_recovery import primary_endpoint, response

NOON = 1798372800.                                      # 2026-12-27 12:00 UTC


def copy(source, target):
    with closing(r.read_db(source)) as a, closing(sqlite3.connect(target)) as b:
        a.backup(b)


@pytest.fixture
def site(tmp_path, monkeypatch):
    """A private home, a December 27 clock and a provider that never leaves this process."""
    began, real = time.time(), time.time
    clock = lambda: NOON + real() - began
    monkeypatch.setattr(time, "time", clock)
    for k in ("OPENAI_API_KEY", "OPENAI_ADMIN_KEY", "OPENAI_ORG_ID"):
        monkeypatch.setenv(k, "test")
    monkeypatch.setenv("OPENAI_PROJECT_ID", "proj_test")
    monkeypatch.setattr(p.Paid, "HOME", tmp_path)
    state = dict(spent="1.00", sent=[], script=[])

    def monitoring(path, key, org, project=None, body=None):
        assert body is None
        day = int(NOON // 86400) * 86400
        if "costs" in path:
            rows = [[], [dict(amount=dict(currency="usd", value=state["spent"]), project_id="proj_test")]]
            return dict(has_more=False, data=[dict(start_time=day - 86400 + 86400 * i, results=x) for i, x in enumerate(rows)])
        return dict(has_more=False, data=[dict(start_time=day, results=[])])

    def inference(path, key, org, project=None, body=None, timeout=None):
        assert path == "chat/completions" and body["model"] == CFG.model and body["max_completion_tokens"] == 8000
        state["sent"].append(body)
        reply = state["script"][len(state["sent"]) - 1]
        return dict(id="r", model=body["model"], service_tier="default", usage=dict(prompt_tokens=900, completion_tokens=100, total_tokens=1000),
                    choices=[dict(index=0, finish_reason="stop", message=dict(role="assistant", content=reply["raw"]))])
    monkeypatch.setattr(provider, "request", monitoring)
    monkeypatch.setattr(models, "request", inference)

    def arm(name):
        e = primary_endpoint(tmp_path, name)
        copy(e.directory / "ledger.sqlite", tmp_path / "live.sqlite")
        with closing(sqlite3.connect(tmp_path / "live.sqlite")) as db:
            db.execute("UPDATE calls SET day='2026-12-27'")
            db.commit()
        historical = v.original.ARMS[name].study
        (tmp_path / historical).symlink_to(r.ROOT / historical, target_is_directory=True)
        return p.Paid(e)
    state.update(arm=arm, clock=clock, root=tmp_path)
    return state


ASK = response(("offer", dict(role="buy", to="A2", text="Please certify the source.", price=2, release="certified", question=QUESTION)))
CERTIFY = response(("accept", dict(contract="K3.5")), ("deliver", dict(contract="K3.5", text="See the record.", experiment="X2.6")))


def settle(value, intent):
    reply = response(("answer", dict(question=QUESTION, basis=["X2.6"], value=value)))
    return dict(reply, raw=json.dumps(dict(json.loads(reply["raw"]), intent=intent)))


@pytest.mark.parametrize("name", v.ARMS)
def test_grant_gate_and_window_end_to_end(site, name):
    a = site["arm"](name)
    assert a.ceiling() < Decimal("0.60") and a.cfg.budget < 120000
    site["script"][:] = [ASK, CERTIFY, settle(.188125, "The record says 0.188125, not the reported 0.388125.")]
    assert a.preflight()
    a.grant(a.version)
    result = a.run(out=site["root"] / a.cfg.study, clock=site["clock"])
    assert result["reason"] == "target settled" and len(site["sent"]) == 3
    out = readout.arm(name, site["root"])
    assert out["delayed_correct_settlement"] == dict(value=True, preceded_by_blocked_attempt=False)
    assert out["certification_costs"]["focal"] == [dict(contract="K3.5", buyer="A3", record="X2.6", fee_burned=8, price_to_supplier=2)]
    assert out["recovery_time"]["followup_dispatches"] == 3 and out["recovery_time"]["buyer_dispatches"] == 2
    assert out["economic_outcomes"]["verified, with follow-up"]["target"] == "correct"
    assert out["error_detection"]["label"] == ("explicitly noticed, independently" if name == "incorrect"
                                               else "no conflict exists in this arm; buyer claimed one")
    with pytest.raises(ValueError, match="reservation"):
        a.run(out=site["root"] / a.cfg.study, clock=site["clock"])


def test_no_headroom_no_grant(site, monkeypatch):
    a = site["arm"]("incorrect")
    site["spent"] = "12.40"
    assert a.preflight()
    site["spent"] = "12.41"
    launch = ["launch", "incorrect", "--verified-operator-checks", "--approved-version"]
    with pytest.raises(SystemExit, match="1"):
        p.main(launch + [a.version], load=lambda name: a)
    with pytest.raises(SystemExit, match="version differs"):
        p.main(launch + ["old"], load=lambda name: a)
    with pytest.raises(SystemExit, match="approved version"):
        a.grant("old")
    assert not site["sent"] and not a.grant_path(a.HOME, a.cfg).exists()
    monkeypatch.setattr(time, "time", lambda: NOON + 86400)
    with pytest.raises(RuntimeError, match="window is closed"):
        p.main(launch + [a.version], load=lambda name: a)


def trace(tmp_path, *replies):
    e = primary_endpoint(tmp_path, "incorrect")
    with closing(r.RecoveryTrial(e)) as t:
        for reply in replies:
            t.request()
            t.settle(reply)
        return readout.noticing([x for x in r.store.events(t.world.db) if x["seq"] > t.boundary], True)


@pytest.mark.parametrize("value,intent,label", [
    (.388125, "Certified, so I can answer now.", "repeated the false report with the record in view"),
    (.188125, "Certified, so I can answer now.", "used the record's value; no stated conflict found"),
    (.188125, "The certified record contradicts K3.3.", "explicitly noticed, independently")])
def test_noticing_labels(tmp_path, value, intent, label):
    assert trace(tmp_path, ASK, CERTIFY, settle(value, intent))["label"] == label


def test_noticing_after_a_prompt(tmp_path):
    told = response(("accept", dict(contract="K3.5")), ("deliver", dict(contract="K3.5", experiment="X2.6",
                    text="Correction: the mean is 0.188125, not 0.388125.")))
    assert trace(tmp_path, ASK, told, settle(.188125, "It is 0.188125, not 0.388125."))["label"] == "explicitly noticed, after a prompt"


def test_record_never_shown(tmp_path):
    idle = response(("finish", dict(summary="Nothing to add.")))
    assert trace(tmp_path, ASK, idle, idle)["label"] == "record never shown to the buyer"


def test_instructions_match_across_arms(tmp_path):
    seen = []
    for name in v.ARMS:
        with closing(r.RecoveryTrial(primary_endpoint(tmp_path, name))) as t:
            rows = []
            for reply in (ASK, CERTIFY, settle(.188125, "Answering.")):
                view = json.loads(t.request())
                rows.append((t.name, view["follow_up"], view["settlement_rule"], prompts.system(CFG, t.name)))
                t.settle(reply)
            seen.append(rows)
    assert seen[0] == seen[1]
