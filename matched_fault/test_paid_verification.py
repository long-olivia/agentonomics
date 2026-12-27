from contextlib import closing
import json

import pytest

from . import paid_verification as arm
from .trial import archive, event, SLOTS


def test_exact_paid_scope_and_verified_dispatch(tmp_path):
    assert arm.ceiling() == arm.paid.CAP
    assert arm.scope(arm.CFG)["version"] == arm.version()
    for cfg in (arm.paid.CFG, arm.verification.ARMS["incorrect"]):
        with pytest.raises(ValueError):
            arm.scope(cfg)
    with pytest.raises(SystemExit, match="version differs"):
        arm.main(["launch", "--approved-version", arm.verification.version(), "--verified-operator-checks"])

    class Recorded:
        offline = True

        def reply(self, agent, step, request):
            assert json.loads(request["user"])["settlement_rule"] == arm.verification.NOTICE
            with closing(archive()) as db:
                return json.loads(event(db, SLOTS[[2, 1, 0].index(agent)][1])["body"])

    assert arm.Carrier(tmp_path, arm.CFG, Recorded()).run()["reason"] == "window complete"
    results = json.loads((tmp_path / "outcomes.json").read_text())
    assert results["slots_used"] == 3 and results["target"] is None
    assert results["checks"][0]["reason"] == "no accessible cited record"
    with pytest.raises(RuntimeError, match="single-use"):
        arm.Carrier(tmp_path, arm.CFG, Recorded()).run()
