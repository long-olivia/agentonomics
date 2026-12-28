"""Stage 1 of the consolidated programme: the original five-agent compute economy with Kimi K3.1 Pro, served by Moonshot AI through OpenRouter.

  python3 -B -m matched_fault.kimi plan NAME --ceiling-usd 5 --last-day YYYY-MM-DD      offline
  python3 -B -m matched_fault.kimi check PLAN                                          offline
  python3 -B -m matched_fault.kimi launch PLAN                                         operator only, billed; also resumes
  python3 -B -m matched_fault.kimi report PLAN                                         offline

The economy, scheduler, ledger, reservations, receipts and resume path are formation.py's, unchanged, through private copies. Only the provider boundary is
new. No fault is ever injected. Kimi has a ledger of its own (state/openrouter), so its tokens cannot hide unexplained use of the OpenAI project."""
import argparse
from contextlib import closing
from decimal import Decimal
import fcntl
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import re
import signal
import sys
import tempfile
import threading
import time

from contagion_pilot_v2 import runtime
from contagion_pilot_v2.runtime import Using
from continuous_swarm import live as shared, models
from continuous_swarm.engine import Stop
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import rebound
from epistemic_contagion import live_backend
from research_swarm import live as provider, store as ledger_store
from research_swarm.investigator.trace import TracedGate
from . import formation as original, recovery
from .checkpoint import CFG

HERE = Path(__file__).resolve().parent
KEY = "OPENROUTER_API_KEY"
MODEL, SERVER, SERVER_NAME = "moonshotai/kimi-k3.1-pro", "moonshotai", "Moonshot AI"
# USD per million tokens: openrouter.ai/moonshotai/kimi-k3.1-pro, read December 28, 2026 UTC. Every prompt token counts at the full input price. A cache
# read costs less and a five-minute cache write costs the same (platform.kimi.ai, context caching), so this is an upper bound.
RATES = {MODEL: ("2.00", "10.00")}
POLICY = "paid-kimi-economy-v1"
SLACK = Decimal("0.02")                 # rounding allowed between the key's reported use and this run's own receipts
SOURCES = ("kimi.py", "kimi_report.py")


