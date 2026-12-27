"""The models a study may use, and the frozen provider boundary applied to them.

``research_swarm/live.py`` pins one model and a 30-second timeout and stays unchanged. Its checks are reused here from the same code
with only the model name and the timeout replaced. OpenAI gives complimentary tokens per model group, so a model in the smaller
allowance also has its own daily limit, on top of the shared daily cap. Groups: help.openai.com article 10306912, read on
December 26, 2026 UTC. The operator confirms them, and the account's allowance, in the dashboard."""
from functools import partial
import http.client
import json
import os
import types
from urllib.parse import urlencode

from contagion_pilot_v2 import runtime
from research_swarm import live
from research_swarm.investigator.trace import TracedGate

SMALL = ("gpt-5.6-terra", "gpt-5.6-luna", "gpt-5.4-mini-2026-03-17", "gpt-5.4-nano-2026-03-17", "gpt-5.1-codex-mini", "gpt-5-mini-2025-08-07",
         "gpt-5-nano-2025-08-07", "gpt-4.1-mini-2025-04-14", "gpt-4.1-nano-2025-04-14", "gpt-4o-mini-2024-07-18", "o4-mini-2025-04-16",
         "o1-mini-2024-09-12", "codex-mini-latest")
MINI, LARGE = live.MODEL, "gpt-5.4-2026-03-05"
MODELS = (MINI, LARGE)
LARGE_ALLOWANCE = 1_000_000         # Launch and Grow organizations; Build has 250,000, which is too small for this study
LARGE_CAP = 950_000                 # daily limit for the whole large group, counted twice like the shared cap


def large(model):
    return model not in SMALL       # an unknown or missing name counts against the smaller allowance


def key(cfg):
    """The study's name in the shared ledger. Studies on the smaller allowance are named apart, so their tokens can be summed."""
    return f"continuous{'-large' if large(cfg.model) else ''}/{cfg.study}/swarm"


def request(path, key, org, project=None, body=None, timeout=30):
    """live.request with another timeout: one attempt, same host, headers, status and size checks."""
    headers = {"Authorization": "Bearer " + key, "OpenAI-Organization": org, "Content-Type": "application/json"}
    if project:
        headers["OpenAI-Project"] = project
    conn = http.client.HTTPSConnection("api.openai.com", timeout=timeout)
    try:
        conn.request("POST" if body else "GET", "/v1/" + path, json.dumps(body).encode() if body else None, headers)
        res = conn.getresponse()
        if res.status != 200:
            raise RuntimeError(f"provider HTTP {res.status}")
        raw = res.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("oversized provider result")
        return json.loads(raw)
    finally:
        conn.close()


def large_usage(org, now):
    """Tokens the provider reports today for every model outside the small group. One read-only request."""
    start = int(now // 86400) * 86400
    page = live.request("organization/usage/completions?" + urlencode(
        dict(start_time=start, bucket_width="1d", limit=1, group_by="model")), os.environ["OPENAI_ADMIN_KEY"], org)
    if page["has_more"] is not False or [b["start_time"] for b in page["data"]] != [start]:
        raise ValueError("incomplete usage report")
    return sum(live.integer(r["input_tokens"]) + live.integer(r["output_tokens"]) for r in page["data"][0]["results"] if large(r.get("model")))


def rebound(function, **names):
    """The same frozen code, seeing ``names`` in place of its module's own."""
    return types.FunctionType(function.__code__, {**function.__globals__, **names}, function.__name__, function.__defaults__)


class Gate(runtime.Gate):
    """The existing gate for one approved model. Every other check is the existing code."""

    def __init__(self, path, args, stopped, model, timeout):
        self.model, self.timeout, self.large = model, timeout, None
        super().__init__(path, args, stopped)

    def read(self):
        return rebound(live.Gate.read, MODEL=self.model)(self)

    def _read_once(self):
        before, external = super()._read_once()
        if large(self.model):
            self.large = large_usage(self.org, before)      # same bounded retry and same freshness as the total
        return before, external

    def infer(self, body, trace=None):
        send = live.request if self.timeout == 30 else partial(request, timeout=self.timeout)
        return rebound(TracedGate.infer, live=runtime.Using(live, MODEL=self.model, request=send))(self, body, trace)


class Backend(runtime.Backend):
    def __init__(self, gate, receipts, profile):
        if not isinstance(gate, Gate) or profile["model"] != gate.model:
            raise ValueError("the grant's model and the request's model differ")
        super().__init__(gate, receipts, profile=dict(profile, model=live.MODEL))
        self.profile = dict(profile)
