"""Trusted provider boundary. No tools, remote URLs, credentials or admin data in agent context."""
import http.client
import json
import os
import time
from decimal import Decimal
from urllib.parse import urlencode

MODEL = "gpt-5.4-mini-2026-03-17"
OUTPUT = 768
MAX_DAILY = 7_000_000


def request(path, key, org, project=None, body=None):
    headers = {"Authorization": "Bearer " + key, "OpenAI-Organization": org,
               "Content-Type": "application/json"}
    if project:
        headers["OpenAI-Project"] = project
    conn = http.client.HTTPSConnection("api.openai.com", timeout=30)
    try:
        conn.request("POST" if body else "GET", "/v1/" + path,
                     json.dumps(body).encode() if body else None, headers)
        res = conn.getresponse()
        if res.status != 200:
            raise RuntimeError(f"provider HTTP {res.status}")
        raw = res.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("oversized provider result")
        return json.loads(raw)
    finally:
        conn.close()


def integer(value):
    if type(value) is not int or value < 0:
        raise ValueError("invalid usage")
    return value


def monitor(org, now, acknowledged_cost=None):
    start = int(now // 86400) * 86400
    key = os.environ["OPENAI_ADMIN_KEY"]
    def buckets(path, since, limit, group_by=None):
        params = {"start_time": since, "bucket_width": "1d", "limit": limit}
        if group_by:
            params["group_by"] = group_by
        page = request("organization/" + path + "?" + urlencode(params), key, org)
        if page["has_more"] is not False or not isinstance(page["data"], list):
            raise ValueError("incomplete monitoring window")
        by_start = {b["start_time"]: b for b in page["data"]}
        if len(by_start) != len(page["data"]) or set(by_start) != set(range(since, start + 1, 86400)):
            raise ValueError("missing monitoring bucket")
        for bucket in by_start.values():
            if not isinstance(bucket["results"], list):
                raise ValueError("malformed monitoring results")
            for row in bucket["results"]:
                yield bucket["start_time"], row
    # Include yesterday so a delayed overnight charge also interrupts admission.
    project = os.environ["OPENAI_PROJECT_ID"]
    if not project.startswith("proj_"):
        raise ValueError("invalid project ID")
    # An operator may acknowledge one exact, project-specific historical daily
    # total in the immutable authorization grant. Never learn a baseline from
    # the provider automatically, or net against refunds or other projects.
    expected_costs = {start - 86400: Decimal(0), start: Decimal(0)}
    if acknowledged_cost is not None:
        if (type(acknowledged_cost) is not dict
                or set(acknowledged_cost) != {"project", "day", "amount"}
                or acknowledged_cost["project"] != project
                or type(acknowledged_cost["day"]) is not int
                or acknowledged_cost["day"] < 0
                or acknowledged_cost["day"] % 86400
                or acknowledged_cost["day"] > start
                or type(acknowledged_cost["amount"]) is not str):
            raise ValueError("invalid historical cost acknowledgment")
        baseline = Decimal(acknowledged_cost["amount"])
        if not baseline.is_finite() or baseline <= 0:
            raise ValueError("invalid historical cost amount")
        if acknowledged_cost["day"] in expected_costs:
            expected_costs[acknowledged_cost["day"]] = baseline
    observed_costs = dict.fromkeys(expected_costs, Decimal(0))
    for day, row in buckets("costs", start - 86400, 2, "project_id"):
        amount = row["amount"]
        value = Decimal(str(amount["value"]))
        billed_project = row.get("project_id")
        if amount["currency"].lower() != "usd" or not value.is_finite() or value < 0:
            raise RuntimeError("invalid billing amount")
        if billed_project == project:
            observed_costs[day] += value
        elif value and not (
            isinstance(billed_project, str) and billed_project.startswith("proj_")
        ):
            raise RuntimeError("unattributed cost observed")
    if observed_costs != expected_costs:
        raise RuntimeError("swarm cost differs from authorized historical baseline")
    return sum(integer(r["input_tokens"]) + integer(r["output_tokens"])
               for _, r in buckets("usage/completions", start, 1))


class Gate:
    def __init__(self, path, args, stopped):
        self.path, self.args, self.stopped = path, args, stopped
        self.org = os.environ["OPENAI_ORG_ID"]
        self.project = os.environ["OPENAI_PROJECT_ID"]
        self.key = os.environ["OPENAI_API_KEY"]
        self.initial = self.read()
        self.external = None
        self.checked = 0

    def read(self):
        g = json.loads(self.path.read_text())
        now = time.time()
        expected = dict(model=MODEL, organization=self.org, project=self.project,
                        study=self.args.study, arm=self.args.arm, agents=self.args.agents, budget=self.args.budget,
                        daily_cap=self.args.daily_cap, eligible=True, sharing_verified=True,
                        unattended=True)
        if any(type(g.get(k)) != type(v) or g[k] != v for k,v in expected.items()):
            raise ValueError("authorization scope mismatch")
        if not self.stopped < g["issued"] <= now < g["expires"] <= g["issued"] + 86400:
            raise ValueError("authorization needs renewal")
        return g

    def authorized(self):
        if self.read() != self.initial:
            raise RuntimeError("authorization changed")

    def refresh(self):
        self.authorized()
        before = time.time()
        baseline = self.initial.get("acknowledged_cost")
        try:
            external = (monitor(self.org, before, baseline) if baseline is not None
                        else monitor(self.org, before))
        except Exception:
            self.external = None
            self.checked = 0
            raise
        self.external = external
        self.checked = before

    def ready(self, now):
        self.authorized()
        if self.external is None or not (0 <= now-self.checked < 60 and now//86400 == self.checked//86400):
            raise RuntimeError("monitor readings expired")
        return self.external

    def infer(self, body):
        self.ready(time.time())
        res = request("chat/completions", self.key, self.org, self.project, body)
        if res["model"] != MODEL:
            raise ValueError("unexpected model")
        usage = res["usage"]
        total = integer(usage["total_tokens"])
        if not total or total != integer(usage["prompt_tokens"]) + integer(usage["completion_tokens"]):
            raise ValueError("incomplete token receipt")
        return res["choices"][0]["message"]["content"], total
