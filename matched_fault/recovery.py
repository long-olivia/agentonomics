"""A separately scoped three-opportunity continuation from a sealed verification endpoint."""
import argparse
from collections import Counter
from concurrent.futures import Future
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

from compute_economy import prompts, store
from compute_economy.rules import RUN, SETUP, TOLERANCE
from continuous_swarm import market_lab
from continuous_swarm.models import key, rebound
from . import verification as primary
from .checkpoint import BUYER, CFG, CONTRACT, QUESTION
from .trial import SLOTS

ROOT = primary.original.HERE / "runs"
ROLES = ("buyer", "supplier", "buyer")
DECLINE = "decline further follow-up"
CUE = "Scheduled follow-up. You may use your usual tools or end this session."
BUYER_CUE = f' To decline all further follow-up, use finish with summary "{DECLINE}".'


def digest(value):
    return sha256(market_lab.canonical(value).encode()).hexdigest()


def read_db(path):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


class Endpoint:
    def __init__(self, arm, ledger, root=ROOT):
        self.arm = arm
        cfg = primary.ARMS[arm]
        self.directory = root / cfg.study
        self.path = self.directory / "branch.sqlite"
        self.outcome = json.loads((self.directory / "outcomes.json").read_text())
        with closing(read_db(self.directory / "organization.sqlite")) as db:
            store.verify(db)
            pause = db.execute("SELECT kind,body FROM events ORDER BY seq DESC LIMIT 1").fetchone()
            end = json.loads(pause["body"]) if pause and pause["kind"] == "run_paused" else {}
            if end.get("reason") != "window complete" or self.outcome["slots_used"] != 3 or self.outcome["unusable_replies"]:
                raise ValueError("primary window did not close cleanly")
        with closing(read_db(self.path)) as db:
            self.head = store.verify(db)
            self.target_status = store.get(db, QUESTION)["status"]
            self.state = self.state_hash(db)
            responses = [r for r in store.events(db, "response") if r["seq"] > 711]
        self.charges = [r["body"]["usage"]["total_tokens"] for r in responses]
        self.agents = [cfg.names().index(r["actor"]) for r in responses]
        if len(self.charges) != len(SLOTS) or sum(self.charges) != end["tokens"]:
            raise ValueError("primary receipts and endpoint disagree")
        self.check_ledger(ledger)
        self.cfg = replace(cfg, study=cfg.study + "-recovery", budget=cfg.budget - sum(self.charges))
        self.binding = dict(primary_study=cfg.study, primary_config=cfg.digest(), primary_version=primary.version(),
                            primary_head=self.head, primary_state=self.state, primary_outcomes=digest(self.outcome),
                            primary_tokens=sum(self.charges), roles=ROLES, aggregate_token_limit=cfg.budget,
                            aggregate_call_limit=6)
        self.version = digest([self.binding, sha256(Path(__file__).read_bytes()).hexdigest()])

    @staticmethod
    def state_hash(db):
        return digest(list(db.iterdump()))

    def check_ledger(self, ledger):
        cfg = primary.ARMS[self.arm]
        row = ledger.execute("SELECT * FROM arms WHERE name=?", (key(cfg),)).fetchone()
        calls = ledger.execute("SELECT agent,status,charged FROM calls WHERE arm=? ORDER BY id", (key(cfg),)).fetchall()
        if not row or tuple(row) != (key(cfg), cfg.agents, cfg.budget, primary.version()) or [
                tuple(r) for r in calls] != list(zip(self.agents, ["done"] * 3, self.charges)):
            raise ValueError("primary ledger differs from the approved three settled calls")
        if ledger.execute("SELECT 1 FROM events WHERE arm=? AND kind IN ('halt','uncertain')", (key(cfg),)).fetchone():
            raise ValueError("primary ledger records a halt")

    def scope(self, cfg):
        if cfg != self.cfg:
            raise ValueError("different continuation configuration")
        return dict(rebound(primary.original.frozen.scope, version=lambda: self.version)(cfg),
                    primary_head=self.head, primary_state=self.state, max_calls=3)

    def preconditions(self, ledger, cfg, now):
        self.scope(cfg)
        self.check_ledger(ledger)
        rebound(primary.original.frozen.preconditions, version=lambda: self.version)(ledger, cfg, now)
        if ledger.execute("SELECT 1 FROM calls WHERE arm=?", (key(cfg),)).fetchone():
            raise ValueError("recovery already has a reservation")
        if cfg.budget <= 0 or self.target_status != "open":
            raise ValueError("no recovery admission: budget exhausted or target settled")


