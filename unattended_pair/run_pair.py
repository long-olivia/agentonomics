"""Runs two frozen studies once each, in order: the compute economy trade pilot, then the rest of cswarm-v2-mini-1.

  python3 unattended_pair/run_pair.py verify      no network, no grant needed
  python3 unattended_pair/run_pair.py --live      operator only, after approval, both preflights and both grants

It only calls the studies' own commands. It never creates or reads a grant, never retries, never starts the control and never
decides anything from a study's findings. The second study starts only if the first ended by itself and every check passes."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
SECRETS = ("OPENAI_API_KEY", "OPENAI_ADMIN_KEY", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID")
LATEST = 19 * 3600          # launch before 19:00 UTC, so two 2-hour limits fit in the UTC day
TRADE = dict(study="cswarm-econ-trade-1", package="compute_economy", check=["compute_economy", "check", "trade"],
             run=["compute_economy", "run", "trade", "--live"], reports=("OUTCOMES.md", "TRACE.md", "summary.json"),
             version="9e82cc08e4e00b192e06b460d42ae0c828d328752970a7101eb6311a9a22f55e",
             config="02122a6d368262d6833053fb0ead61b10cb0bfebe9b2af76e3cd57a4ed2bff2b")
SWARM = dict(study="cswarm-v2-mini-1", package="continuous_swarm_v2", check=["continuous_swarm_v2.mini", "check"],
             run=["continuous_swarm_v2.mini", "run", "--live"], reports=("TRACE.md", "summary.json"),
             version="68081fe4b1d22c41b89ca12f8205e8a9cf2b3dd9982423bbae4d3de2e09e3686",
             config="a3a4206679ebaaa11023d74b53e4a2b45a124ca9b402252b8d6e84b0848f7c73")
ANALYSIS = {"compute_economy/score.py": "2447ccba2b31bd8fe562e801a7683395e3822ad2550b936be156d22cbecbccdc",
            "continuous_swarm_v2/interim.py": "affd99119633566768dbf82c4c3c68b546296e127f4e5e249eb9b183333382c8"}
ENDED = ("lifetime budget reached", "every agent used its share", "quiescent", "quiescent with open questions",
         "quiescent with unfinished work")          # anything else is a pause or a halt


class Halt(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Halt(why)


def on_ac():
    return "AC Power" in subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True).stdout


def ledger(root, sql, args=()):
    db = sqlite3.connect(f"{(root / 'research_swarm/state/live.sqlite').resolve().as_uri()}?mode=ro", uri=True)
    try:
        return db.execute(sql, args).fetchall()
    finally:
        db.close()


class Pair:
    def __init__(self, root=ROOT, clock=time.time, power=on_ac):
        self.root, self.clock, self.power, self.out, self.lines = root, clock, power, None, []

    def say(self, text):
        line = f"{datetime.datetime.fromtimestamp(self.clock(), datetime.timezone.utc):%Y-%m-%d %H:%M:%S} UTC  {text}"
        print(line, flush=True)
        self.lines.append(line)
        if self.out:
            (self.out / "STATUS.md").write_text("# Unattended pair\n\n" + "\n".join("- " + x for x in self.lines) + "\n")

    def call(self, name, args):
        """One attempt. Returns the exit code and standard output; both streams are kept."""
        done = subprocess.run([sys.executable, "-m", *args], cwd=self.root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if self.out:
            (self.out / f"{name}.log").write_text(done.stdout + "\n--- stderr ---\n" + done.stderr)
        return done.returncode, done.stdout

    def runs(self, s):
        return self.root / s["package"] / "runs" / s["study"]

    def frozen(self, s):
        code, text = self.call(f"{s['study']}-check", s["check"])
        need(code == 0, f"{s['study']}: the offline check failed")
        seen = json.loads(text)
        need((seen["version"], seen["config"]) == (s["version"], s["config"]), f"{s['study']}: version or config is not the approved one")
        for path, want in ANALYSIS.items():
            need(hashlib.sha256((self.root / path).read_bytes()).hexdigest() == want, f"{path} changed")
        return seen["today"]

    def fresh(self):
        need(not (self.runs(TRADE) / "organization.sqlite").exists(), "the trade pilot has already started; this wrapper never resumes it")
        need((self.runs(SWARM) / "organization.sqlite").exists(), "the paused swarm run is missing")
        need(not (self.root / "continuous_swarm_v2/records" / SWARM["study"]).exists(), "the swarm's final analysis folder already exists")
        need(not any((self.runs(s) / "STOP").exists() for s in (TRADE, SWARM)), "a STOP file is present")
        need(not ledger(self.root, "SELECT 1 FROM calls WHERE status='pending'"), "the ledger has an open call")

    def verify(self):
        for s in (TRADE, SWARM):
            room = self.frozen(s)
            self.say(f"{s['study']}: approved version and config; room today {json.dumps(room)}")
        self.fresh()
        self.say("frozen files and starting state are as expected")

    def study(self, s):
        """Run once, save whatever it wrote, then judge how it ended."""
        begun = self.clock()
        self.say(f"{s['study']}: starting")
        code, text = self.call(s["study"], s["run"])
        saved = self.out / s["study"]
        saved.mkdir()
        for name in s["reports"]:
            if (self.runs(s) / name).exists():
                shutil.copyfile(self.runs(s) / name, saved / name)
        need(code == 0, f"{s['study']}: exit code {code}; see {s['study']}.log")
        try:
            end = json.JSONDecoder().raw_decode(text[text.index("{"):])[0]
            reason = end["reason"]
        except (ValueError, KeyError, TypeError):
            raise Halt(f"{s['study']}: no readable result")
        self.say(f"{s['study']}: ended, \"{reason}\", {end.get('tokens')} tokens over its lifetime")
        need(all((saved / n).exists() for n in s["reports"]), f"{s['study']}: a report is missing")
        bad = ledger(self.root, "SELECT kind FROM events WHERE ts>=? AND kind IN ('halt','uncertain')", (begun,))
        need(not bad, f"{s['study']}: the ledger recorded {sorted({b[0] for b in bad})}")
        open_calls = ledger(self.root, "SELECT status, count(*) FROM calls WHERE arm=? AND status<>'done' GROUP BY status", (f"continuous/{s['study']}/swarm",))
        need(not open_calls, f"{s['study']}: unsettled calls {open_calls}")
        need(reason in ENDED, f"{s['study']}: paused rather than finished (\"{reason}\")")

    def live(self):
        os.umask(0o077)
        now = self.clock()
        self.out = self.root / "unattended_pair/out" / time.strftime("%Y%m%d-%H%M%S", time.gmtime(now))
        self.out.mkdir(parents=True)
        try:
            need(all(os.environ.get(k) for k in SECRETS), "a credential is not set in this shell")
            need(now % 86400 < LATEST, "launch between 00:00 and 19:00 UTC")
            need(self.power(), "the Mac is on battery; plug it in")
            for s in (TRADE, SWARM):        # presence and date only; the studies check the contents themselves
                grant = self.root / f"research_swarm/state/continuous-{s['study']}/authorization.json"
                need(grant.exists() and grant.stat().st_mtime // 86400 == now // 86400, f"{s['study']}: no grant installed this UTC day")
            self.verify()
            self.study(TRADE)
            self.frozen(SWARM)
            code, _ = self.call("cswarm-v2-mini-1-preflight", ["continuous_swarm_v2.mini", "preflight"])
            need(code == 0, "the billing and safeguard preflight after the trade pilot failed")
            self.say("no unexpected charge or usage reported after the trade pilot")
            self.study(SWARM)
            code, _ = self.call("cswarm-v2-mini-1-analysis", ["continuous_swarm_v2.interim", f"continuous_swarm_v2/runs/{SWARM['study']}",
                                                              "--out", f"continuous_swarm_v2/records/{SWARM['study']}"])
            need(code == 0, "both runs finished, but the swarm's offline analysis failed")
            shutil.copyfile(self.root / f"continuous_swarm_v2/records/{SWARM['study']}/INTERIM.md", self.out / SWARM["study"] / "INTERIM.md")
            self.say("DONE: both studies finished and both reports are saved. The control was not started. Check the dashboard for late charges")
            return 0
        except Halt as why:
            self.say(f"STOPPED: {why}. Nothing further was started; do not retry before inspecting")
        except BaseException as exc:
            self.say(f"STOPPED: {type(exc).__name__}. Nothing further was started; do not retry before inspecting")
            if not isinstance(exc, Exception):
                raise
        return 1


def main(argv):
    if argv == ["verify"]:
        try:
            Pair().verify()
        except Halt as why:
            raise SystemExit(f"STOP: {why}")
    elif argv == ["--live"]:
        raise SystemExit(Pair().live())
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
