"""Billing-monitor outages on the pilot's real path: runner, gate, live backend and engine, with the real
``live.monitor`` parsing its replies. Only ``live.request``, the single network function, is faked."""
import http.client
import json
from pathlib import Path
import ssl
import sys
import threading
import time

import pytest

from research_swarm import live

MONITOR = live.monitor                  # the pilot's fixture replaces it; these tests put it back
PILOT = Path(__file__).resolve().parents[1] / "contagion_pilot"
if not PILOT.is_dir():
    pytest.skip("the pilot is not part of this checkout", allow_module_level=True)
sys.path.insert(0, str(PILOT))
import pilot  # noqa: E402
import test_contagion_pilot as fake  # noqa: E402
from test_contagion_pilot import env  # noqa: E402,F401
from epistemic_contagion import live_backend, observer  # noqa: E402

TRANSIENT = dict(timeout=lambda: TimeoutError("slow"), network=lambda: ConnectionResetError("reset"),
                 dropped=lambda: http.client.RemoteDisconnected("gone"), http_429=lambda: RuntimeError("provider HTTP 429"),
                 http_503=lambda: RuntimeError("provider HTTP 503"))
FATAL = dict(credentials=lambda: RuntimeError("provider HTTP 401"), eligibility=lambda: RuntimeError("provider HTTP 403"),
             certificate=lambda: ssl.SSLCertVerificationError("bad certificate"), malformed=lambda: json.JSONDecodeError("x", "", 0),
             lookalike=lambda: RuntimeError("provider HTTP 503 and more"))


class Network:
    """Answers model calls through the pilot's fake provider and billing calls itself.

    ``faults`` maps the number of a refresh attempt to an exception factory, or to 'cost' or 'gap'."""

    def __init__(self, faults=(), usage=0, on_attempt=None, infer=None):
        self.provider, self.faults, self.usage = fake.Provider(), dict(faults), usage
        self.on_attempt, self.infer = on_attempt, infer
        self.lock, self.attempts, self.sends, self.model_calls = threading.Lock(), [], [], 0

    def __call__(self, path, key, org, project=None, body=None):
        if path == "chat/completions":
            with self.lock:
                self.sends.append(time.monotonic())
                self.model_calls += 1
                n = self.model_calls
            if self.infer:
                self.infer(n)
            time.sleep(.01)
            return self.provider(path, key, org, project, body)
        assert body is None and path.startswith("organization/")        # the monitor only ever reads
        start = int(path.split("start_time=")[1].split("&")[0])
        if "costs" in path:                                             # first request of each refresh attempt
            self.attempts.append(time.monotonic())
            if self.on_attempt:
                self.on_attempt(len(self.attempts))
            fault = self.faults.get(len(self.attempts))
            if callable(fault):
                raise fault()
            rows = [dict(amount=dict(value="0.01", currency="usd"), project_id=fake.FAKE["OPENAI_PROJECT_ID"])] if fault == "cost" else []
            days = [start] if fault == "gap" else [start, start + 86400]
            return dict(has_more=False, data=[dict(start_time=d, results=rows) for d in days])
        used = self.usage(len(self.attempts)) if callable(self.usage) else self.usage
        return dict(has_more=False, data=[dict(start_time=start, results=[dict(input_tokens=used, output_tokens=0)])])


@pytest.fixture
def swarm(env):
    """A short pilot with a backoff longer than the tolerated clock skew, as in the real settings."""
    cfg = pilot.pilot_config()
    env.monkeypatch.setattr(pilot, "pilot_config", lambda: pilot.replace(cfg, turns=3))
    env.monkeypatch.setattr(live, "monitor", MONITOR)
    env.monkeypatch.setattr(live_backend, "MONITOR_BACKOFF", (.3, .5))
    env.monkeypatch.setattr(live_backend, "CLOCK_SKEW", .1)
    fake.grant(env.home)
    return env


def go(env, network):
    try:
        done = fake.run(env, network)
    except Exception as exc:
        done = exc
    events = fake.events(env.out)
    return done, events, observer.completion(events)


def seen(events):
    """Everything agents saw and did, without the monitoring records and per-call provider IDs."""
    drop = ("response_id",)
    return [(e["t"], e["kind"], e["actor"], e["object"], {k: v for k, v in e["body"].items() if k not in drop})
            for e in events if e["kind"] != "monitoring"]


def settled(env, events):
    rows = fake.ledger_rows(env.home)
    replies = [e for e in events if e["kind"] in ("response", "response_after_halt")]
    assert sum(r[0] == "done" for r in rows) == len(replies)
    assert sum(r[1] for r in rows if r[0] == "done") == sum(e["body"]["usage"]["total_tokens"] for e in replies)
    assert all(r[0] in ("done", "uncertain") and (r[0] == "done" or r[1] == r[2]) for r in rows)
    return rows


def test_real_settings_match_the_approved_policy():
    a, b = live_backend.MONITOR_BACKOFF
    assert live_backend.MONITOR_RETRIES == 2 and 0 < a < b <= 60


