"""The pilot with room to answer: 25,000 output tokens a reply and 600 seconds to receive it. The world's rules are the frozen ones, unchanged.

  python3 -m knowledge_pilot.v2 check STUDY              no network
  python3 -m knowledge_pilot.v2 preflight STUDY          read-only billing requests; needs the owner's authorization
  python3 -m knowledge_pilot.v2 grant STUDY [FLAGS]      operator only
  python3 -m knowledge_pilot.v2 run STUDY --live         operator only, after approval and the day's grant
  python3 -m knowledge_pilot.v2 score                    the smoke test's verdict; no network

STUDY is smoke (ten calls, no world) or pilot. The pilot refuses a grant or a run until the smoke test has passed.

Billing is the frozen economy's own, not the paid run's: any charge halts, and no step starts that could take GPT-5.4 past 900,000 tokens in a UTC day.
A cut-off reply is charged at what it used; a lost one is held at its full size for good. Both count toward every limit."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from types import SimpleNamespace

from contagion_pilot_v2.runtime import Using
from continuous_swarm.engine import Stop
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import rebound
from knowledge_economy import config as frozen, live as economy, prompts, world
from knowledge_economy.__main__ import STUDIES as FROZEN
from knowledge_economy.engine import Engine
from . import contexts

OUTPUT, TIMEOUT = 25_000, 600       # the last run wrote 68 to 92 tokens a second, so a full reply takes up to 367 seconds; 600 is the frozen code's maximum
HEADROOM = 20_000                   # a longer reply means that 25,000 is too tight again
ACCEPTED = .8                       # share of requests that must work in the world they were asked in
LOST = 3                            # the pilot may lose this many of 60 replies; one more stops it
HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
STUDIES = dict(
    smoke=replace(FROZEN["pilot"], study="cswarm-knowledge-smoke-1", days=1, budget=420_000, output_tokens=OUTPUT, timeout=TIMEOUT),
    pilot=replace(FROZEN["pilot"], study="cswarm-knowledge-pilot-2", budget=2_100_000, output_tokens=OUTPUT, timeout=TIMEOUT))
HOME, grant_path, acknowledged, preconditions = economy.HOME, economy.grant_path, economy.acknowledged, economy.preconditions


def version():
    """The frozen world, this file, and the smoke test's contexts and how they are replayed."""
    return sha256(canonical([frozen.version(), *(sha256((HERE / f).read_bytes()).hexdigest() for f in ("v2.py", "contexts.py", "contexts.json", "paid.py"))]).encode()).hexdigest()


scope = rebound(economy.scope, version=version)


# ---------- judging a reply ----------
def problem(reply):
    """Why a reply cannot be acted on, or None. The same test as the engine's."""
    if reply is None:
        return "no reply arrived"
    if reply.get("raw") is None:
        return f"no usable reply (finish reason: {reply.get('finish')})"
    try:
        data = json.loads(reply["raw"])
        canonical(data).encode()
    except (ValueError, RecursionError):
        return "not JSON"
    return None if isinstance(data, dict) and isinstance(data.get("calls"), list) else "no list of requests"


def replies(db):
    """Every call of a run, by its name, with the reply or None."""
    got = {e["object"]: e["body"] for k in ("response", "response_after_halt") for e in world.events(db, k)}
    lost = {e["object"] for e in world.events(db, "response_unavailable")}
    return {e["object"]: got.get(e["object"]) for e in world.events(db, "step_started") if e["object"] in got or e["object"] in lost}


