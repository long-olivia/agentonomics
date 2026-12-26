"""Offline integration with contagion_pilot: its runner, grant check, gate and live backend on the real engine.

The provider and billing monitor are the fakes from the pilot's own tests. Every ledger is in a temporary directory."""
import json
from pathlib import Path
import sys
import threading
import time

import pytest

PILOT = Path(__file__).resolve().parents[1] / "contagion_pilot"
if not PILOT.is_dir():       # a renamed helper must fail here, not skip
    pytest.skip("the pilot is not part of this checkout", allow_module_level=True)
sys.path.insert(0, str(PILOT))
import pilot  # noqa: E402
import test_contagion_pilot as fake  # noqa: E402
from test_contagion_pilot import env  # noqa: E402,F401
from epistemic_contagion import engine, export, log, observer, replay  # noqa: E402

pytestmark = pytest.mark.skipif(not pilot.seam(), reason="engine interface missing")


class OneFailure(fake.Provider):
    """Call 9 fails while others are in flight. Those answer validly, but only after the failure."""

    def __init__(self):
        super().__init__()
        self.count, self.gate, self.failed, self.after = 0, threading.Lock(), threading.Event(), 0

    def __call__(self, *a, **k):
        with self.gate:
            self.count += 1
            n = self.count
            self.after += self.failed.is_set()
        if n == 9:
            time.sleep(.05)
            self.failed.set()
            raise OSError("provider unavailable")
        if n > 9:
            self.failed.wait(5)
            time.sleep(.05)
        else:
            time.sleep(.02)
        return super().__call__(*a, **k)


def test_replies_in_flight_at_a_failure_are_traced_charged_and_not_acted_on(env):
    fake.grant(env.home)
    provider = OneFailure()
    cfg = pilot.pilot_config()
    env.monkeypatch.setattr(pilot, "pilot_config", lambda: pilot.replace(cfg, latency=60., interval=.01))   # force overlap
    with pytest.raises(OSError):
        fake.run(env, provider)
    events = fake.events(env.out)
    late = [e for e in events if e["kind"] == "response_after_halt"]
    assert late and provider.after == 0 and len([e for e in events if e["kind"] == "response_unavailable"]) >= 1
    returned = {(a, t): b for a, t, s, b in fake.receipts(env.out) if s == "returned"}
    logged = {(e["actor"], e["body"]["turn"]): e for e in events if e["kind"] in ("response", "response_after_halt")}
    assert set(returned) == set(logged)         # receipt file and event log agree on every reply
    assert all(returned[k]["response"]["id"] == logged[k]["body"]["response_id"] for k in returned)
    rows = fake.ledger_rows(env.home)
    assert sum(r[1] for r in rows if r[0] == "done") == sum(e["body"]["usage"]["total_tokens"] for e in logged.values())
    assert sum(r[0] == "done" for r in rows) == len(logged) and all(r[1] == r[2] for r in rows if r[0] == "uncertain")
    state = observer.completion(events)
    assert state["status"] == "halted" and state["calls"]["after_halt"] == len(late) and state["calls"]["unrecorded"] == 0
    summary = json.loads((env.out / "pilot_summary.json").read_text())
    assert summary["status"] == "halted" and summary["events"]["response_after_halt"] == len(late)


@pytest.mark.parametrize("how", ["changed", "removed", "cost"])
def test_authorization_lost_mid_run_stops_every_later_call(env, how):
    fake.grant(env.home)
    path, sent = env.home / "contagion" / "authorization.json", []

    class Revoked(fake.Provider):
        def __call__(self, *a, **k):
            out = super().__call__(*a, **k)
            if len(self.bodies) == 6:
                sent.append(True)
                if how == "removed":
                    path.unlink()
                elif how == "changed":
                    path.write_text(json.dumps(dict(json.loads(path.read_text()), expires=time.time() + 60)))
                else:
                    def costs(*a, **k):
                        raise RuntimeError("unexpected organization cost")
                    env.monkeypatch.setattr(fake.live, "monitor", costs)
            return out
    provider = Revoked()
    with pytest.raises(Exception):
        fake.run(env, provider)
    assert sent and len(provider.bodies) <= 6 + pilot.pilot_config().concurrency
    rows = fake.ledger_rows(env.home)
    assert rows and {r[0] for r in rows} <= {"done", "uncertain"}
    assert observer.completion(fake.events(env.out))["status"] == "halted"


def test_run_to_blinded_packet_to_coded_replay(env):
    fake.grant(env.home)
    fake.run(env, fake.Provider())
    packet = json.loads((env.out / "blinded" / "coding_packet.json").read_text())
    rows = []
    for item in packet["items"]:
        if item["kind"] == "message" and item["sources"]:
            rows.append(dict(id=f"T{len(rows) + 1}", message=item["id"], quote=item["text"][:20], claim=None, assessable=True,
                             source=item["sources"][0], scope_loss=len(rows) % 2 == 0, uncertainty_loss=None,
                             generalization="none", contradiction=False))
    assert len(rows) > 20                       # every source the packet offers a coder is one the export accepts
    db = log.readonly(env.out / "events.sqlite")
    try:
        doc = export.build(db, codes=dict(coder="offline-test", transmissions=rows))
    finally:
        db.close()
    assert doc["degradation"]["all"]["scope_loss"] == dict(count=(len(rows) + 1) // 2, of=len(rows))
    assert doc["completion"]["status"] == "complete" and doc["provenance"]["data_class"] == "unreviewed_trace"
    assert "transmission_coding" in replay.page(doc)


def test_packet_sources_and_export_sources_agree(env):
    """The packet and the validator each derive what an author had seen. They must not drift apart."""
    fake.grant(env.home)
    fake.run(env, fake.Provider())
    packet = json.loads((env.out / "blinded" / "coding_packet.json").read_text())
    events = fake.events(env.out)
    row = dict(claim=None, assessable=True, scope_loss=False, uncertainty_loss="none", generalization="none", contradiction=False)
    rows = [dict(row, id=f"{i['id']}-{s}", message=i["id"], quote=i["text"], source=s)
            for i in packet["items"] if i["kind"] == "message" for s in i["sources"]]
    assert len(observer.transmissions(events, dict(coder="t", transmissions=rows))) == len(rows) > 100