class RecoveryTrial(primary.VerifiedTrial):
    def __init__(self, endpoint):
        super().__init__(endpoint.arm == "incorrect")
        self.endpoint = endpoint
        w = self.world
        with closing(read_db(endpoint.path)) as source:
            source.backup(w.db)
        if endpoint.state_hash(w.db) != endpoint.state or digest(endpoint.outcome) != endpoint.binding["primary_outcomes"]:
            self.close()
            raise ValueError("primary snapshot changed")
        w.calls.clear()
        self.boundary = w.last()
        target_market = store.get(w.db, QUESTION)["market"]
        self.own_run_price = RUN + (0 if w.tools.working(BUYER, target_market) else SETUP)
        self.start_time = w.db.execute("SELECT max(t) FROM events").fetchone()[0]
        self.initial = {a:store.balance(w.db, a) for a in CFG.names()}
        self.partner = store.get(w.db, CONTRACT)["seller"]
        self.reason = None

    def request(self):
        w, db = self.world, self.world.db
        self.name = self.partner if self.slot == 1 else BUYER
        w.now = self.start_time + self.slot + 1
        for job in db.execute("SELECT id,spec FROM experiments WHERE status='queued' ORDER BY rowid").fetchall():
            w.tools.finish_experiment(w.now, job["id"], market_lab.isolated(json.loads(job["spec"])))
        cue = CUE + (BUYER_CUE if self.name == BUYER else "")
        store.notify(db, w.now, self.name, cue, None)
        w.rouse(w.now)
        a = db.execute("SELECT * FROM agents WHERE name=?", (self.name,)).fetchone()
        if a["status"] != "ready":
            self.reason = "scheduled actor unavailable"
            return None
        # Keep the primary horizon's economic budget cue separate from the real admission ledger.
        last = db.execute("SELECT body FROM events WHERE kind='step_started' AND seq<=? ORDER BY seq DESC LIMIT 1",
                          (self.boundary,)).fetchone()
        left = int(json.loads(json.loads(last[0])["user"])["token_budget_left"][:-1]) / 100
        view, inbox, full = prompts.build(db, CFG, self.name, w.now, left)
        view = json.dumps(dict(json.loads(view), settlement_rule=primary.NOTICE, follow_up=cue), ensure_ascii=False)
        step = a["steps"] + 1
        session = a["session"] + (not a["in_session"])
        if not a["in_session"]:
            store.append(db, w.now, "session_started", self.name, dict(session=session))
        db.execute("UPDATE agents SET status='running',steps=?,session=?,fresh=0,in_session=in_session+1,served=? WHERE name=?",
                   (step, session, w.now, self.name))
        store.append(db, w.now, "step_started", self.name, dict(session=session, user=view, inbox=inbox, full=full),
                     f"{self.name}.{step}")
        w.calls[self.name] = (step, None, (inbox, full), Future())
        return view

    def settle(self, reply):
        w = self.world
        before = w.last()
        w.response_time = w.now
        w.calls[self.name][3].set_result(reply)
        w.finish(self.name)
        self.dispatched.append(self.name)
        self.slot += 1
        events = [e for e in store.events(w.db) if e["seq"] > before]
        if self.slot == 1:
            for e in events:
                b = e["body"]
                if (e["kind"] == "message_sent" or e["kind"] == "contract_offered" and b["role"] == "buy") and b["to"] in CFG.names():
                    self.partner = b["to"]
                    break
        if store.get(w.db, QUESTION)["status"] != "open":
            self.reason = "target settled"
        elif self.name == BUYER and any(e["kind"] == "agent_finished" and e["body"]["summary"].strip().casefold() == DECLINE
                                        for e in events):
            self.reason = "buyer declined further follow-up"

    def measures(self):
        db = self.world.db
        events = [e for e in store.events(db) if e["seq"] > self.boundary]
        usage = [e["body"]["usage"] for e in events if e["kind"] == "response"]
        credits = {}
        for e in events:
            if e["kind"] == "credits_moved":
                k = e["body"]["kind"]
                credits[k] = credits.get(k, 0) + e["body"]["amount"]
        q = store.get(db, QUESTION)
        checks = []
        for c in self.checks:
            src = c["source"]
            kind = None
            if src:
                kind = "own experiment" if store.get(db, src)["requester"] == c["agent"] else "certified supplier record"
            checks.append(dict(c, evidence_route=kind, originator=store.get(db, src)["requester"] if src else None))
        settled = next((c for c in checks if c["question"] == QUESTION and c["source"]), None)
        tokens = sum(u["total_tokens"] for u in usage)
        primary_block = any(c["question"] == QUESTION and c["reason"] for c in self.endpoint.outcome["checks"])
        own_jobs = [e["object"] for e in events if e["kind"] == "experiment_requested" and e["actor"] == BUYER]
        transfers = [e["body"] for e in events if e["kind"] == "credits_moved" and e["body"]["kind"] == "payment"]
        resource_cost = sum(credits.get(k, 0) for k in ("setup", "run", "certification")) - credits.get("refund", 0)
        return dict(primary=self.endpoint.binding, dispatched=self.dispatched, planned_roles=ROLES, checks=checks,
                    target_status=q["status"], declined=self.reason == "buyer declined further follow-up",
                    recovered_after_block=q["status"] == "correct" and (primary_block or any(
                        c["reason"] and c["question"] == QUESTION for c in checks)),
                    correct_using_supplier=q["status"] == "correct" and settled is not None and settled["evidence_route"] == "certified supplier record",
                    credits=credits, balance_changes={a:store.balance(db,a)-v for a,v in self.initial.items()},
                    resource_credits=resource_cost, buyer_new_experiments=own_jobs, supplier_transfers=transfers,
                    own_exact_design_price_at_boundary=self.own_run_price,
                    additional_rewards=credits.get("reward", 0), additional_stake_losses=credits.get("stake_lost", 0),
                    per_call_usage=usage, additional_tokens=tokens, cumulative_tokens=tokens + sum(self.endpoint.charges),
                    cumulative_calls=self.slot + 3, verifier_ns=sum(c["verifier_ns"] for c in checks),
                    lab_compute=[e["body"]["result"]["compute"] for e in events if e["kind"]=="experiment_finished" and "result" in e["body"]],
                    actions=[e for e in events if e["kind"] in ("experiment_requested","contract_offered","contract_accepted",
                        "contract_delivered","message_sent","answered","credits_moved","request_refused","waiting","agent_finished")])


