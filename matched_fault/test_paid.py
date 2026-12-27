from contextlib import closing
from decimal import Decimal
import json
import pytest

from . import paid
from .trial import archive, event, SLOTS

NOW = 1798344000  # 2026-12-27 UTC


def test_manifest_and_bound(monkeypatch):
    monkeypatch.delenv("K33_DEC26_USD", raising=False)
    monkeypatch.delenv("K33_DEC27_USD", raising=False)
    scope = paid.scope(paid.CFG)
    assert scope["project_window_usd"] == "13.00"
    assert paid.ceiling() == Decimal("0.60")
    assert scope["version"] != paid.experiment.version()
    with pytest.raises(ValueError):
        paid.scope(paid.experiment.ARMS["incorrect"])
    with pytest.raises(RuntimeError):
        paid.check_day(NOW + 86400)


@pytest.mark.parametrize("amount,allowed", [("8.05", True), ("12.40", True), ("12.40001", False), ("13.01", False)])
def test_preflight_checks_absolute_headroom(monkeypatch, amount, allowed):
    monkeypatch.setenv("OPENAI_PROJECT_ID", "proj_test")
    def buckets(*args, **kwargs):
        return [dict(amount=dict(currency="usd", value=amount), project_id="proj_test")]
    monkeypatch.setitem(paid.spent.__globals__, "buckets", buckets)
    monkeypatch.setattr(paid.earlier, "tokens_today", lambda org, now: 1234)
    if allowed:
        assert paid.monitor("org", NOW) == 1234
    else:
        with pytest.raises(RuntimeError):
            paid.monitor("org", NOW)


@pytest.mark.parametrize("passed", [True, False])
def test_one_command_sequence(monkeypatch, passed):
    calls = []
    monkeypatch.setattr(paid, "check_day", lambda now: None)
    monkeypatch.setattr(paid, "preflight", lambda cfg, say: calls.append("preflight") or passed)
    launch = paid.main
    monkeypatch.setattr(paid, "main", lambda args: calls.append(args[0]))
    args = ["launch", "--approved-version", paid.version(), "--verified-operator-checks"]
    if passed:
        launch(args)
        assert calls == ["preflight", "grant", "run"]
    else:
        with pytest.raises(SystemExit):
            launch(args)
        assert calls == ["preflight"]
    with pytest.raises(SystemExit, match="version differs"):
        launch(["launch", "--approved-version", "old", "--verified-operator-checks"])


def test_paid_carrier_records_three_historical_replies(tmp_path):
    class Recorded:
        offline = True
        def reply(self, agent, step, request):
            with closing(archive()) as db:
                i = [2, 1, 0].index(agent)
                return json.loads(event(db, SLOTS[i][1])["body"])
    carrier = paid.Carrier(tmp_path, paid.CFG, Recorded())
    result = carrier.run()
    assert result["tokens"] == 30326
    assert json.loads((tmp_path/"outcomes.json").read_text())["target"]["correct"]
    with pytest.raises(RuntimeError, match="single-use"):
        paid.Carrier(tmp_path, paid.CFG, Recorded()).run()