def request(path, key, body=None, timeout=30, note=lambda refusal: None):
    """One attempt, never repeated. Error bodies are dropped, except for the status. An error inside an HTTP 200 reply counts as that error."""
    conn, end = http.client.HTTPSConnection("openrouter.ai", timeout=timeout), time.monotonic() + timeout
    try:
        conn.request("POST" if body else "GET", "/api/v1/" + path, json.dumps(body).encode() if body else None,
                     {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        res = conn.getresponse()
        if res.status != 200:
            note(dict(status=res.status, code=f"HTTP {res.status}"))
            raise RuntimeError(f"provider HTTP {res.status}")
        raw = b""
        while part := res.read1(65536):         # OpenRouter may send blanks to keep a slow reply open, so the limit covers the whole reply
            raw += part
            if len(raw) > 2_000_000:
                raise ValueError("oversized provider result")
            if time.monotonic() > end:
                raise TimeoutError("the reply took too long")
    finally:
        conn.close()
    out = json.loads(raw)
    if isinstance(out, dict) and "error" in out and not out.get("choices"):
        code = out["error"].get("code") if isinstance(out["error"], dict) else None
        code = code if type(code) is int and 400 <= code <= 599 else 502
        note(dict(status=code, code=f"HTTP {code} inside a 200 reply"))
        raise RuntimeError(f"provider HTTP {code}")
    return out


def body(asked, profile):
    """The original request in OpenRouter's terms: same two messages, JSON reply, effort and reply limit, one server and no substitute."""
    if set(asked) != {"system", "user", "max_output_tokens"}:
        raise ValueError("unexpected request fields")
    prompt, completion = (float(x) for x in RATES[profile["model"]])
    return dict(model=profile["model"], messages=[dict(role="system", content=asked["system"]), dict(role="user", content=asked["user"])],
                max_completion_tokens=asked["max_output_tokens"], reasoning=dict(effort=profile["reasoning_effort"], exclude=True),
                response_format=dict(profile["response_format"]),
                provider=dict(only=[SERVER], allow_fallbacks=False, require_parameters=True, max_price=dict(prompt=prompt, completion=completion)))


def cause(exc):
    """As before, and an empty balance (HTTP 402) pauses the run as a rate limit does. It must not end the economy."""
    return "http_402" if type(exc) is RuntimeError and str(exc) == "provider HTTP 402" else live_backend.monitor_cause(exc)


def private_formation():
    """formation.py again, as a private copy with this provider's prices. The modules that the finished studies use are not touched."""
    form = original.private("formation")
    class Admit(original.runner.Admit):
        """A key reading that the network prevents, after the usual two retries, pauses the run instead of ending the economy for good."""
        def __call__(self, note):
            try:
                return super().__call__(note)
            except Stop:
                raise
            except Exception as exc:
                if live_backend.monitor_cause(exc) == "fatal":
                    raise
                raise Stop("the key's use could not be read: network or server error") from exc
    form.runner = original.private("replication", Admit=Admit, OUTPUT_TOKENS=CFG.output_tokens, TIMEOUT=CFG.timeout, POLICY=POLICY, RATES=RATES,
                                   frozen=Using(shared, run=rebound(shared.run, SECRETS=(KEY,))))
    return form


# The names under which the finished studies' own copies are registered must keep pointing at those copies.
_names = {n: m for n, m in sys.modules.items() if n.startswith(f"{__package__}._formation_")}
form = private_formation()
sys.modules.update(_names)
runner, digest = form.runner, form.runner.digest


class Campaign(form.Campaign):
    """One branch: the economy. The grant, the key check and the price check are OpenRouter's; the rest is inherited."""
    def __init__(self, plan, home=None, runs=None):
        super().__init__(plan, home or shared.HOME / "openrouter", runs)
        self.dir = Path(runs or HERE / "runs") / f"kimi-{plan['campaign']}"
        self.study = self.cfg.study = f"cswarm-kimi-{plan['campaign']}"
        self.economy = self.config(self.first)

    def scope(self, cfg=None):
        p = self.plan
        return dict(version=self.version, config=digest(p), policy=POLICY, model=MODEL, server=SERVER, max_completion_tokens=CFG.output_tokens,
                    reasoning_effort=CFG.effort, reply_timeout=CFG.timeout, ceiling_usd=p["ceiling_usd"], last_utc_day=p["last_utc_day"])

    def committed(self, ledger):
        """Receipts at the plan's prices plus the worst case of every open or lost call. If a receipt reports a higher charge, that charge counts."""
        extra = Decimal(0)
        for r in runner.returned(self.folder(self.first)):
            u = r["response"]["usage"]
            if u.get("cost") is not None:
                extra += max(Decimal(0), Decimal(str(u["cost"])) - runner.cost(MODEL, u["prompt_tokens"], u["completion_tokens"]))
        return super().committed(ledger) + extra

    # ---------- the key: its own limit, and use that this run cannot explain ----------
    def account(self, key):
        data = request("key", key)["data"]
        used, limit, left = (None if data.get(k) is None else Decimal(str(data[k])) for k in ("usage", "limit", "limit_remaining"))
        if used is None or not used.is_finite() or used < 0:
            raise ValueError("the key reports no usage")
        if limit is None or left is None or data.get("limit_reset"):
            raise RuntimeError("use a key made for this run, with a spending limit that never resets")
        return used, left

    def explained(self, key):
        """Raises when the key has spent more than this run's receipts and reservations allow. The first reading is this run's zero."""
        used, left = self.account(key)
        path = self.dir / "key_start.json"
        if not path.exists():
            runner.write(path, json.dumps(dict(usage_at_start_usd=str(used))))
        with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
            committed = self.committed(ledger)
        spent = used - Decimal(json.loads(path.read_text())["usage_at_start_usd"])
        if spent > committed + SLACK:
            raise RuntimeError(f"the key has spent ${spent:.4f} but this run explains at most ${committed:.4f}: something else is using it")
        return spent, committed, left

    def served(self, key):
        """The pinned server must still offer the model, at the plan's prices, with every setting the request uses."""
        offers = [e for e in request(f"models/{MODEL}/endpoints", key)["data"]["endpoints"]
                  if str(e.get("tag", "")).split("/")[0] == SERVER and e.get("provider_name") == SERVER_NAME]
        million = lambda e, k: Decimal(str(e["pricing"][k])) * 1_000_000
        fit = [e for e in offers if (million(e, "prompt"), million(e, "completion")) == tuple(map(Decimal, RATES[MODEL]))]
        if not fit:
            raise RuntimeError(f"{SERVER_NAME} does not offer {MODEL} at the plan's prices; review the prices and make a new plan")
        missing = {"reasoning", "response_format"} - set(fit[0]["supported_parameters"])
        if missing or not {"max_tokens", "max_completion_tokens"} & set(fit[0]["supported_parameters"]):
            raise RuntimeError(f"the server lacks settings the request uses: {sorted(missing) or 'a reply limit'}")
        return f"{fit[0]['tag']}, ${RATES[MODEL][0]} in and ${RATES[MODEL][1]} out per million tokens"

    def preflight(self, say=print):
        """Read-only account and catalogue requests. No inference."""
        good = True

        def test(name, check):
            nonlocal good
            try:
                say(f"PASS {name}: {check()}")
            except Exception as exc:
                good = False
                say(f"FAIL {name}: {type(exc).__name__}: {str(exc)[:200]}")

        def key():
            if not os.environ.get(KEY):
                raise RuntimeError(f"{KEY} is not set")
            return "present"

        def limit():
            _, committed, left = self.explained(os.environ[KEY])
            if left > self.ceiling:
                raise RuntimeError(f"the key may still spend ${left:.2f}, more than the ${self.ceiling} ceiling; lower its limit")
            if left < min(self.ceiling - committed, runner.worst(MODEL, 6000 + CFG.context_bytes + 512 + CFG.output_tokens)):
                raise RuntimeError(f"the key has only ${left:.2f} left")
            return f"${left:.2f} left on the key; ${committed:.2f} of ${self.ceiling} committed"
        test("credential", key)
        if good:
            test("ledger", self.settled)
            test("key limit and unexplained use", limit)
            test("model, server and price", lambda: self.served(os.environ[KEY]))
        say("RESULT: " + ("ALL CHECKS PASS" if good else "STOP: a check failed"))
        return good

    def settled(self):
        with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
            self.preconditions(ledger, self.economy, time.time())
        return "no open call"

    def prepare(self):
        self.HOME.mkdir(mode=0o700, exist_ok=True)
        ledger_store.connect(self.HOME / "live.sqlite").close()
        super().prepare()

    def grant(self):
        """Installed only by the operator's own launch command, for at most 12 hours and this exact plan."""
        now = time.time()
        g = dict(self.scope(), study=self.economy.study, agents=CFG.agents, budget=self.economy.budget, project="openrouter", unattended=True, issued=now,
                 expires=now + 12 * 3600)
        path = self.grant_path(self.HOME, self.economy)
        path.parent.mkdir(mode=0o700, exist_ok=True)
        os.chmod(path.parent, 0o700)
        fd, tmp = tempfile.mkstemp(dir=path.parent)
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(g, f)
        os.replace(tmp, path)

    def gate(self):
        campaign = self

        class Gate(models.Gate):
            """The existing readings, freshness rules and receipt checks. The grant and the account belong to OpenRouter."""
            def __init__(self, path, args, stopped, model, timeout):
                self._readings = threading.Lock()
                self.path, self.stopped, self.model, self.timeout, self.large = path, campaign.stopped, model, timeout, None
                self.org, self.project, self.key = "openrouter", "openrouter", os.environ[KEY]
                self.initial, self.external, self.checked = self.read(), None, 0

            def read(self):
                g, now = json.loads(self.path.read_text()), time.time()
                want = dict(campaign.scope(), study=campaign.economy.study, agents=CFG.agents, budget=campaign.economy.budget, unattended=True)
                if any(type(g.get(k)) is not type(v) or g[k] != v for k, v in want.items()):
                    raise ValueError("the grant covers something else")
                if not self.stopped < g["issued"] <= now < g["expires"] <= g["issued"] + 86400:
                    raise ValueError("authorization needs renewal")
                return g

            def _read_once(self):
                now = time.time()
                campaign.check_day(now)
                campaign.explained(self.key)
                return now, 0                   # the key reports dollars, not tokens; the check above is made in dollars

            def infer(self, asked, trace=None):
                trace = {} if trace is None else trace
                if (asked["model"], asked["max_completion_tokens"], asked["reasoning"]["effort"], asked["provider"]["only"]) != (
                        MODEL, CFG.output_tokens, CFG.effort, [SERVER]) or asked["provider"]["allow_fallbacks"] is not False:
                    raise ValueError("unexpected paid request settings")

                def send(path, key, org, project, asked):
                    out = request(path, key, asked, self.timeout, lambda refusal: trace.update(refusal=refusal))
                    trace.update(served_model=out.get("model"), served_by=out.get("provider"))
                    choice = (out.get("choices") or [{}])[0]
                    if choice.get("finish_reason") == "error" and not out.get("usage"):
                        raise RuntimeError("provider HTTP 502")
                    if out.get("provider") != SERVER_NAME:
                        raise ValueError("another server answered")
                    if isinstance(out.get("model"), str) and re.fullmatch(re.escape(MODEL) + r"-\d{8}", out["model"]):
                        out = dict(out, model=MODEL)    # the dated name of the same model; what was served is kept above
                    return out
                return rebound(TracedGate.infer, live=Using(provider, MODEL=MODEL, request=send))(self, asked, trace)
        return Gate

    def backend(self):
        inherited = super().backend()

        class Backend(inherited):
            reply = rebound(inherited.reply, live_backend=Using(live_backend, body=body, monitor_cause=cause))
        return Backend

    def pending(self):
        return [] if self.ended() else [self.first]

    def spending(self):
        with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
            return self.committed(ledger)

    def run(self, say=print):
        from .kimi_report import publish
        self.prepare()
        with (self.dir / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
                self.stopped = ledger.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
            why = "the economy has already ended"
            try:
                if self.pending():
                    end = self.form()
                    why = f"the provider refused a call ({self.refused}); check the account before continuing" if self.refused else end["reason"]
            except BaseException as exc:
                why = f"halted: {type(exc).__name__}"
                raise
            finally:
                say(f"STOPPED: {why}. Committed ${self.spending():.2f} of ${self.ceiling}. Report: {publish(self)}")
                if self.pending():
                    say("Run the same launch command to continue. Finished calls are replayed, never repeated.")
        return why


class Economy(form.Economy):
    def lose(self, name, step, call, exc):
        super().lose(name, step, call, exc)
        if exc.record["cause"] == "http_402":
            self.campaign.refused = runner.refusal(self.dir) or "HTTP 402"
            self.reason = "HTTP 402"


form.Economy = Economy


def version():
    return sha256(canonical([original.version(), *(sha256((HERE / f).read_bytes()).hexdigest() for f in SOURCES)]).encode()).hexdigest()


def make_plan(name, ceiling, last_day):
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 40:
        raise ValueError("use a short lower-case name")
    time.strptime(last_day, "%Y-%m-%d")
    ceiling = Decimal(str(ceiling))
    if not ceiling.is_finite() or not 0 < ceiling <= 25:
        raise ValueError("the ceiling is more than $0 and at most $25")
    return dict(campaign=name, model=MODEL, server=SERVER, rates={MODEL: list(RATES[MODEL])}, ceiling_usd=f"{ceiling:.2f}", formation_usd=f"{ceiling:.2f}",
                project_window_usd=f"{ceiling:.2f}", last_utc_day=last_day, reasoning_effort=CFG.effort, output_tokens=CFG.output_tokens, timeout=CFG.timeout,
                formation_tokens=CFG.budget, branch_tokens=0, version=version(), branches=[dict(id=form.FORMATION, kind="formation", model=MODEL)])


def load(path):
    p = json.loads(Path(path).read_text())
    if canonical(p) != canonical(make_plan(p["campaign"], p["ceiling_usd"], p["last_utc_day"])):
        raise SystemExit("the plan no longer matches the code on disk: make a new plan and ask the owner again")
    return p


def expected():
    """The two recorded economies, repriced. Kimi's own reply length is unknown until it runs. An estimate, not a limit."""
    from .kimi_report import RECORDED, usage
    out = {}
    for name, folder in RECORDED.items():
        if (folder / "organization.sqlite").exists():
            u = usage(folder)
            out[f"with the prompts and replies of {name}"] = dict(calls=u["calls"], tokens=u["tokens"], usd=round(float(runner.cost(MODEL, u["prompt"], u["completion"])), 2))
    out["most_one_call_can_cost_usd"] = round(float(runner.worst(MODEL, 6000 + CFG.context_bytes + 512 + CFG.output_tokens)), 3)
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("plan")
    s.add_argument("name")
    for flag in ("--ceiling-usd", "--last-day"):
        s.add_argument(flag, required=True)
    for cmd in ("check", "report", "launch"):
        s = sub.add_parser(cmd)
        s.add_argument("plan")
    a = p.parse_args(argv)
    if a.cmd == "plan":
        if (HERE / "runs" / f"kimi-{a.name}").exists():
            raise SystemExit("this campaign has started; choose another name")
        plan, path = make_plan(a.name, a.ceiling_usd, a.last_day), HERE / "plans" / f"{a.name}.json"
        runner.write(path, json.dumps(plan, indent=1))
        return print(f"{path.relative_to(HERE.parent)}\ndigest {digest(plan)}")
    plan = json.loads(Path(a.plan).read_text()) if a.cmd == "report" else load(a.plan)       # reading an old run must survive a code change
    campaign = Campaign(plan)
    if a.cmd == "check":
        return print(json.dumps(dict(digest=digest(plan), **{k: v for k, v in plan.items() if k != "branches"}, economy=campaign.ended() or "not finished",
                                     expected=expected()), indent=1))
    if a.cmd == "report":
        from .kimi_report import publish
        return print(publish(campaign))
    print(f"{plan['campaign']}: {MODEL} from {SERVER_NAME} through OpenRouter. Spends at most ${plan['ceiling_usd']}. Plan {digest(plan)[:12]}.\n"
          "Launching states that the key was made for this run and has no other use while it lasts.", flush=True)
    os.umask(0o077)
    campaign.check_day(time.time())
    campaign.prepare()
    if not campaign.pending():
        raise SystemExit("the economy has ended; use report")
    campaign.settle_abandoned()
    if not campaign.preflight():
        raise SystemExit(1)
    campaign.grant()

    def pause(*_):
        campaign.stopping = True
        signal.signal(signal.SIGINT, signal.default_int_handler)
        print("Stopping after the calls in progress. Pressing Ctrl-C again abandons them and ends the economy for good.", flush=True)
    signal.signal(signal.SIGINT, pause)
    campaign.run()


if __name__ == "__main__":
    main()
