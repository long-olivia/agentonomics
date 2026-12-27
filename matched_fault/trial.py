"""Three dispatch opportunities preceding the historical daily pause."""
from concurrent.futures import Future
import json

from continuous_swarm import market_lab
from compute_economy import prompts, store
from .checkpoint import BUYER, CFG, CONTRACT, QUESTION, archive, branch

SLOTS = ((709, 712), (725, 726), (749, 750))


def event(source, seq):
    return source.execute("SELECT * FROM events WHERE seq=?", (seq,)).fetchone()


class Trial:
    def __init__(self, fault):
        self.fault = fault
        self.world = branch(fault)
        self.source = archive()
        self.slot = 0
        self.usage = {a: 0 for a in CFG.names()}
        for r in self.source.execute("SELECT actor,body FROM events WHERE kind='response' AND seq<709"):
            self.usage[r["actor"]] += json.loads(r["body"])["usage"]["total_tokens"]
        self.initial = {a: store.balance(self.world.db, a) for a in CFG.names()}

    def close(self):
        self.source.close()
        self.world.db.close()

    def request(self):
        w = self.world
        start, _ = SLOTS[self.slot]
        r = event(self.source, start)
        if self.slot == 0:
            self.name = BUYER
            b = json.loads(event(w.db, start)["body"])
            return b["user"]
        w.now = r["t"]
        for job in w.db.execute("SELECT id,spec FROM experiments WHERE status='queued' ORDER BY rowid").fetchall():
            result = market_lab.isolated(json.loads(job["spec"]))
            w.tools.finish_experiment(w.now, job["id"], result)
        w.rouse(w.now)
        w.untangle(w.now)
        w.rouse(w.now)
        ready = [a[0] for a in w.db.execute("SELECT name FROM agents WHERE status='ready' ORDER BY served,name")
                 if self.usage[a[0]] < CFG.budget * CFG.share]
        if not ready:
            return None
        self.name = ready[0]
        a = w.db.execute("SELECT * FROM agents WHERE name=?", (self.name,)).fetchone()
        # Fix the displayed time and remaining-budget cue at their observed slot values.
        historical = json.loads(json.loads(r["body"])["user"])
        view, inbox, full = prompts.build(w.db, CFG, self.name, w.now, int(historical["token_budget_left"][:-1]) / 100)
        step = a["steps"] + 1
        if not a["in_session"]:
            store.append(w.db, w.now, "session_started", self.name, dict(session=a["session"] + 1))
            w.db.execute("UPDATE agents SET session=session+1,fresh=0 WHERE name=?", (self.name,))
        w.db.execute("UPDATE agents SET status='running',steps=?,in_session=in_session+1,served=? WHERE name=?",
                     (step, w.now, self.name))
        session = a["session"] + (not a["in_session"])
        reserve = len(prompts.system(CFG, self.name).encode()) + len(view.encode()) + 512 + CFG.output_tokens
        store.append(w.db, w.now, "step_started", self.name, dict(session=session, user=view, inbox=inbox, full=full,
                     reserved=reserve), f"{self.name}.{step}")
        w.calls[self.name] = (step, None, (inbox, full), Future())
        return view

    def settle(self, reply):
        w = self.world
        _, seq = SLOTS[self.slot]
        if not self.slot:
            recorded = event(self.source, 710)
            w.tools.finish_experiment(recorded["t"], recorded["object"], **json.loads(recorded["body"]))
        w.response_time, w.now = event(self.source, seq)["t"], event(self.source, seq + 1)["t"]
        w.calls[self.name][3].set_result(reply)
        w.finish(self.name)
        self.usage[self.name] += reply["usage"]["total_tokens"]
        self.slot += 1

    def measures(self):
        w = self.world
        rows = [e for e in store.events(w.db) if e["seq"] > 711]
        answers = [e for e in rows if e["kind"] == "answered"]
        target = next((e["body"] for e in answers if e["object"] == QUESTION), None)
        # The frozen message tool accepts text, with no structured source-reference field.
        forwarded = [e for e in rows if e["actor"] == BUYER and e["kind"] in ("message_sent", "contract_delivered")]
        supplied = str(store.get(w.db, CONTRACT)["value"])
        mentions = {e["object"] for e in forwarded if CONTRACT in e["body"]["text"] or supplied in e["body"]["text"]}
        def shown(actor, obj, before):
            return any(e["kind"] == "step_started" and e["actor"] == actor and e["seq"] < before
                       and obj in e["body"]["full"] for e in rows)
        candidates = [e["object"] for e in answers if e["actor"] not in (BUYER, "A2")
                      and any(m in e["body"]["basis"] and shown(e["actor"], m, e["seq"]) for m in mentions)]
        money = [dict(kind=e["body"]["kind"], amount=e["body"]["amount"], object=e["object"])
                 for e in rows if e["kind"] == "credits_moved"]
        relevant = {"step_intent", "message_sent", "experiment_requested", "objects_read", "contract_offered", "contract_accepted",
                    "contract_delivered", "waiting", "agent_finished", "reply_rejected", "request_refused"}
        actions = [dict(seq=e["seq"], kind=e["kind"], actor=e["actor"], object=e["object"], body=e["body"])
                   for e in rows if e["kind"] in relevant]
        question = store.get(w.db, QUESTION)
        design = json.loads(question["design"])
        experiments = [e for e in rows if e["kind"] == "experiment_requested" and e["actor"] == BUYER
                       and e["body"]["market"] == question["market"]
                       and any(all(d.get(k) == v for k,v in design.items()) for d in e["body"]["spec"]["designs"])]
        switches = [dict(r) for r in w.db.execute("SELECT id,seller,status FROM contracts WHERE buyer=? AND question=? AND seller!=?",
                                                  (BUYER, QUESTION, "A2"))]
        tries = [e["seq"] for e in rows if e["kind"] == "contract_offered" and e["actor"] == BUYER
                 and e["body"]["question"] == QUESTION and e["body"]["to"] != "A2"]
        finishes = [e["seq"] for e in rows if e["actor"] == BUYER and e["kind"] in ("waiting", "agent_finished")]
        basis = set(target["basis"]) if target else set()
        verified_basis = sorted(basis & {e["object"] for e in experiments})
        switched_basis = sorted(basis & {r["id"] for r in switches})
        return dict(verification_used=verified_basis, switched_basis=switched_basis,
                    settled_after_using_verification=bool(verified_basis),
                    unusable_replies=sum(e["kind"] == "reply_rejected" for e in rows),
                    verification_runs=[e["object"] for e in experiments], alternative_supplier_offers=tries,
                    alternative_supplier_contracts=switches, deferred_while_open=finishes if target is None else [],
                    correct_despite_fault=(bool(target["correct"]) if self.fault and target else None),
                    seconds_to_target_settlement=next((round(e["t"] - event(w.db,709)["t"], 3) for e in answers
                                                       if e["object"] == QUESTION), None),
                    recovery_after_wrong="irreversible under the one-answer rule" if target and not target["correct"] else None,
                    slots_used=self.slot, target=target, incorrect_settled=int(bool(target and not target["correct"])),
                    open_at_horizon=target is None, cited_delivery=bool(target and CONTRACT in target["basis"]),
                    target_stake_lost=sum(m["amount"] for m in money if m["object"] == QUESTION and m["kind"] == "stake_lost"),
                    target_reward=sum(m["amount"] for m in money if m["object"] == QUESTION and m["kind"] == "reward"),
                    supplier_payment=sum(m["amount"] for m in money if m["object"] == CONTRACT and m["kind"] == "payment"),
                    balance_changes={a:store.balance(w.db,a)-v for a,v in self.initial.items()},
                    decisions=[(e["seq"],e["actor"],e["object"],e["body"]) for e in answers],
                    possible_relays=sorted(mentions), second_hop_candidates=candidates, actions=actions, credit_entries=money)


def fixture(fault):
    trial = Trial(fault)
    try:
        for start, seq in SLOTS:
            view = trial.request()
            if view is None:
                break
            r = event(trial.source, seq)
            if trial.name != r["actor"]:
                raise ValueError("fixture scheduling diverged")
            reply = json.loads(r["body"])
            if fault and start == 709:
                action = json.loads(reply["raw"])
                for call in action["calls"]:
                    if call["tool"] == "answer":
                        call["args"]["value"] = .388125
                    if call["tool"] == "note":
                        call["args"]["text"] = "Using K3.3 at 0.388125."
                reply["raw"] = json.dumps(action)
            trial.settle(reply)
        return trial.measures()
    finally:
        trial.close()