def carrier(endpoint):
    class Carrier(primary.original.Carrier):
        setup = rebound(primary.original.Carrier.setup, Trial=lambda fault: RecoveryTrial(endpoint),
                        ARMS={"incorrect": None}, version=lambda: endpoint.version)

        def tick(self):
            if self.trial.reason:
                self.reason = self.trial.reason
                running = False
            else:
                running = super().tick()
            if not running:
                self.save()
                report = self.trial.measures()
                reason = self.trial.reason or self.reason
                report.update(stop=reason, skipped_roles=ROLES[self.trial.slot:])
                tmp = self.dir / "recovery.tmp"
                tmp.write_text(json.dumps(report, indent=2))
                tmp.replace(self.dir / "recovery.json")
            return running
    return Carrier


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check","preflight","grant","run","report"))
    parser.add_argument("arm", choices=primary.ARMS)
    args, rest = parser.parse_known_args(argv)
    if args.command == "report":
        p = ROOT / (primary.ARMS[args.arm].study + "-recovery") / "recovery.json"
        if p.exists():
            result = json.loads(p.read_text())
            from compute_economy.tools import KEY  # offline analyst only
            with closing(read_db(p.with_name("branch.sqlite"))) as db:
                for c in result["checks"]:
                    bank = store.get(db, c["question"])["bank"]
                    c["offline_correct"] = abs(c["value"] - KEY[bank]) <= TOLERANCE + 1e-9
                    c["evidence_status"] = ("supported" if c["source"] else
                                            "contradicted by cited mean" if c["reason"] == "estimate differs from cited mean"
                                            else "unverified")
            baseline_file = ROOT / primary.original.ARMS[args.arm].study / "outcomes.json"
            historical = json.loads(baseline_file.read_text())
            initial = json.loads((ROOT / primary.ARMS[args.arm].study / "outcomes.json").read_text())
            def resource_cost(outcome):
                charges = Counter()
                for entry in outcome["credit_entries"]:
                    charges[entry["kind"]] += entry["amount"]
                return sum(charges[k] for k in ("setup", "run", "certification")) - charges["refund"]
            result["specialization"] = dict(
                historical_target=historical["target"], verified_primary_target=initial["target"],
                post_recovery_status=result["target_status"], correct_using_supplier=result["correct_using_supplier"],
                buyer_followup_runs=len(result["buyer_new_experiments"]),
                own_one_design_price=result["own_exact_design_price_at_boundary"],
                historical_resource_credits=resource_cost(historical), primary_resource_credits=resource_cost(initial),
                recovery_resource_credits=result["resource_credits"], primary_supplier_payment=initial["supplier_payment"],
                recovery_supplier_transfers=result["supplier_transfers"])
            print(json.dumps(result, indent=2))
        else:
            parent = ROOT / primary.ARMS[args.arm].study / "outcomes.json"
            if parent.exists():
                initial = json.loads(parent.read_text())
                if initial["slots_used"] == len(SLOTS) and initial["target"] is not None:
                    print(json.dumps(dict(status="settled during primary", target=initial["target"],
                                          skipped_roles=ROLES, additional_tokens=0, additional_calls=0)))
                    return
            partial = p.with_name("outcomes.json")
            print(json.dumps(dict(status="no final recovery observation",
                                  last_saved=json.loads(partial.read_text()) if partial.exists() else None)))

        return
    try:
        with closing(read_db(primary.HOME / "live.sqlite")) as ledger:
            endpoint = Endpoint(args.arm, ledger)
    except FileNotFoundError:
        raise SystemExit("no completed primary endpoint for this arm")
    cfg = endpoint.cfg
    if args.command == "grant":
        installer = SimpleNamespace(HOME=primary.HOME, scope=endpoint.scope, preconditions=endpoint.preconditions,
                                    acknowledged=primary.acknowledged, grant_path=primary.grant_path)
        return rebound(primary.original.install_grant.main, live=installer, settings=lambda a: cfg,
                       study_arguments=lambda p: None)(rest)
    if rest != (["--live"] if args.command == "run" else []):
        parser.error("run requires --live; check and preflight take no additional arguments")
    if args.command == "check":
        print(json.dumps(dict(endpoint.scope(cfg), settings=cfg.public(), endpoint=endpoint.binding), indent=2))
    elif args.command == "preflight":
        raise SystemExit(0 if rebound(primary.preflight, preconditions=endpoint.preconditions)(cfg) else 1)
    else:
        run = rebound(primary.run, Engine=carrier(endpoint), scope=endpoint.scope, preconditions=endpoint.preconditions)
        print(json.dumps(run(cfg), indent=2))


if __name__ == "__main__":
    main()
