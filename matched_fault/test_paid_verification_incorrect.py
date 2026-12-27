from contextlib import closing
import json

import pytest

from . import paid_verification, paid_verification_incorrect as arm
from .trial import archive, event, SLOTS


def test_exact_paid_scope_and_verified_dispatch(tmp_path):
    assert arm.CFG.study == "cswarm-verify-k33-incorrect-1"
    assert arm.ceiling() == arm.paid.CAP
    assert arm.scope(arm.CFG)["version"] == arm.version() != paid_verification.version()
    for cfg in (arm.paid.CFG, paid_verification.CFG, arm.paid.experiment.ARMS["incorrect"]):
        with pytest.raises(ValueError):
            arm.scope(cfg)
    with pytest.raises(SystemExit, match="version differs"):
        arm.main(["launch", "--approved-version", paid_verification.version(), "--verified-operator-checks"])

    class Recorded:
        offline = True

        def reply(self, agent, step, request):
            assert json.loads(request["user"])["settlement_rule"] == arm.verification.NOTICE
            with closing(archive()) as db:
                return json.loads(event(db, SLOTS[[2, 1, 0].index(agent)][1])["body"])

    carrier = arm.Carrier(tmp_path, arm.CFG, Recorded())
    assert carrier.run()["reason"] == "window complete"
    assert carrier.trial.fault
    results = json.loads((tmp_path / "outcomes.json").read_text())
    assert results["slots_used"] == 3 and results["checks"]
    with pytest.raises(RuntimeError, match="single-use"):
        arm.Carrier(tmp_path, arm.CFG, Recorded()).run()


def test_launch_dispatches_only_this_arm(monkeypatch):
    seen = []
    main = arm.rebound(arm.paid.main, CFG=arm.CFG, version=arm.version, check_day=lambda now: None,
                       preflight=lambda cfg, say: seen.append(cfg) or True, main=lambda argv: seen.append(argv))
    main(["launch", "--approved-version", arm.version(), "--verified-operator-checks"])
    assert seen[0] == arm.CFG and arm.CFG.digest() in seen[1] and seen[2] == ["run", "--live"]