# ---------- the smoke test ----------
class Smoke(Engine):
    """Two waves of five calls. Each sends one old prompt, word for word. Nothing is carried out, so no wave depends on the one before."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.data = contexts.load()
        self.ask = rebound(Engine.ask, prompts=Using(prompts, build=self.context)).__get__(self)

    def context(self, w, name):
        k = self.data["waves"][w.one("SELECT steps FROM agents WHERE name=?", name)[0]][name]
        return self.data["contexts"][k]["user"], []

    def settle(self):
        with world.transaction(self.db):
            self.db.execute("DELETE FROM sent")

    def tick(self):
        done = self.tools.one("SELECT min(steps) FROM agents")[0]
        bad = {k: p for k, r in replies(self.db).items() if (p := problem(r))}
        if bad:
            self.reason = f"early stop: {len(bad)} unusable of {5 * done}"
        elif done == len(self.data["waves"]):
            self.reason = "all calls are done"
        elif (self.dir / "STOP").exists():
            self.reason = "operator stop file"
        else:
            try:
                self.reason = self.ask(self.cfg.names())
            except Stop as stop:
                self.reason = str(stop)
        if self.reason:
            return False
        self.settle()
        return True


def tried(path, name, reply):
    """Carries a reply out in a copy of the world it was asked in. Returns the requests made and the reasons for those refused."""
    db = world.connect(path)
    try:
        w = world.World(db, contexts.FAILED)
        before = db.execute("SELECT coalesce(max(seq),0) FROM events").fetchone()[0]
        with world.transaction(db):
            out = Engine.act(SimpleNamespace(tools=w, db=db), 0., name, "smoke", reply, 0 if w.now()[1] == 0 else 1)
        refused = [json.loads(b)["reason"] for b, in db.execute("SELECT body FROM events WHERE kind='request_refused' AND seq>?", (before,))]
        return [c["tool"] for c in out["calls"]], refused
    finally:
        db.close()


def verdict(directory=RUNS / STUDIES["smoke"].study, worlds=contexts.worlds):
    """PASS needs all ten: every reply usable, none above the headroom, at least one working request in each unless it chose to do nothing, and 80% of
    requests working. Anything else is a FAIL, also when the run stopped early or never finished."""
    data, rows = contexts.load(), []
    db = world.readonly(Path(directory) / "organization.sqlite")
    try:
        world.verify(db)
        got = replies(db)
    finally:
        db.close()
    with tempfile.TemporaryDirectory() as d:
        files = worlds(d, data)
        for wave, names in enumerate(data["waves"], 1):
            for name, k in names.items():
                if f"{name}.{wave}" not in got:
                    continue
                r = got[f"{name}.{wave}"]
                bad = problem(r)
                calls, refused = ([], []) if bad else tried(files[k], name, r)
                use = (r or {}).get("usage") or {}
                rows.append(dict(context=k, cut_off_before=data["contexts"][k]["was_cut_off"], problem=bad, output_tokens=use.get("completion_tokens"), total_tokens=use.get("total_tokens"), requests=calls, refused=refused))
    asked, refused = sum(len(r["requests"]) for r in rows), sum(len(r["refused"]) for r in rows)
    checks = {"all ten calls made": len(rows) == contexts.CALLS, "every reply usable": all(r["problem"] is None for r in rows),
              "no reply above 20,000 output tokens": all((r["output_tokens"] or 0) <= HEADROOM for r in rows),
              "every reply does something that works, or chooses nothing": all(not r["requests"] or len(r["refused"]) < len(r["requests"]) for r in rows),
              "at least 80% of requests work": refused <= (1 - ACCEPTED) * asked + 1e-9}
    return dict(passed=all(checks.values()), checks=checks, requests=f"{asked - refused} of {asked}", tokens=sum(r["total_tokens"] or 0 for r in rows), replies=rows)


# ---------- the pilot ----------
class Pilot(Engine):
    """The frozen day loop. It stops once so many replies are lost or unusable that the pilot has already failed."""

    def tick(self):
        lost = self.db.execute("SELECT count(*) FROM events WHERE kind IN ('reply_rejected','response_unavailable')").fetchone()[0]
        if lost > LOST:
            self.reason = f"early stop: {lost} replies lost or unusable"
            return False
        return super().tick()


def allowed(cfg):
    if cfg.study == STUDIES["pilot"].study and not ((RUNS / STUDIES["smoke"].study / "organization.sqlite").exists() and verdict()["passed"]):
        raise SystemExit("the smoke test has not passed, so the pilot stays closed")


def run(cfg, *a, **k):
    allowed(cfg)
    engine = Smoke if cfg.study == STUDIES["smoke"].study else Pilot
    return rebound(economy.run, RUNS=RUNS, Engine=engine, scope=scope)(cfg, *a, **k)


def study_arguments(p):
    p.add_argument("stage", choices=STUDIES)


def settings(a):
    allowed(STUDIES[a.stage])
    return STUDIES[a.stage]


def grant(argv, **k):
    return economy.installer(settings, study_arguments, sys.modules[__name__])(argv, **k)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["grant"]:
        return grant(argv[1:])
    if argv == ["score"]:
        return print(json.dumps(verdict(), indent=1))
    if len(argv) < 2 or argv[1] not in STUDIES or argv[0] not in ("check", "preflight", "run") or argv[2:] != (["--live"] if argv[0] == "run" else []):
        raise SystemExit(__doc__)
    cfg = STUDIES[argv[1]]
    if argv[0] == "preflight":
        raise SystemExit(0 if economy.preflight(cfg) else 1)
    if argv[0] == "run":
        return print(json.dumps(run(cfg), indent=1))
    db = sqlite3.connect(f"{(HOME / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        print(json.dumps(dict(version=version(), config=cfg.digest(), frozen_world=frozen.version(), settings=cfg.public(), policy=economy.POLICY, today=economy.room(db, cfg, time.time())), indent=1))
    finally:
        db.close()


if __name__ == "__main__":
    main()