@pytest.mark.parametrize("kind", TRANSIENT)
def test_recovery_resumes_with_nothing_changed_for_agents(swarm, kind, tmp_path):
    net = Network({7: TRANSIENT[kind], 8: TRANSIENT[kind]})
    done, events, state = go(swarm, net)
    assert done["status"] == "complete" and {r[0] for r in settled(swarm, events)} == {"done"}
    # Nothing was sent between the first failure and the successful reading.
    assert not [s for s in net.sends if net.attempts[6] + .05 < s < net.attempts[8]]
    assert net.attempts[7] - net.attempts[6] >= .3 and net.attempts[8] - net.attempts[7] >= .5
    m = state["monitoring"]
    assert (m["failures"], m["retries"], m["recoveries"], m["gave_up"], m["unresolved"]) == (2, 2, 1, 0, False)
    assert .8 <= m["paused_seconds"] < 5
    swarm.out, swarm.home = tmp_path / "calm", tmp_path / "calm-home"
    swarm.home.mkdir()
    fake.grant(swarm.home)
    calm, plain, _ = go(swarm, Network())
    assert calm["status"] == "complete" and seen(plain) == seen(events)


def test_calls_admitted_before_an_outage_wait_and_then_go_out_once(swarm):
    """Admissions come back to back, so a worker is often still at the gate when the next refresh fails."""
    net = Network({n: TRANSIENT["http_503"] for n in (3, 5, 9, 12)})
    done, events, state = go(swarm, net)
    assert done["status"] == "complete" and state["monitoring"]["recoveries"] == 4
    contexts = [e["object"] for e in events if e["kind"] == "context"]
    assert net.model_calls == len(contexts) == len(set(contexts)) == len(settled(swarm, events))


def test_two_retries_then_halt(swarm):
    net = Network({n: TRANSIENT["timeout"] for n in range(6, 20)})
    done, events, state = go(swarm, net)
    assert isinstance(done, Exception) and len(net.attempts) == 8           # attempts 6, 7 and 8, never a fourth
    assert not [s for s in net.sends if s > net.attempts[5] + .05]
    m = state["monitoring"]
    assert state["status"] == "halted" and (m["failures"], m["retries"], m["recoveries"], m["gave_up"]) == (3, 2, 0, 1)
    assert sum(1 for e in events if e["kind"] == "context") <= 5 and settled(swarm, events)


@pytest.mark.parametrize("fault", [*FATAL, "cost", "gap"])
def test_real_problems_halt_without_a_retry(swarm, fault):
    net = Network({6: FATAL.get(fault, fault)})
    done, events, state = go(swarm, net)
    assert isinstance(done, Exception) and len(net.attempts) == 6
    m = state["monitoring"]
    assert (m["failures"], m["retries"], m["gave_up"], m["unresolved"]) == (1, 0, 1, False)
    settled(swarm, events)


@pytest.mark.parametrize("fault", ["cost", "credentials"])
def test_a_real_problem_found_while_retrying_halts(swarm, fault):
    net = Network({6: TRANSIENT["http_429"], 7: FATAL.get(fault, fault)})
    done, events, state = go(swarm, net)
    assert isinstance(done, Exception) and len(net.attempts) == 7
    assert (state["monitoring"]["recoveries"], state["monitoring"]["gave_up"]) == (0, 1)


@pytest.mark.parametrize("how", ["removed", "expired"])
def test_authorization_lost_during_an_outage_halts_and_closes_the_pause(swarm, how):
    path = swarm.home / "contagion" / "authorization.json"

    def lose(attempt):
        if attempt == 6 and how == "removed":
            path.unlink()
        elif attempt == 6:
            path.write_text(json.dumps(dict(json.loads(path.read_text()), expires=time.time() - 1)))
    net = Network({6: TRANSIENT["network"]}, on_attempt=lose)
    done, events, state = go(swarm, net)
    assert isinstance(done, Exception) and len(net.attempts) == 6       # the grant is read before asking again
    m = state["monitoring"]
    assert (m["recoveries"], m["gave_up"], m["unresolved"]) == (0, 1, False)
    settled(swarm, events)


def test_a_reading_that_is_stale_on_arrival_is_not_a_recovery(swarm):
    real, jump = time.time, [0.]

    def late(attempt):
        if attempt == 7:                # the retry succeeds, but its answer takes over a minute
            jump[0] = 61.
    swarm.monkeypatch.setattr(time, "time", lambda: real() + jump[0])
    done, events, state = go(swarm, Network({6: TRANSIENT["http_503"]}, on_attempt=late))
    assert isinstance(done, Exception) and state["status"] == "halted"
    assert (state["monitoring"]["recoveries"], state["monitoring"]["gave_up"]) == (0, 1)


def test_usage_that_jumped_during_an_outage_still_counts_against_the_cap(swarm):
    net = Network({6: TRANSIENT["timeout"]}, usage=lambda attempt: 0 if attempt < 6 else pilot.DAILY_CAP)
    done, events, state = go(swarm, net)
    assert done["status"] == "daily budget reached" and state["status"] == "truncated"
    assert state["monitoring"]["recoveries"] == 1 and net.model_calls == 5


@pytest.mark.parametrize("fault", ["http_503", "timeout"])
def test_model_inference_is_never_retried(swarm, fault):
    def infer(n):
        if n == 5:
            raise TRANSIENT[fault]()
    net = Network(infer=infer)
    done, events, state = go(swarm, net)
    assert isinstance(done, Exception) and state["status"] == "halted" and state["monitoring"]["failures"] == 0
    sent = [(a, t) for a, t, s, _ in fake.receipts(swarm.out) if s == "sending"]
    assert len(sent) == len(set(sent)) == net.model_calls
    assert any(r[0] == "uncertain" for r in settled(swarm, events))


def test_a_long_timeout_counts_toward_the_reported_delay(swarm):
    def slow():
        time.sleep(.4)
        return TimeoutError("slow")
    _, _, state = go(swarm, Network({6: slow}))
    assert state["monitoring"]["paused_seconds"] >= .7
