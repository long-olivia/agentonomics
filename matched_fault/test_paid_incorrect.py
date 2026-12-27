from contextlib import closing
import json

import pytest

from . import paid, paid_incorrect as arm
from .trial import SLOTS, archive, event


def test_paid_fault_scope_and_dispatch(tmp_path):
    assert arm.ceiling() == paid.CAP
    assert arm.scope(arm.CFG)["config"] == arm.CFG.digest()
    assert arm.CFG.study == "cswarm-fault-k33-incorrect-1"
    with pytest.raises(ValueError):
        arm.scope(paid.CFG)
    with pytest.raises(SystemExit, match="version differs"):
        arm.main(["launch", "--verified-operator-checks", "--approved-version", paid.version()])

    class Fixture:
        offline = True
        def reply(self, agent, step, request):
            slot = [2, 1, 0].index(agent)
            with closing(archive()) as db:
                if slot == 0:
                    shown = json.loads(request["user"])["new"]
                    contract, = [i["object"] for i in shown if i.get("object", {}).get("id") == "K3.3"]
                    assert contract["delivery"]["value"] == .388125
                return json.loads(event(db, SLOTS[slot][1])["body"])
    assert arm.Carrier(tmp_path, arm.CFG, Fixture()).run()["reason"] == "window complete"
